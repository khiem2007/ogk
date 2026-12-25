"""Deterministic policy and usage simulation without a Windows session."""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from datetime import datetime, time, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from zoneinfo import ZoneInfo

from agent.core.clock import FakeClock
from agent.core.counter import Sample, UsageCounter
from agent.core.enforcement import GraceController
from agent.core.engine import evaluate
from agent.core.models import PolicySnapshot, ScheduleWindow


@dataclass(frozen=True)
class SimulationInput:
    """State applied at elapsed_second, until the next input arrives."""

    elapsed_second: int
    sample: Sample
    policy: PolicySnapshot
    category_id: str | None = None
    category_used_seconds: int = 0


@dataclass(frozen=True)
class SimulationOutput:
    elapsed_second: int
    at_utc: datetime
    daily_used_seconds: int
    allowed: bool
    effective_allowed: bool
    reason_code: str
    warning_seconds: int | None
    grace_remaining_seconds: int


def simulate(
    start_utc: datetime,
    duration_seconds: int,
    inputs: tuple[SimulationInput, ...],
    database: Path,
) -> tuple[SimulationOutput, ...]:
    """Evaluate each second; no real sleep, host enforcement or network calls."""
    if start_utc.tzinfo is None or start_utc.utcoffset() is None:
        raise ValueError("start_utc must be timezone-aware")
    if duration_seconds < 0 or not inputs or inputs[0].elapsed_second != 0:
        raise ValueError("inputs must start at zero and duration must be non-negative")
    if any(a.elapsed_second >= b.elapsed_second for a, b in zip(inputs, inputs[1:])):
        raise ValueError("inputs must have strictly increasing elapsed seconds")
    if inputs[-1].elapsed_second > duration_seconds:
        raise ValueError("input occurs after the simulation ends")
    zone = inputs[0].policy.timezone_name
    if any(item.policy.timezone_name != zone for item in inputs):
        raise ValueError("all policies must use the same timezone")
    if any(item.category_used_seconds < 0 for item in inputs):
        raise ValueError("category usage must be non-negative")

    clock = FakeClock(start_utc)
    counter = UsageCounter(database, clock, zone, max_sample_gap=2)
    grace = GraceController(clock)
    outputs: list[SimulationOutput] = []
    input_index = 0
    try:
        for second in range(duration_seconds + 1):
            if second:
                clock.advance(1)
            if input_index + 1 < len(inputs) and inputs[input_index + 1].elapsed_second == second:
                input_index += 1
            current = inputs[input_index]
            counter.observe(current.sample)
            now = clock.now_utc()
            local_day = now.astimezone(ZoneInfo(zone)).date().isoformat()
            used = counter.seconds(local_day)
            decision = evaluate(
                current.policy,
                now=now,
                daily_used_seconds=used,
                category_used_seconds=current.category_used_seconds,
                app_id=current.sample.app_id,
                category_id=current.category_id,
            )
            step = grace.observe(decision)
            outputs.append(SimulationOutput(
                second, now, used, decision.allowed, step.effective_allowed,
                decision.reason_code.value, step.warning_seconds,
                step.grace_remaining_seconds,
            ))
    finally:
        counter.close()
    return tuple(outputs)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the B03 three-minute policy/grace scenario")
    parser.add_argument("--quota-seconds", type=int, default=180)
    parser.add_argument("--duration-seconds", type=int, default=245)
    args = parser.parse_args()
    policy = PolicySnapshot(
        version=1,
        timezone_name="UTC",
        schedules=(ScheduleWindow("demo-slot", frozenset({1, 2, 3, 4, 5, 6, 7}), time(10), time(10, 30)),),
        daily_quota_seconds=args.quota_seconds,
    )
    sample = Sample(True, True, True, 0, True, "demo-app")
    with TemporaryDirectory() as directory:
        output = simulate(
            datetime(2026, 11, 2, 10, tzinfo=timezone.utc),
            args.duration_seconds,
            (SimulationInput(0, sample, policy),),
            Path(directory) / "usage.db",
        )
    changes = [row for index, row in enumerate(output) if index == 0 or (
        row.reason_code, row.warning_seconds, row.effective_allowed
    ) != (
        output[index - 1].reason_code,
        output[index - 1].warning_seconds,
        output[index - 1].effective_allowed,
    )]
    for row in changes:
        print(json.dumps({
            "second": row.elapsed_second,
            "used": row.daily_used_seconds,
            "reason": row.reason_code,
            "effective_allowed": row.effective_allowed,
            "warning_seconds": row.warning_seconds,
            "grace_remaining_seconds": row.grace_remaining_seconds,
        }))


if __name__ == "__main__":
    main()
