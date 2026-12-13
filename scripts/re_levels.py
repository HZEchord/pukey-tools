"""Decode DA_GameLevel_01..05 and DA_FamSkillItem_* from extracted packages -> data/levels.json, print a summary."""
import json, glob
from pathlib import Path
import uasset_data as UD
ROOT = Path(__file__).resolve().parent.parent
B = ROOT / "extracted/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Gameplay/MainGame"
u, p = UD.u, UD.p
out = {"levels": {}, "famskills": {}, "cdo": {}}
cdo = [o for o in u.find_objects(name="Default__BCS_GameLevelDataAsset")][0]
out["cdo"] = {"FamSkillComboBaseChance": round(p.f32(cdo + 0x148), 4), "RandomFamSkillPairCostPercent": p.i32(cdo + 0x14c),
              "FamSkillCombos.Num": p.i32(cdo + 0x158), "RerollCostBase": p.i32(cdo + 0x50), "VictoryCoinMultiplier": p.i32(cdo + 0x54)}
for f in sorted(glob.glob(str(B / "Level/DA_GameLevel_0*.uasset"))):
    out["levels"][Path(f).stem] = UD.load("BCS_GameLevelDataAsset", f)
for f in sorted(glob.glob(str(B / "SkillItem/FamSkill/DA_FamSkillItem_*.uasset"))):
    try:
        d = UD.load("BCS_FamSkillItemDataAsset", f)
    except Exception as ex:
        d = {"error": str(ex)}
    out["famskills"][Path(f).stem] = d
(ROOT / "data" / "levels.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
print("CDO defaults:", out["cdo"])
for k, v in out["levels"].items():
    print("==", k, {x: v.get(x) for x in ("LevelIndex", "RerollCostBase", "VictoryCoinMultiplier", "FamSkillComboBaseChance", "RandomFamSkillPairCostPercent")})
    r = v.get("Rounds", [])
    runs = []
    for i, e in enumerate(r, 1):
        key = (e["InternalLevel"], e["FamTableLevel"], e["RerollCostBaseOverride"])
        if runs and runs[-1][0] == key: runs[-1][2] = i; runs[-1][4] = e["FamAlcoholMax"]
        else: runs.append([key, i, i, e["FamAlcoholMax"], e["FamAlcoholMax"]])
    print("   rounds:", len(r), "; ".join(f"#{a}-{b}: internal{k[0]} famTable{k[1]} rerollOverride{k[2]} famMax{c}..{d}" for k, a, b, c, d in runs))
    print("   FamSkillItems:", [(e["SkillItem"][-4:], e["Weight"], e["WeightScaling"], e["ChangeCost"]) for e in v.get("FamSkillItems", [])])
    print("   FamSkillCombos:", [(e.get("bRandomPair"), (e.get("SkillItem") or "")[-4:], (e.get("PartnerSkillItem") or "")[-4:], e.get("Weight"), e.get("WeightScaling"), e.get("ChangeCost")) for e in v.get("FamSkillCombos", [])])
for k, v in out["famskills"].items():
    print(k, {x: v.get(x) for x in ("SkillItemID", "bIsEnabled", "RequiredUnlockedSpecialDrinkCount", "RequiredUnlockedDrinks", "RequiredFamAlcoholPercent", "error") if x in v})
