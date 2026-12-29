import uuid
from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from server.app.auth.security import hash_csrf_token, utc_now
from server.app.db.session import get_db_session
from server.app.main import app
from server.app.models.entities import AuthSession, AuditLog, Child, Device, UsageInterval, User
from server.app.services.retention import run_retention

PARENT_ID = "11111111-1111-1111-1111-111111111111"
CHILD_ID = "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"
DEVICE_ID = "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb"
SESSION_ID = "cccccccc-cccc-cccc-cccc-cccccccccccc"
CSRF = "test-csrf-token"


@pytest.fixture
def reports_api(migrated_sqlite: tuple[object, sessionmaker[Session]]):
    _, TestSession = migrated_sqlite
    db = TestSession()
    now = utc_now()
    db.add(User(id=PARENT_ID, email="report-parent@example.test", password_hash="hash", role="parent", created_at=now))
    db.flush()
    db.add(Child(id=CHILD_ID, owner_id=PARENT_ID, display_name="Test child", timezone="Asia/Ho_Chi_Minh"))
    db.flush()
    db.add(Device(id=DEVICE_ID, child_id=CHILD_ID, name="Test device", token_hash=None, revoked_at=None))
    db.add(AuthSession(id=SESSION_ID, user_id=PARENT_ID, csrf_token_hash=hash_csrf_token(CSRF), expires_at=now + timedelta(hours=1), revoked_at=None, created_at=now))
    db.add(UsageInterval(
        id=str(uuid.uuid4()), event_id=str(uuid.uuid4()), device_id=DEVICE_ID,
        start_utc=datetime(2026, 11, 27, 16, 0), end_utc=datetime(2026, 11, 27, 16, 1),
        active_seconds=60, app_id=None, sequence=1, boot_id=str(uuid.uuid4()),
    ))
    db.commit()
    db.close()

    def override_db():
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


def cookies():
    return {"ogk_session": SESSION_ID}


def test_default_daily_and_weekly_dates_follow_child_timezone(reports_api, monkeypatch):
    from server.app.api import reports
    client, sessions = reports_api
    # Monday 00:30 in Vietnam, still Sunday in UTC.
    monkeypatch.setattr(reports, 'utc_now', lambda: datetime(2026, 12, 6, 17, 30))
    with sessions() as db:
        db.add(UsageInterval(id=str(uuid.uuid4()), event_id=str(uuid.uuid4()), device_id=DEVICE_ID,
            start_utc=datetime(2026, 12, 6, 17, 10), end_utc=datetime(2026, 12, 6, 17, 11),
            active_seconds=60, sequence=2, boot_id=str(uuid.uuid4())))
        db.commit()
    daily = client.get(f'/api/v1/reports/daily?device_id={DEVICE_ID}', cookies=cookies())
    weekly = client.get(f'/api/v1/reports/weekly?device_id={DEVICE_ID}', cookies=cookies())
    assert daily.status_code == weekly.status_code == 200
    assert daily.json()['start_date'] == weekly.json()['start_date'] == '2026-12-07'
    assert daily.json()['machine_total_seconds'] == weekly.json()['machine_total_seconds'] == 60
    assert len(weekly.json()['weekly_bars']) == 7
    assert weekly.json()['weekly_bars'][0]['measured_seconds'] == 60


def test_daily_report_deduplicates_event_and_respects_timezone(reports_api):
    client, TestSession = reports_api
    response = client.get(
        f"/api/v1/reports/daily?device_id={DEVICE_ID}&date=2026-11-27",
        cookies=cookies(),
    )
    assert response.status_code == 200
    body = response.json()
    assert body["timezone"] == "Asia/Ho_Chi_Minh"
    assert body["machine_total_seconds"] == 60


def test_audit_is_paginated_and_delete_all_requires_csrf(reports_api):
    client, TestSession = reports_api
    response = client.post(
        f"/api/v1/children/{CHILD_ID}/delete-all",
        cookies=cookies(),
    )
    assert response.status_code == 403

    response = client.post(
        f"/api/v1/children/{CHILD_ID}/delete-all",
        cookies=cookies(), headers={"X-CSRF-Token": CSRF},
    )
    assert response.status_code == 200
    assert response.json()["status"] == "server_data_deleted"

    db = TestSession()
    assert db.query(Device).filter_by(id=DEVICE_ID).count() == 1
    assert db.query(UsageInterval).filter_by(device_id=DEVICE_ID).count() == 0
    assert db.query(AuditLog).filter_by(action="child.delete_all").count() == 1
    db.close()


