@echo off
rem Saves the current code to GitHub. Writes what happened to data\import\push.log.
cd /d "%~dp0"
if not exist data\import mkdir data\import
call :save > data\import\push.log 2>&1
type data\import\push.log
findstr /c:"SAVED-OK" data\import\push.log >nul && (echo. & echo Saved to GitHub. & timeout /t 5 >nul & exit /b 0)
echo. & echo Not saved. Tell Claude. & pause & exit /b 1

:save
git config --unset-all credential.helper
set GH=-c credential.helper= -c "credential.helper=!gh auth git-credential" -c http.postBuffer=524288000 -c http.version=HTTP/1.1
git add -A
git commit -q -m "Update" 2>nul
echo --- credential check
echo protocol=https^

host=github.com^
| gh auth git-credential get | findstr /b "username"
git %GH% push origin main && (echo SAVED-OK & exit /b 0)
echo --- retry with trace
set GIT_TRACE=1
set GIT_CURL_VERBOSE=1
git %GH% push origin main 2>&1 | findstr /i "401 www-authenticate x-github error fatal < HTTP"
exit /b 0
