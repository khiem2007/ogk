"""OpenGuard Kids M1-M6 Lab Observer (Python standard library only).

Subcommands:
  watch <output.csv>         Poll Agent status.json (~250 ms), print live telemetry & write CSV.
  snapshot <pending.json>    Capture pending event UUIDs from Agent SQLite outbox.
  verify <pending.json>      Reconcile captured UUIDs against Agent outbox and Server SQLite DB.
  stats <policy-latency.csv> Compute n, mean, p50 (median), p95 (nearest rank), max & >60s count.
"""

from __future__ import annotations

import argparse
from collections import Counter
import csv
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import sqlite3
import statistics
import sys
import time
import urllib.parse
from typing import Any


DEFAULT_PROGRAM_DATA = Path(os.environ.get("ProgramData", r"C:\ProgramData"))
DEFAULT_STATUS_PATH = DEFAULT_PROGRAM_DATA / "OpenGuardKidsB05" / "status.json"
DEFAULT_AGENT_DB = DEFAULT_PROGRAM_DATA / "OpenGuardKidsB05" / "events.sqlite"
DEFAULT_SERVER_DB = DEFAULT_PROGRAM_DATA / "OpenGuardKidsProjectLab" / "server.db"

WATCH_CSV_FIELDS = (
    "utc",
    "elapsed_s",
    "connectivity",
    "applied_policy_version",
    "dns_active",
    "measured_active_seconds",
    "service_pid",
    "helper_pid",
)


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _refuse_existing(path: Path) -> None:
    if path.exists():
        raise SystemExit(
            f"Refusing to overwrite existing file: {path}\n"
            "Use a new filename (e.g. -02, -03) for each run."
        )


def _sqlite_readonly_uri(db_path: Path) -> str:
    resolved = db_path.resolve()
    encoded = urllib.parse.quote(resolved.as_posix(), safe="/:")
    return f"file:{encoded}?mode=ro"


def _connect_readonly(db_path: Path) -> sqlite3.Connection:
    if not db_path.is_file():
        raise FileNotFoundError(f"SQLite database not found: {db_path}")
    return sqlite3.connect(_sqlite_readonly_uri(db_path), uri=True, timeout=5.0)


def _read_status(status_path: Path) -> dict[str, Any] | None:
    try:
        raw = status_path.read_text(encoding="utf-8-sig")
        data = json.loads(raw)
        return data if isinstance(data, dict) else None
    except (OSError, json.JSONDecodeError, UnicodeDecodeError):
        return None


def _fmt_cell(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "True" if value else "False"
    return str(value)


def cmd_watch(args: argparse.Namespace) -> int:
    output_path = Path(args.output)
    _refuse_existing(output_path)
    if args.interval <= 0:
        raise SystemExit("--interval must be positive.")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    status_path = Path(args.status_path)
    start_mono = time.monotonic()

    header_line = (
        f"{'elapsed_s':>9}  {'connectivity':<12}  {'ver':>4}  {'dns':<5}  "
        f"{'usage_s':>8}  {'svc_pid':>7}  {'hlp_pid':>7}"
    )
    print(header_line, flush=True)
    print("-" * len(header_line), flush=True)

    count = 0
    try:
        with output_path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=WATCH_CSV_FIELDS)
            writer.writeheader()
            handle.flush()

            while True:
                tick_started = time.monotonic()
                elapsed_s = tick_started - start_mono
                utc_iso = _utc_now_iso()
                status = _read_status(status_path)

                if status is None:
                    row = {
                        "utc": utc_iso,
                        "elapsed_s": f"{elapsed_s:.3f}",
                        "connectivity": "unavailable",
                        "applied_policy_version": "",
                        "dns_active": "",
                        "measured_active_seconds": "",
                        "service_pid": "",
                        "helper_pid": "",
                    }
                else:
                    row = {
                        "utc": utc_iso,
                        "elapsed_s": f"{elapsed_s:.3f}",
                        "connectivity": _fmt_cell(status.get("connectivity", "unknown")),
                        "applied_policy_version": _fmt_cell(status.get("applied_policy_version")),
                        "dns_active": _fmt_cell(status.get("dns_active")),
                        "measured_active_seconds": _fmt_cell(status.get("measured_active_seconds")),
                        "service_pid": _fmt_cell(status.get("service_pid")),
                        "helper_pid": _fmt_cell(status.get("helper_pid")),
                    }

                writer.writerow(row)
                handle.flush()
                count += 1

                print(
                    f"{row['elapsed_s']:>9}  {row['connectivity']:<12}  "
                    f"{(row['applied_policy_version'] or '-'):>4}  "
                    f"{(row['dns_active'] or '-'):<5}  "
                    f"{(row['measured_active_seconds'] or '-'):>8}  "
                    f"{(row['service_pid'] or '-'):>7}  "
                    f"{(row['helper_pid'] or '-'):>7}",
                    flush=True,
                )

                if args.max_samples is not None and count >= args.max_samples:
                    break

                next_tick = start_mono + count * args.interval
                sleep_for = next_tick - time.monotonic()
                if sleep_for > 0:
                    time.sleep(sleep_for)
    except KeyboardInterrupt:
        print(f"\nStopped watch after {count} sample(s). Saved to {output_path}", flush=True)
        return 0

    print(f"Completed watch ({count} sample(s)). Saved to {output_path}", flush=True)
    return 0


