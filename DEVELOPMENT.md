# 開發與分析說明

小視窗的使用方式見 [README](README.md)。

## 分析工具（Python 3.13）

| 想做什麼 | 怎麼做 |
|---|---|
| 統計收到的對局記錄 | 把記錄丟進 `stats/inbox`，雙擊 `stats/統計.cmd`，看 `stats/report.txt` |
| 逐回合核對一份記錄 | `py -3 -X utf8 scripts/log_check.py <記錄檔>` |
| 用真實規則模擬對決、比較打法 | `py -3 -X utf8 scripts/strategy2.py 800` |
| 起手牌組搜尋（舊假設） | `py -3 -X utf8 scripts/strategy.py 150` |
| 建議程式壓力測試 | `py -3 -X utf8 scripts/sim.py` |
| 確認 Rust 與 Python 的建議一致 | `py -3 -X utf8 scripts/rs_compare.py 3000` |
| 讀遊戲目前狀態（文字） | `PukeyOverlay.exe --dump \| more` 或 `py -3 -X utf8 scripts/board.py` |
| 研究遊戲規則 | `scripts/disasm.py`、`xrefs.py`、`bpxref.py`、`dump_*.py`、`re_*.py`、`kismet.py`、`uasset_*.py` |

所有實測結果、規則與假設都記在 `NOTES.md`。
`scripts/advisor.py`、`board.py`、`ue.py`、`mem.py` 是分析工具共用的 Python 版讀取與建議邏輯，Rust 版以它們為對照基準。

## 重新建置

需要 Rust（stable，msvc）與 Visual Studio Build Tools。先關掉執行中的小視窗，再執行：

```
pwsh -File build.ps1
```

原始碼在 `rust/src`：`mem.rs` 讀記憶體、`ue.rs` 解讀引擎物件、`board.rs` 讀對決狀態、`advisor.rs` 出牌建議、
`view.rs` 畫面內容、`ui.rs` 視窗、`audio.rs` 背景靜音、`duellog.rs` 對局記錄。
改了 `advisor.rs` 或 `scripts/advisor.py` 之後，用 `rs_compare.py` 確認兩邊仍一致。

## 目錄

- `rust/`：小視窗原始碼
- `scripts/`、`stats/`：分析與統計工具
- `share/PukeyOverlay/`：給使用者的說明與輔助腳本
- `backup_save.ps1`、`restore_save.ps1`：備份／還原遊戲存檔
- `legacy/`：封存的舊 Python 版小視窗，不再維護
- `extracted/`、`data/`：解包與分析輸出（版權內容與本機資料，不進版控）
