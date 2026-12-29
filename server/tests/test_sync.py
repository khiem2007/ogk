import json
from collections.abc import Iterator
from datetime import datetime, timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from agent.sync.outbox import EventOutbox

from server.app.auth.security import hash_device_token, utc_now
from server.app.db.session import get_db_session
from server.app.main import app
from server.app.services.ingest import connection_state
from server.app.models.entities import (
    Child,
    Device,
    DeviceAuthCredential,
    DeviceEvent,
    UsageInterval,
    User,
)


PARENT_ID = "11111111-1111-1111-1111-111111111111"
CHILD_ID = "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"
DEVICE_ID = "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb"
CREDENTIAL_ID = "cccccccc-cccc-cccc-cccc-cccccccccccc"
ACCESS_TOKEN = "test-device-access-token"


@pytest.fixture
def sync_api(
    migrated_sqlite: tuple[Engine, sessionmaker[Session]],
) -> Iterator[tuple[TestClient, sessionmaker[Session]]]:
    _, TestSession = migrated_sqlite
    now = utc_now()
    db = TestSession()
    db.add(User(id=PARENT_ID, email="sync-parent@example.test", password_hash="hash", role="parent", created_at=now))
    db.flush()
    db.add(Child(id=CHILD_ID, owner_id=PARENT_ID, display_name="Test child", timezone="Asia/Ho_Chi_Minh"))
    db.add(Device(
        id=DEVICE_ID,
        child_id=CHILD_ID,
        name="Test device",
        token_hash=hash_device_token(ACCESS_TOKEN),
        last_seen_at=None,
        applied_policy_version=0,
        revoked_at=None,
    ))
    db.flush()
    db.add(DeviceAuthCredential(
        id=CREDENTIAL_ID,
        device_id=DEVICE_ID,
        access_expires_at=now + timedelta(minutes=15),
        refresh_expires_at=now + timedelta(days=30),
        revoked_at=None,
        created_at=now,
    ))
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
        yield client, TestSession
    app.dependency_overrides.clear()


def auth_headers() -> dict[str, str]:
    return {"Authorization": f"Bearer {ACCESS_TOKEN}"}


def test_observed_executable_is_named_deduplicated_and_scoped_to_family(sync_api):
    from server.app.models.entities import AppCatalog
    from server.app.api.reports import _build_report
    client, sessions = sync_api
    event = usage_event(str(uuid4()))
    event['payload'].update(executable_name='NOTEPAD.EXE', category='education')
    for _ in range(2):
        response = client.post('/api/v1/agent/events/batch', headers=auth_headers(), json={'events': [event]})
        assert response.status_code == 200
    with sessions() as db:
        catalog = db.query(AppCatalog).one()
        assert catalog.owner_id == PARENT_ID
        assert catalog.display_name == 'notepad.exe'
        assert catalog.normalized_path is None
        assert catalog.category == 'other'  # Agent cannot assign trusted policy categories.
        assert db.query(UsageInterval).count() == 1
        report = _build_report(db, db.get(Device, DEVICE_ID), db.get(Child, CHILD_ID), datetime(2026, 11, 27), datetime(2026, 11, 28))
        assert report['top_10_apps'] == [{'app': 'notepad.exe', 'category': 'other', 'seconds': 60}]


@pytest.mark.parametrize('name', [r'C:\Users\Child\secret.exe', '../secret.exe', 'Document title', 'a\n.exe', '', None])
def test_usage_rejects_private_paths_and_invalid_executable_names(sync_api, name):
    client, sessions = sync_api
    event = usage_event(str(uuid4()))
    event['payload']['executable_name'] = name
    response = client.post('/api/v1/agent/events/batch', headers=auth_headers(), json={'events': [event]})
    assert response.status_code == 422
    with sessions() as db:
        assert db.query(UsageInterval).count() == 0


def test_usage_cannot_reference_other_family_app(sync_api):
    from server.app.models.entities import AppCatalog
    client, sessions = sync_api
    app_id, owner_id = str(uuid4()), str(uuid4())
    with sessions() as db:
        db.add(User(id=owner_id, email='other@example.test', password_hash='hash', role='parent', created_at=utc_now()))
        db.flush()
        db.add(AppCatalog(id=app_id, owner_id=owner_id, display_name='Secret app', normalized_exe_name='secret.exe', category='other'))
        db.commit()
    event = usage_event(str(uuid4()))
    event['payload']['app_id'] = app_id
    assert client.post('/api/v1/agent/events/batch', headers=auth_headers(), json={'events': [event]}).status_code == 422


def usage_event(event_id: str) -> dict[str, object]:
    return {
        "schema_version": 1,
        "event_id": event_id,
        "boot_id": str(uuid4()),
        "sequence": 7,
        "observed_at": "2026-11-27T10:00:00Z",
        "event_type": "usage.interval",
        "payload": {
            "started_at": "2026-11-27T09:59:00Z",
            "ended_at": "2026-11-27T10:00:00Z",
            "active_seconds": 60,
            "telemetry_quality": "measured",
        },
    }


