//! Port of scripts/advisor.py: best trick-card sequence for the current turn.
//! Pure functions, no memory access. Kept line-for-line comparable with the Python version;
//! `PukeyOverlay --advise-test` is checked against it on random positions (scripts/rs_compare.py).
use std::collections::{HashMap, HashSet};

pub const WATER: i32 = -3;
pub const SPIRITUS: i32 = 9;
pub const WIN: f64 = 1000.0;
pub const LOSE: f64 = -1000.0;
const BLESS_MULT: [i32; 4] = [2, 3, 4, 5];
const BELL_FAIL: [f64; 4] = [0.5, 0.3, 0.1, 0.0];
const TWOHAND_HALF: [f64; 4] = [0.0, 0.10, 0.25, 0.50];
const COOL_OFF: [(i32, i32); 4] = [(-8, -3), (-8, -2), (-8, -1), (-10, -1)];
pub const BRAIN_FOG: i32 = 9;
pub const EDICT: i32 = 13;
pub const FINAL_GLASS: i32 = 14;

pub fn card_name(id: i32) -> &'static str {
    match id {
        1 => "檢查", 2 => "雙手", 3 => "醒酒", 4 => "惡魔的祝福", 5 => "錯亂之鐘", 6 => "突破",
        7 => "禁藥", 8 => "天堂地獄", 9 => "嘔吐之吻", 10 => "重置槍擊",
        101..=104 => "惡魔肝臟", 201..=204 => "惡醉", _ => "?",
    }
}

/// Special card you get at the next draw for drinking this drink (DrinkID -> card id).
pub fn drink_card(drink_id: i32) -> Option<i32> {
    match drink_id { 50 => Some(8), 60 => Some(5), 70 => Some(9), 80 => Some(6), 90 => Some(4), 100 => Some(10), 110 => Some(7), _ => None }
}

/// Fam's rules by SkillItemID: (name, note).
pub fn fam_rule(id: i32) -> (&'static str, &'static str) {
    match id {
        1 => ("雙倍", "硬幣與濃度 ×2"), 2 => ("三倍", "硬幣與濃度 ×3"), 3 => ("醒酒水", "酒裡混入水 −3"),
        4 => ("地獄生命之水", "酒裡混入生命之水 9"), 5 => ("煉獄七杯", "特殊酒機率 ×2"),
        6 => ("亞斯塔祿龍舌蘭", "法姆醉意減半，混入亞斯塔祿龍舌蘭"), 7 => ("混沌把戲", "手牌隨機變化"),
        8 => ("殊死戰", "只剩濃度 5 以上的酒"), 9 => ("腦霧", "卡片所需醉意 +20"),
        11 => ("哈米吉多頓", "只剩水與生命之水"), 12 => ("限制", "本回合只能用隨機一種卡"),
        13 => ("惡魔諭令", "法姆喝酒反而降低醉意"), 14 => ("終杯宣告", "只能過度灌醉（上限 +10）打倒她"),
        15 => ("宿醉", "一張手牌變惡醉"), 16 => ("盲洗牌", "可用的卡翻面洗亂"),
        17 => ("法姆的祝福", "沒喝比法姆濃的酒，你的上限 −10"), 18 => ("禁止", "本回合隨機禁用手牌"),
        19 => ("把戲稅", "用卡要付硬幣"), _ => ("?", ""),
    }
}

#[derive(Clone, Debug, Default, PartialEq)]
pub struct Card {
    pub id: i32,
    pub rank: i32,
    pub owned: i32,
    pub reqs: Vec<i32>,
    pub req_mode: i32,
    pub sealed: bool,
}

#[derive(Clone, Debug)]
pub struct Plan {
    pub score: f64,
    pub win: f64,
    pub steady: f64,
    pub steps: Vec<String>,
    pub detail: Vec<(f64, i32, i32)>,
    pub cards: f64,
    pub branches: Vec<String>,
    pub is_steady: bool,
}

type Out = (f64, i32, i32, String);

/// Sum exactly like CPython 3.12+ `sum()` does for floats (Neumaier compensated summation),
/// so scores, tie-breaks and displayed averages match the Python advisor bit for bit.
fn psum<I: Iterator<Item = f64>>(it: I) -> f64 {
    let (mut r, mut c) = (0.0f64, 0.0f64);
    for x in it {
        let t = r + x;
        if r.abs() >= x.abs() { c += (r - t) + x; } else { c += (x - t) + r; }
        r = t;
    }
    if c.is_finite() { r + c } else { r }
}

