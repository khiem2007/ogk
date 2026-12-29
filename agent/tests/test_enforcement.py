from datetime import datetime, timezone

from agent.core.clock import FakeClock
from agent.core.enforcement import GraceController
from agent.core.models import Decision, ReasonCode


def test_grace_expires_after_sixty_monotonic_seconds():
    clock = FakeClock(datetime(2026, 11, 2, tzinfo=timezone.utc))
    controller = GraceController(clock)
    assert controller.observe(Decision(True, ReasonCode.ALLOWED, remaining_seconds=600)).warning_seconds == 600
    grace = controller.observe(Decision(False, ReasonCode.DAILY_QUOTA_EXCEEDED, remaining_seconds=0))
    assert grace.effective_allowed and grace.grace_remaining_seconds == 60
    clock.advance(59)
    assert controller.observe(grace.decision).grace_remaining_seconds == 1
    clock.advance(1)
    assert not controller.observe(grace.decision).effective_allowed
    clock.shift_wall_clock(-3 * 3600)
    assert not controller.observe(grace.decision).effective_allowed


def test_manual_lock_never_receives_grace_or_resets_expired_grace():
    clock = FakeClock(datetime(2026, 11, 2, tzinfo=timezone.utc))
    controller = GraceController(clock)
    assert not controller.observe(Decision(False, ReasonCode.OUTSIDE_SCHEDULE)).effective_allowed
    controller.observe(Decision(True, ReasonCode.ALLOWED))
    assert not controller.observe(Decision(False, ReasonCode.MANUAL_LOCK)).effective_allowed
    assert not controller.observe(Decision(False, ReasonCode.OUTSIDE_SCHEDULE)).effective_allowed


def test_outside_schedule_enforces_immediately_without_grace():
    clock = FakeClock(datetime(2026, 11, 2, tzinfo=timezone.utc))
    controller = GraceController(clock)
    assert controller.observe(Decision(True, ReasonCode.ALLOWED, remaining_seconds=600)).effective_allowed
    step = controller.observe(Decision(False, ReasonCode.OUTSIDE_SCHEDULE, remaining_seconds=0))
    assert not step.effective_allowed
    assert step.grace_remaining_seconds == 0
