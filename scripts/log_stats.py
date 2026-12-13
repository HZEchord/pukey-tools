"""Statistics from duel logs (the overlay's opt-in logs, or the older data/watch.log).
Usage: py -3 -X utf8 scripts/log_stats.py <log file or folder> [more...]
Every table has two columns: 全部 (all files) and 僅新格式 (only the overlay's "format 2" logs,
which record whether a Fam trick was active and whether the bell worked)."""
import collections, hashlib, re, sys
from pathlib import Path

ROW = re.compile(r"^(\d\d:\d\d:\d\d) T(\d+) P\d+ 你(-?\d+)/(\d+) 法(-?\d+)/(\d+) \[([^\]]*)\] 手牌\[([^\]]*)\](?:.*?生效\[([^\]]*)\])?(?: 能力\[([^\]]*)\])?")
CUP = re.compile(r"^(.*?)(-?\d+)(\*?)([okf]*)(?:x([\d.]+))?$")
WANT = {0: 5, 1: 45, 2: 45, 3: 5}


def load(paths):
    """-> list of files, each {name, new, rows}; identical files are read once."""
    seen, files = set(), []
    for p in map(Path, paths):
        if not p.exists():
            continue
        for f in (sorted(x for x in p.rglob("*") if x.suffix.lower() in (".log", ".txt")) if p.is_dir() else [p]):
            text = f.read_text(encoding="utf-8", errors="replace")
            h = hashlib.sha1(text.encode("utf-8", "replace")).hexdigest()
            if h in seen:
                continue
            seen.add(h)
            rows = []
            for line in text.splitlines():
                m = ROW.match(line)
                if not m:
                    continue
                cups, mults = [], []
                for x in filter(None, (c.strip() for c in m.group(7).split("|"))):
                    c = CUP.match(x)
                    if c:
                        cups.append((c.group(1), int(c.group(2)), bool(c.group(3))))
                        mults.append(float(c.group(5) or 1))
                rows.append(dict(turn=int(m.group(2)), you=int(m.group(3)), fam=int(m.group(5)), cups=cups, mults=mults,
                                 hand=m.group(8), active=(m.group(9) or "").strip(), abil=m.group(10) or ""))
            if rows:
                files.append(dict(name=f.name, new=bool(re.search(r"^--- start .* format \d+ ---", text, re.M)), rows=rows))
    return files


def compute(files):
    S = dict(files=len(files), lines=0, duels=0, turns=0, deals=collections.Counter(), strong=collections.Counter(),
             values=collections.Counter(), pick=collections.Counter(), pos=collections.Counter(),
             bell=collections.Counter(), coin=collections.Counter(), rules=collections.Counter())
    for f in files:
        R = f["rows"]
        S["lines"] += len(R)
        S["duels"] += 1 + sum(1 for a, b in zip(R, R[1:]) if b["turn"] < a["turn"])
        S["turns"] += 1 + sum(1 for a, b in zip(R, R[1:]) if b["turn"] != a["turn"])
        pending = False
        for a, b in zip(R, R[1:]):
            if b["active"] and b["active"] != a["active"]:
                for x in re.findall(r"\d+", b["active"]):
                    S["rules"][int(x)] += 1
            ca, cb = a["cups"], b["cups"]
            if len(ca) != 3 or len(cb) != 3 or a["turn"] != b["turn"]:
                continue
            sa, sb = [s for *_, s in ca], [s for *_, s in cb]
            if sum(sa) == 0 and sum(sb) == 1 and not a["active"]:
                d = tuple(sorted(round(v / m) for (_, v, _), m in zip(ca, a["mults"])))  # before 惡魔的祝福
                S["deals"][d] += 1
                S["strong"][sum(1 for v in d if v == 5)] += 1   # 5 = strong slot; 1 / water / 9 come from weak slots
                S["values"].update(d)
            if sum(sa) == 0 and sum(sb) == 0:                    # 天堂地獄: exactly one glass became water / spiritus
                ch = [j for j in range(3) if ca[j][0] != cb[j][0]]
                if len(ch) == 1 and cb[ch[0]][0] in ("水", "地獄生命之水") and all(ca[k] == cb[k] for k in range(3) if k != ch[0]):
                    S["coin"][cb[ch[0]][0]] += 1
            if sum(sa) == 1 and sum(sb) == 2:
                pi = sa.index(True); fi = [i for i in range(3) if sb[i] and i != pi][0]; oi = 3 - pi - fi
                S["pos"][("左", "中", "右")[fi]] += 1
                if ca[fi][1] != ca[oi][1]:
                    S["pick"]["較濃" if ca[fi][1] > ca[oi][1] else "較淡"] += 1
            if a["hand"].count("錯亂之鐘") > b["hand"].count("錯亂之鐘") and sum(sa) == 0:
                pending = True
            if pending and sum(sb) >= 1:
                S["bell"]["成功" if "SelectGlassTwice_Fam" in a["abil"] + b["abil"] else "失敗"] += 1
                pending = False
    return S


