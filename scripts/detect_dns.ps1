# Read-only discovery. Installation still performs its normal DNS backup/restore.
$ErrorActionPreference = 'Stop'
$candidates = @(Get-NetIPConfiguration | Where-Object {
    $_.NetAdapter.Status -eq 'Up' -and $_.NetAdapter.HardwareInterface -and
    ($_.IPv4DefaultGateway -or $_.IPv6DefaultGateway)
})
if ($candidates.Count -ne 1) {
    throw 'DNS auto-detection requires one active physical adapter with a default gateway. Set dns.adapter_guids and dns.upstream explicitly in NetworkConfig for this machine.'
}
$adapter = $candidates[0].NetAdapter
$addresses = @(Get-DnsClientServerAddress -InterfaceIndex $adapter.InterfaceIndex | ForEach-Object { $_.ServerAddresses })
$upstream = $null
foreach ($address in $addresses) {
    $parsedAddress = $null
    if ([Net.IPAddress]::TryParse($address, [ref]$parsedAddress) -and
        -not [Net.IPAddress]::IsLoopback($parsedAddress) -and
        $parsedAddress.ToString() -notin @('0.0.0.0', '::') -and
        -not $parsedAddress.IsIPv6LinkLocal) {
        $upstream = $parsedAddress.ToString()
        break
    }
}
if (-not $upstream) { throw 'No usable upstream DNS found. Restore the original DNS configuration or provide NetworkConfig manually.' }
@{ enabled = $true; adapter_guids = @(([Guid]$adapter.InterfaceGuid).ToString().ToUpperInvariant()); upstream = $upstream }
