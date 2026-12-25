param([Parameter(Mandatory)] [string]$PythonExe)
$ErrorActionPreference='Stop'
$repository=Split-Path -Parent $PSScriptRoot
Push-Location $repository
try {
    & $PythonExe -m pip install -r agent/requirements.txt -r scripts/requirements-windows-build.txt
    if ($LASTEXITCODE) { throw 'Build dependencies failed' }
    & $PythonExe -m PyInstaller --noconfirm --clean --onedir --noconsole --name OpenGuardKids --paths $repository --hidden-import win32timezone --add-data ($repository+'/contracts:contracts') --distpath runtime/dist --workpath runtime/build --specpath runtime agent/windows/cli.py
    if ($LASTEXITCODE) { throw 'Agent packaging failed' }
    Write-Output 'Built runtime/dist/OpenGuardKids/OpenGuardKids.exe'
} finally { Pop-Location }
