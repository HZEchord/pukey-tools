//! Minimal read-only Unreal Engine 5 reflection walker (FNamePool, object tables, FProperty).
//! Layout constants are for this game's UE 5.8 build (see NOTES.md).
use crate::mem::Process;
use std::collections::HashMap;
use std::path::PathBuf;

pub const UOBJ_FLAGS: u64 = 0x08;
pub const UOBJ_INDEX: u64 = 0x0C;
pub const UOBJ_CLASS: u64 = 0x10;
pub const UOBJ_NAME: u64 = 0x18;
pub const UOBJ_OUTER: u64 = 0x20;
pub const SUPER: u64 = 0x40;
const CHILDPROPS: u64 = 0x50;
const FNEXT: u64 = 0x18;
const FNAME: u64 = 0x20;
const FOFFSET: u64 = 0x44;

pub struct Ue {
    pub p: Process,
    namepool: u64,
    anchor: u64,   // module index table { Item32* Items; i32 Num; i32 Max }
    objarray: u64, // complete heap item array (24-byte items)
    names: HashMap<u32, String>,
}

fn find(hay: &[u8], needle: &[u8], from: usize) -> Option<usize> {
    if hay.len() < needle.len() { return None; }
    let first = needle[0];
    let mut i = from;
    let end = hay.len() - needle.len();
    while i <= end {
        match hay[i..=end].iter().position(|&b| b == first) {
            None => return None,
            Some(k) => { i += k; if &hay[i..i + needle.len()] == needle { return Some(i); } i += 1; }
        }
    }
    None
}

fn le64(b: &[u8], o: usize) -> u64 { u64::from_le_bytes(b[o..o + 8].try_into().unwrap()) }
fn le32(b: &[u8], o: usize) -> u32 { u32::from_le_bytes(b[o..o + 4].try_into().unwrap()) }

pub fn data_dir() -> PathBuf {
    PathBuf::from(std::env::var_os("LOCALAPPDATA").unwrap_or_else(|| ".".into())).join("PukeyOverlay")
}

impl Ue {
    pub fn new(p: Process) -> Result<Ue, String> {
        let namepool = Self::find_namepool(&p).ok_or("找不到名稱表（遊戲版本可能不同）")?;
        let anchor = Self::find_anchor(&p).ok_or("找不到物件表（遊戲版本可能不同）")?;
        let mut u = Ue { p, namepool, anchor, objarray: 0, names: HashMap::new() };
        u.objarray = u.find_objarray().ok_or("找不到完整物件表")?;
        Ok(u)
    }

    // ---------- FName ----------
    fn find_namepool(p: &Process) -> Option<u64> {
        // first name block starts with the entries "None" and "ByteProperty" (2-byte headers)
        p.scan(0, 0x7FFF_FFFF_FFFF, true, 32, |base, data| {
            let mut i = 0;
            while let Some(k) = find(data, b"None", i) {
                i = k + 1;
                if k >= 2 && k + 18 <= data.len() && &data[k + 6..k + 18] == b"ByteProperty" {
                    let blk = base + k as u64 - 2;
                    let needle = blk.to_le_bytes();
                    let hit = p.scan(p.base, p.base + p.size, false, 8, |b2, d2| {
                        let mut j = 0;
                        while j + 8 <= d2.len() { if d2[j..j + 8] == needle { return Some(b2 + j as u64); } j += 8; }
                        None
                    });
                    if let Some(r) = hit { return Some(r - 0x10); }
                }
            }
            None
        })
    }

    pub fn name(&mut self, idx: u32) -> String {
        if let Some(s) = self.names.get(&idx) { return s.clone(); }
        let (block, off) = ((idx >> 16) as u64, ((idx & 0xFFFF) * 2) as u64);
        let bp = self.p.u64(self.namepool + 0x10 + block * 8);
        let mut s = "?".to_string();
        if bp != 0 {
            if let Some(h) = self.p.u16(bp + off) {
                let (wide, ln) = (h & 1 == 1, (h >> 6) as usize);
                let raw = self.p.read(bp + off + 2, ln * if wide { 2 } else { 1 }).unwrap_or_default();
                s = if wide {
                    String::from_utf16_lossy(&raw.chunks_exact(2).map(|c| u16::from_le_bytes([c[0], c[1]])).collect::<Vec<_>>())
                } else { raw.iter().map(|&b| b as char).collect() };
            }
        }
        self.names.insert(idx, s.clone());
        s
    }

    pub fn fname(&mut self, addr: u64) -> String {
        let b = self.p.read(addr, 8).filter(|b| b.len() == 8).unwrap_or_else(|| vec![0; 8]);
        let (idx, num) = (le32(&b, 0), le32(&b, 4));
        let n = self.name(idx);
        if num == 0 { n } else { format!("{}_{}", n, num - 1) }
    }

