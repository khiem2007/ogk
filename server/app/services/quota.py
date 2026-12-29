"""Synchronized device remaining-time calculation shared across API endpoints.

Mirrors ``agent/core/engine.py`` and ``agent/windows/coordinator.py`` so that
Child Tray, Child Dashboard (``child-view``), and Parent Dashboard all display
identical remaining time (base daily/weekend quota + active ``EXTRA_TIME``
grants - merged measured usage today, bounded by upcoming schedule end or
active ``TEMPORARY_TIME_EXEMPTION`` / ``EXEMPT_UNTIL_LOCAL_DAY_END`` commands).
"""

from __future__ import annotations

import json
from datetime import datetime, time, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import or_
from sqlalchemy.orm import Session

from server.app.auth.security import utc_now
from server.app.models.entities import Child, Command, Device, Grant, Policy, UsageInterval
from server.app.services.policy import parse_policy_document


def _merge_seconds(intervals: list[tuple[datetime, datetime]]) -> int:
    if not intervals:
        return 0
    merged: list[list[datetime]] = []
    for start, end in sorted(intervals, key=lambda item: item[0]):
        if not merged or start > merged[-1][1]:
            merged.append([start, end])
        elif end > merged[-1][1]:
            merged[-1][1] = end
    return int(sum((end - start).total_seconds() for start, end in merged))


def _resolve_timezone(policy: dict[str, Any], child: Child | None) -> ZoneInfo:
    for candidate in (policy.get("timezone"), child.timezone if child else None, "UTC"):
        if candidate:
            try:
                return ZoneInfo(str(candidate))
            except ZoneInfoNotFoundError:
                continue
    return ZoneInfo("UTC")


def _schedule_block_end(
    schedule_slots: list[dict[str, Any]],
    at_utc: datetime,
    tz: ZoneInfo,
) -> datetime | None:
    """Return the UTC end of the contiguous allowed schedule block containing ``at_utc``."""
    if not schedule_slots:
        return None

    def _matching_slot_end(moment_utc: datetime) -> datetime | None:
        local = moment_utc.astimezone(tz)
        dow = local.weekday()  # 0=Mon..6=Sun, matches contract day_of_week
        now_t = local.time()
        for slot in schedule_slots:
            if slot.get("day_of_week") != dow:
                continue
            start_t = time.fromisoformat(str(slot["start"]))
            end_t = time.fromisoformat(str(slot["end"]))
            if start_t <= now_t < end_t:
                return datetime.combine(local.date(), end_t, tz).astimezone(timezone.utc)
        return None

    cursor = _matching_slot_end(at_utc)
    if cursor is None:
        return None
    # Follow immediately adjacent slots (e.g., 09:00-11:00 + 11:00-13:00).
    for _ in range(16):
        nxt = _matching_slot_end(cursor)
        if nxt is None or nxt <= cursor:
            break
        cursor = nxt
    return cursor


def effective_manual_lock(
    db: Session,
    *,
    device_id: str,
    current_policy: Policy | None,
) -> bool:
    """Resolve effective manual lock from latest policy and executed lock/unlock commands."""
    policy = parse_policy_document(current_policy.document_json)["policy"] if current_policy else {}
    manual_lock = bool(policy.get("manual_lock", False))
    latest_command = (
        db.query(Command)
        .filter(
            Command.device_id == device_id,
            Command.type.in_(["LOCK_SESSION", "CLEAR_MANUAL_LOCK"]),
            Command.status == "executed",
            Command.resolved_at.is_not(None),
            *(
                [or_(Command.resolved_at >= current_policy.created_at, Command.issued_at >= current_policy.created_at)]
                if current_policy
                else []
            ),
        )
        .order_by(Command.issued_at.desc(), Command.resolved_at.desc())
        .first()
    )
    if latest_command:
        manual_lock = latest_command.type == "LOCK_SESSION"
    return manual_lock


