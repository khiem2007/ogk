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
