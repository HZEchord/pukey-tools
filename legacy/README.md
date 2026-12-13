# legacy：舊的 Python 版小視窗（已封存，不再維護）

2026-12-13 起小視窗改用 Rust 重寫（`rust/`，成品是專案根目錄的 `PukeyOverlay.exe`）。
這裡保留舊版原始碼只供對照：

- `python-overlay/overlay.py`、`audio.py`、`duellog.py`：舊的 tkinter 小視窗、背景靜音、對局記錄
- `python-overlay/watch_log.py`：早期的背景記錄程式（已由小視窗的「對局記錄」取代）
- `python-overlay/run_overlay.cmd`、`launch_muted.ps1`：舊的啟動方式
- `dist/`、`build/`：舊的 PyInstaller 產物（不進版控）

舊版要執行需要把 `scripts/` 加進 PYTHONPATH（它使用 `scripts/` 裡的 board.py、advisor.py 等，那些仍是分析工具在用的現役程式）。
