"""Check the Rust advisor against the Python one on random positions.
Usage: py -3 -X utf8 scripts/rs_compare.py [cases] [seed]"""
import random, subprocess, sys
from pathlib import Path
import advisor as A
import sim

EXE = Path(__file__).resolve().parent.parent / "rust" / "target" / "release" / "PukeyOverlay.exe"


def case(rng):
    g = [rng.choice([1, 1, 5, 5, 5, -3, 9, 2, 10, 15, 3, 25, 45]) for _ in range(rng.choice([3, 3, 3, 3, 2, 1]))]
    pm = rng.randint(6, 60); pc = rng.randint(0, pm)
    fm = rng.randint(6, 260); fc = rng.randint(0, fm)
    rules = rng.sample([1, 2, 9, 13, 14, 19, 12], rng.choice([0, 0, 1, 1, 2]))
    hand = []
    for _ in range(rng.randint(0, 6)):
        cid = rng.choice([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 2, 3, 4, 5, 8, 9, 101, 103, 201, 204])
        c = sim.card(cid, rng.randint(1, 4)) if cid < 100 else {"id": cid, "owned": 1, "rank": 1, "reqs": [], "req_mode": 0, "sealed": False}
        c["sealed"] = rng.random() < 0.08
        hand.append(c)
    return g, pc, pm, fc, fm, rules, hand


def py_out(g, pc, pm, fc, fm, rules, hand):
    L = ["# " + A.margin_text({"current": pc, "max": pm}, {"current": fc, "max": fm}, rules)]
    for p in A.suggest(g, hand, {"current": pc, "max": pm}, {"current": fc, "max": fm}, top=3, rules=rules):
        L.append(f"{p['score']:.6f} {p['win']:.6f} {p['steady']:.6f} {'S' if p.get('kind') == 'steady' else '-'} {A.describe(p)}")
    return "\n".join(L)


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 2000
    rng = random.Random(int(sys.argv[2]) if len(sys.argv) > 2 else 1)
    cases = [case(rng) for _ in range(n)]
    enc = lambda c: f"{c['id']}:{c['owned']}:{c['req_mode']}:{int(c['sealed'])}:{'/'.join(map(str, c['reqs']))}"
    text = "".join(f"{','.join(map(str, g))};{pc},{pm},{fc},{fm};{','.join(map(str, r))};{'|'.join(enc(c) for c in h)}\n"
                   for g, pc, pm, fc, fm, r, h in cases)
    res = subprocess.run([str(EXE), "--advise-test"], input=text.encode(), capture_output=True)
    rs = [b.strip("\n") for b in res.stdout.decode("utf-8").replace("\r\n", "\n").split("==\n")]
    bad = 0
    for i, c in enumerate(cases):
        want = py_out(*c)
        if i >= len(rs) or rs[i] != want:
            bad += 1
            if bad <= 3:
                print("MISMATCH case", i, text.splitlines()[i]); print(" python:\n" + want); print(" rust:\n" + (rs[i] if i < len(rs) else "<none>"))
    print(f"{n} 個局面，不一致 {bad} 個")
