"""Suggest the best trick-card sequence for the current turn, given the (known) glass contents.

Pure functions only: no memory access, so it can be tested offline with made-up states.

Turn model (ASSUMPTIONS, to be verified in game; see NOTES.md):
  * the player picks one glass and drinks it, then Fam picks one of the remaining glasses;
  * Fam cannot see the contents: she picks one of the remaining glasses uniformly at random;
  * 雙手: the player drinks two glasses, Fam drinks the one left;
  * 錯亂之鐘: the player drinks one glass, Fam drinks the other two (or, on failure, one);
  * 突破: one glass is smashed, the player drinks nothing, Fam picks from the other two;
  * 嘔吐之吻: everything the player would gain this turn goes to Fam instead.
"""
from itertools import permutations

CARD_NAMES = {
    1: "檢查", 2: "雙手", 3: "醒酒", 4: "惡魔的祝福", 5: "錯亂之鐘", 6: "突破",
    7: "禁藥", 8: "天堂地獄", 9: "嘔吐之吻", 10: "重置槍擊",
    101: "惡魔肝臟", 102: "惡魔肝臟", 103: "惡魔肝臟", 104: "惡魔肝臟",
    201: "惡醉", 202: "惡醉", 203: "惡醉", 204: "惡醉",
}
# cards that jump straight to glass selection: at most one per turn, always last
TERMINAL = {2, 5, 6, 9}
# cards played before selection that this advisor knows how to evaluate
PRE = {3, 4, 8}

BLESS_MULT = [2, 3, 4, 5]
BELL_FAIL = [0.5, 0.3, 0.1, 0.0]
TWOHAND_HALF = [0.0, 0.10, 0.25, 0.50]
COOL_OFF = [(-8, -3), (-8, -2), (-8, -1), (-10, -1)]
WATER, SPIRITUS = -3, 9
# Drinking a special drink also gives its special card at the next draw (GA_MainGameState_DrawCard:
# one basic card per glass you drank + the drink's AdditionalSpecialSkill). Logs: 62 of 66 matched.
DRINK_CARD = {50: 8, 60: 5, 70: 9, 80: 6, 90: 4, 100: 10, 110: 7}

WIN, LOSE = 1000.0, -1000.0

# Fam's rules (法姆把戲) by SkillItemID: (name, short note shown in the overlay)
FAM_RULES = {
    1: ("雙倍", "硬幣與濃度 ×2"), 2: ("三倍", "硬幣與濃度 ×3"), 3: ("醒酒水", "酒裡混入水 −3"),
    4: ("地獄生命之水", "酒裡混入生命之水 9"), 5: ("煉獄七杯", "特殊酒機率 ×2"),
    6: ("亞斯塔祿龍舌蘭", "法姆醉意減半，混入亞斯塔祿龍舌蘭"), 7: ("混沌把戲", "手牌隨機變化"),
    8: ("殊死戰", "只剩濃度 5 以上的酒"), 9: ("腦霧", "卡片所需醉意 +20"),
    11: ("哈米吉多頓", "只剩水與生命之水"), 12: ("限制", "本回合只能用隨機一種卡"),
    13: ("惡魔諭令", "法姆喝酒反而降低醉意"), 14: ("終杯宣告", "只能過度灌醉（上限 +10）打倒她"),
    15: ("宿醉", "一張手牌變惡醉"), 16: ("盲洗牌", "可用的卡翻面洗亂"),
    17: ("法姆的祝福", "沒喝比法姆濃的酒，你的上限 −10"), 18: ("禁止", "本回合隨機禁用手牌"),
    19: ("把戲稅", "用卡要付硬幣"),
}
BRAIN_FOG, EDICT, FINAL_GLASS, BLESSING = 9, 13, 14, 17


def _lv(card):
    return max(1, min(4, card.get("rank", 1))) - 1


def _thresholds(card, player_max, rules=()):
    """Required alcohol for Lv1..MAX of this card under the current rules."""
    reqs = list(card.get("reqs") or [])
    if card.get("req_mode") == 1:
        # relative to your current limit (嘔吐之吻: -4/-3/-2/-1). Verified in game: limit 30 -> 26.
        reqs = [player_max + r for r in reqs]
    if BRAIN_FOG in rules:
        reqs = [r + 20 for r in reqs]
    return reqs


