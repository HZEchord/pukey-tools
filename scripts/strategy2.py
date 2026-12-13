"""Duels simulated with the game's real deal and draw rules (NOTES.md "發牌／抽牌／把戲機率"):
three fresh glasses per turn (pattern 45/45/5/5, special drinks by weight), one free reroll,
one basic card per glass drunk (+ the drink's special card), hand limit 4.
Still simplified: Fam's tricks (own model, as in sim.py), coins / paid rerolls not modelled,
opening hand = 2 basic cards, 禁藥 and 重置槍擊 are never played.
Usage: py -3 -X utf8 scripts/strategy2.py [duels] [you max] [fam max]"""
import collections, os, random, re, sys, time
from concurrent.futures import ProcessPoolExecutor
import advisor as A
import sim
from strategy import MINE

WEAK = [(10, 70), (50, 50), (60, 50), (70, 50)]              # drink id, weight (this save's unlocks)
STRONG = [(20, 60), (80, 50), (90, 50), (100, 50), (110, 50)]
KEEP = {4: 10, 9: 9, 5: 8, 3: 7, 8: 6, 6: 5, 2: 4, 1: 1, 7: 0, 10: 0}
ATTACK = (4, 5, 6, 8, 9)


def deal(rng):
    s = rng.choices([1, 2, 0, 3], [45, 45, 5, 5])[0]
    pick = lambda tab: rng.choices([d for d, _ in tab], [w for _, w in tab])[0]
    g = [(pick(STRONG), 5) for _ in range(s)] + [(pick(WEAK), 1) for _ in range(3 - s)]
    rng.shuffle(g)
    return g


def basic(rng, hand):
    n = collections.Counter(c["id"] for c in hand)
    return rng.choices([1, 2, 3], [70, 20 * 0.7 ** n[2], 10 * 0.7 ** n[3]])[0]


def play(rng, pm, fm, policy):
    """policy: greedy | save | collect  (+ '-noreroll')"""
    card = lambda c: sim.card(c, MINE.get(c, 1))
    pc = fc = 0; hand = []; rules = (); fam_glasses = 0
    for _ in range(2):
        hand.append(card(basic(rng, hand)))
    for turn in range(1, 150):
        g = deal(rng)
        if "noreroll" not in policy and sum(v == 5 for _, v in g) != 2:
            g = deal(rng)                                      # the one free reroll
        vals = [v for _, v in g]
        usable = [c for c in hand if c["id"] not in (7, 10)]
        st = lambda: ({"current": pc, "max": pm}, {"current": fc, "max": fm})
        plan = A.suggest(vals, usable, *st(), top=1, rules=rules)[0]
        if not policy.startswith("greedy") and plan["win"] < 0.5:
            plan = A.suggest(vals, [c for c in usable if c["id"] not in ATTACK], *st(), top=1, rules=rules)[0]
        drunk = None
        if policy.startswith("collect") and plan["win"] < 0.5 and not rules:
            n = collections.Counter(c["id"] for c in hand)
            want = [d for d, need in ((90, n[4] < 2), (70, n[9] < 1)) if need]
            for i, (d, v) in enumerate(g):
                if d in want and pc + v <= pm - 8 and v > min(vals):   # worth overriding only for the stronger glass
                    drunk = [i]; pg = v; fg = rng.choice([x for j, x in enumerate(vals) if j != i]); steps = []
                    break
        if drunk is None:
            steps, outs = list(plan["steps"]), plan["detail"]
            if plan.get("branch_detail"):
                bd = plan["branch_detail"]; r = rng.random() * sum(b[0] for b in bd); acc = 0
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
            drunk = [int(x) - 1 for x in re.findall(r"杯(\d)", steps[-1])] if steps and "喝" in steps[-1] else []
        twice = False; kiss = False
        for s in steps:
            for cid, name in A.CARD_NAMES.items():
                if s.startswith(name):
                    for c in hand:
                        if c["id"] == cid:
                            hand.remove(c); break
                    if cid == 3:
                        lv = A.effective_rank(card(3), pc, pm, rules) - 1
                        pc = max(0, pc + A.COOL_OFF[lv][0]); pm += A.COOL_OFF[lv][1]
            twice = twice or "法姆喝另外兩杯" in s
            kiss = kiss or "推給法姆" in s
        pc = max(0, pc + pg); fc = max(0, fc + fg)
        if pc > pm:
            return "lose", turn
        over = fc - fm
        if over > 0 and (14 not in rules or over >= 10):
            return "win", turn
        if over > 0:
            fc = fm - 6
        fam_glasses += 2 if twice else 1
        rules = ()
        if fam_glasses >= 3:
            fam_glasses = 0
            r = rng.choice([1, 2, 9, 13, 14, 0, 0, 0]); rules = (r,) if r else ()
        if kiss:
            hand = []
        else:
            new = []
            for i in drunk:
                new.append(card(basic(rng, hand)))
                if g[i][0] in A.DRINK_CARD:
                    new.append(card(A.DRINK_CARD[g[i][0]]))
            hand += new
            hand.sort(key=lambda c: -KEEP.get(c["id"], 0))
            if policy.startswith("greedy"):
                rng.shuffle(hand)                              # no plan for what to keep
            del hand[4:]
    return "timeout", 150


def job(a):
    policy, n, pm, fm, seed = a
    rng = random.Random(seed); res = collections.Counter(); t = []
    for _ in range(n):
        o, k = play(rng, pm, fm, policy); res[o] += 1; t.append(k)
    return policy, res, sum(t) / len(t)


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 200
    pm = int(sys.argv[2]) if len(sys.argv) > 2 else 44
    fm = int(sys.argv[3]) if len(sys.argv) > 3 else 160
    pols = ["greedy-noreroll", "greedy", "save-noreroll", "save", "collect"]
    W = max(2, (os.cpu_count() or 4) - 2); per = max(1, n // 8)
    jobs = [(p, per, pm, fm, 7 + 31 * i + 1000 * k) for i, p in enumerate(pols) for k in range(8)]
    tot = collections.defaultdict(collections.Counter); turns = collections.defaultdict(list); t0 = time.time()
    with ProcessPoolExecutor(max_workers=W) as ex:
        for p, res, mt in ex.map(job, jobs):
            tot[p] += res; turns[p].append(mt)
    label = {"greedy-noreroll": "有牌就用，不重抽", "greedy": "有牌就用，免費重抽一次", "save-noreroll": "留牌，不重抽",
             "save": "留牌，免費重抽一次", "collect": "留牌＋重抽＋為了祝福／嘔吐之吻喝濃的"}
    print(f"每種打法 {per * 8} 場；你上限 {pm}、法姆上限 {fm}；耗時 {time.time() - t0:.0f} 秒")
    for p in pols:
        k = sum(tot[p].values())
        print(f"  勝率 {tot[p]['win'] / k:5.0%}  平均 {sum(turns[p]) / len(turns[p]):5.1f} 回合  {label[p]}")
