"""Offline: from data/levels.json compute Fam trick probabilities per level table (uses the disassembled rules).
usage: re_trick_table.py [has_drink_120=0] [unlocked_special_count=7]  -> data/trick_tables.txt"""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
d = json.loads((ROOT / "data" / "levels.json").read_text(encoding="utf-8"))
has120 = bool(int(sys.argv[1])) if len(sys.argv) > 1 else False
nspecial = int(sys.argv[2]) if len(sys.argv) > 2 else 7
fs = {int(k[-4:]): v for k, v in d["famskills"].items() if k[-4:].isdigit()}
def ok(i, pct):
    f = fs.get(i, {})
    if f.get("bIsEnabled") is False: return False
    if f.get("RequiredUnlockedSpecialDrinkCount", 0) > nspecial: return False
    if f.get("RequiredUnlockedDrinks") and not has120: return False
    if f.get("RequiredFamAlcoholPercent", 0) > pct: return False
    return True
def scale(mode, pct): return 1.0 if mode == 0 else pct / 100 if mode == 1 else (2.0 if pct >= 50 else 1.0)
L = []
for name, lv in d["levels"].items():
    base = lv.get("FamSkillComboBaseChance") or d["cdo"]["FamSkillComboBaseChance"]
    L.append(f"== {name}  FamSkillComboBaseChance={base}  (pair chance = base x FamAlcohol/FamMax)")
    for pct in (0, 25, 50, 75, 100):
        items = [(int(e["SkillItem"][-4:]), e["Weight"] * scale(e["WeightScaling"], pct)) for e in lv.get("FamSkillItems", []) if ok(int(e["SkillItem"][-4:]), pct)]
        tot = sum(w for _, w in items) or 1
        singles = ", ".join(f"{i}:{100*w/tot:.1f}%" for i, w in items)
        combos = []
        for c in lv.get("FamSkillCombos", []):
            w = c.get("Weight", 0) * scale(c.get("WeightScaling", 0), pct)
            if c.get("bRandomPair"):
                if len(items) >= 2: combos.append(("random-pair", w))
            else:
                a, b = int(c["SkillItem"][-4:]), int(c["PartnerSkillItem"][-4:])
                if ok(a, pct) and ok(b, pct): combos.append((f"{a}+{b}", w))
        ctot = sum(w for _, w in combos) or 1
        pc = min(max(base, 0), 1) * pct / 100 if combos else 0
        L.append(f"  Fam at {pct}%: P(pair)={100*pc:.0f}%  single pick: {singles}")
        if combos and pc > 0:
            L.append("       pair pick: " + ", ".join(f"{n}:{100*w/ctot:.1f}%" for n, w in combos))
(ROOT / "data" / "trick_tables.txt").write_text("\n".join(L), encoding="utf-8")
print("\n".join(L))
