"""Always-on-top helper window showing the three covered glasses (read-only memory reader)."""
import threading
import time
import tkinter as tk

import json
import os
import sys
from pathlib import Path

from duellog import DuelLog
from advisor import DRINK_CARD, FAM_RULES, CARD_NAMES, describe, margin_text, passive_delta, suggest, usable, with_levels
from audio import BackgroundMuter
from board import Board

BG, FG, DIM, HOT, SAFE = "#1b1418", "#f2e6ea", "#8f7c84", "#ff6b81", "#7bd88f"
REFRESH = 0.1
SETTINGS = (Path(os.environ.get("LOCALAPPDATA", ".")) / "PukeyOverlay" if getattr(sys, "frozen", False)
            else Path(__file__).resolve().parent.parent / "data") / "settings.json"


def load_settings():
    try:
        return json.loads(SETTINGS.read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_settings(d):
    try:
        SETTINGS.parent.mkdir(parents=True, exist_ok=True)
        SETTINGS.write_text(json.dumps(d), encoding="utf-8")
    except Exception:
        pass


def color_for(alc):
    if alc <= 0:
        return SAFE
    if alc >= 7:
        return HOT
    return FG


def log_error(where, e):
    """Append unexpected errors to a small log next to the settings (kept under 200 KB)."""
    try:
        import traceback
        path = str(SETTINGS.parent / "overlay_error.log")
        if os.path.exists(path) and os.path.getsize(path) > 200_000:
            os.remove(path)
        with open(path, "a", encoding="utf-8") as f:
            f.write(time.strftime("%H:%M:%S ") + where + ": " + "".join(traceback.format_exception(e))[-1500:] + "\n")
    except Exception:
        pass


class Overlay:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Pukey 牌底")
        self.root.configure(bg=BG)
        self.root.attributes("-topmost", True)
        self.root.attributes("-alpha", 0.92)
        self.root.geometry("+40+40")
        top = tk.Frame(self.root, bg=BG)
        top.pack(fill="x", padx=10, pady=(8, 2))
        self.status = tk.Label(top, text="正在連接遊戲…（約 15 秒）", bg=BG, fg=DIM,
                               font=("Microsoft JhengHei UI", 10))
        self.status.pack(side="left")
        self.top = top
        self.cups = tk.Frame(self.root, bg=BG)
        self.cups.pack(padx=10, pady=4)
        self.cup_labels = []
        for i in range(3):
            f = tk.Frame(self.cups, bg="#2a2026", padx=10, pady=6)
            f.grid(row=0, column=i, padx=4)
            name = tk.Label(f, text="—", bg="#2a2026", fg=FG, font=("Microsoft JhengHei UI", 11, "bold"))
            alc = tk.Label(f, text="", bg="#2a2026", fg=FG, font=("Consolas", 22, "bold"))
            tag = tk.Label(f, text="", bg="#2a2026", fg=DIM, font=("Microsoft JhengHei UI", 9))
            name.pack()
            alc.pack()
            tag.pack()
            self.cup_labels.append((name, alc, tag))
        self.extra = tk.Label(self.root, text="", bg=BG, fg=DIM, justify="left", wraplength=420,
                              font=("Microsoft JhengHei UI", 9))
        self.extra.pack(anchor="w", padx=10, pady=(2, 2))
        self.margin = tk.Label(self.root, text="", bg=BG, fg=FG, justify="left", wraplength=420,
                               font=("Microsoft JhengHei UI", 9))
        self.margin.pack(anchor="w", padx=10, pady=(2, 0))
        self.famrule = tk.Label(self.root, text="", bg=BG, fg=HOT, justify="left", wraplength=420,
                                font=("Microsoft JhengHei UI", 9))
        self.famrule.pack(anchor="w", padx=10, pady=(2, 0))
        # one Text widget so each card can have its own colour (red = not enough alcohol yet)
        self.hand = tk.Text(self.root, bg=BG, fg=FG, height=1, width=52, wrap="word", bd=0,
                            highlightthickness=0, font=("Microsoft JhengHei UI", 9), cursor="arrow")
        self.hand.tag_configure("no", foreground=HOT)
        self.hand.tag_configure("dim", foreground=DIM)
        self.hand.configure(state="disabled")
        self.hand.pack(anchor="w", padx=10, pady=(2, 2))
        self._hand_key = None
        self.advice = tk.Label(self.root, text="", bg=BG, fg=SAFE, justify="left", wraplength=420,
                               font=("Microsoft JhengHei UI", 10, "bold"))
        self.advice.pack(anchor="w", padx=10, pady=(2, 8))
        self._advice_key = None
        self.settings = load_settings()
        self.muter = BackgroundMuter()
        self.muter.enabled = bool(self.settings.get("mute_in_background"))
        self.mute_var = tk.BooleanVar(value=self.muter.enabled)
        tk.Checkbutton(self.top, text="背景靜音", variable=self.mute_var, command=self.on_mute_toggle,
                       bg=BG, fg=DIM, selectcolor=BG, activebackground=BG, activeforeground=FG, bd=0, pady=0,
                       font=("Microsoft JhengHei UI", 9)).pack(side="right", padx=(12, 0))
        # opt-in duel log (off by default): lets a player send what the tool read to someone else
        self.duel_log = DuelLog(SETTINGS.parent / "logs")
        self.duel_log.enabled = bool(self.settings.get("duel_log"))
        self.log_var = tk.BooleanVar(value=self.duel_log.enabled)
        folder = tk.Label(self.top, text="開啟", bg=BG, fg=DIM, cursor="hand2", font=("Microsoft JhengHei UI", 9, "underline"))
        folder.pack(side="right", padx=(2, 0))
        folder.bind("<Button-1>", lambda e: self.open_log_folder())
        tk.Checkbutton(self.top, text="對局記錄", variable=self.log_var, command=self.on_log_toggle,
                       bg=BG, fg=DIM, selectcolor=BG, activebackground=BG, activeforeground=FG, bd=0, pady=0,
                       font=("Microsoft JhengHei UI", 9)).pack(side="right", padx=(8, 0))
        self._closing = False
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.audio_thread = threading.Thread(target=self.audio_worker, daemon=True)
        self.audio_thread.start()
        self.state = None
        self.error = None
        threading.Thread(target=self.worker, daemon=True).start()
        self.root.after(200, self.redraw)

    def on_log_toggle(self):
        self.duel_log.enabled = self.log_var.get()
        self.settings["duel_log"] = self.duel_log.enabled
        save_settings(self.settings)

    def open_log_folder(self):
        try:
            self.duel_log.folder.mkdir(parents=True, exist_ok=True)
            os.startfile(str(self.duel_log.folder))
        except Exception as e:
            log_error("open folder", e)

    def on_mute_toggle(self):
        self.muter.enabled = self.mute_var.get()
        self.settings["mute_in_background"] = self.muter.enabled
        save_settings(self.settings)

    def audio_worker(self):
        # all Core Audio calls stay on this one thread
        while not self._closing:
            try:
                self.muter.tick()
            except Exception:
                pass
            time.sleep(0.25)
        try:
            self.muter.restore()  # never leave the game muted after the tool closes
        except Exception:
            pass

    def on_close(self):
        self._closing = True
        self.audio_thread.join(timeout=2)
        self.root.destroy()

    def worker(self):
        board = None
        while True:
            try:
                if board is None:
                    board = Board()
                self.state, self.error = board.snapshot(), None
                self.last_ok = time.monotonic()
                self.duel_log.update(self.state)
            except Exception as e:
                # Only reconnect from scratch when the game process is gone; transient read
                # errors (glasses being destroyed between rounds) just skip this tick.
                try:
                    gone = board is None or not board.u.p.read(board.u.p.base, 2)
                except Exception:
                    gone = True
                # a read error that keeps repeating would leave stale data on screen: start over
                if not gone and time.monotonic() - getattr(self, "last_ok", 0) > 3:
                    gone = True
                    log_error("snapshot", e)
                if gone:
                    self.error, board = str(e), None
                    time.sleep(2)
            time.sleep(REFRESH)

    def redraw(self):
        # whatever goes wrong while drawing, keep the refresh loop alive
        try:
            self._redraw()
        except Exception as e:
            log_error("redraw", e)
        stale = time.monotonic() - getattr(self, "last_ok", time.monotonic())
        if stale > 3 and not self.error:
            self.status.config(text=f"資料已停住 {stale:.0f} 秒，重新連線中…")
        self.root.after(100, self.redraw)

    def _redraw(self):
        s = self.state
        if self.error:
            self.status.config(text=f"等待遊戲：{self.error}")
        elif s is None:
            pass
        elif not s["in_game"]:
            self.status.config(text="已連接，目前不在對決中")
        else:
            pl, fam = s["player"], s["fam"]
            ptxt = f"你 {pl['current']}/{pl['max']}" if pl else "你 ?"
            ftxt = f"法姆 {fam['current']}/{fam['max']}" if fam else "法姆 ?"
            self.status.config(text=f"回合 {s.get('turn')}   {ptxt}   {ftxt}")
        glasses = (s or {}).get("glasses", [])[:3]
        for i, (name, alc, tag) in enumerate(self.cup_labels):
            if i < len(glasses):
                g = glasses[i]
                name.config(text=g["name"])
                alc.config(text=str(g["alcohol"]), fg=color_for(g["alcohol"]))
                flags = []
                if g["selected"]:
                    flags.append("已選")
                if g["alcohol"] != g["default"]:
                    flags.append(f"原 {g['default']}")
                if g.get("id") in DRINK_CARD:   # the card you get for drinking this glass
                    flags.append("得 " + CARD_NAMES.get(DRINK_CARD[g["id"]], "?"))
                tag.config(text=" · ".join(flags))
            else:
                name.config(text="—")
                alc.config(text="")
                tag.config(text="")
        deck = (s or {}).get("deck", [])
        if deck:
            counts = {}
            for d in deck:
                k = f"{d['name']}({d['alcohol']})"
                counts[k] = counts.get(k, 0) + 1
            self.extra.config(text="牌組剩餘：" + "、".join(f"{k}×{v}" for k, v in counts.items()))
        else:
            self.extra.config(text="")
        self.draw_hand_and_advice(s)

    def rules_for_this_deal(self, s):
        """Rules in force right now: the game's own "current trick" slot, which is filled only from
        the moment a trick is accepted until that deal is over (see Board.snapshot)."""
        active = tuple(s.get("fam_active") or ())
        # A trick that has just been proposed (the "last suggested" slot changed during this turn)
        # but is not accepted yet: count it already, so the advice on screen during the proposal
        # dialog is for the rule you are about to play under. Stale suggestions from earlier turns
        # are ignored because the change is tied to the turn it happened in.
        sug, turn = tuple(s.get("fam_rules") or ()), s.get("turn")
        if sug != getattr(self, "_last_sug", None):
            if getattr(self, "_last_sug", None) is not None:
                self._sug_turn = turn
            self._last_sug = sug
        self.pending_rules = ()
        if not active and sug and getattr(self, "_sug_turn", None) == turn:
            self.pending_rules = sug
            return sug
        return active

    def set_hand(self, parts):
        """parts: list of (text, tag); tag "no" paints the card in the warning colour."""
        key = tuple(parts)
        if key == self._hand_key:
            return
        self._hand_key = key
        t = self.hand
        t.configure(state="normal")
        t.delete("1.0", "end")
        if parts:
            t.insert("end", "手牌：", "dim")
            for i, (text, tag) in enumerate(parts):
                if i:
                    t.insert("end", "、", "dim")
                t.insert("end", text, tag)
        total = sum(len(x) for x, _ in parts) + 3 + len(parts)
        t.configure(height=max(1, -(-total // 26)), state="disabled")  # ~26 CJK chars per line

    def draw_hand_and_advice(self, s):
        if not s or not s.get("in_game") or not s.get("player") or not s.get("fam"):
            self.set_hand([])
            self.advice.config(text="")
            self.margin.config(text="")
            self.famrule.config(text="")
            return
        pl, fam = s["player"], s["fam"]
        rules = self.rules_for_this_deal(s)
        self.margin.config(text=margin_text(pl, fam, rules))
        left = 3 - (s.get("fam_gauge") or 0)  # Fam rewrites a rule once the gauge reaches 3
        self.famrule.config(text=f"距離法姆下個把戲：還差 {left} 杯" if left > 0 else "法姆即將發動把戲")
        hand = with_levels(s.get("hand") or [], pl["current"], pl["max"], rules)
        parts = []
        for c in hand:
            ok, why = usable(c, pl["current"], pl["max"], rules)
            name = f"{CARD_NAMES.get(c['id'], c['id'])} Lv{c['rank']}"
            parts.append((name if ok else f"{name}（{why}）", "" if ok else "no"))
        self.set_hand(parts)
        glasses = [g for g in s.get("glasses", [])[:3]]
        if len(glasses) < 2 or any(g["selected"] for g in glasses):
            self.advice.config(text="")
            return
        values = [g["alcohol"] for g in glasses]
        bell = self.bell_text(s, hand, values, pl, fam)
        if bell:
            self._advice_key = None
            self.advice.config(text=bell)
            return
        opened = any(g.get("opened") for g in glasses)
        key = (tuple(values), tuple(g.get("id") for g in glasses), opened, tuple((c["id"], c["rank"]) for c in hand), rules,
               pl["current"], pl["max"], fam["current"], fam["max"])
        if key != self._advice_key:  # only recompute when something changed
            self._advice_key = key
            try:
                plans = suggest(values, hand, pl, fam, top=2, rules=rules, opened=opened, bases=[g.get("base", g["alcohol"]) for g in glasses])
                lines = [("建議：" if i == 0 else "穩健：" if p.get("kind") == "steady" else "次選：") + describe(p)
                         for i, p in enumerate(plans)]
                # glasses of equal strength are the same to drink, except for the card they give
                # (one special card per special drink): point out the one with the better card
                ORDER = [4, 8, 5, 6, 9, 7, 10]                  # provisional preference, best first
                groups = {}
                for n, g in enumerate(glasses):
                    if not g.get("selected"):
                        groups.setdefault((g["alcohol"], g.get("base", g["alcohol"])), []).append((n, DRINK_CARD.get(g.get("id"))))
                for (alc, _), mem in groups.items():
                    if len(mem) > 1 and len({c for _, c in mem}) > 1:
                        best = min(mem, key=lambda m: ORDER.index(m[1]) if m[1] in ORDER else 99)
                        lines.append("同濃度（%+d）的杯%s：喝杯%d 可得「%s」" % (
                            alc, "、".join(str(n + 1) for n, _ in mem), best[0] + 1, CARD_NAMES.get(best[1], "?")))
                d = passive_delta(hand)
                note = (f"（手牌的被動卡：你每喝一杯 {d:+d}）\n" if d else "") + ("（已套用提案中的把戲：" + "、".join(FAM_RULES.get(r, (str(r),))[0] for r in self.pending_rules) + "）\n" if getattr(self, "pending_rules", ()) else "") + "（假設法姆隨機選杯）"
                self.advice.config(text="\n".join(lines + [note]))
            except Exception as e:  # never let the advisor break the glass display
                self.advice.config(text=f"建議計算失敗：{e}")

    def bell_text(self, s, hand, values, pl, fam):
        """After a Madness Bell is played: say whether it worked (the game decides on play).
        Verified 2026-12-13: success -> GA SelectGlassTwice_Fam turns active within ~1 s and stays
        active until Fam picks; failure -> it never turns active."""
        import time
        bells = sum(1 for c in hand if c["id"] == 5)
        turn = s.get("turn")
        prev = getattr(self, "_bells", None)
        self._bells = bells
        if prev is not None and bells < prev and len(values) == 3:
            self._bell_played = (turn, time.monotonic())
        played = getattr(self, "_bell_played", None)
        worked = "SelectGlassTwice_Fam" in (s.get("abilities") or ())
        if not worked and (not played or played[0] != turn or len(values) != 3):
            return ""
        d = passive_delta(hand)
        if worked:
            i = min(range(len(values)), key=lambda k: values[k])
            rest = sum(values) - values[i]
            over = fam["current"] + rest - fam["max"]
            tail = "，灌倒" + ("（過度灌醉）" if over >= 10 else "") if over > 0 else ""
            return (f"錯亂之鐘：有效，法姆會喝剩下兩杯\n建議：喝杯{i + 1} → 你 {values[i] + d:+d}、法姆 +{rest}{tail}"
                    .replace("-", "−"))
        if time.monotonic() - played[1] < 1.5:
            return "錯亂之鐘：判定中…"
        i = min(range(len(values)), key=lambda k: values[k])
        rest = [v for k, v in enumerate(values) if k != i]
        return (f"錯亂之鐘：失敗，法姆只喝一杯（隨機）\n建議：喝杯{i + 1} → 你 {values[i] + d:+d}、法姆 +{rest[0]} 或 +{rest[1]}"
                .replace("-", "−"))

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    Overlay().run()
