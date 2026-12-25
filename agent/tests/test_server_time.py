from datetime import datetime, timezone

from agent.core.clock import FakeClock
from agent.core.counter import Sample, UsageCounter
from agent.core.server_time import ServerTimeGuard


def test_server_time_guard_detects_skew_and_counter_stops(tmp_path):
    clock = FakeClock(datetime(2026, 11, 2, 10, tzinfo=timezone.utc))
    guard = ServerTimeGuard(clock, max_skew_seconds=30)
    guard.update(clock.now_utc())
    active = Sample(True, True, True, 0, True, "game")
    counter = UsageCounter(tmp_path / "usage.db", clock, "UTC", server_time_guard=guard)
    counter.observe(active)
    clock.advance(10)
    assert counter.observe(active) == 10
    clock.shift_wall_clock(3600)
    clock.advance(10)
    assert guard.suspect
    assert counter.observe(active) == 0
    assert counter.degraded
    counter.close()
