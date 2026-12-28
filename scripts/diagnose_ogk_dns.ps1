# Run elevated on the Agent PC. No changes to adapters, services or policy.
# Use the two example domains from the lab guide. Do not print credentials.
$ErrorActionPreference = 'Stop'
$state = Join-Path $env:ProgramData 'OpenGuardKidsB05'
$service = Get-Service OpenGuardKidsB05 -ErrorAction SilentlyContinue
if (!$service -or !(Test-Path "$state\config.json")) {
    throw 'No OGK installation found. Run on the Agent PC as Administrator.'
}
$dns = (Get-Content "$state\config.json" -Raw -Encoding UTF8 | ConvertFrom-Json).dns
Write-Output "Service=$($service.Status) DNS_enabled=$($dns.enabled)"
$exe = "$env:ProgramFiles\OpenGuardKidsB05\bin\OpenGuardKids.exe"
if (Test-Path $exe) { Write-Output "Agent_SHA256=$((Get-FileHash $exe).Hash)" }
if (Test-Path "$state\status.json") {
    $status = Get-Content "$state\status.json" -Raw -Encoding UTF8 | ConvertFrom-Json
    $age = ((Get-Date) - (Get-Item "$state\status.json").LastWriteTime).TotalSeconds
    Write-Output "Status_age_s=$([math]::Round($age,1))"
    $status | Select-Object connectivity,dns_active,applied_policy_version,helper_pid,service_pid | Format-List
}
if (Test-Path "$state\service.log") {
    Get-Content "$state\service.log" -Tail 500 |
        Select-String 'dns_start_failed|dns_restore_failed|dns_listener_failed|dns_cache_flush_failed|policy_or_grant_apply_rejected|sync_failed|sync_start_failed|helper_launch_failed' |
        Select-Object -Last 12 -ExpandProperty Line
}
foreach ($nic in Get-NetAdapter | Where-Object Status -eq 'Up') {
    $match = ([guid]$nic.InterfaceGuid).ToString() -in $dns.adapter_guids
    $servers = @(Get-DnsClientServerAddress -InterfaceIndex $nic.ifIndex |
        ForEach-Object { $_.ServerAddresses })
    Write-Output "Interface=$($nic.ifIndex) configured=$match IPv4_loopback=$('127.0.0.1' -in $servers) IPv6_loopback=$('::1' -in $servers)"
}
Get-NetUDPEndpoint -LocalPort 53 -ErrorAction SilentlyContinue |
    Format-Table LocalAddress,LocalPort,OwningProcess
Get-NetTCPConnection -State Listen -LocalPort 53 -ErrorAction SilentlyContinue |
    Format-Table LocalAddress,LocalPort,OwningProcess
if (!$dns.enabled) { return }
foreach ($target in 'upstream','127.0.0.1','::1','system') {
    foreach ($tcp in $false,$true) {
        foreach ($domain in 'example.org','example.com') {
            if ($target -eq 'upstream' -and $domain -eq 'example.com') { continue }
            $query = @{Name=$domain; Type='A'; DnsOnly=$true; NoHostsFile=$true; QuickTimeout=$true; TcpOnly=$tcp}
            if ($target -eq 'upstream') { $query.Server = $dns.upstream }
            elseif ($target -ne 'system') { $query.Server = $target }
            try {
                $answer = @(Resolve-DnsName @query | Where-Object Type -eq 'A')
                $result = "A_count=$($answer.Count)"
            } catch { $result = $_.FullyQualifiedErrorId.Split(',')[0] }
            Write-Output "Resolver=$target TCP_only=$tcp Domain=$domain Result=$result"
        }
    }
}
