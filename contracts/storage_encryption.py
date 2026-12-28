"""Versioned AES-GCM envelopes and keyed blind indexes for stored data."""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import json
import os
import re
import secrets
from collections.abc import Mapping

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM


_ENVELOPE_PREFIX = "ogkenc:v1:"
_ENVELOPE_MARKER = "ogkenc:"
_KEY_ID_PATTERN = re.compile(r"^[A-Za-z0-9._-]{1,64}$")


class StorageCipher:
    """Encrypts text with AES-GCM and derives domain-separated HMAC indexes."""

    def __init__(
        self,
        keys: Mapping[str, bytes],
        active_key_id: str,
        lookup_key: bytes,
        lookup_key_id: str,
    ) -> None:
        if not keys or active_key_id not in keys:
            raise ValueError("active storage key ID is not present in the key ring")
        for key_id, key in keys.items():
            if not _KEY_ID_PATTERN.fullmatch(key_id):
                raise ValueError("invalid storage key ID")
            if not isinstance(key, bytes) or len(key) not in (16, 24, 32):
                raise ValueError("AES-GCM keys must be 16, 24, or 32 bytes")
        if len(lookup_key) < 32:
            raise ValueError("lookup HMAC key must contain at least 32 bytes")
        if not _KEY_ID_PATTERN.fullmatch(lookup_key_id):
            raise ValueError("invalid lookup key ID")
        self._keys = dict(keys)
        self.active_key_id = active_key_id
        self._lookup_key = lookup_key
        self.lookup_key_id = lookup_key_id

    @classmethod
    def from_environment(cls, environ: Mapping[str, str] | None = None) -> StorageCipher:
        config = os.environ if environ is None else environ
        encoded_ring = config.get("OGK_DATA_ENCRYPTION_KEYS", "")
        active_key_id = config.get("OGK_ACTIVE_DATA_ENCRYPTION_KEY_ID", "").strip()
        encoded_lookup = config.get("OGK_LOOKUP_HMAC_KEY", "")
        lookup_key_id = config.get("OGK_LOOKUP_HMAC_KEY_ID", "").strip()
        if not all((encoded_ring, active_key_id, encoded_lookup, lookup_key_id)):
            raise ValueError(
                "OGK_DATA_ENCRYPTION_KEYS, OGK_ACTIVE_DATA_ENCRYPTION_KEY_ID, "
                "OGK_LOOKUP_HMAC_KEY, and OGK_LOOKUP_HMAC_KEY_ID must be configured"
            )
        try:
            key_values = json.loads(encoded_ring)
        except json.JSONDecodeError as exc:
            raise ValueError("OGK_DATA_ENCRYPTION_KEYS must be a JSON object") from exc
        if not isinstance(key_values, dict) or not key_values:
            raise ValueError("OGK_DATA_ENCRYPTION_KEYS must be a non-empty JSON object")
        keys = {
            key_id: _decode_key(value, f"storage key {key_id}")
            for key_id, value in key_values.items()
            if isinstance(key_id, str) and isinstance(value, str)
        }
        if len(keys) != len(key_values):
            raise ValueError("storage key IDs and values must be strings")
        return cls(
            keys,
            active_key_id,
            _decode_key(encoded_lookup, "lookup HMAC key"),
            lookup_key_id,
        )

    @staticmethod
    def is_envelope(value: str) -> bool:
        return value.startswith(_ENVELOPE_MARKER)

    def encrypt_text(self, value: str, *, context: str) -> str:
        if not isinstance(value, str):
            raise TypeError("AES-GCM storage values must be strings")
        if not context:
            raise ValueError("AES-GCM storage context is required")
        key_id = self.active_key_id
        nonce = secrets.token_bytes(12)
        aad = _associated_data(key_id, context)
        ciphertext = AESGCM(self._keys[key_id]).encrypt(nonce, value.encode("utf-8"), aad)
        payload = base64.urlsafe_b64encode(nonce + ciphertext).decode("ascii").rstrip("=")
        return f"{_ENVELOPE_PREFIX}{key_id}:{payload}"

    def decrypt_text(self, value: str, *, context: str) -> str:
        key_id, payload = self._parse_envelope(value)
        key = self._keys.get(key_id)
        if key is None:
            raise ValueError(f"storage key {key_id!r} is not available")
        try:
            raw = base64.b64decode(
                payload + "=" * (-len(payload) % 4),
                altchars=b"-_",
                validate=True,
            )
        except (ValueError, binascii.Error) as exc:
            raise ValueError("invalid AES-GCM storage envelope") from exc
        if len(raw) < 12 + 16:
            raise ValueError("invalid AES-GCM storage envelope")
        try:
            plaintext = AESGCM(key).decrypt(
                raw[:12],
                raw[12:],
                _associated_data(key_id, context),
            )
        except InvalidTag as exc:
            raise ValueError("AES-GCM storage authentication failed") from exc
        try:
            return plaintext.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValueError("AES-GCM storage plaintext is not UTF-8") from exc

    def decrypt_legacy_text(self, value: str, *, context: str) -> str:
        """Decrypt an envelope or return legacy plaintext for explicit migrations."""
        if self.is_envelope(value):
            return self.decrypt_text(value, context=context)
        return value

    def blind_index(self, value: str, *, context: str) -> str:
        if not context:
            raise ValueError("blind-index context is required")
        message = b"ogk-blind-index:v1\x00" + context.encode("utf-8") + b"\x00" + value.encode("utf-8")
        digest = hmac.new(self._lookup_key, message, hashlib.sha256).hexdigest()
        return f"ogkidx:v1:{self.lookup_key_id}:{digest}"

    @staticmethod
    def _parse_envelope(value: str) -> tuple[str, str]:
        if not isinstance(value, str):
            raise TypeError("AES-GCM storage values must be strings")
        parts = value.split(":", 3)
        if len(parts) != 4 or parts[:2] != ["ogkenc", "v1"]:
            raise ValueError("stored value is not a supported AES-GCM envelope")
        _, _, key_id, payload = parts
        if not _KEY_ID_PATTERN.fullmatch(key_id) or not payload:
            raise ValueError("invalid AES-GCM storage envelope")
        return key_id, payload


def _associated_data(key_id: str, context: str) -> bytes:
    if not context:
        raise ValueError("AES-GCM storage context is required")
    return f"ogk-storage:v1:{key_id}:{context}".encode("utf-8")


def _decode_key(encoded: str, label: str) -> bytes:
    try:
        decoded = base64.b64decode(encoded, validate=True)
    except (ValueError, binascii.Error) as exc:
        raise ValueError(f"{label} must be valid base64") from exc
    if len(decoded) != 32:
        raise ValueError(f"{label} must decode to exactly 32 bytes")
    return decoded
