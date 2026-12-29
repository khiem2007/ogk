"""Reversible Windows Firewall IP blocking and active IPv4 TCP socket teardown.

Used by DNSLifecycle when a website transitions between allowed and blocked so
browsers cannot continue using already-open HTTP/2 or HTTP/3 (QUIC) sockets or
cached browser HostCache IPs after the parent re-blocks a domain.
"""
from __future__ import annotations

import ctypes
import ipaddress
import logging
import os
from pathlib import Path
import struct
import subprocess
import threading
from typing import Callable, Iterable

LOGGER = logging.getLogger(__name__)

FIREWALL_RULE_V4 = "OpenGuardKids-BlockedDomains-v4"
FIREWALL_RULE_V6 = "OpenGuardKids-BlockedDomains-v6"
MAX_FIREWALL_IPS_PER_FAMILY = 128

_MIB_TCP_STATE_CLOSED = 1
_MIB_TCP_STATE_LISTEN = 2
_MIB_TCP_STATE_DELETE_TCB = 12
_ERROR_INSUFFICIENT_BUFFER = 122
_NO_ERROR = 0


def _canonical_split(ips: Iterable[str]) -> tuple[frozenset[str], frozenset[str]]:
    ipv4: set[str] = set()
    ipv6: set[str] = set()
    for raw in ips:
        try:
            addr = ipaddress.ip_address(str(raw).strip())
        except ValueError:
            continue
        if isinstance(addr, ipaddress.IPv6Address) and addr.ipv4_mapped:
            addr = addr.ipv4_mapped
        if addr.version == 4:
            ipv4.add(str(addr))
        else:
            ipv6.add(str(addr))
    return frozenset(ipv4), frozenset(ipv6)


