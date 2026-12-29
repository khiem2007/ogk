import json
import uuid
from datetime import datetime, timezone
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session
from contracts.telemetry import (
    SPEC_ACTIVITY_EVENT_TYPES,
    executable_basename,
    report_domain,
    validate_activity_subject,
)

from server.app.auth.agent import get_current_device
from server.app.auth.security import utc_now
from server.app.db.session import get_db_session
from server.app.models.entities import AppCatalog, Child, Device, DeviceEvent, UsageInterval
from server.app.services.ingest import begin_write_transaction, connection_state
from server.app.services.policy import get_current_policy


router = APIRouter()
MAX_EVENT_BATCH = 100


class HeartbeatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    applied_policy_version: int = Field(default=0, ge=0)
    agent_version: str = Field(default="unknown", min_length=1, max_length=64)
    health: dict[str, Any] = Field(default_factory=dict, max_length=8)


class HeartbeatResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    server_time: str
    desired_policy_version: int
    connection_state: Literal["online"]


class EventEnvelope(BaseModel):
    model_config = ConfigDict(extra="forbid")
    schema_version: Literal[1]
    event_id: str = Field(min_length=36, max_length=36)
    boot_id: str = Field(min_length=36, max_length=36)
    sequence: int = Field(ge=0)
    observed_at: datetime
    event_type: Literal[
        "usage.interval",
        "app.blocked",
        "domain.blocked",
        "telemetry.gap",
        "app_start",
        "app_stop",
        "domain_query",
        "blocked_app",
        "blocked_domain",
        "quota_warning",
        "locked",
        "unlock_request",
        "override_granted",
    ]
    payload: dict[str, Any]


class EventBatchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    events: list[EventEnvelope] = Field(min_length=1, max_length=MAX_EVENT_BATCH)


class EventBatchResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    acknowledged_event_ids: list[str]
    accepted_count: int
    replayed_count: int
    server_time: str


def _parse_uuid(value: str, field: str) -> str:
    """Chuẩn hóa trường UUID thành dạng chuẩn hoặc trả lỗi 422 nêu tên trường bị sai."""
    try:
        parsed = str(uuid.UUID(value))
    except (ValueError, AttributeError) as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=f"INVALID_{field.upper()}") from exc
    return parsed


