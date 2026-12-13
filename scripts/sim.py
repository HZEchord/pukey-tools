"""Offline stress test for the advisor (no game needed).

1) fuzz: thousands of random boards / hands / rules -> suggest() must not crash and must obey
   basic sanity rules (probabilities add up, never pick a self-bust when a safe glass exists, ...).
2) duels: play whole duels with the advisor choosing every move, using the rules confirmed in
   NOTES.md and glass deals sampled from the real log (data/watch.log), and report how they end.
Simplifications are listed in SIMPLIFIED below; this checks the ADVISOR, it cannot find a rule
that both it and the advisor get wrong."""
import random, re, sys, collections
from pathlib import Path
import advisor as A

SIMPLIFIED = ["發牌用記錄裡的真實三杯組合抽樣（含雙倍回合的數值）", "每回合補 1 張牌：檢查 70／雙手 20／醒酒 10，手牌上限 6",
              "法姆把戲只模擬會改變數字的：雙倍、三倍、惡魔諭令、終杯宣告、腦霧；每喝 3 杯換一次", "被動卡不會過期",
              "天堂地獄一律當成擲硬幣各半"]
REQ = {1: [1, 13, 25, 37], 7: [1, 13, 25, 37], 2: [2, 14, 26, 38], 3: [2, 14, 26, 38], 6: [2, 14, 26, 38],
       8: [2, 14, 26, 38], 10: [2, 14, 26, 38], 4: [10, 22, 34, 46], 5: [10, 22, 34, 46], 9: [-4, -3, -2, -1]}

def card(cid, owned=4):
    return {"id": cid, "owned": owned, "rank": 1, "reqs": REQ.get(cid, []), "req_mode": 1 if cid == 9 else 0,
            "sealed": False, "facedown": False}

def real_deals():
    deals = []
    log = Path(__file__).resolve().parent.parent / "data" / "watch.log"
    for line in log.read_text(encoding="utf-8", errors="replace").splitlines():
        m = re.search(r"\[([^\]]*)\] 手牌", line)
        if not m or m.group(1).count("|") != 2 or m.group(1).count("*") != 1:
            continue
        vals = [int(re.search(r"(-?\d+)\*?[okf]*$", x.strip()).group(1)) for x in m.group(1).split("|")]
        if not deals or deals[-1] != vals:
            deals.append(vals)
    return deals

def fuzz(n, rng, deals):
    bad = collections.Counter(); examples = {}
    def flag(kind, ctx):
        bad[kind] += 1; examples.setdefault(kind, ctx)
    pool = [1, 2, 3, 4, 5, 6, 8, 9, 101, 102, 103, 104, 201, 202, 203, 204]
    for _ in range(n):
        g = list(rng.choice(deals)) if rng.random() < 0.7 else [rng.choice([-6, -3, 1, 2, 3, 5, 9, 10, 15, 18, 27, 45]) for _ in range(3)]
        pm = rng.randint(14, 99); pc = rng.randint(0, pm)
        fm = rng.randint(40, 200); fc = rng.randint(0, fm)
        own = {c: rng.randint(1, 4) for c in pool}  # rank is per card type in the game
        hand = [card(c, own[c]) for c in (rng.choice(pool) for _ in range(rng.randint(0, 6)))]
        rules = tuple(rng.sample([1, 2, 9, 13, 14], rng.choice([0, 0, 1, 1, 2])))
        ctx = dict(g=g, you=(pc, pm), fam=(fc, fm), hand=[c["id"] for c in hand], rules=rules)
        try:
            plans = A.suggest(g, hand, {"current": pc, "max": pm}, {"current": fc, "max": fm}, top=3, rules=rules)
            for p in plans:
                A.describe(p)
        except Exception as e:
            flag("crash: " + type(e).__name__ + ": " + str(e)[:60], ctx); continue
        if not plans:
            flag("no plan", ctx); continue
        best = plans[0]
        tot = sum(pr for pr, _, _ in best["detail"])
        if abs(tot - 1) > 1e-6:
            flag("probabilities do not add to 1", dict(ctx, tot=tot, plan=best["steps"]))
        d = A.passive_delta(A.with_levels(hand, pc, pm, rules))
        safe = any(pc + (v + max(0, d) if v < 0 else max(0, v + d)) <= pm for v in g)
        bust = sum(pr for pr, pg, _ in best["detail"] if pc + pg > pm)
        if safe and bust > 1e-9 and best["win"] < 1e-9:
            flag("risks busting yourself although a safe glass exists (and no win chance)", dict(ctx, plan=A.describe(best)))
        if best["score"] <= A.LOSE + 1 and safe:
            flag("best plan is a sure loss although a safe glass exists", dict(ctx, plan=A.describe(best)))
    return bad, examples

