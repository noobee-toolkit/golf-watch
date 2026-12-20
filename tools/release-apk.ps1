# Publishes GolfWatch.apk as a GitHub release; the phone's APK Drop checks this repo every 30 minutes.
Set-Location (Split-Path $PSScriptRoot)
$bt = Get-ChildItem (Join-Path $env:LOCALAPPDATA 'Android\Sdk\build-tools') -Directory | Sort-Object { [version]($_.Name -replace '[^0-9.].*$','') } -Descending | Select-Object -First 1
$o = (& (Join-Path $bt.FullName 'aapt2.exe') dump badging 'GolfWatch.apk' 2>$null) -join ' '
if ($o -notmatch "versionName='([^']+)'") { 'Could not read the version of GolfWatch.apk'; 'RELEASE-FAILED'; exit 1 }
$ver = $Matches[1]; "Version $ver"
& gh release view "v$ver" --repo noobee-toolkit/golf-watch *> $null
if ($LASTEXITCODE -eq 0) { & gh release upload "v$ver" GolfWatch.apk --clobber --repo noobee-toolkit/golf-watch }
else { & gh release create "v$ver" GolfWatch.apk --repo noobee-toolkit/golf-watch --title "Golf Watch $ver" --notes "Phone and Android TV app. Works with no PC." }
if ($LASTEXITCODE -ne 0) { 'RELEASE-FAILED'; exit 1 }
"RELEASE-OK v$ver"
