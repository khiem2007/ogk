param(
    [Parameter(Mandatory)] [string]$PythonExe,
    [Parameter(Mandatory)] [string]$ChildAccount,
    [string]$RulesFile
)
$ErrorActionPreference = 'Stop'
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
if (-not ([Security.Principal.WindowsPrincipal]$identity).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw 'Run this installer in an elevated PowerShell terminal inside the lab VM.'
}
$python = (Resolve-Path -LiteralPath $PythonExe).Path
& $python -c 'import sys,servicemanager,win32api,psutil,PySide6; assert sys.prefix == sys.base_prefix'
if ($LASTEXITCODE) { throw 'B05 requires base CPython with agent/requirements.txt installed.' }
$repository = Split-Path -Parent $PSScriptRoot
$install = Join-Path $env:ProgramFiles 'OpenGuardKidsB05'
$state = Join-Path $env:ProgramData 'OpenGuardKidsB05'
if (Get-Service OpenGuardKidsB05 -ErrorAction SilentlyContinue) { throw 'B05 already installed; stop and uninstall before replacing its files.' }
if ((Test-Path -LiteralPath $install) -or (Test-Path -LiteralPath $state)) {
    throw 'B05 directories already exist. Review/retain their data and choose a clean installation before installing; existing file ownership/ACLs are not trusted.'
}
$account = New-Object Security.Principal.NTAccount($ChildAccount)
$sid = $account.Translate([Security.Principal.SecurityIdentifier]).Value
if (-not $sid.StartsWith('S-1-5-21-')) { throw 'Child must be a local/domain user account.' }
if (@(Get-LocalGroupMember -SID 'S-1-5-32-544' | Where-Object { $_.SID.Value -eq $sid }).Count) {
    throw 'Select a standard Child account, not an administrator.'
}
$rules = @()
if ($RulesFile) { $rules = @(Get-Content -LiteralPath $RulesFile -Raw | ConvertFrom-Json) }
New-Item -ItemType Directory -Path $install,$state -Force | Out-Null
# Configuration and counters are writable only by SYSTEM and administrators.
& icacls.exe $state /inheritance:r /grant:r '*S-1-5-18:(OI)(CI)F' '*S-1-5-32-544:(OI)(CI)F' | Out-Null
if ($LASTEXITCODE) { throw 'State ACL failed' }
& icacls.exe $install /inheritance:r /grant:r '*S-1-5-18:(OI)(CI)F' '*S-1-5-32-544:(OI)(CI)F' '*S-1-5-32-545:(OI)(CI)RX' | Out-Null
if ($LASTEXITCODE) { throw 'Code ACL failed' }
foreach ($folder in @('agent','contracts')) {
    Copy-Item -LiteralPath (Join-Path $repository $folder) -Destination $install -Recurse -Force
}
$configuration = @{ child_sid=$sid; timezone='Asia/Bangkok'; app_rules=@($rules) }
$configuration | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $state 'config.json') -Encoding UTF8
# Copy the runtime into the protected installation so the service never loads
# Python/DLLs from a directory writable by the child or another ordinary user.
$runtime = Join-Path $install 'python'
Copy-Item -LiteralPath (Split-Path -Parent $python) -Destination $runtime -Recurse -Force
$protectedPython = Join-Path $runtime (Split-Path -Leaf $python)
$entry = Join-Path $install 'agent\windows\service.py'
$binary = '"' + $protectedPython + '" "' + $entry + '"'
New-Service -Name OpenGuardKidsB05 -DisplayName 'OpenGuard Kids B05' -BinaryPathName $binary -StartupType Automatic | Out-Null
& sc.exe failure OpenGuardKidsB05 reset= 86400 actions= restart/5000/restart/15000/none/0 | Out-Null
if ($LASTEXITCODE) { throw 'SCM recovery configuration failed' }
Start-Service OpenGuardKidsB05
Get-Service OpenGuardKidsB05