def test_heartbeat_updates_last_seen_and_requires_valid_device(
    sync_api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, TestSession = sync_api

    unauthorized = client.post("/api/v1/agent/heartbeat", json={"applied_policy_version": 1})
    assert unauthorized.status_code == 401

    response = client.post(
        "/api/v1/agent/heartbeat",
        headers=auth_headers(),
        json={"applied_policy_version": 1, "agent_version": "1.0.0", "health": {"offline": False}},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["desired_policy_version"] == 0
    assert body["connection_state"] == "online"
    assert body["server_time"].endswith("Z")

    db = TestSession()
    device = db.get(Device, DEVICE_ID)
    assert device is not None
    assert device.last_seen_at is not None
    assert device.applied_policy_version == 1
    db.close()


def test_event_batch_lost_ack_retry_is_idempotent(
    sync_api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, TestSession = sync_api
    event_id = str(uuid4())

    first = client.post(
        "/api/v1/agent/events/batch",
        headers=auth_headers(),
        json={"events": [usage_event(event_id)]},
    )
    assert first.status_code == 200
    assert first.json()["accepted_count"] == 1
    assert first.json()["replayed_count"] == 0
    assert first.json()["acknowledged_event_ids"] == [event_id]

    replay = client.post(
        "/api/v1/agent/events/batch",
        headers=auth_headers(),
        json={"events": [usage_event(event_id)]},
    )
    assert replay.status_code == 200
    assert replay.json()["accepted_count"] == 0
    assert replay.json()["replayed_count"] == 1

    db = TestSession()
    assert db.query(UsageInterval).filter_by(device_id=DEVICE_ID, event_id=event_id).count() == 1
    db.close()


def test_agent_outbox_retries_lost_ack_against_real_api(
    sync_api: tuple[TestClient, sessionmaker[Session]], tmp_path,
) -> None:
    client, TestSession = sync_api
    event_id = str(uuid4())
    outbox = EventOutbox(tmp_path / "outbox.db")
    outbox.enqueue(usage_event(event_id))
    # Server commits the event, but the agent loses the HTTP response.
    first = client.post("/api/v1/agent/events/batch", headers=auth_headers(), json={"events": outbox.pending()})
    assert first.status_code == 200

    class TestTransport:
        def request(self, method, path, *, body=None, headers=None):
            response = client.request(method, path, content=body, headers=headers)
            return response.status_code, dict(response.headers), response.content

    assert outbox.flush(TestTransport(), ACCESS_TOKEN) == 1
    assert outbox.pending() == []
    db = TestSession()
    assert db.query(UsageInterval).filter_by(device_id=DEVICE_ID, event_id=event_id).count() == 1
    db.close()
    outbox.close()


def test_event_batch_normalizes_non_utc_timestamps(
    sync_api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, TestSession = sync_api
    event = usage_event(str(uuid4()))
    event["observed_at"] = "2026-11-27T17:00:00+07:00"
    event["payload"] = {
        "started_at": "2026-11-27T16:59:00+07:00",
        "ended_at": "2026-11-27T17:00:00+07:00",
        "active_seconds": 60,
        "telemetry_quality": "measured",
    }
    blocked_event = usage_event(str(uuid4()))
    blocked_event["event_type"] = "app.blocked"
    blocked_event["observed_at"] = "2026-11-27T17:00:00+07:00"
    blocked_event["payload"] = {
        "rule_id": str(uuid4()),
        "reason_code": "APP_BLOCKED",
        "subject_type": "app",
    }

    response = client.post(
        "/api/v1/agent/events/batch",
        headers=auth_headers(),
        json={"events": [event, blocked_event]},
    )
    assert response.status_code == 200

    db = TestSession()
    interval = db.query(UsageInterval).filter_by(event_id=event["event_id"]).one()
    assert interval.start_utc == datetime(2026, 11, 27, 9, 59)
    assert interval.end_utc == datetime(2026, 11, 27, 10, 0)
    blocked = db.query(DeviceEvent).filter_by(event_id=blocked_event["event_id"]).one()
    assert blocked.observed_at == datetime(2026, 11, 27, 10, 0)
    db.close()


def test_event_batch_rejects_invalid_payload_without_commit(
    sync_api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, TestSession = sync_api
    invalid = usage_event(str(uuid4()))
    invalid["payload"] = {"started_at": "2026-11-27T10:00:00Z", "ended_at": "2026-11-27T09:59:00Z", "active_seconds": 60, "telemetry_quality": "measured"}

    response = client.post(
        "/api/v1/agent/events/batch",
        headers=auth_headers(),
        json={"events": [invalid]},
    )
    assert response.status_code == 422

    db = TestSession()
    assert db.query(UsageInterval).count() == 0
    assert db.query(DeviceEvent).count() == 0
    db.close()


def test_event_batch_duplicate_in_same_request_is_acknowledged_once(
    sync_api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, TestSession = sync_api
    event_id = str(uuid4())

    response = client.post(
        "/api/v1/agent/events/batch",
        headers=auth_headers(),
        json={"events": [usage_event(event_id), usage_event(event_id)]},
    )
    assert response.status_code == 200
    assert response.json()["accepted_count"] == 1
    assert response.json()["replayed_count"] == 1

    db = TestSession()
    assert db.query(UsageInterval).filter_by(device_id=DEVICE_ID, event_id=event_id).count() == 1
    db.close()


def test_connection_state_uses_180_second_threshold() -> None:
    now = utc_now()
    assert connection_state(now - timedelta(seconds=180), now) == "online"
    assert connection_state(now - timedelta(seconds=181), now) == "lost"
    assert connection_state(None, now) == "unknown"


def test_event_batch_has_fixed_upper_bound(
    sync_api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, _ = sync_api
    events = [usage_event(str(uuid4())) for _ in range(101)]
    response = client.post("/api/v1/agent/events/batch", headers=auth_headers(), json={"events": events})
    assert response.status_code == 422


@pytest.mark.parametrize("domain,expected", [("example.org", 200), ("sub.example.org", 422),
                                            ("https://example.org/", 422), ("127.0.0.1", 422)])
def test_block_event_domain_boundary(sync_api, domain, expected):
    client, _ = sync_api
    event = usage_event(str(uuid4()))
    event.update(event_type="domain.blocked", payload={"subject_type": "domain",
        "reason_code": "DOMAIN_BLOCKED", "rule_id": str(uuid4()), "domain": domain})
    response = client.post("/api/v1/agent/events/batch", headers=auth_headers(), json={"events": [event]})
    assert response.status_code == expected


def test_all_nine_spec_activity_event_types_and_nt2_subject_validation(sync_api):
    client, sessions = sync_api
    boot_id = str(uuid4())
    spec_samples = [
        ("app_start", "notepad.exe", 0),
        ("app_stop", "notepad.exe", 120),
        ("domain_query", "hcm.edu.vn", 0),
        ("blocked_app", "game.exe", 0),
        ("blocked_domain", "example.org", 0),
        ("quota_warning", "WARNING_5M", 0),
        ("locked", "OUTSIDE_SCHEDULE", 0),
        ("unlock_request", "TIME_EXTENSION", 0),
        ("override_granted", "EXTRA_15M", 900),
    ]
    events = [
        {
            "schema_version": 1,
            "event_id": str(uuid4()),
            "boot_id": boot_id,
            "sequence": idx + 1,
            "observed_at": "2026-12-29T08:00:00Z",
            "event_type": event_type,
            "payload": {"subject": subject, "duration_sec": dur, "policy_id": "v1"},
        }
        for idx, (event_type, subject, dur) in enumerate(spec_samples)
    ]

    first = client.post("/api/v1/agent/events/batch", headers=auth_headers(), json={"events": events})
    assert first.status_code == 200
    assert first.json()["accepted_count"] == 9
    assert first.json()["replayed_count"] == 0

    # Offline retry with the same UUIDs must not duplicate stored activity records.
    replay = client.post("/api/v1/agent/events/batch", headers=auth_headers(), json={"events": events})
    assert replay.status_code == 200
    assert replay.json()["accepted_count"] == 0
    assert replay.json()["replayed_count"] == 9

    with sessions() as db:
        rows = db.query(DeviceEvent).filter_by(device_id=DEVICE_ID).all()
        assert len(rows) == 9
        for row in rows:
            record = json.loads(row.payload_json)
            assert set(record) == {"ts", "device_id", "child_id", "type", "subject", "duration_sec", "policy_id"}
            assert record["device_id"] == DEVICE_ID
            assert record["child_id"] == CHILD_ID

    # NT2 violations (URL, file path, subdomain, window title, extra key) must all be rejected.
    bad_cases = [
        ("domain_query", {"subject": "https://example.org/private", "duration_sec": 0}),
        ("domain_query", {"subject": "sub.example.org", "duration_sec": 0}),
        ("blocked_app", {"subject": r"C:\Users\Child\game.exe", "duration_sec": 0}),
        ("app_start", {"subject": "Secret Window Title", "duration_sec": 0}),
        ("domain_query", {"subject": "example.org", "duration_sec": 0, "url": "https://example.org/"}),
    ]
    for bad_type, bad_payload in bad_cases:
        res = client.post(
            "/api/v1/agent/events/batch",
            headers=auth_headers(),
            json={"events": [{
                "schema_version": 1,
                "event_id": str(uuid4()),
                "boot_id": boot_id,
                "sequence": 99,
                "observed_at": "2026-12-29T08:05:00Z",
                "event_type": bad_type,
                "payload": bad_payload,
            }]},
        )
        assert res.status_code == 422
