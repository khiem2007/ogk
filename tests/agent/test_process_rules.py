import json
from copy import deepcopy
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource

from agent.windows.process_rules import AppBlockRule, ProcessIdentity, matching_rule, sha256_file


CHILD = "S-1-5-21-1-2-3-1001"
PARENT = "S-1-5-21-1-2-3-1002"
HASH = "a" * 64
RULE = AppBlockRule("blocked-game", "game.exe", HASH)


def process(**changes):
    fields = dict(pid=1234, session_id=2, sid=CHILD,
                  executable_path=r"C:\Games\game.exe", executable_sha256=HASH,
                  created_at=12345.0)
    fields.update(changes)
    return ProcessIdentity(**fields)


def select(candidate, *, protected_pids=frozenset()):
    return matching_rule(candidate, (RULE,), child_sid=CHILD,
                         child_session_id=2, protected_pids=protected_pids)


def test_name_and_hash_match_without_crossing_session_boundary():
    assert select(process()) == RULE
    assert select(process(executable_path=r"C:\Games\renamed.exe")) == RULE
    assert select(process(sid=PARENT)) is None
    assert select(process(session_id=3)) is None
    assert select(process(session_id=0)) is None


def test_system_or_protected_process_is_never_selected():
    assert select(process(pid=4)) is None
    assert select(process(), protected_pids=frozenset({1234})) is None
    assert select(process(executable_path=r"C:\Windows\System32\lsass.exe")) is None
    assert select(process(created_at=0)) is None
    assert select(process(executable_path=r"C:\Games\other.exe", executable_sha256="b" * 64)) is None


def test_signed_policy_schema_accepts_optional_executable_hash():
    directory = Path("contracts/schemas")
    schema = json.loads((directory / "policy.schema.json").read_text(encoding="utf-8"))
    common = json.loads((directory / "common.schema.json").read_text(encoding="utf-8"))
    registry = Registry().with_resource(common["$id"], Resource.from_contents(common))
    validator = Draft202012Validator(schema, registry=registry, format_checker=FormatChecker())
    policy = json.loads(Path("contracts/fixtures/policy.valid.json").read_text(encoding="utf-8"))
    policy = deepcopy(policy)
    policy["policy"]["apps"][0]["executable_sha256"] = HASH
    # Schema compatibility is checked here; this modified signed fixture is
    # deliberately not treated as an authenticated policy snapshot.
    assert validator.is_valid(policy)


def test_executable_hash_is_computed_from_file_bytes(tmp_path):
    import hashlib

    executable = tmp_path / "renamed.exe"
    executable.write_bytes(b"harmless demo binary")
    assert sha256_file(executable) == hashlib.sha256(b"harmless demo binary").hexdigest()
