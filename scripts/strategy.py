"""Search for strong starting hands by playing many simulated duels with the advisor choosing every
move. Usage: py -3 -X utf8 scripts/strategy.py [duels per hand] [you max] [fam max] [ranks: mine|max]
Same simplifications as sim.py (see sim.SIMPLIFIED); deals are sampled from the real logs."""
import collections, itertools, os, random, sys, time
from concurrent.futures import ProcessPoolExecutor
import advisor as A
import sim

NAMES = {2: "雙手", 3: "醒酒", 4: "祝福", 5: "鐘", 6: "突破", 8: "天堂地獄", 9: "嘔吐之吻"}
MINE = {1: 2, 2: 2, 3: 2, 4: 3, 5: 1, 6: 3, 8: 3, 9: 1}          # ranks seen in the user's logs (2026-12-13)


def play(rng, deals, start, pm, fm, ranks, policy="best"):
    card = lambda c: sim.card(c, ranks.get(c, 1))
    pc = fc = 0; hand = [card(c) for c in start]; rules = (); fam_glasses = 0; used = collections.Counter()
    for turn in range(1, 120):
        g = list(rng.choice(deals))
        plans = A.suggest(g, hand, {"current": pc, "max": pm}, {"current": fc, "max": fm}, top=2, rules=rules)
        plan = next((p for p in plans if p.get("kind") == "steady"), plans[0]) if policy == "steady" else plans[0]
        if policy.startswith("save") and plan["win"] < float(policy[4:] or 0.5):
            # "save for the kill": attacking cards are only played when the plan can finish her;
            # otherwise play this turn as if they were not in the hand
            keep = [c for c in hand if c["id"] not in (4, 5, 6, 8, 9)]
            plan = A.suggest(g, keep, {"current": pc, "max": pm}, {"current": fc, "max": fm}, top=1, rules=rules)[0]
        steps, outs = list(plan["steps"]), plan["detail"]
        if plan.get("branch_detail"):                       # coin first, then the follow-up chosen for that result
            bd = plan["branch_detail"]
            r = rng.random() * sum(b[0] for b in bd); acc = 0
            for pr, tail, o in bd:
                acc += pr
                if r <= acc:
                    break
            steps, outs = steps + tail, o
        r = rng.random() * sum(o[0] for o in outs); acc = 0
        for pr, pg, fg in outs:
            acc += pr
            if r <= acc:
                break
        twice = False
        for st in steps:
            for cid, name in A.CARD_NAMES.items():
                if st.startswith(name):
                    for c in hand:
                        if c["id"] == cid:
                            hand.remove(c); used[cid] += 1; break
                    if cid == 3:
                        lv = A.effective_rank(card(3), pc, pm, rules) - 1
                        pc = max(0, pc + A.COOL_OFF[lv][0]); pm += A.COOL_OFF[lv][1]
                    if cid == 9:
                        hand = []
            twice = twice or "法姆喝另外兩杯" in st
        pc = max(0, pc + pg); fc = max(0, fc + fg)
        if pc > pm:
            return "lose", turn, used
        over = fc - fm
        if over > 0 and (14 not in rules or over >= 10):
            return ("overkill" if over >= 10 else "win"), turn, used
        if over > 0:
            fc = fm - 6
        fam_glasses += 2 if twice else 1
        rules = ()
        if fam_glasses >= 3:
            fam_glasses = 0
            r = rng.choice([1, 2, 9, 13, 14, 0, 0, 0])
            rules = (r,) if r else ()
        if len(hand) < 6:
            hand.append(card(rng.choices([1, 2, 3], [70, 20, 10])[0]))
    return "timeout", 120, used


def job(args):
    start, n, pm, fm, ranks, seed, policy = args
    rng = random.Random(seed); deals = sim.real_deals()
    res = collections.Counter(); turns = []; wt = []
    for _ in range(n):
        out, t, _ = play(rng, deals, start, pm, fm, ranks, policy)
        res[out] += 1; turns.append(t)
        if out != "lose":
            wt.append(t)
    return start, policy, res, sum(turns) / len(turns), (sum(wt) / len(wt) if wt else 0)


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 100
    pm = int(sys.argv[2]) if len(sys.argv) > 2 else 44
    fm = int(sys.argv[3]) if len(sys.argv) > 3 else 160
    ranks = MINE if (sys.argv[4] if len(sys.argv) > 4 else "mine") == "mine" else {c: 4 for c in range(1, 11)}
    pool = [2, 3, 4, 5, 6, 8, 9]
    hands = [()] + [h for k in (1, 2, 3) for h in itertools.combinations_with_replacement(pool, k)]
    hands += [(4, 4, 5, 5), (4, 4, 9, 3), (4, 4, 5, 9), (8, 8, 4, 4), (4, 4, 4, 5), (8, 8, 8, 8), (4, 4, 6, 6)]
    pols = ("best", "save0.5", "save0.99")
    jobs = [(h, n, pm, fm, ranks, 1000 + i, pol) for i, h in enumerate(hands) for pol in pols]
    t0 = time.time(); rows = []; table = collections.defaultdict(dict)
    with ProcessPoolExecutor(max_workers=max(2, (os.cpu_count() or 4) - 2)) as ex:
        for start, policy, res, mt, wt in ex.map(job, jobs, chunksize=2):
            table[start][policy] = (1 - res["lose"] / n, mt)
            if policy == "best":
                rows.append((1 - res["lose"] / n, res["overkill"] / n, mt, wt, start))
    rows.sort(reverse=True)
    name = lambda h: "＋".join(NAMES[c] for c in h) or "（沒有特殊牌）"
    print(f"每種起手 {n} 場；你上限 {pm}、法姆上限 {fm}；卡片等級：{'你目前的' if ranks is MINE else '全部 Lv4'}；耗時 {time.time() - t0:.0f} 秒")
    print(f"{'勝率':>5s} {'過度灌醉':>6s} {'平均回合':>6s} {'獲勝時回合':>7s}  起手特殊牌")
    for w, ok, mt, wt, h in rows[:25]:
        print(f"{w:6.0%} {ok:8.0%} {mt:8.1f} {wt:9.1f}  {name(h)}")
    print("  …")
    for w, ok, mt, wt, h in rows[-6:]:
        print(f"{w:6.0%} {ok:8.0%} {mt:8.1f} {wt:9.1f}  {name(h)}")
    print("\n打法比較（勝率／平均回合）：有牌就用 ｜ 留到有 50% 以上機會灌倒才用 ｜ 留到確定灌倒才用")
    for h, d in sorted(table.items(), key=lambda kv: -max(v[0] for v in kv[1].values()))[:30]:
        print("  " + " ｜ ".join(f"{d[p][0]:4.0%} {d[p][1]:5.1f}" for p in pols) + "   " + name(h))
    by = collections.defaultdict(list)
    for w, ok, mt, wt, h in rows:
        for c in set(h):
            by[c].append(w)
    base = next(w for w, *_, h in rows if h == ())
    print(f"\n沒有特殊牌的勝率 {base:.0%}；含某張牌的起手平均勝率：")
    for c, ws in sorted(by.items(), key=lambda kv: -sum(kv[1]) / len(kv[1])):
        print(f"  {NAMES[c]:6s} {sum(ws) / len(ws):.0%}")
