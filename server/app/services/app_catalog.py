"""Remove application names after usage expires, unless a policy still uses them."""
import json

from sqlalchemy.orm import Session

from server.app.models.entities import AppCatalog, Policy, UsageInterval


def prune_unused_apps(db: Session, owner_id: str | None = None) -> int:
    candidates = db.query(AppCatalog).filter(
        ~db.query(UsageInterval.id).filter(UsageInterval.app_id == AppCatalog.id).exists()
    )
    if owner_id is not None:
        candidates = candidates.filter(AppCatalog.owner_id == owner_id)
    apps = candidates.all()
    if not apps:
        return 0
    referenced = set()
    seen_devices = set()
    for device_id, document in db.query(Policy.device_id, Policy.document_json).order_by(
        Policy.device_id, Policy.version.desc()
    ):
        if device_id in seen_devices:
            continue
        seen_devices.add(device_id)
        referenced.update(item['app_id'] for item in json.loads(document)['policy'].get('apps', []))
    deleted = 0
    for app in apps:
        if app.id not in referenced:
            db.delete(app)
            deleted += 1
    db.flush()
    return deleted
