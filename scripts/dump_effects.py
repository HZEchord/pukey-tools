"""Read-only: dump skill-effect objects, Fam abilities and game-level data into data/effects_dump.json."""
import json
from pathlib import Path
import dump_assets as D
u, p = D.u, D.p
out = {}
for o in u.object_ptrs():
    try:
        cls = u.obj_class(o); cn = u.obj_name(cls); name = u.obj_name(o)
    except Exception:
        continue
    keep = ("SkillEffect" in cn or "DrinkResultEffect" in cn or "DrawCardEffect" in cn or "FamSkill" in cn
            or cn in ("BCS_GameLevelDataAsset", "BCS_SkillItemDeckDataAsset", "BCS_DeckData_Drink")
            or "FamSkillEffect" in cn or cn.startswith("GA_"))
    if not keep or cn in ("BCS_FamSkillItemDataAsset",):
        continue
    try:
        props = [(n, t, off, f) for n, t, off, f in D.fprops(cls)]
    except Exception:
        continue
    # only the game's own fields: stop at engine base classes by skipping big engine structs
    skip = {"UberGraphFrame", "CurrentActivationInfo", "CurrentEventData", "ActiveTasks", "AbilityTriggers",
            "OnEndedDelegate", "ScopeLockCount"}
    vals = {}
    for n, t, off, f in props:
        if n in skip or "Delegate" in t or off >= 0x1000:
            continue
        v = D.value(o + off, f, t, 4)
        if v not in (None, [], {}, "", "text", False, 0, 0.0):
            vals[n] = v
    out[f"{cn}:{name}@{'cdo' if p.u32(o + 8) & 0x10 else 'inst'}"] = vals
dest = Path(__file__).resolve().parent.parent / "data" / "effects_dump.json"
dest.write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
print(len(out), "->", dest)