    // ---------- object tables ----------
    fn find_anchor(p: &Process) -> Option<u64> {
        p.scan(p.base, p.base + p.size, false, 16, |base, data| {
            let mut off = 0;
            while off + 16 <= data.len() {
                let items = le64(data, off);
                let (num, mx) = (le32(data, off + 8) as i32, le32(data, off + 12) as i32);
                if p.valid_ptr(items) && num > 10000 && num <= mx && mx <= 0x400_0000
                    && (1..32u64).all(|i| p.u32(p.u64(items + i * 32 + 8) + UOBJ_INDEX) as u64 == i) {
                    return Some(base + off as u64);
                }
                off += 8;
            }
            None
        })
    }

    fn valid_items(&self, items: u64) -> bool {
        (1..64u64).all(|i| self.p.u32(self.p.u64(items + i * 24) + UOBJ_INDEX) as u64 == i)
    }

    fn find_objarray(&self) -> Option<u64> {
        let p = &self.p;
        let cache = data_dir().join("objarray_cache.txt");
        if let Ok(t) = std::fs::read_to_string(&cache) {
            let f: Vec<&str> = t.split_whitespace().collect();
            if f.len() == 2 && f[0].parse::<u32>().ok() == Some(p.pid) {
                if let Ok(a) = u64::from_str_radix(f[1], 16) { if self.valid_items(a) { return Some(a); } }
            }
        }
        let obj0 = p.u64(p.u64(self.anchor) + 8);
        if !p.valid_ptr(obj0) { return None; }
        let needle = obj0.to_le_bytes();
        let hit = p.scan(0, 0x7FFF_FFFF_FFFF, false, 0, |base, data| {
            let mut j = (8 - (base & 7) as usize) & 7;
            while j + 8 <= data.len() {
                if data[j..j + 8] == needle && self.valid_items(base + j as u64) { return Some(base + j as u64); }
                j += 8;
            }
            None
        });
        if let Some(h) = hit {
            let _ = std::fs::create_dir_all(data_dir());
            let _ = std::fs::write(&cache, format!("{} {:x}", p.pid, h));
        }
        hit
    }

    pub fn num_objects(&self) -> usize { self.p.i32(self.anchor + 8).clamp(0, 0x400_0000) as usize }

    /// All live UObject pointers: union of the module index table (+8 / +16 slots) and the heap
    /// item array (which does not see newly spawned objects).
    pub fn object_ptrs(&self) -> Vec<u64> {
        let (p, n) = (&self.p, self.num_objects());
        let a = p.read(p.u64(self.anchor), n * 32).unwrap_or_default();
        let b = p.read(self.objarray, n * 24).unwrap_or_default();
        let mut v = Vec::with_capacity(n * 2);
        for i in 0..n {
            for (raw, off) in [(&a, i * 32 + 8), (&a, i * 32 + 16), (&b, i * 24)] {
                if off + 8 <= raw.len() {
                    let o = le64(raw, off);
                    if o != 0 && o & 7 == 0 && p.valid_ptr(o) { v.push(o); }
                }
            }
        }
        v.sort_unstable();
        v.dedup();
        v
    }

    pub fn obj_name(&mut self, o: u64) -> String { self.fname(o + UOBJ_NAME) }
    pub fn obj_class(&self, o: u64) -> u64 { self.p.u64(o + UOBJ_CLASS) }

    /// UClass objects by name, for every name in `wanted` (one pass over the object tables).
    pub fn find_classes(&mut self, wanted: &[&str]) -> HashMap<String, u64> {
        let mut out = HashMap::new();
        for o in self.object_ptrs() {
            let Some(h) = self.p.read(o + UOBJ_CLASS, 16).filter(|h| h.len() == 16) else { continue };
            let (cls, idx, num) = (le64(&h, 0), le32(&h, 8), le32(&h, 12));
            if num != 0 || !self.p.valid_ptr(cls) { continue; }
            let n = self.name(idx);
            if wanted.contains(&n.as_str()) && !out.contains_key(&n) {
                let cn = self.obj_name(cls);
                if cn == "Class" || cn == "BlueprintGeneratedClass" { out.insert(n, o); }
            }
        }
        out
    }

    /// Offset of a property, searching the class and its parents.
    pub fn prop_offset(&mut self, cls: u64, prop: &str) -> Option<u64> {
        let mut c = cls;
        while self.p.valid_ptr(c) {
            let (mut f, mut n) = (self.p.u64(c + CHILDPROPS), 0);
            while self.p.valid_ptr(f) && n < 500 {
                if self.fname(f + FNAME) == prop { return Some(self.p.i32(f + FOFFSET) as u64); }
                f = self.p.u64(f + FNEXT);
                n += 1;
            }
            c = self.p.u64(c + SUPER);
        }
        None
    }
}
