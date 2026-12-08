$ErrorActionPreference = 'Stop'
if (Get-Service OpenGuardKidsB05 -ErrorAction SilentlyContinue) {
    Stop-Service OpenGuardKidsB05
    & sc.exe delete OpenGuardKidsB05
    if ($LASTEXITCODE) { throw 'SCM service removal failed' }
}
Write-Output 'B05 service removed. Protected code, configuration and usage files are retained for review.'
