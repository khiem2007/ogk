import json
import os
from pathlib import Path
import subprocess
import sys

import pytest


def test_lab_bootstrap_creates_accounts_and_keys_without_overwriting(tmp_path):
    lab = tmp_path / 'lab'
    lab.mkdir()
    env = dict(os.environ, OGK_LAB_DIR=str(lab), PYTHONUTF8='1')
    command = [sys.executable, 'scripts/init_project_lab.py']
    result = subprocess.run(command, env=env, capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
    accounts = json.loads((lab / 'accounts.json').read_text())
    assert len(accounts['parent_password']) >= 10
    assert accounts['parent_password'] not in result.stdout
    assert (lab / 'server.db').is_file()
    network = json.loads((lab / 'network.json').read_text())
    assert network['server']['url'] == 'https://127.0.0.1:8443'
    assert not network['dns']['enabled']
    original = (lab / 'server-key.pem').read_bytes()
    repeated = subprocess.run(command, env=env, capture_output=True, text=True, timeout=30)
    assert repeated.returncode != 0
    assert (lab / 'server-key.pem').read_bytes() == original


@pytest.mark.skipif(os.name != 'nt', reason='PowerShell discovery wrapper')
@pytest.mark.parametrize(('multiple', 'expected_code'), [(False, 0), (True, 1)])
def test_dns_discovery_is_read_only_and_rejects_ambiguous_adapters(multiple, expected_code):
    # Stub all network reads; never inspect/change the test host's adapter DNS.
    script = r'''
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
function Get-NetIPConfiguration {
  $row = [pscustomobject]@{ NetAdapter = [pscustomobject]@{Status='Up'; HardwareInterface=$true; InterfaceIndex=7; InterfaceGuid='11111111-1111-1111-1111-111111111111'}; IPv4DefaultGateway='192.0.2.1'; IPv6DefaultGateway=$null }
  $row
  REPEAT
}
function Get-DnsClientServerAddress { param($InterfaceIndex)
  [pscustomobject]@{ServerAddresses=@('127.0.0.1', '192.0.2.53')}
}
& ./scripts/detect_dns.ps1 | ConvertTo-Json -Depth 5
'''.replace('REPEAT', '$row' if multiple else '')
    result = subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-Command', script], capture_output=True, encoding='utf-8', timeout=15)
    assert result.returncode == expected_code, result.stderr
    if multiple:
        assert 'DNS auto-detection requires one active physical adapter' in ' '.join(result.stderr.split())
    if not multiple:
        assert json.loads(result.stdout)['upstream'] == '192.0.2.53'


@pytest.mark.skipif(os.name != 'nt', reason='PowerShell discovery wrapper')
def test_dns_discovery_prefer_primary_picks_lowest_metric_adapter():
    script = r'''
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
function Get-NetIPConfiguration {
  @(
    [pscustomobject]@{ NetAdapter = [pscustomobject]@{Status='Up'; HardwareInterface=$true; InterfaceIndex=7; InterfaceGuid='11111111-1111-1111-1111-111111111111'}; IPv4DefaultGateway='192.0.2.1'; IPv6DefaultGateway=$null },
    [pscustomobject]@{ NetAdapter = [pscustomobject]@{Status='Up'; HardwareInterface=$true; InterfaceIndex=12; InterfaceGuid='22222222-2222-2222-2222-222222222222'}; IPv4DefaultGateway='198.51.100.1'; IPv6DefaultGateway=$null }
  )
}
function Get-NetRoute {
  [CmdletBinding()]
  param($DestinationPrefix)
  @(
    [pscustomobject]@{ InterfaceIndex=7; RouteMetric=50; InterfaceMetric=25 },
    [pscustomobject]@{ InterfaceIndex=12; RouteMetric=10; InterfaceMetric=15 }
  )
}
function Get-DnsClientServerAddress { param($InterfaceIndex)
  if ($InterfaceIndex -eq 12) { [pscustomobject]@{ServerAddresses=@('198.51.100.53')} }
  else { [pscustomobject]@{ServerAddresses=@('192.0.2.53')} }
}
& ./scripts/detect_dns.ps1 -PreferPrimary | ConvertTo-Json -Depth 5
'''
    result = subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-Command', script], capture_output=True, encoding='utf-8', timeout=15)
    assert result.returncode == 0, result.stderr
    data = json.loads(result.stdout)
    assert data['enabled'] is True
    assert data['adapter_guids'] == ['22222222-2222-2222-2222-222222222222']
    assert data['upstream'] == '198.51.100.53'


@pytest.mark.skipif(os.name != 'nt', reason='PowerShell syntax check')
def test_installer_powershell_scripts_parse_cleanly_without_bom():
    scripts = [
        'scripts/detect_dns.ps1',
        'scripts/install_agent.ps1',
        'scripts/quick_install_agent.ps1',
        'scripts/uninstall_agent.ps1',
    ]
    for rel in scripts:
        raw = Path(rel).read_bytes()
        assert not raw.startswith(b'\xef\xbb\xbf'), f'Unexpected UTF-8 BOM in {rel}'
    ps_check = r'''
$ErrorActionPreference = 'Stop'
foreach ($p in @('scripts/detect_dns.ps1','scripts/install_agent.ps1','scripts/quick_install_agent.ps1','scripts/uninstall_agent.ps1')) {
  $t = $null; $err = $null
  [void][System.Management.Automation.Language.Parser]::ParseFile((Resolve-Path $p).Path, [ref]$t, [ref]$err)
  if ($err.Count -gt 0) { throw "Parse error in $p : $($err[0].Message)" }
}
'''
    res = subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-Command', ps_check], capture_output=True, text=True, timeout=15)
    assert res.returncode == 0, res.stderr


def test_package_windows_agent_ships_dns_and_quick_install_scripts(tmp_path):
    bundle = tmp_path / 'OpenGuardKids'
    (bundle / '_internal').mkdir(parents=True)
    (bundle / 'OpenGuardKids.exe').write_bytes(b'MZ-stub')
    (bundle / '_internal' / 'dep.dll').write_bytes(b'dll')
    out_zip = tmp_path / 'release.zip'
    result = subprocess.run(
        [sys.executable, 'scripts/package_windows_agent.py', '--bundle', str(bundle), '--output', str(out_zip)],
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr
    import zipfile
    with zipfile.ZipFile(out_zip) as archive:
        names = set(archive.namelist())
    for required in (
        'scripts/install_agent.ps1',
        'scripts/quick_install_agent.ps1',
        'scripts/detect_dns.ps1',
        'scripts/enroll_agent.ps1',
        'scripts/uninstall_agent.ps1',
        'manifest.json',
    ):
        assert required in names, f'Missing {required} in packaged zip'
