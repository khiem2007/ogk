"""DPAPI-protected local AES and blind-index key storage."""

from __future__ import annotations

import base64
import json
import os
import secrets
from pathlib import Path
from uuid import uuid4

from contracts.storage_encryption import StorageCipher
from agent.sync.credentials import DPAPI


class StorageKeyStore:
    def __init__(self, path: Path, *, machine_scope: bool, protector=None) -> None:
        self.path = Path(path)
        self.protector = protector or DPAPI(machine_scope=machine_scope)

    def load(self) -> StorageCipher:
        if not self.path.is_file():
            raise FileNotFoundError(f"Agent storage key is missing: {self.path}")
        protected = self.path.read_bytes()
        if not protected or len(protected) > 65536:
            raise ValueError("Agent storage key file has an invalid size")
        try:
            data = json.loads(self.protector.unprotect(protected))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError("Agent storage key file is invalid") from exc
        if not isinstance(data, dict) or set(data) != {
            "active_key_id", "keys", "lookup_key", "lookup_key_id"
        }:
            raise ValueError("Agent storage key file has an invalid structure")
        if (
            not isinstance(data["active_key_id"], str)
            or not isinstance(data["lookup_key"], str)
            or not isinstance(data["lookup_key_id"], str)
            or not isinstance(data["keys"], dict)
        ):
            raise ValueError("Agent storage key ring is invalid")
        keys = {
            key_id: _decode(value, "AES-GCM key")
            for key_id, value in data["keys"].items()
            if isinstance(key_id, str) and isinstance(value, str)
        }
        if len(keys) != len(data["keys"]):
            raise ValueError("Agent storage key ring is invalid")
        return StorageCipher(
            keys,
            data["active_key_id"],
            _decode(data["lookup_key"], "lookup HMAC key"),
            data["lookup_key_id"],
        )

    def load_or_create(self) -> StorageCipher:
        if self.path.exists():
            return self.load()
        key_id = f"agent-{uuid4().hex}"
        lookup_key_id = f"agent-lookup-{uuid4().hex}"
        data = {
            "active_key_id": key_id,
            "keys": {key_id: base64.b64encode(secrets.token_bytes(32)).decode("ascii")},
            "lookup_key": base64.b64encode(secrets.token_bytes(32)).decode("ascii"),
            "lookup_key_id": lookup_key_id,
        }
        protected = self.protector.protect(
            json.dumps(data, sort_keys=True, separators=(",", ":")).encode("utf-8")
        )
        self.path.parent.mkdir(parents=True, exist_ok=True)
        try:
            descriptor = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            return self.load()
        try:
            with os.fdopen(descriptor, "wb") as stream:
                stream.write(protected)
                stream.flush()
                os.fsync(stream.fileno())
        except BaseException:
            self.path.unlink(missing_ok=True)
            raise
        return self.load()


def _decode(value: str, label: str) -> bytes:
    try:
        result = base64.b64decode(value, validate=True)
    except (ValueError, TypeError) as exc:
        raise ValueError(f"Agent {label} is invalid base64") from exc
    if len(result) != 32:
        raise ValueError(f"Agent {label} must contain 32 bytes")
    return result
