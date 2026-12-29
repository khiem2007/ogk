import hmac
import json
import uuid
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import or_, update
from sqlalchemy.orm import Session

from server.app.auth.agent import get_current_device
from server.app.auth.dependencies import get_current_user, require_csrf
from server.app.auth.encryption import blind_index
from server.app.auth.network import get_client_ip
from server.app.auth.security import (
    enrollment_code_hash,
    hash_device_token,
    new_device_token,
    new_enrollment_code,
    utc_now,
)
from server.app.db.session import get_db_session
from server.app.services.policy import (get_current_policy, parse_policy_document,
    create_policy_snapshot, initial_policy, load_signing_material)
from server.app.services.quota import compute_device_time_status, effective_manual_lock
from server.app.models.entities import (
    AuditLog,
    Child,
    Command,
    Device,
    DeviceAuthCredential,
    DeviceRefreshToken,
    EnrollmentAttempt,
    EnrollmentCode,
    User,
)


router = APIRouter()

CODE_TTL = timedelta(minutes=10)
ACCESS_TTL = timedelta(minutes=15)
REFRESH_TTL = timedelta(days=30)
ATTEMPT_WINDOW = timedelta(minutes=15)
MAX_FAILED_ATTEMPTS = 5


class EnrollmentCodeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    child_id: str = Field(min_length=1, max_length=36)


class EnrollmentCodeResponse(BaseModel):
    code: str
    expires_at: str


class DeviceEnrollRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: str = Field(min_length=8, max_length=8, pattern=r"^[A-HJ-NP-Z2-9]{8}$")
    name: str = Field(min_length=1, max_length=255)
    windows_sid: str | None = Field(default=None, max_length=255)


class DeviceTokenResponse(BaseModel):
    device_id: str
    access_token: str
    access_expires_at: str
    refresh_token: str
    refresh_expires_at: str


class DeviceRefreshRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    refresh_token: str = Field(min_length=20, max_length=128)


class DeviceSummary(BaseModel):
    id: str
    child_id: str
    name: str
    last_seen_at: str | None
    revoked: bool
    windows_sid: str | None
    server_policy_version: int
    applied_policy_version: int | None
    manual_lock: bool
    remaining_seconds_today: int | None = None
    daily_remaining_seconds: int | None = None
    daily_quota_seconds_today: int | None = None
    extra_time_seconds_today: int = 0
    used_seconds_today: int = 0
    remaining_limit_source: str | None = None


def _client_ip(request: Request) -> str:
    """Lấy địa chỉ IP của yêu cầu để đếm giới hạn enrollment và ghi audit."""
    return (get_client_ip(request) or "unknown")[:45]


def _begin_write_transaction(db: Session) -> None:
    """Giữ quyền ghi SQLite trước khi consume mã và thay đổi nhiều bản ghi credential liên quan."""
    if db.get_bind().dialect.name == "sqlite":
        db.connection().exec_driver_sql("BEGIN IMMEDIATE")


def _peppered_code_hash(code: str) -> str:
    """Tạo verifier HMAC cho mã enrollment; trả 503 rõ ràng nếu pepper chưa được cấu hình."""
    try:
        return enrollment_code_hash(code)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="ENROLLMENT_UNAVAILABLE",
        ) from exc


def _audit(
    db: Session,
    *,
    actor_user_id: str | None,
    device_id: str | None,
    action: str,
    resource_type: str,
    resource_id: str,
    now,
    ip_address: str | None = None,
    before: dict | None = None,
    after: dict | None = None,
) -> None:
    """Thêm audit row không chứa secret để lưu lại hành động enrollment hoặc thay đổi device."""
    db.add(AuditLog(
        id=str(uuid.uuid4()),
        actor_user_id=actor_user_id,
        device_id=device_id,
        ip_address=ip_address,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        before_json=json.dumps(before, sort_keys=True, separators=(",", ":")) if before is not None else None,
        after_json=json.dumps(after, sort_keys=True, separators=(",", ":")) if after is not None else None,
        created_at=now,
    ))


def _check_enrollment_throttle(
    db: Session,
    ip_address: str,
    now,
) -> EnrollmentAttempt | None:
    """Từ chối IP còn trong thời gian khóa hoặc đặt lại bộ đếm khi cửa sổ thử sai đã hết."""
    attempt = db.get(EnrollmentAttempt, ip_address)
    if attempt and attempt.locked_until and attempt.locked_until > now:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="ENROLLMENT_RATE_LIMITED")
    if attempt and attempt.window_started_at + ATTEMPT_WINDOW <= now:
        attempt.failed_count = 0
        attempt.window_started_at = now
        attempt.locked_until = None
    return attempt


