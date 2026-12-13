"""Read-only: list native thunks + property offsets for classes of interest. Output data/re_info.txt"""
import sys
from pathlib import Path
from ue import UE
u = UE(); p = u.p; L = u.LAYOUT
out = []
names = sys.argv[1:] or ["BCS_MainGameRuleDataAsset","BCS_MainGameSubsystem","BCS_GameLevelDataAsset","BCS_DrinkDataAsset","BCS_SkillItemDataAsset","BCS_FamSkillItemDataAsset","BCS_PlayerProgressSubsystem","BCS_DrinkerStatusComponent","BCS_MainGameStateAbility","BCS_DrawCardEffectLibrary","BCS_DeckData_Drink"]
for n in names:
    c = u.find_class(n)
    out.append(f"== {n} {c:#x}")
    if not c: continue
    for pn, t, off, f in sorted(u.props(c, inherited=False), key=lambda x: x[2]):
        extra = ""
        if t == "StructProperty":
            extra = u.obj_name(p.u64(f + 0x70))
        elif t == "ArrayProperty":
            inner = p.u64(f + 0x78); extra = u.field_type(inner)
            if extra == "StructProperty": extra += ":" + u.obj_name(p.u64(inner + 0x70))
        out.append(f"  +{off:#06x} {t:18s} {pn} {extra}")
    f = p.u64(c + L["children"])
    while p.valid_ptr(f):
        th = p.u64(f + 0xd8)
        out.append(f"  fn {th - p.base:#x} {u.obj_name(f)}")
        f = p.u64(f + 0x28)
# script structs
for sn in ["BCS_DrinkDeckPattern","BCS_DrinkTransformRule","BCS_DifficultyModifiers","BCS_DrinkAdditionalSkill","BCS_FamSkillItemEntry"]:
    for o in u.find_objects(name=sn):
        out.append(f"== struct {sn} {o:#x}")
        import dump_assets as D
        for pn, t, off, f in D.fprops(o):
            out.append(f"  +{off:#06x} {t:18s} {pn}")
Path(__file__).resolve().parent.parent.joinpath("data","re_info.txt").write_text("\n".join(out), encoding="utf-8")
print(len(out))