def effective_rank(card, player_cur, player_max, rules=()):
    """A card's level in battle follows your intoxication: it is the highest level you own whose
    required alcohol you have reached (verified: 天堂地獄 owned Lv3 shows as Lv2 at 23-24 alcohol,
    "所需醉意值 14"; at 26 it would be Lv3). Below the Lv1 requirement it is an unusable Lv1."""
    owned = max(1, min(4, card.get("owned", card.get("rank", 1))))
    reqs = _thresholds(card, player_max, rules)[:owned]
    lv = 1
    for i, r in enumerate(reqs):
        if player_cur >= r:
            lv = i + 1
    return lv


def with_levels(hand, player_cur, player_max, rules=()):
    """Copies of the hand cards with "rank" set to the level they currently have."""
    return [dict(c, rank=effective_rank(c, player_cur, player_max, rules)) for c in hand]


def usable(card, player_cur, player_max, rules=()):
    """Can this card be played right now? Returns (bool, reason)."""
    if card.get("sealed"):
        return False, "被封印"
    reqs = _thresholds(card, player_max, rules)
    if not reqs:
        return True, ""
    return player_cur >= reqs[0], f"需醉意 {reqs[0]}"


# Context for Fam's glass choice, set by suggest() for the plan being evaluated.
# Fam's center-glass logic is OFF until confirmed in play: on 2026-12-13 T23 (center = opened water,
# Fam at 125/132) the decompiled routine predicted "always center" and she took a side glass instead.
SMART_FAM = False
_CTX = {"smart": False, "f_cur": 0, "f_max": 10, "p_cur": 0, "mid_base": None}


def _fam_picks(g, taken=()):
    """(prob, value) for each glass Fam might drink, given the glasses `g` (left to right) and the
    indices the player took. From the game's own SelectGlass routine (see NOTES.md):
    with no glass opened to the player she picks uniformly at random; once any glass is opened
    (e.g. after 天堂地獄) she looks at the CENTER glass only:
      center <= 1: takes it for sure when you are at <= 3 alcohol or she is near her limit
                   (within 5, or above 80 %), otherwise half the time; else random
      center  > 1: random, except she avoids the center if it would put her over her limit."""
    free = [k for k in range(len(g)) if k not in taken]
    if not free:
        return [(1.0, 0)]
    uni = {k: 1.0 / len(free) for k in free}
    mid = 1 if len(g) == 3 else None
    dist = uni
    if _CTX["smart"] and mid in free:
        # she reads the drink's own alcohol, not the blessed (multiplied) value on the glass
        c = g[mid] if _CTX["mid_base"] is None else _CTX["mid_base"]
        fc, fm = _CTX["f_cur"], _CTX["f_max"]
        if c <= 1:
            near = fm - fc < 5 or (fm > 0 and fc / fm > 0.8)
            sure = 1.0 if (_CTX["p_cur"] <= 3 or near) else 0.5
            dist = {k: (1 - sure) * uni[k] for k in free}
            dist[mid] += sure
        elif fc + c > fm:
            side = [k for k in free if k != mid]
            if side:
                dist = {k: 1.0 / len(side) for k in side}
    return [(pr, g[k]) for k, pr in dist.items() if pr > 0]


def _score(p_cur, p_max, f_cur, f_max, p_gain, f_gain, rules=()):
    """Player drinks first: busting yourself loses before Fam drinks."""
    if p_cur + p_gain > p_max:
        return LOSE
    if EDICT in rules:
        f_gain = -f_gain  # 惡魔諭令: what Fam drinks lowers her alcohol
    over = f_cur + f_gain - f_max
    if over >= 10:
        return WIN + 50.0  # 過度灌醉: overflow >= OverkillAlcoholMargin (game: IsFamOverkill)
    if over > 0:
        if FINAL_GLASS in rules:
            # 終杯宣告: not an overkill -> she is reset to limit-6 instead of going down
            return float((f_max - 6 - f_cur) - p_gain)
        return WIN
    return float(f_gain - p_gain)


def passive_delta(hand):
    """Per-glass change to YOUR alcohol gain from passive cards held in hand:
    惡醉 (201-204) adds +1..+4, 惡魔肝臟 (101-104) takes off 1..4. They stack."""
    d = 0
    for c in hand:
        if 201 <= c["id"] <= 204:
            d += c["id"] - 200
        elif 101 <= c["id"] <= 104:
            d -= c["id"] - 100
    return d


