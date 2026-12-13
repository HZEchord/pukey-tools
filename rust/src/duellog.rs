//! Opt-in duel log: one text line per change of the board (what the tool READ from the game, plus
//! the advice it showed). Game state only - no account, path or machine information.
//! Files: <folder>/duel_YYYYMMDD.log, one per day; files beyond KEEP_FILES are removed.
//! Same line format ("format 2") as the Python tool, so scripts/log_stats.py reads both.
use crate::advisor::{self, card_name};
use crate::board::State;
use std::io::Write;
use std::path::PathBuf;
use windows_sys::Win32::System::SystemInformation::GetLocalTime;

const KEEP_FILES: usize = 30;

pub fn now() -> (String, String, String) {
    let t = unsafe { let mut t = std::mem::zeroed(); GetLocalTime(&mut t); t };
    (format!("{:04}{:02}{:02}", t.wYear, t.wMonth, t.wDay), format!("{:04}-{:02}-{:02}", t.wYear, t.wMonth, t.wDay),
     format!("{:02}:{:02}:{:02}", t.wHour, t.wMinute, t.wSecond))
}

fn pylist(v: &[i32]) -> String { format!("[{}]", v.iter().map(|x| x.to_string()).collect::<Vec<_>>().join(", ")) }
fn pair(v: Option<(i32, i32)>) -> String { match v { Some((c, m)) => format!("{}/{}", c, m), None => "None/None".into() } }

pub fn state_line(s: &State) -> String {
    let cups: Vec<String> = s.glasses.iter().map(|g| format!("{}{}{}{}{}", g.name, g.alcohol, if g.selected { "*" } else { "" },
        if g.opened { "o" } else { "" }, if g.mult != 1.0 { format!("x{}", g.mult) } else { String::new() })).collect();
    let hand: Vec<String> = s.hand.iter().map(|c| format!("{}{}{}{}", card_name(c.card.id), c.card.owned,
        if c.card.sealed { "封" } else { "" }, if c.facedown { "蓋" } else { "" })).collect();
    let ab = format!("[{}]", s.abilities.iter().map(|a| format!("'{}'", a)).collect::<Vec<_>>().join(", "));
    format!("{} T{} P{} 你{} 法{} [{}] 手牌[{}] 規則{} 進度{} 生效{} 能力{}", now().2, s.turn, s.phase, pair(s.player), pair(s.fam),
            cups.join(" | "), hand.join(","), pylist(&s.fam_rules), s.fam_gauge, pylist(&s.fam_active), ab)
}

pub fn advice_line(s: &State) -> Option<String> {
    let (pl, fm) = (s.player?, s.fam?);
    if s.glasses.len() != 3 || s.glasses.iter().any(|g| g.selected) { return None; }
    let g: Vec<i32> = s.glasses.iter().map(|x| x.alcohol).collect();
    let hand: Vec<advisor::Card> = s.hand.iter().map(|c| c.card.clone()).collect();
    let plans = advisor::suggest(&g, &hand, pl.0, pl.1, fm.0, fm.1, 1, &s.fam_active);
    plans.first().map(|p| format!("    建議: {}", advisor::describe(p).replace('\n', " ; ")))
}

pub struct DuelLog {
    pub folder: PathBuf,
    last: Option<State>,
    day: String,
}

impl DuelLog {
    pub fn new(folder: PathBuf) -> DuelLog { DuelLog { folder, last: None, day: String::new() } }

    /// Call with every snapshot; writes only when something changed. Never fails loudly.
    pub fn update(&mut self, s: &State) {
        if !s.in_game { return; }
        let mut key = s.clone();
        key.deck.clear();
        for g in key.glasses.iter_mut() { g.x = 0.0; }
        if self.last.as_ref() == Some(&key) { return; }
        self.last = Some(key);
        let (day, date, time) = now();
        let path = self.folder.join(format!("duel_{}.log", day));
        let mut text = String::new();
        if day != self.day {
            self.day = day;
            let _ = std::fs::create_dir_all(&self.folder);
            if let Ok(rd) = std::fs::read_dir(&self.folder) {
                let mut old: Vec<PathBuf> = rd.flatten().map(|e| e.path()).filter(|p| {
                    let n = p.file_name().and_then(|n| n.to_str()).unwrap_or("");
                    n.starts_with("duel_") && n.ends_with(".log")
                }).collect();
                old.sort();
                if old.len() > KEEP_FILES { for p in &old[..old.len() - KEEP_FILES] { let _ = std::fs::remove_file(p); } }
            }
            text += &format!("--- start {} {} format 2 ---\n", date, time);
        }
        text += &state_line(s);
        text.push('\n');
        if let Some(a) = advice_line(s) { text += &a; text.push('\n'); }
        if let Ok(mut f) = std::fs::OpenOptions::new().create(true).append(true).open(path) { let _ = f.write_all(text.as_bytes()); }
    }
}
