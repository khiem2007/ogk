param(
    [Parameter(Mandatory)] [string]$AgentDirectory,
    [Parameter(Mandatory)] [string]$ChildAccount,
    [Parameter(Mandatory)] [string]$NetworkConfig,
    [switch]$AutoDetectDns,
    [string]$DnsUpstream,
    [switch]$DisableBrowserDoh,
    [switch]$SkipDns
)
if ($DnsUpstream -and !$AutoDetectDns) { throw 'Use -DnsUpstream together with -AutoDetectDns.' }
$ErrorActionPreference='Stop'
$identity=[Security.Principal.WindowsIdentity]::GetCurrent()
if (-not ([Security.Principal.WindowsPrincipal]$identity).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) { throw 'Run elevated in the Windows lab.' }
$source=(Resolve-Path -LiteralPath $AgentDirectory).Path
if (-not (Test-Path -LiteralPath (Join-Path $source 'OpenGuardKids.exe'))) { throw 'AgentDirectory must contain the PyInstaller onedir build.' }
$install=Join-Path $env:ProgramFiles 'OpenGuardKidsB05'
$state=Join-Path $env:ProgramData 'OpenGuardKidsB05'
if ((Get-Service OpenGuardKidsB05 -ErrorAction SilentlyContinue) -or (Test-Path -LiteralPath $install) -or (Test-Path -LiteralPath $state)) { throw 'A clean installation is required. Review any existing agent installation first.' }
$sid=([Security.Principal.NTAccount]$ChildAccount).Translate([Security.Principal.SecurityIdentifier]).Value
if (-not $sid.StartsWith('S-1-5-21-')) { throw 'A standard Child user is required.' }
if (@(Get-LocalGroupMember -SID 'S-1-5-32-544' | Where-Object { $_.SID.Value -eq $sid }).Count) { throw 'Child cannot be an administrator.' }
$network=Get-Content -LiteralPath $NetworkConfig -Raw | ConvertFrom-Json
if (-not $network.server.url -or -not $network.server.pins -or -not $network.server.policy_keys) { throw 'HTTPS origin, pins and policy verification keys are required.' }
if ($SkipDns -and ($AutoDetectDns -or $DisableBrowserDoh)) { throw 'Conflicting DNS options.' }
if ($SkipDns -or $null -eq $network.dns) { $network | Add-Member -NotePropertyName dns -NotePropertyValue @{enabled=$false} -Force }
if ($AutoDetectDns) {
    $detectedDns = & (Join-Path $PSScriptRoot 'detect_dns.ps1') -DnsUpstream $DnsUpstream -PreferPrimary
    $network | Add-Member -NotePropertyName dns -NotePropertyValue $detectedDns -Force
    Write-Output ('DNS adapter: '+$detectedDns.adapter_guids[0]+'; upstream: '+$detectedDns.upstream)
}
New-Item -ItemType Directory -Path $install,$state -Force | Out-Null
& icacls.exe $state /inheritance:r /grant:r '*S-1-5-18:(OI)(CI)F' '*S-1-5-32-544:(OI)(CI)F' | Out-Null
if ($LASTEXITCODE) { throw 'State ACL failed' }
& icacls.exe $install /inheritance:r /grant:r '*S-1-5-18:(OI)(CI)F' '*S-1-5-32-544:(OI)(CI)F' '*S-1-5-32-545:(OI)(CI)RX' | Out-Null
if ($LASTEXITCODE) { throw 'Code ACL failed' }
Copy-Item -LiteralPath $source -Destination (Join-Path $install 'bin') -Recurse
if ($network.server.ca_bundle) {
    $ca=Join-Path $state 'server-ca.pem'
    Copy-Item -LiteralPath $network.server.ca_bundle -Destination $ca
    $network.server.ca_bundle=$ca
}
$config=@{ child_sid=$sid; timezone='Asia/Ho_Chi_Minh'; app_rules=@(); server=$network.server; dns=$network.dns }
$config | ConvertTo-Json -Depth 16 | Set-Content -LiteralPath (Join-Path $state 'config.json') -Encoding UTF8
if ($DisableBrowserDoh) {
    $dohPolicies = @(
        'HKLM:\SOFTWARE\Policies\Google\Chrome',
        'HKLM:\SOFTWARE\Policies\Microsoft\Edge'
    )
    $browserPolicySettings = @(
        @{ name = 'DnsOverHttpsMode'; type = 'String'; value = 'off' },
        @{ name = 'QuicAllowed'; type = 'DWord'; value = 0 }
    )
    $dohBackup = @()
    foreach ($regPath in $dohPolicies) {
        $keyExisted = Test-Path -LiteralPath $regPath
        $props = if ($keyExisted) { Get-ItemProperty -LiteralPath $regPath -ErrorAction Stop } else { $null }
        $savedValues = @()
        foreach ($setting in $browserPolicySettings) {
            $valueExisted = $false
            $previousValue = $null
            if ($null -ne $props -and $null -ne $props.PSObject.Properties[$setting.name]) {
                $valueExisted = $true
                $previousValue = $props.($setting.name)
            }
            $savedValues += [pscustomobject]@{
                name = $setting.name
                type = $setting.type
                value_existed = $valueExisted
                previous_value = $previousValue
            }
        }
        $dohBackup += [pscustomobject]@{
            path = $regPath
            key_existed = $keyExisted
            values = $savedValues
        }
    }
    $dohBackup | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath (Join-Path $state 'doh-policy-backup.json') -Encoding UTF8
    # Save both originals before changing either browser.
    foreach ($entry in $dohBackup) {
        if (-not $entry.key_existed) { New-Item -Path $entry.path -Force | Out-Null }
        foreach ($setting in $browserPolicySettings) {
            New-ItemProperty -LiteralPath $entry.path -Name $setting.name -Value $setting.value -PropertyType $setting.type -Force | Out-Null
        }
    }
    Write-Output 'Chrome/Edge DoH and QUIC policies disabled (backup saved; restart open browsers to apply).'
}
$executable=Join-Path $install 'bin\OpenGuardKids.exe'
New-Service -Name OpenGuardKidsB05 -DisplayName 'OpenGuard Kids Windows Agent' -BinaryPathName ('"'+$executable+'" service') -StartupType Automatic | Out-Null
& sc.exe failure OpenGuardKidsB05 reset= 86400 actions= restart/5000/restart/15000/none/0 | Out-Null
if ($LASTEXITCODE) { throw 'SCM recovery configuration failed' }
Write-Output 'Agent installed and stopped. Enroll before starting the service.'
