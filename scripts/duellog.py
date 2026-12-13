"""Opt-in duel log: one text line per change of the board (what the tool READ from the game, plus
the advice it showed). Contains game state only - no account, path or machine information.
Files: <folder>/duel_YYYYMMDD.log, a new file per day; old files beyond KEEP_FILES are removed."""
import time
from pathlib import Path

from advisor import CARD_NAMES, describe, suggest

FORMAT = 2
KEEP_FILES = 30


def state_key(s):
    pl, fm = s.get("player"), s.get("fam")
    return (s.get("turn"), s.get("phase"),
            tuple((g["name"], g["alcohol"], g["selected"], g.get("opened")) for g in s.get("glasses", [])),
            tuple((c["id"], c["rank"], c.get("sealed"), c.get("facedown")) for c in s.get("hand", [])),
            pl and (pl["current"], pl["max"]), fm and (fm["current"], fm["max"]),
            tuple(s.get("fam_rules") or ()), s.get("fam_gauge"), tuple(s.get("fam_active") or ()),
            tuple(s.get("abilities") or ()))


def state_line(s):
    pl, fm = s.get("player"), s.get("fam")
    cups = " | ".join(f"{g['name']}{g['alcohol']}{'*' if g['selected'] else ''}{'o' if g.get('opened') else ''}"
                      + (f"x{g['mult']:g}" if g.get("mult", 1.0) != 1.0 else "") for g in s.get("glasses", []))
    hand = ",".join(f"{CARD_NAMES.get(c['id'], c['id'])}{c.get('owned', '')}"
                    + ("封" if c.get("sealed") else "") + ("蓋" if c.get("facedown") else "") for c in s.get("hand", []))
    return (f"{time.strftime('%H:%M:%S')} T{s.get('turn')} P{s.get('phase')} "
            f"你{pl and pl['current']}/{pl and pl['max']} 法{fm and fm['current']}/{fm and fm['max']} [{cups}] "
            f"手牌[{hand}] 規則{s.get('fam_rules')} 進度{s.get('fam_gauge')} 生效{s.get('fam_active')} "
            f"能力{s.get('abilities') or []}")


class DuelLog:
    def __init__(self, folder):
        self.folder = Path(folder)
        self.enabled = False
        self._last = None
        self._day = None

    def _file(self):
        day = time.strftime("%Y%m%d")
        path = self.folder / f"duel_{day}.log"
        if day != self._day:
            self._day = day
            self.folder.mkdir(parents=True, exist_ok=True)
            for old in sorted(self.folder.glob("duel_*.log"))[:-KEEP_FILES]:
                try:
                    old.unlink()
                except OSError:
                    pass
            with open(path, "a", encoding="utf-8") as f:
                f.write(f"--- start {time.strftime('%Y-%m-%d %H:%M:%S')} format {FORMAT} ---\n")
        return path

    def update(self, s):
        """Call with every snapshot; writes only when something changed. Never raises."""
        if not self.enabled or not s or not s.get("in_game"):
            return
        try:
            key = state_key(s)
            if key == self._last:
                return
            self._last = key
            lines = [state_line(s)]
            g, pl, fm = s.get("glasses", []), s.get("player"), s.get("fam")
            if pl and fm and len(g) == 3 and not any(x["selected"] for x in g):
                try:
                    plan = suggest([x["alcohol"] for x in g], s.get("hand") or [], pl, fm, top=1,
                                   rules=s.get("fam_active") or ())[0]
                    lines.append("    建議: " + describe(plan).replace("\n", " ; "))
                except Exception as e:
                    lines.append(f"    建議失敗: {e}")
            with open(self._file(), "a", encoding="utf-8") as f:
                f.write("\n".join(lines) + "\n")
        except Exception:
            pass
