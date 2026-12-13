"""Read-only: wait until a duel is on the board, then dump which Blueprint scripts drive Fam's glass
choice (who references BCS_BartenderSelectGlassAlgorithmDataAsset::*, and the call sequences of the
MainGameState abilities) plus the world positions the game uses to find the center glass.
Output: data/fam_select_analysis.txt"""
import re, struct, sys, time
from pathlib import Path
from board import Board

out_path = Path(__file__).resolve().parent.parent / "data" / "fam_select_analysis.txt"
b = Board()
end = time.time() + float(sys.argv[1] if len(sys.argv) > 1 else 480) * 60
while time.time() < end:
    try:
        s = b.snapshot(rescan_interval=2.0)
        if len(s["glasses"]) == 3 and not any(g["selected"] for g in s["glasses"]) and not any(g.get("opened") for g in s["glasses"]):
            break
    except Exception:
        pass
    time.sleep(1.0)
else:
    sys.exit("no duel seen")
time.sleep(1.5)
import bpxref as B
u, p = B.u, B.p
L = []
# 1) positions: glass root world X minus handler root world X must be < 1e-4 for the "center" glass
def wpos(o):
    rc = p.u64(o + 0x1b8)
    raw = p.read(rc + 0x210, 24) if p.valid_ptr(rc) else None
    return struct.unpack("<3d", raw) if raw else None
s = b.snapshot(rescan_interval=0)
for g in s["glasses"]:
    L.append(f"glass {g['name']} {g['alcohol']} rel={g['loc']} world={wpos(g['addr'])} outer={B.owner(g['addr'])}")
hc = u.find_class("BCS_GlassPlacementHandler")
for o in u.object_ptrs():
    try:
        if p.u32(o + 8) & 0x30:
            continue
        c = p.u64(o + 0x10)
        while p.valid_ptr(c):
            if c == hc:
                n = p.u32(o + 0x318); arr = p.u64(o + 0x310)
                L.append(f"handler {u.obj_name(o)} world={wpos(o)} glasses={n}")
                for i in range(min(n, 6)):
                    g = p.u64(arr + 8 * i)
                    L.append(f"   [{i}] {hex(g)} world={wpos(g)}")
                break
            c = p.u64(c + 0x40)
    except Exception:
        pass
# 2) blueprint bytecode
funcs = B.all_functions()
byaddr = {f: f"{B.owner(f)}::{u.obj_name(f)}" for f in funcs}
targets = {f: n for f, n in byaddr.items() if "BartenderSelectGlassAlgorithm" in n}
pat = re.compile(r"MainGameState|Bartender|BT0000|Drinker|GlassPlacement|GlassSelection|MainGameDirector")
L.append(f"\n{len(funcs)} functions, {len(targets)} algorithm functions")
for f in sorted(funcs, key=lambda f: byaddr[f]):
    sc = B.script(f)
    if not sc:
        continue
    hit = [n.split("::")[1] for t, n in targets.items() if struct.pack("<Q", t) in sc]
    if not hit and not pat.search(byaddr[f]):
        continue
    seq = []
    for i in range(len(sc) - 7):
        v = struct.unpack_from("<Q", sc, i)[0]
        if v in byaddr and v != f and (not seq or seq[-1] != byaddr[v]):
            seq.append(byaddr[v])
    L.append(f"\n## {byaddr[f]} ({len(sc)} bytes){'  <<< USES ALGORITHM: ' + ','.join(hit) if hit else ''}")
    L.append("   " + " > ".join(seq))
out_path.write_text("\n".join(L), encoding="utf-8")
print("written", out_path, len(L))
