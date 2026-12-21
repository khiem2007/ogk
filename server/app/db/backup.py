"""Consistent SQLite online backup and staged restore utilities."""

from __future__ import annotations

import argparse
import os
import sqlite3
import tempfile
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path


class DatabaseVerificationError(RuntimeError):
    """Raised when a database fails integrity or schema-version checks."""


def verify_database(database_path: str | Path) -> str:
    """Chạy integrity_check/foreign_key_check và yêu cầu database có đúng một revision Alembic hợp lệ."""
    path = Path(database_path)
    if not path.is_file():
        raise FileNotFoundError(f"SQLite database does not exist: {path}")
    try:
        with closing(sqlite3.connect(path)) as connection:
            integrity = connection.execute("PRAGMA integrity_check").fetchone()
            if integrity is None or integrity[0] != "ok":
                raise DatabaseVerificationError("SQLite integrity_check did not return ok")
            foreign_key_errors = connection.execute("PRAGMA foreign_key_check").fetchall()
            if foreign_key_errors:
                raise DatabaseVerificationError("SQLite foreign_key_check found violations")
            has_version_table = connection.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='alembic_version'"
            ).fetchone()
            if has_version_table is None:
                raise DatabaseVerificationError("Database is missing the Alembic version table")
            versions = connection.execute(
                "SELECT version_num FROM alembic_version"
            ).fetchall()
            if len(versions) != 1 or not versions[0][0]:
                raise DatabaseVerificationError("Database must have exactly one Alembic revision")
            return str(versions[0][0])
    except sqlite3.DatabaseError as exc:
        raise DatabaseVerificationError("SQLite database could not be verified") from exc


def _copy_database(source: Path, destination: Path) -> None:
    """Sao chép database bằng SQLite online backup API để bao gồm dữ liệu đã commit trong WAL."""
    if not source.is_file():
        raise FileNotFoundError(f"SQLite database does not exist: {source}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(source, timeout=30)) as source_connection:
        with closing(sqlite3.connect(destination, timeout=30)) as destination_connection:
            source_connection.backup(destination_connection, pages=256, sleep=0.1)
            destination_connection.commit()


def create_backup(source: str | Path, destination: str | Path) -> str:
    """Tạo file backup tạm, xác minh nội dung, đặt quyền hạn chế rồi đổi tên nguyên tử sang đích mới."""
    source_path = Path(source).resolve()
    destination_path = Path(destination).resolve()
    if source_path == destination_path:
        raise ValueError("Backup destination must differ from the source database")
    if destination_path.exists():
        raise FileExistsError(f"Backup destination already exists: {destination_path}")

    destination_path.parent.mkdir(parents=True, exist_ok=True)
    handle, temporary_name = tempfile.mkstemp(
        prefix=f".{destination_path.name}.",
        suffix=".partial",
        dir=destination_path.parent,
    )
    os.close(handle)
    temporary_path = Path(temporary_name)
    try:
        _copy_database(source_path, temporary_path)
        revision = verify_database(temporary_path)
        os.chmod(temporary_path, 0o600)
        if destination_path.exists():
            raise FileExistsError(f"Backup destination already exists: {destination_path}")
        os.replace(temporary_path, destination_path)
        return revision
    finally:
        temporary_path.unlink(missing_ok=True)


def restore_database(
    source: str | Path,
    destination: str | Path,
) -> tuple[str, Path | None]:
    """Kiểm tra nguồn, restore vào file staging, giữ bản rollback và chỉ thay DB đích sau khi xác minh."""
    source_path = Path(source).resolve()
    destination_path = Path(destination).resolve()
    if source_path == destination_path:
        raise ValueError("Restore source must differ from the destination database")
    if not source_path.is_file():
        raise FileNotFoundError(f"Restore source does not exist: {source_path}")
    revision = verify_database(source_path)
    if Path(f"{destination_path}-wal").exists() or Path(f"{destination_path}-shm").exists():
        raise RuntimeError(
            "Refusing to replace a database with WAL sidecars; stop the app and resolve them first"
        )

    destination_path.parent.mkdir(parents=True, exist_ok=True)
    handle, temporary_name = tempfile.mkstemp(
        prefix=f".{destination_path.name}.",
        suffix=".restore",
        dir=destination_path.parent,
    )
    os.close(handle)
    temporary_path = Path(temporary_name)
    rollback_path: Path | None = None
    try:
        _copy_database(source_path, temporary_path)
        staged_revision = verify_database(temporary_path)
        if staged_revision != revision:
            raise DatabaseVerificationError("Restored database revision does not match backup")
        os.chmod(temporary_path, 0o600)

        if destination_path.exists():
            stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            rollback_path = destination_path.with_name(
                f"{destination_path.name}.pre-restore-{stamp}.sqlite3"
            )
            suffix = 1
            while rollback_path.exists():
                rollback_path = destination_path.with_name(
                    f"{destination_path.name}.pre-restore-{stamp}-{suffix}.sqlite3"
                )
                suffix += 1
            create_backup(destination_path, rollback_path)

        os.replace(temporary_path, destination_path)
        return staged_revision, rollback_path
    finally:
        temporary_path.unlink(missing_ok=True)


def _parser() -> argparse.ArgumentParser:
    """Khai báo các lệnh backup/restore cùng đường dẫn database, nguồn và đích bắt buộc."""
    parser = argparse.ArgumentParser(description="Safely back up or restore an OGK SQLite database")
    subparsers = parser.add_subparsers(dest="action", required=True)

    backup_parser = subparsers.add_parser("backup", help="Create a verified online backup")
    backup_parser.add_argument("--database", type=Path, required=True, help="Live SQLite database")
    backup_parser.add_argument("--destination", type=Path, required=True, help="New backup file path")

    restore_parser = subparsers.add_parser("restore", help="Restore a verified database backup")
    restore_parser.add_argument("--source", type=Path, required=True, help="Verified backup file")
    restore_parser.add_argument("--database", type=Path, required=True, help="Target SQLite database")
    return parser


def main() -> None:
    """Thực thi thao tác CLI đã chọn và in revision Alembic cùng vị trí file kết quả."""
    args = _parser().parse_args()
    if args.action == "backup":
        revision = create_backup(args.database, args.destination)
        print(f"Backup verified (Alembic revision {revision}): {args.destination}")
        return
    revision, rollback_path = restore_database(args.source, args.database)
    print(f"Restore verified (Alembic revision {revision}): {args.database}")
    if rollback_path is not None:
        print(f"Pre-restore database retained at: {rollback_path}")


if __name__ == "__main__":
    main()