def _record_enrollment_failure(
    db: Session,
    *,
    attempt: EnrollmentAttempt | None,
    ip_address: str,
    candidates: list[EnrollmentCode],
    now,
) -> None:
    """Tăng số lần nhập sai, khóa IP khi đủ ngưỡng, commit bộ đếm rồi trả lỗi xác thực tương ứng."""
    if attempt is None:
        attempt = EnrollmentAttempt(
            ip_address=ip_address,
            failed_count=0,
            window_started_at=now,
            locked_until=None,
        )
        db.add(attempt)
    attempt.failed_count += 1
    if attempt.failed_count >= MAX_FAILED_ATTEMPTS:
        attempt.locked_until = now + ATTEMPT_WINDOW
    for candidate in candidates:
        if candidate.attempt_count < MAX_FAILED_ATTEMPTS:
            candidate.attempt_count += 1
    db.commit()
    if attempt.locked_until:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="ENROLLMENT_RATE_LIMITED")
    raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="ENROLLMENT_CODE_INVALID")


@router.post("/enrollment-codes", response_model=EnrollmentCodeResponse, status_code=status.HTTP_201_CREATED)
def create_enrollment_code(
    payload: EnrollmentCodeRequest,
    request: Request,
    user: User = Depends(get_current_user),
    _: None = Depends(require_csrf),
    db: Session = Depends(get_db_session),
) -> EnrollmentCodeResponse:
    """Tạo mã 8 ký tự, hạn 10 phút, dùng một lần và chỉ gắn với hồ sơ trẻ thuộc parent hiện tại."""
    if user.role != "parent":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="ROLE_FORBIDDEN")
    child = db.query(Child).filter(Child.id == payload.child_id, Child.owner_id == user.id).first()
    if child is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="CHILD_NOT_FOUND")

    now = utc_now()
    code = new_enrollment_code()
    code_record = EnrollmentCode(
        id=str(uuid.uuid4()),
        owner_id=user.id,
        child_id=child.id,
        code_hash=_peppered_code_hash(code),
        code_prefix=code[:4],
        expires_at=now + CODE_TTL,
        consumed_at=None,
        attempt_count=0,
    )
    db.add(code_record)
    _audit(
        db,
        actor_user_id=user.id,
        device_id=None,
        action="enrollment_code.created",
        resource_type="enrollment_code",
        resource_id=code_record.id,
        now=now,
        ip_address=_client_ip(request),
        before=None,
        after={
            "child_id": child.id,
            "code_prefix": code_record.code_prefix,
            "expires_at": code_record.expires_at.isoformat() + "Z",
        },
    )
    db.commit()
    return EnrollmentCodeResponse(code=code, expires_at=code_record.expires_at.isoformat() + "Z")


