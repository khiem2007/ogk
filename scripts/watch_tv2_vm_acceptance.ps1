param(
    [string]$VMName='OGK-TV2-Win11',
    [string]$ParentPasswordFile='D:\VM-Lab\guest-password.txt',
    [string]$ChildPasswordFile='D:\VM-Lab\child-password.txt',
    [int]$TimeoutSeconds=2400
)
$ErrorActionPreference='Stop'
$vbox='C:\Program Files\Oracle\VirtualBox\VBoxManage.exe'
$repo=Split-Path -Parent $PSScriptRoot
$runtime=Join-Path $repo 'runtime'
New-Item -ItemType Directory -Path $runtime -Force | Out-Null
$target=$runtime.Replace('\','/')+'/'
$progressFile=Join-Path $runtime 'tv2-progress.json'
$deadline=[DateTime]::UtcNow.AddSeconds($TimeoutSeconds)
$last=''
$fixture=''
while ([DateTime]::UtcNow -lt $deadline) {
    # The VirtualBox copy command may retain the tail of an existing target;
    # remove only this known generated observation file before copying it.
    Remove-Item -LiteralPath $progressFile -Force -ErrorAction SilentlyContinue
    try {
        & $vbox guestcontrol $VMName copyfrom --username ogklab --passwordfile $ParentPasswordFile --target-directory $target 'C:\lab\tv2-progress.json' 2>$null
        if ($LASTEXITCODE -or -not (Test-Path -LiteralPath $progressFile)) { Start-Sleep -Seconds 2; continue }
        $value=Get-Content -LiteralPath $progressFile -Raw | ConvertFrom-Json
    } catch { Start-Sleep -Seconds 2; continue }
    $label=$value.step
    if ($value.completed) { $label+=' '+$value.completed+'/'+$value.total }
    if ($label -ne $last) { Write-Output $label; $last=$label }
    if ($value.step -eq 'launch_demo_as_child') {
        if ($value.executable -ne 'C:\lab\OGKDemo\ogk-renamed-demo.exe') { throw 'Unexpected fixture executable' }
        $key=[string]$value.sequence
        if ($fixture -ne $key) {
            $fixture=$key
            & $vbox guestcontrol $VMName run --username Child --passwordfile $ChildPasswordFile --exe $value.executable --wait-stdout --wait-stderr --timeout 15000 -- --wait 120
            Write-Output ('Child fixture exit: '+$LASTEXITCODE+'; waiting for service proof')
        }
    } else { $fixture='' }
    if ($value.step -in @('completed','failed')) {
        $report=Join-Path $runtime 'tv2-acceptance.json'
        Remove-Item -LiteralPath $report -Force -ErrorAction SilentlyContinue
        & $vbox guestcontrol $VMName copyfrom --username ogklab --passwordfile $ParentPasswordFile --target-directory $target 'C:\lab\tv2-acceptance.json'
        if ($value.step -eq 'failed') { throw $value.error }
        exit 0
    }
    Start-Sleep -Seconds 2
}
throw 'Timed out waiting for disposable VM acceptance'