fn lv(c: &Card) -> usize { (c.rank.clamp(1, 4) - 1) as usize }

fn thresholds(c: &Card, player_max: i32, rules: &[i32]) -> Vec<i32> {
    let mut r: Vec<i32> = c.reqs.clone();
    if c.req_mode == 1 { for x in r.iter_mut() { *x += player_max; } }
    if rules.contains(&BRAIN_FOG) { for x in r.iter_mut() { *x += 20; } }
    r
}

/// A card's level in battle: the highest owned level whose required alcohol you have reached.
pub fn effective_rank(c: &Card, p_cur: i32, p_max: i32, rules: &[i32]) -> i32 {
    let owned = c.owned.clamp(1, 4) as usize;
    let mut lvl = 1;
    for (i, r) in thresholds(c, p_max, rules).iter().take(owned).enumerate() {
        if p_cur >= *r { lvl = i as i32 + 1; }
    }
    lvl
}

pub fn with_levels(hand: &[Card], p_cur: i32, p_max: i32, rules: &[i32]) -> Vec<Card> {
    hand.iter().map(|c| { let mut d = c.clone(); d.rank = effective_rank(c, p_cur, p_max, rules); d }).collect()
}

/// Can this card be played right now? (ok, reason)
pub fn usable(c: &Card, p_cur: i32, p_max: i32, rules: &[i32]) -> (bool, String) {
    if c.sealed { return (false, "被封印".into()); }
    let r = thresholds(c, p_max, rules);
    if r.is_empty() { return (true, String::new()); }
    (p_cur >= r[0], format!("需醉意 {}", r[0]))
}

/// Fam picks one of the remaining glasses uniformly at random (confirmed from the game's script).
fn fam_picks(g: &[i32], taken: &[usize]) -> Vec<(f64, i32)> {
    let free: Vec<usize> = (0..g.len()).filter(|k| !taken.contains(k)).collect();
    if free.is_empty() { return vec![(1.0, 0)]; }
    let pr = 1.0 / free.len() as f64;
    free.iter().map(|&k| (pr, g[k])).collect()
}

fn score(p_cur: i32, p_max: i32, f_cur: i32, f_max: i32, p_gain: i32, f_gain: i32, rules: &[i32]) -> f64 {
    if p_cur + p_gain > p_max { return LOSE; }
    let f_gain = if rules.contains(&EDICT) { -f_gain } else { f_gain };
    let over = f_cur + f_gain - f_max;
    if over >= 10 { return WIN + 50.0; }
    if over > 0 {
        if rules.contains(&FINAL_GLASS) { return ((f_max - 6 - f_cur) - p_gain) as f64; }
        return WIN;
    }
    (f_gain - p_gain) as f64
}

/// Per-glass change to YOUR gain from passive cards in hand (惡醉 +1..+4, 惡魔肝臟 −1..−4).
pub fn passive_delta(hand: &[Card]) -> i32 {
    hand.iter().map(|c| match c.id { 201..=204 => c.id - 200, 101..=104 => -(c.id - 100), _ => 0 }).sum()
}

