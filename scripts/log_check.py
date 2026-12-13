"""Turn-by-turn check of a duel log: what was dealt, who took what, which cards left the hand, and
whether the alcohol changes match the simple expectation (glass values). Usage: log_check.py <log>"""
import re, sys, collections
import log_stats as L

def main(path):
    R = [dict(r, file=f["name"]) for f in L.load([path]) for r in f["rows"]]
    turns = collections.OrderedDict()
    for r in R:
        turns.setdefault(r["turn"], []).append(r)
    keys = list(turns)
    for i, t in enumerate(keys):
        rows = turns[t]
        nxt = turns[keys[i + 1]][0] if i + 1 < len(keys) else rows[-1]
        start = rows[0]
        full = [r for r in rows if len(r["cups"]) == 3]
        if not full:
            continue
        order = []                       # selection order by glass name+value as first seen selected
        for a, b in zip(full, full[1:]):
            for j in range(3):
                if b["cups"][j][2] and not a["cups"][j][2] and len(order) < 3:
                    order.append(b["cups"][j])
        last = full[-1]["cups"]
        deal = [v for _, v, _ in last]
        hands = [r["hand"] for r in rows]
        used = []
        for a, b in zip(hands, hands[1:]):
            ca, cb = collections.Counter(a.split(",")), collections.Counter(b.split(","))
            used += [k for k in ca - cb for _ in range((ca - cb)[k])] if len(b.split(",")) < len(a.split(",")) else []
        dy, df = nxt["you"] - start["you"], nxt["fam"] - start["fam"]
        act = sorted({r["active"] for r in rows if r["active"]})
        abil = sorted({x for r in rows for x in re.findall(r"'([^']+)'", r["abil"])})
        mine = order[0][1] if order else None
        hers = [v for _, v, _ in order[1:]]
        note = ""
        if mine is not None and not used and not act:
            exp_f = sum(hers[:1])
            if dy != mine or df != exp_f:
                note = f"  <<< 預期 你{mine:+d} 法{exp_f:+d}"
        print(f"T{t:<3} 發{str(deal):14s} 你選{mine} 法選{hers} | 你{start['you']}→{nxt['you']}({dy:+d}) 法{start['fam']}→{nxt['fam']}({df:+d})"
              f" | 用牌{used} 把戲{act} 能力{abil}{note}")

if __name__ == "__main__":
    main(sys.argv[1])