def _outcomes(terminal, card, g, delta=0):
    """Possible (prob, player_gain, fam_gain, desc) for one terminal action on glasses g.
    `delta` is the passive per-glass change applied to every glass the player drinks."""
    n = len(g)
    # 惡魔肝臟 lowers a gain but is assumed not to turn a drink into a recovery
    # Game rule (DrinkerStatusComponent preview, +0x4da9ca0): per-glass offsets are added to each glass;
    # a normal drink is floored at 0 afterwards; water (bIgnorePerGlassAlcoholEffects) only takes
    # offsets that raise it, so 惡醉 turns -3 into -2 but 惡魔肝臟 leaves it at -3.
    def _one(v):
        if v < 0:
            return v + max(0, delta)
        return max(0, v + delta)
    me = [_one(v) for v in g]
    res = []
    if terminal is None or terminal == 9:
        for i in range(n):
            if terminal == 9:
                res.append([(pr, 0, f + me[i], f"喝杯{i + 1}（醉意推給法姆，手牌會清空）") for pr, f in _fam_picks(g, (i,))])
            else:
                res.append([(pr, me[i], f, f"喝杯{i + 1}") for pr, f in _fam_picks(g, (i,))])
    elif terminal == 2 and n >= 2:
        half = TWOHAND_HALF[_lv(card)]
        for i in range(n):
            for j in range(i + 1, n):
                mine = me[i] + me[j]
                rest = [g[k] for k in range(n) if k not in (i, j)]
                f = rest[0] if rest else 0
                outs = [(1 - half, mine, f, f"雙手喝杯{i + 1}+杯{j + 1}")]
                if half:
                    outs.append((half, int(mine * 0.5) if mine > 0 else mine, f, f"雙手喝杯{i + 1}+杯{j + 1}（減半）"))
                res.append(outs)
    elif terminal == 5:
        fail = BELL_FAIL[_lv(card)]
        for i in range(n):
            rest = [g[j] for j in range(n) if j != i]
            outs = [(1 - fail, me[i], sum(rest), f"喝杯{i + 1}，法姆喝另外兩杯")]
            if fail and rest:
                outs += [(fail * pr, me[i], f, f"喝杯{i + 1}（鐘失敗）") for pr, f in _fam_picks(g, (i,))]
            res.append(outs)
    elif terminal == 6:
        for i in range(n):
            res.append([(pr, 0, f, f"砸碎杯{i + 1}，自己不喝") for pr, f in _fam_picks(g, (i,))])
    return res


def _pre_variants(pre_cards, glasses, p_cur, p_max):
    """Yield (glasses_after, p_cur_after, p_max_after, steps, prob) for every order / target of
    the chosen pre-selection cards."""
    def rec(cards, g, cur, mx, steps, prob):
        if not cards:
            yield g, cur, mx, steps, prob
            return
        c, rest = cards[0], cards[1:]
        lv = _lv(c)
        if c["id"] == 4:
            for i in range(len(g)):
                g2 = list(g)
                g2[i] *= BLESS_MULT[lv]
                yield from rec(rest, g2, cur, mx, steps + [f"惡魔的祝福→杯{i + 1}（×{BLESS_MULT[lv]}）"], prob)
        elif c["id"] == 8:
            for i in range(len(g)):
                for val, label in ((WATER, "水"), (SPIRITUS, "生命之水")):
                    g2 = list(g)
                    g2[i] = val
                    # Lv1 is a fair coin (both results are branches of the same plan);
                    # from Lv2 on the coin spins slowly enough to aim for the result you want
                    if lv == 0:
                        yield from rec(rest, g2, cur, mx, steps + [f"天堂地獄→杯{i + 1}（擲硬幣）"], prob * 0.5)
                    else:
                        yield from rec(rest, g2, cur, mx, steps + [f"天堂地獄→杯{i + 1}看準變{label}"], prob)
        elif c["id"] == 3:
            d_cur, d_max = COOL_OFF[lv]
            yield from rec(rest, g, max(0, cur + d_cur), mx + d_max, steps + [f"醒酒（醉意{d_cur}、上限{d_max}）"], prob)
    yield from rec(list(pre_cards), list(glasses), p_cur, p_max, [], 1.0)


