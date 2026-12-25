param([int]$TimeoutSeconds=4800,[ValidateSet('extended','campaign','lifecycle')][string]$Campaign='extended')
$ErrorActionPreference='Stop'
$vm='OGK-TV2-Win11'
$vbox='C:\Program Files\Oracle\VirtualBox\VBoxManage.exe'
$runtime=Join-Path (Split-Path -Parent $PSScriptRoot) 'runtime'
$target=$runtime.Replace('\','/')+'/'
$observation=Join-Path $runtime ('tv2-'+$Campaign+'-progress.json')
$stream=Join-Path $runtime ('tv2-'+$Campaign+'-observer.jsonl')
$streamErrors=Join-Path $runtime ('tv2-'+$Campaign+'-observer-errors.log')
$parentPassword='D:\VM-Lab\guest-password.txt'
$childPassword='D:\VM-Lab\child-password.txt'
$initial=@(& $vbox showvminfo $vm --machinereadable)
if ($initial -notcontains 'cableconnected1="on"') { throw 'The dedicated lab NIC must be connected before this test' }
$deadline=[DateTime]::UtcNow.AddSeconds($TimeoutSeconds)
$link='on'
$last=''
$fixture=''
$lastInput=[DateTime]::MinValue
if (-not ('OGKTV2Power' -as [type])) {
    Add-Type -TypeDefinition @'
using System.Runtime.InteropServices;
public static class OGKTV2Power {
    [DllImport("kernel32.dll")]
    public static extern uint SetThreadExecutionState(uint flags);
}
'@
}
if (-not [OGKTV2Power]::SetThreadExecutionState(2147483649)) { throw 'Cannot keep the host awake for the timed VM test' }
$observer=$null
try {
    # A new guest logon/process every two seconds distorts this one-vCPU lab.
    # Keep one non-elevated observer alive and stream its allowlisted JSON.
    $arguments=@('guestcontrol',$vm,'run','--username','ogklab','--passwordfile',$parentPassword,
        '--exe','C:\lab\python\python.exe','--wait-stdout','--wait-stderr','--timeout',([string](($TimeoutSeconds+60)*1000)),
        '--','-u','\\VBOXSVR\ogk\scripts\observe_tv2_vm.py','--campaign',$Campaign,'--timeout-seconds',([string]$TimeoutSeconds))
    $observer=Start-Process -FilePath $vbox -ArgumentList $arguments -PassThru -WindowStyle Hidden -RedirectStandardOutput $stream -RedirectStandardError $streamErrors
    while ([DateTime]::UtcNow -lt $deadline) {
        $line=Get-Content -LiteralPath $stream -Tail 1 -ErrorAction SilentlyContinue
        if (-not $line) {
            if ($observer.HasExited) { throw 'The persistent guest observer exited before producing progress; inspect its stderr log' }
            Start-Sleep -Seconds 2
            continue
        }
        try { $value=$line | ConvertFrom-Json } catch { Start-Sleep -Seconds 2; continue }
        $line | Set-Content -LiteralPath $observation -Encoding ASCII
        if ($value.network_link -notin @('on','off')) { throw 'Unexpected NIC state requested' }
        if ($link -ne $value.network_link) {
            & $vbox controlvm $vm setlinkstate1 $value.network_link
            if ($LASTEXITCODE) { throw 'Failed to change the disposable VM NIC link' }
            $link=$value.network_link
        }
        if ($value.step -in @('measuring_one_hour_usage','disconnecting_lab_network','restoring_lab_network','launch_demo_as_child') -and
                ([DateTime]::UtcNow-$lastInput).TotalSeconds -ge 30) {
            # One complete Shift press/release keeps GetLastInputInfo active;
            # no text, screenshot, key capture or account credential is collected.
            & $vbox controlvm $vm keyboardputscancode 2a aa
            $lastInput=[DateTime]::UtcNow
        }
        $label=$value.step
        if ($value.phase) { $label=$value.phase+': '+$label }
        if ($value.completed) { $label+=' '+$value.completed+'/'+$value.total }
        if ($value.elapsed_seconds) { $label+=' '+[math]::Floor($value.elapsed_seconds/60)+' min' }
        if ($label -ne $last) { Write-Output $label; $last=$label }
        if ($value.step -eq 'launch_demo_as_child') {
            if ($value.executable -ne 'C:\lab\OGKDemo\ogk-renamed-demo.exe') { throw 'Unexpected fixture path' }
            if ($fixture -ne [string]$value.sequence) {
                $fixture=[string]$value.sequence
                & $vbox guestcontrol $vm run --username Child --passwordfile $childPassword --exe $value.executable --wait-stdout --wait-stderr --timeout 15000 -- --wait 120
            }
        } else { $fixture='' }
        if ($value.step -in @('completed','failed')) {
            $reportName='tv2-'+$Campaign+'-acceptance.json'
            Remove-Item -LiteralPath (Join-Path $runtime $reportName) -Force -ErrorAction SilentlyContinue
            & $vbox guestcontrol $vm copyfrom --username ogklab --passwordfile $parentPassword --target-directory $target ('C:\lab\'+$reportName)
            if ($value.step -eq 'failed') { throw $value.error }
            return
        }
        Start-Sleep -Seconds 2
    }
    throw 'Timed out waiting for extended VM acceptance'
} finally {
    if ($link -eq 'off') { & $vbox controlvm $vm setlinkstate1 on }
    if ($observer -and -not $observer.HasExited) { Stop-Process -Id $observer.Id -Force }
    [void][OGKTV2Power]::SetThreadExecutionState(2147483648)
}
