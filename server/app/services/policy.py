"""Policy snapshot persistence and signing helpers."""

from __future__ import annotations

import json
import os
import uuid
from datetime import datetime
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from contracts.policy_signing import (
    decode_private_key,
    sign_policy_snapshot,
    validate_policy_key_id,
    validate_policy_snapshot,
)
from server.app.auth.security import utc_now
from server.app.models.entities import AuditLog, Child, Device, Policy


class PolicyVersionConflict(Exception):
    def __init__(self, current_version: int) -> None:
        """Lưu version policy hiện tại để route trả conflict kèm trạng thái server mới nhất."""
        self.current_version = current_version
        super().__init__("policy version does not match expected version")


def load_signing_material() -> tuple[str, bytes]:
    """Đọc key ID và private key từ environment, xác thực ID rồi giải mã seed Ed25519."""
    key_id = os.getenv("OGK_POLICY_SIGNING_KEY_ID", "").strip()
    encoded_key = os.getenv("OGK_POLICY_SIGNING_PRIVATE_KEY", "")
    if not key_id or not encoded_key:
        raise ValueError("policy signing key ID and private key must be configured")
    validate_policy_key_id(key_id)
    return key_id, decode_private_key(encoded_key)


def get_owned_device(db: Session, *, device_id: str, owner_id: str) -> Device | None:
    """Tra device qua quan hệ child.owner_id để chỉ trả thiết bị thuộc parent được chỉ định."""
    return (
        db.query(Device)
        .join(Child, Child.id == Device.child_id)
        .filter(Device.id == device_id, Child.owner_id == owner_id)
        .first()
    )


def get_current_policy(db: Session, *, device_id: str) -> Policy | None:
    """Lấy snapshot policy có version cao nhất của device mà không sửa các version lịch sử."""
    return db.execute(
        select(Policy)
        .where(Policy.device_id == device_id)
        .order_by(Policy.version.desc())
        .limit(1)
    ).scalar_one_or_none()


def _format_slots(slots: Any) -> list[str]:
    """Chuẩn hóa danh sách khung giờ thành chuỗi gọn để ghi vào nhật ký kiểm toán."""
    if not isinstance(slots, list):
        return []
    formatted: list[str] = []
    for slot in slots:
        if isinstance(slot, dict):
            formatted.append(f"{slot.get('day_of_week')}:{slot.get('start')}-{slot.get('end')}")
    return sorted(formatted)


def summarize_policy_for_audit(policy_doc: dict[str, Any]) -> dict[str, Any]:
    """Tạo bản tóm tắt cấu trúc policy gọn và không chứa bí mật để lưu before/after trong AuditLog."""
    raw_quotas = policy_doc.get("quotas") if isinstance(policy_doc.get("quotas"), dict) else {}
    raw_cat_quotas = (
        raw_quotas.get("category_daily_seconds")
        if isinstance(raw_quotas.get("category_daily_seconds"), dict)
        else {}
    )
    quotas: dict[str, Any] = {
        "total_daily_seconds": raw_quotas.get("total_daily_seconds"),
        "category_daily_seconds": {k: raw_cat_quotas[k] for k in sorted(raw_cat_quotas)},
    }
    if "weekend_daily_seconds" in raw_quotas:
        quotas["weekend_daily_seconds"] = raw_quotas.get("weekend_daily_seconds")

    raw_apps = policy_doc.get("apps") if isinstance(policy_doc.get("apps"), list) else []
    apps = sorted(
        (
            {
                "executable_name": str(app.get("executable_name", "")),
                "category": str(app.get("category", "")),
                "decision": str(app.get("decision", "")),
                "has_sha256": bool(app.get("executable_sha256")),
            }
            for app in raw_apps
            if isinstance(app, dict)
        ),
        key=lambda item: (item["executable_name"].lower(), item["decision"], item["category"]),
    )

    raw_domains = policy_doc.get("domains") if isinstance(policy_doc.get("domains"), dict) else {}
    raw_cat_rules = raw_domains.get("category_rules") if isinstance(raw_domains.get("category_rules"), list) else []
    category_rules = {
        str(rule.get("category", "")): str(rule.get("decision", ""))
        for rule in sorted(
            (r for r in raw_cat_rules if isinstance(r, dict)),
            key=lambda item: str(item.get("category", "")),
        )
    }
    domains = {
        "mode": raw_domains.get("mode"),
        "safesearch_enabled": bool(raw_domains.get("safesearch_enabled", False)),
        "hard_block": sorted(str(d) for d in raw_domains.get("hard_block", []) if isinstance(d, str)),
        "explicit_allow": sorted(str(d) for d in raw_domains.get("explicit_allow", []) if isinstance(d, str)),
        "restricted_schedule": _format_slots(raw_domains.get("restricted_schedule", [])),
        "category_rules": category_rules,
    }

    return {
        "timezone": policy_doc.get("timezone"),
        "idle_threshold_seconds": policy_doc.get("idle_threshold_seconds"),
        "manual_lock": bool(policy_doc.get("manual_lock", False)),
        "quotas": quotas,
        "schedule": _format_slots(policy_doc.get("schedule", [])),
        "apps": apps,
        "domains": domains,
    }