def suggest(glass_values, hand, player, fam, top=3, rules=(), opened=False, bases=None):
    """Return the best plans as dicts {score, steps, detail}, best first.

    glass_values: alcohol of each glass left→right; hand: list of card dicts from Board._hand;
    player / fam: {"current": int, "max": int}.
    """
    p_cur, p_max = player["current"], player["max"]
    f_cur, f_max = fam["current"], fam["max"]
    rules = tuple(rules)
    hand = with_levels(hand, p_cur, p_max, rules)
    delta = passive_delta(hand)
    playable = [c for c in hand if usable(c, p_cur, p_max, rules)[0]]
    pres = [c for c in playable if c["id"] in PRE]
    # one entry per distinct terminal card: holding two copies must not count the same plan twice
    terms, seen_t = [None], set()
    for c in playable:
        if c["id"] in TERMINAL and (c["id"], c.get("rank", 1)) not in seen_t:
            seen_t.add((c["id"], c.get("rank", 1)))
            terms.append(c)
    plans = {}
    # every subset of the pre-selection cards in hand (duplicates count: two 天堂地獄 can hit two
    # glasses), in every distinct order; capped at 4 cards to keep it fast
    pres = pres[:4]
    seqs, seen_seq = [], set()
    for mask in range(1 << len(pres)):
        sub = [c for i, c in enumerate(pres) if mask >> i & 1]
        for order in permutations(range(len(sub))):
            sig = tuple((sub[i]["id"], sub[i].get("rank", 1)) for i in order)
            if sig not in seen_seq:
                seen_seq.add(sig)
                seqs.append([sub[i] for i in order])
    for seq in seqs:
        if True:
            for g, cur, mx, steps, prob in _pre_variants(seq, glass_values, p_cur, p_max):
                # Fam only reasons about the center glass once some glass is face-up to you
                _CTX.update(smart=SMART_FAM and (bool(opened) or any("天堂地獄" in st or "惡魔的祝福" in st for st in steps)),
                            f_cur=f_cur, f_max=f_max, p_cur=cur, mid_base=None)
                if len(g) == 3:
                    if any("天堂地獄→杯2" in st for st in steps):  # the coin replaces the drink itself
                        _CTX["mid_base"] = WATER if g[1] < 0 else SPIRITUS
                    elif bases and len(bases) == 3:
                        _CTX["mid_base"] = bases[1]
                    elif any("惡魔的祝福→杯2" in st for st in steps):
                        _CTX["mid_base"] = glass_values[1]
                best_here = None  # best follow-up for THIS coin result (you choose after seeing it)
                for t in terms:
                    tid = t["id"] if t else None
                    for k, outs in enumerate(_outcomes(tid, t, g, delta)):
                        ev = sum(pr * _score(cur, mx, f_cur, f_max, pg, fg, rules) for pr, pg, fg, _ in outs)
                        win = sum(pr for pr, pg, fg, _ in outs if _score(cur, mx, f_cur, f_max, pg, fg, rules) >= WIN)
                        label = steps + ([CARD_NAMES[tid]] if tid else []) + [outs[0][3]]
                        key = (tuple(label), tid, t.get("rank", 1) if t else 0, k)
                        # "steady" value: expected (Fam's gain - your gain), ignoring the win bonus
                        sign = -1 if EDICT in rules else 1
                        steady = sum(pr * (LOSE if cur + pg > mx else sign * fg - pg - (cur - p_cur))
                                     for pr, pg, fg, _ in outs)
                        pl = plans.setdefault(key, {"score": 0.0, "win": 0.0, "steady": 0.0, "steps": label, "detail": [],
                                                    "cards": len(steps) + (1 if tid else 0)})
                        # branches of the same plan (coin flips) add up weighted by their chance
                        pl["score"] += prob * ev
                        pl["win"] += prob * win
                        pl["steady"] += prob * steady
                        pl["detail"] += [(prob * pr, pg, sign * fg) for pr, pg, fg, _ in outs]  # 惡魔諭令: shown as what happens to her
                        if prob < 1 and (best_here is None or ev > best_here[0]):
                            best_here = (ev, win, steady, outs, ([CARD_NAMES[tid]] if tid else []) + [outs[0][3]], sign)
                if best_here is not None:
                    ev, win, steady, outs, tail, sign = best_here
                    coins = [i for i, (a, b) in enumerate(zip(glass_values, g)) if a != b and b in (WATER, SPIRITUS)]
                    seen_res = "、".join(f"杯{i + 1}變{'水' if g[i] == WATER else '生命之水'}" for i in coins) or "結果"
                    pl = plans.setdefault(("adaptive", tuple(steps)),
                                          {"score": 0.0, "win": 0.0, "steady": 0.0, "steps": list(steps) + ["看結果再決定"],
                                           "detail": [], "cards": len(steps) + 0.5, "branches": []})
                    pl["score"] += prob * ev
                    pl["win"] += prob * win
                    pl["steady"] += prob * steady
                    pl["detail"] += [(prob * pr, pg, sign * fg) for pr, pg, fg, _ in outs]
                    pl["branches"].append(f"{seen_res} → {' → '.join(tail)}")
                    # structured copy for the simulator: (chance of this coin result, follow-up steps, outcomes)
                    pl.setdefault("branch_detail", []).append((prob, tail, [(pr, pg, sign * fg) for pr, pg, fg, _ in outs]))
    # best expected value; on ties prefer spending fewer cards
    # best expected value; ties: fewer cards, then less alcohol for yourself
    plans = sorted(plans.values(), key=lambda d: (-d["score"], d["cards"],
                                                  sum(pr * pg for pr, pg, _ in d["detail"])))
    # drop plans that lead to exactly the same outcomes (mirror images), keep the first
    seen, out = set(), []
    for pl in plans:
        key = (pl["cards"], tuple(sorted((round(pr, 4), pg, fg) for pr, pg, fg in pl["detail"])))
        if key not in seen:
            seen.add(key)
            out.append(pl)
    best = out[:top]
    # also offer the safest trade (largest expected gap in your favour) when it is a different plan
    steady = max(out, key=lambda d: (d["steady"], -d["cards"])) if out else None
    if steady is not None and best and steady is not best[0] and steady["win"] < best[0]["win"]:
        steady = dict(steady, kind="steady")
        best = [best[0], steady] + [b for b in best[1:] if b is not steady][: max(0, top - 2)]
    return best


