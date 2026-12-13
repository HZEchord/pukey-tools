//! What the window shows, as plain data (built from the game state; no drawing here).
use crate::advisor::{self, card_name, drink_card, fam_rule, Card};
use crate::board::State;
use std::time::Instant;

pub const FG: u32 = 0xf2e6ea;
pub const DIM: u32 = 0x8f7c84;
pub const HOT: u32 = 0xff6b81;
pub const SAFE: u32 = 0x7bd88f;

#[derive(Clone, Default, PartialEq)]
pub struct Cup { pub name: String, pub alc: String, pub color: u32, pub tag: String }

#[derive(Clone, Default, PartialEq)]
pub struct View {
    pub status: String,
    pub cups: Vec<Cup>,
    pub extra: String,
    pub margin: String,
    pub famrule: String,
    pub hand: Vec<(String, bool)>, // (text, usable)
    pub advice: String,
}

/// Things remembered between refreshes (which trick was just proposed, when a bell was played).
#[derive(Default)]
pub struct Logic {
    last_sug: Option<Vec<i32>>,
    sug_turn: Option<i32>,
    pending: Vec<i32>,
    bells: Option<usize>,
    bell_played: Option<(i32, Instant)>,
    cache: Option<(State, Vec<i32>, String)>,
}

fn signed(v: i32) -> String { format!("{:+}", v) }

impl Logic {
    /// Rules in force right now: the game's "current trick" slot, or a trick proposed during this
    /// very turn (so the advice shown during the proposal dialog is already for that rule).
    fn rules(&mut self, s: &State) -> Vec<i32> {
        if self.last_sug.as_ref() != Some(&s.fam_rules) {
            if self.last_sug.is_some() { self.sug_turn = Some(s.turn); }
            self.last_sug = Some(s.fam_rules.clone());
        }
        self.pending.clear();
        if s.fam_active.is_empty() && !s.fam_rules.is_empty() && self.sug_turn == Some(s.turn) {
            self.pending = s.fam_rules.clone();
            return s.fam_rules.clone();
        }
        s.fam_active.clone()
    }

    /// After a Madness Bell is played: say whether it worked (GA SelectGlassTwice_Fam turns active
    /// within about a second on success and never on failure).
    fn bell(&mut self, s: &State, hand: &[Card], values: &[i32], fam: (i32, i32)) -> String {
        let bells = hand.iter().filter(|c| c.id == 5).count();
        let prev = self.bells.replace(bells);
        if prev.map_or(false, |p| bells < p) && values.len() == 3 { self.bell_played = Some((s.turn, Instant::now())); }
        let worked = s.abilities.iter().any(|a| a == "SelectGlassTwice_Fam");
        let played = self.bell_played.filter(|p| p.0 == s.turn && values.len() == 3);
        if !worked && played.is_none() { return String::new(); }
        let d = advisor::passive_delta(hand);
        let i = (0..values.len()).min_by_key(|&k| values[k]).unwrap_or(0);
        let txt = if worked {
            let rest: i32 = values.iter().sum::<i32>() - values[i];
            let over = fam.0 + rest - fam.1;
            let tail = if over > 0 { format!("，灌倒{}", if over >= 10 { "（過度灌醉）" } else { "" }) } else { String::new() };
            format!("錯亂之鐘：有效，法姆會喝剩下兩杯\n建議：喝杯{} → 你 {}、法姆 +{}{}", i + 1, signed(values[i] + d), rest, tail)
        } else if played.map_or(false, |p| p.1.elapsed().as_secs_f64() < 1.5) {
            return "錯亂之鐘：判定中…".into();
        } else {
            let rest: Vec<i32> = values.iter().enumerate().filter(|(k, _)| *k != i).map(|(_, v)| *v).collect();
            format!("錯亂之鐘：失敗，法姆只喝一杯（隨機）\n建議：喝杯{} → 你 {}、法姆 +{} 或 +{}", i + 1, signed(values[i] + d), rest[0], rest[1])
        };
        txt.replace('-', "−")
    }

