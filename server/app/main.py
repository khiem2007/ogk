import asyncio
import os
import threading
from weakref import WeakKeyDictionary

from fastapi import FastAPI

from server.app.api.auth import router as auth_router
from server.app.api.children import router as children_router
from server.app.api.commands import router as commands_router
from server.app.api.devices import router as devices_router
from server.app.api.policies import router as policies_router
from server.app.api.requests import router as requests_router
from server.app.api.sync import router as sync_router
from server.app.api.reports import router as reports_router
from server.app.config import validate_runtime_config
from server.app.db.encrypted import verify_encrypted_database
from server.app.db.session import get_engine, verify_database_pragmas
from server.app.dashboard import mount_dashboard
from server.app.services.retention_scheduler import retention_loop

app = FastAPI(title="OpenGuard Kids Server", version="0.1.0")
app.state.retention_tasks = WeakKeyDictionary()
_retention_tasks_lock = threading.Lock()
app.add_event_handler("startup", validate_runtime_config)


def verify_storage_encryption() -> None:
    if os.getenv("OGK_ENV", "development").strip().lower() in {"production", "prod"}:
        verify_encrypted_database(get_engine())


async def start_retention_scheduler() -> None:
    loop = asyncio.get_running_loop()
    with _retention_tasks_lock:
        if loop in app.state.retention_tasks:
            raise RuntimeError("retention scheduler is already running on this event loop")
        app.state.retention_tasks[loop] = asyncio.create_task(
            retention_loop(),
            name="ogk-retention",
        )


async def stop_retention_scheduler() -> None:
    with _retention_tasks_lock:
        task = app.state.retention_tasks.pop(asyncio.get_running_loop(), None)
    if task is None:
        return
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass


app.add_event_handler("startup", verify_storage_encryption)
app.add_event_handler("startup", start_retention_scheduler)
app.add_event_handler("shutdown", stop_retention_scheduler)
app.include_router(auth_router, prefix="/api/v1/auth")
app.include_router(auth_router, prefix="/auth")
app.include_router(devices_router, prefix="/api/v1")
app.include_router(children_router, prefix="/api/v1")
app.include_router(policies_router, prefix="/api/v1")
app.include_router(requests_router, prefix="/api/v1")
app.include_router(sync_router, prefix="/api/v1")
app.include_router(commands_router, prefix="/api/v1")
app.include_router(reports_router, prefix="/api/v1")


@app.get("/api/v1/health")
def health() -> dict[str, object]:
    """Cung cấp endpoint health cùng các pragma DB đang bật để kiểm tra ứng dụng và SQLite."""
    return {"status": "ok", "database": verify_database_pragmas()}


# Keep API routes ahead of the static mount; unknown endpoints still return 404.
mount_dashboard(app)
