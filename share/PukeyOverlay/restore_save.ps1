# 從 save_backups 還原存檔。用法：
#   .\restore_save.ps1                 列出所有備份
#   .\restore_save.ps1 <備份資料夾名稱>  還原該備份（遊戲必須先關閉）
param([string]$Name)

$Dst = Join-Path $env:USERPROFILE "AppData\LocalLow\AllianceArts\PUKEY_GODDESS_SHOT_TRICK"
$Root = Join-Path $PSScriptRoot "save_backups"

if (-not $Name) {
    Get-ChildItem $Root -Directory | Sort-Object Name | Select-Object -ExpandProperty Name
    exit 0
}

$Src = Join-Path $Root $Name
if (-not (Test-Path (Join-Path $Src "GameData.sav"))) { Write-Error "備份不存在或不完整：$Src"; exit 1 }

if (Get-Process -Name "PUKEY_GODDESS_SHOT_TRICK*" -ErrorAction SilentlyContinue) {
    Write-Error "遊戲還在執行，請先關閉遊戲再還原（否則遊戲結束時會覆蓋回去）。"
    exit 1
}

# 還原前先把目前的存檔再備份一次，避免還原錯了救不回來
& (Join-Path $PSScriptRoot "backup_save.ps1") -Note "auto_before_restore" | Out-Null

Copy-Item (Join-Path $Src "*.sav") $Dst -Force
Get-ChildItem (Join-Path $Dst "*.sav") | ForEach-Object {
    "{0}  {1}" -f (Get-FileHash $_.FullName -Algorithm SHA1).Hash.ToLower(), $_.Name
}
Write-Host "已從 $Name 還原。下次啟動時若 Steam 跳出雲端存檔衝突，請選「本機」的檔案。"