def describe(plan):
    """One-line human summary of a plan."""
    det = plan["detail"]
    tot = sum(pr for pr, _, _ in det) or 1.0
    ep = sum(pr * pg for pr, pg, _ in det) / tot
    ef = sum(pr * fg for pr, _, fg in det) / tot
    fmt = lambda x: f"{x:.0f}" if abs(x - round(x)) < 0.05 else f"{x:.1f}"
    fam_vals = sorted({fg for _, _, fg in det})
    sg = lambda x: ("+" if x >= 0 else "−") + fmt(abs(x))
    fam_txt = f"平均 {sg(ef)}（{fam_vals[0]}～{fam_vals[-1]}）" if len(fam_vals) > 1 else sg(ef)
    you_vals = {pg for _, pg, _ in det}
    you_txt = sg(ep) if len(you_vals) == 1 else f"平均 {sg(ep)}"
    tail = f"→ 你 {you_txt}、法姆 {fam_txt}"
    if plan["score"] >= WIN:
        tail += "（灌倒法姆）"
    elif plan["win"] > 0:
        tail += f"（{plan['win'] * 100:.0f}% 灌倒）"
    elif plan["score"] <= LOSE:
        tail += "（你會倒）"
    txt = " → ".join(plan["steps"]) + " " + tail
    if plan.get("branches"):
        txt += "".join("\n      " + b for b in plan["branches"])
    return txt


def margin_text(player, fam, rules=()):
    """How much each side can still take, and the exchange ratio needed to win the race."""
    you = player["max"] - player["current"]          # you fall when you exceed your limit
    need = fam["max"] - fam["current"] + 1            # she falls when she exceeds hers
    if FINAL_GLASS in rules:
        need += 9  # must overflow by at least 10
    txt = f"你還能喝 {you}，灌倒法姆還差 {need}"
    if you > 0 and need > 0:
        r = need / you
        txt += f" → 你每喝 1，她要喝 {r:.1f} 以上"
    return txt
