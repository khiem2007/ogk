"""Canonical keyed indexes for values that must be searchable but not stored in cleartext."""

from __future__ import annotations

import ipaddress

from contracts.storage_encryption import StorageCipher


def _index(value: str, context: str) -> str:
    return StorageCipher.from_environment().blind_index(value, context=context)


def user_email_index(email: str) -> str:
    return _index(email.strip().casefold(), "users.email")


def login_email_index(email: str) -> str:
    return _index(email.strip().casefold(), "login_attempts.email")


def login_ip_index(ip_address: str) -> str:
    return _index(_canonical_ip(ip_address), "login_attempts.ip_address")


def enrollment_ip_index(ip_address: str) -> str:
    return _index(_canonical_ip(ip_address), "enrollment_attempts.ip_address")


def device_sid_index(windows_sid: str) -> str:
    return _index(windows_sid.strip().casefold(), "devices.windows_sid")


def _canonical_ip(value: str) -> str:
    try:
        return ipaddress.ip_address(value).compressed
    except ValueError:
        return value.strip()
