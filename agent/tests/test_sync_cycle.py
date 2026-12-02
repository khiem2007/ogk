import base64
import json
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from agent.core.clock import FakeClock
from agent.core.server_time import ServerTimeGuard
from agent.sync.commands import CommandInbox, ExecutionResult
from agent.sync.cycle import AgentSyncCycle
from agent.sync.outbox import EventOutbox
from agent.sync.policy_cache import SignedPolicyCache
from agent.sync.requests import RequestOutbox


START = datetime(2026, 12, 2, 10, tzinfo=timezone.utc)
SNAPSHOT = json.loads(Path("contracts/fixtures/policy.valid.json").read_text(encoding="utf-8"))
KEYS = {"test-fixture": base64.b64decode("A6EHv/POEL4dcN0Y50vAmWfk1jCbpQ1fHdyGZBJVMbg=")}


class Transport:
    def __init__(self, command):
        self.command = command
        self.calls = []
        self.heartbeat_status = 200

    def request(self, method, path, *, body=None, headers=None):
        self.calls.append((method, path, json.loads(body) if body else None))
        assert headers["Authorization"] == "Bearer token"
        if path.endswith("/heartbeat"):
            return self.heartbeat_status, {}, json.dumps({
                "server_time": START.isoformat(),
                "desired_policy_version": SNAPSHOT["policy_version"],
                "connection_state": "online",
            }).encode()
        if path.endswith("/policy"):
            return 200, {}, json.dumps(SNAPSHOT).encode()
        if path.endswith("/events/batch"):
            ids = [item["event_id"] for item in json.loads(body)["events"]]
            return 200, {}, json.dumps({"acknowledged_event_ids": ids}).encode()
        if path.endswith("/agent/requests"):
            item = json.loads(body)
            return 200, {}, json.dumps({"request_id": item["request_id"],
                                        "request_type": item["request_type"],
                                        "status": "pending"}).encode()
        if path.endswith("/agent/commands"):
            return 200, {}, json.dumps({"commands": [self.command], "server_time": START.isoformat()}).encode()
        if path.endswith("/ack"):
            result = json.loads(body)
            return 200, {}, json.dumps({"command_id": result["command_id"], "status": result["status"]}).encode()
        raise AssertionError(path)


class Executor:
    def __init__(self):
        self.calls = []

    def execute(self, command):
        self.calls.append(command["command_id"])
        return ExecutionResult("executed", "SESSION_CONFIRMED")


def make_cycle(tmp_path):
    clock = FakeClock(START)
    guard = ServerTimeGuard(clock)
    cache = SignedPolicyCache(tmp_path / "policy.db", SNAPSHOT["device_id"], KEYS)
    outbox = EventOutbox(tmp_path / "events.db")
    inbox = CommandInbox(tmp_path / "commands.db", clock, time_guard=guard)
    requests = RequestOutbox(tmp_path / "requests.db")
    command = {
        "schema_version": 1,
        "command_id": str(uuid.uuid4()),
        "command_type": "LOCK_SESSION",
        "issued_at": START.isoformat(),
        "expires_at": (START + timedelta(minutes=5)).isoformat(),
        "payload": {},
        "status": "delivered",
    }
    transport = Transport(command)
    return AgentSyncCycle(transport, cache, outbox, inbox, guard, requests), transport, clock


def test_cycle_heartbeat_policy_event_command_and_ack(tmp_path):
    cycle, transport, _ = make_cycle(tmp_path)
    event_id = str(uuid.uuid4())
    cycle.event_outbox.enqueue({
        "schema_version": 1, "event_id": event_id, "boot_id": str(uuid.uuid4()),
        "sequence": 1, "observed_at": START.isoformat(), "event_type": "telemetry.gap",
        "payload": {"started_at": (START - timedelta(minutes=1)).isoformat(),
                    "ended_at": START.isoformat(), "reason_code": "HELPER_UNAVAILABLE"},
    })
    cycle.request_outbox.enqueue({
        "schema_version": 1, "request_id": str(uuid.uuid4()),
        "request_type": "false_positive", "created_at": START.isoformat(),
        "reason": "Blocked by mistake", "payload": {"domain": "example.org"},
    })
    executor = Executor()
    result = cycle.run(access_token="token", applied_policy_version=0,
                       agent_version="test", health={}, executor=executor)
    assert result.policy_fetched
    assert (result.events_acknowledged, result.requests_acknowledged,
            result.commands_processed, result.commands_acknowledged) == (1, 1, 1, 1)
    assert [path for _, path, _ in transport.calls] == [
        "/api/v1/agent/heartbeat", "/api/v1/agent/policy", "/api/v1/agent/events/batch",
        "/api/v1/agent/requests",
        "/api/v1/agent/commands", f"/api/v1/agent/commands/{transport.command['command_id']}/ack",
    ]
    assert transport.calls[0][2]["applied_policy_version"] == 0
    assert cycle.policy_cache.load() == SNAPSHOT
    assert cycle.event_outbox.pending() == []
    assert executor.calls == [transport.command["command_id"]]
    cycle.policy_cache.close()
    cycle.event_outbox.close()
    cycle.command_inbox.close()
    cycle.request_outbox.close()


def test_offline_cycle_preserves_durable_queues(tmp_path):
    cycle, transport, _ = make_cycle(tmp_path)
    cycle.command_inbox.ingest(transport.command)
    transport.heartbeat_status = 503
    executor = Executor()
    with pytest.raises(ConnectionError, match="heartbeat"):
        cycle.run(access_token="token", applied_policy_version=0,
                  agent_version="test", health={}, executor=executor)
    assert executor.calls == []
    assert cycle.command_inbox.connection.execute("SELECT count(*) FROM commands").fetchone()[0] == 1
    cycle.policy_cache.close()
    cycle.event_outbox.close()
    cycle.command_inbox.close()
    cycle.request_outbox.close()


def test_unverified_applied_version_is_not_reported_to_server(tmp_path):
    cycle, transport, _ = make_cycle(tmp_path)
    with pytest.raises(ValueError, match="verified cache"):
        cycle.run(access_token="token", applied_policy_version=3,
                  agent_version="test", health={}, executor=Executor())
    assert transport.calls == []
    cycle.policy_cache.close()
    cycle.event_outbox.close()
    cycle.command_inbox.close()
    cycle.request_outbox.close()