fn outcomes(terminal: Option<i32>, card: Option<&Card>, g: &[i32], delta: i32) -> Vec<Vec<Out>> {
    let n = g.len();
    let me: Vec<i32> = g.iter().map(|&v| if v < 0 { v + delta.max(0) } else { (v + delta).max(0) }).collect();
    let mut res = Vec::new();
    match terminal {
        None | Some(9) => for i in 0..n {
            res.push(fam_picks(g, &[i]).into_iter().map(|(pr, f)| if terminal == Some(9) {
                (pr, 0, f + me[i], format!("喝杯{}（醉意推給法姆，手牌會清空）", i + 1))
            } else { (pr, me[i], f, format!("喝杯{}", i + 1)) }).collect());
        },
        Some(2) if n >= 2 => {
            let half = TWOHAND_HALF[lv(card.unwrap())];
            for i in 0..n { for j in i + 1..n {
                let mine = me[i] + me[j];
                let f = (0..n).filter(|&k| k != i && k != j).map(|k| g[k]).next().unwrap_or(0);
                let mut outs = vec![(1.0 - half, mine, f, format!("雙手喝杯{}+杯{}", i + 1, j + 1))];
                if half != 0.0 {
                    outs.push((half, if mine > 0 { mine / 2 } else { mine }, f, format!("雙手喝杯{}+杯{}（減半）", i + 1, j + 1)));
                }
                res.push(outs);
            } }
        }
        Some(5) => {
            let fail = BELL_FAIL[lv(card.unwrap())];
            for i in 0..n {
                let rest: i32 = (0..n).filter(|&j| j != i).map(|j| g[j]).sum();
                let mut outs = vec![(1.0 - fail, me[i], rest, format!("喝杯{}，法姆喝另外兩杯", i + 1))];
                if fail != 0.0 && n > 1 {
                    for (pr, f) in fam_picks(g, &[i]) { outs.push((fail * pr, me[i], f, format!("喝杯{}（鐘失敗）", i + 1))); }
                }
                res.push(outs);
            }
        }
        Some(6) => for i in 0..n {
            res.push(fam_picks(g, &[i]).into_iter().map(|(pr, f)| (pr, 0, f, format!("砸碎杯{}，自己不喝", i + 1))).collect());
        },
        _ => {}
    }
    res
}

type Variant = (Vec<i32>, i32, i32, Vec<String>, f64);

fn pre_variants(cards: &[&Card], g: &[i32], cur: i32, mx: i32, steps: &[String], prob: f64, out: &mut Vec<Variant>) {
    let Some((c, rest)) = cards.split_first() else {
        out.push((g.to_vec(), cur, mx, steps.to_vec(), prob));
        return;
    };
    let l = lv(c);
    let with = |s: String| { let mut v = steps.to_vec(); v.push(s); v };
    match c.id {
        4 => for i in 0..g.len() {
            let mut g2 = g.to_vec();
            g2[i] *= BLESS_MULT[l];
            pre_variants(rest, &g2, cur, mx, &with(format!("惡魔的祝福→杯{}（×{}）", i + 1, BLESS_MULT[l])), prob, out);
        },
        8 => for i in 0..g.len() {
            for (val, label) in [(WATER, "水"), (SPIRITUS, "生命之水")] {
                let mut g2 = g.to_vec();
                g2[i] = val;
                if l == 0 {
                    pre_variants(rest, &g2, cur, mx, &with(format!("天堂地獄→杯{}（擲硬幣）", i + 1)), prob * 0.5, out);
                } else {
                    pre_variants(rest, &g2, cur, mx, &with(format!("天堂地獄→杯{}看準變{}", i + 1, label)), prob, out);
                }
            }
        },
        3 => {
            let (dc, dm) = COOL_OFF[l];
            pre_variants(rest, g, (cur + dc).max(0), mx + dm, &with(format!("醒酒（醉意{}、上限{}）", dc, dm)), prob, out);
        }
        _ => {}
    }
}

fn permutations(n: usize) -> Vec<Vec<usize>> {
    fn rec(n: usize, cur: &mut Vec<usize>, out: &mut Vec<Vec<usize>>) {
        if cur.len() == n { out.push(cur.clone()); return; }
        for i in 0..n { if !cur.contains(&i) { cur.push(i); rec(n, cur, out); cur.pop(); } }
    }
    let mut out = Vec::new();
    rec(n, &mut Vec::new(), &mut out);
    out
}

#[derive(Hash, PartialEq, Eq, Clone)]
enum Key { Plan(Vec<String>, i32, i32, usize), Adaptive(Vec<String>) }

