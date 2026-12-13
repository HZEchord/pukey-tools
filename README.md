# pukey-tools

給單機遊戲 PUKEY GODDESS SHOT TRICK 用的唯讀輔助小視窗（顯示三杯酒內容、手牌、出牌建議）。
只讀取遊戲記憶體，不修改遊戲檔案、記憶體或存檔，不連網。個人自用，不含任何遊戲資產。

## 使用

雙擊專案根目錄的 **`PukeyOverlay.exe`**（Rust 版，約 360 KB，單一檔案）。
不用設定路徑：它會自動找到執行中的遊戲，1～2 秒內連上；遊戲還沒開就等著。
設定與對局記錄放在 `%LOCALAPPDATA%\PukeyOverlay`。

給朋友的版本在 `share/PukeyOverlay.zip`（exe＋使用說明＋存檔備份＋一鍵打包記錄）。

## 分析工具（Python，需要 Python 3.13）

| 想做什麼 | 怎麼做 |
|---|---|
| 統計收到的對局記錄 | 把記錄丟進 `stats/inbox`，雙擊 `stats/統計.cmd`，看 `stats/report.txt` |
| 逐回合核對一份記錄 | `py -3 -X utf8 scripts/log_check.py <記錄檔>` |
| 用真實規則模擬對決、比較打法 | `py -3 -X utf8 scripts/strategy2.py 800` |
| 起手牌組搜尋（舊假設） | `py -3 -X utf8 scripts/strategy.py 150` |
| 建議程式壓力測試 | `py -3 -X utf8 scripts/sim.py` |
| 確認 Rust 與 Python 的建議一致 | `py -3 -X utf8 scripts/rs_compare.py 3000` |
| 讀遊戲目前狀態（文字） | `PukeyOverlay.exe --dump | more` 或 `py -3 -X utf8 scripts/board.py` |
| 研究遊戲規則（反組譯、讀資產、讀腳本） | `scripts/disasm.py`、`xrefs.py`、`bpxref.py`、`dump_*.py`、`re_*.py`、`kismet.py`、`uasset_*.py` |

所有實測結果、規則與假設都記在 `NOTES.md`。
`scripts/advisor.py`、`board.py`、`ue.py`、`mem.py` 是分析工具共用的 Python 版讀取與建議邏輯（Rust 版以它們為對照基準）。

## 重新建置小視窗

需要 Rust（stable，msvc）與 Visual Studio Build Tools。先關掉執行中的小視窗，再執行：

```
pwsh -File build.ps1
```

原始碼在 `rust/src`：`mem.rs` 讀記憶體、`ue.rs` 解讀引擎物件、`board.rs` 讀對決狀態、`advisor.rs` 出牌建議、
`view.rs` 畫面內容、`ui.rs` 視窗、`audio.rs` 背景靜音、`duellog.rs` 對局記錄。
改了 `advisor.rs` 或 `scripts/advisor.py` 之後，用 `rs_compare.py` 確認兩邊仍一致。

## 其他

- `backup_save.ps1`、`restore_save.ps1`：備份／還原遊戲存檔
- `legacy/`：封存的舊 Python 版小視窗，不再維護
- `extracted/`、`data/`：解包與分析輸出（版權內容與本機資料，不進版控）