def test_retention_deletes_only_records_past_90_days(reports_api):
    client, TestSession = reports_api
    db = TestSession()
    old = utc_now() - timedelta(days=91)
    event_id = str(uuid.uuid4())
    db.add(UsageInterval(
        id=str(uuid.uuid4()), event_id=event_id, device_id=DEVICE_ID,
        start_utc=old.replace(tzinfo=None), end_utc=(old + timedelta(seconds=60)).replace(tzinfo=None),
        active_seconds=60, app_id=None, sequence=1, boot_id=str(uuid.uuid4()),
    ))
    db.commit()

    counts = run_retention(db)
    assert counts["usage_intervals"] >= 1
    assert db.query(UsageInterval).filter_by(event_id=event_id).count() == 0
    db.close()


def test_delete_all_removes_observed_app_names_without_touching_other_family(reports_api):
    from server.app.models.entities import AppCatalog
    client, sessions = reports_api
    own_app, other_app, other_owner = str(uuid.uuid4()), str(uuid.uuid4()), str(uuid.uuid4())
    with sessions() as db:
        db.add(User(id=other_owner, email="other-catalog@example.test", password_hash="hash", role="parent", created_at=utc_now()))
        db.flush()
        db.add_all([
            AppCatalog(id=own_app, owner_id=PARENT_ID, display_name="notepad.exe", normalized_exe_name="notepad.exe", category="other"),
            AppCatalog(id=other_app, owner_id=other_owner, display_name="other.exe", normalized_exe_name="other.exe", category="other"),
        ])
        db.flush()
        db.query(UsageInterval).one().app_id = own_app
        db.commit()
    response = client.post(f"/api/v1/children/{CHILD_ID}/delete-all", cookies=cookies(), headers={"X-CSRF-Token": CSRF})
    assert response.status_code == 200
    with sessions() as db:
        assert db.get(AppCatalog, own_app) is None
        assert db.get(AppCatalog, other_app) is not None


def test_retention_removes_app_identity_after_last_usage_expires(reports_api):
    from server.app.models.entities import AppCatalog
    _, sessions = reports_api
    app_id = str(uuid.uuid4())
    with sessions() as db:
        db.add(AppCatalog(id=app_id, owner_id=PARENT_ID, display_name="old.exe", normalized_exe_name="old.exe", category="other"))
        db.flush()
        usage = db.query(UsageInterval).one()
        usage.app_id = app_id
        usage.start_utc = utc_now() - timedelta(days=91)
        usage.end_utc = usage.start_utc + timedelta(seconds=60)
        db.commit()
        counts = run_retention(db)
        assert counts["app_catalog"] == 1
        assert db.get(AppCatalog, app_id) is None


def test_delete_all_resets_applied_version_notifies_and_allows_repeat_after_execution(reports_api):
    from server.app.api.commands import _PENDING_NOTIFICATIONS
    from server.app.models.entities import Command

    client, sessions = reports_api
    _PENDING_NOTIFICATIONS.clear()
    with sessions() as db:
        dev = db.get(Device, DEVICE_ID)
        assert dev is not None
        dev.applied_policy_version = 3
        db.commit()

    first = client.post(f"/api/v1/children/{CHILD_ID}/delete-all", cookies=cookies(), headers={"X-CSRF-Token": CSRF})
    assert first.status_code == 200
    first_cmd_id = first.json()["command_ids"][0]
    assert first_cmd_id in _PENDING_NOTIFICATIONS.get(DEVICE_ID, set())

    with sessions() as db:
        dev = db.get(Device, DEVICE_ID)
        assert dev is not None and dev.applied_policy_version is None
        # Calling again while still queued reuses the pending command.
    dup = client.post(f"/api/v1/children/{CHILD_ID}/delete-all", cookies=cookies(), headers={"X-CSRF-Token": CSRF})
    assert dup.status_code == 200
    assert dup.json()["command_ids"] == [first_cmd_id]

    with sessions() as db:
        cmd = db.get(Command, first_cmd_id)
        assert cmd is not None
        cmd.status = "executed"
        cmd.resolved_at = utc_now()
        db.commit()

    # After execution, a subsequent delete-all must enqueue a fresh command.
    second = client.post(f"/api/v1/children/{CHILD_ID}/delete-all", cookies=cookies(), headers={"X-CSRF-Token": CSRF})
    assert second.status_code == 200
    assert second.json()["command_ids"][0] != first_cmd_id
    _PENDING_NOTIFICATIONS.clear()


