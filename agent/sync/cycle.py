"""One synchronous heartbeat and reconciliation cycle for the service caller."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from agent.core.server_time import ServerTimeGuard
from agent.sync.commands import CommandExecutor, CommandInbox
from agent.sync.outbox import EventOutbox, EventTransport
from agent.sync.policy_cache import SignedPolicyCache
from agent.sync.requests import RequestOutbox


@dataclass(frozen=True)
class SyncResult:
    desired_policy_version: int
    policy_fetched: bool
    events_acknowledged: int
    requests_acknowledged: int
    commands_received: int
    commands_processed: int
    commands_acknowledged: int


class AgentSyncCycle:
    def __init__(
        self,
        transport: EventTransport,
        policy_cache: SignedPolicyCache,
        event_outbox: EventOutbox,
        command_inbox: CommandInbox | None,
        time_guard: ServerTimeGuard,
        request_outbox: RequestOutbox | None = None,
    ) -> None:
        self.transport = transport
        self.policy_cache = policy_cache
        self.event_outbox = event_outbox
        self.command_inbox = command_inbox
        self.time_guard = time_guard
        self.request_outbox = request_outbox

    def run(
        self,
        *,
        access_token: str,
        applied_policy_version: int,
        agent_version: str,
        health: dict[str, Any],
        executor: CommandExecutor,
    ) -> SyncResult:
        if (not isinstance(applied_policy_version, int) or isinstance(applied_policy_version, bool)
                or applied_policy_version < 0 or not isinstance(agent_version, str)
                or not 1 <= len(agent_version) <= 64
                or not access_token or not isinstance(health, dict) or len(health) > 8):
            raise ValueError("invalid sync identity or applied version")
        cached = self.policy_cache.load()
        cached_version = cached["policy_version"] if cached is not None else 0
        if applied_policy_version > cached_version:
            raise ValueError("applied policy version exceeds verified cache")
        # This must describe what the Windows service actually applied, not
        # merely the version present in the signed cache.
        request = {
            "applied_policy_version": applied_policy_version,
            "agent_version": agent_version,
            "health": health,
        }
        status, _, response_body = self.transport.request(
            "POST", "/api/v1/agent/heartbeat",
            body=json.dumps(request, separators=(",", ":"), allow_nan=False).encode("utf-8"),
            headers={"Authorization": f"Bearer {access_token}", "Content-Type": "application/json"},
        )
        if status != 200:
            raise ConnectionError(f"heartbeat rejected: HTTP {status}")
        response = json.loads(response_body)
        desired = response.get("desired_policy_version")
        if (not isinstance(desired, int) or isinstance(desired, bool) or desired < 0
                or response.get("connection_state") != "online"):
            raise ValueError("invalid heartbeat response")
        server_time = datetime.fromisoformat(str(response["server_time"]).replace("Z", "+00:00"))
        if server_time.tzinfo is None or server_time.utcoffset() is None:
            raise ValueError("heartbeat server time has no timezone")
        self.time_guard.update(server_time.astimezone(timezone.utc))
        if desired < cached_version:
            raise ValueError("server policy version rolled back")
        policy_fetched = desired > cached_version
        if policy_fetched:
            fetched = self.policy_cache.fetch(self.transport, access_token)
            if fetched["policy_version"] < desired:
                raise ValueError("fetched policy is older than desired version")
        commands_received = commands_processed = commands_acknowledged = 0
        if self.command_inbox is not None:
            commands_received = self.command_inbox.poll(self.transport, access_token)
            if self.time_guard.suspect:
                raise RuntimeError("clock skew prevents command execution")
            commands_processed = self.command_inbox.process(executor)
            commands_acknowledged = self.command_inbox.flush_acks(self.transport, access_token)
        events_acknowledged = self.event_outbox.flush(self.transport, access_token)
        requests_acknowledged = self.request_outbox.flush(self.transport, access_token) if self.request_outbox is not None else 0
        return SyncResult(
            desired, policy_fetched, events_acknowledged, requests_acknowledged,
            commands_received, commands_processed, commands_acknowledged,
        )