def cmd_snapshot(args: argparse.Namespace) -> int:
    output_path = Path(args.output)
    _refuse_existing(output_path)

    agent_db = Path(args.agent_db)
    try:
        conn = _connect_readonly(agent_db)
    except (FileNotFoundError, sqlite3.Error) as exc:
        raise SystemExit(f"Cannot read Agent outbox database ({agent_db}): {exc}") from exc

    try:
        rows = conn.execute("SELECT event_id, body FROM events ORDER BY rowid").fetchall()
    except sqlite3.Error as exc:
        raise SystemExit(f"Failed querying Agent outbox ({agent_db}): {exc}") from exc
    finally:
        conn.close()

    if not rows:
        print(
            "Empty backlog: 0 pending events in Agent outbox. "
            "Generate activity while API is unavailable and run snapshot again.",
            flush=True,
        )
        return 2

    event_ids: list[str] = []
    by_type: Counter[str] = Counter()
    for event_id, raw_body in rows:
        event_ids.append(str(event_id))
        try:
            body = json.loads(raw_body)
            event_type = str(body.get("event_type", "unknown"))
        except (TypeError, json.JSONDecodeError):
            event_type = "unparseable"
        by_type[event_type] += 1

    payload = {
        "captured_at_utc": _utc_now_iso(),
        "agent_db": str(agent_db),
        "expected": len(event_ids),
        "event_ids": event_ids,
        "by_event_type": dict(sorted(by_type.items())),
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(
        f"Snapshot saved: {output_path} | expected={len(event_ids)} | "
        f"types={dict(sorted(by_type.items()))}",
        flush=True,
    )
    return 0


def _count_ids_in_table(conn: sqlite3.Connection, table: str, event_ids: list[str]) -> Counter[str]:
    counts: Counter[str] = Counter()
    # Chunk queries to stay well below SQLite's parameter limit (999).
    chunk_size = 500
    for offset in range(0, len(event_ids), chunk_size):
        chunk = event_ids[offset : offset + chunk_size]
        placeholders = ",".join("?" for _ in chunk)
        query = f"SELECT event_id, COUNT(*) FROM {table} WHERE event_id IN ({placeholders}) GROUP BY event_id"
        for event_id, cnt in conn.execute(query, chunk):
            counts[str(event_id)] += int(cnt)
    return counts


def cmd_verify(args: argparse.Namespace) -> int:
    snapshot_path = Path(args.snapshot)
    if not snapshot_path.is_file():
        raise SystemExit(f"Snapshot file not found: {snapshot_path}")

    snapshot = json.loads(snapshot_path.read_text(encoding="utf-8-sig"))
    raw_ids = snapshot.get("event_ids")
    if not isinstance(raw_ids, list):
        raise SystemExit(f"Invalid snapshot format (missing event_ids list): {snapshot_path}")

    event_ids = list(dict.fromkeys(str(item) for item in raw_ids))
    expected = len(event_ids)
    if expected == 0:
        print("FAIL: expected=0 (empty snapshot cannot verify loss or duplication).", flush=True)
        return 2

    agent_db = Path(args.agent_db)
    server_db = Path(args.server_db)

    try:
        agent_conn = _connect_readonly(agent_db)
    except (FileNotFoundError, sqlite3.Error) as exc:
        raise SystemExit(f"Cannot read Agent outbox database ({agent_db}): {exc}") from exc
    try:
        pending_counts = _count_ids_in_table(agent_conn, "events", event_ids)
    finally:
        agent_conn.close()

    try:
        server_conn = _connect_readonly(server_db)
    except (FileNotFoundError, sqlite3.Error) as exc:
        raise SystemExit(f"Cannot read Server database ({server_db}): {exc}") from exc
    try:
        usage_counts = _count_ids_in_table(server_conn, "usage_intervals", event_ids)
        event_counts = _count_ids_in_table(server_conn, "device_events", event_ids)
    finally:
        server_conn.close()

    still_pending_ids = [eid for eid in event_ids if pending_counts[eid] > 0]
    missing_ids: list[str] = []
    duplicate_ids: list[str] = []
    matched_usage = 0
    matched_device_events = 0

    for eid in event_ids:
        u_cnt = usage_counts[eid]
        e_cnt = event_counts[eid]
        total = u_cnt + e_cnt
        if total == 0:
            missing_ids.append(eid)
        elif total > 1:
            duplicate_ids.append(eid)
        else:
            matched_usage += u_cnt
            matched_device_events += e_cnt

    verified_ok = (
        expected > 0
        and len(still_pending_ids) == 0
        and len(missing_ids) == 0
        and len(duplicate_ids) == 0
    )

    print(f"checked_at_utc : {_utc_now_iso()}", flush=True)
    print(f"snapshot       : {snapshot_path}", flush=True)
    print(f"expected       : {expected}", flush=True)
    print(f"still_pending  : {len(still_pending_ids)}", flush=True)
    print(f"missing        : {len(missing_ids)}", flush=True)
    print(f"duplicate      : {len(duplicate_ids)}", flush=True)
    print(f"in_usage_table : {matched_usage}", flush=True)
    print(f"in_event_table : {matched_device_events}", flush=True)
    print(f"status         : {'PASS' if verified_ok else 'PENDING_OR_MISMATCH'}", flush=True)

    return 0 if verified_ok else 1


def compute_latency_stats(latencies: list[float], threshold_s: float = 60.0) -> dict[str, Any]:
    if not latencies:
        raise ValueError("No latency samples provided.")
    ordered = sorted(latencies)
    n = len(ordered)
    mean_s = statistics.fmean(ordered)
    p50_s = statistics.median(ordered)
    p95_index = max(1, math.ceil(0.95 * n)) - 1
    p95_s = ordered[p95_index]
    min_s = ordered[0]
    max_s = ordered[-1]
    over_threshold = sum(1 for value in ordered if value > threshold_s)
    return {
        "n": n,
        "min_s": min_s,
        "mean_s": mean_s,
        "p50_s": p50_s,
        "p95_s": p95_s,
        "p95_rank": p95_index + 1,
        "max_s": max_s,
        "threshold_s": threshold_s,
        "over_threshold": over_threshold,
    }


def cmd_stats(args: argparse.Namespace) -> int:
    csv_path = Path(args.csv_path)
    if not csv_path.is_file():
        raise SystemExit(f"CSV file not found: {csv_path}")

    latencies: list[float] = []
    versions: list[int] = []
    with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        required = {"version", "click_s", "applied_s"}
        fieldnames = set(reader.fieldnames or ())
        if not required.issubset(fieldnames):
            raise SystemExit(
                f"CSV header must include {sorted(required)}, got {sorted(fieldnames)}.\n"
                "Do not pass the raw watch CSV directly to stats; create policy-latency.csv with "
                "columns: version,click_s,applied_s"
            )
        for line_no, row in enumerate(reader, start=2):
            if not any((v or "").strip() for v in row.values()):
                continue
            try:
                version = int(str(row["version"]).strip())
                click_s = float(str(row["click_s"]).strip())
                applied_s = float(str(row["applied_s"]).strip())
            except (TypeError, ValueError) as exc:
                raise SystemExit(
                    f"Invalid numeric value on line {line_no} of {csv_path}: {row}"
                ) from exc
            delta = applied_s - click_s
            if delta < 0:
                raise SystemExit(
                    f"Negative latency on line {line_no} (version={version}): "
                    f"applied_s ({applied_s}) < click_s ({click_s})."
                )
            versions.append(version)
            latencies.append(delta)

    if not latencies:
        raise SystemExit(f"No data rows found in {csv_path}.")

    summary = compute_latency_stats(latencies, threshold_s=args.threshold)
    print(f"Input CSV        : {csv_path}")
    print(f"Samples (n)      : {summary['n']}")
    print(f"Versions range   : {min(versions)} -> {max(versions)}")
    print(f"Min (s)          : {summary['min_s']:.3f}")
    print(f"Mean (s)         : {summary['mean_s']:.3f}")
    print(f"p50 median (s)   : {summary['p50_s']:.3f}")
    print(f"p95 rank #{summary['p95_rank']:<2} (s) : {summary['p95_s']:.3f}")
    print(f"Max (s)          : {summary['max_s']:.3f}")
    print(f"Count > {summary['threshold_s']:.0f} s    : {summary['over_threshold']}")

    if summary["n"] < 30:
        print("NOTE             : Fewer than 30 samples; M4 requires at least 30 completed samples.")
    if summary["over_threshold"] > 0:
        print(f"THRESHOLD        : FAIL ({summary['over_threshold']} sample(s) exceeded {summary['threshold_s']:.0f} s)")
        return 1
    print(f"THRESHOLD        : PASS (all samples <= {summary['threshold_s']:.0f} s)")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ogk_lab_observer.py",
        description="OpenGuard Kids M1-M6 measurement & backlog verification observer.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    p_watch = subparsers.add_parser("watch", help="Poll Agent status.json and record CSV.")
    p_watch.add_argument("output", help="Path to new CSV file (refuses overwrite).")
    p_watch.add_argument(
        "--status-path",
        default=str(DEFAULT_STATUS_PATH),
        help=f"Path to Agent status.json (default: {DEFAULT_STATUS_PATH}).",
    )
    p_watch.add_argument(
        "--interval",
        type=float,
        default=0.25,
        help="Polling interval in seconds (default: 0.25).",
    )
    p_watch.add_argument(
        "--max-samples",
        type=int,
        default=None,
        help="Optional sample cap (primarily for automated testing).",
    )
    p_watch.set_defaults(func=cmd_watch)

    p_snap = subparsers.add_parser("snapshot", help="Capture pending event UUIDs from Agent outbox.")
    p_snap.add_argument("output", help="Path to new JSON file (refuses overwrite).")
    p_snap.add_argument(
        "--agent-db",
        default=str(DEFAULT_AGENT_DB),
        help=f"Path to Agent events.sqlite (default: {DEFAULT_AGENT_DB}).",
    )
    p_snap.set_defaults(func=cmd_snapshot)

    p_verify = subparsers.add_parser(
        "verify", help="Verify captured pending UUIDs were synced to Server without loss/duplicates."
    )
    p_verify.add_argument("snapshot", help="Path to pending snapshot JSON created by snapshot.")
    p_verify.add_argument(
        "--agent-db",
        default=str(DEFAULT_AGENT_DB),
        help=f"Path to Agent events.sqlite (default: {DEFAULT_AGENT_DB}).",
    )
    p_verify.add_argument(
        "--server-db",
        default=str(DEFAULT_SERVER_DB),
        help=f"Path to Server server.db (default: {DEFAULT_SERVER_DB}).",
    )
    p_verify.set_defaults(func=cmd_verify)

    p_stats = subparsers.add_parser(
        "stats", help="Compute M4 policy latency summary from version,click_s,applied_s CSV."
    )
    p_stats.add_argument("csv_path", help="Path to policy-latency.csv.")
    p_stats.add_argument(
        "--threshold",
        type=float,
        default=60.0,
        help="Policy latency threshold in seconds (default: 60.0).",
    )
    p_stats.set_defaults(func=cmd_stats)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
