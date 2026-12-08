"""Opt-in DNS adapter transaction test for a disposable Windows VM only."""
from contextlib import ExitStack, nullcontext
from dataclasses import asdict
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agent.windows.dns_driver import WindowsDNSDriver, powershell
from agent.windows.dns_adapter import DNSFamily, DNSState, activate_loopback, restore_dns, same_configuration
from agent.dns.proxy import DNSProxy, DNSProxyServer


def main():
    guid = json.loads(powershell("[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false); @((Get-NetAdapter | Where-Object Status -eq 'Up').InterfaceGuid | ForEach-Object { ([Guid]$_).ToString().ToUpperInvariant() }) | ConvertTo-Json -Compress"))
    if not isinstance(guid, str):
        raise RuntimeError("Lab requires exactly one active adapter")
    driver = WindowsDNSDriver("10.0.2.3", lambda: True)
    original = driver.read(guid)
    print(json.dumps(asdict(original)), flush=True)
    if sys.argv[1:] != ["--execute-lab"]:
        return
    # Keep the original backup until all changes have been restored, including
    # failures during setup of the second (static) baseline.
    # Preserve recovery files even if restoring the original state fails.
    with nullcontext(tempfile.mkdtemp(prefix="ogk-dns-lab-")) as folder:
        root = Path(folder)
        (root / "original.json").write_text(json.dumps(asdict(original)), encoding="utf-8")
        print("recovery_directory=" + str(root), flush=True)
        with ExitStack() as servers:
            proxy = DNSProxy(upstream_host="10.0.2.3")
            instances = []
            for address in ("127.0.0.1", "::1"):
                instances.append(servers.enter_context(DNSProxyServer(proxy, address, 53)))
            driver = WindowsDNSDriver("10.0.2.3", lambda: all(t.is_alive() for s in instances for t in s._threads))
            # Port probes independently verify both families/transports.
            try:
                for name, baseline in (
                    ("dhcp", original),
                    ("static", DNSState(guid, DNSFamily("static", ("10.0.2.3",)),
                                        DNSFamily("static", ("2001:4860:4860::8888",)))),
                ):
                    driver.apply(baseline)
                    assert same_configuration(driver.read(guid),baseline)
                    backup = root / (name + ".json")
                    activate_loopback(driver, guid, backup)
                    assert driver.read(guid).ipv6.servers == ("::1",)
                    restore_dns(driver, guid, backup)
                    assert same_configuration(driver.read(guid),baseline)
                    print(name + "_activate_restore=PASS", flush=True)
            finally:
                driver.apply(original)
                assert same_configuration(driver.read(guid),original)
                print("original_restored=PASS", flush=True)


if __name__ == "__main__":
    main()
