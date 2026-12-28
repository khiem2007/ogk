"""Backup-first migration of Agent SQLite stores to AES-GCM ciphertext."""

from __future__ import annotations

import argparse
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from agent.sync.credentials import DPAPI
from agent.sync.storage_keys import StorageKeyStore
from contracts.storage_encryption import StorageCipher


_STATE_DATABASES = (
    "usage.sqlite",
    "effects.sqlite",
    "events.sqlite",
    "requests.sqlite",
    "policy.sqlite",
    "commands.sqlite",
)

_COLUMNS = {
    "effects.sqlite": (
        ("effects", "command_id", "intent", "agent.effects.intent"),
        ("local_grants", "grant_id", "body", "agent.local_grants.body"),
        ("server_grants", "grant_id", "body", "agent.server_grants.body"),
    ),
    "events.sqlite": (("events", "event_id", "body", "agent.events.body"),),
    "requests.sqlite": (("requests", "request_id", "body", "agent.requests.body"),),
    "policy.sqlite": (("policy_cache", "slot", "body", "agent.policy_cache.body"),),
    "commands.sqlite": (("commands", "command_id", "body", "agent.commands.body"),),
}


def migrate_state(
    state_dir: str | Path | None,
    backup_dir: str | Path,
    *,
    cipher: StorageCipher | None,
    tray_database: str | Path | None = None,
    tray_cipher: StorageCipher | None = None,
) -> tuple[int, tuple[Path, ...]]:
    state_path = Path(state_dir).resolve() if state_dir is not None else None
    backup_path = Path(backup_dir).resolve()
    databases = (
        [state_path / name for name in _STATE_DATABASES if (state_path / name).is_file()]
        if state_path is not None
        else []
    )
    tray_path = Path(tray_database).resolve() if tray_database is not None else None
    if tray_path is not None and not tray_path.is_file():
        raise FileNotFoundError(f"Tray SQLite database does not exist: {tray_path}")
    if tray_path is not None and tray_cipher is None:
        raise ValueError("A DPAPI user-scope key is required to migrate the Tray queue")
    if tray_path is not None and tray_path in databases:
        raise ValueError("Tray database must not be one of the service state databases")
    if not databases and tray_path is None:
        raise ValueError("provide --state-dir, --tray-database, or both")
    if databases and cipher is None:
        raise ValueError("A DPAPI machine-scope key is required to migrate service state")
    if tray_path is not None:
        databases.append(tray_path)

    backup_path.mkdir(parents=True, exist_ok=True)
    backups = tuple(_backup_database(path, backup_path) for path in databases)
    changed = 0
    for path in databases:
        current_cipher = tray_cipher if tray_path == path else cipher
        if current_cipher is None:
            raise RuntimeError("Storage migration key is unavailable")
        changed += _migrate_file(path, current_cipher, is_tray=tray_path == path)
    if state_path is not None and cipher is not None:
        validate_state_storage(state_path, cipher)
    if tray_path is not None and tray_cipher is not None:
        with sqlite3.connect(tray_path) as connection:
            _verify_encrypted_column(
                connection,
                tray_cipher,
                "tray_offline_requests",
                "request_id",
                "reason",
                "agent.tray_offline_requests.reason",
            )
            _verify_encrypted_column(
                connection,
                tray_cipher,
                "tray_offline_requests",
                "request_id",
                "payload_json",
                "agent.tray_offline_requests.payload_json",
            )
    return changed, backups


