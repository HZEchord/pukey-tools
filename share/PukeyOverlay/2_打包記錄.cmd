@echo off
chcp 65001 >nul
powershell -NoProfile -ExecutionPolicy Bypass -Command "$src = Join-Path $env:LOCALAPPDATA 'PukeyOverlay'; $files = @(Get-ChildItem (Join-Path $src 'logs') -Filter 'duel_*.log' -ErrorAction SilentlyContinue) + @(Get-Item (Join-Path $src 'overlay_error.log') -ErrorAction SilentlyContinue); if (-not $files) { Write-Host '找不到記錄檔。請先在小視窗勾選「對局記錄」並玩幾回合。'; exit 1 }; $out = Join-Path '%~dp0' ('Pukey記錄_' + (Get-Date -Format 'yyyyMMdd_HHmm') + '.zip'); Compress-Archive -Path $files.FullName -DestinationPath $out -Force; Write-Host ('已建立 ' + $out); explorer.exe /select,$out"
pause
