# 重新建置小視窗：編譯 rust\，把成品複製到專案根目錄與分享包。
# 用法：先關掉正在執行的 PukeyOverlay，再執行  pwsh -File build.ps1
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$env:Path += ";$env:USERPROFILE\.cargo\bin"
Push-Location "$root\rust"
try { cargo build --release; if ($LASTEXITCODE) { throw "cargo build failed" } } finally { Pop-Location }
Copy-Item "$root\rust\target\release\PukeyOverlay.exe" "$root\PukeyOverlay.exe" -Force
Copy-Item "$root\rust\target\release\PukeyOverlay.exe" "$root\share\PukeyOverlay\PukeyOverlay.exe" -Force
"{0:N0} KB  {1}" -f ((Get-Item "$root\PukeyOverlay.exe").Length / 1KB), "$root\PukeyOverlay.exe"