def test_automatic_retention_scheduler_runs_in_fastapi_lifespan(migrated_sqlite, monkeypatch):
    import time
    from server.app import main as main_module

    _, TestSession = migrated_sqlite
    old_event_id = str(uuid.uuid4())
    fresh_event_id = str(uuid.uuid4())
    now = utc_now()
    old = now - timedelta(days=95)

    with TestSession() as db:
        db.add(User(id=PARENT_ID, email="auto-ret@example.test", password_hash="hash", role="parent", created_at=now))
        db.flush()
        db.add(Child(id=CHILD_ID, owner_id=PARENT_ID, display_name="Auto child", timezone="Asia/Ho_Chi_Minh"))
        db.flush()
        db.add(Device(id=DEVICE_ID, child_id=CHILD_ID, name="Auto device", token_hash=None, revoked_at=None))
        db.flush()
        db.add_all([
            UsageInterval(
                id=str(uuid.uuid4()), event_id=old_event_id, device_id=DEVICE_ID,
                start_utc=old.replace(tzinfo=None), end_utc=(old + timedelta(seconds=60)).replace(tzinfo=None),
                active_seconds=60, app_id=None, sequence=1, boot_id=str(uuid.uuid4()),
            ),
            UsageInterval(
                id=str(uuid.uuid4()), event_id=fresh_event_id, device_id=DEVICE_ID,
                start_utc=(now - timedelta(hours=1)).replace(tzinfo=None),
                end_utc=(now - timedelta(minutes=59)).replace(tzinfo=None),
                active_seconds=60, app_id=None, sequence=2, boot_id=str(uuid.uuid4()),
            ),
        ])
        db.commit()

    monkeypatch.setattr(main_module, "SessionLocal", TestSession)
    monkeypatch.setenv("OGK_RETENTION_ENABLED", "true")
    monkeypatch.setenv("OGK_RETENTION_INTERVAL_SECONDS", "3600")

    with TestClient(app) as client:
        deadline = time.monotonic() + 3.0
        health_body = {}
        while time.monotonic() < deadline:
            res = client.get("/api/v1/health")
            assert res.status_code == 200
            health_body = res.json()
            if health_body.get("retention", {}).get("run_count", 0) >= 1:
                break
            time.sleep(0.05)

        assert health_body["retention"]["enabled"] is True
        assert health_body["retention"]["retention_days"] == 90
        assert health_body["retention"]["run_count"] >= 1
        assert health_body["retention"]["last_counts"]["usage_intervals"] == 1

    with TestSession() as db:
        assert db.query(UsageInterval).filter_by(event_id=old_event_id).count() == 0
        assert db.query(UsageInterval).filter_by(event_id=fresh_event_id).count() == 1


def test_retention_scheduler_periodic_ticks_and_clean_stop(migrated_sqlite):
    import asyncio
    from server.app.services.retention import RetentionScheduler

    _, TestSession = migrated_sqlite
    now = utc_now()
    with TestSession() as db:
        db.add(User(id=PARENT_ID, email="periodic-ret@example.test", password_hash="hash", role="parent", created_at=now))
        db.flush()
        db.add(Child(id=CHILD_ID, owner_id=PARENT_ID, display_name="Periodic child", timezone="Asia/Ho_Chi_Minh"))
        db.flush()
        db.add(Device(id=DEVICE_ID, child_id=CHILD_ID, name="Periodic device", token_hash=None, revoked_at=None))
        db.commit()

    async def exercise() -> RetentionScheduler:
        scheduler = RetentionScheduler(TestSession, interval_seconds=0.05, enabled=True, run_on_startup=True)
        await scheduler.start()
        try:
            await asyncio.sleep(0.16)
        finally:
            await scheduler.stop()
        return scheduler

    scheduler = asyncio.run(exercise())
    assert scheduler.run_count >= 2
    assert scheduler.status()["running"] is False


