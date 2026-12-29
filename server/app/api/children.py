"""Parent-owned child profiles; child-view may read only its own profile."""
import json
import uuid
from datetime import datetime
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy.orm import Session

from server.app.auth.dependencies import get_current_user, require_csrf
from server.app.auth.network import get_client_ip
from server.app.auth.security import utc_now
from server.app.db.session import get_db_session
from server.app.models.entities import AuditLog, Child, Device, TransparencyRecord, User
from server.app.services.ingest import begin_write_transaction
from server.app.services.policy import create_policy_snapshot, get_current_policy, load_signing_material

router = APIRouter()


class ChildCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    display_name: str = Field(min_length=1, max_length=255)
    age_band: Literal['6-8', '9-11', '12-14']
    timezone: str = Field(default='Asia/Ho_Chi_Minh', min_length=1, max_length=64)

    @field_validator('timezone')
    @classmethod
    def valid_timezone(cls, value):
        try:
            ZoneInfo(value)
        except (TypeError, ValueError, ZoneInfoNotFoundError) as exc:
            raise ValueError('Unknown timezone') from exc
        return value


class ChildPatch(ChildCreate):
    display_name: str | None = Field(default=None, min_length=1, max_length=255)
    age_band: Literal['6-8', '9-11', '12-14'] | None = None
    timezone: str | None = Field(default=None, min_length=1, max_length=64)
    consent_acknowledged_at: datetime | None = None


def child_summary(db: Session, child: Child) -> dict:
    record = db.query(TransparencyRecord).filter_by(child_id=child.id).order_by(TransparencyRecord.acknowledged_at.desc()).first()
    return dict(id=child.id, display_name=child.display_name, age_band=child.age_band,
                timezone=child.timezone, explanation_version=record.explanation_version if record else '1.0',
                consent_acknowledged_at=record.acknowledged_at.isoformat() + 'Z' if record else None)


def _audit(db, child, user, action, before=None, ip_address=None):
    db.add(AuditLog(id=str(uuid.uuid4()), actor_user_id=user.id, device_id=None,
                   ip_address=ip_address,
                   action=action, resource_type='child', resource_id=child.id,
                   before_json=json.dumps(before, sort_keys=True, separators=(',', ':')) if before is not None else None,
                   after_json=json.dumps({'display_name': child.display_name, 'timezone': child.timezone, 'age_band': child.age_band}, sort_keys=True, separators=(',', ':')),
                   created_at=utc_now()))


@router.post('/children', status_code=201)
def create_child(payload: ChildCreate, request: Request, user: User = Depends(get_current_user),
                 _: None = Depends(require_csrf), db: Session = Depends(get_db_session)):
    if user.role != 'parent':
        raise HTTPException(status_code=403, detail='ROLE_FORBIDDEN')
    child = Child(id=str(uuid.uuid4()), owner_id=user.id, **payload.model_dump())
    db.add(child)
    db.flush()
    _audit(db, child, user, 'child.created', ip_address=get_client_ip(request))
    db.commit()
    return child_summary(db, child)


@router.patch('/children/{child_id}')
def update_child(child_id: str, payload: ChildPatch, request: Request, user: User = Depends(get_current_user),
                 _: None = Depends(require_csrf), db: Session = Depends(get_db_session)):
    if user.role != 'parent':
        raise HTTPException(status_code=403, detail='ROLE_FORBIDDEN')
    begin_write_transaction(db)
    child = db.query(Child).filter_by(id=child_id, owner_id=user.id).first()
    if child is None:
        raise HTTPException(status_code=404, detail='CHILD_NOT_FOUND')
    changes = payload.model_dump(exclude_unset=True)
    if not changes or any(value is None for value in changes.values()):
        raise HTTPException(status_code=422, detail='CHILD_PATCH_INVALID')
    client_ip = get_client_ip(request)
    before = {'display_name': child.display_name, 'timezone': child.timezone, 'age_band': child.age_band}
    new_zone = changes.get('timezone')
    if new_zone and new_zone != child.timezone:
        devices = db.query(Device).filter_by(child_id=child.id).all()
        for device in devices:
            current = get_current_policy(db, device_id=device.id)
            if current:
                try:
                    key_id, key = load_signing_material()
                except ValueError as exc:
                    raise HTTPException(status_code=503, detail='POLICY_SIGNING_UNAVAILABLE') from exc
                policy = json.loads(current.document_json)['policy']
                policy['timezone'] = new_zone
                create_policy_snapshot(db, device=device, created_by=user.id, expected_version=current.version,
                                       policy=policy, key_id=key_id, private_key=key, acquire_write_lock=False,
                                       ip_address=client_ip)
    for field in ('display_name', 'age_band', 'timezone'):
        if field in changes:
            setattr(child, field, changes[field])
    if 'consent_acknowledged_at' in changes:
        db.add(TransparencyRecord(id=str(uuid.uuid4()), child_id=child.id,
                                  explanation_version='1.0', acknowledged_at=utc_now()))
    _audit(db, child, user, 'child.updated', before=before, ip_address=client_ip)
    db.commit()
    return child_summary(db, child)
