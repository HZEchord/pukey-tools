//! Read the current duel state (glasses on the board, alcohol, hand, Fam's tricks). Read-only.
use crate::advisor::Card;
use crate::ue::{Ue, SUPER, UOBJ_FLAGS, UOBJ_OUTER};
use std::collections::HashMap;
use std::time::Instant;

pub fn drink_name(id: i32) -> String {
    match id {
        10 => "地獄香艾酒", 20 => "地獄龍舌蘭", 30 => "水", 40 => "地獄生命之水", 50 => "路西法苦艾酒",
        60 => "貝爾菲格蜜酒", 70 => "阿斯摩太杏酒", 80 => "撒旦伏特加", 90 => "瑪門橙酒",
        100 => "巨靈阿夸維特", 110 => "別西卜波本", 120 => "亞斯塔祿龍舌蘭",
        _ => return format!("ID {}", id),
    }.to_string()
}

#[derive(Clone, Debug, PartialEq)]
pub struct Glass {
    pub id: i32,
    pub name: String,
    pub alcohol: i32,
    pub base: i32,
    pub mult: f32,
    pub default: i32,
    pub x: f64,
    pub opened: bool,
    pub selected: bool,
}

#[derive(Clone, Debug, PartialEq)]
pub struct HandCard { pub card: Card, pub facedown: bool }

#[derive(Clone, Debug, Default, PartialEq)]
pub struct State {
    pub in_game: bool,
    pub glasses: Vec<Glass>,
    pub deck: Vec<(String, i32)>,
    pub player: Option<(i32, i32)>,
    pub fam: Option<(i32, i32)>,
    pub turn: i32,
    pub phase: i32,
    pub fam_rules: Vec<i32>,
    pub fam_gauge: i32,
    pub fam_active: Vec<i32>,
    pub hand: Vec<HandCard>,
    pub abilities: Vec<String>,
}

struct Off {
    glass_drink: u64, glass_known_p: u64, glass_selected: u64, root: u64, relloc: u64,
    d_id: u64, d_alc: u64, d_default: u64,
    sub_deck: u64, sub_player: u64, sub_bartender: u64, sub_turn: u64, sub_phase: u64,
    st_cur: u64, st_max: u64, drinker_status: u64, sub_glass_handler: u64, handler_glasses: u64,
    prog_hand: u64, prog_ranks: u64, prog_rule: u64,
    card_id: u64, card_req_mode: u64, card_req: u64, card_sealed: u64, card_facedown: u64,
    sub_fam_rule: u64, sub_fam_rule2: u64, sub_fam_gauge: u64, sub_fam_current: u64, sub_fam_list: u64,
}

pub struct Board {
    pub u: Ue,
    o: Off,
    glass_class: u64, sub_class: u64, progress_class: u64,
    derives: HashMap<u64, bool>,
    ga_names: HashMap<u64, String>,
    glasses: Vec<u64>, subs: Vec<u64>, progs: Vec<u64>, abilities: Vec<(String, u64)>,
    last_scan: Option<Instant>,
}

const GA_ACTIVE: u64 = 0x388; // UGameplayAbility::bIsActive (from reflection, this build)

