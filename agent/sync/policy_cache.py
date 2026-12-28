"""Signed policy cache for offline enforcement and version rollback defense."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from agent.core.policy_integrity import verify_policy_snapshot
from agent.sync.outbox import EventTransport
from agent.sync.storage import decode_storage_text, encode_storage_text
from contracts.storage_encryption import StorageCipher


class SignedPolicyCache:
    def __init__(
        self,
        database: Path,
        device_id: str,
        trusted_keys: Mapping[str, bytes],
        cipher: StorageCipher | None = None,
    ) -> None:
        self.device_id = device_id
        self.trusted_keys = trusted_keys
        self.cipher = cipher
        self.connection = sqlite3.connect(database)
        self.connection.execute(
            "CREATE TABLE IF NOT EXISTS policy_cache (slot INTEGER PRIMARY KEY CHECK(slot=1), version INTEGER NOT NULL, body TEXT NOT NULL)"
        )
        self.connection.commit()

    @property
    def version(self) -> int:
        row = self.connection.execute("SELECT version FROM policy_cache WHERE slot=1").fetchone()
        return row[0] if row else 0

    def load(self) -> dict[str, Any] | None:
        row = self.connection.execute("SELECT version, body FROM policy_cache WHERE slot=1").fetchone()
        if row is None:
            return None
        body = decode_storage_text(row[1], self.cipher, context="agent.policy_cache.body")
        snapshot = json.loads(body)
        verified = verify_policy_snapshot(
            snapshot,
            self.trusted_keys,
            expected_device_id=self.device_id,
            minimum_policy_version=row[0],
        )
        if verified["policy_version"] != row[0]:
            raise ValueError("policy cache version mismatch")
        return verified

    def store(self, snapshot: Mapping[str, Any]) -> dict[str, Any]:
        verified = verify_policy_snapshot(
            snapshot,
            self.trusted_keys,
            expected_device_id=self.device_id,
            minimum_policy_version=self.version,
        )
        current = self.load()
        if current is not None and verified["policy_version"] == current["policy_version"] and verified != current:
            raise ValueError("policy version has conflicting contents")
        serialized = json.dumps(verified, sort_keys=True, separators=(",", ":"), allow_nan=False)
        with self.connection:
            self.connection.execute(
                "INSERT INTO policy_cache(slot, version, body) VALUES (1, ?, ?) "
                "ON CONFLICT(slot) DO UPDATE SET version=excluded.version, body=excluded.body",
                (
                    verified["policy_version"],
                    encode_storage_text(serialized, self.cipher, context="agent.policy_cache.body"),
                ),
            )
        return verified

    def fetch(self, transport: EventTransport, access_token: str) -> dict[str, Any]:
        status, _, body = transport.request(
            "GET", "/api/v1/agent/policy", headers={"Authorization": f"Bearer {access_token}"}
        )
        if status != 200:
            raise ConnectionError(f"policy fetch rejected: HTTP {status}")
        return self.store(json.loads(body))

    def close(self) -> None:
        self.connection.close()
