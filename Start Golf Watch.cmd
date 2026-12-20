@echo off
cd /d "%~dp0"
start "Golf Watch server" /min .venv\Scripts\python.exe -m gw serve
start "Golf Watch worker" /min .venv\Scripts\python.exe -m gw worker
timeout /t 4 >nul
if exist desktop\GolfWatch.vbs (wscript "desktop\GolfWatch.vbs") else (start "" http://localhost:8765)