impl Board {
    pub fn new(mut u: Ue) -> Result<Board, String> {
        let names = ["BCS_Glass", "Actor", "SceneComponent", "BCS_DrinkDataAsset", "BCS_MainGameSubsystem",
                     "BCS_DrinkerStatusComponent", "BCS_Drinker", "BCS_GlassPlacementHandler",
                     "BCS_PlayerProgressSubsystem", "BCS_SkillItemDataAsset"];
        let cls = u.find_classes(&names);
        let mut get = |c: &str, p: &str| -> Result<u64, String> {
            let k = *cls.get(c).ok_or(format!("找不到類別 {}（遊戲版本可能不同）", c))?;
            u.prop_offset(k, p).ok_or(format!("找不到欄位 {}.{}（遊戲版本可能不同）", c, p))
        };
        let o = Off {
            glass_drink: get("BCS_Glass", "DrinkData")?, glass_known_p: get("BCS_Glass", "bIsKnownToPlayer")?,
            glass_selected: get("BCS_Glass", "SelectedBy")?, root: get("Actor", "RootComponent")?,
            relloc: get("SceneComponent", "RelativeLocation")?,
            d_id: get("BCS_DrinkDataAsset", "DrinkID")?, d_alc: get("BCS_DrinkDataAsset", "Alcohol")?,
            d_default: get("BCS_DrinkDataAsset", "DefaultAlcohol")?,
            sub_deck: get("BCS_MainGameSubsystem", "DrinkDeck")?, sub_player: get("BCS_MainGameSubsystem", "Player")?,
            sub_bartender: get("BCS_MainGameSubsystem", "Bartender")?, sub_turn: get("BCS_MainGameSubsystem", "CurrentTurn")?,
            sub_phase: get("BCS_MainGameSubsystem", "CurrentPhase")?,
            st_cur: get("BCS_DrinkerStatusComponent", "AlcoholCurrent")?, st_max: get("BCS_DrinkerStatusComponent", "AlcoholMax")?,
            drinker_status: get("BCS_Drinker", "DrinkerStatus")?,
            sub_glass_handler: get("BCS_MainGameSubsystem", "GlassPlacementHandler")?,
            handler_glasses: get("BCS_GlassPlacementHandler", "GlassesOnBoard")?,
            prog_hand: get("BCS_PlayerProgressSubsystem", "CurrentSkillItems")?,
            prog_ranks: get("BCS_PlayerProgressSubsystem", "SkillItemRanks")?,
            prog_rule: get("BCS_PlayerProgressSubsystem", "MainGameRule")?,
            card_id: get("BCS_SkillItemDataAsset", "SkillItemID")?,
            card_req_mode: get("BCS_SkillItemDataAsset", "RankRequiredAlcoholMode")?,
            card_req: get("BCS_SkillItemDataAsset", "RankRequiredAlcohol")?,
            card_sealed: get("BCS_SkillItemDataAsset", "bIsSealed")?, card_facedown: get("BCS_SkillItemDataAsset", "bIsFaceDown")?,
            sub_fam_rule: get("BCS_MainGameSubsystem", "LastSuggestedFamSkill")?,
            sub_fam_rule2: get("BCS_MainGameSubsystem", "LastSuggestedFamSkillPartner")?,
            sub_fam_gauge: get("BCS_MainGameSubsystem", "FamRuleGauge")?,
            sub_fam_current: get("BCS_MainGameSubsystem", "CurrentFamSkill")?,
            sub_fam_list: get("BCS_MainGameSubsystem", "CurrentFamSkills")?,
        };
        Ok(Board { glass_class: cls["BCS_Glass"], sub_class: cls["BCS_MainGameSubsystem"],
                   progress_class: cls["BCS_PlayerProgressSubsystem"], u, o,
                   derives: HashMap::new(), ga_names: HashMap::new(),
                   glasses: vec![], subs: vec![], progs: vec![], abilities: vec![], last_scan: None })
    }

    fn derives_glass(&mut self, cls: u64) -> bool {
        if let Some(&b) = self.derives.get(&cls) { return b; }
        let (mut c, mut ok, mut n) = (cls, false, 0);
        while self.u.p.valid_ptr(c) && n < 64 {
            if c == self.glass_class { ok = true; break; }
            c = self.u.p.u64(c + SUPER);
            n += 1;
        }
        self.derives.insert(cls, ok);
        ok
    }

    /// One pass over the object tables: glasses, subsystems, live GA_SkillEffect_* instances.
    fn rescan(&mut self) {
        let (mut glasses, mut subs, mut progs, mut abil) = (vec![], vec![], vec![], vec![]);
        for o in self.u.object_ptrs() {
            let Some(h) = self.u.p.read(o + UOBJ_FLAGS, 16).filter(|h| h.len() == 16) else { continue };
            let flags = u32::from_le_bytes(h[0..4].try_into().unwrap());
            let cls = u64::from_le_bytes(h[8..16].try_into().unwrap());
            if flags & 0x30 != 0 || !self.u.p.valid_ptr(cls) { continue; } // CDO / archetype
            if cls == self.sub_class { subs.push(o); }
            else if cls == self.progress_class { progs.push(o); }
            else if self.derives_glass(cls) { glasses.push(o); }
            else {
                if !self.ga_names.contains_key(&cls) {
                    let n = self.u.obj_name(cls);
                    let n = match n.strip_prefix("GA_SkillEffect_") { Some(r) => r.strip_suffix("_C").unwrap_or(r).to_string(), None => String::new() };
                    self.ga_names.insert(cls, n);
                }
                let n = &self.ga_names[&cls];
                if !n.is_empty() { abil.push((n.clone(), o)); }
            }
        }
        // two progress subsystems exist; the live one has its MainGameRule set
        let (p, off) = (&self.u.p, self.o.prog_rule);
        progs.sort_by_key(|&o| !p.valid_ptr(p.u64(o + off)));
        self.glasses = glasses; self.subs = subs; self.progs = progs; self.abilities = abil;
    }

