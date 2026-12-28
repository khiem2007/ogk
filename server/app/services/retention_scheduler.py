from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable

from server.app.db.session import SessionLocal
from server.app.services.retention import run_retention

LOGGER = logging.getLogger(__name__)
RETENTION_INTERVAL_SECONDS = 60 * 60


def run_retention_job() -> dict[str, int]:
    """Run one retention sweep with an application-managed database session."""
    with SessionLocal() as db:
        return run_retention(db)


async def retention_loop(
    *,
    interval_seconds: float = RETENTION_INTERVAL_SECONDS,
    job: Callable[[], dict[str, int]] = run_retention_job,
) -> None:
    """Run periodic retention sweeps without blocking the ASGI event loop."""
    if interval_seconds <= 0:
        raise ValueError("interval_seconds must be positive")

    while True:
        await asyncio.sleep(interval_seconds)
        job_task = asyncio.create_task(asyncio.to_thread(job))
        try:
            deleted_counts = await asyncio.shield(job_task)
        except asyncio.CancelledError as cancelled:
            try:
                await job_task
            except Exception:
                LOGGER.exception("retention_sweep_failed_during_shutdown")
            raise cancelled
        except Exception:
            LOGGER.exception("retention_sweep_failed")
        else:
            LOGGER.info("retention_sweep_completed deleted_counts=%s", deleted_counts)
