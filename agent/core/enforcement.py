"""Monotonic warning/grace state for a local policy decision stream."""

from __future__ import annotations

from dataclasses import dataclass

from agent.core.clock import Clock
from agent.core.engine import warning_level
from agent.core.models import Decision, ReasonCode


# F1.2 / F1.4: Daily/category quotas grant a 60-second save-your-work grace
# period; outside-schedule transitions enforce immediately so session lock
# completes within the <= 5 second requirement.
_GRACE_REASONS = {
    ReasonCode.DAILY_QUOTA_EXCEEDED,
    ReasonCode.CATEGORY_QUOTA_EXCEEDED,
}


@dataclass(frozen=True)
class EnforcementStep:
    decision: Decision
    effective_allowed: bool
    warning_seconds: int | None
    grace_remaining_seconds: int


class GraceController:
    """Grant one bounded grace period at an allow-to-deny transition."""

    def __init__(self, clock: Clock, *, grace_seconds: int = 60) -> None:
        if grace_seconds < 0:
            raise ValueError("grace_seconds must be non-negative")
        self.clock = clock
        self.grace_seconds = grace_seconds
        self._was_allowed = False
        self._deadline: float | None = None

    def observe(self, decision: Decision) -> EnforcementStep:
        current = self.clock.monotonic()
        if decision.allowed:
            self._was_allowed = True
            self._deadline = None
            return EnforcementStep(decision, True, warning_level(decision.remaining_seconds), 0)

        if decision.reason_code not in _GRACE_REASONS:
            self._was_allowed = False
            self._deadline = None
            return EnforcementStep(decision, False, None, 0)

        if self._was_allowed and self._deadline is None:
            self._deadline = current + self.grace_seconds
        self._was_allowed = False
        remaining = max(0, int(self._deadline - current)) if self._deadline is not None else 0
        return EnforcementStep(decision, remaining > 0, None, remaining)