    pub fn build(&mut self, s: Option<&State>, error: Option<&str>, stale_secs: f64) -> View {
        let mut v = View::default();
        v.status = match (error, s) {
            (Some(e), _) => format!("等待遊戲：{}", e),
            (None, None) => "正在連接遊戲…".into(),
            (None, Some(s)) if !s.in_game => "已連接，目前不在對決中".into(),
            (None, Some(s)) => {
                let f = |n: &str, x: Option<(i32, i32)>| x.map_or(format!("{} ?", n), |(c, m)| format!("{} {}/{}", n, c, m));
                format!("回合 {}   {}   {}", s.turn, f("你", s.player), f("法姆", s.fam))
            }
        };
        if stale_secs > 3.0 && error.is_none() { v.status = format!("資料已停住 {:.0} 秒，重新連線中…", stale_secs); }
        let Some(s) = s else { return v };
        for g in s.glasses.iter().take(3) {
            let mut flags = Vec::new();
            if g.selected { flags.push("已選".to_string()); }
            if g.alcohol != g.default { flags.push(format!("原 {}", g.default)); }
            if let Some(c) = drink_card(g.id) { flags.push(format!("得 {}", card_name(c))); }
            v.cups.push(Cup { name: g.name.clone(), alc: g.alcohol.to_string(), tag: flags.join(" · "),
                              color: if g.alcohol <= 0 { SAFE } else if g.alcohol >= 7 { HOT } else { FG } });
        }
        if !s.deck.is_empty() {
            let mut counts: Vec<(String, u32)> = Vec::new();
            for (n, a) in &s.deck {
                let k = format!("{}({})", n, a);
                match counts.iter_mut().find(|c| c.0 == k) { Some(c) => c.1 += 1, None => counts.push((k, 1)) }
            }
            v.extra = format!("牌組剩餘：{}", counts.iter().map(|(k, n)| format!("{}×{}", k, n)).collect::<Vec<_>>().join("、"));
        }
        let (Some(pl), Some(fam)) = (s.player, s.fam) else { return v };
        if !s.in_game { return v; }
        let rules = self.rules(s);
        v.margin = advisor::margin_text(pl.0, pl.1, fam.0, fam.1, &rules);
        let left = 3 - s.fam_gauge;
        v.famrule = if left > 0 { format!("距離法姆下個把戲：還差 {} 杯", left) } else { "法姆即將發動把戲".into() };
        let raw: Vec<Card> = s.hand.iter().map(|c| c.card.clone()).collect();
        let hand = advisor::with_levels(&raw, pl.0, pl.1, &rules);
        for c in &hand {
            let (ok, why) = advisor::usable(c, pl.0, pl.1, &rules);
            let name = format!("{} Lv{}", card_name(c.id), c.rank);
            v.hand.push((if ok { name } else { format!("{}（{}）", name, why) }, ok));
        }
        let glasses: Vec<_> = s.glasses.iter().take(3).collect();
        if glasses.len() < 2 || glasses.iter().any(|g| g.selected) { return v; }
        let values: Vec<i32> = glasses.iter().map(|g| g.alcohol).collect();
        let bell = self.bell(s, &hand, &values, fam);
        if !bell.is_empty() { self.cache = None; v.advice = bell; return v; }
        // only recompute when something that matters changed
        let mut key = s.clone();
        key.deck.clear(); key.abilities.clear(); key.phase = 0; key.fam_gauge = 0;
        if let Some((k, r, a)) = &self.cache { if *k == key && *r == rules { v.advice = a.clone(); return v; } }
        let mut lines: Vec<String> = advisor::suggest(&values, &hand, pl.0, pl.1, fam.0, fam.1, 2, &rules).iter().enumerate()
            .map(|(i, p)| format!("{}{}", if i == 0 { "建議：" } else if p.is_steady { "穩健：" } else { "次選：" }, advisor::describe(p))).collect();
        // glasses of equal strength differ only in the card they give: point out the better one
        const ORDER: [i32; 7] = [4, 8, 5, 6, 9, 7, 10]; // provisional preference, best first
        let rank = |c: Option<i32>| c.and_then(|c| ORDER.iter().position(|&o| o == c)).unwrap_or(99);
        let mut groups: Vec<((i32, i32), Vec<(usize, Option<i32>)>)> = Vec::new();
        for (n, g) in glasses.iter().enumerate() {
            let k = (g.alcohol, g.base);
            match groups.iter_mut().find(|x| x.0 == k) { Some(x) => x.1.push((n, drink_card(g.id))), None => groups.push((k, vec![(n, drink_card(g.id))])) }
        }
        for ((alc, _), mem) in &groups {
            if mem.len() > 1 && mem.iter().any(|m| m.1 != mem[0].1) {
                let best = mem.iter().min_by_key(|m| rank(m.1)).unwrap();
                lines.push(format!("同濃度（{}）的杯{}：喝杯{} 可得「{}」", signed(*alc),
                    mem.iter().map(|m| (m.0 + 1).to_string()).collect::<Vec<_>>().join("、"), best.0 + 1, best.1.map_or("?", card_name)));
            }
        }
        let d = advisor::passive_delta(&hand);
        if d != 0 { lines.push(format!("（手牌的被動卡：你每喝一杯 {}）", signed(d))); }
        if !self.pending.is_empty() {
            lines.push(format!("（已套用提案中的把戲：{}）", self.pending.iter().map(|&r| fam_rule(r).0).collect::<Vec<_>>().join("、")));
        }
        lines.push("（假設法姆隨機選杯）".into());
        v.advice = lines.join("\n");
        self.cache = Some((key, rules, v.advice.clone()));
        v
    }
}