def play(rng, deals, start_hand, pm=40, fm=132, log=None):
    pc = fc = 0; hand = [card(c) for c in start_hand]; rules = (); fam_glasses = 0
    for turn in range(1, 200):
        g = list(rng.choice(deals))
        plan = A.suggest(g, hand, {"current": pc, "max": pm}, {"current": fc, "max": fm}, top=1, rules=rules)[0]
        # roll one concrete outcome of the plan
        r = rng.random() * sum(pr for pr, _, _ in plan["detail"]); acc = 0
        for pr, pg, fg in plan["detail"]:
            acc += pr
            if r <= acc:
                break
        for st in plan["steps"]:                      # spend the cards the plan used
            for cid, name in A.CARD_NAMES.items():
                if st.startswith(name):
                    for c in hand:
                        if c["id"] == cid:
                            hand.remove(c); break
                    if cid == 3:
                        lv = A.effective_rank(card(3), pc, pm, rules) - 1
                        pc = max(0, pc + A.COOL_OFF[lv][0]); pm += A.COOL_OFF[lv][1]
                    if cid == 9:
                        hand = []
        pc = max(0, pc + pg); fc = max(0, fc + fg)
        if log is not None:
            log.append((turn, g, rules, A.describe(plan), pc, pm, fc, fm))
        if pc > pm:
            return "lose", turn
        over = fc - fm
        if over > 0 and (14 not in rules or over >= 10):
            return ("overkill" if over >= 10 else "win"), turn
        if over > 0:
            fc = fm - 6                                # 終杯宣告: reset below the limit
        fam_glasses += 2 if "法姆喝另外兩杯" in " ".join(plan["steps"]) else 1
        rules = ()
        if fam_glasses >= 3:
            fam_glasses = 0
            rules = (rng.choice([1, 2, 9, 13, 14, 0, 0, 0]),)
            rules = () if rules == (0,) else rules
        if len(hand) < 6:
            hand.append(card(rng.choices([1, 2, 3], [70, 20, 10])[0]))
    return "timeout", 200

if __name__ == "__main__":
    rng = random.Random(int(sys.argv[2]) if len(sys.argv) > 2 else 1)
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 99
    deals = real_deals()
    print("真實發牌樣本:", len(deals), "組；平均總濃度", round(sum(map(sum, deals)) / len(deals), 2))
    bad, ex = fuzz(4000, rng, deals)
    print("\n== 隨機局面 4000 個 ==")
    print("沒有發現問題" if not bad else "")
    for k, v in bad.most_common():
        print(f"  {v:5d} 次  {k}\n         例：{ex[k]}")
    for name, hand in (("只有基本牌", [1, 1, 2]), ("你常用的手牌", [8, 6, 5, 9, 4]), ("多張天堂地獄", [8, 8, 8, 4])):
        res = collections.Counter(); turns = []
        for _ in range(n):
            out, t = play(rng, deals, hand); res[out] += 1; turns.append(t)
        print(f"\n== {n} 場對決：{name}（你上限 40、法姆上限 132）==")
        print("  ", dict(res), " 平均回合", round(sum(turns) / len(turns), 1))
    print("\n簡化之處:", "；".join(SIMPLIFIED))
