from datetime import datetime, timezone
import sqlite3

import pytest

from contracts.storage_encryption import StorageCipher
from server.app.auth.lookup import user_email_index
from server.app.db.encrypt import migrate_database
from server.app.models.entities import Child, User


def _cipher() -> StorageCipher:
    return StorageCipher(
        {"test-key": bytes(range(32))},
        "test-key",
        bytes(range(32, 64)),
        "test-lookup",
    )


def test_aes_gcm_is_randomized_context_bound_and_authenticated():
    cipher = _cipher()
    first = cipher.encrypt_text("sensitive value", context="table.column")
    second = cipher.encrypt_text("sensitive value", context="table.column")

    assert first.startswith("ogkenc:v1:test-key:")
    assert first != second
    assert cipher.decrypt_text(first, context="table.column") == "sensitive value"
    with pytest.raises(ValueError, match="authentication failed"):
        cipher.decrypt_text(first, context="other.column")

    wrong_key = StorageCipher(
        {"other-key": b"x" * 32},
        "other-key",
        bytes(range(32, 64)),
        "test-lookup",
    )
    with pytest.raises(ValueError, match="not available"):
        wrong_key.decrypt_text(first, context="table.column")


def test_server_sensitive_fields_are_ciphertext_and_searchable_by_blind_index(migrated_sqlite):
    engine, sessions = migrated_sqlite
    now = datetime.now(timezone.utc)
    with sessions() as db:
        db.add(User(
            id="11111111-1111-1111-1111-111111111111",
            email="parent@example.test",
            password_hash="one-way-hash",
            created_at=now,
        ))
        db.flush()
        db.add(Child(
            id="aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa",
            owner_id="11111111-1111-1111-1111-111111111111",
            display_name="Test child",
            timezone="UTC",
        ))
        db.commit()

    with engine.connect() as connection:
        stored_email = connection.exec_driver_sql(
            "SELECT email FROM users WHERE id=?",
            ("11111111-1111-1111-1111-111111111111",),
        ).scalar_one()
        stored_name = connection.exec_driver_sql(
            "SELECT display_name FROM children WHERE id=?",
            ("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa",),
        ).scalar_one()
        assert stored_email.startswith("ogkenc:v1:")
        assert stored_name.startswith("ogkenc:v1:")

    with sessions() as db:
        user = db.query(User).filter(User.email_index == user_email_index("PARENT@example.test")).one()
        assert user.email == "parent@example.test"
        assert db.query(Child).one().display_name == "Test child"


def test_server_encryption_migration_creates_backup_and_indexes_legacy_values(migrated_sqlite, tmp_path):
    engine, sessions = migrated_sqlite
    user_id = "22222222-2222-2222-2222-222222222222"
    child_id = "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb"
    with sessions() as db:
        db.add(User(id=user_id, email="old@example.test", password_hash="hash", created_at=datetime.now(timezone.utc)))
        db.flush()
        db.add(Child(id=child_id, owner_id=user_id, display_name="Old name", timezone="UTC"))
        db.commit()

    database_path = engine.url.database
    with sqlite3.connect(database_path) as connection:
        connection.execute("UPDATE users SET email=?, email_index=NULL WHERE id=?", ("old@example.test", user_id))
        connection.execute("UPDATE children SET display_name=? WHERE id=?", ("Old name", child_id))

    backup_path = tmp_path / "pre-encryption.sqlite3"
    count = migrate_database(database_path, backup_path, _cipher())

    assert count >= 2
    assert backup_path.is_file()
    with sqlite3.connect(database_path) as connection:
        encrypted_email, email_index = connection.execute(
            "SELECT email,email_index FROM users WHERE id=?", (user_id,)
        ).fetchone()
        encrypted_name = connection.execute(
            "SELECT display_name FROM children WHERE id=?", (child_id,)
        ).fetchone()[0]
    assert encrypted_email.startswith("ogkenc:v1:")
    assert email_index == user_email_index("old@example.test")
    assert encrypted_name.startswith("ogkenc:v1:")

    with sessions() as db:
        assert db.query(User).filter(User.email_index == email_index).one().email == "old@example.test"