def reset_ipv4_tcp_connections(target_ips: Iterable[str]) -> int:
    """Terminate active IPv4 TCP connections whose remote IP is in target_ips.

    Returns the number of connections successfully terminated. Safe to call on
    non-Windows hosts or without elevation (returns 0 without raising).
    """
    if os.name != "nt":
        return 0
    target_dwords: set[int] = set()
    for raw in target_ips:
        try:
            addr = ipaddress.ip_address(str(raw).strip())
        except ValueError:
            continue
        if isinstance(addr, ipaddress.IPv6Address) and addr.ipv4_mapped:
            addr = addr.ipv4_mapped
        if addr.version == 4:
            target_dwords.add(struct.unpack("<I", addr.packed)[0])
    if not target_dwords:
        return 0

    from ctypes import wintypes

    class MIB_TCPROW(ctypes.Structure):
        _fields_ = [
            ("dwState", wintypes.DWORD),
            ("dwLocalAddr", wintypes.DWORD),
            ("dwLocalPort", wintypes.DWORD),
            ("dwRemoteAddr", wintypes.DWORD),
            ("dwRemotePort", wintypes.DWORD),
        ]

    try:
        iphlpapi = ctypes.WinDLL("iphlpapi", use_last_error=True)
        iphlpapi.GetTcpTable.argtypes = [ctypes.c_void_p, ctypes.POINTER(wintypes.DWORD), wintypes.BOOL]
        iphlpapi.GetTcpTable.restype = wintypes.DWORD
        iphlpapi.SetTcpEntry.argtypes = [ctypes.POINTER(MIB_TCPROW)]
        iphlpapi.SetTcpEntry.restype = wintypes.DWORD
    except OSError as exc:
        LOGGER.warning("tcp_reset_init_failed kind=%s", type(exc).__name__)
        return 0

    size = wintypes.DWORD(0)
    status = iphlpapi.GetTcpTable(None, ctypes.byref(size), False)
    if status not in (_NO_ERROR, _ERROR_INSUFFICIENT_BUFFER) or size.value < ctypes.sizeof(wintypes.DWORD):
        return 0

    for _ in range(3):
        buffer = ctypes.create_string_buffer(size.value)
        status = iphlpapi.GetTcpTable(buffer, ctypes.byref(size), False)
        if status == _NO_ERROR:
            break
        if status != _ERROR_INSUFFICIENT_BUFFER:
            return 0
    else:
        return 0

    count = struct.unpack_from("<I", buffer.raw, 0)[0]
    row_size = ctypes.sizeof(MIB_TCPROW)
    max_rows = max(0, (len(buffer.raw) - 4) // row_size)
    count = min(count, max_rows)

    closed = 0
    for index in range(count):
        row = MIB_TCPROW.from_buffer_copy(buffer.raw, 4 + index * row_size)
        if row.dwState in (_MIB_TCP_STATE_CLOSED, _MIB_TCP_STATE_LISTEN):
            continue
        if row.dwRemoteAddr not in target_dwords:
            continue
        row.dwState = _MIB_TCP_STATE_DELETE_TCB
        if iphlpapi.SetTcpEntry(ctypes.byref(row)) == _NO_ERROR:
            closed += 1
    return closed


def _default_netsh_runner(args: list[str]) -> int:
    if os.name != "nt":
        return 0
    executable = str(Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32/netsh.exe")
    result = subprocess.run(
        [executable, *args],
        capture_output=True,
        timeout=15,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    return result.returncode


class WindowsConnectionBlocker:
    """Manage reversible outbound firewall rules and active TCP teardown."""

    def __init__(
        self,
        *,
        runner: Callable[[list[str]], int] | None = None,
        tcp_resetter: Callable[[Iterable[str]], int] | None = None,
        max_ips_per_family: int = MAX_FIREWALL_IPS_PER_FAMILY,
    ) -> None:
        self._runner = runner or _default_netsh_runner
        self._tcp_resetter = tcp_resetter or reset_ipv4_tcp_connections
        self._max_ips_per_family = max(1, int(max_ips_per_family))
        self._lock = threading.Lock()
        self._applied_v4: frozenset[str] | None = None
        self._applied_v6: frozenset[str] | None = None

    @property
    def applied_ips(self) -> frozenset[str]:
        with self._lock:
            return (self._applied_v4 or frozenset()) | (self._applied_v6 or frozenset())

    def _delete_rule(self, rule_name: str) -> None:
        try:
            self._runner(["advfirewall", "firewall", "delete", "rule", f"name={rule_name}"])
        except Exception as exc:
            LOGGER.warning("firewall_rule_delete_failed rule=%s kind=%s", rule_name, type(exc).__name__)

    def _apply_family(self, rule_name: str, desired: frozenset[str], applied: frozenset[str] | None) -> frozenset[str] | None:
        if applied is not None and desired == applied:
            return applied
        self._delete_rule(rule_name)
        if not desired:
            return frozenset()
        ordered = sorted(desired)[: self._max_ips_per_family]
        try:
            rc = self._runner([
                "advfirewall", "firewall", "add", "rule",
                f"name={rule_name}",
                "dir=out",
                "action=block",
                "profile=any",
                "enable=yes",
                f"remoteip={','.join(ordered)}",
            ])
            if rc != 0:
                LOGGER.warning("firewall_rule_add_failed rule=%s rc=%d", rule_name, rc)
                return None
            return frozenset(ordered)
        except Exception as exc:
            LOGGER.warning("firewall_rule_add_failed rule=%s kind=%s", rule_name, type(exc).__name__)
            return None

    def sync_blocked_ips(self, firewall_ips: Iterable[str], reset_ips: Iterable[str] = ()) -> int:
        """Apply outbound IP block rules first, then terminate active TCP sockets."""
        desired_v4, desired_v6 = _canonical_split(firewall_ips)
        reset_v4, _ = _canonical_split(reset_ips)
        with self._lock:
            self._applied_v4 = self._apply_family(FIREWALL_RULE_V4, desired_v4, self._applied_v4)
            self._applied_v6 = self._apply_family(FIREWALL_RULE_V6, desired_v6, self._applied_v6)
        if not reset_v4:
            return 0
        try:
            return int(self._tcp_resetter(reset_v4))
        except Exception as exc:
            LOGGER.warning("tcp_reset_failed kind=%s", type(exc).__name__)
            return 0

    def clear(self) -> None:
        """Unconditionally remove all OpenGuardKids temporary IP block rules."""
        with self._lock:
            self._delete_rule(FIREWALL_RULE_V4)
            self._delete_rule(FIREWALL_RULE_V6)
            self._applied_v4 = frozenset()
            self._applied_v6 = frozenset()


def clear_firewall_rules() -> None:
    """Convenience cleanup for CLI recovery and service startup/shutdown."""
    WindowsConnectionBlocker().clear()