@router.post("/agent/enroll", response_model=DeviceTokenResponse, status_code=status.HTTP_201_CREATED)
def enroll_device(
    payload: DeviceEnrollRequest,
    request: Request,
    db: Session = Depends(get_db_session),
) -> DeviceTokenResponse:
    """Xác thực rồi consume mã trong cùng giao dịch tạo device/credential và policy ban đầu nếu cần."""
    _begin_write_transaction(db)
    now = utc_now()
    ip_address = _client_ip(request)
    attempt = _check_enrollment_throttle(db, ip_address, now)
    prefix = payload.code[:4]
    candidates = (
        db.query(EnrollmentCode)
        .filter(
            EnrollmentCode.code_prefix == prefix,
            EnrollmentCode.consumed_at.is_(None),
            EnrollmentCode.attempt_count < MAX_FAILED_ATTEMPTS,
        )
        .all()
    )
    expected_hash = _peppered_code_hash(payload.code)
    code_record = next(
        (
            candidate for candidate in candidates
            if candidate.expires_at > now
            and candidate.child_id is not None
            and hmac.compare_digest(candidate.code_hash, expected_hash)
        ),
        None,
    )
    if code_record is None:
        _record_enrollment_failure(
            db, attempt=attempt, ip_address=ip_address, candidates=candidates, now=now
        )

    child = db.query(Child).filter(
        Child.id == code_record.child_id,
        Child.owner_id == code_record.owner_id,
    ).first()
    if child is None:
        _record_enrollment_failure(
            db, attempt=attempt, ip_address=ip_address, candidates=[code_record], now=now
        )

    name = payload.name.strip()
    if not name:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="DEVICE_NAME_REQUIRED")

    windows_sid = payload.windows_sid.strip() if payload.windows_sid is not None else None
    if windows_sid == "":
        windows_sid = None
    windows_sid_hash = blind_index(windows_sid, purpose="device.windows_sid") if windows_sid is not None else None

    existing = None
    if windows_sid is not None:
        existing = db.query(Device).filter(Device.windows_sid_hash == windows_sid_hash).first()
        if existing is None:
            for candidate_device in db.query(Device).filter(Device.windows_sid.is_not(None)).all():
                if candidate_device.windows_sid == windows_sid:
                    existing = candidate_device
                    break
    if existing is not None and existing.child_id != child.id:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="WINDOWS_SID_ALREADY_ENROLLED")

    consumed = db.execute(
        update(EnrollmentCode)
        .where(
            EnrollmentCode.id == code_record.id,
            EnrollmentCode.consumed_at.is_(None),
            EnrollmentCode.expires_at > now,
            EnrollmentCode.attempt_count < MAX_FAILED_ATTEMPTS,
        )
        .values(consumed_at=now)
    )
    if consumed.rowcount != 1:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="ENROLLMENT_CODE_INVALID")
    code_record.consumed_at = now

    access_token = new_device_token()
    refresh_token = new_device_token()
    access_expires_at = now + ACCESS_TTL
    refresh_expires_at = now + REFRESH_TTL
    previous_device_state: dict | None = None
    if existing is None:
        device = Device(
            id=str(uuid.uuid4()),child_id=child.id,windows_sid=windows_sid,
            windows_sid_hash=windows_sid_hash,
            name=name,token_hash=hash_device_token(access_token),last_seen_at=now,
            applied_policy_version=None,revoked_at=None,
        )
    else:
        device=existing
        previous_device_state = {"name": device.name, "revoked": device.revoked_at is not None}
        previous=db.query(DeviceAuthCredential).filter_by(device_id=device.id).one_or_none()
        if previous is not None:
            # Cascade removes the former refresh-token family. Replaying an
            # old token must not revoke the freshly authorized enrollment.
            db.delete(previous)
            db.flush()
        device.name=name
        device.windows_sid=windows_sid
        device.windows_sid_hash=windows_sid_hash
        device.token_hash=hash_device_token(access_token)
        device.last_seen_at=now
        device.revoked_at=None
    credential = DeviceAuthCredential(
        id=str(uuid.uuid4()),
        device_id=device.id,
        access_expires_at=access_expires_at,
        refresh_expires_at=refresh_expires_at,
        revoked_at=None,
        created_at=now,
    )
    if attempt:
        attempt.failed_count = 0
        attempt.locked_until = None
    db.add_all([
        device,
        credential,
        DeviceRefreshToken(
            id=str(uuid.uuid4()),
            credential_id=credential.id,
            token_hash=hash_device_token(refresh_token),
            expires_at=refresh_expires_at,
            consumed_at=None,
            created_at=now,
        ),
    ])
    db.flush()
    if get_current_policy(db, device_id=device.id) is None:
        try:
            key_id, private_key = load_signing_material()
        except ValueError as exc:
            # The enrollment code and credentials roll back with this request.
            raise HTTPException(status_code=503, detail="POLICY_SIGNING_UNAVAILABLE") from exc
        create_policy_snapshot(db, device=device, created_by=child.owner_id,
            expected_version=0, policy=initial_policy(child.timezone),
            key_id=key_id, private_key=private_key, acquire_write_lock=False,
            ip_address=ip_address)
    _audit(
        db,
        actor_user_id=code_record.owner_id,
        device_id=device.id,
        action="device.reenrolled" if existing is not None else "device.enrolled",
        resource_type="device",
        resource_id=device.id,
        now=now,
        ip_address=ip_address,
        before=previous_device_state,
        after={"name": device.name, "child_id": child.id, "revoked": False},
    )
    db.commit()
    return DeviceTokenResponse(
        device_id=device.id,
        access_token=access_token,
        access_expires_at=access_expires_at.isoformat() + "Z",
        refresh_token=refresh_token,
        refresh_expires_at=refresh_expires_at.isoformat() + "Z",
    )


