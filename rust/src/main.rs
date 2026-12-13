//! Pukey 牌底: a read-only helper window for PUKEY GODDESS SHOT TRICK.
//! It only READS the game's memory; it never writes to the game, its files or its saves.
#![windows_subsystem = "windows"]
mod advisor;
mod audio;
mod board;
mod duellog;
mod mem;
mod ue;
mod ui;
mod view;

use std::io::{self, BufRead, Write};
use std::path::PathBuf;
use std::sync::atomic::{AtomicBool, Ordering::Relaxed};
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant};

/// `--advise-test`: read positions from stdin, print the advice; compared with the Python advisor.
/// line: g,g,g;pcur,pmax,fcur,fmax;rules;id:owned:reqmode:sealed:r/r/r/r|...
fn advise_test() {
    let stdin = io::stdin();
    let mut out = io::BufWriter::new(io::stdout().lock());
    let ints = |s: &str, sep: char| -> Vec<i32> { s.split(sep).filter(|x| !x.is_empty()).map(|x| x.parse().unwrap()).collect() };
    for line in stdin.lock().lines() {
        let line = line.unwrap();
        let f: Vec<&str> = line.trim_end().split(';').collect();
        if f.len() < 4 { continue; }
        let g = ints(f[0], ','); let s = ints(f[1], ','); let rules = ints(f[2], ',');
        let hand: Vec<advisor::Card> = f[3].split('|').filter(|x| !x.is_empty()).map(|c| {
            let p: Vec<&str> = c.split(':').collect();
            advisor::Card { id: p[0].parse().unwrap(), rank: 1, owned: p[1].parse().unwrap(), req_mode: p[2].parse().unwrap(),
                            sealed: p[3] == "1", reqs: ints(p[4], '/') }
        }).collect();
        writeln!(out, "# {}", advisor::margin_text(s[0], s[1], s[2], s[3], &rules)).unwrap();
        for p in advisor::suggest(&g, &hand, s[0], s[1], s[2], s[3], 3, &rules) {
            writeln!(out, "{:.6} {:.6} {:.6} {} {}", p.score, p.win, p.steady, if p.is_steady { "S" } else { "-" }, advisor::describe(&p)).unwrap();
        }
        writeln!(out, "==").unwrap();
    }
}

/// `--dump`: connect, print timings, one snapshot in the duel-log format and the window text.
fn dump() {
    let t = Instant::now();
    let r = mem::Process::open().and_then(ue::Ue::new).and_then(board::Board::new);
    let mut b = match r { Ok(b) => b, Err(e) => { println!("ERROR {}", e); return; } };
    println!("connect {:.2}s objects {}", t.elapsed().as_secs_f64(), b.u.num_objects());
    let t = Instant::now();
    let s = b.snapshot();
    println!("first snapshot {:.3}s in_game {}", t.elapsed().as_secs_f64(), s.in_game);
    let t = Instant::now();
    for _ in 0..100 { b.snapshot(); }
    println!("cached snapshot {:.1} us", t.elapsed().as_secs_f64() * 1e4);
    println!("{}", &duellog::state_line(&s)[9..]);
    let v = view::Logic::default().build(Some(&s), None, 0.0);
    println!("STATUS {}", v.status);
    for c in &v.cups { println!("CUP {} | {} | {}", c.name, c.alc, c.tag); }
    println!("EXTRA {}\nMARGIN {}\nFAM {}", v.extra, v.margin, v.famrule);
    println!("HAND {}", v.hand.iter().map(|(t, ok)| format!("{}{}", t, if *ok { "" } else { "!" })).collect::<Vec<_>>().join("、"));
    println!("ADVICE\n{}", v.advice);
}

// ---- settings: %LOCALAPPDATA%\PukeyOverlay\settings.json (same keys as the Python tool)
fn setting(text: &str, key: &str) -> Option<String> {
    let i = text.find(&format!("\"{}\"", key))?;
    let rest = text[i..].splitn(2, ':').nth(1)?;
    Some(rest.trim_start().chars().take_while(|c| !matches!(c, ',' | '}' | '\n')).collect::<String>().trim().to_string())
}
fn save_settings(path: &PathBuf, mute: bool, log: bool, x: i32, y: i32) {
    let _ = std::fs::create_dir_all(path.parent().unwrap());
    let _ = std::fs::write(path, format!("{{\"mute_in_background\": {}, \"duel_log\": {}, \"x\": {}, \"y\": {}}}", mute, log, x, y));
}

fn log_error(msg: &str) {
    let path = ue::data_dir().join("overlay_error.log");
    if std::fs::metadata(&path).map_or(false, |m| m.len() > 200_000) { let _ = std::fs::remove_file(&path); }
    let _ = std::fs::create_dir_all(ue::data_dir());
    if let Ok(mut f) = std::fs::OpenOptions::new().create(true).append(true).open(path) { let _ = writeln!(f, "{} {}", duellog::now().2, msg); }
}

