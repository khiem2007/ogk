param(
    [Parameter(Mandatory)] [string]$ChildAccount,
    [string]$AgentDirectory = (Join-Path (Split-Path -Parent $PSScriptRoot) 'runtime\dist\OpenGuardKids'),
    [string]$NetworkConfig = (Join-Path $env:ProgramData 'OpenGuardKidsProjectLab\network.json'),
    [switch]$EnableDns,
    [string]$DnsUpstream
)
if ($DnsUpstream -and !$EnableDns) { throw 'Use -DnsUpstream together with -EnableDns.' }
$ErrorActionPreference = 'Stop'
& (Join-Path $PSScriptRoot 'install_agent.ps1') -AgentDirectory $AgentDirectory -ChildAccount $ChildAccount -NetworkConfig $NetworkConfig -AutoDetectDns:$EnableDns -DnsUpstream $DnsUpstream
Write-Output 'Create an enrollment code in Dashboard, then enter it below.'
& (Join-Path $PSScriptRoot 'enroll_agent.ps1')
