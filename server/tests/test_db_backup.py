import sqlite3
from pathlib import Path

import pytest
from sqlalchemy import text

from server.app.db.backup import (
    create_backup,
    restore_database,
    verify_database,
)


def test_backup_and_restore_preserve_wal_data_and_schema(
    migrated_sqlite,
    tmp_path: Path,
) -> None:
    engine, _ = migrated_sqlite
    source = Path(engine.url.database)
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE backup_probe (value TEXT NOT NULL)"))
        connection.execute(text("INSERT INTO backup_probe (value) VALUES ('preserved')"))

    backup = tmp_path / "verified-backup.sqlite3"
    revision = create_backup(source, backup)
    assert verify_database(backup) == revision

    restored = tmp_path / "restored.sqlite3"
    restored_revision, rollback_path = restore_database(backup, restored)
    assert restored_revision == revision
    assert rollback_path is None
    with sqlite3.connect(restored) as connection:
        assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert connection.execute("SELECT value FROM backup_probe").fetchone()[0] == "preserved"


def test_restore_keeps_existing_database_backup(
    migrated_sqlite,
    tmp_path: Path,
) -> None:
    engine, _ = migrated_sqlite
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE rollback_probe (value TEXT NOT NULL)"))
        connection.execute(text("INSERT INTO rollback_probe (value) VALUES ('original')"))
    destination = tmp_path / "existing.sqlite3"
    create_backup(Path(engine.url.database), destination)

    replacement_source = tmp_path / "replacement-source.sqlite3"
    with engine.begin() as connection:
        connection.execute(text("DELETE FROM rollback_probe"))
        connection.execute(text("INSERT INTO rollback_probe (value) VALUES ('restored')"))
    create_backup(Path(engine.url.database), replacement_source)
    restored_revision, rollback_path = restore_database(replacement_source, destination)

    assert restored_revision == verify_database(destination)
    assert rollback_path is not None
    assert verify_database(rollback_path) == restored_revision
    with sqlite3.connect(destination) as connection:
        assert connection.execute("SELECT value FROM rollback_probe").fetchone()[0] == "restored"
    with sqlite3.connect(rollback_path) as connection:
        assert connection.execute("SELECT value FROM rollback_probe").fetchone()[0] == "original"


def test_backup_refuses_to_overwrite_an_existing_file(
    migrated_sqlite,
    tmp_path: Path,
) -> None:
    engine, _ = migrated_sqlite
    destination = tmp_path / "existing.sqlite3"
    destination.write_bytes(b"keep")
    with pytest.raises(FileExistsError):
        create_backup(Path(engine.url.database), destination)
    assert destination.read_bytes() == b"keep"
