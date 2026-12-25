import json
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource
from pathlib import Path

from agent.core.clock import FakeClock
from agent.sync.commands import CommandInbox, ExecutionResult


START = datetime(2026, 12, 2, 10, tzinfo=timezone.utc)


def command(*, expires_in=60, kind="LOCK_SESSION", payload=None):
    return {
        "schema_version": 1,
        "command_id": str(uuid.uuid4()),
        "command_type": kind,
        "issued_at": START.isoformat(),
        "expires_at": (START + timedelta(seconds=expires_in)).isoformat(),
        "payload": payload or {},
        "status": "delivered",
    }


class Executor:
    def __init__(self):
        self.executed = []

    def execute(self, value):
        self.executed.append(value["command_id"])
        return ExecutionResult("executed", "SESSION_CONFIRMED")


class Transport:
    def __init__(self, commands=()):
        self.commands = commands
        self.acks = []
        self.fail_ack = False

    def request(self, method, path, *, body=None, headers=None):
        assert headers["Authorization"] == "Bearer token"
        if method == "GET":
            return 200, {}, json.dumps({"commands": self.commands, "server_time": START.isoformat()}).encode()
        assert method == "POST"
        result = json.loads(body)
        self.acks.append(result)
        if self.fail_ack:
            return 503, {}, b""
        return 200, {}, json.dumps({"command_id": result["command_id"], "status": result["status"]}).encode()


def test_persist_intent_result_and_retry_ack_after_restart(tmp_path):
    path = tmp_path / "commands.db"
    clock = FakeClock(START)
    item = command()
    transport = Transport([item])
    inbox = CommandInbox(path, clock)
    assert inbox.poll(transport, "token") == 1
    inbox.close()
    inbox = CommandInbox(path, clock)
    executor = Executor()
    assert inbox.process(executor) == 1
    transport.fail_ack = True
    with pytest.raises(ConnectionError):
        inbox.flush_acks(transport, "token")
    inbox.close()
    inbox = CommandInbox(path, clock)
    inbox.ingest(item)
    assert inbox.process(executor) == 0
    transport.fail_ack = False
    assert inbox.flush_acks(transport, "token") == 1
    assert executor.executed == [item["command_id"]]
    assert transport.acks[-1]["result_code"] == "SESSION_CONFIRMED"
    inbox.close()


def test_expired_command_never_executes_and_conflicting_replay_rejected(tmp_path):
    clock = FakeClock(START)
    inbox = CommandInbox(tmp_path / "commands.db", clock)
    item = command(expires_in=1)
    inbox.ingest(item)
    altered = {**item, "command_type": "CLEAR_MANUAL_LOCK"}
    with pytest.raises(ValueError, match="conflicting replay"):
        inbox.ingest(altered)
    clock.advance(2)
    executor = Executor()
    assert inbox.process(executor) == 1
    assert executor.executed == []
    transport = Transport()
    assert inbox.flush_acks(transport, "token") == 1
    assert transport.acks[0]["status"] == "expired"
    inbox.close()


def test_invalid_payload_and_ack_do_not_execute_or_delete(tmp_path):
    inbox = CommandInbox(tmp_path / "commands.db", FakeClock(START))
    with pytest.raises(ValueError, match="payload"):
        inbox.ingest(command(payload={"unexpected": True}))
    item = command()
    inbox.ingest(item)
    inbox.process(Executor())

    class WrongAck(Transport):
        def request(self, method, path, *, body=None, headers=None):
            return 200, {}, json.dumps({"command_id": str(uuid.uuid4()), "status": "executed"}).encode()

    with pytest.raises(ValueError, match="ACK response"):
        inbox.flush_acks(WrongAck(), "token")
    assert inbox.flush_acks(Transport(), "token") == 1
    inbox.close()


def test_server_command_envelope_matches_shared_schema():
    directory = Path("contracts/schemas")
    schema = json.loads((directory / "command.schema.json").read_text(encoding="utf-8"))
    common = json.loads((directory / "common.schema.json").read_text(encoding="utf-8"))
    registry = Registry().with_resource(common["$id"], Resource.from_contents(common))
    validator = Draft202012Validator(schema, registry=registry, format_checker=FormatChecker())
    for kind in ("LOCK_SESSION", "DELETE_ALL_DATA"):
        assert validator.is_valid(command(kind=kind))


def test_confirmed_failure_is_durable_and_acknowledged(tmp_path):
    inbox = CommandInbox(tmp_path / "commands.db", FakeClock(START))
    inbox.ingest(command())

    class FailingExecutor:
        def execute(self, value):
            return ExecutionResult("failed", "SESSION_UNAVAILABLE")

    assert inbox.process(FailingExecutor()) == 1
    transport = Transport()
    assert inbox.flush_acks(transport, "token") == 1
    assert transport.acks[0]["status"] == "failed"
    inbox.close()
