import base64
import json
from copy import deepcopy
from pathlib import Path

import pytest

from agent.core.policy_integrity import PolicyIntegrityError
from agent.sync.policy_cache import SignedPolicyCache


DEVICE_ID = "a3e1f4d0-00f7-4e84-9dbe-13e9c77510a1"
KEYS = {"test-fixture": base64.b64decode("A6EHv/POEL4dcN0Y50vAmWfk1jCbpQ1fHdyGZBJVMbg=")}
SNAPSHOT = json.loads(Path("contracts/fixtures/policy.valid.json").read_text(encoding="utf-8"))


def test_signed_policy_survives_restart_and_rejects_tampering(tmp_path):
    path = tmp_path / "policy.db"
    cache = SignedPolicyCache(path, DEVICE_ID, KEYS)
    assert cache.load() is None
    cache.store(SNAPSHOT)
    cache.close()
    cache = SignedPolicyCache(path, DEVICE_ID, KEYS)
    assert cache.load() == SNAPSHOT
    tampered = deepcopy(SNAPSHOT)
    tampered["policy"]["manual_lock"] = True
    with pytest.raises(PolicyIntegrityError):
        cache.store(tampered)
    assert cache.load() == SNAPSHOT
    with cache.connection:
        cache.connection.execute("UPDATE policy_cache SET body=? WHERE slot=1", (json.dumps(tampered),))
    with pytest.raises(PolicyIntegrityError):
        cache.load()
    cache.close()


def test_policy_fetch_uses_transport_and_retains_cache_on_failure(tmp_path):
    cache = SignedPolicyCache(tmp_path / "policy.db", DEVICE_ID, KEYS)

    class Transport:
        status = 200
        body = json.dumps(SNAPSHOT).encode()

        def request(self, method, path, *, body=None, headers=None):
            assert (method, path) == ("GET", "/api/v1/agent/policy")
            assert headers["Authorization"] == "Bearer token"
            return self.status, {}, self.body

    transport = Transport()
    assert cache.fetch(transport, "token") == SNAPSHOT
    transport.status = 503
    with pytest.raises(ConnectionError):
        cache.fetch(transport, "token")
    assert cache.load() == SNAPSHOT
    cache.close()
