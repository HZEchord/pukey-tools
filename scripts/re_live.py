"""Read-only: dump live drink-pool state of BCS_MainGameSubsystem (option map, banned set, blessings,
draw modifier, temporarily drawable cache, deck), unlocked drinks, difficulty and rule transform rules."""
import struct, json, sys
from ue import UE
import dump_assets as D
u = D.u; p = u.p

def drink(o):
    if not p.valid_ptr(o): return None
    return dict(name=u.obj_name(o), id=p.i32(o+0x34), en=p.read(o+0x30,1)[0], special=p.read(o+0x48,1)[0],
                xform_only=p.read(o+0x49,1)[0], alc=p.i32(o+0x4c), tp=p.i32(o+0x5c), bless=p.i32(o+0xac))
def arr(a, n=None):
    d, c = p.u64(a), p.i32(a+8)
    return [p.u64(d+8*i) for i in range(c)] if p.valid_ptr(d) and 0 < c < 500 else []
def short(d): return None if d is None else f"{d['id']}(a{d['alc']}{'S' if d['special'] else ''}{'T' if d['xform_only'] else ''}{'' if d['en'] else ' OFF'}{' b%d'%d['bless'] if d['bless'] else ''})"

def subsystems(cls):
    c = u.find_class(cls); out = []
    for o in u.object_ptrs():
        try:
            if u.obj_class(o) == c and not u.obj_name(o).startswith("Default__"): out.append(o)
        except Exception: pass
    return out

def main():
    for s in subsystems("BCS_MainGameSubsystem"):
        print("MainGameSubsystem", hex(s), "turn", p.i32(s+0x37c), "gauge", p.i32(s+0x630))
        print(" deck:", [short(drink(o)) for o in arr(s+0xc8)])
        # option map: sparse array of 0x20-byte elements {bool key; TArray drinks @+8; hash links}
        d, n = p.u64(s+0xd8), p.i32(s+0xe0)
        for i in range(max(0, min(n, 8))):
            e = d + i*0x20
            print(f" option[{p.read(e,1)[0]}]:", [short(drink(o)) for o in arr(e+8)])
        d, n = p.u64(s+0x128), p.i32(s+0x130)
        print(" banned ids (raw slots):", [p.i32(d+12*i) for i in range(max(0,min(n,32)))], "free", p.i32(s+0x15c))
        d, n = p.u64(s+0x178), p.i32(s+0x180)
        print(" blessing map (id,count):", [(p.i32(d+16*i), p.i32(d+16*i+4)) for i in range(max(0,min(n,32)))], "free", p.i32(s+0x1ac))
        print(" templates:", [u.obj_name(o) for o in arr(s+0x1c8)])
        print(" playerDrinkHand:", [short(drink(o)) for o in arr(s+0x1f0)], "playedThisRound:", [short(drink(o)) for o in arr(s+0x200)])
        print(" modifier: mult", p.f32(s+0x3a8), "noBaseMin", p.read(s+0x3ac,1)[0], "rules", p.i32(s+0x3b8), "alcFilter",
              [p.i32(p.u64(s+0x3c0)+4*i) for i in range(max(0,min(p.i32(s+0x3c8),16)))])
        print(" raw modifier bytes:", p.read(s+0x3a8, 0x50).hex())
        print(" tempDrawable:", [short(drink(o)) for o in arr(s+0x3f8)], "tempIdSet n", p.i32(s+0x410), "free", p.i32(s+0x43c))
        r = p.u64(s+0x2d0)
        if p.valid_ptr(r):
            c = u.find_class("BCS_MainGameRuleDataAsset")
            for n_, t, off, f in u.props(c, inherited=False):
                if n_ in ("DrinkTransformRules","DrinkDeckPatterns","SpecialDrinkRatePerKind","WeakSpecialDrinkWeight","StrongSpecialDrinkWeight","BaseDrinkMinRate","HardModifiers","InitialUnlockedDrinks","FamRuleGaugeMax","HandDiscardCoinPerCard","InitialCurrentSkillItemCount","FamSkillItemDataAssets"):
                    print(" rule."+n_, json.dumps(D.value(r+off, f, t, 4), ensure_ascii=False))
    for s in subsystems("BCS_PlayerProgressSubsystem"):
        print("Progress", hex(s), "level", p.i32(s+0x19c), "difficulty byte@0x254", p.read(s+0x254,1)[0], "handLimit", p.i32(s+0x234),
              "round", p.i32(s+0x26c), "cleared", p.i32(s+0x270))
        print(" unlockedDrinks:", [short(drink(o)) for o in arr(s+0x2e0)])
        print(" unlockedSkillItems:", [(p.i32(o+0x34), p.i32(o+0x7c), round(p.f32(o+0x80),2), p.read(o+0x30,1)[0], p.read(o+0x31,1)[0]) for o in arr(s+0x2f0)], "(id, RandomDrawRate, HandCountDrawDecay, enabled, special)")
        print(" hand:", [p.i32(o+0x34) for o in arr(s+0x300)])
if __name__ == "__main__":
    main()
