"""Durable command delivery and acknowledgement boundary for the agent."""

from __future__ import annotations

import json
import sqlite3
import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Protocol

from agent.core.clock import Clock
from agent.core.server_time import ServerTimeGuard
from agent.sync.outbox import EventTransport
from agent.sync.storage import decode_storage_text, encode_storage_text
from contracts.storage_encryption import StorageCipher


@dataclass(frozen=True)
class ExecutionResult:
    status: str  # executed or failed
    result_code: str


class CommandExecutor(Protocol):
    def execute(self, command: Mapping[str, Any]) -> ExecutionResult:
        """Return a result code only after session-side effects are confirmed.

        The executor must be idempotent by command_id: a crash can occur after
        the side effect and before the result is committed to SQLite.
        """


_COMMAND_TYPES = {
    "LOCK_SESSION",
    "CLEAR_MANUAL_LOCK",
    "TEMPORARY_TIME_EXEMPTION",
    "EXEMPT_UNTIL_LOCAL_DAY_END",
    "DELETE_ALL_DATA",
}


def _parse_time(value: Any) -> datetime:
    if not isinstance(value, str):
        raise ValueError("command timestamp must be a string")
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("command timestamp must include a timezone")
    return parsed.astimezone(timezone.utc)


def _validate_command(command: Mapping[str, Any]) -> tuple[str, datetime]:
    if set(command) != {"schema_version", "command_id", "command_type", "issued_at", "expires_at", "payload", "status"}:
        raise ValueError("command fields invalid")
    if command["schema_version"] != 1 or command["command_type"] not in _COMMAND_TYPES:
        raise ValueError("unsupported command")
    command_id = str(uuid.UUID(str(command["command_id"])))
    if command_id != command["command_id"]:
        raise ValueError("command ID must be canonical")
    if command["status"] not in {"queued", "delivered"}:
        raise ValueError("command is not pending")
    issued = _parse_time(command["issued_at"])
    expires = _parse_time(command["expires_at"])
    if expires <= issued or expires - issued > timedelta(days=1):
        raise ValueError("command expiry invalid")
    payload = command["payload"]
    if not isinstance(payload, dict):
        raise ValueError("command payload invalid")
    kind = command["command_type"]
    if kind in {"LOCK_SESSION", "CLEAR_MANUAL_LOCK", "DELETE_ALL_DATA"} and payload:
        raise ValueError("command payload invalid")
    if kind == "TEMPORARY_TIME_EXEMPTION":
        if set(payload) != {"grant_id", "duration_seconds", "scope"} or payload["duration_seconds"] != 900 or payload["scope"] != "time_limits":
            raise ValueError("command payload invalid")
        uuid.UUID(str(payload["grant_id"]))
    if kind == "EXEMPT_UNTIL_LOCAL_DAY_END":
        if set(payload) != {"grant_id", "scope"} or payload["scope"] != "time_limits":
            raise ValueError("command payload invalid")
        uuid.UUID(str(payload["grant_id"]))
    return command_id, expires


