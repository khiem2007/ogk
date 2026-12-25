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
from server.app.db.session import verify_database_pragmas
from server.app.dashboard import mount_dashboard

app = FastAPI(title="OpenGuard Kids Server", version="0.1.0")
app.add_event_handler("startup", validate_runtime_config)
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