#[derive(Default)]
struct Shared { state: Option<board::State>, error: Option<String>, last_ok: Option<Instant> }

fn main() {
    let args: Vec<String> = std::env::args().collect();
    if args.iter().any(|a| a == "--advise-test") { return advise_test(); }
    if args.iter().any(|a| a == "--dump") { return dump(); }

    let dir = ue::data_dir();
    let spath = dir.join("settings.json");
    let text = std::fs::read_to_string(&spath).unwrap_or_default();
    let flag = |k: &str| setting(&text, k).map_or(false, |v| v == "true");
    let num = |k: &str, d: i32| setting(&text, k).and_then(|v| v.parse().ok()).unwrap_or(d);
    let mute = Arc::new(AtomicBool::new(flag("mute_in_background")));
    let logging = Arc::new(AtomicBool::new(flag("duel_log")));
    let closing = Arc::new(AtomicBool::new(false));
    let shared = Arc::new(Mutex::new(Shared::default()));

    // reader thread: connect to the game, then take a snapshot every 100 ms
    {
        let (shared, logging, closing, dir) = (shared.clone(), logging.clone(), closing.clone(), dir.clone());
        std::thread::spawn(move || {
            let mut board: Option<board::Board> = None;
            let mut log = duellog::DuelLog::new(dir.join("logs"));
            let mut last_err = String::new();
            while !closing.load(Relaxed) {
                if board.as_ref().map_or(false, |b| !b.u.p.alive()) { board = None; }
                if board.is_none() {
                    match mem::Process::open().and_then(ue::Ue::new).and_then(board::Board::new) {
                        Ok(b) => board = Some(b),
                        Err(e) => {
                            if e != last_err && !e.contains("請先開啟遊戲") { log_error(&e); }
                            last_err = e.clone();
                            let mut s = shared.lock().unwrap();
                            s.error = Some(e); s.state = None;
                            drop(s);
                            std::thread::sleep(Duration::from_secs(2));
                            continue;
                        }
                    }
                }
                let st = board.as_mut().unwrap().snapshot();
                if logging.load(Relaxed) { log.update(&st); }
                let mut s = shared.lock().unwrap();
                s.state = Some(st); s.error = None; s.last_ok = Some(Instant::now());
                drop(s);
                std::thread::sleep(Duration::from_millis(100));
            }
        });
    }
    // audio thread: all Core Audio calls stay here
    let audio = {
        let (mute, closing) = (mute.clone(), closing.clone());
        std::thread::spawn(move || {
            let mut m = audio::Muter::default();
            while !closing.load(Relaxed) {
                m.tick(mute.load(Relaxed));
                std::thread::sleep(Duration::from_millis(250));
            }
            m.restore(); // never leave the game muted after the tool closes
        })
    };

    let mut logic = view::Logic::default();
    let sh = shared.clone();
    let tick = Box::new(move |app: &mut ui::App| -> Option<ui::Events> {
        let s = sh.lock().unwrap();
        let stale = s.last_ok.map_or(0.0, |t| t.elapsed().as_secs_f64());
        app.view = logic.build(s.state.as_ref(), s.error.as_deref(), stale);
        None
    });
    let (m2, l2, sp2, dir2) = (mute.clone(), logging.clone(), spath.clone(), dir.clone());
    let on_event = Box::new(move |app: &mut ui::App, ev: ui::Events| {
        if ev.toggle_mute { app.mute = !app.mute; m2.store(app.mute, Relaxed); }
        if ev.toggle_log { app.log = !app.log; l2.store(app.log, Relaxed); }
        if ev.toggle_mute || ev.toggle_log {
            let t = std::fs::read_to_string(&sp2).unwrap_or_default();
            let n = |k: &str| setting(&t, k).and_then(|v| v.parse().ok()).unwrap_or(40);
            save_settings(&sp2, app.mute, app.log, n("x"), n("y"));
        }
        if ev.open_folder {
            let folder = dir2.join("logs");
            let _ = std::fs::create_dir_all(&folder);
            unsafe {
                windows_sys::Win32::UI::Shell::ShellExecuteW(std::ptr::null_mut(), ui::w("open").as_ptr(), ui::w(&folder.to_string_lossy()).as_ptr(),
                    std::ptr::null(), std::ptr::null(), 1);
            }
        }
    });
    let (c2, sp3) = (closing.clone(), spath.clone());
    let on_close = Box::new(move |app: &mut ui::App, x: i32, y: i32| {
        save_settings(&sp3, app.mute, app.log, x, y);
        c2.store(true, Relaxed);
    });
    let first = view::View { status: "正在連接遊戲…".into(), ..Default::default() };
    let app = ui::App::new(first, mute.load(Relaxed), logging.load(Relaxed), tick, on_event, on_close);
    ui::run(app, num("x", 40), num("y", 40));
    closing.store(true, Relaxed);
    let _ = audio.join();
}