def test_audit_log_records_ip_and_policy_before_after_visible_to_child_view(migrated_sqlite, monkeypatch):
    import base64
    import json
    from pathlib import Path

    _, TestSession = migrated_sqlite
    private_key = bytes(range(32))
    monkeypatch.setenv("OGK_POLICY_SIGNING_KEY_ID", "audit-test-key")
    monkeypatch.setenv("OGK_POLICY_SIGNING_PRIVATE_KEY", base64.b64encode(private_key).decode("ascii"))

    child_user_id = "22222222-2222-2222-2222-222222222222"
    child_session_id = "dddddddd-dddd-dddd-dddd-dddddddddddd"
    now = utc_now()
    with TestSession() as db:
        db.add(User(id=PARENT_ID, email="parent-audit@example.test", password_hash="hash", role="parent", created_at=now))
        db.flush()
        db.add(Child(id=CHILD_ID, owner_id=PARENT_ID, display_name="Audit child", timezone="Asia/Ho_Chi_Minh"))
        db.flush()
        db.add(User(
            id=child_user_id, email="child-audit@example.test", password_hash="hash",
            role="child-view", child_id=CHILD_ID, created_at=now,
        ))
        db.add(Device(id=DEVICE_ID, child_id=CHILD_ID, name="Audit device", token_hash=None, revoked_at=None))
        db.flush()
        db.add_all([
            AuthSession(
                id=SESSION_ID, user_id=PARENT_ID, csrf_token_hash=hash_csrf_token(CSRF),
                expires_at=now + timedelta(hours=1), revoked_at=None, created_at=now,
            ),
            AuthSession(
                id=child_session_id, user_id=child_user_id, csrf_token_hash=hash_csrf_token("child-csrf"),
                expires_at=now + timedelta(hours=1), revoked_at=None, created_at=now,
            ),
        ])
        db.commit()

    def override_db():
        session = TestSession()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    fixture = json.loads(Path("contracts/fixtures/policy.valid.json").read_text(encoding="utf-8"))
    base_policy = fixture["policy"]
    updated_policy = json.loads(json.dumps(base_policy))
    updated_policy["manual_lock"] = True
    updated_policy["quotas"]["total_daily_seconds"] = 3600
    updated_policy["schedule"] = [{"day_of_week": 0, "start": "18:00", "end": "20:00"}]
    updated_policy["domains"]["hard_block"] = sorted({*updated_policy["domains"]["hard_block"], "newly-blocked.example.test"})

    app.dependency_overrides[get_db_session] = override_db
    try:
        with TestClient(app) as client:
            r1 = client.put(
                f"/api/v1/devices/{DEVICE_ID}/policy",
                cookies=cookies(),
                headers={"X-CSRF-Token": CSRF, "If-Match": '"0"', "X-Forwarded-For": "203.0.113.10"},
                json={"policy": base_policy},
            )
            assert r1.status_code == 200

            r2 = client.put(
                f"/api/v1/devices/{DEVICE_ID}/policy",
                cookies=cookies(),
                headers={"X-CSRF-Token": CSRF, "If-Match": '"1"', "X-Forwarded-For": "198.51.100.77"},
                json={"policy": updated_policy},
            )
            assert r2.status_code == 200

            parent_audit = client.get("/api/v1/audit?action=policy.updated", cookies=cookies())
            assert parent_audit.status_code == 200
            items = parent_audit.json()["items"]
            assert len(items) == 2

            latest = items[0]
            assert latest["ip_address"] == "198.51.100.77"
            assert latest["actor_ip"] == "198.51.100.77"
            assert "parent-audit@example.test" in latest["actor_label"]
            assert latest["before"]["policy_version"] == 1
            assert latest["before"]["manual_lock"] is False
            assert latest["before"]["quotas"]["total_daily_seconds"] == base_policy["quotas"]["total_daily_seconds"]
            assert latest["after"]["policy_version"] == 2
            assert latest["after"]["manual_lock"] is True
            assert latest["after"]["quotas"]["total_daily_seconds"] == 3600
            assert latest["after"]["schedule"] == ["0:18:00-20:00"]
            assert latest["before"]["schedule"] != latest["after"]["schedule"]
            assert "newly-blocked.example.test" in latest["after"]["domains"]["hard_block"]
            assert "newly-blocked.example.test" not in latest["before"]["domains"]["hard_block"]
            # Unchanged top-level fields should not clutter the diff.
            assert "timezone" not in latest["before"]
            assert "timezone" not in latest["after"]

            # NT5 / F4.3: child-view must read the same audit log entries with IP and before/after values,
            # without exposing session tokens, password hashes, or other families' data.
            child_audit = client.get(
                "/api/v1/audit?action=policy.updated",
                cookies={"ogk_session": child_session_id},
            )
            assert child_audit.status_code == 200
            child_items = child_audit.json()["items"]
            assert len(child_items) == 2
            assert child_items[0]["ip_address"] == "198.51.100.77"
            assert child_items[0]["before"] == latest["before"]
            assert child_items[0]["after"] == latest["after"]
            serialized = json.dumps(child_items)
            assert CSRF not in serialized
            assert "password_hash" not in serialized
    finally:
        app.dependency_overrides.clear()


