import asyncio
import logging
from collections.abc import Callable
from datetime import datetime, timedelta

from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from server.app.auth.security import utc_now
from server.app.config import DEFAULT_RETENTION_INTERVAL_SECONDS
from server.app.services.app_catalog import prune_unused_apps
from server.app.models.entities import AuditLog, Command, DeviceEvent, Grant, Request, UsageInterval

LOGGER = logging.getLogger(__name__)
RETENTION_DAYS = 90


def run_retention(db: Session, cutoff: datetime | None = None, batch_size: int = 1000) -> dict[str, int]:
    """Delete child-data older than the 90-day retention boundary."""
    if cutoff is None:
        cutoff = utc_now() - timedelta(days=RETENTION_DAYS)
    cutoff = cutoff.replace(tzinfo=None) if cutoff.tzinfo is not None else cutoff

    counts = {
        "usage_intervals": 0,
        "device_events": 0,
        "audit_logs": 0,
        "grants": 0,
        "requests": 0,
        "commands": 0,
    }

    if db.get_bind().dialect.name == "sqlite":
        db.connection().exec_driver_sql("BEGIN IMMEDIATE")

    def delete_many(model, timestamp_column, key: str) -> None:
        """Xóa lần lượt từng lô không vượt batch_size, đồng thời cộng số dòng đã xóa theo bảng."""
        while True:
            ids = [row.id for row in db.query(model.id).filter(timestamp_column < cutoff).limit(batch_size).all()]
            if not ids:
                break
            db.query(model).filter(model.id.in_(ids)).delete(synchronize_session=False)
            counts[key] += len(ids)

    # Delete child-bearing usage and events before request/grant cascades.
    delete_many(UsageInterval, UsageInterval.start_utc, "usage_intervals")
    delete_many(DeviceEvent, DeviceEvent.observed_at, "device_events")
    delete_many(AuditLog, AuditLog.created_at, "audit_logs")
    delete_many(Grant, Grant.valid_until, "grants")
    delete_many(Request, Request.created_at, "requests")
    delete_many(Command, Command.issued_at, "commands")
    counts["app_catalog"] = prune_unused_apps(db)

    db.commit()
    return counts


class RetentionScheduler:
    """Chạy tự động tác vụ dọn dữ liệu quá hạn 90 ngày theo chu kỳ trong vòng đời FastAPI (F3.3)."""

    def __init__(
        self,
        session_factory: Callable[[], Session],
        *,
        interval_seconds: float = DEFAULT_RETENTION_INTERVAL_SECONDS,
        enabled: bool = True,
        run_on_startup: bool = True,
        batch_size: int = 1000,
    ) -> None:
        if interval_seconds <= 0:
            raise ValueError("interval_seconds must be positive")
        self._session_factory = session_factory
        self.interval_seconds = float(interval_seconds)
        self.enabled = bool(enabled)
        self.run_on_startup = bool(run_on_startup)
        self.batch_size = batch_size
        self._stop_event: asyncio.Event | None = None
        self._task: asyncio.Task[None] | None = None
        self.run_count = 0
        self.last_run_at: datetime | None = None
        self.last_counts: dict[str, int] | None = None
        self.last_error: str | None = None

    def run_once(self, cutoff: datetime | None = None) -> dict[str, int] | None:
        """Mở session mới, chạy một lượt run_retention() và bỏ qua an toàn nếu DB chưa migrate."""
        session = self._session_factory()
        try:
            counts = run_retention(session, cutoff=cutoff, batch_size=self.batch_size)
            self.run_count += 1
            self.last_run_at = utc_now()
            self.last_counts = counts
            self.last_error = None
            if any(counts.values()):
                LOGGER.info("Retention cleanup removed expired records: %s", counts)
            return counts
        except OperationalError as exc:
            session.rollback()
            message = str(exc)
            if "no such table" in message.lower():
                self.last_error = "SCHEMA_NOT_READY"
                LOGGER.warning("Skipping automatic retention run because schema is not migrated yet.")
                return None
            self.last_error = exc.__class__.__name__
            LOGGER.warning("Automatic retention run failed with OperationalError: %s", exc)
            return None
        except Exception as exc:  # pragma: no cover - defensive guard for background loop
            session.rollback()
            self.last_error = exc.__class__.__name__
            LOGGER.exception("Unexpected error during automatic retention run")
            return None
        finally:
            session.close()

    async def start(self) -> None:
        """Khởi động vòng lặp nền nếu tác vụ được bật và chưa chạy."""
        if not self.enabled or (self._task is not None and not self._task.done()):
            return
        self._stop_event = asyncio.Event()
        self._task = asyncio.create_task(self._loop(), name="ogk-retention-scheduler")

    async def _loop(self) -> None:
        assert self._stop_event is not None
        try:
            if self.run_on_startup:
                await run_in_threadpool(self.run_once)
            while not self._stop_event.is_set():
                try:
                    await asyncio.wait_for(self._stop_event.wait(), timeout=self.interval_seconds)
                    break
                except asyncio.TimeoutError:
                    await run_in_threadpool(self.run_once)
        except asyncio.CancelledError:
            raise

    async def stop(self) -> None:
        """Dừng vòng lặp nền sạch sẽ khi tắt ứng dụng."""
        if self._stop_event is not None:
            self._stop_event.set()
        if self._task is not None:
            if not self._task.done():
                self._task.cancel()
                try:
                    await self._task
                except asyncio.CancelledError:
                    pass
            self._task = None

    def status(self) -> dict[str, object]:
        """Trả trạng thái gọn cho health check mà không lộ dữ liệu cá nhân."""
        return {
            "enabled": self.enabled,
            "running": self._task is not None and not self._task.done(),
            "retention_days": RETENTION_DAYS,
            "interval_seconds": self.interval_seconds,
            "run_count": self.run_count,
            "last_run_at": self.last_run_at.isoformat(timespec="seconds") + "Z" if self.last_run_at else None,
            "last_counts": self.last_counts,
            "last_error": self.last_error,
        }
