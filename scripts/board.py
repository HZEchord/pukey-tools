"""Read the current duel state (glasses on the board, deck, alcohol) — read-only."""
import struct
import sys

from ue import UE

DRINK_NAMES = {
    10: "地獄香艾酒", 20: "地獄龍舌蘭", 30: "水", 40: "地獄生命之水",
    50: "路西法苦艾酒", 60: "貝爾菲格蜜酒", 70: "阿斯摩太杏酒", 80: "撒旦伏特加",
    90: "瑪門橙酒", 100: "巨靈阿夸維特", 110: "別西卜波本", 120: "亞斯塔祿龍舌蘭",
}


class Board:
    def __init__(self, ue=None):
        self.u = ue or UE()
        u = self.u
        self.off = {
            "glass_drink": u.prop_offset("BCS_Glass", "DrinkData"),
            "glass_known_p": u.prop_offset("BCS_Glass", "bIsKnownToPlayer"),
            "glass_known_b": u.prop_offset("BCS_Glass", "bIsKnownToBartender"),
            "glass_selected": u.prop_offset("BCS_Glass", "SelectedBy"),
            "glass_label": u.prop_offset("BCS_Glass", "GlassLabel"),
            "root": u.prop_offset("Actor", "RootComponent"),
            "relloc": u.prop_offset("SceneComponent", "RelativeLocation"),
            "d_id": u.prop_offset("BCS_DrinkDataAsset", "DrinkID"),
            "d_alc": u.prop_offset("BCS_DrinkDataAsset", "Alcohol"),
            "d_final": u.prop_offset("BCS_DrinkDataAsset", "FinalAlcohol"),
            "d_result": u.prop_offset("BCS_DrinkDataAsset", "ResultAlcohol"),
            "d_default": u.prop_offset("BCS_DrinkDataAsset", "DefaultAlcohol"),
            "d_special": u.prop_offset("BCS_DrinkDataAsset", "bIsSpecial"),
            "sub_deck": u.prop_offset("BCS_MainGameSubsystem", "DrinkDeck"),
            "sub_player": u.prop_offset("BCS_MainGameSubsystem", "Player"),
            "sub_bartender": u.prop_offset("BCS_MainGameSubsystem", "Bartender"),
            "sub_turn": u.prop_offset("BCS_MainGameSubsystem", "CurrentTurn"),
            "sub_phase": u.prop_offset("BCS_MainGameSubsystem", "CurrentPhase"),
            "st_cur": u.prop_offset("BCS_DrinkerStatusComponent", "AlcoholCurrent"),
            "st_max": u.prop_offset("BCS_DrinkerStatusComponent", "AlcoholMax"),
            "drinker_status": u.prop_offset("BCS_Drinker", "DrinkerStatus"),
            "sub_glass_handler": u.prop_offset("BCS_MainGameSubsystem", "GlassPlacementHandler"),
            "handler_glasses": u.prop_offset("BCS_GlassPlacementHandler", "GlassesOnBoard"),
            # hand cards live on the player progress subsystem as runtime copies of the card data asset
            "prog_hand": u.prop_offset("BCS_PlayerProgressSubsystem", "CurrentSkillItems"),
            "prog_ranks": u.prop_offset("BCS_PlayerProgressSubsystem", "SkillItemRanks"),
            "prog_rule": u.prop_offset("BCS_PlayerProgressSubsystem", "MainGameRule"),
            "prog_hand_limit": u.prop_offset("BCS_PlayerProgressSubsystem", "BaseHandLimit"),
            "card_id": u.prop_offset("BCS_SkillItemDataAsset", "SkillItemID"),
            "card_req_mode": u.prop_offset("BCS_SkillItemDataAsset", "RankRequiredAlcoholMode"),
            "card_req": u.prop_offset("BCS_SkillItemDataAsset", "RankRequiredAlcohol"),
            "card_sealed": u.prop_offset("BCS_SkillItemDataAsset", "bIsSealed"),
            "card_facedown": u.prop_offset("BCS_SkillItemDataAsset", "bIsFaceDown"),
            "sub_reverse": u.prop_offset("BCS_MainGameSubsystem", "bIsReverseGlassSelect"),
            # Fam rules: the active one(s) are only kept as "last suggested" (CurrentFamSkills stays empty)
            "sub_fam_rule": u.prop_offset("BCS_MainGameSubsystem", "LastSuggestedFamSkill"),
            "sub_fam_rule2": u.prop_offset("BCS_MainGameSubsystem", "LastSuggestedFamSkillPartner"),
            "sub_fam_next": u.prop_offset("BCS_MainGameSubsystem", "PendingNextFamSkill"),
            "sub_fam_next2": u.prop_offset("BCS_MainGameSubsystem", "PendingNextFamSkillPartner"),
            "sub_fam_gauge": u.prop_offset("BCS_MainGameSubsystem", "FamRuleGauge"),
            "sub_fam_current": u.prop_offset("BCS_MainGameSubsystem", "CurrentFamSkill"),
            "sub_fam_list": u.prop_offset("BCS_MainGameSubsystem", "CurrentFamSkills"),
        }
        self.glass_class = u.find_class("BCS_Glass")
        self.sub_class = u.find_class("BCS_MainGameSubsystem")
        self.status_class = u.find_class("BCS_DrinkerStatusComponent")
        self.progress_class = u.find_class("BCS_PlayerProgressSubsystem")
        self._class_cache = {}
        self._ga_names = {}   # class ptr -> name for GA_SkillEffect_* classes ('' for others)
        self.abilities = []   # live GA_SkillEffect_* instances: (name, ptr)
        self.ga_active_off = 0x388  # UGameplayAbility::bIsActive (from reflection, this build)

    # ----- helpers -----
    def _derives(self, cls, base):
        key = (cls, base)
        if key not in self._class_cache:
            c, ok = cls, False
            while self.u.p.valid_ptr(c):
                if c == base:
                    ok = True
                    break
                c = self.u.p.u64(c + 0x40)
            self._class_cache[key] = ok
        return self._class_cache[key]

    def _instances(self):
        """One pass over GUObjectArray: glasses, subsystem, drinker status components."""
        u, p = self.u, self.u.p
        glasses, subs, statuses, progs = [], [], [], []
        abilities = []
        for o in u.object_ptrs():
            flags_cls = p.read(o + 0x8, 0x10)
            if not flags_cls:
                continue
            flags, _, cls = struct.unpack("<IIQ", flags_cls)
            if flags & 0x30 or not p.valid_ptr(cls):  # CDO / archetype (level-sequence templates)
                continue
            if self._derives(cls, self.glass_class):
                glasses.append(o)
            elif cls == self.sub_class:
                subs.append(o)
            elif cls == self.status_class:
                statuses.append(o)
            elif cls == self.progress_class:
                progs.append(o)
            else:
                n = self._ga_names.get(cls)
                if n is None:
                    try:
                        n = u.obj_name(cls)
                    except Exception:
                        n = ''
                    n = self._ga_names[cls] = n if n.startswith('GA_SkillEffect') else ''
                if n:
                    abilities.append((n[len('GA_SkillEffect_'):].removesuffix('_C'), o))
        # two progress subsystems exist; the live one has its MainGameRule set
        progs.sort(key=lambda o: not p.valid_ptr(p.u64(o + self.off["prog_rule"])))
        self.abilities = abilities
        return glasses, subs, statuses, progs

    def drink(self, d):
        p, o = self.u.p, self.off
        if not p.valid_ptr(d) or not p.read(d, 8):
            return None
        did = p.i32(d + o["d_id"])
        if did not in DRINK_NAMES and not 0 < did < 1000:
            return None  # freed / reused memory
        return {
            "id": did,
            "name": DRINK_NAMES.get(did, f"ID {did}"),
            "alcohol": p.i32(d + o["d_alc"]),
            "final": p.i32(d + o["d_final"]),
            "result": p.i32(d + o["d_result"]),
            "default": p.i32(d + o["d_default"]),
            "special": bool(self._byte(d + o["d_special"])),
        }

    def _x(self, actor):
        root = self.u.p.u64(actor + self.off["root"])
        if not self.u.p.valid_ptr(root):
            return 0.0
        b = self.u.p.read(root + self.off["relloc"], 24)  # FVector of doubles (UE5 LWC)
        return struct.unpack("<ddd", b) if b else (0.0, 0.0, 0.0)

    def _drinker_status(self, actor):
        p = self.u.p
        comp = p.u64(actor + self.off["drinker_status"]) if p.valid_ptr(actor) else 0
        if not p.valid_ptr(comp):
            return None
        return {"current": p.i32(comp + self.off["st_cur"]), "max": p.i32(comp + self.off["st_max"])}

    def _status_of(self, statuses, owner_actor):
        """Find the status component whose Outer is the given actor."""
        p = self.u.p
        for s in statuses:
            if p.u64(s + 0x20) == owner_actor:
                return {"current": p.i32(s + self.off["st_cur"]), "max": p.i32(s + self.off["st_max"])}
        return None

    def _status_by_owner_class(self, statuses, keyword):
        """Fallback: pick the status component whose owning actor's class chain contains keyword."""
        p = self.u.p
        for s in statuses:
            c = self.u.obj_class(p.u64(s + 0x20))
            while p.valid_ptr(c):
                if keyword in self.u.obj_name(c):
                    return {"current": p.i32(s + self.off["st_cur"]), "max": p.i32(s + self.off["st_max"])}
                c = p.u64(c + 0x40)
        return None

    def _glasses_on_board(self, sub):
        """Return GlassPlacementHandler.GlassesOnBoard, or None if it can't be read."""
        p, o = self.u.p, self.off
        h = p.u64(sub + o["sub_glass_handler"])
        if not p.valid_ptr(h):
            return None
        arr, n = p.u64(h + o["handler_glasses"]), p.i32(h + o["handler_glasses"] + 8)
        if n == 0:
            return []
        if not p.valid_ptr(arr) or not 0 < n <= 8:
            return None
        out = [p.u64(arr + i * 8) for i in range(n)]
        return [g for g in out if p.valid_ptr(g)]

    def _byte(self, addr):
        b = self.u.p.read(addr, 1)
        return b[0] if b else 0

    def snapshot(self, rescan_interval=1.0):
        """Rescans the object tables at most every `rescan_interval` seconds; in between it
        only re-reads the cached glasses / subsystem (a few microseconds)."""
        import time
        u, p, o = self.u, self.u.p, self.off
        now = time.monotonic()
        if now - getattr(self, "_last_scan", 0) >= rescan_interval:
            self._cached = self._instances()
            self._last_scan = now
        glasses, subs, statuses, progs = self._cached
        # Prefer the game's own list of glasses currently on the board: destroyed glasses from
        # the previous round linger in the object tables until GC (10+ s) and would show stale data.
        on_board = self._glasses_on_board(subs[0]) if subs else None
        state = {"in_game": bool(subs), "glasses": [], "deck": [], "player": None, "fam": None,
                 "source": "board" if on_board is not None else "scan"}
        for g in (on_board if on_board is not None else glasses):
            d = self.drink(p.u64(g + o["glass_drink"]))
            if d is None:
                continue
            loc = self._x(g)
            if not loc or loc == (0.0, 0.0, 0.0):
                continue
            # BCS_Glass.EffectToDrink.Multiplier (float right after the DrinkData pointer):
            # 惡魔的祝福 multiplies the glass here, not in the drink data
            raw = p.read(g + o["glass_drink"] + 8, 4)
            mult = struct.unpack("<f", raw)[0] if raw else 1.0
            if not 0.01 < mult < 100:
                mult = 1.0
            d["base"], d["mult"] = d["alcohol"], mult
            d["alcohol"] = max(-99, min(99, int(d["alcohol"] * mult)))  # game truncates, clamps to +-99
            # world X of the glass root component (what the game compares to find the "center" glass)
            rc = p.u64(g + 0x1b8)
            rw = p.read(rc + 0x210, 8) if p.valid_ptr(rc) else None
            d["wx"] = struct.unpack("<d", rw)[0] if rw else None
            d.update({
                "addr": g,
                "loc": loc,
                "known_player": bool(self._byte(g + o["glass_known_p"])),
                "known_fam": bool(self._byte(g + o["glass_known_b"])),
                "opened": bool(self._byte(g + o["glass_known_p"] - 1)),  # bIsOpenedToPlayer sits right before bIsKnownToPlayer
                "selected": p.valid_ptr(p.u64(g + o["glass_selected"])),
            })
            state["glasses"].append(d)
        # Glasses sit on a line along X (Y and Z are equal); sort by X for left→right.
        state["glasses"].sort(key=lambda d: d["loc"][0] if d["loc"] else 0)
        if subs:
            s = subs[0]
            arr, num = p.u64(s + o["sub_deck"]), p.i32(s + o["sub_deck"] + 8)
            if p.valid_ptr(arr) and 0 <= num < 200:
                for i in range(num):
                    d = self.drink(p.u64(arr + i * 8))
                    if d:
                        state["deck"].append(d)
            state["turn"] = p.i32(s + o["sub_turn"])
            state["phase"] = p.i32(s + o["sub_phase"])
            state["player"] = self._drinker_status(p.u64(s + o["sub_player"]))
            state["fam"] = self._drinker_status(p.u64(s + o["sub_bartender"]))
            state["reverse_select"] = bool(self._byte(s + o["sub_reverse"]))
            def _ids(*keys):
                out = []
                for k in keys:
                    a = p.u64(s + o[k])
                    if p.valid_ptr(a):
                        i = p.i32(a + o["card_id"])
                        if 0 < i < 100:
                            out.append(i)
                return out
            state["fam_rules"] = _ids("sub_fam_rule", "sub_fam_rule2")
            state["fam_next"] = _ids("sub_fam_next", "sub_fam_next2")
            state["fam_gauge"] = p.i32(s + o["sub_fam_gauge"])
            # only set for a moment while a trick is being activated: used as a "rule fired" signal
            state["fam_firing"] = _ids("sub_fam_current")
            # Verified 2026-12-13 06:24-06:26 (三倍 then 腦霧): CurrentFamSkill is set from the moment the
            # player accepts the trick until that deal's glasses are cleared, and empty otherwise.
            # So it IS the reliable "a rule is in force right now" flag. It holds one rule; when two
            # were proposed together the partner is taken from the last-suggested pair.
            active = list(state["fam_firing"])
            if active:
                arr, n = p.u64(s + o["sub_fam_list"]), p.i32(s + o["sub_fam_list"] + 8)
                if p.valid_ptr(arr) and 0 < n <= 4:
                    for k in range(n):
                        a = p.u64(arr + k * 8)
                        if p.valid_ptr(a) and 0 < p.i32(a + o["card_id"]) < 100:
                            active.append(p.i32(a + o["card_id"]))
                if active[0] in state["fam_rules"]:
                    active += state["fam_rules"]
            state["fam_active"] = sorted(set(active))
        state["hand"] = self._hand(progs[0]) if progs else []
        # GA_SkillEffect_* instances whose bIsActive is set (e.g. SelectGlassTwice_Fam = the bell worked)
        state["abilities"] = sorted(n for n, ob in self.abilities
                                    if p.read(ob + self.ga_active_off, 1) not in (None, b"\x00"))
        return state

    def _int_map(self, addr):
        """TMap<int32,int32>: sparse array of 16-byte elements (key, value, hash next, hash index)
        with the allocation bits inline right after the element TArray."""
        p = self.u.p
        data, num = p.u64(addr), p.i32(addr + 8)
        if not p.valid_ptr(data) or not 0 < num <= 128:
            return {}
        bits = int.from_bytes(p.read(addr + 0x10, 16) or b"", "little")
        raw = p.read(data, num * 16) or b""
        out = {}
        for i in range(min(num, len(raw) // 16)):
            if bits >> i & 1:
                k, v = struct.unpack_from("<ii", raw, i * 16)
                out[k] = v
        return out

    def _hand(self, prog):
        p, o = self.u.p, self.off
        arr, n = p.u64(prog + o["prog_hand"]), p.i32(prog + o["prog_hand"] + 8)
        if not p.valid_ptr(arr) or not 0 < n <= 12:
            return []
        ranks = self._int_map(prog + o["prog_ranks"])
        hand = []
        for i in range(n):
            c = p.u64(arr + i * 8)
            if not p.valid_ptr(c):
                continue
            cid = p.i32(c + o["card_id"])
            req_arr, req_n = p.u64(c + o["card_req"]), p.i32(c + o["card_req"] + 8)
            reqs = [p.i32(req_arr + k * 4) for k in range(req_n)] if p.valid_ptr(req_arr) and 0 < req_n <= 8 else []
            # SkillItemRanks = the highest level you own (missing = 1). The level a card actually has
            # in battle depends on your current alcohol: see advisor.effective_rank.
            hand.append({
                "id": cid,
                "owned": ranks.get(cid, 1),
                "rank": ranks.get(cid, 1),
                "reqs": reqs,
                "req_mode": self._byte(c + o["card_req_mode"]),
                "sealed": bool(self._byte(c + o["card_sealed"])),
                "facedown": bool(self._byte(c + o["card_facedown"])),
            })
        return hand


def main():
    b = Board()
    s = b.snapshot()
    print("對決中" if s["in_game"] else "不在對決中", "turn", s.get("turn"), "phase", s.get("phase"))
    print("玩家", s["player"], "法姆", s["fam"])
    for i, g in enumerate(s["glasses"]):
        print(f"杯{i + 1}: {g['name']} 濃度 {g['alcohol']} (final {g['final']}, default {g['default']})"
              f" 位置 {tuple(round(v, 1) for v in g['loc'])} 已知:{g['known_player']} 已選:{g['selected']}")
    print("來源:", s.get("source"))
    print("牌組剩餘:", ", ".join(f"{d['name']}({d['alcohol']})" for d in s["deck"]))
    from advisor import CARD_NAMES
    print("手牌:", ", ".join(f"{CARD_NAMES.get(c['id'], c['id'])} Lv{c['rank']} 需{c['reqs']}" for c in s["hand"]))


if __name__ == "__main__":
    sys.exit(main())
