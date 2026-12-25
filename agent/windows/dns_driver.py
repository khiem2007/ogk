"""Windows DNS operations used by the transactional adapter boundary.

Call only from an elevated service/administrator process. The supervisor must
provide a health callback for the proxy instance it owns.
"""
from __future__ import annotations

import base64
import ipaddress
import json
import os
from pathlib import Path
import subprocess
from typing import Callable
from uuid import UUID

from agent.windows.dns_adapter import DNSFamily, DNSState


def powershell(script: str) -> str:
    if os.name != "nt":
        raise RuntimeError("Windows DNS driver requires Windows")
    encoded = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
    executable = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    result = subprocess.run(
        [str(executable), "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded],
        capture_output=True, timeout=120, creationflags=subprocess.CREATE_NO_WINDOW,
    )
    if result.returncode:
        raise RuntimeError("Windows DNS operation failed: " + result.stderr.decode("utf-8", errors="replace")[:2000])
    return result.stdout.decode("utf-8-sig").strip()


def canonical_guid(value: str) -> str:
    return str(UUID(value.strip("{}"))).upper()


def adapter_selector(guid: str) -> str:
    # UUID parsing makes interpolation safe and prevents index reuse.
    identity = canonical_guid(guid)
    return f"""
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
$adapters = @(Get-NetAdapter -IncludeHidden | Where-Object {{ ([Guid]$_.InterfaceGuid).ToString().ToUpperInvariant() -eq '{identity}' }})
if ($adapters.Count -ne 1) {{ throw 'Adapter GUID missing or ambiguous' }}
$adapter = $adapters[0]
$index = [int]$adapter.InterfaceIndex
"""


def apply_script(state: DNSState) -> str:
    script = adapter_selector(state.adapter_guid)
    for version, config in ((4, state.ipv4), (6, state.ipv6)):
        addresses = tuple(str(ipaddress.ip_address(item)) for item in config.servers)
        if any(ipaddress.ip_address(item).version != version for item in addresses):
            raise ValueError("DNS server address family mismatch")
        selector = f"Get-DnsClientServerAddress -InterfaceIndex $index -AddressFamily IPv{version} -ErrorAction Stop"
        if config.mode == "dhcp":
            operation = "-ResetServerAddresses"
        else:
            operation = "-ServerAddresses @(" + ",".join("'" + a + "'" for a in addresses) + ")"
        script += f"\n{selector} | Set-DnsClientServerAddress {operation} -ErrorAction Stop\n"
    script += "Clear-DnsClientCache -ErrorAction Stop\n"
    return script


class WindowsDNSDriver:
    def __init__(self, upstream: str, proxy_health: Callable[[], bool]) -> None:
        self.upstream = ipaddress.ip_address(upstream)
        self._proxy_health = proxy_health

    def read(self, adapter_guid: str) -> DNSState:
        script = adapter_selector(adapter_guid) + r"""
$guid = ([Guid]$adapter.InterfaceGuid).ToString('B')
$families = @{}
foreach ($version in @(4,6)) {
  $branch = if ($version -eq 4) { 'Tcpip' } else { 'Tcpip6' }
  $path = "HKLM:\SYSTEM\CurrentControlSet\Services\$branch\Parameters\Interfaces\$guid"
  $raw = (Get-ItemProperty -LiteralPath $path -ErrorAction SilentlyContinue).NameServer
  $addresses = @(Get-DnsClientServerAddress -InterfaceIndex $index -AddressFamily "IPv$version" -ErrorAction Stop).ServerAddresses
  $families["ipv$version"] = @{ mode = $(if ($raw) { 'static' } else { 'dhcp' }); servers = @($addresses | Where-Object { $_ }) }
}
@{ adapter_guid = ([Guid]$adapter.InterfaceGuid).ToString().ToUpperInvariant(); ipv4 = $families.ipv4; ipv6 = $families.ipv6 } | ConvertTo-Json -Depth 5 -Compress
"""
        data = json.loads(powershell(script))
        return DNSState(data["adapter_guid"], *(
            DNSFamily(data[key]["mode"], tuple(data[key]["servers"])) for key in ("ipv4", "ipv6")
        ))

    def apply(self, state: DNSState) -> None:
        powershell(apply_script(state))

    def proxy_healthy(self) -> bool:
        return bool(self._proxy_health())

    def proxy_port_53_ready(self) -> bool:
        from dnslib import DNSRecord
        try:
            # Both transports and families must respond before adapter changes.
            for address in ("127.0.0.1", "::1"):
                for tcp in (False, True):
                    query = DNSRecord.question("www.google.com")
                    result = DNSRecord.parse(query.send(address, 53, tcp=tcp, timeout=2, ipv6=":" in address))
                    if result.header.id != query.header.id or not result.header.qr or result.header.rcode not in (0,3):
                        return False
            return True
        except (OSError, ValueError):
            return False

    def upstream_safe(self) -> bool:
        address = self.upstream.ipv4_mapped if isinstance(self.upstream, ipaddress.IPv6Address) and self.upstream.ipv4_mapped else self.upstream
        return not (address.is_loopback or address.is_unspecified or address.is_multicast or address.is_reserved)