    fn drink(&self, d: u64) -> Option<(i32, i32, i32)> {
        let p = &self.u.p;
        if !p.valid_ptr(d) || p.u8(d).is_none() { return None; }
        let id = p.i32(d + self.o.d_id);
        if !(0 < id && id < 1000) { return None; } // freed / reused memory
        Some((id, p.i32(d + self.o.d_alc), p.i32(d + self.o.d_default)))
    }

    fn status(&self, actor: u64) -> Option<(i32, i32)> {
        let p = &self.u.p;
        if !p.valid_ptr(actor) { return None; }
        let comp = p.u64(actor + self.o.drinker_status);
        if !p.valid_ptr(comp) { return None; }
        Some((p.i32(comp + self.o.st_cur), p.i32(comp + self.o.st_max)))
    }

    fn ptr_array(&self, addr: u64, max: i32) -> Option<Vec<u64>> {
        let p = &self.u.p;
        let (arr, n) = (p.u64(addr), p.i32(addr + 8));
        if n == 0 { return Some(vec![]); }
        if !p.valid_ptr(arr) || n < 0 || n > max { return None; }
        Some((0..n as u64).map(|i| p.u64(arr + i * 8)).filter(|&g| p.valid_ptr(g)).collect())
    }

    fn skill_id(&self, a: u64) -> Option<i32> {
        if !self.u.p.valid_ptr(a) { return None; }
        let i = self.u.p.i32(a + self.o.card_id);
        if 0 < i && i < 100 { Some(i) } else { None }
    }

    /// TMap<int32,int32>: sparse array of 16-byte elements with inline allocation bits.
    fn int_map(&self, addr: u64) -> HashMap<i32, i32> {
        let p = &self.u.p;
        let (data, num) = (p.u64(addr), p.i32(addr + 8));
        let mut out = HashMap::new();
        if !p.valid_ptr(data) || num <= 0 || num > 128 { return out; }
        let bits = p.read(addr + 0x10, 16).unwrap_or_default();
        let raw = p.read(data, num as usize * 16).unwrap_or_default();
        for i in 0..(num as usize).min(raw.len() / 16) {
            if bits.get(i / 8).map_or(false, |b| b >> (i % 8) & 1 == 1) {
                let k = i32::from_le_bytes(raw[i * 16..i * 16 + 4].try_into().unwrap());
                let v = i32::from_le_bytes(raw[i * 16 + 4..i * 16 + 8].try_into().unwrap());
                out.insert(k, v);
            }
        }
        out
    }

    fn hand(&self, prog: u64) -> Vec<HandCard> {
        let (p, o) = (&self.u.p, &self.o);
        let (arr, n) = (p.u64(prog + o.prog_hand), p.i32(prog + o.prog_hand + 8));
        if !p.valid_ptr(arr) || n <= 0 || n > 12 { return vec![]; }
        let ranks = self.int_map(prog + o.prog_ranks);
        let mut hand = Vec::new();
        for i in 0..n as u64 {
            let c = p.u64(arr + i * 8);
            if !p.valid_ptr(c) { continue; }
            let id = p.i32(c + o.card_id);
            let (ra, rn) = (p.u64(c + o.card_req), p.i32(c + o.card_req + 8));
            let reqs = if p.valid_ptr(ra) && rn > 0 && rn <= 8 { (0..rn as u64).map(|k| p.i32(ra + k * 4)).collect() } else { vec![] };
            let owned = *ranks.get(&id).unwrap_or(&1);
            hand.push(HandCard {
                card: Card { id, rank: owned, owned, reqs, req_mode: p.u8(c + o.card_req_mode).unwrap_or(0) as i32,
                             sealed: p.u8(c + o.card_sealed).unwrap_or(0) != 0 },
                facedown: p.u8(c + o.card_facedown).unwrap_or(0) != 0,
            });
        }
        hand
    }