class CommandInbox:
    def __init__(
        self,
        database: Path,
        clock: Clock,
        *,
        time_guard: ServerTimeGuard | None = None,
        cipher: StorageCipher | None = None,
    ) -> None:
        self.clock = clock
        self.time_guard = time_guard
        self.cipher = cipher
        self.connection = sqlite3.connect(database)
        self.connection.execute(
            "CREATE TABLE IF NOT EXISTS commands (command_id TEXT PRIMARY KEY, body TEXT NOT NULL, result TEXT)"
        )
        self.connection.commit()

    def ingest(self, command: Mapping[str, Any]) -> None:
        command_id, _ = _validate_command(command)
        body = json.dumps(dict(command), sort_keys=True, separators=(",", ":"), allow_nan=False)
        existing = self.connection.execute("SELECT body FROM commands WHERE command_id=?", (command_id,)).fetchone()
        if existing is not None:
            stored = decode_storage_text(existing[0], self.cipher, context="agent.commands.body")
            original = json.loads(stored)
            # The server may change queued -> delivered, but not command intent.
            original.pop("status")
            current = dict(command)
            current.pop("status")
            if original != current:
                raise ValueError("conflicting replay of command ID")
            return
        with self.connection:
            self.connection.execute(
                "INSERT INTO commands(command_id, body) VALUES (?, ?)",
                (command_id, encode_storage_text(body, self.cipher, context="agent.commands.body")),
            )

    def poll(self, transport: EventTransport, access_token: str) -> int:
        status, _, body = transport.request(
            "GET", "/api/v1/agent/commands", headers={"Authorization": f"Bearer {access_token}"}
        )
        if status != 200:
            raise ConnectionError(f"command poll rejected: HTTP {status}")
        response = json.loads(body)
        if not isinstance(response, dict) or not isinstance(response.get("commands"), list):
            raise ValueError("invalid command poll response")
        if self.time_guard is not None:
            self.time_guard.update(_parse_time(response["server_time"]))
        for command in response["commands"]:
            if not isinstance(command, dict):
                raise ValueError("invalid command poll response")
            self.ingest(command)
        return len(response["commands"])

    def process(self, executor: CommandExecutor) -> int:
        if self.time_guard is not None and self.time_guard.suspect:
            raise RuntimeError("clock skew prevents command execution")
        rows = self.connection.execute("SELECT command_id, body FROM commands WHERE result IS NULL ORDER BY rowid").fetchall()
        processed = 0
        for command_id, stored_body in rows:
            body = decode_storage_text(stored_body, self.cipher, context="agent.commands.body")
            command = json.loads(body)
            _, expires = _validate_command(command)
            now = self.clock.now_utc().astimezone(timezone.utc)
            recover=getattr(executor,'recover',None)
            recovered=recover(command) if recover is not None else None
            if recovered is None and now >= expires:
                status, code = "expired", "COMMAND_EXPIRED"
            else:
                # Unexpected executor errors remain pending for retry. The
                # executor handles idempotency if it already applied a change.
                execution = recovered if recovered is not None else executor.execute(command)
                if execution.status not in {"executed", "failed"}:
                    raise ValueError("executor returned invalid status")
                code = execution.result_code
                if not isinstance(code, str) or not code or len(code) > 64 or any(c not in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_" for c in code):
                    raise ValueError("executor returned invalid result code")
                status = execution.status
            result = {
                "schema_version": 1,
                "command_id": command_id,
                "status": status,
                "observed_at": now.isoformat().replace("+00:00", "Z"),
                "result_code": code,
            }
            with self.connection:
                self.connection.execute("UPDATE commands SET result=? WHERE command_id=? AND result IS NULL", (json.dumps(result, separators=(",", ":")), command_id))
            processed += 1
        return processed

    def flush_acks(self, transport: EventTransport, access_token: str) -> int:
        rows = self.connection.execute("SELECT command_id, result FROM commands WHERE result IS NOT NULL ORDER BY rowid").fetchall()
        acknowledged = 0
        for command_id, serialized in rows:
            result = json.loads(serialized)
            status, _, body = transport.request(
                "POST", f"/api/v1/agent/commands/{command_id}/ack",
                body=serialized.encode("utf-8"),
                headers={"Authorization": f"Bearer {access_token}", "Content-Type": "application/json"},
            )
            if status != 200:
                raise ConnectionError(f"command ACK rejected: HTTP {status}")
            response = json.loads(body)
            if response.get("command_id") != command_id or response.get("status") != result["status"]:
                raise ValueError("invalid command ACK response")
            with self.connection:
                self.connection.execute("DELETE FROM commands WHERE command_id=? AND result=?", (command_id, serialized))
            acknowledged += 1
        return acknowledged

    def close(self) -> None:
        self.connection.close()