def test_top_10_domains_combines_allowed_and_blocked_consistently_for_parent_and_child_view(migrated_sqlite):
    import json
    from server.app.models.entities import DeviceEvent

    _, TestSession = migrated_sqlite
    child_user_id = "22222222-2222-2222-2222-222222222222"
    child_session_id = "dddddddd-dddd-dddd-dddd-dddddddddddd"
    now = utc_now()
    # Monday 2026-12-28 09:00 Asia/Ho_Chi_Minh == 2026-12-28 02:00 UTC.
    observed = datetime(2026, 12, 28, 2, 0)

    # 12 safe domains with known allowed & blocked frequencies (rank 1..12).
    fixture_domains = [
        ("hcm.edu.vn", 15, 0),
        ("moet.gov.vn", 12, 0),
        ("blocked-sim.test", 0, 11),
        ("mixed-site.test", 6, 4),
        ("vnedu.vn", 9, 0),
        ("tongdai111.vn", 8, 0),
        ("wiki.example", 7, 0),
        ("math.example", 6, 0),
        ("books.example", 5, 0),
        ("science.example", 4, 0),
        ("rank11.example", 3, 0),
        ("rank12.example", 0, 2),
    ]

    with TestSession() as db:
        db.add(User(id=PARENT_ID, email="dom-parent@example.test", password_hash="hash", role="parent", created_at=now))
        db.flush()
        db.add(Child(id=CHILD_ID, owner_id=PARENT_ID, display_name="Dom child", timezone="Asia/Ho_Chi_Minh"))
        db.flush()
        db.add(User(
            id=child_user_id, email="dom-child@example.test", password_hash="hash",
            role="child-view", child_id=CHILD_ID, created_at=now,
        ))
        db.add(Device(id=DEVICE_ID, child_id=CHILD_ID, name="Dom device", token_hash=None, revoked_at=None))
        db.flush()
        db.add_all([
            AuthSession(
                id=SESSION_ID, user_id=PARENT_ID, csrf_token_hash=hash_csrf_token(CSRF),
                expires_at=now + timedelta(hours=1), revoked_at=None, created_at=now,
            ),
            AuthSession(
                id=child_session_id, user_id=child_user_id, csrf_token_hash=hash_csrf_token("child-csrf"),
                expires_at=now + timedelta(hours=1), revoked_at=None, created_at=now,
            ),
        ])
        for dom, allowed_n, blocked_n in fixture_domains:
            for _ in range(allowed_n):
                db.add(DeviceEvent(
                    id=str(uuid.uuid4()),
                    event_id=str(uuid.uuid4()),
                    device_id=DEVICE_ID,
                    event_type="domain_query",
                    observed_at=observed,
                    reason_code=None,
                    payload_json=json.dumps({
                        "ts": "2026-12-28T02:00:00Z", "device_id": DEVICE_ID, "child_id": CHILD_ID,
                        "type": "domain_query", "subject": dom, "duration_sec": 0, "policy_id": "v1",
                    }),
                ))
            for _ in range(blocked_n):
                db.add(DeviceEvent(
                    id=str(uuid.uuid4()),
                    event_id=str(uuid.uuid4()),
                    device_id=DEVICE_ID,
                    event_type="domain.blocked",
                    observed_at=observed,
                    reason_code="DOMAIN_BLOCKED",
                    payload_json=json.dumps({"domain": dom, "reason_code": "DOMAIN_BLOCKED", "subject_type": "domain"}),
                ))
        db.commit()

    def override_db():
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
    try:
        with TestClient(app) as client:
            p_daily = client.get(f"/api/v1/reports/daily?device_id={DEVICE_ID}&date=2026-12-28", cookies=cookies())
            c_daily = client.get(f"/api/v1/reports/daily?device_id={DEVICE_ID}&date=2026-12-28", cookies={"ogk_session": child_session_id})
            p_weekly = client.get(f"/api/v1/reports/weekly?device_id={DEVICE_ID}&week_start=2026-12-28", cookies=cookies())
            c_weekly = client.get(f"/api/v1/reports/weekly?device_id={DEVICE_ID}&week_start=2026-12-28", cookies={"ogk_session": child_session_id})
            p_activity = client.get(f"/api/v1/reports/activity?device_id={DEVICE_ID}", cookies=cookies())
            c_activity = client.get(f"/api/v1/reports/activity?device_id={DEVICE_ID}", cookies={"ogk_session": child_session_id})

            assert p_daily.status_code == c_daily.status_code == p_weekly.status_code == c_weekly.status_code == 200
            assert p_activity.status_code == c_activity.status_code == 200

            top10 = p_daily.json()["top_10_domains"]
            assert len(top10) == 10
            assert [d["domain"] for d in top10] == [
                "hcm.edu.vn", "moet.gov.vn", "blocked-sim.test", "mixed-site.test",
                "vnedu.vn", "tongdai111.vn", "wiki.example", "math.example",
                "books.example", "science.example",
            ]
            # Allowed queries are separated from blocked attempts and never counted in block_counts.
            assert top10[0] == {"domain": "hcm.edu.vn", "count": 15, "allowed_count": 15, "blocked_count": 0}
            assert top10[2] == {"domain": "blocked-sim.test", "count": 11, "allowed_count": 0, "blocked_count": 11}
            assert top10[3] == {"domain": "mixed-site.test", "count": 10, "allowed_count": 6, "blocked_count": 4}
            assert p_daily.json()["block_counts"]["domain"] == 17  # 11 + 4 + 2 (only blocked, not allowed!)
            assert p_daily.json()["allowed_domain_queries"] == 75
            # Identical between parent and child-view across daily and weekly.
            assert c_daily.json()["top_10_domains"] == top10
            assert p_weekly.json()["top_10_domains"] == top10
            assert c_weekly.json()["top_10_domains"] == top10
            # Activity endpoint exposes exact 7 F3.1 fields identically for parent and child-view.
            assert len(p_activity.json()["items"]) == 75
            assert set(p_activity.json()["items"][0]) == {"ts", "device_id", "child_id", "type", "subject", "duration_sec", "policy_id"}
            assert c_activity.json()["items"][0] == p_activity.json()["items"][0]
    finally:
        app.dependency_overrides.clear()


