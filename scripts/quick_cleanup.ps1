param([switch]$PurgeAgentData)
$ErrorActionPreference = 'Stop'
# The existing uninstaller restores adapter DNS before removing the service.
& (Join-Path $PSScriptRoot 'uninstall_agent.ps1') -PurgeData:$PurgeAgentData
Write-Output 'Stop the lab server and demo terminal with Ctrl+C. Lab database, accounts and keys are retained in ProgramData\OpenGuardKidsProjectLab.'
