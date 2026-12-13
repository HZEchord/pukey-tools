"""Read-only logger: prints a line whenever the board / hand / alcohol changes (for verifying the advisor)."""
import sys, time
from board import Board
from advisor import CARD_NAMES, suggest, describe

def main(minutes=15.0):
    b = Board(); last = None; end = time.time() + minutes * 60
    while time.time() < end:
        try:
            s = b.snapshot(rescan_interval=0.5)
        except Exception:
            time.sleep(0.3); continue
        pl, fm = s.get("player"), s.get("fam")
        acts = tuple(sorted(n for n, o in b.abilities if b.u.p.read(o + b.ga_active_off, 1) not in (None, b'\x00')))
        flags = tuple((g.get('opened'), g.get('known_player'), g.get('known_fam')) for g in s['glasses'])
        key = (s.get("turn"), s.get("phase"),
               tuple((g["name"], g["alcohol"], g["selected"]) for g in s["glasses"]),
               tuple((c["id"], c["rank"]) for c in s.get("hand", [])),
               pl and (pl["current"], pl["max"]), fm and (fm["current"], fm["max"]),
               tuple(s.get("fam_rules") or ()), tuple(s.get("fam_next") or ()), s.get("fam_gauge"), tuple(s.get("fam_active") or ()), acts, flags)
        if key != last:
            last = key
            t = time.strftime("%H:%M:%S")
            cups = " | ".join(f"{g['name']}{g['alcohol']}{'*' if g['selected'] else ''}{'o' if g.get('opened') else ''}{'k' if g.get('known_player') else ''}{'f' if g.get('known_fam') else ''}" for g in s["glasses"])
            hand = ",".join(CARD_NAMES.get(c["id"], str(c["id"])) for c in s.get("hand", []))
            print(f"{t} T{s.get('turn')} P{s.get('phase')} 你{pl and pl['current']}/{pl and pl['max']} 法{fm and fm['current']}/{fm and fm['max']} [{cups}] 手牌[{hand}] 規則{s.get('fam_rules')} 下個{s.get('fam_next')} 進度{s.get('fam_gauge')} 生效{s.get('fam_active')} 能力{list(acts)} wx{[g.get('wx') for g in s['glasses']]}", flush=True)
            if pl and fm and len(s["glasses"]) == 3 and not any(g["selected"] for g in s["glasses"]):
                try:
                    p = suggest([g["alcohol"] for g in s["glasses"]], s["hand"], pl, fm, top=1, rules=s.get("fam_active") or (), opened=any(g.get("opened") for g in s["glasses"]), bases=[g.get("base", g["alcohol"]) for g in s["glasses"]])[0]
                    print("    建議:", describe(p), flush=True)
                except Exception as e:
                    print("    建議失敗", e, flush=True)
        time.sleep(0.15)

if __name__ == "__main__":
    main(float(sys.argv[1]) if len(sys.argv) > 1 else 15.0)
