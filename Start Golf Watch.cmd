@echo off
cd /d "%~dp0"
start "Golf Watch server" /min .venv\Scripts\python.exe -m gw serve
start "Golf Watch worker" /min .venv\Scripts\python.exe -m gw worker
timeout /t 4 >nul
start "" http://localhost:8765
