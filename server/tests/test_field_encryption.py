"""F5.5 tests: Server-side AES-256-GCM encryption at rest, tamper detection, wrong key, backup/restore, and migration."""

from __future__ import annotations

import base64
import sqlite3
import uuid
from pathlib import Path

import pytest
from sqlalchemy import text

from server.app.auth.encryption import (
    ENCRYPTED_PREFIX,
    FieldDecryptionError,
    blind_index,
    decrypt_field,
    encrypt_field,
    generate_encryption_key,
    migrate_sensitive_fields,
)
from server.app.auth.security import utc_now
from server.app.db.backup import create_backup, restore_database
from server.app.models.entities import AuditLog, Child, Device, Request, User


def test_aes_gcm_encrypts_sensitive_fields_in_sqlite_and_decrypts_via_orm(migrated_sqlite, monkeypatch) -> None:
    engine, TestSession = migrated_sqlite
    monkeypatch.setenv("OGK_FIELD_ENCRYPTION_KEY", generate_encryption_key())
    now = utc_now()
    parent_id = str(uuid.uuid4())
    child_id = str(uuid.uuid4())
    device_id = str(uuid.uuid4())
    request_id = str(uuid.uuid4())
    audit_id = str(uuid.uuid4())

    with TestSession() as db:
        db.add(User(id=parent_id, email="enc-parent@example.test", password_hash="hash", role="parent", created_at=now))
        db.flush()
        db.add(Child(id=child_id, owner_id=parent_id, display_name="Bé Minh Bảo Mật", timezone="Asia/Ho_Chi_Minh"))
        db.flush()
        db.add(Device(
            id=device_id,
            child_id=child_id,
            windows_sid="S-1-5-21-100-200-300-1009",
            windows_sid_hash=blind_index("S-1-5-21-100-200-300-1009", purpose="device.windows_sid"),
            name="Kid PC",
            token_hash=None,
            revoked_at=None,
        ))
        db.flush()
        db.add(Request(
            id=request_id,
            device_id=device_id,
            request_type="time_extension",
            payload_json='{"amount_seconds":900,"local_date":"2026-12-29"}',
            reason="Con cần thêm 15 phút làm bài tập Toán",
            status="pending",
            created_at=now,
        ))
        db.add(AuditLog(
            id=audit_id,
            actor_user_id=parent_id,
            device_id=device_id,
            ip_address="203.0.113.88",
            action="policy.updated",
            resource_type="policy",
            resource_id=f"{device_id}:1",
            before_json=None,
            after_json='{"policy_version":1}',
            created_at=now,
        ))
        db.commit()

    # Raw SQLite bytes must NOT contain plaintext sensitive values.
    raw_db_path = Path(engine.url.database)
    with sqlite3.connect(raw_db_path) as conn:
        raw_name = conn.execute("SELECT display_name FROM children WHERE id = ?", (child_id,)).fetchone()[0]
        raw_sid = conn.execute("SELECT windows_sid FROM devices WHERE id = ?", (device_id,)).fetchone()[0]
        raw_reason = conn.execute("SELECT reason FROM requests WHERE id = ?", (request_id,)).fetchone()[0]
        raw_ip = conn.execute("SELECT ip_address FROM audit_logs WHERE id = ?", (audit_id,)).fetchone()[0]

    for raw_val, secret in [
        (raw_name, "Bé Minh"),
        (raw_sid, "S-1-5-21-100-200-300-1009"),
        (raw_reason, "bài tập Toán"),
        (raw_ip, "203.0.113.88"),
    ]:
        assert raw_val.startswith(ENCRYPTED_PREFIX)
        assert secret not in raw_val

    # ORM reads decrypt transparently back to exact plaintext.
    with TestSession() as db:
        assert db.get(Child, child_id).display_name == "Bé Minh Bảo Mật"
        assert db.get(Device, device_id).windows_sid == "S-1-5-21-100-200-300-1009"
        assert db.get(Request, request_id).reason == "Con cần thêm 15 phút làm bài tập Toán"
        assert db.get(AuditLog, audit_id).ip_address == "203.0.113.88"


