"""Collect every duel log (stats/inbox, your own overlay logs, the old watch.log) into one report."""
import contextlib, io, os, sys, time
from pathlib import Path
root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(root / "scripts"))
import log_stats
src = [root / "stats" / "inbox", Path(os.environ.get("LOCALAPPDATA", "")) / "PukeyOverlay" / "logs", root / "data" / "watch.log"]
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    print("Pukey 對局統計  ", time.strftime("%Y-%m-%d %H:%M"))
    print("資料來源：stats\\inbox（收到的記錄）、自己的對局記錄、舊的 watch.log\n")
    log_stats.main([str(p) for p in src])
out = root / "stats" / "report.txt"
out.write_text(buf.getvalue(), encoding="utf-8-sig")
print(buf.getvalue())
print("已寫入", out)
