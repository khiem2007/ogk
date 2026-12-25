import pytest

from agent.windows.dns_adapter import DNSFamily, DNSState, activate_loopback, load_backup, restore_dns
from agent.windows.dns_adapter import same_configuration


def test_dhcp_restore_verifies_source_without_freezing_an_old_dhcp_lease():
    before=DNSState('adapter',DNSFamily('dhcp',('10.0.2.3',)),DNSFamily('static',('2001:db8::53',)))
    after=DNSState('adapter',DNSFamily('dhcp',('10.0.2.4',)),before.ipv6)
    assert same_configuration(after,before)
    assert not same_configuration(DNSState('adapter',DNSFamily('static',('10.0.2.4',)),before.ipv6),before)


ORIGINAL = DNSState("adapter-1", DNSFamily("dhcp", ("192.0.2.1",)), DNSFamily("static", ("2001:db8::53",)))


class FakeDriver:
    def __init__(self):
        self.state = ORIGINAL
        self.healthy = True
        self.port_ready = True
        self.upstream_ok = True
        self.fail_verify = False

    def read(self, adapter_guid):
        return ORIGINAL if self.fail_verify and self.state != ORIGINAL else self.state

    def proxy_healthy(self):
        return self.healthy

    def proxy_port_53_ready(self):
        return self.port_ready

    def upstream_safe(self):
        return self.upstream_ok

    def apply(self, state):
        self.state = state


def test_preflight_does_not_modify_adapter(tmp_path):
    driver = FakeDriver()
    driver.port_ready = False
    with pytest.raises(RuntimeError, match="preflight"):
        activate_loopback(driver, "adapter-1", tmp_path / "backup.json")
    assert driver.state == ORIGINAL
    assert not (tmp_path / "backup.json").exists()


def test_backup_apply_and_exact_restore(tmp_path):
    driver = FakeDriver()
    backup = tmp_path / "backup.json"
    activate_loopback(driver, "adapter-1", backup)
    assert load_backup(backup) == ORIGINAL
    assert driver.state.ipv4.servers == ("127.0.0.1",)
    assert driver.state.ipv6.servers == ("::1",)
    restore_dns(driver, "adapter-1", backup)
    assert driver.state == ORIGINAL
    with pytest.raises(ValueError, match="different adapter"):
        restore_dns(driver, "adapter-2", backup)


def test_failed_verification_rolls_back(tmp_path):
    driver = FakeDriver()
    driver.fail_verify = True
    with pytest.raises(RuntimeError, match="verification"):
        activate_loopback(driver, "adapter-1", tmp_path / "backup.json")
    assert driver.state == ORIGINAL
