"""HTTPS client enforcing standard certificate validation and SPKI pins."""

from __future__ import annotations

import base64
import hashlib
import hmac
import http.client
import json
import os
import ssl
import threading
import time
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from cryptography import x509
from cryptography.hazmat.primitives import serialization


class CertificatePinError(ConnectionError):
    """Raised when a valid TLS certificate does not match a configured pin."""


def _route_label(path):
    """Static labels only: no query strings, device IDs or command UUIDs."""
    if urlsplit(path).path=='/api/v1/events/batch':
        return 'agent.events'
    labels={name:'agent.'+name for name in ('heartbeat','events','policy','grants','commands','requests','refresh','enroll')}
    parts=urlsplit(path).path.strip('/').split('/')
    if parts[:3]==['api','v1','agent']:
        if len(parts)==6 and parts[3]=='commands' and parts[5]=='ack':
            return 'agent.command_ack'
        if len(parts)==4:
            return labels.get(parts[3],'other')
    return 'other'


def spki_sha256_pin(certificate_der: bytes) -> str:
    """Lấy khóa công khai SPKI trong chứng chỉ, băm SHA-256 rồi mã hóa theo dạng pin chuẩn."""
    certificate = x509.load_der_x509_certificate(certificate_der)
    public_key = certificate.public_key().public_bytes(
        serialization.Encoding.DER,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    digest = base64.b64encode(hashlib.sha256(public_key).digest()).decode("ascii")
    return f"sha256/{digest}"


def _validate_pins(pins: Sequence[str]) -> frozenset[str]:
    """Kiểm tra định dạng Base64 và độ dài SHA-256 của tập pin, đồng thời yêu cầu ít nhất một pin."""
    validated: set[str] = set()
    for pin in pins:
        if not isinstance(pin, str) or not pin.startswith("sha256/"):
            raise ValueError("SPKI pins must use the sha256/<base64> format")
        encoded_digest = pin.removeprefix("sha256/")
        try:
            digest = base64.b64decode(encoded_digest, validate=True)
        except ValueError as exc:
            raise ValueError("SPKI pin contains invalid base64") from exc
        if len(digest) != hashlib.sha256().digest_size:
            raise ValueError("SPKI pin must contain a SHA-256 digest")
        validated.add(pin)
    if not validated:
        raise ValueError("At least one SPKI pin must be configured")
    return frozenset(validated)


class PinnedHTTPSClient:
    """Minimal HTTPS transport; certificate and hostname validation are mandatory."""

    def __init__(
        self,
        base_url: str,
        pins: Sequence[str],
        *,
        timeout: float = 10.0,
        ca_bundle: str | Path | None = None,
    ) -> None:
        """Cấu hình HTTPS bắt buộc xác minh CA/tên máy chủ, TLS 1.2+ và pin SPKI đã khai báo."""
        parsed = urlsplit(base_url)
        if (
            parsed.scheme.lower() != "https"
            or not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
            or parsed.path not in ("", "/")
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError("Agent server URL must be an HTTPS origin without credentials or path")
        if timeout <= 0:
            raise ValueError("HTTPS timeout must be greater than zero")

        self._host = parsed.hostname
        self._port = parsed.port or 443
        self._pins = _validate_pins(pins)
        self._timeout = timeout
        self._context = ssl.create_default_context(
            cafile=str(ca_bundle) if ca_bundle is not None else None
        )
        self._context.minimum_version = ssl.TLSVersion.TLSv1_2
        if self._context.verify_mode != ssl.CERT_REQUIRED or not self._context.check_hostname:
            raise RuntimeError("HTTPS certificate and hostname verification must remain enabled")
        self._local = threading.local()

    def request(
        self,
        method: str,
        path: str,
        *,
        body: bytes | None = None,
        headers: Mapping[str, str] | None = None,
    ) -> tuple[int, dict[str, str], bytes]:
        """Gửi yêu cầu tới đường dẫn tương đối của origin qua kết nối HTTPS có pin."""
        return self.request_with_intent(method,path,body=body,headers=headers)

    def request_with_intent(self,method,path,*,body=None,headers=None,before_send=None):
        """Persist sensitive mutation intent after TLS verification, before HTTP."""
        from agent.windows.diagnostics import timed
        with timed('https.request', method=method,route=_route_label(path)):
            return self._request_with_intent(method,path,body=body,headers=headers,before_send=before_send)

    def _request_with_intent(self,method,path,*,body=None,headers=None,before_send=None):
        """Kiểm tra đường dẫn/phương thức, dùng socket đã xác minh và giới hạn response tối đa 2 MiB."""
        from agent.windows.diagnostics import timed
        route=_route_label(path)
        parsed_path = urlsplit(path)
        if (
            not path.startswith("/")
            or parsed_path.netloc
            or parsed_path.scheme
            or parsed_path.fragment
        ):
            raise ValueError("Request path must be an origin-relative URL path")
        if not method or any(character.isspace() for character in method):
            raise ValueError("HTTP method is invalid")

        connection = getattr(self._local, 'connection', None)
        if connection is not None and (
            connection.sock is None or time.monotonic() - self._local.created_at >= 60
        ):
            self.close()
            connection = None
        if connection is None:
            with timed('https.connect',route=route):
                connection = self.verified_connection()
            self._local.connection = connection
            self._local.created_at = time.monotonic()
        try:
            if before_send is not None:
                before_send()
            with timed('https.send',route=route):
                connection.request(method.upper(), path, body=body, headers=dict(headers or {}))
            with timed('https.headers',route=route):
                response = connection.getresponse()
            if response.length is not None and response.length > 2 * 1024 * 1024:
                raise ValueError('HTTPS response too large')
            with timed('https.body',route=route):
                data=response.read(2 * 1024 * 1024 + 1)
            if len(data)>2 * 1024 * 1024:
                raise ValueError('HTTPS response too large')
            result = response.status, dict(response.getheaders()), data
            if response.will_close:
                self.close()
            return result
        except BaseException:
            # Never automatically retry an ambiguous mutation or reuse a socket
            # after an incomplete response. The caller owns durable retries.
            self.close()
            raise

    def close(self):
        """Release this thread's verified HTTP keep-alive connection."""
        connection = getattr(self._local, 'connection', None)
        self._local.connection = None
        if connection is not None:
            connection.close()

    def verified_connection(self):
        """Verify CA, hostname and pin before any HTTP/WebSocket credentials."""
        connection = http.client.HTTPSConnection(
            self._host,
            self._port,
            timeout=self._timeout,
            context=self._context,
        )
        try:
            connection.connect()
            if connection.sock is None:
                raise ConnectionError("HTTPS connection did not expose a peer certificate")
            peer_certificate = connection.sock.getpeercert(binary_form=True)
            if not peer_certificate:
                raise ssl.SSLError("HTTPS connection did not provide a peer certificate")
            actual_pin = spki_sha256_pin(peer_certificate)
            if not any(
                hmac.compare_digest(actual_pin, expected)
                for expected in self._pins
            ):
                raise CertificatePinError("Server certificate SPKI does not match a configured pin")
            # http.client must never reconnect implicitly and bypass pin checks.
            connection.auto_open = 0
            return connection
        except Exception:
            connection.close()
            raise


def load_pinned_client_from_env(
    environ: Mapping[str, str] | None = None,
) -> PinnedHTTPSClient:
    """Đọc URL, pin SPKI và CA bundle từ cấu hình để tạo HTTPS client fail-closed."""
    config: Mapping[str, str] = os.environ if environ is None else environ
    server_url = config.get("OGK_AGENT_SERVER_URL", "").strip()
    encoded_pins = config.get("OGK_AGENT_SPKI_PINS", "")
    if not server_url or not encoded_pins:
        raise ValueError("OGK_AGENT_SERVER_URL and OGK_AGENT_SPKI_PINS must be configured")
    try:
        pins: Any = json.loads(encoded_pins)
    except json.JSONDecodeError as exc:
        raise ValueError("OGK_AGENT_SPKI_PINS must be a JSON array") from exc
    if not isinstance(pins, list) or not all(isinstance(pin, str) for pin in pins):
        raise ValueError("OGK_AGENT_SPKI_PINS must be a JSON array of strings")

    ca_bundle = config.get("OGK_AGENT_CA_BUNDLE", "").strip()
    return PinnedHTTPSClient(
        server_url,
        pins,
        ca_bundle=ca_bundle or None,
    )
