from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from server.app.api.auth import router as auth_router
from server.app.api.children import router as children_router
from server.app.api.commands import router as commands_router
from server.app.api.devices import router as devices_router
from server.app.api.policies import router as policies_router
from server.app.api.requests import router as requests_router
from server.app.api.sync import router as sync_router
from server.app.api.reports import router as reports_router
from server.app.config import (
    get_retention_enabled,
    get_retention_interval_seconds,
    validate_runtime_config,
)
from server.app.db.session import SessionLocal, verify_database_pragmas
from server.app.dashboard import mount_dashboard
from server.app.services.retention import RetentionScheduler


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    """Xác thực cấu hình lúc khởi động và duy trì tác vụ nền dọn dữ liệu 90 ngày (F3.3)."""
    validate_runtime_config()
    scheduler = RetentionScheduler(
        SessionLocal,
        interval_seconds=get_retention_interval_seconds(),
        enabled=get_retention_enabled(),
    )
    application.state.retention_scheduler = scheduler
    await scheduler.start()
    try:
        yield
    finally:
        await scheduler.stop()


app = FastAPI(title="OpenGuard Kids Server", version="0.1.0", lifespan=lifespan)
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
    """Cung cấp endpoint health cùng các pragma DB và trạng thái tác vụ dọn dữ liệu 90 ngày."""
    scheduler = getattr(app.state, "retention_scheduler", None)
    return {
        "status": "ok",
        "database": verify_database_pragmas(),
        "retention": scheduler.status() if isinstance(scheduler, RetentionScheduler) else None,
    }


# Keep API routes ahead of the static mount; unknown endpoints still return 404.
mount_dashboard(app)
