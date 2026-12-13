"""Read-only: dump every skill-effect instance keyed by its owning asset (outer), so same-named
instances under different cards don't collide. Output: data/effects_by_owner.json"""
import json
from pathlib import Path
import dump_assets as D
u, p = D.u, D.p
out = {}
for o in u.object_ptrs():
    try:
        if p.u32(o + 8) & 0x10:
            continue
        cls = u.obj_class(o); cn = u.obj_name(cls)
        if "SkillEffect" not in cn and "DrinkResultEffect" not in cn and "FamSkillAbility" not in cn and not cn.startswith("GA_FamSkillEffect"):
            continue
        outer = p.u64(o + 0x20); on = u.obj_name(outer) if p.valid_ptr(outer) else "?"
        vals = {}
        for n, t, off, f in D.fprops(cls):
            if n in ("UberGraphFrame", "Owner", "AttributeTags", "CurrentActorInfo") or "Delegate" in t or off >= 0x1000 or off < 0x28:
                continue
            v = D.value(o + off, f, t, 3)
            if v not in (None, [], {}, "", "text", False, 0, 0.0):
                vals[n] = v
        out.setdefault(on, {})[f"{cn}:{u.obj_name(o)}"] = vals
    except Exception:
        continue
dest = Path(__file__).resolve().parent.parent / "data" / "effects_by_owner.json"
dest.write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
print(len(out), "owners ->", dest)
