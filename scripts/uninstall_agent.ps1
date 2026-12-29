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
foreach ($fwRule in @('OpenGuardKids-BlockedDomains-v4', 'OpenGuardKids-BlockedDomains-v6')) {
    & (Join-Path $env:SystemRoot 'System32\netsh.exe') advfirewall firewall delete rule "name=$fwRule" 2>&1 | Out-Null
}
$dohBackupPath = Join-Path $state 'doh-policy-backup.json'
if (Test-Path -LiteralPath $dohBackupPath) {
    $dohEntries = @(Get-Content -LiteralPath $dohBackupPath -Raw | ConvertFrom-Json)
    foreach ($entry in $dohEntries) {
        if (-not $entry.path -or -not (Test-Path -LiteralPath $entry.path)) { continue }
        $valueEntries = if ($null -ne $entry.PSObject.Properties['values'] -and $entry.values) {
            @($entry.values)
        } else {
            @([pscustomobject]@{
                name = 'DnsOverHttpsMode'
                type = 'String'
                value_existed = [bool]$entry.value_existed
                previous_value = $entry.previous_value
            })
        }
        foreach ($val in $valueEntries) {
            if ($val.value_existed) {
                $propType = if ($val.type) { [string]$val.type } else { 'String' }
                $propVal = if ($propType -eq 'DWord') { [int]$val.previous_value } else { [string]$val.previous_value }
                New-ItemProperty -LiteralPath $entry.path -Name $val.name -Value $propVal -PropertyType $propType -Force | Out-Null
            } else {
                $properties = Get-ItemProperty -LiteralPath $entry.path -ErrorAction Stop
                if ($null -ne $properties.PSObject.Properties[$val.name]) {
                    Remove-ItemProperty -LiteralPath $entry.path -Name $val.name -ErrorAction Stop
                }
            }
        }
        if (-not $entry.key_existed) {
            $item = Get-Item -LiteralPath $entry.path -ErrorAction SilentlyContinue
            if ($null -ne $item -and $item.ValueCount -eq 0 -and $item.SubKeyCount -eq 0) {
                Remove-Item -LiteralPath $entry.path -ErrorAction SilentlyContinue
            }
        }
    }
    Remove-Item -LiteralPath $dohBackupPath -Force -ErrorAction SilentlyContinue
    Write-Output 'Chrome/Edge browser DNS/QUIC policies restored.'
}
if (Get-Service OpenGuardKidsB05 -ErrorAction SilentlyContinue) {
    & sc.exe delete OpenGuardKidsB05 | Out-Null
    if ($LASTEXITCODE) { throw 'Service removal failed' }
}
Remove-Item -LiteralPath $install -Recurse -Force -ErrorAction SilentlyContinue
if ($PurgeData) { Remove-Item -LiteralPath $state -Recurse -Force }
Write-Output 'Service removed; DNS restored. Data is retained unless -PurgeData was supplied.'
