"""Compare local wall time with a monotonic extrapolation of server time."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from agent.core.clock import Clock


class ServerTimeGuard:
    def __init__(self, clock: Clock, *, max_skew_seconds: float = 60) -> None:
        if max_skew_seconds < 0:
            raise ValueError("max_skew_seconds must be non-negative")
        self.clock = clock
        self.max_skew_seconds = max_skew_seconds
        self._server_at: datetime | None = None
        self._monotonic_at: float | None = None

    def update(self, server_time: datetime) -> None:
        if server_time.tzinfo is None or server_time.utcoffset() is None:
            raise ValueError("server_time must be timezone-aware")
        self._server_at = server_time.astimezone(timezone.utc)
        self._monotonic_at = self.clock.monotonic()

    @property
    def skew_seconds(self) -> float | None:
        if self._server_at is None or self._monotonic_at is None:
            return None
        elapsed = self.clock.monotonic() - self._monotonic_at
        if elapsed < 0:
            return float("inf")
        expected = self._server_at + timedelta(seconds=elapsed)
        return (self.clock.now_utc().astimezone(timezone.utc) - expected).total_seconds()

    @property
    def estimated_server_time(self) -> datetime | None:
        if self._server_at is None or self._monotonic_at is None:
            return None
        elapsed=self.clock.monotonic()-self._monotonic_at
        return self._server_at+timedelta(seconds=elapsed) if elapsed>=0 else None

    @property
    def suspect(self) -> bool:
        skew = self.skew_seconds
        return skew is not None and abs(skew) > self.max_skew_seconds
