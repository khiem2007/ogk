@echo off
setlocal
cd /d "%~dp0dashboard"
where npm.cmd >nul 2>nul
if errorlevel 1 (
  echo Install Node.js and npm first.
  exit /b 1
)
if not exist node_modules (
  call npm.cmd ci
  if errorlevel 1 exit /b 1
)
set VITE_API_MODE=demo
echo Open the localhost address below. Press Ctrl+C to stop.
call npm.cmd run dev -- --host 127.0.0.1