def cell(c, k):
    n, tot = c[k], sum(c.values())
    return f"{n:5d} {n / tot:5.0%}" if tot else f"{0:5d}    - "


def table(title, A, N, key, order=None, label=str, extra=None):
    out = [f"\n{title}", f"  {'':18s}{'全部':>9s}   {'僅新格式':>8s}" + (f"   {extra[0]}" if extra else "")]
    keys = order or [k for k, _ in (A[key] + N[key]).most_common()]
    for k in keys:
        out.append(f"  {label(k):18s}{cell(A[key], k)}   {cell(N[key], k)}" + (f"   {extra[1](k)}" if extra else ""))
    out.append(f"  {'合計':18s}{sum(A[key].values()):5d}        {sum(N[key].values()):5d}")
    return out


def report(paths):
    files = load(paths)
    A, N = compute(files), compute([f for f in files if f["new"]])
    try:
        from advisor import FAM_RULES
    except Exception:
        FAM_RULES = {}
    L = [f"{'':20s}{'全部':>9s}   {'僅新格式':>8s}"]
    for name, k in (("檔案（相同內容只算一次）", "files"), ("行數", "lines"), ("對決（約）", "duels"), ("回合", "turns")):
        L.append(f"  {name:16s}{A[k]:7d}      {N[k]:7d}")
    L += table("每回合烈酒杯數（沒有把戲生效的回合）", A, N, "strong", order=[0, 1, 2, 3], label=lambda k: f"{k} 杯烈酒",
               extra=("遊戲設定", lambda k: f"{WANT[k]}%"))
    L += table("各濃度出現次數", A, N, "values", order=sorted(set(A["values"]) | set(N["values"])))
    L += table("三杯組合", A, N, "deals", label=lambda k: str(list(k)))
    L += table("法姆在兩杯濃度不同時選（隨機應各半）", A, N, "pick", order=["較濃", "較淡"])
    L += table("法姆選的位置", A, N, "pos", order=["左", "中", "右"])
    L += table("錯亂之鐘（只有新格式可靠）", A, N, "bell", order=["成功", "失敗"])
    L += table("天堂地獄的結果", A, N, "coin", order=["水", "地獄生命之水"])
    L += table("法姆把戲生效次數", A, N, "rules", label=lambda k: FAM_RULES.get(k, (str(k),))[0])
    L.append("\n說明：舊格式（data\\watch.log）沒有記錄把戲是否生效，雙倍／三倍回合的數值會混進「全部」欄的發牌統計；"
             "「僅新格式」欄沒有這個問題。烈酒以濃度 5 判定，1、水、生命之水算淡酒。")
    return "\n".join(L)


def main(paths):
    print(report(paths))


if __name__ == "__main__":
    main(sys.argv[1:] or [str(Path(__file__).resolve().parent.parent / "data" / "watch.log")])