def build_policy_audit_diff(
    previous_policy: dict[str, Any] | None,
    new_policy: dict[str, Any],
    *,
    previous_version: int,
    new_version: int,
) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    """Tạo cặp (before, after) thể hiện rõ phiên bản và các trường chính sách cũ/mới đã thay đổi."""
    new_summary = summarize_policy_for_audit(new_policy)
    if previous_policy is None or previous_version <= 0:
        return None, {"policy_version": new_version, **new_summary}

    old_summary = summarize_policy_for_audit(previous_policy)
    before: dict[str, Any] = {"policy_version": previous_version}
    after: dict[str, Any] = {"policy_version": new_version}
    for key in sorted(set(old_summary) | set(new_summary)):
        old_val = old_summary.get(key)
        new_val = new_summary.get(key)
        if old_val == new_val:
            continue
        if isinstance(old_val, dict) and isinstance(new_val, dict):
            sub_before: dict[str, Any] = {}
            sub_after: dict[str, Any] = {}
            for sub_key in sorted(set(old_val) | set(new_val)):
                if old_val.get(sub_key) != new_val.get(sub_key):
                    if sub_key in old_val:
                        sub_before[sub_key] = old_val[sub_key]
                    if sub_key in new_val:
                        sub_after[sub_key] = new_val[sub_key]
            if sub_before or sub_after:
                before[key] = sub_before
                after[key] = sub_after
        else:
            before[key] = old_val
            after[key] = new_val
    return before, after


def create_policy_snapshot(
    db: Session,
    *,
    device: Device,
    created_by: str,
    expected_version: int,
    policy: dict[str, Any],
    key_id: str,
    private_key: bytes,
    acquire_write_lock: bool = True,
    ip_address: str | None = None,
) -> dict[str, Any]:
    """Khóa ghi nếu cần, so version kỳ vọng, validate/ký snapshot mới và thêm policy cùng audit vào transaction."""
    if acquire_write_lock and db.get_bind().dialect.name == "sqlite":
        db.connection().exec_driver_sql("BEGIN IMMEDIATE")

    locked_device = db.execute(
        select(Device).where(Device.id == device.id).with_for_update()
    ).scalar_one_or_none()
    if locked_device is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="DEVICE_NOT_FOUND")

    current = get_current_policy(db, device_id=device.id)
    current_version = current.version if current else 0
    if current_version != expected_version:
        raise PolicyVersionConflict(current_version)

    previous_policy: dict[str, Any] | None = None
    if current is not None:
        try:
            parsed_current = parse_policy_document(current.document_json)
            if isinstance(parsed_current.get("policy"), dict):
                previous_policy = parsed_current["policy"]
        except (json.JSONDecodeError, ValueError):
            previous_policy = None

    now = utc_now()
    snapshot = {
        "schema_version": 1,
        "device_id": device.id,
        "policy_version": current_version + 1,
        "issued_at": _rfc3339(now),
        "policy": policy,
    }
    validate_policy_snapshot({
        **snapshot,
        "signature": {
            "algorithm": "Ed25519",
            "key_id": key_id,
            "value": "A" * 86 + "==",
        },
    })
    signed_snapshot = sign_policy_snapshot(
        snapshot,
        key_id=key_id,
        private_key=private_key,
    )
    before_audit, after_audit = build_policy_audit_diff(
        previous_policy,
        policy,
        previous_version=current_version,
        new_version=current_version + 1,
    )
    db.add(Policy(
        id=str(uuid.uuid4()),
        device_id=device.id,
        version=current_version + 1,
        document_json=json.dumps(
            signed_snapshot,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ),
        created_by=created_by,
        created_at=now,
    ))
    db.add(AuditLog(
        id=str(uuid.uuid4()),
        actor_user_id=created_by,
        device_id=device.id,
        ip_address=ip_address,
        action="policy.updated",
        resource_type="policy",
        resource_id=f"{device.id}:{current_version + 1}",
        before_json=(
            json.dumps(before_audit, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
            if before_audit is not None
            else None
        ),
        after_json=json.dumps(
            after_audit,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        ),
        created_at=now,
    ))
    db.flush()
    return signed_snapshot


def initial_policy(timezone_name: str) -> dict[str, Any]:
    """Neutral starting policy. Parents explicitly choose restrictive rules."""
    return {
        "timezone": timezone_name, "idle_threshold_seconds": 300, "manual_lock": False,
        "schedule": [], "quotas": {"total_daily_seconds": 86400, "category_daily_seconds": {}},
        "apps": [], "domains": {"mode": "blocklist", "hard_block": [], "explicit_allow": [],
                                  "restricted_schedule": [], "category_rules": [], "safesearch_enabled": False},
    }


def parse_policy_document(document_json: str) -> dict[str, Any]:
    """Giải mã JSON policy đã lưu và từ chối giá trị gốc không phải object."""
    value = json.loads(document_json)
    if not isinstance(value, dict):
        raise ValueError("stored policy snapshot must be an object")
    return value


def _rfc3339(value: datetime) -> str:
    """Định dạng datetime naive UTC thành timestamp RFC 3339 với hậu tố Z."""
    return value.isoformat(timespec="seconds") + "Z"
