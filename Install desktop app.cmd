@echo off
rem Adds Golf Watch to the desktop and the Start menu as its own app window.
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$sh = New-Object -ComObject WScript.Shell;" ^
  "foreach ($dir in @([Environment]::GetFolderPath('Desktop'), (Join-Path ([Environment]::GetFolderPath('Programs')) ''))) {" ^
  "  $l = $sh.CreateShortcut((Join-Path $dir 'Golf Watch.lnk'));" ^
  "  $l.TargetPath = \"$env:WINDIR\System32\wscript.exe\";" ^
  "  $l.Arguments = '\"' + (Resolve-Path 'desktop\GolfWatch.vbs') + '\"';" ^
  "  $l.WorkingDirectory = (Get-Location).Path;" ^
  "  $l.IconLocation = (Resolve-Path 'desktop\golfwatch.ico').Path + ',0';" ^
  "  $l.Description = 'Golf Watch';" ^
  "  $l.Save() }"
echo.
echo Golf Watch is on your desktop and in the Start menu. Open it from there.
timeout /t 5 >nul