def compute_device_time_status(
    db: Session,
    *,
    device: Device,
    child: Child | None,
    current_policy: Policy | None,
    manual_lock: bool,
    now_utc: datetime | None = None,
) -> dict[str, Any]:
    """Compute synchronized daily/effective remaining time for ``device``."""
    if current_policy is None:
        return {
            "remaining_seconds_today": None,
            "daily_remaining_seconds": None,
            "daily_quota_seconds_today": None,
            "extra_time_seconds_today": 0,
            "used_seconds_today": 0,
            "remaining_limit_source": None,
        }

    policy = parse_policy_document(current_policy.document_json)["policy"]
    tz = _resolve_timezone(policy, child)

    raw_now = now_utc or utc_now()
    now_aware = (
        raw_now.astimezone(timezone.utc)
        if raw_now.tzinfo is not None
        else raw_now.replace(tzinfo=timezone.utc)
    )
    now_naive = now_aware.replace(tzinfo=None)

    local_now = now_aware.astimezone(tz)
    local_date = local_now.date()
    local_date_iso = local_date.isoformat()
    weekday = local_date.weekday()

    start_utc = datetime(local_date.year, local_date.month, local_date.day, tzinfo=tz).astimezone(timezone.utc).replace(tzinfo=None)
    next_day = local_date + timedelta(days=1)
    end_utc = datetime(next_day.year, next_day.month, next_day.day, tzinfo=tz).astimezone(timezone.utc).replace(tzinfo=None)
    midnight_utc = end_utc.replace(tzinfo=timezone.utc)

    # 1. Measured usage today (deduplicated + merged, identical to /reports/daily).
    seen_events: set[str] = set()
    intervals: list[tuple[datetime, datetime]] = []
    usage_rows = (
        db.query(UsageInterval)
        .filter(
            UsageInterval.device_id == device.id,
            UsageInterval.start_utc < end_utc,
            UsageInterval.end_utc > start_utc,
        )
        .all()
    )
    for row in usage_rows:
        if row.event_id in seen_events:
            continue
        seen_events.add(row.event_id)
        overlap_start = max(row.start_utc, start_utc)
        overlap_end = min(row.end_utc, end_utc)
        if overlap_end > overlap_start:
            intervals.append((overlap_start, overlap_end))
    used_seconds_today = _merge_seconds(intervals)

    # 2. Active EXTRA_TIME grants for today's local date.
    extra_time_seconds = 0
    active_grants = (
        db.query(Grant)
        .filter(
            Grant.device_id == device.id,
            Grant.valid_from <= now_naive,
            Grant.valid_until > now_naive,
        )
        .all()
    )
    for grant in active_grants:
        try:
            scope = json.loads(grant.scope_json)
        except json.JSONDecodeError:
            scope = {}
        if isinstance(scope, dict) and "amount_seconds" in scope:
            grant_day = scope.get("local_date") or grant.local_date
            if grant_day == local_date_iso:
                extra_time_seconds += max(0, int(scope.get("amount_seconds", grant.amount_seconds)))

    # 3. Active TEMPORARY_TIME_EXEMPTION / EXEMPT_UNTIL_LOCAL_DAY_END commands.
    exemption_until: datetime | None = None
    exemption_cmds = (
        db.query(Command)
        .filter(
            Command.device_id == device.id,
            Command.type.in_(["TEMPORARY_TIME_EXEMPTION", "EXEMPT_UNTIL_LOCAL_DAY_END"]),
            Command.status == "executed",
            Command.resolved_at.is_not(None),
            Command.resolved_at >= start_utc - timedelta(seconds=900),
        )
        .all()
    )
    for cmd in exemption_cmds:
        resolved_utc = cmd.resolved_at.replace(tzinfo=timezone.utc)
        resolved_local_date = resolved_utc.astimezone(tz).date()
        cmd_next_day = resolved_local_date + timedelta(days=1)
        cmd_midnight_utc = datetime(
            cmd_next_day.year, cmd_next_day.month, cmd_next_day.day, tzinfo=tz
        ).astimezone(timezone.utc)
        expires_utc = (
            min(resolved_utc + timedelta(seconds=900), cmd_midnight_utc)
            if cmd.type == "TEMPORARY_TIME_EXEMPTION"
            else cmd_midnight_utc
        )
        if resolved_utc <= now_aware < expires_utc:
            if exemption_until is None or expires_utc > exemption_until:
                exemption_until = expires_utc

    # 4. Daily quota (weekday vs weekend) + EXTRA_TIME grants.
    quotas = policy.get("quotas") or {}
    base_quota = (
        quotas.get("weekend_daily_seconds")
        if weekday >= 5 and quotas.get("weekend_daily_seconds") is not None
        else quotas.get("total_daily_seconds")
    )
    if base_quota is not None:
        daily_quota_seconds_today: int | None = max(0, int(base_quota)) + extra_time_seconds
        daily_remaining_seconds: int | None = max(0, daily_quota_seconds_today - used_seconds_today)
    else:
        daily_quota_seconds_today = None
        daily_remaining_seconds = None

    # 5. Schedule window remaining.
    schedule_slots = list(policy.get("schedule") or [])
    schedule_end = _schedule_block_end(schedule_slots, now_aware, tz) if schedule_slots else None
    in_schedule = (not schedule_slots) or (schedule_end is not None)
    schedule_remaining = (
        max(0, int((schedule_end - now_aware).total_seconds()))
        if schedule_end is not None
        else (0 if schedule_slots else None)
    )

    # 6. Combine into unified effective remaining time matching Coordinator / Tray.
    if manual_lock:
        effective_remaining: int | None = 0
        limit_source: str | None = "manual_lock"
    elif exemption_until is not None and ((schedule_slots and not in_schedule) or daily_remaining_seconds == 0):
        effective_remaining = max(0, int((exemption_until - now_aware).total_seconds()))
        limit_source = "time_exemption"
    elif schedule_slots and not in_schedule:
        effective_remaining = 0
        limit_source = "outside_schedule"
    else:
        candidates: list[tuple[str, int]] = []
        if daily_remaining_seconds is not None:
            candidates.append(("daily_quota", daily_remaining_seconds))
        if schedule_slots and schedule_remaining is not None:
            candidates.append(("schedule", schedule_remaining))
        if not candidates:
            effective_remaining = None
            limit_source = None
        else:
            limit_source, effective_remaining = min(candidates, key=lambda item: item[1])
            if exemption_until is not None:
                exemption_secs = max(0, int((exemption_until - now_aware).total_seconds()))
                if exemption_secs > effective_remaining:
                    effective_remaining = exemption_secs
                    limit_source = "time_exemption"

    return {
        "remaining_seconds_today": effective_remaining,
        "daily_remaining_seconds": daily_remaining_seconds,
        "daily_quota_seconds_today": daily_quota_seconds_today,
        "extra_time_seconds_today": extra_time_seconds,
        "used_seconds_today": used_seconds_today,
        "remaining_limit_source": limit_source,
    }
