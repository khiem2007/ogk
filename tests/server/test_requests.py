from collections.abc import Iterator
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from server.app.auth.security import hash_device_token, hash_password, utc_now
from server.app.db.session import get_db_session
from server.app.main import app
from server.app.models.entities import Child, Device, DeviceAuthCredential, Grant, Policy, Request, UsageInterval, User


PARENT_ID = "11111111-1111-1111-1111-111111111111"
CHILD_ID = "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"
DEVICE_ID = "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb"
REQUEST_ID = "cccccccc-cccc-cccc-cccc-cccccccccccc"
ACCESS_TOKEN = "request-test-access-token"


@pytest.fixture
def requests_api(migrated_sqlite) -> Iterator[tuple[TestClient, sessionmaker[Session]]]:
    _, TestSession = migrated_sqlite
    now = utc_now()
    db = TestSession()
    db.add(User(id=PARENT_ID, email="request-parent@example.test", password_hash=hash_password("correct horse battery"), role="parent", created_at=now))
    db.flush()
    db.add(Child(id=CHILD_ID, owner_id=PARENT_ID, display_name="Test child", timezone="Asia/Ho_Chi_Minh", age_band="6-11"))
    db.flush()
    db.add(Device(id=DEVICE_ID, child_id=CHILD_ID, name="Test device", token_hash=hash_device_token(ACCESS_TOKEN), last_seen_at=now, revoked_at=None))
    db.flush()
    db.add(DeviceAuthCredential(id="dddddddd-dddd-dddd-dddd-dddddddddddd", device_id=DEVICE_ID, access_expires_at=now + timedelta(minutes=15), refresh_expires_at=now + timedelta(days=30), revoked_at=None, created_at=now))
    db.commit()
    db.close()

    def override_db() -> Iterator[Session]:
        session = TestSession()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    app.dependency_overrides[get_db_session] = override_db
    with TestClient(app) as client:
        login = client.post("/api/v1/auth/login", json={"email":"request-parent@example.test", "password":"correct horse battery"})
        assert login.status_code == 200
        client.headers.update({"X-CSRF-Token": login.headers["X-CSRF-Token"]})
        yield client, TestSession
    app.dependency_overrides.clear()


def _child_local_date(now: datetime | None = None, tz_name: str = "Asia/Ho_Chi_Minh") -> str:
    value = now or utc_now()
    return value.replace(tzinfo=timezone.utc).astimezone(ZoneInfo(tz_name)).date().isoformat()


def _create_request(client: TestClient, *, request_id: str = REQUEST_ID, amount_seconds: int = 900, local_date: str | None = None) -> dict:
    now = utc_now()
    response = client.post("/api/v1/agent/requests", headers={"Authorization": f"Bearer {ACCESS_TOKEN}"}, json={
        "schema_version": 1,
        "request_id": request_id,
        "request_type": "time_extension",
        "created_at": now.isoformat().replace("+00:00", "Z"),
        "reason": "Xin thêm giờ học",
        "payload": {"amount_seconds": amount_seconds, "local_date": local_date or _child_local_date(now)},
    })
    assert response.status_code == 200
    return response.json()


def test_request_approve_creates_one_grant_and_reject(requests_api):
    client, TestSession = requests_api
    _create_request(client)

    approved = client.post(f"/api/v1/requests/{REQUEST_ID}/decision", json={"decision":"approved"})
    assert approved.status_code == 200
    assert approved.json()["status"] == "approved"
    assert approved.json()["grant"]["scope"]["amount_seconds"] == 900

    second = client.post(f"/api/v1/requests/{REQUEST_ID}/decision", json={"decision":"approved"})
    assert second.status_code == 409

    db = TestSession()
    assert db.query(Request).filter_by(id=REQUEST_ID).one().status == "approved"
    assert db.query(Grant).filter_by(request_id=REQUEST_ID).count() == 1
    db.close()


def test_request_replay_and_reject_no_grant(requests_api):
    client, TestSession = requests_api
    first = _create_request(client)
    replay = client.post("/api/v1/agent/requests", headers={"Authorization": f"Bearer {ACCESS_TOKEN}"}, json={
        "schema_version": 1,
        "request_id": REQUEST_ID,
        "request_type": "time_extension",
        "created_at": utc_now().isoformat().replace("+00:00", "Z"),
        "reason": "Xin thêm giờ học",
        "payload": {"amount_seconds": 900, "local_date": _child_local_date()},
    })
    assert replay.status_code == 200
    assert replay.json()["request_id"] == first["request_id"]

    rejected = client.post(f"/api/v1/requests/{REQUEST_ID}/decision", json={"decision":"rejected"})
    assert rejected.status_code == 200
    assert rejected.json()["grant"] is None

    db = TestSession()
    assert db.query(Grant).filter_by(request_id=REQUEST_ID).count() == 0
    db.close()


