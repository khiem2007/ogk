"""DNS adapter transaction boundary; the driver performs host-specific actions."""

from __future__ import annotations

import json
import os
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Protocol


@dataclass(frozen=True)
class DNSFamily:
    mode: str  # dhcp or static
    servers: tuple[str, ...]

    def __post_init__(self) -> None:
        if self.mode not in {"dhcp", "static"}:
            raise ValueError("DNS mode must be dhcp or static")
        object.__setattr__(self, "servers", tuple(self.servers))
        if self.mode == "static" and not self.servers:
            raise ValueError("static DNS requires at least one server")


@dataclass(frozen=True)
class DNSState:
    adapter_guid: str
    ipv4: DNSFamily
    ipv6: DNSFamily


class DNSDriver(Protocol):
    def read(self, adapter_guid: str) -> DNSState: ...
    def proxy_healthy(self) -> bool: ...
    def proxy_port_53_ready(self) -> bool: ...
    def upstream_safe(self) -> bool: ...
    def apply(self, state: DNSState) -> None: ...


def _save_backup(path: Path, state: DNSState) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise FileExistsError("DNS backup already exists")
    descriptor, temporary = tempfile.mkstemp(prefix=".ogk-dns-", dir=path.parent)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            json.dump(asdict(state), stream, sort_keys=True)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def load_backup(path: Path) -> DNSState:
    value = json.loads(path.read_text(encoding="utf-8"))
    return DNSState(
        adapter_guid=value["adapter_guid"],
        ipv4=DNSFamily(value["ipv4"]["mode"], tuple(value["ipv4"]["servers"])),
        ipv6=DNSFamily(value["ipv6"]["mode"], tuple(value["ipv6"]["servers"])),
    )


def same_configuration(actual: DNSState, expected: DNSState) -> bool:
    """DHCP-supplied addresses may legitimately change while DNS is managed."""
    return actual.adapter_guid==expected.adapter_guid and all(
        current.mode==original.mode and (original.mode=='dhcp' or current.servers==original.servers)
        for current,original in ((actual.ipv4,expected.ipv4),(actual.ipv6,expected.ipv6)))


def activate_loopback(driver: DNSDriver, adapter_guid: str, backup_path: Path) -> None:
    """Back up before changing DNS; restore exactly on apply/verify failure."""
    if not driver.proxy_healthy() or not driver.proxy_port_53_ready() or not driver.upstream_safe():
        raise RuntimeError("DNS preflight failed")
    original = driver.read(adapter_guid)
    if original.adapter_guid != adapter_guid:
        raise RuntimeError("DNS adapter identity changed")
    _save_backup(backup_path, original)
    loopback = DNSState(
        adapter_guid,
        DNSFamily("static", ("127.0.0.1",)),
        DNSFamily("static", ("::1",)),
    )
    try:
        driver.apply(loopback)
        if driver.read(adapter_guid) != loopback or not driver.proxy_healthy():
            raise RuntimeError("DNS loopback verification failed")
    except Exception:
        driver.apply(original)
        if not same_configuration(driver.read(adapter_guid),original):
            raise RuntimeError("DNS rollback verification failed")
        backup_path.unlink()
        raise


def restore_dns(driver: DNSDriver, adapter_guid: str, backup_path: Path) -> None:
    original = load_backup(backup_path)
    if original.adapter_guid != adapter_guid:
        raise ValueError("DNS backup is for a different adapter")
    driver.apply(original)
    if not same_configuration(driver.read(adapter_guid),original):
        raise RuntimeError("DNS restore verification failed")
