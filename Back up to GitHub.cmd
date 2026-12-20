@echo off
rem Saves the current code to the private GitHub repository.
cd /d "%~dp0"
git add -A
git commit -m "%*" 2>nul || git commit -m "Update"
git push
echo.
echo Saved to GitHub.
timeout /t 5 >nul
