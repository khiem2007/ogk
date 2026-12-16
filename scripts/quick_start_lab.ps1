param([string]$PythonExe)
$ErrorActionPreference = 'Stop'
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
if (-not ([Security.Principal.WindowsPrincipal]$identity).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) { throw 'Run in a Parent Administrator terminal on the Windows lab machine.' }
$repository = Split-Path -Parent $PSScriptRoot
$lab = Join-Path $env:ProgramData 'OpenGuardKidsProjectLab'
Push-Location -LiteralPath $repository
$savedMode = $env:VITE_API_MODE
$savedLab = $env:OGK_LAB_DIR
$savedSettings = @{}
try {
    if (-not $PythonExe) {
        $PythonExe = Join-Path $repository 'runtime\lab-venv\Scripts\python.exe'
        if (-not (Test-Path -LiteralPath $PythonExe)) {
            & py -3.13 -m venv (Join-Path $repository 'runtime\lab-venv')
            if ($LASTEXITCODE) { throw 'CPython 3.13 x64 with pip is required.' }
        }
    }
    $PythonExe = (Resolve-Path -LiteralPath $PythonExe).Path
    & $PythonExe -c "import platform,struct,sys; assert platform.python_implementation()=='CPython' and struct.calcsize('P')*8==64 and sys.version_info[:2]==(3,13)"
    if ($LASTEXITCODE) { throw 'Use CPython 3.13 x64; the existing environment was not replaced.' }
    & $PythonExe -m pip install -r server/requirements.txt
    if ($LASTEXITCODE) { throw 'Backend dependency installation failed.' }
    Push-Location -LiteralPath (Join-Path $repository 'dashboard')
    try {
        & npm.cmd ci
        if ($LASTEXITCODE) { throw 'Dashboard dependency installation failed.' }
        $env:VITE_API_MODE = 'api'
        & npm.cmd run build
        if ($LASTEXITCODE) { throw 'Dashboard build failed.' }
    } finally { Pop-Location }
    if (-not (Test-Path -LiteralPath $lab)) {
        New-Item -ItemType Directory -Path $lab | Out-Null
        & icacls.exe $lab /inheritance:r /grant:r '*S-1-5-18:(OI)(CI)F' '*S-1-5-32-544:(OI)(CI)F' | Out-Null
        if ($LASTEXITCODE) { throw 'Cannot protect lab files with the required ACL.' }
        $env:OGK_LAB_DIR = $lab
        & $PythonExe (Join-Path $PSScriptRoot 'init_project_lab.py')
        if ($LASTEXITCODE) { throw 'Lab initialization failed. Existing files are retained for diagnosis.' }
    }
    foreach ($name in @('server.env.json', 'server.pem', 'server-key.pem', 'accounts.json', 'network.json')) {
        if (-not (Test-Path -LiteralPath (Join-Path $lab $name))) { throw "Incomplete existing lab: $name is missing. No files were replaced." }
    }
    $settings = Get-Content -LiteralPath (Join-Path $lab 'server.env.json') -Raw -Encoding UTF8 | ConvertFrom-Json
    foreach ($setting in $settings.PSObject.Properties) {
        if ($setting.Name -notlike 'OGK_*') { throw 'Unexpected lab setting name.' }
        $savedSettings[$setting.Name] = [Environment]::GetEnvironmentVariable($setting.Name, 'Process')
        [Environment]::SetEnvironmentVariable($setting.Name, [string]$setting.Value, 'Process')
    }
    & $PythonExe -m alembic -c server/alembic.ini upgrade head
    if ($LASTEXITCODE) { throw 'Database migration failed.' }
    Write-Output "Dashboard: https://127.0.0.1:8443 ; accounts: $lab\accounts.json"
    Write-Output 'Trust the lab CA in the test browser before opening HTTPS (see DEPLOYMENT.md). Press Ctrl+C to stop the server.'
    & $PythonExe -m uvicorn server.app.main:app --host 127.0.0.1 --port 8443 --workers 1 --no-access-log --ssl-certfile "$lab\server.pem" --ssl-keyfile "$lab\server-key.pem"
    if ($LASTEXITCODE) { throw 'Lab server exited with an error.' }
} finally {
    foreach ($name in $savedSettings.Keys) { [Environment]::SetEnvironmentVariable($name, $savedSettings[$name], 'Process') }
    $env:VITE_API_MODE = $savedMode
    $env:OGK_LAB_DIR = $savedLab
    Pop-Location
}