def validate_state_storage(state_dir: str | Path, cipher: StorageCipher) -> None:
    """Fail closed when an existing Agent database still has legacy plaintext."""
    state_path = Path(state_dir).resolve()
    for name in _STATE_DATABASES:
        path = state_path / name
        if not path.is_file():
            continue
        with sqlite3.connect(path) as connection:
            tables = {
                row[0]
                for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")
            }
            if name == "usage.sqlite":
                if "usage" not in tables:
                    raise ValueError("usage database has no usage table; run the explicit storage migration")
                columns = {row[1] for row in connection.execute('PRAGMA table_info("usage")')}
                if not {"day", "app_key", "app_id", "seconds"}.issubset(columns):
                    raise ValueError("usage database uses the legacy schema; run the explicit storage migration")
                for app_key, stored in connection.execute("SELECT app_key, app_id FROM usage"):
                    app_id = _decode_envelope(cipher, stored, "agent.usage.app_id")
                    expected = cipher.blind_index(app_id, context="agent.usage.app_id")
                    if app_key != expected:
                        raise ValueError("usage database blind index mismatch")
                continue
            expected_tables = {
                "effects.sqlite": {
                    "effects": ("command_id", "intent", "agent.effects.intent"),
                    "local_grants": ("grant_id", "body", "agent.local_grants.body"),
                    "server_grants": ("grant_id", "body", "agent.server_grants.body"),
                },
                "events.sqlite": {
                    "events": ("event_id", "body", "agent.events.body"),
                },
                "requests.sqlite": {
                    "requests": ("request_id", "body", "agent.requests.body"),
                },
                "policy.sqlite": {
                    "policy_cache": ("slot", "body", "agent.policy_cache.body"),
                },
                "commands.sqlite": {
                    "commands": ("command_id", "body", "agent.commands.body"),
                },
            }[name]
            for table, (primary_key, column, context) in expected_tables.items():
                if table not in tables:
                    raise ValueError(f"{name} has no {table} table; run the explicit storage migration")
                _verify_encrypted_column(connection, cipher, table, primary_key, column, context)


def _backup_database(source: Path, backup_dir: Path) -> Path:
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    destination = backup_dir / f"{source.name}.pre-encryption-{timestamp}.sqlite3"
    suffix = 1
    while destination.exists():
        destination = backup_dir / f"{source.name}.pre-encryption-{timestamp}-{suffix}.sqlite3"
        suffix += 1
    with sqlite3.connect(source, timeout=30) as source_connection:
        with sqlite3.connect(destination, timeout=30) as destination_connection:
            source_connection.backup(destination_connection, pages=256, sleep=0.1)
            destination_connection.commit()
            integrity = destination_connection.execute("PRAGMA integrity_check").fetchone()
            if integrity is None or integrity[0] != "ok":
                destination.unlink(missing_ok=True)
                raise RuntimeError(f"SQLite backup verification failed: {destination}")
    return destination


