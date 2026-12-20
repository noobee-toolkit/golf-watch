@echo off
rem Lets your phone and TV reach Golf Watch (port 8765) over Wi-Fi and Tailscale. Needs administrator approval once.
net session >nul 2>&1
if errorlevel 1 (
  powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
  exit /b
)
netsh advfirewall firewall delete rule name="Golf Watch" >nul 2>&1
netsh advfirewall firewall add rule name="Golf Watch" dir=in action=allow protocol=TCP localport=8765 profile=private,public,domain
echo.
echo Done. Your phone can now reach Golf Watch.
timeout /t 5 >nul
