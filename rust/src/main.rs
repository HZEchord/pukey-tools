mod advisor;
use std::io::{self, BufRead, Write};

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

fn main() {
    if std::env::args().any(|a| a == "--advise-test") { advise_test(); return; }
    eprintln!("PukeyOverlay (Rust) - work in progress");
}