def _migrate_file(path: Path, cipher: StorageCipher, *, is_tray: bool) -> int:
    changed = 0
    with sqlite3.connect(path, timeout=30) as connection:
        connection.execute("PRAGMA foreign_keys=ON")
        connection.execute("PRAGMA secure_delete=ON")
        connection.execute("BEGIN IMMEDIATE")
        tables = {
            row[0]
            for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        if is_tray:
            if "tray_offline_requests" in tables:
                changed += _migrate_column(
                    connection,
                    cipher,
                    "tray_offline_requests",
                    "request_id",
                    "reason",
                    "agent.tray_offline_requests.reason",
                )
                changed += _migrate_column(
                    connection,
                    cipher,
                    "tray_offline_requests",
                    "request_id",
                    "payload_json",
                    "agent.tray_offline_requests.payload_json",
                )
        else:
            for table, primary_key, column, context in _COLUMNS.get(path.name, ()):
                if table in tables:
                    changed += _migrate_column(
                        connection, cipher, table, primary_key, column, context
                    )
            if path.name == "usage.sqlite" and "usage" in tables:
                changed += _migrate_usage(connection, cipher)
        integrity = connection.execute("PRAGMA integrity_check").fetchone()
        if integrity is None or integrity[0] != "ok":
            raise RuntimeError(f"SQLite database failed integrity_check: {path}")
        connection.commit()
        if str(connection.execute("PRAGMA journal_mode").fetchone()[0]).lower() == "wal":
            checkpoint = connection.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
            if checkpoint is None or checkpoint[0] != 0:
                raise RuntimeError(f"could not truncate the SQLite WAL: {path}")
        connection.execute("VACUUM")
        if str(connection.execute("PRAGMA journal_mode").fetchone()[0]).lower() == "wal":
            checkpoint = connection.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
            if checkpoint is None or checkpoint[0] != 0:
                raise RuntimeError(f"could not truncate the SQLite WAL after compaction: {path}")
    return changed


def _migrate_column(
    connection: sqlite3.Connection,
    cipher: StorageCipher,
    table: str,
    primary_key: str,
    column: str,
    context: str,
) -> int:
    columns = {row[1] for row in connection.execute(f'PRAGMA table_info("{table}")')}
    if not {primary_key, column}.issubset(columns):
        raise ValueError(f"unexpected schema in {table} while migrating {column}")
    rows = connection.execute(
        f'SELECT "{primary_key}", "{column}" FROM "{table}" WHERE "{column}" IS NOT NULL'
    ).fetchall()
    changed = 0
    for row_key, stored in rows:
        plaintext = cipher.decrypt_legacy_text(stored, context=context)
        if cipher.is_envelope(stored):
            continue
        encrypted = cipher.encrypt_text(plaintext, context=context)
        connection.execute(
            f'UPDATE "{table}" SET "{column}"=? WHERE "{primary_key}"=?',
            (encrypted, row_key),
        )
        changed += 1
    return changed


def _verify_encrypted_column(
    connection: sqlite3.Connection,
    cipher: StorageCipher,
    table: str,
    primary_key: str,
    column: str,
    context: str,
) -> None:
    columns = {row[1] for row in connection.execute(f'PRAGMA table_info("{table}")')}
    if not {primary_key, column}.issubset(columns):
        raise ValueError(f"unexpected schema in {table} while validating {column}")
    rows = connection.execute(
        f'SELECT "{column}" FROM "{table}" WHERE "{column}" IS NOT NULL'
    ).fetchall()
    for (stored,) in rows:
        _decode_envelope(cipher, stored, context)


def _decode_envelope(cipher: StorageCipher, value: str, context: str) -> str:
    if not cipher.is_envelope(value):
        raise ValueError(
            f"unencrypted legacy value in {context}; run the explicit storage migration"
        )
    return cipher.decrypt_text(value, context=context)


def _migrate_usage(connection: sqlite3.Connection, cipher: StorageCipher) -> int:
    columns = {row[1] for row in connection.execute('PRAGMA table_info("usage")')}
    if not {"day", "app_id", "seconds"}.issubset(columns):
        raise ValueError("unexpected schema in usage while migrating app identifiers")
    rows = connection.execute("SELECT day, app_id, seconds FROM usage").fetchall()
    updated = []
    for day, stored_app, seconds in rows:
        app_id = cipher.decrypt_legacy_text(stored_app, context="agent.usage.app_id")
        app_key = cipher.blind_index(app_id, context="agent.usage.app_id")
        app_ciphertext = (
            stored_app
            if cipher.is_envelope(stored_app)
            else cipher.encrypt_text(app_id, context="agent.usage.app_id")
        )
        updated.append((day, app_key, app_ciphertext, seconds))

    connection.execute(
        "CREATE TABLE usage_encrypted ("
        "day TEXT NOT NULL, app_key TEXT NOT NULL, app_id TEXT NOT NULL, seconds INTEGER NOT NULL, "
        "PRIMARY KEY(day, app_key))"
    )
    connection.executemany(
        "INSERT INTO usage_encrypted(day, app_key, app_id, seconds) VALUES (?, ?, ?, ?)",
        updated,
    )
    connection.execute("DROP TABLE usage")
    connection.execute("ALTER TABLE usage_encrypted RENAME TO usage")
    return len(updated)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Encrypt sensitive OGK Agent SQLite data")
    parser.add_argument("--state-dir", type=Path, help="Stopped Agent state directory")
    parser.add_argument("--backup-dir", type=Path, required=True, help="Restricted backup directory")
    parser.add_argument("--tray-database", type=Path, help="Optional Tray requests.sqlite database")
    parser.add_argument("--confirm", action="store_true", help="Confirm backup-first encryption migration")
    return parser


def main() -> None:
    args = _parser().parse_args()
    if not args.confirm:
        raise SystemExit("Pass --confirm after stopping the Agent and verifying the DPAPI key context.")
    state_dir = args.state_dir.resolve() if args.state_dir is not None else None
    cipher = (
        StorageKeyStore(
            state_dir / "storage-key.dpapi",
            machine_scope=True,
        ).load_or_create()
        if state_dir is not None
        else None
    )
    tray_cipher = None
    if args.tray_database is not None:
        tray_path = args.tray_database.resolve()
        tray_cipher = StorageKeyStore(
            tray_path.with_suffix(".storage-key.dpapi"),
            machine_scope=False,
            protector=DPAPI(machine_scope=False),
        ).load_or_create()
    count, backups = migrate_state(
        state_dir,
        args.backup_dir,
        cipher=cipher,
        tray_database=args.tray_database,
        tray_cipher=tray_cipher,
    )
    print(f"Encrypted {count} local values.")
    for backup in backups:
        print(f"Verified backup: {backup}")


if __name__ == "__main__":
    main()
