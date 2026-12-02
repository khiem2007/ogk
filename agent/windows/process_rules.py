"""Pure selection of child-session application processes for enforcement."""

from __future__ import annotations

import re
import hashlib
from dataclasses import dataclass
from pathlib import Path
from pathlib import PureWindowsPath


_HASH = re.compile(r"^[a-fA-F0-9]{64}$")
_PROTECTED_NAMES = frozenset({
    "system", "registry", "smss.exe", "csrss.exe", "wininit.exe",
    "services.exe", "lsass.exe", "winlogon.exe", "dwm.exe",
})


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


@dataclass(frozen=True)
class ProcessIdentity:
    pid: int
    session_id: int
    sid: str
    executable_path: str
    executable_sha256: str | None
    created_at: float

    @property
    def executable_name(self) -> str:
        return PureWindowsPath(self.executable_path).name.casefold()


@dataclass(frozen=True)
class AppBlockRule:
    rule_id: str
    executable_name: str
    executable_sha256: str | None = None

    def __post_init__(self) -> None:
        if not self.rule_id or not self.executable_name.lower().endswith(".exe"):
            raise ValueError("app block rule requires ID and executable name")
        if self.executable_sha256 is not None and not _HASH.fullmatch(self.executable_sha256):
            raise ValueError("app block SHA-256 must be 64 hex characters")


def matching_rule(
    process: ProcessIdentity,
    rules: tuple[AppBlockRule, ...],
    *,
    child_sid: str,
    child_session_id: int,
    protected_pids: frozenset[int] = frozenset(),
) -> AppBlockRule | None:
    """Select one exact child process; never infer identity from PID alone.

    The caller must re-read PID, creation time, token SID and session immediately
    before a host action to avoid PID reuse or a changed process identity.
    """
    if (
        process.pid <= 4 or process.pid in protected_pids
        or process.session_id <= 0 or process.session_id != child_session_id
        or process.sid != child_sid or not process.executable_path
        or process.executable_name in _PROTECTED_NAMES
        or process.created_at <= 0
    ):
        return None
    for rule in rules:
        name_matches = process.executable_name == rule.executable_name.casefold()
        hash_matches = (
            rule.executable_sha256 is not None
            and process.executable_sha256 is not None
            and process.executable_sha256.casefold() == rule.executable_sha256.casefold()
        )
        if name_matches or hash_matches:
            return rule
    return None