    /// Rescans the object tables at most once a second; in between only re-reads cached objects.
    pub fn snapshot(&mut self) -> State {
        if self.last_scan.map_or(true, |t| t.elapsed().as_secs_f64() >= 1.0) {
            self.rescan();
            self.last_scan = Some(Instant::now());
        }
        let (p, o) = (&self.u.p, &self.o);
        let mut st = State { in_game: !self.subs.is_empty(), ..Default::default() };
        // Prefer the game's own list of glasses on the board: destroyed glasses from the previous
        // round linger in the object tables until GC and would show stale data.
        let on_board = self.subs.first().and_then(|&s| {
            let h = p.u64(s + o.sub_glass_handler);
            if p.valid_ptr(h) { self.ptr_array(h + o.handler_glasses, 8) } else { None }
        });
        for &g in on_board.as_ref().unwrap_or(&self.glasses) {
            let Some((id, alc, default)) = self.drink(p.u64(g + o.glass_drink)) else { continue };
            let root = p.u64(g + o.root);
            if !p.valid_ptr(root) { continue; }
            let Some(loc) = p.read(root + o.relloc, 24).filter(|b| b.len() == 24) else { continue };
            let f = |k: usize| f64::from_le_bytes(loc[k * 8..k * 8 + 8].try_into().unwrap());
            if f(0) == 0.0 && f(1) == 0.0 && f(2) == 0.0 { continue; }
            // BCS_Glass.EffectToDrink.Multiplier (float right after the DrinkData pointer):
            // 惡魔的祝福 multiplies the glass here, not in the drink data
            let mut mult = p.f32(g + o.glass_drink + 8).unwrap_or(1.0);
            if !(mult > 0.01 && mult < 100.0) { mult = 1.0; }
            st.glasses.push(Glass {
                id, name: drink_name(id), base: alc, mult, default,
                alcohol: ((alc as f64 * mult as f64) as i32).clamp(-99, 99), // game truncates, clamps to ±99
                x: f(0),
                opened: p.u8(g + o.glass_known_p - 1).unwrap_or(0) != 0, // bIsOpenedToPlayer sits right before
                selected: p.valid_ptr(p.u64(g + o.glass_selected)),
            });
        }
        st.glasses.sort_by(|a, b| a.x.partial_cmp(&b.x).unwrap_or(std::cmp::Ordering::Equal));
        if let Some(&s) = self.subs.first() {
            if let Some(v) = self.ptr_array(s + o.sub_deck, 199) {
                st.deck = v.iter().filter_map(|&d| self.drink(d)).map(|(id, alc, _)| (drink_name(id), alc)).collect();
            }
            st.turn = p.i32(s + o.sub_turn);
            st.phase = p.i32(s + o.sub_phase);
            st.player = self.status(p.u64(s + o.sub_player));
            st.fam = self.status(p.u64(s + o.sub_bartender));
            st.fam_rules = [o.sub_fam_rule, o.sub_fam_rule2].iter().filter_map(|&k| self.skill_id(p.u64(s + k))).collect();
            st.fam_gauge = p.i32(s + o.sub_fam_gauge);
            // CurrentFamSkill is set from the moment a trick is accepted until that deal is cleared
            let mut active: Vec<i32> = self.skill_id(p.u64(s + o.sub_fam_current)).into_iter().collect();
            if !active.is_empty() {
                if let Some(v) = self.ptr_array(s + o.sub_fam_list, 4) { active.extend(v.iter().filter_map(|&a| self.skill_id(a))); }
                if st.fam_rules.contains(&active[0]) { active.extend(st.fam_rules.iter().copied()); }
            }
            active.sort();
            active.dedup();
            st.fam_active = active;
        }
        if let Some(&pr) = self.progs.first() { st.hand = self.hand(pr); }
        st.abilities = self.abilities.iter().filter(|(_, ob)| p.u8(ob + GA_ACTIVE).map_or(false, |b| b != 0)).map(|(n, _)| n.clone()).collect();
        st.abilities.sort();
        let _ = UOBJ_OUTER;
        st
    }
}