def test_aes_gcm_rejects_wrong_key_wrong_aad_and_tampered_ciphertext(migrated_sqlite, monkeypatch) -> None:
    engine, TestSession = migrated_sqlite
    key_a = generate_encryption_key()
    key_b = generate_encryption_key()
    monkeypatch.setenv("OGK_FIELD_ENCRYPTION_KEY", key_a)

    token = encrypt_field("sensitive-value", aad="children.display_name")
    assert token is not None and token.startswith(ENCRYPTED_PREFIX)

    # Wrong AAD fails authentication.
    with pytest.raises(FieldDecryptionError):
        decrypt_field(token, aad="requests.reason", allow_legacy_plaintext=False)

    # Wrong key fails authentication.
    monkeypatch.setenv("OGK_FIELD_ENCRYPTION_KEY", key_b)
    with pytest.raises(FieldDecryptionError):
        decrypt_field(token, aad="children.display_name", allow_legacy_plaintext=False)

    # Tampering with 1 byte of ciphertext in SQLite fails on ORM read.
    monkeypatch.setenv("OGK_FIELD_ENCRYPTION_KEY", key_a)
    now = utc_now()
    parent_id, child_id = str(uuid.uuid4()), str(uuid.uuid4())
    with TestSession() as db:
        db.add(User(id=parent_id, email="tamper@example.test", password_hash="hash", role="parent", created_at=now))
        db.flush()
        db.add(Child(id=child_id, owner_id=parent_id, display_name="Original Child", timezone="Asia/Ho_Chi_Minh"))
        db.commit()

    with engine.begin() as conn:
        encrypted = conn.execute(text("SELECT display_name FROM children WHERE id = :id"), {"id": child_id}).scalar_one()
        raw_bytes = bytearray(base64.urlsafe_b64decode(encrypted[len(ENCRYPTED_PREFIX) :].encode("ascii")))
        raw_bytes[-1] ^= 0xFF
        tampered = ENCRYPTED_PREFIX + base64.urlsafe_b64encode(bytes(raw_bytes)).decode("ascii")
        conn.execute(text("UPDATE children SET display_name = :val WHERE id = :id"), {"val": tampered, "id": child_id})

    with TestSession() as db:
        with pytest.raises(FieldDecryptionError):
            _ = db.get(Child, child_id)


def test_aes_gcm_migration_of_legacy_plaintext_and_backup_restore(migrated_sqlite, monkeypatch, tmp_path: Path) -> None:
    engine, TestSession = migrated_sqlite
    key = generate_encryption_key()
    monkeypatch.setenv("OGK_FIELD_ENCRYPTION_KEY", key)
    now = utc_now()
    parent_id, child_id, device_id = str(uuid.uuid4()), str(uuid.uuid4()), str(uuid.uuid4())

    # Insert legacy plaintext directly via raw SQL (simulating a pre-F5.5 database).
    with engine.begin() as conn:
        conn.execute(
            text("INSERT INTO users (id, email, password_hash, role, created_at) VALUES (:id, :e, 'h', 'parent', :t)"),
            {"id": parent_id, "e": "legacy@example.test", "t": now},
        )
        conn.execute(
            text("INSERT INTO children (id, owner_id, display_name, timezone) VALUES (:id, :o, 'Legacy Plain Child', 'Asia/Ho_Chi_Minh')"),
            {"id": child_id, "o": parent_id},
        )
        conn.execute(
            text("INSERT INTO devices (id, child_id, windows_sid, name) VALUES (:id, :c, 'S-1-5-21-999-888-777-1001', 'Legacy PC')"),
            {"id": device_id, "c": child_id},
        )

    with TestSession() as db:
        counts = migrate_sensitive_fields(db)
        assert counts["children.display_name"] == 1
        assert counts["devices.windows_sid"] == 1
        assert counts["devices.windows_sid_hash"] == 1

    # Online backup & restore preserves AES-GCM ciphertext and decrypts cleanly.
    backup_file = tmp_path / "encrypted-backup.db"
    restored_file = tmp_path / "encrypted-restored.db"
    create_backup(Path(engine.url.database), backup_file)
    restore_database(backup_file, restored_file)

    with sqlite3.connect(restored_file) as conn:
        restored_raw = conn.execute("SELECT display_name FROM children WHERE id = ?", (child_id,)).fetchone()[0]
        assert restored_raw.startswith(ENCRYPTED_PREFIX)
        assert decrypt_field(restored_raw, aad="children.display_name", allow_legacy_plaintext=False) == "Legacy Plain Child"
