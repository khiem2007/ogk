"""Minimal privacy-safe identifiers allowed in telemetry events (never a path, URL, or window title)."""
from __future__ import annotations

import re

EXECUTABLE_NAME_PATTERN = r'^[^<>:"/\\|?*\x00-\x1f\x7f]{1,251}\.(?:[eE][xX][eE]|[cC][oO][mM]|[sS][cC][rR])$'
_LABEL = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
_SECOND_LEVEL_RE = re.compile(fr"^{_LABEL}\.{_LABEL}$")
_SAFE_CODE_RE = re.compile(r"^[a-zA-Z0-9._:-]{1,64}$")

# Known compound public suffixes so Vietnamese/international school & government
# domains (e.g. hcm.edu.vn, moet.gov.vn) do not collapse into bare "edu.vn".
COMPOUND_PUBLIC_SUFFIXES = frozenset({
    "edu.vn", "gov.vn", "com.vn", "org.vn", "net.vn", "ac.vn", "int.vn", "info.vn",
    "co.uk", "ac.uk", "gov.uk", "org.uk",
    "edu.au", "gov.au", "com.au", "org.au",
    "co.jp", "ne.jp", "or.jp", "ac.jp", "go.jp",
})

SPEC_ACTIVITY_EVENT_TYPES = frozenset({
    "app_start",
    "app_stop",
    "domain_query",
    "blocked_app",
    "blocked_domain",
    "quota_warning",
    "locked",
    "unlock_request",
    "override_granted",
})


def executable_basename(value: object) -> str:
    if not isinstance(value, str) or len(value) > 255 or not re.fullmatch(EXECUTABLE_NAME_PATTERN, value):
        raise ValueError("Executable must be a basename, without a path or private content")
    return value.casefold()


def report_domain(value: object) -> str:
    """Validate a minimized registrable domain (2 ASCII labels, or 3 labels under known compound TLD)."""
    if not isinstance(value, str):
        raise ValueError("Expected a second-level domain")
    if _SECOND_LEVEL_RE.fullmatch(value):
        if value.rsplit(".", 1)[1].isdigit():
            raise ValueError("IP addresses are not report subjects")
        return value
    parts = value.split(".")
    if len(parts) == 3 and f"{parts[1]}.{parts[2]}" in COMPOUND_PUBLIC_SUFFIXES:
        if all(re.fullmatch(_LABEL, part) for part in parts):
            return value
    raise ValueError("Expected a second-level domain")


def extract_report_domain(raw_domain: object) -> str:
    """Reduce any normalized FQDN to its registrable reporting domain without full URL/subdomain leakage."""
    if not isinstance(raw_domain, str):
        raise ValueError("Expected domain string")
    cleaned = raw_domain.strip().lower().rstrip(".")
    if not cleaned or "://" in cleaned or "/" in cleaned or "?" in cleaned or "#" in cleaned or ":" in cleaned:
        raise ValueError("URLs and paths are not allowed as report domains")
    parts = cleaned.split(".")
    if len(parts) < 2:
        raise ValueError("Domain must have at least two labels")
    if len(parts) >= 3 and f"{parts[-2]}.{parts[-1]}" in COMPOUND_PUBLIC_SUFFIXES:
        candidate = ".".join(parts[-3:])
    else:
        candidate = ".".join(parts[-2:])
    return report_domain(candidate)


def validate_activity_subject(event_type: str, subject: object) -> str:
    """Validate the F3.1 subject field strictly according to event_type (NT2)."""
    if event_type in {"app_start", "app_stop", "blocked_app"}:
        return executable_basename(subject)
    if event_type in {"domain_query", "blocked_domain"}:
        return report_domain(subject)
    if event_type in {"quota_warning", "locked", "unlock_request", "override_granted"}:
        if not isinstance(subject, str) or not _SAFE_CODE_RE.fullmatch(subject):
            raise ValueError("Invalid control event subject")
        return subject
    raise ValueError(f"Unsupported activity event type: {event_type}")
