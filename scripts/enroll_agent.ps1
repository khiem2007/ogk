param([string]$PythonExe)
$ErrorActionPreference='Stop'
$repository=Split-Path -Parent $PSScriptRoot
if ($PythonExe) {
    & $PythonExe (Join-Path $repository 'agent\windows\cli.py') enroll
    if ($LASTEXITCODE) { throw 'Enrollment failed' }
} else {
    $executable=Join-Path $env:ProgramFiles 'OpenGuardKidsB05\bin\OpenGuardKids.exe'
    $codePath=Join-Path $env:ProgramData 'OpenGuardKidsB05\enrollment-code.tmp'
    $secureCode=Read-Host 'Enrollment code' -AsSecureString
    $pointer=[Runtime.InteropServices.Marshal]::SecureStringToBSTR($secureCode)
    try {
        $code=[Runtime.InteropServices.Marshal]::PtrToStringBSTR($pointer)
        Set-Content -LiteralPath $codePath -Value $code -Encoding UTF8 -NoNewline
        $process=Start-Process -FilePath $executable -ArgumentList ('enroll --code-file "'+$codePath+'"') -PassThru -Wait -WindowStyle Hidden
        if ($process.ExitCode) { throw 'Enrollment failed; check server configuration and code.' }
    } finally {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($pointer)
        Remove-Item -LiteralPath $codePath -Force -ErrorAction SilentlyContinue
    }
}
Start-Service OpenGuardKidsB05
