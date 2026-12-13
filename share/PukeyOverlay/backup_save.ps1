# 備份 PUKEY GODDESS SHOT TRICK 存檔到 save_backups\<時間>_<備註>
param([string]$Note = "manual")

$Src = Join-Path $env:USERPROFILE "AppData\LocalLow\AllianceArts\PUKEY_GODDESS_SHOT_TRICK"
$Root = Join-Path $PSScriptRoot "save_backups"
$Dest = Join-Path $Root ("{0}_{1}" -f (Get-Date -Format "yyyyMMdd_HHmmss"), $Note)

if (-not (Test-Path $Src)) { Write-Error "找不到存檔資料夾：$Src"; exit 1 }
New-Item -ItemType Directory -Force $Dest | Out-Null
Copy-Item (Join-Path $Src "*.sav") $Dest
Get-ChildItem $Dest | ForEach-Object {
    "{0}  {1}" -f (Get-FileHash $_.FullName -Algorithm SHA1).Hash.ToLower(), $_.Name
}
Write-Host "已備份到 $Dest"
