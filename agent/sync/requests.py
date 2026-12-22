"""Durable child request queue; remove only after matching server response."""

from __future__ import annotations

import json
import logging
import sqlite3
import uuid
from collections.abc import Mapping
from functools import lru_cache
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource

from agent.sync.outbox import EventTransport


@lru_cache(maxsize=1)
def _validator() -> Draft202012Validator:
    directory = Path(__file__).resolve().parents[2] / "contracts" / "schemas"
    schema = json.loads((directory / "request.schema.json").read_text(encoding="utf-8"))
    common = json.loads((directory / "common.schema.json").read_text(encoding="utf-8"))
    registry = Registry().with_resource(common["$id"], Resource.from_contents(common))
    return Draft202012Validator(schema, registry=registry, format_checker=FormatChecker())


class RequestOutbox:
    def __init__(self, database: Path) -> None:
        self.connection = sqlite3.connect(database)
        self.connection.execute("CREATE TABLE IF NOT EXISTS requests (request_id TEXT PRIMARY KEY, body TEXT NOT NULL)")
        self.connection.commit()

    def enqueue(self, request: Mapping[str, Any]) -> None:
        errors = list(_validator().iter_errors(dict(request)))
        if errors:
            raise ValueError(f"request contract invalid: {errors[0].message}")
        request_id = str(uuid.UUID(str(request["request_id"])))
        if request_id != request["request_id"]:
            raise ValueError("request ID must be canonical")
        current = self.connection.execute("SELECT body FROM requests WHERE request_id=?", (request_id,)).fetchone()
        if current is not None:
            if json.loads(current[0]) != dict(request):
                raise ValueError("conflicting replay of request ID")
            return
        body = json.dumps(dict(request), sort_keys=True, separators=(",", ":"), allow_nan=False)
        with self.connection:
            self.connection.execute("INSERT INTO requests(request_id, body) VALUES (?, ?)", (request_id, body))

    def pending(self) -> list[dict[str, Any]]:
        rows = self.connection.execute("SELECT body FROM requests ORDER BY rowid").fetchall()
        return [json.loads(row[0]) for row in rows]

    def flush(self, transport: EventTransport, access_token: str) -> int:
        acknowledged = 0
        for request in self.pending():
            body = json.dumps(request, separators=(",", ":")).encode("utf-8")
            status, _, response_body = transport.request(
                "POST", "/api/v1/agent/requests", body=body,
                headers={"Authorization": f"Bearer {access_token}", "Content-Type": "application/json"},
            )
            if status in {400, 422}:
                # Permanent contract/business rejection (e.g. stale local_date after
                # midnight): drop this entry so later child requests are not blocked forever.
                logging.warning("request_permanently_rejected status=%d request_id=%s", status, request["request_id"])
                with self.connection:
                    self.connection.execute("DELETE FROM requests WHERE request_id=?", (request["request_id"],))
                continue
            if status != 200:
                raise ConnectionError(f"request rejected: HTTP {status}")
            response = json.loads(response_body)
            if (response.get("request_id") != request["request_id"]
                    or response.get("request_type") != request["request_type"]
                    or response.get("status") not in {"pending", "approved", "rejected", "expired"}):
                raise ValueError("invalid request acknowledgement")
            with self.connection:
                self.connection.execute("DELETE FROM requests WHERE request_id=?", (request["request_id"],))
            acknowledged += 1
        return acknowledged

    def close(self) -> None:
        self.connection.close()
