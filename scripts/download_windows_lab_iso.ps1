param(
    [Parameter(Mandatory)] [string]$Url,
    [Parameter(Mandatory)] [long]$ExpectedBytes,
    [Parameter(Mandatory)] [string]$ExpectedHash,
    [Parameter(Mandatory)] [string]$IsoName
)

# Download an official Microsoft evaluation ISO in parallel ranges, then
# verify the Microsoft-published SHA-256 before use.
$ErrorActionPreference = 'Stop'
$labDirectory = 'D:\VM-Lab'
$partsDirectory = Join-Path $labDirectory 'iso-parts'
$isoPath = Join-Path $labDirectory $IsoName
$partBytes = [long][Math]::Ceiling($ExpectedBytes / 8)

if (-not (Test-Path -LiteralPath $labDirectory -PathType Container)) {
    throw "VM lab directory does not exist: $labDirectory"
}
if (Test-Path -LiteralPath $isoPath) {
    throw "ISO destination already exists: $isoPath"
}
New-Item -ItemType Directory -Path $partsDirectory -Force | Out-Null
$rangeBytes = [long]64MB
$maxConcurrentTransfers = 8
while ($true) {
    $transfers = @()
    for ($index = 0; $index -lt 8; $index++) {
        if ($transfers.Count -ge $maxConcurrentTransfers) { break }
        $partPath = Join-Path $partsDirectory ('part-{0:D2}' -f $index)
        $start = [long]$index * $partBytes
        $length = [Math]::Min($partBytes, $expectedBytes - $start)
        $existing = if (Test-Path -LiteralPath $partPath) { (Get-Item -LiteralPath $partPath).Length } else { 0 }
        if ($existing -gt $length) { throw "ISO range is larger than expected: $partPath" }
        if ($existing -eq $length) { continue }
        $target = "$partPath.tail"
        if (Test-Path -LiteralPath $target) { throw "Unreconciled ISO tail exists: $target" }
        $rangeStart = $start + $existing
        $rangeEnd = $rangeStart + [Math]::Min($rangeBytes, $length - $existing) - 1
        $arguments = @(
            '--location', '--fail', '--silent', '--show-error',
            '--retry', '5', '--retry-delay', '2', '--connect-timeout', '20', '--max-time', '180',
            '--range', "$rangeStart-$rangeEnd",
            '--output', $target, $url
        )
        $process = Start-Process -FilePath 'curl.exe' -ArgumentList $arguments -PassThru -WindowStyle Hidden
        $transfers += [pscustomobject]@{ Process = $process; Part = $partPath; Tail = $target; Maximum = $rangeEnd - $rangeStart + 1 }
    }
    if ($transfers.Count -eq 0) { break }
    while (@($transfers | Where-Object { -not $_.Process.HasExited }).Count -gt 0) {
        Start-Sleep -Seconds 10
        foreach ($transfer in $transfers) { $transfer.Process.Refresh() }
    }
    foreach ($transfer in $transfers) {
        $tail = Get-Item -LiteralPath $transfer.Tail -ErrorAction Stop
        if ($tail.Length -le 0 -or $tail.Length -gt $transfer.Maximum) {
            throw "ISO range made no valid progress: $($transfer.Tail) (curl $($transfer.Process.ExitCode))"
        }
        $destinationPart = [System.IO.File]::Open($transfer.Part, 'OpenOrCreate', 'Write')
        try {
            [void]$destinationPart.Seek(0, 'End')
            $sourceTail = [System.IO.File]::OpenRead($transfer.Tail)
            try { $sourceTail.CopyTo($destinationPart) } finally { $sourceTail.Dispose() }
        } finally { $destinationPart.Dispose() }
        Remove-Item -LiteralPath $transfer.Tail
    }
    $downloaded = (Get-ChildItem -LiteralPath $partsDirectory -Filter 'part-??' -File | Measure-Object Length -Sum).Sum
    Write-Output ('Downloaded {0:N2} / {1:N2} GiB' -f ($downloaded / 1GB), ($expectedBytes / 1GB))
}

$destination = [System.IO.File]::Create($isoPath)
try {
    for ($index = 0; $index -lt 8; $index++) {
        $partPath = Join-Path $partsDirectory ('part-{0:D2}' -f $index)
        $part = Get-Item -LiteralPath $partPath -ErrorAction Stop
        $expectedPart = [Math]::Min($partBytes, $expectedBytes - [long]$index * $partBytes)
        if ($part.Length -ne $expectedPart) { throw "Incorrect ISO range size: $partPath" }
        $source = [System.IO.File]::OpenRead($partPath)
        try { $source.CopyTo($destination) } finally { $source.Dispose() }
    }
} finally {
    $destination.Dispose()
}
if ((Get-Item -LiteralPath $isoPath).Length -ne $expectedBytes) {
    throw 'Incorrect ISO size after assembly'
}
$actualHash = (Get-FileHash -LiteralPath $isoPath -Algorithm SHA256).Hash
if ($actualHash -ne $expectedHash) { throw "ISO SHA-256 mismatch: $actualHash" }
Write-Output "Verified Microsoft ISO SHA-256: $actualHash"
for ($index = 0; $index -lt 8; $index++) {
    Remove-Item -LiteralPath (Join-Path $partsDirectory ('part-{0:D2}' -f $index))
}
