import pytest

from agent.windows.dns_adapter import DNSFamily, DNSState
from agent.windows.dns_driver import WindowsDNSDriver, adapter_selector, apply_script


GUID = "11111111-2222-3333-4444-555555555555"


def test_adapter_identity_and_addresses_cannot_inject_powershell():
    with pytest.raises(ValueError):
        adapter_selector("'; Stop-Computer; '")
    with pytest.raises(ValueError):
        apply_script(DNSState(GUID, DNSFamily("static", ("::1",)), DNSFamily("dhcp", ())))
    with pytest.raises(ValueError):
        apply_script(DNSState(GUID, DNSFamily("static", ("1.1.1.1'; bad",)), DNSFamily("dhcp", ())))


@pytest.mark.parametrize("address", ["127.0.0.1", "::1", "::ffff:127.0.0.1", "0.0.0.0", "224.0.0.1"])
def test_upstream_cannot_forward_back_to_loopback_or_nonunicast(address):
    assert not WindowsDNSDriver(address, lambda: True).upstream_safe()


def test_both_families_restore_their_own_source():
    script = apply_script(DNSState(GUID, DNSFamily("dhcp", ("10.0.2.3",)), DNSFamily("static", ("2001:4860:4860::8888",))))
    assert "-AddressFamily IPv4 -ErrorAction Stop | Set-DnsClientServerAddress -ResetServerAddresses" in script
    assert "-AddressFamily IPv6 -ErrorAction Stop | Set-DnsClientServerAddress -ServerAddresses @('2001:4860:4860::8888')" in script
    assert "Clear-DnsClientCache" in script


def test_windows_detection_skips_local_vpn_and_honors_override():
    import os
    import subprocess
    if os.name != 'nt':
        pytest.skip("Windows PowerShell")
    script = r"""
$ErrorActionPreference='Stop'
function Get-NetIPConfiguration {
    [pscustomobject]@{IPv4DefaultGateway=$true;NetAdapter=[pscustomobject]@{
        HardwareInterface=$true;Status='Up';InterfaceIndex=1
        InterfaceGuid='11111111-2222-3333-4444-555555555555'}}
}
function Get-DnsClientServerAddress {
    [pscustomobject]@{ ServerAddresses=$global:addresses }
}
$global:addresses=@('127.0.2.2','::ffff:127.0.2.2','::1','ff02::1')
try { & ./scripts/detect_dns.ps1; throw 'unexpected success' }
catch { if ($_.Exception.Message -notlike 'No usable upstream*') { throw } }
$global:addresses += '192.0.2.53'
if ((& ./scripts/detect_dns.ps1).upstream -ne '192.0.2.53') { throw 'fallback' }
if ((& ./scripts/detect_dns.ps1 -DnsUpstream '2001:db8::53').upstream -ne '2001:db8::53') { throw 'override' }
"""
    subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-Command',
                    '& { ' + script + ' }'], check=True, timeout=30)
