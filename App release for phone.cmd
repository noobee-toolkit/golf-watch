@echo off
rem Puts GolfWatch.apk on GitHub as a release. The phone's APK Drop checks this repo every 30 minutes and installs it.
cd /d "%~dp0"
if not exist data\import mkdir data\import
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\release-apk.ps1" > data\import\release.log 2>&1
type data\import\release.log
timeout /t 5 >nul