/// Best plans, best first. `glass_values`: alcohol of each glass left→right.
pub fn suggest(glass_values: &[i32], hand: &[Card], p_cur: i32, p_max: i32, f_cur: i32, f_max: i32, top: usize, rules: &[i32]) -> Vec<Plan> {
    let hand = with_levels(hand, p_cur, p_max, rules);
    let delta = passive_delta(&hand);
    let playable: Vec<&Card> = hand.iter().filter(|c| usable(c, p_cur, p_max, rules).0).collect();
    let pres: Vec<&Card> = playable.iter().copied().filter(|c| matches!(c.id, 3 | 4 | 8)).take(4).collect();
    let mut terms: Vec<Option<&Card>> = vec![None];
    let mut seen_t = HashSet::new();
    for c in &playable {
        if matches!(c.id, 2 | 5 | 6 | 9) && seen_t.insert((c.id, c.rank)) { terms.push(Some(c)); }
    }
    let mut seqs: Vec<Vec<&Card>> = Vec::new();
    let mut seen_seq = HashSet::new();
    for mask in 0..(1usize << pres.len()) {
        let sub: Vec<&Card> = pres.iter().enumerate().filter(|(i, _)| mask >> i & 1 == 1).map(|(_, c)| *c).collect();
        for order in permutations(sub.len()) {
            let sig: Vec<(i32, i32)> = order.iter().map(|&i| (sub[i].id, sub[i].rank)).collect();
            if seen_seq.insert(sig) { seqs.push(order.iter().map(|&i| sub[i]).collect()); }
        }
    }
    let sign = if rules.contains(&EDICT) { -1 } else { 1 };
    let mut plans: Vec<Plan> = Vec::new();
    let mut index: HashMap<Key, usize> = HashMap::new();
    for seq in &seqs {
        let mut vars = Vec::new();
        pre_variants(seq, glass_values, p_cur, p_max, &[], 1.0, &mut vars);
        for (g, cur, mx, steps, prob) in vars {
            // best follow-up for THIS coin result (you choose after seeing it)
            let mut best_here: Option<(f64, f64, f64, Vec<Out>, Vec<String>)> = None;
            for t in &terms {
                let tid = t.map(|c| c.id);
                for (k, outs) in outcomes(tid, *t, &g, delta).into_iter().enumerate() {
                    let sc: Vec<f64> = outs.iter().map(|(_, pg, fg, _)| score(cur, mx, f_cur, f_max, *pg, *fg, rules)).collect();
                    let ev = psum(outs.iter().zip(&sc).map(|(o, s)| o.0 * s));
                    let win = psum(outs.iter().zip(&sc).filter(|(_, s)| **s >= WIN).map(|(o, _)| o.0));
                    let steady = psum(outs.iter().map(|(pr, pg, fg, _)| pr * if cur + pg > mx { LOSE } else { (sign * fg - pg - (cur - p_cur)) as f64 }));
                    let mut tail: Vec<String> = Vec::new();
                    if let Some(id) = tid { tail.push(card_name(id).to_string()); }
                    tail.push(outs[0].3.clone());
                    let mut label = steps.clone();
                    label.extend(tail.iter().cloned());
                    let key = Key::Plan(label.clone(), tid.unwrap_or(-1), t.map(|c| c.rank).unwrap_or(0), k);
                    let ix = *index.entry(key).or_insert_with(|| {
                        plans.push(Plan { score: 0.0, win: 0.0, steady: 0.0, steps: label, detail: vec![],
                                          cards: steps.len() as f64 + if tid.is_some() { 1.0 } else { 0.0 }, branches: vec![], is_steady: false });
                        plans.len() - 1
                    });
                    let pl = &mut plans[ix];
                    pl.score += prob * ev; pl.win += prob * win; pl.steady += prob * steady;
                    pl.detail.extend(outs.iter().map(|(pr, pg, fg, _)| (prob * pr, *pg, sign * fg)));
                    if prob < 1.0 && best_here.as_ref().map_or(true, |b| ev > b.0) {
                        best_here = Some((ev, win, steady, outs, tail));
                    }
                }
            }
            if let Some((ev, win, steady, outs, tail)) = best_here {
                let seen: Vec<String> = (0..glass_values.len().min(g.len()))
                    .filter(|&i| glass_values[i] != g[i] && (g[i] == WATER || g[i] == SPIRITUS))
                    .map(|i| format!("杯{}變{}", i + 1, if g[i] == WATER { "水" } else { "生命之水" })).collect();
                let seen_res = if seen.is_empty() { "結果".to_string() } else { seen.join("、") };
                let ix = *index.entry(Key::Adaptive(steps.clone())).or_insert_with(|| {
                    let mut st = steps.clone(); st.push("看結果再決定".into());
                    plans.push(Plan { score: 0.0, win: 0.0, steady: 0.0, steps: st, detail: vec![], cards: steps.len() as f64 + 0.5, branches: vec![], is_steady: false });
                    plans.len() - 1
                });
                let pl = &mut plans[ix];
                pl.score += prob * ev; pl.win += prob * win; pl.steady += prob * steady;
                pl.detail.extend(outs.iter().map(|(pr, pg, fg, _)| (prob * pr, *pg, sign * fg)));
                pl.branches.push(format!("{} → {}", seen_res, tail.join(" → ")));
            }
        }
    }
    // best expected value; ties: fewer cards, then less alcohol for yourself
    let own = |d: &Plan| psum(d.detail.iter().map(|(pr, pg, _)| pr * *pg as f64));
    plans.sort_by(|a, b| b.score.partial_cmp(&a.score).unwrap()
        .then(a.cards.partial_cmp(&b.cards).unwrap())
        .then(own(a).partial_cmp(&own(b)).unwrap()));
    // drop plans that lead to exactly the same outcomes (mirror images), keep the first
    let mut seen = HashSet::new();
    let mut out: Vec<Plan> = Vec::new();
    for pl in plans {
        let mut d: Vec<(i64, i32, i32)> = pl.detail.iter().map(|(pr, pg, fg)| ((pr * 10000.0).round() as i64, *pg, *fg)).collect();
        d.sort();
        if seen.insert(((pl.cards * 2.0) as i64, d)) { out.push(pl); }
    }
    let mut best: Vec<Plan> = out.iter().take(top).cloned().collect();
    // also offer the safest trade (largest expected gap in your favour) when it is a different plan
    let mut si: Option<usize> = None;
    for (i, p) in out.iter().enumerate() {
        let better = match si { None => true, Some(j) => (p.steady, -p.cards) > (out[j].steady, -out[j].cards) };
        if better { si = Some(i); }
    }
    if let (Some(i), false) = (si, best.is_empty()) {
        if i != 0 && out[i].win < best[0].win {
            let mut s = out[i].clone(); s.is_steady = true;
            let rest: Vec<Plan> = best[1..].iter().take(top.saturating_sub(2)).cloned().collect();
            best = vec![best[0].clone(), s];
            best.extend(rest);
        }
    }
    best
}

