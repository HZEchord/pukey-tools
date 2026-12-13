# pukey-tools

給單機遊戲 PUKEY GODDESS SHOT TRICK 用的唯讀輔助小視窗（顯示三杯酒內容、手牌、出牌建議）。
只讀取遊戲記憶體，不修改遊戲檔案、記憶體或存檔，不連網。個人自用，不含任何遊戲資產。

## 內容
- `scripts/overlay.py`：小視窗主程式（`board.py` 讀遊戲狀態、`advisor.py` 出牌建議、`audio.py` 背景靜音、`duellog.py` 自願對局記錄）
- `scripts/sim.py`：建議程式的壓力測試與對決模擬
- `scripts/log_stats.py`、`stats/統計.cmd`：對局記錄統計（把收到的記錄放進 `stats/inbox`）
- `scripts/dump_*.py`、`disasm.py`、`xrefs.py`、`bpxref.py`：研究遊戲規則用的唯讀分析腳本
- `NOTES.md`：所有實測結果、規則與假設
- `share/PukeyOverlay/`：給朋友的說明與存檔備份腳本（exe 需自行打包）

## 打包
```
py -3 -m PyInstaller --noconfirm --onefile --noconsole --name PukeyOverlay --distpath dist --workpath build --specpath build --paths scripts scripts/overlay.py
```
需要 Python 3.13 與 PyInstaller；`disasm.py` 另需 capstone（裝在 `tools/pylibs`）。
