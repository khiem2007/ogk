"""AES-256-GCM field-level encryption at rest and blind indexing for Server SQLite (F5.5)."""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import os
from pathlib import Path
from typing import Any

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from sqlalchemy import Text, text
from sqlalchemy.orm import Session
from sqlalchemy.types import TypeDecorator

ENCRYPTED_PREFIX = "enc:v1:"
_NONCE_LEN = 12
_KEY_LEN = 32
_PROCESS_FALLBACK_KEY: bytes | None = None


class FieldDecryptionError(ValueError):
    """Raised when an AES-GCM encrypted column cannot be decrypted or was tampered with."""


def decode_encryption_key(encoded: str) -> bytes:
    """Giải mã khóa AES-256 (32 bytes) dạng base64 từ biến môi trường, không chấp nhận khóa sai độ dài."""
    raw = encoded.strip()
    if not raw:
        raise ValueError("OGK_FIELD_ENCRYPTION_KEY must not be empty")
    try:
        key = base64.b64decode(raw, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError("OGK_FIELD_ENCRYPTION_KEY must be base64-encoded") from exc
    if len(key) != _KEY_LEN:
        raise ValueError("OGK_FIELD_ENCRYPTION_KEY must decode to exactly 32 bytes (256-bit AES-GCM)")
    return key


def generate_encryption_key() -> str:
    """Sinh khóa AES-256 ngẫu nhiên mới ở dạng base64 (không dùng khóa cố định)."""
    return base64.b64encode(os.urandom(_KEY_LEN)).decode("ascii")


def _load_dpapi_key_file(path_value: str) -> bytes:
    """Đọc khóa 32 bytes được bảo vệ bằng Windows DPAPI (nếu cấu hình OGK_FIELD_ENCRYPTION_KEY_FILE)."""
    key_path = Path(path_value).expanduser()
    blob = key_path.read_bytes()
    if os.name == "nt":
        import win32crypt  # type: ignore[import-not-found]
        _, raw = win32crypt.CryptUnprotectData(blob, None, None, None, 0)
    else:
        raise ValueError("DPAPI key file requires Windows")
    if len(raw) != _KEY_LEN:
        raise ValueError("DPAPI field encryption key must be exactly 32 bytes")
    return bytes(raw)


def get_encryption_key() -> bytes:
    """Lấy khóa AES-256 từ OGK_FIELD_ENCRYPTION_KEY hoặc DPAPI; production tuyệt đối không dùng fallback."""
    global _PROCESS_FALLBACK_KEY
    env_key = os.getenv("OGK_FIELD_ENCRYPTION_KEY", "").strip()
    if env_key:
        return decode_encryption_key(env_key)

    key_file = os.getenv("OGK_FIELD_ENCRYPTION_KEY_FILE", "").strip()
    if key_file:
        return _load_dpapi_key_file(key_file)

    environment = os.getenv("OGK_ENV", "development").strip().lower()
    if environment in {"production", "prod"}:
        raise ValueError("OGK_FIELD_ENCRYPTION_KEY must be configured in production")

    if _PROCESS_FALLBACK_KEY is None:
        # Non-production runtime ephemeral key (never hardcoded in source control).
        _PROCESS_FALLBACK_KEY = os.urandom(_KEY_LEN)
    return _PROCESS_FALLBACK_KEY


def encrypt_field(value: str | None, *, aad: str, key: bytes | None = None) -> str | None:
    """Mã hóa chuỗi UTF-8 bằng AES-256-GCM với nonce 96-bit ngẫu nhiên và AAD gắn tên cột."""
    if value is None:
        return None
    if not isinstance(value, str):
        value = str(value)
    aes_key = get_encryption_key() if key is None else key
    nonce = os.urandom(_NONCE_LEN)
    ciphertext = AESGCM(aes_key).encrypt(nonce, value.encode("utf-8"), f"ogk:v1:{aad}".encode("utf-8"))
    token = base64.urlsafe_b64encode(nonce + ciphertext).decode("ascii")
    return f"{ENCRYPTED_PREFIX}{token}"


def decrypt_field(
    value: str | None,
    *,
    aad: str,
    key: bytes | None = None,
    allow_legacy_plaintext: bool = True,
) -> str | None:
    """Giải mã trường AES-256-GCM; ném FieldDecryptionError nếu sai khóa, sai AAD hoặc dữ liệu bị sửa."""
    if value is None:
        return None
    if not isinstance(value, str):
        raise FieldDecryptionError("Encrypted field value must be a string")
    if not value.startswith(ENCRYPTED_PREFIX):
        if allow_legacy_plaintext:
            return value
        raise FieldDecryptionError("Expected AES-GCM encrypted payload")

    aes_key = get_encryption_key() if key is None else key
    encoded = value[len(ENCRYPTED_PREFIX) :]
    try:
        blob = base64.urlsafe_b64decode(encoded.encode("ascii"))
    except (binascii.Error, ValueError) as exc:
        raise FieldDecryptionError("Corrupted encrypted field encoding") from exc
    if len(blob) <= _NONCE_LEN + 16:
        raise FieldDecryptionError("Truncated AES-GCM payload")
    nonce, ciphertext = blob[:_NONCE_LEN], blob[_NONCE_LEN:]
    try:
        plaintext = AESGCM(aes_key).decrypt(nonce, ciphertext, f"ogk:v1:{aad}".encode("utf-8"))
    except InvalidTag as exc:
        raise FieldDecryptionError("AES-GCM authentication failed (wrong key or tampered ciphertext)") from exc
    try:
        return plaintext.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise FieldDecryptionError("Decrypted field is not valid UTF-8") from exc


def blind_index(value: str | None, *, purpose: str, key: bytes | None = None) -> str | None:
    """Tính khóa tra cứu HMAC-SHA256 không thể đảo ngược để tìm/ràng buộc duy nhất trường đã mã hóa."""
    if value is None:
        return None
    aes_key = get_encryption_key() if key is None else key
    return hmac.new(aes_key, f"ogk:idx:v1:{purpose}:{value}".encode("utf-8"), hashlib.sha256).hexdigest()


class EncryptedText(TypeDecorator[str]):
    """SQLAlchemy TypeDecorator tự động mã hóa AES-256-GCM khi ghi và giải mã khi đọc."""

    impl = Text
    cache_ok = True

    def __init__(self, aad: str) -> None:
        super().__init__()
        self.aad = aad

    def process_bind_param(self, value: str | None, dialect: Any) -> str | None:
        if value is None:
            return None
        if isinstance(value, str) and value.startswith(ENCRYPTED_PREFIX):
            # Verify integrity before passing through an already-encrypted value.
            decrypt_field(value, aad=self.aad, allow_legacy_plaintext=False)
            return value
        return encrypt_field(value, aad=self.aad)

    def process_result_value(self, value: str | None, dialect: Any) -> str | None:
        return decrypt_field(value, aad=self.aad, allow_legacy_plaintext=True)


def migrate_sensitive_fields(db: Session) -> dict[str, int]:
    """Chuyển đổi dữ liệu dạng rõ cũ trong SQLite sang bản mã AES-256-GCM và tạo blind index SID."""
    targets: tuple[tuple[str, str, str], ...] = (
        ("children", "display_name", "children.display_name"),
        ("devices", "windows_sid", "devices.windows_sid"),
        ("requests", "reason", "requests.reason"),
        ("audit_logs", "ip_address", "audit_logs.ip_address"),
    )
    migrated: dict[str, int] = {f"{t}.{c}": 0 for t, c, _ in targets}
    migrated["devices.windows_sid_hash"] = 0

    for table, column, aad in targets:
        rows = db.execute(text(f"SELECT id, {column} FROM {table} WHERE {column} IS NOT NULL")).fetchall()
        for row_id, raw_value in rows:
            if not isinstance(raw_value, str) or raw_value.startswith(ENCRYPTED_PREFIX):
                continue
            encrypted = encrypt_field(raw_value, aad=aad)
            db.execute(
                text(f"UPDATE {table} SET {column} = :val WHERE id = :id"),
                {"val": encrypted, "id": row_id},
            )
            migrated[f"{table}.{column}"] += 1

    device_rows = db.execute(
        text("SELECT id, windows_sid, windows_sid_hash FROM devices WHERE windows_sid IS NOT NULL")
    ).fetchall()
    for row_id, raw_sid, existing_hash in device_rows:
        if existing_hash:
            continue
        plain_sid = decrypt_field(raw_sid, aad="devices.windows_sid", allow_legacy_plaintext=True)
        if plain_sid:
            db.execute(
                text("UPDATE devices SET windows_sid_hash = :h WHERE id = :id"),
                {"h": blind_index(plain_sid, purpose="device.windows_sid"), "id": row_id},
            )
            migrated["devices.windows_sid_hash"] += 1

    db.commit()
    return migrated
