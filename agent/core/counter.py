"""Measured usage counter with bounded monotonic deltas and SQLite checkpoints."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime, time, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from agent.core.clock import Clock
from agent.core.server_time import ServerTimeGuard
from agent.sync.storage import encode_storage_text
from contracts.storage_encryption import StorageCipher


@dataclass(frozen=True)
class Sample:
    child_session_active: bool
    unlocked: bool
    awake: bool
    idle_seconds: float
    telemetry_fresh: bool
    app_id: str | None = None

class UsageCounter:
    """Persist whole measured seconds; never infer usage across restart or sleep."""

    def __init__(self, database: Path, clock: Clock, timezone_name: str, *, max_sample_gap: float = 30, idle_threshold_seconds: float = 300, server_time_guard: ServerTimeGuard | None = None, cipher: StorageCipher | None = None) -> None:
        if max_sample_gap <= 0:
            raise ValueError("max_sample_gap must be positive")
        if idle_threshold_seconds <= 0:
            raise ValueError("idle_threshold_seconds must be positive")
        self.clock = clock
        self.zone = ZoneInfo(timezone_name)
        self.max_sample_gap = max_sample_gap
        self.idle_threshold_seconds = idle_threshold_seconds
        self.server_time_guard = server_time_guard
        self.cipher = cipher
        self.connection = sqlite3.connect(database)
        self.connection.execute("CREATE TABLE IF NOT EXISTS usage (day TEXT NOT NULL, app_key TEXT NOT NULL, app_id TEXT NOT NULL, seconds INTEGER NOT NULL, PRIMARY KEY(day, app_key))")
        self.connection.execute("CREATE TABLE IF NOT EXISTS state (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        self.connection.commit()
        stored = self.connection.execute("SELECT value FROM state WHERE key='wall_high_water'").fetchone()
        self._wall_high_water = datetime.fromisoformat(stored[0]) if stored else None
        self._previous_monotonic: float | None = None
        self._previous_wall: datetime | None = None
        self._previous_sample: Sample | None = None
        self._fraction = 0.0
        self.clock_rollback_detected = False
        self.degraded = False
        self.credited_intervals = []

    def _credit(self, day: str, app_id: str | None, seconds: int) -> None:
        if not seconds:
            return
        for app in (("", app_id) if app_id else ("",)):
            app_value = app or ""
            app_key = (
                self.cipher.blind_index(app_value, context="agent.usage.app_id")
                if self.cipher is not None
                else app_value
            )
            stored_app = encode_storage_text(
                app_value,
                self.cipher,
                context="agent.usage.app_id",
            )
            self.connection.execute(
                "INSERT INTO usage(day, app_key, app_id, seconds) VALUES (?, ?, ?, ?) "
                "ON CONFLICT(day, app_key) DO UPDATE SET seconds=seconds+excluded.seconds",
                (day, app_key, stored_app, seconds),
            )

    def observe(self, sample: Sample) -> int:
        self.credited_intervals = []
        mono = self.clock.monotonic()
        wall = self.clock.now_utc().astimezone(timezone.utc)
        behind_high_water = self._wall_high_water is not None and wall < self._wall_high_water
        if (behind_high_water and self.server_time_guard is not None
                and self.server_time_guard.estimated_server_time is not None
                and not self.server_time_guard.suspect):
            # A monotonic extrapolation of authenticated server time can
            # recover a corrected clock after an earlier forward jump. Without
            # this evidence the persisted rollback barrier remains in force.
            self._wall_high_water=wall
            self.connection.execute("UPDATE state SET value=? WHERE key='wall_high_water'",(wall.isoformat(),))
            self.connection.commit()
            behind_high_water=False
        self.clock_rollback_detected = behind_high_water
        if self._wall_high_water is None or wall > self._wall_high_water:
            self._wall_high_water = wall
            self.connection.execute("INSERT INTO state(key, value) VALUES ('wall_high_water', ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (wall.isoformat(),))
            self.connection.commit()
        credited = 0
        if self._previous_monotonic is not None and self._previous_wall is not None:
            delta = mono - self._previous_monotonic
            wall_delta = (wall - self._previous_wall).total_seconds()
            self.clock_rollback_detected = behind_high_water or wall_delta < -1
            clock_consistent = wall_delta >= 0 and abs(wall_delta - delta) <= 1
            server_time_suspect = self.server_time_guard is not None and self.server_time_guard.suspect
            self.degraded = delta < 0 or delta > self.max_sample_gap or not sample.telemetry_fresh or behind_high_water or not clock_consistent or server_time_suspect
            previous = self._previous_sample
            measured = lambda s: s.child_session_active and s.unlocked and s.awake and s.telemetry_fresh and 0 <= s.idle_seconds < self.idle_threshold_seconds
            if not behind_high_water and not server_time_suspect and clock_consistent and 0 <= delta <= self.max_sample_gap and previous and measured(previous) and measured(sample):
                # Attribute machine usage across local midnight. App usage only
                # has a known owner when the foreground app did not change.
                app = sample.app_id if previous.app_id == sample.app_id else None
                start = self._previous_wall
                while start < wall:
                    next_date = start.astimezone(self.zone).date() + timedelta(days=1)
                    midnight = datetime.combine(next_date, time.min, self.zone).astimezone(timezone.utc)
                    end = min(midnight, wall)
                    carried_fraction = self._fraction
                    duration = (end - start).total_seconds() + carried_fraction
                    amount = int(duration)
                    self._fraction = duration - amount if end == wall else 0.0
                    self._credit(start.astimezone(self.zone).date().isoformat(), app, amount)
                    if amount:
                        # Emit non-overlapping whole-second windows. Carry
                        # fractions from the preceding measured interval rather
                        # than extending a new event into already reported time.
                        credit_start = start - timedelta(seconds=carried_fraction)
                        self.credited_intervals.append((credit_start,credit_start+timedelta(seconds=amount),app,amount))
                    credited += amount
                    start = end
                self.connection.commit()
            else:
                self._fraction = 0.0
        self._previous_monotonic, self._previous_wall, self._previous_sample = mono, wall, sample
        return credited

    def seconds(self, day: str, app_id: str | None = None) -> int:
        app_value = app_id or ""
        app_key = (
            self.cipher.blind_index(app_value, context="agent.usage.app_id")
            if self.cipher is not None
            else app_value
        )
        row = self.connection.execute("SELECT seconds FROM usage WHERE day=? AND app_key=?", (day, app_key)).fetchone()
        return row[0] if row else 0

    def close(self) -> None:
        self.connection.close()

    def reset_observation(self) -> None:
        """Break measurement continuity across a policy/lifecycle boundary."""
        self._previous_monotonic=None
        self._previous_wall=None
        self._previous_sample=None
        self._fraction=0.0
        self.credited_intervals=[]
