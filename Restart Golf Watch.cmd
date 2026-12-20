@echo off
rem Stops the running Golf Watch server and worker, then starts them again with the latest code.
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | Where-Object { $_.CommandLine -match ' -m gw (serve|worker)' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue };" ^
  "Get-NetTCPConnection -LocalPort 8765 -State Listen -ErrorAction SilentlyContinue | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue };" ^
  "Start-Sleep -Seconds 1;" ^
  "if (Get-NetTCPConnection -LocalPort 8765 -State Listen -ErrorAction SilentlyContinue) { exit 5 }"
if errorlevel 5 (
  echo The old Golf Watch was started as administrator. Approve the Windows prompt to restart it.
  powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
  exit /b
)
start "Golf Watch server" /min .venv\Scripts\python.exe -m gw serve
start "Golf Watch worker" /min .venv\Scripts\python.exe -m gw worker
timeout /t 5 >nul
if exist desktop\GolfWatch.vbs (wscript "desktop\GolfWatch.vbs") else (start "" http://localhost:8765)
