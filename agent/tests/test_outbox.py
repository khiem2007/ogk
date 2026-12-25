import json
import uuid

import pytest

from agent.sync.outbox import EventOutbox


class FakeTransport:
    def __init__(self, status=200, ack=None):
        self.status = status
        self.ack = ack
        self.sent = None

    def request(self, method, path, *, body=None, headers=None):
        self.sent = json.loads(body)
        ids = self.ack if self.ack is not None else [e["event_id"] for e in self.sent["events"]]
        return self.status, {}, json.dumps({"acknowledged_event_ids": ids}).encode()


def event(event_id):
    return {
        "schema_version": 1,
        "event_id": event_id,
        "boot_id": str(uuid.uuid4()),
        "sequence": 1,
        "observed_at": "2026-11-27T10:00:00Z",
        "event_type": "telemetry.gap",
        "payload": {
            "started_at": "2026-11-27T09:59:00Z",
            "ended_at": "2026-11-27T10:00:00Z",
            "reason_code": "HELPER_UNAVAILABLE",
        },
    }


def test_outbox_survives_restart_and_deletes_only_acknowledged(tmp_path):
    path = tmp_path / "outbox.db"
    ids = [str(uuid.uuid4()) for _ in range(2)]
    outbox = EventOutbox(path)
    for event_id in ids:
        outbox.enqueue(event(event_id))
    outbox.close()
    outbox = EventOutbox(path)
    assert len(outbox.pending()) == 2
    assert outbox.flush(FakeTransport(ack=ids[:1]), "token") == 1
    assert [event["event_id"] for event in outbox.pending()] == ids[1:]
    assert outbox.flush(FakeTransport(), "token") == 1
    assert outbox.pending() == []
    outbox.close()


def test_error_and_foreign_ack_leave_events_intact(tmp_path):
    outbox = EventOutbox(tmp_path / "outbox.db")
    event_id = str(uuid.uuid4())
    outbox.enqueue(event(event_id))
    with pytest.raises(ConnectionError):
        outbox.flush(FakeTransport(status=503), "token")
    with pytest.raises(ValueError, match="acknowledgement"):
        outbox.flush(FakeTransport(ack=[str(uuid.uuid4())]), "token")
    assert [event["event_id"] for event in outbox.pending()] == [event_id]
    outbox.close()


def test_rejects_event_that_server_would_refuse(tmp_path):
    outbox = EventOutbox(tmp_path / "outbox.db")
    invalid = event(str(uuid.uuid4()))
    invalid["payload"]["window_title"] = "private title"
    with pytest.raises(ValueError, match="event contract invalid"):
        outbox.enqueue(invalid)
    assert outbox.pending() == []
    outbox.close()


def test_conflicting_replay_and_malformed_ack_are_rejected(tmp_path):
    outbox = EventOutbox(tmp_path / "outbox.db")
    item = event(str(uuid.uuid4()))
    outbox.enqueue(item)
    altered = {**item, "sequence": 2}
    with pytest.raises(ValueError, match="conflicting replay"):
        outbox.enqueue(altered)
    with pytest.raises(ValueError, match="acknowledgement"):
        outbox.flush(FakeTransport(ack=[{"event_id": item["event_id"]}]), "token")
    assert outbox.pending() == [item]
    outbox.close()
