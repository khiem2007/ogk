"""SQLite event outbox: persist before transport, delete only acknowledged IDs."""

from __future__ import annotations

import json
import sqlite3
import uuid
from collections.abc import Mapping
from functools import lru_cache
from pathlib import Path
from typing import Any, Protocol

from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource

from contracts.storage_encryption import StorageCipher
from agent.sync.storage import decode_storage_text, encode_storage_text


@lru_cache(maxsize=1)
def _validator() -> Draft202012Validator:
    directory = Path(__file__).resolve().parents[2] / "contracts" / "schemas"
    event_schema = json.loads((directory / "event.schema.json").read_text(encoding="utf-8"))
    common_schema = json.loads((directory / "common.schema.json").read_text(encoding="utf-8"))
    registry = Registry().with_resource(common_schema["$id"], Resource.from_contents(common_schema))
    return Draft202012Validator(event_schema, registry=registry, format_checker=FormatChecker())


class EventTransport(Protocol):
    def request(self, method: str, path: str, *, body: bytes | None = None, headers: Mapping[str, str] | None = None) -> tuple[int, dict[str, str], bytes]: ...


class EventOutbox:
    def __init__(self, database: Path, cipher: StorageCipher | None = None) -> None:
        self.cipher = cipher
        self.connection = sqlite3.connect(database)
        self.connection.execute(
            "CREATE TABLE IF NOT EXISTS events (event_id TEXT PRIMARY KEY, body TEXT NOT NULL)"
        )
        self.connection.commit()

    def enqueue(self, event: Mapping[str, Any]) -> None:
        errors = list(_validator().iter_errors(dict(event)))
        if errors:
            raise ValueError(f"event contract invalid: {errors[0].message}")
        event_id = str(uuid.UUID(str(event["event_id"])))
        if event_id != event["event_id"]:
            raise ValueError("event_id must be a canonical UUID")
        serialized = json.dumps(dict(event), separators=(",", ":"), allow_nan=False)
        existing = self.connection.execute("SELECT body FROM events WHERE event_id=?", (event_id,)).fetchone()
        if existing is not None:
            stored = decode_storage_text(existing[0], self.cipher, context="agent.events.body")
            if json.loads(stored) != dict(event):
                raise ValueError("conflicting replay of event ID")
            return
        with self.connection:
            self.connection.execute(
                "INSERT INTO events(event_id, body) VALUES (?, ?)",
                (event_id, encode_storage_text(serialized, self.cipher, context="agent.events.body")),
            )

    def pending(self, limit: int = 100) -> list[dict[str, Any]]:
        if not 1 <= limit <= 100:
            raise ValueError("batch limit must be between 1 and 100")
        rows = self.connection.execute(
            "SELECT body FROM events ORDER BY rowid LIMIT ?", (limit,)
        ).fetchall()
        return [
            json.loads(decode_storage_text(row[0], self.cipher, context="agent.events.body"))
            for row in rows
        ]

    def flush(self, transport: EventTransport, access_token: str) -> int:
        events = self.pending()
        if not events:
            return 0
        body = json.dumps({"events": events}, separators=(",", ":")).encode("utf-8")
        status, _, response_body = transport.request(
            "POST",
            "/api/v1/agent/events/batch",
            body=body,
            headers={"Authorization": f"Bearer {access_token}", "Content-Type": "application/json"},
        )
        if status != 200:
            raise ConnectionError(f"event batch rejected: HTTP {status}")
        response = json.loads(response_body)
        acknowledged = response.get("acknowledged_event_ids")
        sent = {event["event_id"] for event in events}
        if (not isinstance(acknowledged, list)
                or any(not isinstance(item, str) for item in acknowledged)
                or len(set(acknowledged)) != len(acknowledged)
                or not set(acknowledged) <= sent):
            raise ValueError("invalid event acknowledgement")
        with self.connection:
            self.connection.executemany(
                "DELETE FROM events WHERE event_id=?", ((event_id,) for event_id in acknowledged)
            )
        return len(acknowledged)

    def close(self) -> None:
        self.connection.close()