def _validate_payload(event: EventEnvelope) -> dict[str, Any]:
    """Kiểm tra loại event, tập khóa cho phép, kiểu dữ liệu, mốc thời gian và giới hạn nghiệp vụ của payload."""
    payload = event.payload
    try:
        if event.event_type == "usage.interval":
            required = {"started_at", "ended_at", "active_seconds", "telemetry_quality"}
            if set(payload) - {"started_at", "ended_at", "active_seconds", "app_id", "executable_name", "category", "telemetry_quality"}:
                raise ValueError
            if not required.issubset(payload):
                raise ValueError
            start = datetime.fromisoformat(str(payload["started_at"]).replace("Z", "+00:00"))
            end = datetime.fromisoformat(str(payload["ended_at"]).replace("Z", "+00:00"))
            active = payload["active_seconds"]
            if not isinstance(active, int) or isinstance(active, bool) or not 1 <= active <= 86400:
                raise ValueError
            if end <= start:
                raise ValueError
            if payload["telemetry_quality"] not in {"measured", "estimated"}:
                raise ValueError
            if payload.get("category") not in {None, "education", "entertainment", "games", "other"}:
                raise ValueError
            if payload.get("app_id") is not None:
                payload["app_id"] = _parse_uuid(str(payload["app_id"]), "app_id")
            if "executable_name" in payload:
                payload["executable_name"] = executable_basename(payload["executable_name"])
            return payload

        if event.event_type in {"app.blocked", "domain.blocked"}:
            required = {"rule_id", "reason_code", "subject_type"}
            allowed = required | {"category"}
            if event.event_type == "domain.blocked" and "domain" in payload:
                payload["domain"] = report_domain(payload["domain"])
                allowed.add("domain")
            if set(payload) - allowed:
                raise ValueError
            if not required.issubset(payload):
                raise ValueError
            payload["rule_id"] = _parse_uuid(str(payload["rule_id"]), "rule_id")
            if payload["subject_type"] != event.event_type.split(".")[0]:
                raise ValueError
            expected_reason = "APP_BLOCKED" if event.event_type == "app.blocked" else "DOMAIN_BLOCKED"
            if payload["reason_code"] != expected_reason:
                raise ValueError
            if payload.get("category") not in {None, "education", "entertainment", "games", "other"}:
                raise ValueError
            return payload

        if event.event_type == "telemetry.gap":
            if set(payload) - {"started_at", "ended_at", "reason_code"}:
                raise ValueError
            if not {"started_at", "ended_at", "reason_code"}.issubset(payload):
                raise ValueError
            start = datetime.fromisoformat(str(payload["started_at"]).replace("Z", "+00:00"))
            end = datetime.fromisoformat(str(payload["ended_at"]).replace("Z", "+00:00"))
            if end <= start:
                raise ValueError
            if payload["reason_code"] not in {"HELPER_UNAVAILABLE", "SESSION_UNKNOWN", "CLOCK_SUSPECT", "SLEEP_GAP"}:
                raise ValueError
            return payload

        if event.event_type in SPEC_ACTIVITY_EVENT_TYPES:
            if set(payload) - {"subject", "duration_sec", "policy_id"}:
                raise ValueError
            if "subject" not in payload:
                raise ValueError
            subject = validate_activity_subject(event.event_type, payload["subject"])
            duration_sec = payload.get("duration_sec", 0)
            if not isinstance(duration_sec, int) or isinstance(duration_sec, bool) or not 0 <= duration_sec <= 86400:
                raise ValueError
            policy_id = payload.get("policy_id")
            if policy_id is not None:
                if not isinstance(policy_id, str) or not policy_id.strip() or len(policy_id.strip()) > 64:
                    raise ValueError
                policy_id = policy_id.strip()
            return {
                "subject": subject,
                "duration_sec": duration_sec,
                "policy_id": policy_id,
            }
    except (KeyError, TypeError, ValueError, OverflowError) as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="EVENT_PAYLOAD_INVALID") from exc
    raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="EVENT_PAYLOAD_INVALID")



def _utc_iso(value: datetime) -> str:
    """Chuyển timestamp event có timezone về chuỗi UTC kết thúc bằng Z."""
    if value.tzinfo is not None:
        return value.isoformat().replace("+00:00", "Z")
    return value.isoformat() + "Z"


def _db_datetime(value: datetime) -> datetime:
    """Đổi timestamp có timezone sang naive UTC trước khi ghi vào cột SQLite."""
    if value.tzinfo is not None:
        return value.astimezone(timezone.utc).replace(tzinfo=None)
    return value


def _resolve_usage_app(db: Session, device: Device, payload: dict) -> str | None:
    """Xác minh app thuộc catalog gia đình hoặc policy device, không tin owner ID do agent gửi."""
    child = db.get(Child, device.child_id)
    name = payload.get("executable_name")
    app_id = payload.get("app_id")
    if app_id:
        current = get_current_policy(db, device_id=device.id)
        rules = json.loads(current.document_json)["policy"].get("apps", []) if current else []
        rule = next((item for item in rules if item["app_id"] == app_id), None)
        app = db.get(AppCatalog, app_id)
        if app is not None:
            if app.owner_id != child.owner_id:
                raise HTTPException(status_code=422, detail="APP_ID_INVALID")
            if rule is not None and rule.get("category") and app.category != rule.get("category"):
                app.category = rule["category"]
                db.flush()
            return app.id
        if rule is None:
            raise HTTPException(status_code=422, detail="APP_ID_INVALID")
        name = executable_basename(rule["executable_name"])
        category = rule.get("category", "other")
    elif name:
        # The server assigns identity within the family, never from a supplied
        # owner ID. Observing an app does not authorize it in any policy.
        app_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"ogk-observed-app:{child.owner_id}:{name}"))
        app = db.get(AppCatalog, app_id)
        if app is not None:
            return app.id
        category = "other"
    else:
        return None
    db.add(AppCatalog(id=app_id, owner_id=child.owner_id, display_name=name,
                      normalized_exe_name=name, category=category))
    db.flush()
    return app_id