fn fmt(x: f64) -> String { if (x - x.round_ties_even()).abs() < 0.05 { format!("{:.0}", x) } else { format!("{:.1}", x) } }
fn sg(x: f64) -> String { format!("{}{}", if x >= 0.0 { "+" } else { "−" }, fmt(x.abs())) }

/// Human summary of a plan (first line, then one indented line per coin branch).
pub fn describe(p: &Plan) -> String {
    let tot = { let t = psum(p.detail.iter().map(|d| d.0)); if t == 0.0 { 1.0 } else { t } };
    let ep = psum(p.detail.iter().map(|d| d.0 * d.1 as f64)) / tot;
    let ef = psum(p.detail.iter().map(|d| d.0 * d.2 as f64)) / tot;
    let mut fv: Vec<i32> = p.detail.iter().map(|d| d.2).collect(); fv.sort(); fv.dedup();
    let mut yv: Vec<i32> = p.detail.iter().map(|d| d.1).collect(); yv.sort(); yv.dedup();
    let fam = if fv.len() > 1 { format!("平均 {}（{}～{}）", sg(ef), fv[0], fv[fv.len() - 1]) } else { sg(ef) };
    let you = if yv.len() == 1 { sg(ep) } else { format!("平均 {}", sg(ep)) };
    let mut tail = format!("→ 你 {}、法姆 {}", you, fam);
    if p.score >= WIN { tail += "（灌倒法姆）"; }
    else if p.win > 0.0 { tail += &format!("（{:.0}% 灌倒）", p.win * 100.0); }
    else if p.score <= LOSE { tail += "（你會倒）"; }
    let mut txt = format!("{} {}", p.steps.join(" → "), tail);
    for b in &p.branches { txt += "\n      "; txt += b; }
    txt
}

/// How much each side can still take, and the exchange ratio needed to win the race.
pub fn margin_text(p_cur: i32, p_max: i32, f_cur: i32, f_max: i32, rules: &[i32]) -> String {
    let you = p_max - p_cur;
    let mut need = f_max - f_cur + 1;
    if rules.contains(&FINAL_GLASS) { need += 9; }
    let mut txt = format!("你還能喝 {}，灌倒法姆還差 {}", you, need);
    if you > 0 && need > 0 { txt += &format!(" → 你每喝 1，她要喝 {:.1} 以上", need as f64 / you as f64); }
    txt
}
