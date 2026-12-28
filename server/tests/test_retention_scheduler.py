import asyncio
import logging
import threading

import pytest
from fastapi.testclient import TestClient

from server.app.main import app
from server.app.services.retention_scheduler import retention_loop


def test_retention_loop_retries_after_a_failed_sweep(caplog):
    async def exercise_loop():
        loop = asyncio.get_running_loop()
        second_sweep = asyncio.Event()
        calls = 0

        def job():
            nonlocal calls
            calls += 1
            if calls == 1:
                raise RuntimeError("database temporarily unavailable")
            loop.call_soon_threadsafe(second_sweep.set)
            return {"usage_intervals": 1}

        task = asyncio.create_task(
            retention_loop(interval_seconds=0.01, job=job)
        )
        try:
            await asyncio.wait_for(second_sweep.wait(), timeout=1)
        finally:
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task
        assert calls == 2

    with caplog.at_level(logging.ERROR):
        asyncio.run(exercise_loop())

    assert "retention_sweep_failed" in caplog.text


def test_retention_loop_waits_for_running_sweep_before_shutdown():
    async def exercise_loop():
        job_started = threading.Event()
        allow_job_to_finish = threading.Event()
        job_finished = threading.Event()

        def job():
            job_started.set()
            if not allow_job_to_finish.wait(timeout=1):
                raise TimeoutError("test did not release retention job")
            job_finished.set()
            return {}

        task = asyncio.create_task(
            retention_loop(interval_seconds=0.01, job=job)
        )
        try:
            await asyncio.wait_for(asyncio.to_thread(job_started.wait), timeout=1)
            task.cancel()
            await asyncio.sleep(0.01)
            assert not task.done()
            allow_job_to_finish.set()
            with pytest.raises(asyncio.CancelledError):
                await task
            assert job_finished.is_set()
        finally:
            allow_job_to_finish.set()
            if not task.done():
                task.cancel()
                with pytest.raises(asyncio.CancelledError):
                    await task

    asyncio.run(exercise_loop())


def test_app_starts_and_stops_retention_task():
    with TestClient(app):
        task = next(iter(app.state.retention_tasks.values()))
        assert not task.done()

    assert task.cancelled()
