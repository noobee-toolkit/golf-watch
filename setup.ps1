# Golf Watch setup for Windows. Run by "Set up Golf Watch.cmd". Safe to run again.
# It only stops where you're needed: Windows install prompts, the API key, and browser sign-ins.
$ErrorActionPreference = 'Continue'
Set-Location $PSScriptRoot
$Host.UI.RawUI.WindowTitle = 'Golf Watch setup'
function Step($t) { Write-Host "`n== $t" -ForegroundColor Green }
function Note($t) { Write-Host "   $t" -ForegroundColor Gray }
function Have($c) { [bool](Get-Command $c -ErrorAction SilentlyContinue) }
function RefreshPath { $env:Path = [Environment]::GetEnvironmentVariable('Path','Machine') + ';' + [Environment]::GetEnvironmentVariable('Path','User') }
function Install($id, $name) {
  Note "Installing $name (Windows may ask you to allow it)..."
  winget install --id $id -e --silent --accept-source-agreements --accept-package-agreements | Out-Host
  RefreshPath
}
function Ask($q, $default = 'y') {
  $a = Read-Host "$q [$(if ($default -eq 'y') {'Y/n'} else {'y/N'})]"
  if (-not $a) { $a = $default }
  return $a.ToLower().StartsWith('y')
}
if (-not (Have winget)) { Write-Host 'winget (App Installer) is missing. Install "App Installer" from the Microsoft Store, then run this again.' -ForegroundColor Red; Read-Host 'Press Enter to close'; exit 1 }

Step '1/7  Python'
$py = $null
if (Have py) { $py = 'py' } elseif (Have python) { $py = 'python' } else { Install 'Python.Python.3.12' 'Python 3.12'; if (Have py) { $py = 'py' } else { $py = 'python' } }
if (-not (Test-Path .venv\Scripts\python.exe)) { & $py -3 -m venv .venv 2>$null; if (-not $?) { & $py -m venv .venv } }
$PY = (Resolve-Path .venv\Scripts\python.exe).Path
& $PY -m pip install --quiet --upgrade pip
& $PY -m pip install --quiet -r requirements.txt
Note 'Python packages ready.'

Step '2/7  Free local AI (Ollama + Qwen 2.5 7B, about 4.7 GB download)'
$ollama = 'ollama'
if (-not (Have ollama)) {
  Install 'Ollama.Ollama' 'Ollama'
  $alt = Join-Path $env:LOCALAPPDATA 'Programs\Ollama\ollama.exe'
  if (-not (Have ollama) -and (Test-Path $alt)) { $ollama = $alt }
}
Start-Sleep -Seconds 3
& $ollama pull qwen2.5:7b-instruct
if (Have nvidia-smi) { Note 'NVIDIA graphics card found: the model will run on it.' } else { Note 'No NVIDIA card found: the model will run on the processor (slower, still free).' }

Step '3/7  YouTube API key'
$envText = if (Test-Path .env) { Get-Content .env -Raw } else { Get-Content .env.example -Raw }
if ($envText -notmatch 'YOUTUBE_API_KEY=\S+') {
  Note 'Opening the Google Cloud page with your key "golf-watch-fetcher". Click "Show key", copy it, then paste it here.'
  Start-Process 'https://console.cloud.google.com/apis/credentials?project=golf-watch'
  $sec = Read-Host 'Paste the key and press Enter (it stays hidden)' -AsSecureString
  $key = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec)).Trim()
  $envText = $envText -replace 'YOUTUBE_API_KEY=.*', "YOUTUBE_API_KEY=$key"
}
# personal build: transcripts through yt-dlp so results can be read (change to off in .env to stop)
$envText = $envText -replace 'GW_TRANSCRIPTS=.*', 'GW_TRANSCRIPTS=ytdlp'
Set-Content -Path .env -Value $envText -NoNewline -Encoding UTF8
Note 'Saved to .env (kept out of git).'

Step '4/7  Loading your golf library (a few minutes)'
& $PY -m gw init
& $PY -m gw seed
if (Test-Path 'research\golfwatch_research_2026-12-19.json') { & $PY -m gw import-research 'research\golfwatch_research_2026-12-19.json' }
& $PY -m gw resolve-channels
& $PY -m gw details
& $PY -m gw all
& $PY -m gw fetch
Note 'Library loaded.'

Step '5/7  Start Golf Watch'
$start = Join-Path $PSScriptRoot 'Start Golf Watch.cmd'
if (Ask 'Start Golf Watch automatically when Windows starts?') {
  $lnk = Join-Path ([Environment]::GetFolderPath('Startup')) 'Golf Watch.lnk'
  $sh = New-Object -ComObject WScript.Shell; $s = $sh.CreateShortcut($lnk)
  $s.TargetPath = $start; $s.WorkingDirectory = $PSScriptRoot; $s.WindowStyle = 7; $s.Save()
  Note 'Added to Windows startup.'
}
Note 'If Windows Firewall asks about Python, tick "Private networks" and allow it, so your phone and TV can reach it at home.'
Start-Process $start
Note 'Reading results for your latest 20 matches in the background (this takes a while the first time).'
Start-Process -WindowStyle Minimized $PY -ArgumentList '-m','gw','extract','20' -WorkingDirectory $PSScriptRoot

Step '6/7  Tailscale (watch on your phone away from home)'
if (Ask 'Install Tailscale? You sign in once in your browser.') {
  if (-not (Have tailscale)) { Install 'Tailscale.Tailscale' 'Tailscale' }
  Note 'A browser page will open: sign in (Google is fine). Then install Tailscale on your phone and sign in with the same account.'
  & tailscale up
  $ts = (& tailscale status --json 2>$null | ConvertFrom-Json).Self.DNSName
  if ($ts) { Note "Away from home, open: http://$($ts.TrimEnd('.')):8765" }
}

Step '7/7  GitHub (private backup of the code)'
if (Ask 'Put the code in a private GitHub repository?') {
  if (-not (Have git)) { Install 'Git.Git' 'Git' }
  if (-not (Have gh)) { Install 'GitHub.cli' 'GitHub CLI' }
  & gh auth status 2>$null | Out-Null
  if (-not $?) { Note 'A browser page opens: sign in to GitHub (as noobee-toolkit) and enter the code shown here.'; & gh auth login --hostname github.com --git-protocol https --web }
  git config --global --add safe.directory ($PSScriptRoot -replace '\\','/') 2>$null
  & gh repo create golf-watch --private --source . --remote origin --push --description 'Golf Watch: my golf YouTubers without the rest of YouTube (personal)'
  if (-not $?) { & git push -u origin main }
}

$ip = (Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue | Where-Object { $_.IPAddress -notlike '127.*' -and $_.IPAddress -notlike '169.*' -and $_.PrefixOrigin -ne 'WellKnown' } | Select-Object -First 1).IPAddress
Write-Host "`nAll set." -ForegroundColor Green
Write-Host "  This PC:            http://localhost:8765"
if ($ip) { Write-Host "  Phone on home Wi-Fi: http://${ip}:8765   (then 'Add to Home screen')"; Write-Host "  TV browser:         http://${ip}:8765/?tv=1" }
Read-Host "`nPress Enter to close this window"
