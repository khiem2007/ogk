"""Explicit, backup-first migration of server text columns to AES-GCM."""

from __future__ import annotations

import argparse
import ipaddress
import sqlite3
from pathlib import Path

from contracts.storage_encryption import StorageCipher
from server.app.db.backup import create_backup
from server.app.db.encrypted import ENCRYPTED_TEXT_COLUMNS


_PRIMARY_KEYS = {
    "users": "id",
    "children": "id",
    "devices": "id",
    "login_attempts": "id",
    "policies": "id",
    "app_catalog": "id",
    "device_events": "id",
    "requests": "id",
    "grants": "id",
    "commands": "id",
    "audit_logs": "id",
    "enrollment_attempts": "ip_address",
}

_ENCRYPTED_COLUMNS = tuple(
    (table, _PRIMARY_KEYS[table], column, context)
    for table, column, context in ENCRYPTED_TEXT_COLUMNS
)


def migrate_database(
    database: str | Path,
    backup: str | Path,
    cipher: StorageCipher,
) -> int:
    """Back up and encrypt all known sensitive fields in one SQLite transaction."""
    database_path = Path(database).resolve()
    if not database_path.is_file():
        raise FileNotFoundError(f"SQLite database does not exist: {database_path}")
    revision = create_backup(database_path, backup)
    if revision != "20261129_006":
        raise ValueError("upgrade the database to Alembic revision 20261129_006 before encryption")

    updated = 0
    with sqlite3.connect(database_path, timeout=30) as connection:
        connection.execute("PRAGMA foreign_keys=ON")
        connection.execute("PRAGMA secure_delete=ON")
        connection.execute("BEGIN IMMEDIATE")
        _require_schema(connection)
        for table, primary_key, column, context in _ENCRYPTED_COLUMNS:
            rows = connection.execute(
                f'SELECT "{primary_key}", "{column}" FROM "{table}" WHERE "{column}" IS NOT NULL'
            ).fetchall()
            for row_key, stored_value in rows:
                plaintext = cipher.decrypt_legacy_text(stored_value, context=context)
                encrypted = (
                    stored_value
                    if cipher.is_envelope(stored_value)
                    else cipher.encrypt_text(plaintext, context=context)
                )
                assignments = [f'"{column}"=?']
                values: list[str] = [encrypted]
                index = _index_update(cipher, table, column, plaintext)
                for index_column, index_value in index.items():
                    assignments.append(f'"{index_column}"=?')
                    values.append(index_value)
                values.append(row_key)
                connection.execute(
                    f'UPDATE "{table}" SET {", ".join(assignments)} WHERE "{primary_key}"=?',
                    values,
                )
                updated += 1
        integrity = connection.execute("PRAGMA integrity_check").fetchone()
        if integrity is None or integrity[0] != "ok":
            raise RuntimeError("encrypted database failed SQLite integrity_check")
        connection.commit()
        if str(connection.execute("PRAGMA journal_mode").fetchone()[0]).lower() == "wal":
            checkpoint = connection.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
            if checkpoint is None or checkpoint[0] != 0:
                raise RuntimeError("could not truncate the SQLite WAL after encryption")
        connection.execute("VACUUM")
        if str(connection.execute("PRAGMA journal_mode").fetchone()[0]).lower() == "wal":
            checkpoint = connection.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
            if checkpoint is None or checkpoint[0] != 0:
                raise RuntimeError("could not truncate the SQLite WAL after compaction")
    return updated


def _index_update(
    cipher: StorageCipher,
    table: str,
    column: str,
    plaintext: str,
) -> dict[str, str]:
    if table == "users" and column == "email":
        return {"email_index": cipher.blind_index(plaintext.strip().casefold(), context="users.email")}
    if table == "devices" and column == "windows_sid":
        return {
            "windows_sid_index": cipher.blind_index(
                plaintext.strip().casefold(), context="devices.windows_sid"
            )
        }
    if table == "login_attempts" and column == "email":
        return {
            "email_index": cipher.blind_index(
                plaintext.strip().casefold(), context="login_attempts.email"
            )
        }
    if table == "login_attempts" and column == "ip_address":
        return {
            "ip_address_index": cipher.blind_index(
                _canonical_ip(plaintext), context="login_attempts.ip_address"
            )
        }
    if table == "enrollment_attempts" and column == "ip_address":
        return {
            "ip_address_index": cipher.blind_index(
                _canonical_ip(plaintext), context="enrollment_attempts.ip_address"
            )
        }
    return {}


def _canonical_ip(value: str) -> str:
    try:
        return ipaddress.ip_address(value).compressed
    except ValueError:
        return value.strip()


def _require_schema(connection: sqlite3.Connection) -> None:
    tables = {
        row[0]
        for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")
    }
    required = {table for table, _, _, _ in _ENCRYPTED_COLUMNS}
    if not required.issubset(tables):
        raise ValueError("database schema is incomplete; run Alembic upgrade head first")
    for table, columns in (
        ("users", {"email_index"}),
        ("devices", {"windows_sid_index"}),
        ("login_attempts", {"email_index", "ip_address_index"}),
        ("enrollment_attempts", {"ip_address_index"}),
    ):
        existing = {row[1] for row in connection.execute(f'PRAGMA table_info("{table}")')}
        if not columns.issubset(existing):
            raise ValueError("database schema is missing encrypted-field indexes; upgrade Alembic first")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Encrypt sensitive OGK server database fields")
    parser.add_argument("--database", type=Path, required=True, help="Stopped server SQLite database")
    parser.add_argument("--backup", type=Path, required=True, help="New verified backup path")
    parser.add_argument(
        "--confirm",
        action="store_true",
        help="Confirm that a verified backup will be created before the migration",
    )
    return parser


def main() -> None:
    args = _parser().parse_args()
    if not args.confirm:
        raise SystemExit("Pass --confirm after stopping the server and verifying the key configuration.")
    count = migrate_database(args.database, args.backup, StorageCipher.from_environment())
    print(f"Encrypted {count} sensitive values; verified backup: {args.backup}")


if __name__ == "__main__":
    main()