def test_time_extension_across_utc_midnight_and_when_daily_quota_exhausted(requests_api, monkeypatch):
    import json
    from uuid import uuid4
    from server.app.api import requests as requests_module

    client, TestSession = requests_api
    # 2026-12-13T18:17:00Z is Monday 2026-12-14 01:17 in Asia/Ho_Chi_Minh (+07:00)
    fixed_utc = datetime(2026, 12, 13, 18, 17, 0)
    monkeypatch.setattr(requests_module, "utc_now", lambda: fixed_utc)

    with TestSession() as db:
        db.add(Policy(
            id=str(uuid4()),
            device_id=DEVICE_ID,
            version=1,
            document_json=json.dumps({"policy": {"quotas": {"total_daily_seconds": 3600}, "manual_lock": False}}),
            created_by=PARENT_ID,
            created_at=fixed_utc,
        ))
        # Child has already used 100% of their 3600s daily quota on 2026-12-14 VN time.
        db.add(UsageInterval(
            id=str(uuid4()),
            event_id=str(uuid4()),
            device_id=DEVICE_ID,
            start_utc=datetime(2026, 12, 13, 17, 10, 0),
            end_utc=datetime(2026, 12, 13, 18, 10, 0),
            active_seconds=3600,
            app_id=None,
            sequence=1,
            boot_id=str(uuid4()),
        ))
        db.commit()

    # Local VN date 2026-12-14 must be accepted even though UTC is still 2026-12-13.
    req = _create_request(client, request_id=REQUEST_ID, amount_seconds=900, local_date="2026-12-14")
    assert req["payload"]["local_date"] == "2026-12-14"

    # Approving a time extension must succeed even when daily quota is fully exhausted!
    approved = client.post(f"/api/v1/requests/{REQUEST_ID}/decision", json={"decision": "approved"})
    assert approved.status_code == 200
    assert approved.json()["grant"]["scope"] == {"amount_seconds": 900, "local_date": "2026-12-14"}

    # Daily extension cap (14400s total) still prevents unbounded stacking.
    second_id = "eeeeeeee-eeee-eeee-eeee-eeeeeeeeeeee"
    _create_request(client, request_id=second_id, amount_seconds=14400, local_date="2026-12-14")
    over_cap = client.post(f"/api/v1/requests/{second_id}/decision", json={"decision": "approved"})
    assert over_cap.status_code == 409
    assert over_cap.json()["detail"]["code"] == "QUOTA_EXCEEDED"
    assert over_cap.json()["detail"]["remaining_seconds"] == 13500


def test_child_view_can_read_own_requests_only(requests_api):
    client, TestSession = requests_api
    _create_request(client)

    with TestSession() as db:
        other_parent = "22222222-2222-2222-2222-222222222222"
        other_child = "33333333-3333-3333-3333-333333333333"
        other_device = "44444444-4444-4444-4444-444444444444"
        other_request = "55555555-5555-5555-5555-555555555555"
        child_user = "66666666-6666-6666-6666-666666666666"
        now = utc_now()
        db.add(User(id=other_parent, email="other-req-parent@example.test", password_hash=hash_password("correct horse battery"), role="parent", created_at=now))
        db.add(User(id=child_user, email="req-child@example.test", password_hash=hash_password("correct horse battery"), role="child-view", child_id=CHILD_ID, created_at=now))
        db.flush()
        db.add(Child(id=other_child, owner_id=other_parent, display_name="Other", timezone="Asia/Ho_Chi_Minh"))
        db.flush()
        db.add(Device(id=other_device, child_id=other_child, name="Other PC"))
        db.flush()
        db.add(Request(id=other_request, device_id=other_device, request_type="false_positive", payload_json='{"domain":"example.test"}', reason="Other", status="pending", created_at=now))
        db.commit()

    with TestClient(app) as child_client:
        login = child_client.post("/api/v1/auth/login", json={"email": "req-child@example.test", "password": "correct horse battery"})
        assert login.status_code == 200
        child_client.headers.update({"X-CSRF-Token": login.headers["X-CSRF-Token"]})
        listed = child_client.get("/api/v1/requests")
        assert listed.status_code == 200
        assert [row["request_id"] for row in listed.json()] == [REQUEST_ID]
        denied = child_client.post(f"/api/v1/requests/{REQUEST_ID}/decision", json={"decision": "approved"})
        assert denied.status_code == 403
