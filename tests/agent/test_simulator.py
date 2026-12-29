from datetime import datetime, time, timezone

from agent.core.counter import Sample
from agent.core.models import CategoryQuota, PolicySnapshot, ScheduleWindow
from agent.core.simulator import SimulationInput, simulate


ACTIVE = Sample(True, True, True, 0, True, "demo-app")
LOCKED = Sample(True, False, True, 0, True, "demo-app")
START = datetime(2026, 11, 2, 10, tzinfo=timezone.utc)


def test_quota_warning_and_grace_timeline(tmp_path):
    policy = PolicySnapshot(1, "UTC", daily_quota_seconds=180)
    rows = simulate(START, 241, (SimulationInput(0, ACTIVE, policy),), tmp_path / "usage.db")
    assert rows[0].daily_used_seconds == 0
    assert rows[1].daily_used_seconds == 1
    assert rows[0].warning_seconds == 300
    assert rows[119].warning_seconds == 300
    assert rows[120].warning_seconds == 60
    assert rows[180].reason_code == "DAILY_QUOTA_EXCEEDED"
    assert rows[180].effective_allowed and rows[180].grace_remaining_seconds == 60
    assert rows[239].effective_allowed and rows[239].grace_remaining_seconds == 1
    assert not rows[240].effective_allowed


def test_ten_minute_warning_boundary(tmp_path):
    policy = PolicySnapshot(1, "UTC", daily_quota_seconds=700)
    rows = simulate(START, 100, (SimulationInput(0, ACTIVE, policy),), tmp_path / "usage.db")
    assert rows[99].warning_seconds is None
    assert rows[100].warning_seconds == 600


def test_manual_lock_interrupts_grace_and_locked_time_is_not_counted(tmp_path):
    allowed = PolicySnapshot(1, "UTC", daily_quota_seconds=2)
    manual = PolicySnapshot(2, "UTC", daily_quota_seconds=2, manual_lock=True)
    rows = simulate(START, 65, (
        SimulationInput(0, ACTIVE, allowed),
        SimulationInput(5, LOCKED, manual),
    ), tmp_path / "usage.db")
    assert rows[2].reason_code == "DAILY_QUOTA_EXCEEDED"
    assert rows[2].effective_allowed
    assert rows[5].reason_code == "MANUAL_LOCK"
    assert not rows[5].effective_allowed
    assert rows[65].daily_used_seconds == 4


def test_schedule_transition_locks_immediately_without_grace(tmp_path):
    policy = PolicySnapshot(1, "UTC", schedules=(
        ScheduleWindow("slot", frozenset({1}), time(10), time(10, 1)),
    ))
    rows = simulate(START, 65, (SimulationInput(0, ACTIVE, policy),), tmp_path / "usage.db")
    assert rows[59].reason_code == "ALLOWED"
    assert rows[59].effective_allowed
    assert rows[60].reason_code == "OUTSIDE_SCHEDULE"
    assert rows[60].grace_remaining_seconds == 0
    assert not rows[60].effective_allowed


def test_category_usage_snapshot_is_evaluated(tmp_path):
    policy = PolicySnapshot(1, "UTC", category_quotas=(
        CategoryQuota("games", "games", 30),
    ))
    rows = simulate(START, 1, (
        SimulationInput(0, ACTIVE, policy, category_id="games", category_used_seconds=30),
    ), tmp_path / "usage.db")
    assert rows[0].reason_code == "CATEGORY_QUOTA_EXCEEDED"
    assert not rows[0].effective_allowed
