import json
import uuid

import pytest

from agent.sync.requests import RequestOutbox


def request(kind="false_positive"):
    return {
        "schema_version": 1,
        "request_id": str(uuid.uuid4()),
        "request_type": kind,
        "created_at": "2026-12-02T10:00:00Z",
        "reason": "Bị chặn nhầm",
        "payload": {"domain": "example.org"} if kind == "false_positive"
                   else {"amount_seconds": 900, "local_date": "2026-12-02"},
    }


class Transport:
    def __init__(self):
        self.fail = False
        self.sent = []

    def request(self, method, path, *, body=None, headers=None):
        assert (method, path) == ("POST", "/api/v1/agent/requests")
        assert headers["Authorization"] == "Bearer token"
        sent = json.loads(body)
        self.sent.append(sent)
        if self.fail:
            return 503, {}, b""
        return 200, {}, json.dumps({"request_id": sent["request_id"],
                                    "request_type": sent["request_type"],
                                    "status": "pending"}).encode()


def test_request_survives_restart_and_lost_response(tmp_path):
    path = tmp_path / "requests.db"
    item = request()
    outbox = RequestOutbox(path)
    outbox.enqueue(item)
    outbox.close()
    outbox = RequestOutbox(path)
    transport = Transport()
    transport.fail = True
    with pytest.raises(ConnectionError):
        outbox.flush(transport, "token")
    assert outbox.pending() == [item]
    transport.fail = False
    assert outbox.flush(transport, "token") == 1
    assert transport.sent[0]["request_id"] == transport.sent[1]["request_id"]
    assert outbox.pending() == []
    outbox.close()


def test_invalid_request_and_conflicting_replay_are_rejected(tmp_path):
    outbox = RequestOutbox(tmp_path / "requests.db")
    item = request("time_extension")
    outbox.enqueue(item)
    with pytest.raises(ValueError, match="conflicting replay"):
        outbox.enqueue({**item, "reason": "Khác"})
    with pytest.raises(ValueError, match="request contract invalid"):
        outbox.enqueue({**request(), "payload": {"url": "https://example.org/private"}})
    assert outbox.pending() == [item]
    outbox.close()


def test_permanent_422_drops_stale_request_without_blocking_subsequent_requests(tmp_path):
    outbox = RequestOutbox(tmp_path / "requests.db")
    stale = request("time_extension")
    valid = request("false_positive")
    outbox.enqueue(stale)
    outbox.enqueue(valid)

    class MixedTransport:
        def __init__(self):
            self.seen = []

        def request(self, method, path, *, body=None, headers=None):
            sent = json.loads(body)
            self.seen.append(sent["request_id"])
            if sent["request_id"] == stale["request_id"]:
                return 422, {}, b'{"detail":"LOCAL_DATE_MISMATCH"}'
            return 200, {}, json.dumps({
                "request_id": sent["request_id"],
                "request_type": sent["request_type"],
                "status": "pending",
            }).encode()

    transport = MixedTransport()
    assert outbox.flush(transport, "token") == 1
    assert transport.seen == [stale["request_id"], valid["request_id"]]
    assert outbox.pending() == []
    outbox.close()
