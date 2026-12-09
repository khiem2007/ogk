# Run elevated inside the disposable OGK-TV2-Win11 VM only.
param([switch]$Rebuild,[switch]$DiagnosticsOnly,[switch]$KeepBackend,[switch]$ExtendedOnly,[switch]$FinalChecksOnly,[switch]$ProfileOnly,[switch]$StabilityOnly,[switch]$CampaignOnly,[switch]$LifecycleOnly)
$ErrorActionPreference='Stop'
if ($DiagnosticsOnly) {
    Copy-Item -LiteralPath C:\lab\tv2-lab\ca.pem -Destination C:\lab\tv2-public-ca.pem -Force
    $state=Join-Path $env:ProgramData 'OpenGuardKidsB05'
    Copy-Item -LiteralPath (Join-Path $state 'status.json') -Destination 'C:\lab\tv2-service-status.json' -Force
    Get-Content -LiteralPath (Join-Path $state 'service.log') -Tail 80 | Set-Content C:\lab\tv2-service-tail.log
    Get-ScheduledTask -TaskName 'OGK-TV2-*' | ForEach-Object { Get-ScheduledTaskInfo -TaskName $_.TaskName } | Select-Object TaskName,LastTaskResult | ConvertTo-Json | Set-Content C:\lab\tv2-task-status.json
    Get-ScheduledTask -TaskName 'OGK-TV2-*' | Select-Object TaskName,State | ConvertTo-Json | Set-Content C:\lab\tv2-task-state.json
    exit 0
}
Start-Transcript -Path 'C:\lab\tv2-setup-latest.log' -Force | Out-Null
foreach ($taskName in @('OGK-TV2-Stability','OGK-TV2-FinalChecks','OGK-TV2-Campaign','OGK-TV2-Lifecycle')) {
    if (Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue | Where-Object State -eq Running) {
        throw ('Wait for '+$taskName+' before copying sources or rebuilding')
    }
}
if ($ExtendedOnly -or $FinalChecksOnly -or $ProfileOnly -or $StabilityOnly -or $CampaignOnly -or $LifecycleOnly) {
    if (Get-ScheduledTask -TaskName OGK-TV2-ExtendedAcceptance -ErrorAction SilentlyContinue | Where-Object State -eq Running) { throw 'Wait for the running extended campaign before copying lab sources' }
}
if ($ExtendedOnly) {
    if (Get-ScheduledTask -TaskName OGK-TV2-Acceptance -ErrorAction SilentlyContinue | Where-Object State -eq Running) { throw 'Wait for the main acceptance task' }
    # Invalidate the previous result before source copying/task registration so
    # a host observer cannot treat an old failure as the new run's progress.
    '{"step":"copying_extended_sources","network_link":"on"}' | Set-Content C:\lab\tv2-extended-progress.json -Encoding ASCII
}
'copying_sources' | Set-Content C:\lab\tv2-setup-stage.txt
$lab='C:\lab\tv2-lab'
New-Item -ItemType Directory -Path $lab -Force | Out-Null
& icacls.exe $lab /inheritance:r /grant:r '*S-1-5-18:(OI)(CI)F' '*S-1-5-32-544:(OI)(CI)F' | Out-Null
if ($LASTEXITCODE) { throw 'Lab secret ACL failed' }
$sourceRoot='C:\lab\tv2-source'
New-Item -ItemType Directory -Path $sourceRoot -Force | Out-Null
& icacls.exe $sourceRoot /grant:r '*S-1-5-18:(OI)(CI)F' '*S-1-5-32-544:(OI)(CI)F' '*S-1-5-32-545:(OI)(CI)RX' | Out-Null
if ($LASTEXITCODE) { throw 'Source root ACL failed' }
& icacls.exe $sourceRoot /inheritance:r | Out-Null
if ($LASTEXITCODE) { throw 'Source root inheritance failed' }
foreach ($name in @('agent','server','contracts','scripts')) {
    Copy-Item -LiteralPath ('\\VBOXSVR\ogk\'+$name) -Destination 'C:\lab\tv2-source' -Recurse -Force
}
Copy-Item -LiteralPath '\\VBOXSVR\ogk\pytest.ini' -Destination 'C:\lab\tv2-source' -Force
if ($ProfileOnly) {
    $tools=Join-Path $sourceRoot 'runtime\tools'
    New-Item -ItemType Directory -Path $tools -Force | Out-Null
    Copy-Item -LiteralPath '\\VBOXSVR\ogk\runtime\py-spy.exe' -Destination $tools -Force
    $principal=New-ScheduledTaskPrincipal -UserId SYSTEM -LogonType ServiceAccount -RunLevel Highest
    $action=New-ScheduledTaskAction -Execute 'C:\lab\python\python.exe' -Argument 'C:\lab\tv2-source\scripts\tv2_profile_lab.py' -WorkingDirectory $sourceRoot
    $settings=New-ScheduledTaskSettingsSet -ExecutionTimeLimit (New-TimeSpan -Minutes 12) -MultipleInstances IgnoreNew
    Register-ScheduledTask -TaskName OGK-TV2-Profile -Action $action -Principal $principal -Settings $settings -Force | Out-Null
    Start-ScheduledTask OGK-TV2-Profile
    Write-Host 'Started PROFILE diagnostics: owned service/helper/backend stacks, no rebuild.'
    Write-Host 'Switch to Child now. This diagnostic run is separate from acceptance.'
    Stop-Transcript | Out-Null
    exit 0
}
if ($FinalChecksOnly) {
    if (Get-ScheduledTask -TaskName 'OGK-TV2-ExtendedAcceptance' -ErrorAction SilentlyContinue | Where-Object State -eq Running) { throw 'Wait until the timed campaign finishes' }
    $principal=New-ScheduledTaskPrincipal -UserId SYSTEM -LogonType ServiceAccount -RunLevel Highest
    $action=New-ScheduledTaskAction -Execute 'C:\lab\python\python.exe' -Argument 'C:\lab\tv2-source\scripts\tv2_vm_final_checks.py' -WorkingDirectory $sourceRoot
    $settings=New-ScheduledTaskSettingsSet -ExecutionTimeLimit (New-TimeSpan -Minutes 20) -MultipleInstances IgnoreNew
    Register-ScheduledTask -TaskName OGK-TV2-FinalChecks -Action $action -Principal $principal -Settings $settings -Force | Out-Null
    '{"step":"starting_final_checks"}' | Set-Content C:\lab\tv2-final-progress.json -Encoding ASCII
    Start-ScheduledTask OGK-TV2-FinalChecks
    Stop-Transcript | Out-Null
    exit 0
}
if ($ExtendedOnly) {
    $principal=New-ScheduledTaskPrincipal -UserId SYSTEM -LogonType ServiceAccount -RunLevel Highest
    $settings=New-ScheduledTaskSettingsSet -ExecutionTimeLimit (New-TimeSpan -Hours 2) -MultipleInstances IgnoreNew
    if (Get-ScheduledTask -TaskName OGK-TV2-Acceptance -ErrorAction SilentlyContinue | Where-Object State -eq Running) { throw 'Wait for the main acceptance task before extended measurements' }
    if (Get-ScheduledTask -TaskName OGK-TV2-ExtendedAcceptance -ErrorAction SilentlyContinue | Where-Object State -eq Running) { throw 'An extended campaign is already running' }
    Stop-ScheduledTask OGK-TV2-LabBackend
    Start-ScheduledTask OGK-TV2-LabBackend
    $extendedRunner=Join-Path $lab 'extended.ps1'
@'
$recovery=Start-Process -FilePath 'C:\lab\python\python.exe' -ArgumentList 'C:\lab\tv2-source\scripts\tv2_vm_acceptance.py' -WorkingDirectory 'C:\lab\tv2-source' -Wait -PassThru -WindowStyle Hidden -RedirectStandardOutput 'C:\lab\tv2-extended-preflight-output.log' -RedirectStandardError 'C:\lab\tv2-extended-preflight-errors.log'
if ($recovery.ExitCode) {
    '{"step":"failed","network_link":"on","error":"Lab preflight failed; inspect tv2-extended-preflight-errors.log"}' | Set-Content C:\lab\tv2-extended-progress.json -Encoding ASCII
    exit $recovery.ExitCode
}
$measurement=Start-Process -FilePath 'C:\lab\python\python.exe' -ArgumentList 'C:\lab\tv2-source\scripts\tv2_extended_acceptance.py' -WorkingDirectory 'C:\lab\tv2-source' -Wait -PassThru -WindowStyle Hidden -RedirectStandardOutput 'C:\lab\tv2-extended-output.log' -RedirectStandardError 'C:\lab\tv2-extended-errors.log'
exit $measurement.ExitCode
'@ | Set-Content -LiteralPath $extendedRunner -Encoding ASCII
    $action=New-ScheduledTaskAction -Execute 'C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe' -Argument ('-NoProfile -ExecutionPolicy Bypass -File "'+$extendedRunner+'"') -WorkingDirectory $sourceRoot
    Register-ScheduledTask -TaskName OGK-TV2-ExtendedAcceptance -Action $action -Principal $principal -Settings $settings -Force | Out-Null
    '{"step":"starting_extended_acceptance","network_link":"on"}' | Set-Content C:\lab\tv2-extended-progress.json -Encoding ASCII
    Start-ScheduledTask OGK-TV2-ExtendedAcceptance
    'started_extended_acceptance' | Set-Content C:\lab\tv2-setup-stage.txt
    Stop-Transcript | Out-Null
    exit 0
}
if ($Rebuild) {
    'building' | Set-Content C:\lab\tv2-setup-stage.txt
    $build=Start-Process -FilePath 'powershell.exe' -ArgumentList '-NoProfile -ExecutionPolicy Bypass -File C:\lab\tv2-source\scripts\build_windows_agent.ps1 -PythonExe C:\lab\python\python.exe' -WorkingDirectory 'C:\lab\tv2-source' -Wait -PassThru -WindowStyle Hidden -RedirectStandardOutput 'C:\lab\tv2-build.log' -RedirectStandardError 'C:\lab\tv2-build-errors.log'
    if ($build.ExitCode) { throw 'Frozen build failed; inspect lab build log' }
    $installedBin=Join-Path $env:ProgramFiles 'OpenGuardKidsB05\bin'
    if (Test-Path -LiteralPath (Join-Path $installedBin 'OpenGuardKids.exe')) {
        'upgrading_frozen_install' | Set-Content C:\lab\tv2-setup-stage.txt
        $serviceProcessId=(Get-CimInstance Win32_Service -Filter "Name='OpenGuardKidsB05'").ProcessId
        $serviceProcess=if ($serviceProcessId) { Get-Process -Id $serviceProcessId -ErrorAction SilentlyContinue } else { $null }
        Stop-Service OpenGuardKidsB05
        (Get-Service OpenGuardKidsB05).WaitForStatus('Stopped',[TimeSpan]::FromMinutes(3))
        if ($serviceProcess -and -not $serviceProcess.WaitForExit(30000)) { throw 'Old service process has not exited' }
        Get-ChildItem -LiteralPath 'C:\lab\tv2-source\runtime\dist\OpenGuardKids' | Copy-Item -Destination $installedBin -Recurse -Force
        try { Start-Service OpenGuardKidsB05 -ErrorAction Stop }
        catch {
            if ((Get-Service OpenGuardKidsB05).Status -ne 'Stopped') { throw }
            # A first frozen-process launch can hit SCM's startup timeout on
            # the constrained lab VM. Retry once, retaining failure if it recurs.
            Start-Sleep -Seconds 2
            Start-Service OpenGuardKidsB05 -ErrorAction Stop
        }
    }
}
if ($LifecycleOnly) {
    $principal=New-ScheduledTaskPrincipal -UserId SYSTEM -LogonType ServiceAccount -RunLevel Highest
    $action=New-ScheduledTaskAction -Execute 'C:\lab\python\python.exe' -Argument 'C:\lab\tv2-source\scripts\tv2_vm_lifecycle.py' -WorkingDirectory $sourceRoot
    $trigger=New-ScheduledTaskTrigger -AtStartup
    $settings=New-ScheduledTaskSettingsSet -ExecutionTimeLimit (New-TimeSpan -Minutes 30) -MultipleInstances IgnoreNew
    Register-ScheduledTask -TaskName OGK-TV2-Lifecycle -Action $action -Principal $principal -Trigger $trigger -Settings $settings -Force | Out-Null
    '{"step":"starting_lifecycle","network_link":"on"}' | Set-Content C:\lab\tv2-lifecycle-progress.json -Encoding ASCII
    Start-ScheduledTask OGK-TV2-Lifecycle
    Stop-Transcript | Out-Null
    exit 0
}
if ($CampaignOnly) {
    if (Get-ScheduledTask -TaskName OGK-TV2-Acceptance -ErrorAction SilentlyContinue | Where-Object State -eq Running) { throw 'Wait for main acceptance before campaign' }
    $principal=New-ScheduledTaskPrincipal -UserId SYSTEM -LogonType ServiceAccount -RunLevel Highest
    $action=New-ScheduledTaskAction -Execute 'C:\lab\python\python.exe' -Argument 'C:\lab\tv2-source\scripts\tv2_vm_campaign.py' -WorkingDirectory $sourceRoot
    $settings=New-ScheduledTaskSettingsSet -ExecutionTimeLimit (New-TimeSpan -Hours 2) -MultipleInstances IgnoreNew
    Register-ScheduledTask -TaskName OGK-TV2-Campaign -Action $action -Principal $principal -Settings $settings -Force | Out-Null
    '{"step":"starting_campaign","network_link":"on"}' | Set-Content C:\lab\tv2-campaign-progress.json -Encoding ASCII
    Start-ScheduledTask OGK-TV2-Campaign
    Write-Host 'Started CAMPAIGN: stability, latency, one-hour usage, outages and native checks.'
    Write-Host 'Switch to Child now. Keep this session open until the native checks request sign-in.'
    Stop-Transcript | Out-Null
    exit 0
}
if ($StabilityOnly) {
    if (Get-ScheduledTask -TaskName OGK-TV2-Acceptance -ErrorAction SilentlyContinue | Where-Object State -eq Running) { throw 'Wait for main acceptance before tracing' }
    $principal=New-ScheduledTaskPrincipal -UserId SYSTEM -LogonType ServiceAccount -RunLevel Highest
    $action=New-ScheduledTaskAction -Execute 'C:\lab\python\python.exe' -Argument 'C:\lab\tv2-source\scripts\tv2_stability_probe.py' -WorkingDirectory $sourceRoot
    $settings=New-ScheduledTaskSettingsSet -ExecutionTimeLimit (New-TimeSpan -Minutes 15) -MultipleInstances IgnoreNew
    Register-ScheduledTask -TaskName OGK-TV2-Stability -Action $action -Principal $principal -Settings $settings -Force | Out-Null
    '{"step":"starting_stability"}' | Set-Content C:\lab\tv2-stability-progress.json -Encoding ASCII
    Start-ScheduledTask OGK-TV2-Stability
    Write-Host 'Started STABILITY ONLY: five minutes; this does not start the long campaign.'
    Write-Host 'Switch to Child now. After a passing result, run this script with -CampaignOnly.'
    Stop-Transcript | Out-Null
    exit 0
}
if (-not (Test-Path 'C:\lab\tv2-source\runtime\lab-dist\OGKDemo\OGKDemo.exe')) {
    'building_benign_demo' | Set-Content C:\lab\tv2-setup-stage.txt
    $demo=Start-Process -FilePath 'C:\lab\python\python.exe' -ArgumentList '-m PyInstaller --noconfirm --onedir --console --name OGKDemo --distpath runtime/lab-dist --workpath runtime/demo-build --specpath runtime scripts/windows_demo_app.py' -WorkingDirectory 'C:\lab\tv2-source' -Wait -PassThru -WindowStyle Hidden -RedirectStandardOutput 'C:\lab\tv2-demo-build.log' -RedirectStandardError 'C:\lab\tv2-demo-build-errors.log'
    if ($demo.ExitCode) { throw 'Benign demo build failed' }
}
# Scheduled SYSTEM actions must use local code that Child cannot alter.
foreach ($protectedPath in @('C:\lab\tv2-source','C:\lab\python')) {
    & icacls.exe $protectedPath /grant:r '*S-1-5-18:(OI)(CI)F' '*S-1-5-32-544:(OI)(CI)F' '*S-1-5-32-545:(OI)(CI)RX' | Out-Null
    if ($LASTEXITCODE) { throw 'Lab root ACL failed' }
    & icacls.exe $protectedPath /inheritance:r | Out-Null
    if ($LASTEXITCODE) { throw 'Lab root inheritance failed' }
}
$principal=New-ScheduledTaskPrincipal -UserId SYSTEM -LogonType ServiceAccount -RunLevel Highest
$trigger=New-ScheduledTaskTrigger -AtStartup
$settings=New-ScheduledTaskSettingsSet -ExecutionTimeLimit (New-TimeSpan -Hours 4) -MultipleInstances IgnoreNew
if (-not $KeepBackend) {
Stop-ScheduledTask OGK-TV2-LabBackend -ErrorAction SilentlyContinue
# Retire only an orphan from an older version of this disposable lab runner.
# A port number alone never authorizes terminating an unrelated process.
Get-CimInstance Win32_Process -Filter "Name='python.exe'" | Where-Object {
    $_.ExecutablePath -ieq 'C:\lab\python\python.exe' -and
    $_.CommandLine -match '(?i)^"?C:\\lab\\python\\python.exe"?\s+"?C:\\lab\\(repo|tv2-source)\\scripts\\tv2_lab_backend\.py"?\s*$'
} | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
'preparing_backend' | Set-Content C:\lab\tv2-setup-stage.txt
$preparation=Start-Process -FilePath 'C:\lab\python\python.exe' -ArgumentList 'C:\lab\tv2-source\scripts\tv2_lab_backend.py --prepare' -Wait -PassThru -WindowStyle Hidden -RedirectStandardOutput (Join-Path $lab 'prepare.log') -RedirectStandardError (Join-Path $lab 'prepare-errors.log')
if ($preparation.ExitCode) { throw 'Backend preparation failed; inspect protected prepare-errors.log' }
$principal=New-ScheduledTaskPrincipal -UserId SYSTEM -LogonType ServiceAccount -RunLevel Highest
$trigger=New-ScheduledTaskTrigger -AtStartup
$settings=New-ScheduledTaskSettingsSet -ExecutionTimeLimit (New-TimeSpan -Hours 4) -MultipleInstances IgnoreNew
$backendRunner=Join-Path $lab 'backend.ps1'
@'
$process=Start-Process -FilePath 'C:\lab\python\python.exe' -ArgumentList 'C:\lab\tv2-source\scripts\tv2_lab_backend.py' -WorkingDirectory 'C:\lab\tv2-source' -Wait -PassThru -WindowStyle Hidden -RedirectStandardOutput 'C:\lab\tv2-backend-output.log' -RedirectStandardError 'C:\lab\tv2-backend-errors.log'
exit $process.ExitCode
'@ | Set-Content -LiteralPath $backendRunner -Encoding ASCII
$backend=New-ScheduledTaskAction -Execute 'C:\lab\python\python.exe' -Argument 'C:\lab\tv2-source\scripts\tv2_lab_backend.py' -WorkingDirectory 'C:\lab\tv2-source'
$backendSettings=New-ScheduledTaskSettingsSet -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew
Register-ScheduledTask -TaskName OGK-TV2-LabBackend -Action $backend -Principal $principal -Trigger $trigger -Settings $backendSettings -Force | Out-Null
'starting_backend' | Set-Content C:\lab\tv2-setup-stage.txt
if ((Get-ScheduledTask OGK-TV2-LabBackend).State -ne 'Running') { Start-ScheduledTask OGK-TV2-LabBackend }
}
$runner=Join-Path $lab 'accept.ps1'
@'
$process=Start-Process -FilePath 'C:\lab\python\python.exe' -ArgumentList 'C:\lab\tv2-source\scripts\tv2_vm_acceptance.py' -WorkingDirectory 'C:\lab\tv2-source' -Wait -PassThru -WindowStyle Hidden -RedirectStandardOutput 'C:\lab\tv2-accept-output.log' -RedirectStandardError 'C:\lab\tv2-accept-errors.log'
exit $process.ExitCode
'@ | Set-Content -LiteralPath $runner -Encoding ASCII
$accept=New-ScheduledTaskAction -Execute 'C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe' -Argument ('-NoProfile -ExecutionPolicy Bypass -File "'+$runner+'"') -WorkingDirectory 'C:\lab\tv2-source'
Register-ScheduledTask -TaskName OGK-TV2-Acceptance -Action $accept -Principal $principal -Trigger $trigger -Settings $settings -Force | Out-Null
Unregister-ScheduledTask OGK-TV2-LabUpdate -Confirm:$false -ErrorAction SilentlyContinue
'{"step":"starting_acceptance"}' | Set-Content C:\lab\tv2-progress.json -Encoding ASCII
Start-ScheduledTask OGK-TV2-Acceptance
'Lab tasks started' | Set-Content C:\lab\tv2-setup-status.log
'started_acceptance' | Set-Content C:\lab\tv2-setup-stage.txt
Stop-Transcript | Out-Null