@router.post("/agent/refresh", response_model=DeviceTokenResponse)
def refresh_device_token(
    payload: DeviceRefreshRequest,
    db: Session = Depends(get_db_session),
) -> DeviceTokenResponse:
    """Đổi access/refresh token; nếu refresh token cũ bị dùng lại thì thu hồi credential liên quan."""
    _begin_write_transaction(db)
    now = utc_now()
    refresh_token = db.query(DeviceRefreshToken).filter(
        DeviceRefreshToken.token_hash == hash_device_token(payload.refresh_token)
    ).first()
    if refresh_token is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="REFRESH_TOKEN_INVALID")

    credential = db.get(DeviceAuthCredential, refresh_token.credential_id)
    device = db.get(Device, credential.device_id) if credential else None
    if credential is None or device is None or device.revoked_at is not None or credential.revoked_at is not None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="REFRESH_TOKEN_INVALID")
    if refresh_token.consumed_at is not None:
        credential.revoked_at = now
        db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="REFRESH_TOKEN_REUSED")
    if refresh_token.expires_at <= now or credential.refresh_expires_at <= now:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="REFRESH_TOKEN_EXPIRED")

    consumed = db.execute(
        update(DeviceRefreshToken)
        .where(
            DeviceRefreshToken.id == refresh_token.id,
            DeviceRefreshToken.consumed_at.is_(None),
            DeviceRefreshToken.expires_at > now,
        )
        .values(consumed_at=now)
    )
    if consumed.rowcount != 1:
        db.refresh(refresh_token)
        if refresh_token.consumed_at is not None:
            credential.revoked_at = now
            db.commit()
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="REFRESH_TOKEN_REUSED")
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="REFRESH_TOKEN_INVALID")

    access_token = new_device_token()
    next_refresh_token = new_device_token()
    access_expires_at = now + ACCESS_TTL
    credential.access_expires_at = access_expires_at
    device.token_hash = hash_device_token(access_token)
    db.add(DeviceRefreshToken(
        id=str(uuid.uuid4()),
        credential_id=credential.id,
        token_hash=hash_device_token(next_refresh_token),
        expires_at=credential.refresh_expires_at,
        consumed_at=None,
        created_at=now,
    ))
    db.commit()
    return DeviceTokenResponse(
        device_id=device.id,
        access_token=access_token,
        access_expires_at=access_expires_at.isoformat() + "Z",
        refresh_token=next_refresh_token,
        refresh_expires_at=credential.refresh_expires_at.isoformat() + "Z",
    )


@router.get("/devices", response_model=list[DeviceSummary])
def list_devices(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db_session),
) -> list[DeviceSummary]:
    """Liệt kê device người dùng được xem cùng version policy và trạng thái khóa hiện hành."""
    if user.role == "child-view":
        if user.child_id is None:
            return []
        rows = db.query(Device).filter(Device.child_id == user.child_id).all()
    elif user.role == "admin":
        rows = db.query(Device).all()
    else:
        rows = db.query(Device).join(Child, Child.id == Device.child_id).filter(Child.owner_id == user.id).all()
    summaries = []
    for device in rows:
        current = get_current_policy(db, device_id=device.id)
        child = db.get(Child, device.child_id)
        manual_lock = effective_manual_lock(db, device_id=device.id, current_policy=current)
        time_status = compute_device_time_status(
            db,
            device=device,
            child=child,
            current_policy=current,
            manual_lock=manual_lock,
        )
        summaries.append(DeviceSummary(
            id=device.id,
            child_id=device.child_id,
            name=device.name,
            last_seen_at=device.last_seen_at.isoformat() + "Z" if device.last_seen_at else None,
            revoked=device.revoked_at is not None,
            windows_sid=device.windows_sid,
            server_policy_version=current.version if current else 0,
            applied_policy_version=device.applied_policy_version,
            manual_lock=manual_lock,
            **time_status,
        ))
    return summaries


@router.post("/devices/{device_id}/revoke", status_code=status.HTTP_204_NO_CONTENT)
def revoke_device(
    device_id: str,
    request: Request,
    user: User = Depends(get_current_user),
    _: None = Depends(require_csrf),
    db: Session = Depends(get_db_session),
) -> Response:
    """Thu hồi device thuộc parent và credential để các bearer/refresh token của nó mất hiệu lực."""
    if user.role != "parent":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="ROLE_FORBIDDEN")
    device = (
        db.query(Device)
        .join(Child, Child.id == Device.child_id)
        .filter(Device.id == device_id, Child.owner_id == user.id)
        .first()
    )
    if device is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="DEVICE_NOT_FOUND")
    now = utc_now()
    was_revoked = device.revoked_at is not None
    device.revoked_at = now
    credential = db.query(DeviceAuthCredential).filter(DeviceAuthCredential.device_id == device.id).first()
    if credential:
        credential.revoked_at = now
    _audit(
        db,
        actor_user_id=user.id,
        device_id=device.id,
        action="device.revoked",
        resource_type="device",
        resource_id=device.id,
        now=now,
        ip_address=_client_ip(request),
        before={"name": device.name, "revoked": was_revoked},
        after={"name": device.name, "revoked": True},
    )
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/agent/me")
def agent_me(device: Device = Depends(get_current_device)) -> dict[str, str]:
    """Trả device ID được suy ra từ bearer token đã xác thực, không lấy ID từ request body."""
    return {"device_id": device.id}
