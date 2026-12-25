import base64
import json
import ssl
import threading
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

from agent.net.https import (
    CertificatePinError,
    PinnedHTTPSClient,
    load_pinned_client_from_env,
    spki_sha256_pin,
)


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        body = b'{"ok":true}'
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:
        return


class _TLSProbeServer(ThreadingHTTPServer):
    def handle_error(self, request: object, client_address: object) -> None:
        # Negative TLS tests intentionally close the connection before HTTP begins.
        return


@pytest.fixture
def local_tls_server(tmp_path: Path):
    ca_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    server_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    ca_name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "OGK test CA")])
    ca_certificate = (
        x509.CertificateBuilder()
        .subject_name(ca_name)
        .issuer_name(ca_name)
        .public_key(ca_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=1))
        .not_valid_after(now + timedelta(days=1))
        .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
        .add_extension(
            x509.KeyUsage(
                digital_signature=False,
                content_commitment=False,
                key_encipherment=False,
                data_encipherment=False,
                key_agreement=False,
                key_cert_sign=True,
                crl_sign=True,
                encipher_only=None,
                decipher_only=None,
            ),
            critical=True,
        )
        .add_extension(
            x509.SubjectKeyIdentifier.from_public_key(ca_key.public_key()),
            critical=False,
        )
        .sign(ca_key, hashes.SHA256())
    )
    server_name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "localhost")])
    server_certificate = (
        x509.CertificateBuilder()
        .subject_name(server_name)
        .issuer_name(ca_name)
        .public_key(server_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=1))
        .not_valid_after(now + timedelta(days=1))
        .add_extension(
            x509.SubjectAlternativeName([x509.DNSName("localhost")]),
            critical=False,
        )
        .add_extension(
            x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]),
            critical=False,
        )
        .add_extension(
            x509.AuthorityKeyIdentifier.from_issuer_public_key(ca_key.public_key()),
            critical=False,
        )
        .sign(ca_key, hashes.SHA256())
    )

    certificate_path = tmp_path / "server.pem"
    key_path = tmp_path / "server-key.pem"
    ca_path = tmp_path / "ca.pem"
    certificate_path.write_bytes(server_certificate.public_bytes(serialization.Encoding.PEM))
    key_path.write_bytes(
        server_key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
    )
    ca_path.write_bytes(ca_certificate.public_bytes(serialization.Encoding.PEM))

    server = _TLSProbeServer(("127.0.0.1", 0), _Handler)
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(certificate_path, key_path)
    server.socket = context.wrap_socket(server.socket, server_side=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield (
            f"https://localhost:{server.server_port}",
            ca_path,
            server_certificate.public_bytes(serialization.Encoding.DER),
        )
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def test_pinned_https_client_accepts_valid_certificate_and_active_pin(local_tls_server) -> None:
    base_url, ca_path, certificate_der = local_tls_server
    client = PinnedHTTPSClient(
        base_url,
        [spki_sha256_pin(certificate_der)],
        ca_bundle=ca_path,
    )

    status, headers, body = client.request("GET", "/api/v1/health")

    assert status == 200
    assert headers["Content-Type"] == "application/json"
    assert body == b'{"ok":true}'


def test_backup_pin_supports_rotation_and_wrong_pin_is_rejected(local_tls_server) -> None:
    base_url, ca_path, certificate_der = local_tls_server
    correct_pin = spki_sha256_pin(certificate_der)
    active_pin = "sha256/" + base64.b64encode(b"b" * 32).decode("ascii")
    rotated_client = PinnedHTTPSClient(base_url, [active_pin, correct_pin], ca_bundle=ca_path)
    assert rotated_client.request("GET", "/health")[0] == 200

    wrong_pin = "sha256/" + base64.b64encode(b"x" * 32).decode("ascii")
    rejecting_client = PinnedHTTPSClient(base_url, [wrong_pin], ca_bundle=ca_path)
    with pytest.raises(CertificatePinError, match="does not match"):
        rejecting_client.request("GET", "/health")


def test_certificate_hostname_verification_cannot_be_bypassed(local_tls_server) -> None:
    _, ca_path, certificate_der = local_tls_server
    port = local_tls_server[0].rsplit(":", maxsplit=1)[1]
    client = PinnedHTTPSClient(
        f"https://127.0.0.1:{port}",
        [spki_sha256_pin(certificate_der)],
        ca_bundle=ca_path,
    )
    with pytest.raises(ssl.SSLCertVerificationError):
        client.request("GET", "/health")


def test_verified_keepalive_reuses_socket_and_periodically_rechecks_pin(local_tls_server, monkeypatch):
    base_url, ca_path, certificate_der = local_tls_server
    monkeypatch.setattr(_Handler, 'protocol_version', 'HTTP/1.1')
    client = PinnedHTTPSClient(base_url, [spki_sha256_pin(certificate_der)], ca_bundle=ca_path)
    verified = client.verified_connection
    connections = []
    def connect():
        connection = verified()
        connections.append(connection)
        assert connection.auto_open == 0
        return connection
    monkeypatch.setattr(client, 'verified_connection', connect)
    try:
        assert client.request('GET', '/health')[0] == 200
        assert client.request('GET', '/health')[0] == 200
        assert len(connections) == 1
        client._local.created_at -= 61
        assert client.request('GET', '/health')[0] == 200
        assert len(connections) == 2
        assert connections[0].sock is None
    finally:
        client.close()


def test_failed_mutation_is_not_replayed_on_a_new_connection(monkeypatch):
    client = PinnedHTTPSClient('https://localhost', ['sha256/' + base64.b64encode(b'x'*32).decode()])
    calls = []
    class Connection:
        sock = object()
        def request(self, *args, **kwargs):
            calls.append('send')
            raise OSError('Reply lost')
        def close(self): calls.append('close')
    monkeypatch.setattr(client, 'verified_connection', lambda: Connection())
    with pytest.raises(OSError, match='Reply lost'):
        client.request_with_intent('POST', '/refresh', before_send=lambda: calls.append('intent'))
    assert calls == ['intent', 'send', 'close']
    assert client._local.connection is None


def test_certificate_chain_must_be_trusted(local_tls_server) -> None:
    base_url, _, certificate_der = local_tls_server
    client = PinnedHTTPSClient(base_url, [spki_sha256_pin(certificate_der)])
    with pytest.raises(ssl.SSLCertVerificationError):
        client.request("GET", "/health")


@pytest.mark.parametrize(
    "url",
    ["http://localhost", "https://user:pass@localhost", "https://localhost/api"],
)
def test_client_rejects_insecure_or_ambiguous_server_urls(url: str) -> None:
    pin = "sha256/" + base64.b64encode(b"x" * 32).decode("ascii")
    with pytest.raises(ValueError, match="HTTPS origin"):
        PinnedHTTPSClient(url, [pin])


def test_client_requires_valid_pin_and_env_configuration() -> None:
    with pytest.raises(ValueError, match="At least one SPKI pin"):
        PinnedHTTPSClient("https://localhost", [])
    with pytest.raises(ValueError, match="JSON array"):
        load_pinned_client_from_env({
            "OGK_AGENT_SERVER_URL": "https://localhost",
            "OGK_AGENT_SPKI_PINS": json.dumps({"active": "not-a-pin"}),
        })


def test_client_loads_server_and_pins_from_environment(local_tls_server) -> None:
    base_url, ca_path, certificate_der = local_tls_server
    client = load_pinned_client_from_env({
        "OGK_AGENT_SERVER_URL": base_url,
        "OGK_AGENT_SPKI_PINS": json.dumps([spki_sha256_pin(certificate_der)]),
        "OGK_AGENT_CA_BUNDLE": str(ca_path),
    })
    assert client.request("GET", "/health")[0] == 200
