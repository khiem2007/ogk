# Read-only discovery. Installation still performs its normal DNS backup/restore.
param([switch]$PreferPrimary, [string]$DnsUpstream)
$ErrorActionPreference = 'Stop'
$candidates = @(Get-NetIPConfiguration | Where-Object {
    $_.NetAdapter.Status -eq 'Up' -and $_.NetAdapter.HardwareInterface -and
    ($_.IPv4DefaultGateway -or $_.IPv6DefaultGateway)
})
if ($candidates.Count -eq 0) {
    throw 'DNS auto-detection requires one active physical adapter with a default gateway. Set dns.adapter_guids and dns.upstream explicitly in NetworkConfig for this machine.'
}
if ($candidates.Count -gt 1) {
    if (-not $PreferPrimary) {
        throw 'DNS auto-detection requires one active physical adapter with a default gateway. Set dns.adapter_guids and dns.upstream explicitly in NetworkConfig for this machine.'
    }
    $routes = @(Get-NetRoute -DestinationPrefix '0.0.0.0/0','::/0' -ErrorAction SilentlyContinue | Sort-Object RouteMetric, InterfaceMetric)
    $selected = $null
    foreach ($route in $routes) {
        $match = $candidates | Where-Object { $_.NetAdapter.InterfaceIndex -eq $route.InterfaceIndex } | Select-Object -First 1
        if ($match) {
            $selected = $match
            break
        }
    }
    if (-not $selected) {
        $selected = $candidates | Sort-Object { $_.NetAdapter.InterfaceIndex } | Select-Object -First 1
    }
    $candidates = @($selected)
}
$adapter = $candidates[0].NetAdapter
$addresses = if ($DnsUpstream) { @($DnsUpstream) } else {
    Get-DnsClientServerAddress -InterfaceIndex $adapter.InterfaceIndex | ForEach-Object { $_.ServerAddresses }
}
$upstream = $null
foreach ($address in $addresses) {
    $parsedAddress = $null
    if (![Net.IPAddress]::TryParse($address, [ref]$parsedAddress)) { continue }
    # Windows may list a local VPN resolver as both 127.x and ::ffff:127.x.
    if ($parsedAddress.IsIPv4MappedToIPv6) { $parsedAddress = $parsedAddress.MapToIPv4() }
    if ([Net.IPAddress]::IsLoopback($parsedAddress) -or
        $parsedAddress.ToString() -in @('0.0.0.0', '::') -or
        $parsedAddress.IsIPv6LinkLocal -or $parsedAddress.IsIPv6Multicast) { continue }
    $bytes = $parsedAddress.GetAddressBytes()
    if ($bytes.Length -eq 4 -and $bytes[0] -ge 224) { continue }
    if ($bytes.Length -eq 16 -and ($bytes[0] -eq 0 -or $bytes[0] -eq 254)) { continue }
    $upstream = $parsedAddress.ToString()
    break
}
if (-not $upstream) { throw 'No usable upstream DNS. Check VPN/WARP or specify -DnsUpstream with a reachable non-loopback lab resolver IP.' }
@{ enabled = $true; adapter_guids = @(([Guid]$adapter.InterfaceGuid).ToString().ToUpperInvariant()); upstream = $upstream }