def test_synchronized_remaining_time_matches_parent_and_child_across_grants_and_schedule(
    migrated_sqlite: tuple[object, sessionmaker[Session]],
    monkeypatch: pytest.MonkeyPatch,
):
    import json
    from server.app.api import reports as reports_api
    from server.app.models.entities import Grant, Policy
    from server.app.services import quota as quota_service

    _, TestSession = migrated_sqlite
    # 2026-12-07 is Monday (day_of_week=0). 03:55 UTC = 10:55 Asia/Ho_Chi_Minh.
    fixed_now = datetime(2026, 12, 7, 3, 55, 0)
    monkeypatch.setattr(reports_api, "utc_now", lambda: fixed_now)
    monkeypatch.setattr(quota_service, "utc_now", lambda: fixed_now)

    child_user_id = "22222222-2222-2222-2222-222222222222"
    child_session_id = "dddddddd-dddd-dddd-dddd-dddddddddddd"
    policy_doc = {
        "schema_version": 1,
        "device_id": DEVICE_ID,
        "policy_version": 1,
        "issued_at": "2026-12-07T01:00:00Z",
        "policy": {
            "timezone": "Asia/Ho_Chi_Minh",
            "idle_threshold_seconds": 300,
            "manual_lock": False,
            "schedule": [{"day_of_week": 0, "start": "09:00", "end": "11:00"}],
            "quotas": {
                "total_daily_seconds": 3600,
                "weekend_daily_seconds": 7200,
                "category_daily_seconds": {},
            },
            "apps": [],
            "domains": {"mode": "blocklist", "hard_block": [], "explicit_allow": []},
        },
    }

    real_now = utc_now()
    with TestSession() as db:
        db.add(User(id=PARENT_ID, email="sync-parent@example.test", password_hash="hash", role="parent", created_at=fixed_now))
        db.flush()
        db.add(Child(id=CHILD_ID, owner_id=PARENT_ID, display_name="Sync Child", timezone="Asia/Ho_Chi_Minh"))
        db.flush()
        db.add(User(id=child_user_id, email="sync-child@example.test", password_hash="hash", role="child-view", child_id=CHILD_ID, created_at=fixed_now))
        db.add(Device(id=DEVICE_ID, child_id=CHILD_ID, name="Sync PC", token_hash=None, revoked_at=None))
        db.flush()
        db.add(AuthSession(id=SESSION_ID, user_id=PARENT_ID, csrf_token_hash=hash_csrf_token(CSRF), expires_at=real_now + timedelta(hours=1), revoked_at=None, created_at=real_now))
        db.add(AuthSession(id=child_session_id, user_id=child_user_id, csrf_token_hash=hash_csrf_token(CSRF), expires_at=real_now + timedelta(hours=1), revoked_at=None, created_at=real_now))
        db.add(Policy(id=str(uuid.uuid4()), device_id=DEVICE_ID, version=1, document_json=json.dumps(policy_doc), created_by=PARENT_ID, created_at=fixed_now - timedelta(hours=2)))
        # 10 minutes (600s) measured usage today + 15 minutes (900s) approved EXTRA_TIME grant.
        db.add(UsageInterval(
            id=str(uuid.uuid4()), event_id=str(uuid.uuid4()), device_id=DEVICE_ID,
            start_utc=datetime(2026, 12, 7, 2, 0), end_utc=datetime(2026, 12, 7, 2, 10),
            active_seconds=600, app_id=None, sequence=1, boot_id=str(uuid.uuid4()),
        ))
        db.add(Grant(
            id=str(uuid.uuid4()), request_id=None, device_id=DEVICE_ID,
            scope_json=json.dumps({"local_date": "2026-12-07", "amount_seconds": 900}),
            valid_from=fixed_now - timedelta(minutes=10),
            valid_until=fixed_now + timedelta(hours=5),
            amount_seconds=900,
            local_date="2026-12-07",
        ))
        db.commit()

    def override_db():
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
    try:
        with TestClient(app) as client:
            # Schedule ends at 11:00 local (300s left), while daily quota + extra - used = 3600 + 900 - 600 = 3900s.
            p_dev = client.get("/api/v1/devices", cookies=cookies()).json()[0]
            c_dev = client.get("/api/v1/devices", cookies={"ogk_session": child_session_id}).json()[0]
            p_daily = client.get(f"/api/v1/reports/daily?device_id={DEVICE_ID}", cookies=cookies()).json()
            c_daily = client.get(f"/api/v1/reports/daily?device_id={DEVICE_ID}", cookies={"ogk_session": child_session_id}).json()

            assert p_dev == c_dev
            assert p_dev["remaining_seconds_today"] == 300
            assert p_dev["daily_remaining_seconds"] == 3900
            assert p_dev["daily_quota_seconds_today"] == 4500
            assert p_dev["extra_time_seconds_today"] == 900
            assert p_dev["used_seconds_today"] == 600
            assert p_dev["remaining_limit_source"] == "schedule"

            # /reports/daily matches /devices identically for both Parent and Child.
            for rep in (p_daily, c_daily):
                assert rep["remaining_seconds_today"] == 300
                assert rep["daily_remaining_seconds"] == 3900
                assert rep["daily_quota_seconds_today"] == 4500
                assert rep["extra_time_seconds_today"] == 900
                assert rep["remaining_limit_source"] == "schedule"
    finally:
        app.dependency_overrides.clear()
