param([switch]$PurgeData)
$ErrorActionPreference='Stop'
$identity=[Security.Principal.WindowsIdentity]::GetCurrent()
if (-not ([Security.Principal.WindowsPrincipal]$identity).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) { throw 'Run elevated in Windows.' }
$install=[IO.Path]::GetFullPath((Join-Path $env:ProgramFiles 'OpenGuardKidsB05'))
$state=[IO.Path]::GetFullPath((Join-Path $env:ProgramData 'OpenGuardKidsB05'))
if ($install -ne (Join-Path $env:ProgramFiles 'OpenGuardKidsB05') -or $state -ne (Join-Path $env:ProgramData 'OpenGuardKidsB05')) { throw 'Unexpected uninstall paths' }
if (Get-Service OpenGuardKidsB05 -ErrorAction SilentlyContinue) {
    $serviceProcessId=(Get-CimInstance Win32_Service -Filter "Name='OpenGuardKidsB05'").ProcessId
    $serviceProcess=if ($serviceProcessId) { Get-Process -Id $serviceProcessId -ErrorAction SilentlyContinue } else { $null }
    Stop-Service OpenGuardKidsB05
    (Get-Service OpenGuardKidsB05).WaitForStatus('Stopped',[TimeSpan]::FromMinutes(3))
    if ($serviceProcess -and -not $serviceProcess.WaitForExit(30000)) { throw 'Service process still owns installation files' }
}
$executable=Join-Path $install 'bin\OpenGuardKids.exe'
if (Test-Path -LiteralPath $executable) {
    $process=Start-Process -FilePath $executable -ArgumentList 'restore-dns' -PassThru -Wait -WindowStyle Hidden
    if ($process.ExitCode) { throw 'DNS recovery failed; installation and backups retained.' }
}
if (@(Get-ChildItem -LiteralPath (Join-Path $state 'dns-backups') -Filter '*.json' -ErrorAction SilentlyContinue).Count) { throw 'DNS backups remain; restore them before removing the agent.' }
if (Get-Service OpenGuardKidsB05 -ErrorAction SilentlyContinue) {
    & sc.exe delete OpenGuardKidsB05 | Out-Null
    if ($LASTEXITCODE) { throw 'Service removal failed' }
}
Remove-Item -LiteralPath $install -Recurse -Force -ErrorAction SilentlyContinue
if ($PurgeData) { Remove-Item -LiteralPath $state -Recurse -Force }
Write-Output 'Service removed; DNS restored. Data is retained unless -PurgeData was supplied.'
