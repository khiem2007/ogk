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