@router.post("/agent/heartbeat", response_model=HeartbeatResponse)
def heartbeat(
    payload: HeartbeatRequest,
    device: Device = Depends(get_current_device),
    db: Session = Depends(get_db_session),
) -> dict[str, object]:
    """Cập nhật heartbeat/version đã áp dụng rồi trả giờ server và version policy mong muốn."""
    begin_write_transaction(db)
    now = utc_now()
    device.last_seen_at = now
    device.applied_policy_version = payload.applied_policy_version
    current = get_current_policy(db, device_id=device.id)
    desired = current.version if current else 0
    db.add(device)
    db.commit()
    return {
        "server_time": _utc_iso(now),
        "desired_policy_version": desired,
        "connection_state": connection_state(now, now),
    }


@router.post("/agent/events/batch", response_model=EventBatchResponse)
def ingest_event_batch(
    payload: EventBatchRequest,
    device: Device = Depends(get_current_device),
    db: Session = Depends(get_db_session),
) -> dict[str, object]:
    """Kiểm tra tối đa 100 event, khử trùng theo device/event ID, commit rồi mới trả danh sách ACK."""
    begin_write_transaction(db)
    now = utc_now()
    acknowledged: list[str] = []
    accepted = 0
    replayed = 0
    seen: set[str] = set()

    for event in payload.events:
        event.event_id = _parse_uuid(event.event_id, "event_id")
        event.boot_id = _parse_uuid(event.boot_id, "boot_id")
        normalized = _validate_payload(event)

        if event.event_id in seen:
            replayed += 1
            acknowledged.append(event.event_id)
            continue

        existing_usage = db.query(UsageInterval).filter_by(device_id=device.id, event_id=event.event_id).first()
        existing_event = db.query(DeviceEvent).filter_by(device_id=device.id, event_id=event.event_id).first()
        if existing_usage is not None or existing_event is not None:
            replayed += 1
            acknowledged.append(event.event_id)
            seen.add(event.event_id)
            continue

        if event.event_type == "usage.interval":
            app_id = _resolve_usage_app(db, device, normalized)
            started = datetime.fromisoformat(str(normalized["started_at"]).replace("Z", "+00:00"))
            ended = datetime.fromisoformat(str(normalized["ended_at"]).replace("Z", "+00:00"))
            db.add(UsageInterval(
                id=str(uuid.uuid4()),
                event_id=event.event_id,
                device_id=device.id,
                start_utc=_db_datetime(started),
                end_utc=_db_datetime(ended),
                active_seconds=int(normalized["active_seconds"]),
                app_id=app_id,
                sequence=event.sequence,
                boot_id=event.boot_id,
            ))
        else:
            reason_code = normalized.get("reason_code")
            if event.event_type == "telemetry.gap":
                reason_code = str(normalized["reason_code"])
            stored_payload = normalized
            if event.event_type in SPEC_ACTIVITY_EVENT_TYPES:
                # F3.1: Store exact 7-field activity record (sync/dedup fields stay in envelope columns).
                stored_payload = {
                    "ts": _utc_iso(event.observed_at),
                    "device_id": device.id,
                    "child_id": device.child_id,
                    "type": event.event_type,
                    "subject": normalized["subject"],
                    "duration_sec": normalized["duration_sec"],
                    "policy_id": normalized["policy_id"],
                }
            db.add(DeviceEvent(
                id=str(uuid.uuid4()),
                event_id=event.event_id,
                device_id=device.id,
                event_type=event.event_type,
                observed_at=_db_datetime(event.observed_at),
                reason_code=str(reason_code) if reason_code is not None else None,
                payload_json=json.dumps(stored_payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False),
            ))

        seen.add(event.event_id)
        accepted += 1
        acknowledged.append(event.event_id)

    db.commit()
    return {
        "acknowledged_event_ids": acknowledged,
        "accepted_count": accepted,
        "replayed_count": replayed,
        "server_time": _utc_iso(now),
    }
