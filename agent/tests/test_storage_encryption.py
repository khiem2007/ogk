import json
import sqlite3
import uuid

from agent.sync.outbox import EventOutbox
from agent.sync.storage_keys import StorageKeyStore
from agent.sync.storage_migration import migrate_state, validate_state_storage
from contracts.storage_encryption import StorageCipher


def _cipher() -> StorageCipher:
    return StorageCipher(
        {"agent-test": bytes(range(32))},
        "agent-test",
        bytes(range(32, 64)),
        "agent-lookup-test",
    )


def test_agent_outbox_encrypts_persisted_event_body(tmp_path):
    database = tmp_path / "events.sqlite"
    cipher = _cipher()
    event = {
        "schema_version": 1,
        "event_id": str(uuid.uuid4()),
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

    outbox = EventOutbox(database, cipher)
    outbox.enqueue(event)
    outbox.close()

    with sqlite3.connect(database) as connection:
        stored = connection.execute("SELECT body FROM events").fetchone()[0]
    assert stored.startswith("ogkenc:v1:")

    reopened = EventOutbox(database, cipher)
    assert reopened.pending() == [event]
    reopened.close()


def test_agent_migration_encrypts_legacy_outbox_and_usage_rows(tmp_path):
    state = tmp_path / "state"
    state.mkdir()
    events_path = state / "events.sqlite"
    usage_path = state / "usage.sqlite"
    event_id = str(uuid.uuid4())
    with sqlite3.connect(events_path) as connection:
        connection.execute("CREATE TABLE events (event_id TEXT PRIMARY KEY, body TEXT NOT NULL)")
        connection.execute(
            "INSERT INTO events VALUES (?, ?)",
            (event_id, json.dumps({"payload": "private event"}, separators=(",", ":"))),
        )
    with sqlite3.connect(usage_path) as connection:
        connection.execute(
            "CREATE TABLE usage (day TEXT NOT NULL, app_id TEXT NOT NULL, seconds INTEGER NOT NULL, "
            "PRIMARY KEY(day, app_id))"
        )
        connection.execute("INSERT INTO usage VALUES ('2026-11-27', 'private.exe', 42)")

    cipher = _cipher()
    try:
        validate_state_storage(state, cipher)
    except ValueError as exc:
        assert "legacy" in str(exc)
    else:
        raise AssertionError("legacy Agent state must be rejected before explicit migration")
    count, backups = migrate_state(state, tmp_path / "backups", cipher=cipher)

    assert count == 2
    assert len(backups) == 2
    assert all(path.is_file() for path in backups)
    with sqlite3.connect(events_path) as connection:
        stored_event = connection.execute("SELECT body FROM events WHERE event_id=?", (event_id,)).fetchone()[0]
    assert cipher.decrypt_text(stored_event, context="agent.events.body") == '{"payload":"private event"}'
    with sqlite3.connect(usage_path) as connection:
        app_key, stored_app, seconds = connection.execute(
            "SELECT app_key,app_id,seconds FROM usage"
        ).fetchone()
    assert app_key == cipher.blind_index("private.exe", context="agent.usage.app_id")
    assert stored_app.startswith("ogkenc:v1:")
    assert cipher.decrypt_text(stored_app, context="agent.usage.app_id") == "private.exe"
    assert seconds == 42
    validate_state_storage(state, cipher)


def test_storage_key_file_is_protected_and_round_trips(tmp_path):
    class TestProtector:
        def protect(self, data):
            return b"protected:" + data

        def unprotect(self, data):
            if not data.startswith(b"protected:"):
                raise ValueError("invalid test protection")
            return data[len(b"protected:"):]

    path = tmp_path / "storage-key.dpapi"
    store = StorageKeyStore(path, machine_scope=True, protector=TestProtector())
    created = store.load_or_create()
    assert path.read_bytes().startswith(b"protected:")
    loaded = store.load()
    value = created.encrypt_text("local secret", context="test.field")
    assert loaded.decrypt_text(value, context="test.field") == "local secret"
