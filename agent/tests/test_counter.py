from datetime import datetime, timezone

from agent.core.clock import FakeClock
from agent.core.counter import Sample, UsageCounter


ACTIVE = Sample(True, True, True, 0, True, "game")
LOCKED = Sample(True, False, True, 0, True, "game")


def test_counter_persists_only_measured_usage(tmp_path):
    clock = FakeClock(datetime(2026, 11, 2, 10, tzinfo=timezone.utc))
    path = tmp_path / "usage.db"
    counter = UsageCounter(path, clock, "UTC", max_sample_gap=100)
    counter.observe(ACTIVE)
    clock.advance(90)
    assert counter.observe(ACTIVE) == 90
    counter.observe(LOCKED)
    clock.advance(30)
    assert counter.observe(LOCKED) == 0
    assert counter.seconds("2026-11-02") == 90
    assert counter.seconds("2026-11-02", "game") == 90
    counter.close()
    restarted = UsageCounter(path, clock, "UTC")
    assert restarted.seconds("2026-11-02") == 90
    restarted.observe(ACTIVE)
    assert restarted.seconds("2026-11-02") == 90
    restarted.close()


def test_rollback_and_sleep_gap_are_not_credited(tmp_path):
    clock = FakeClock(datetime(2026, 11, 2, 10, tzinfo=timezone.utc))
    counter = UsageCounter(tmp_path / "usage.db", clock, "UTC")
    counter.observe(ACTIVE)
    clock.advance(10)
    counter.observe(ACTIVE)
    clock.shift_wall_clock(-3 * 3600)
    clock.advance(1)
    assert counter.observe(ACTIVE) == 0
    assert counter.clock_rollback_detected
    clock.advance(10)
    assert counter.observe(ACTIVE) == 0
    assert counter.clock_rollback_detected
    clock.advance(3600)
    assert counter.observe(ACTIVE) == 0
    assert counter.degraded
    assert counter.seconds("2026-11-02") == 10
    counter.close()
    restarted = UsageCounter(tmp_path / "usage.db", clock, "UTC")
    restarted.observe(ACTIVE)
    clock.advance(10)
    assert restarted.observe(ACTIVE) == 0
    assert restarted.seconds("2026-11-02") == 10
    restarted.close()


def test_midnight_split_and_foreground_change(tmp_path):
    clock = FakeClock(datetime(2026, 11, 2, 23, 59, 50, tzinfo=timezone.utc))
    counter = UsageCounter(tmp_path / "usage.db", clock, "UTC")
    counter.observe(ACTIVE)
    clock.advance(20)
    assert counter.observe(ACTIVE) == 20
    assert counter.seconds("2026-11-02") == 10
    assert counter.seconds("2026-11-03") == 10
    assert counter.seconds("2026-11-03", "game") == 10
    clock.advance(10)
    assert counter.observe(Sample(True, True, True, 0, True, "browser")) == 10
    assert counter.seconds("2026-11-03") == 20
    assert counter.seconds("2026-11-03", "browser") == 0
    counter.close()


def test_wall_clock_jump_forward_is_not_measured(tmp_path):
    clock = FakeClock(datetime(2026, 11, 2, 10, tzinfo=timezone.utc))
    counter = UsageCounter(tmp_path / "usage.db", clock, "UTC")
    counter.observe(ACTIVE)
    clock.shift_wall_clock(3600)
    clock.advance(10)
    assert counter.observe(ACTIVE) == 0
    assert counter.degraded
    counter.close()


def test_fractional_credit_events_do_not_overlap_or_misattribute_app_switch(tmp_path):
    clock=FakeClock(datetime(2026,11,2,10,tzinfo=timezone.utc))
    counter=UsageCounter(tmp_path/'usage.db',clock,'UTC')
    counter.observe(ACTIVE)
    intervals=[]
    for _ in range(100):
        clock.advance(1.13)
        counter.observe(ACTIVE)
        intervals.extend(counter.credited_intervals)
    assert sum(item[3] for item in intervals)==counter.seconds('2026-11-02')
    assert all((end-start).total_seconds()==amount for start,end,_,amount in intervals)
    assert all(left[1]<=right[0] for left,right in zip(intervals,intervals[1:]))
    clock.advance(1.13)
    counter.observe(Sample(True,True,True,0,True,'browser'))
    assert all(item[2] is None for item in counter.credited_intervals)
    counter.close()


def test_authenticated_server_time_allows_corrected_clock_to_resume(tmp_path):
    from agent.core.server_time import ServerTimeGuard
    clock=FakeClock(datetime(2026,11,2,10,tzinfo=timezone.utc))
    guard=ServerTimeGuard(clock)
    guard.update(clock.now_utc())
    counter=UsageCounter(tmp_path/'usage.db',clock,'UTC',server_time_guard=guard)
    counter.observe(ACTIVE)
    clock.advance(10)
    assert counter.observe(ACTIVE)==10
    clock.shift_wall_clock(3600)
    assert counter.observe(ACTIVE)==0
    clock.shift_wall_clock(-3600)
    counter.observe(ACTIVE)
    clock.advance(10)
    assert counter.observe(ACTIVE)==10
    assert not counter.clock_rollback_detected
    assert counter.seconds('2026-11-02')==20
    counter.close()
