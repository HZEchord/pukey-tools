"""Read-only: wait (default 300 s) until a duel is on the board, then dump
 - raw Blueprint bytecode of duel-only scripts to data/code/bp/<Owner>__<Func>.bin
 - data/code/bp/_ptrs.json : every pointer-looking qword in those scripts resolved to a UObject / FField name
 - data/duel_assets.json  : BCS_GameLevelDataAsset / FamSkillItem / DrinkDeckTemplate / rule assets (reflected values)
usage: re_wait_dump.py [seconds]   (0 = dump immediately, no waiting)"""
import json, struct, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
BP = ROOT / "data" / "code" / "bp"
PATS = ("GA_MainGameState_", "GA_Fam", "GA_SkillEffect", "BP_SkillEffect", "BP_DrawCard", "BP_FamSkill", "GA_Trick",
        "BP_DrinkResultEffect", "BP_MainGameDirector", "GA_MainGame", "BP_FamSkillAbility", "GA_FamSkill", "BP_DrinkEffect")

def duel_on():
    from board import Board
    try:
        s = Board().snapshot(rescan_interval=0)
        return len(s["glasses"]) > 0
    except Exception:
        return False

def main():
    limit = float(sys.argv[1]) if len(sys.argv) > 1 else 300
    end = time.time() + limit
    while limit > 0 and not duel_on():
        if time.time() > end:
            print("NO_DUEL within", limit, "s"); return 1
        time.sleep(4)
    import bpxref as B
    import dump_assets as D
    u, p = B.u, B.p
    BP.mkdir(parents=True, exist_ok=True)
    funcs = B.all_functions()
    names = {}
    for f in funcs:
        try: names[f] = (B.owner(f), u.obj_name(f))
        except Exception: pass
    allobjs = u.object_ptrs()
    ptrs = {}; n = 0; index = {}
    for f, (own, fn) in names.items():
        if not own.startswith(PATS): continue
        s = B.script(f)
        if not s: continue
        fname = "".join(c if c.isalnum() or c in "_-" else "_" for c in f"{own}__{fn}")[:150]
        (BP / (fname + ".bin")).write_bytes(s); n += 1
        index[fname] = {"owner": own, "func": fn, "addr": f, "len": len(s)}
        for i in range(0, len(s) - 7):
            v = struct.unpack_from("<Q", s, i)[0]
            if v in ptrs or not (0x10000000000 < v < 0x7FFFFFFFFFFF) or v & 7: continue
            try:
                if v in allobjs:
                    ptrs[v] = ["obj", u.obj_name(u.obj_class(v)), u.obj_name(v), B.owner(v)]
                else:
                    # maybe an FField (property): FFieldClass* at +8 (name at +8), FName at +0x20
                    fc = p.u64(v + 8)
                    if p.valid_ptr(fc):
                        t = u.fname(fc + 8)
                        if t.endswith("Property"):
                            ptrs[v] = ["prop", t, u.fname(v + 0x20), p.i32(v + 0x44)]
            except Exception:
                pass
    (BP / "_ptrs.json").write_text(json.dumps({hex(k): v for k, v in ptrs.items()}, ensure_ascii=False), encoding="utf-8")
    (BP / "_index.json").write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8")
    print("scripts dumped:", n, "pointers resolved:", len(ptrs))
    out = {}
    for o in allobjs:
        try:
            cn = D.u.obj_name(D.u.obj_class(o))
            if D.p.u32(o + 8) & 0x30: continue
            if cn in ("BCS_GameLevelDataAsset", "BCS_FamSkillItemDataAsset", "BCS_DrinkDeckTemplateDataAsset", "BCS_MainGameRuleDataAsset",
                      "BCS_SkillItemDataAsset", "BCS_SoulDataAsset") or cn.startswith("BP_FamSkill") or cn.startswith("GA_FamSkill"):
                nm = D.u.obj_name(o)
                if nm.startswith("Default__") and cn.startswith("BCS_"): continue
                out[f"{cn}:{nm}"] = D.dump(o, 6)
        except Exception as ex:
            pass
    (ROOT / "data" / "duel_assets.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    print("assets dumped:", len(out))
    return 0

if __name__ == "__main__":
    sys.exit(main())
