//! Mute the game in the Windows volume mixer while its window is not in the foreground.
//! Only talks to Windows (Core Audio session volume + foreground window); never touches the game.
//! Uses IChannelAudioVolume (ISimpleAudioVolume is not exposed on sessions on this Windows build).
//! All COM calls stay on the one thread that calls tick().
use crate::mem::{processes, GAME_PREFIX};
use std::ffi::c_void;
use std::ptr::null_mut;
use windows_sys::core::GUID;
use windows_sys::Win32::System::Com::{CoCreateInstance, CoInitializeEx};
use windows_sys::Win32::UI::WindowsAndMessaging::{GetForegroundWindow, GetWindowThreadProcessId};

const fn guid(a: u32, b: u16, c: u16, d: [u8; 8]) -> GUID { GUID { data1: a, data2: b, data3: c, data4: d } }
const CLSID_ENUM: GUID = guid(0xBCDE0395, 0xE52F, 0x467C, [0x8E, 0x3D, 0xC4, 0x57, 0x92, 0x91, 0x69, 0x2E]);
const IID_ENUM: GUID = guid(0xA95664D2, 0x9614, 0x4F35, [0xA7, 0x46, 0xDE, 0x8D, 0xB6, 0x36, 0x17, 0xE6]);
const IID_MGR2: GUID = guid(0x77AA99A0, 0x1BD6, 0x484F, [0x8B, 0xC7, 0x2C, 0x65, 0x4C, 0x9A, 0x9B, 0x6F]);
const IID_CTL2: GUID = guid(0xBFB7FF88, 0x7239, 0x4FC9, [0x8F, 0xA2, 0x07, 0xC9, 0x50, 0xBE, 0x9C, 0x6D]);
const IID_CHVOL: GUID = guid(0x1C158861, 0xB533, 0x4B30, [0xB1, 0xCF, 0xE8, 0x53, 0xE5, 0x1C, 0x59, 0xB8]);
const GUID_NULL: GUID = guid(0, 0, 0, [0; 8]);

type P = *mut c_void;

/// Owned COM interface pointer (released on drop).
struct Com(P);
impl Drop for Com {
    fn drop(&mut self) { if !self.0.is_null() { unsafe { let f: unsafe extern "system" fn(P) -> u32 = slot(self.0, 2); f(self.0); } } }
}
unsafe fn slot<F: Copy>(obj: P, index: usize) -> F {
    let vtbl = *(obj as *const *const P);
    std::mem::transmute_copy(&*vtbl.add(index))
}
unsafe fn qi(obj: P, iid: &GUID) -> Option<Com> {
    let f: unsafe extern "system" fn(P, *const GUID, *mut P) -> i32 = slot(obj, 0);
    let mut out = null_mut();
    if f(obj, iid, &mut out) == 0 && !out.is_null() { Some(Com(out)) } else { None }
}

fn game_pids() -> Vec<u32> {
    processes().into_iter().filter(|(_, n)| n.to_lowercase().starts_with(GAME_PREFIX)).map(|(p, _)| p).collect()
}

fn game_is_foreground(pids: &[u32]) -> bool {
    let mut pid = 0u32;
    unsafe { GetWindowThreadProcessId(GetForegroundWindow(), &mut pid); }
    pids.contains(&pid)
}

/// Set every channel of every audio session owned by the game to `level`. Returns sessions changed.
unsafe fn set_game_volume(pids: &[u32], level: f32) -> u32 {
    let mut changed = 0;
    let mut e = null_mut();
    if CoCreateInstance(&CLSID_ENUM, null_mut(), 23, &IID_ENUM, &mut e) != 0 || e.is_null() { return 0; }
    let e = Com(e);
    let mut col = null_mut();
    let enum_eps: unsafe extern "system" fn(P, i32, u32, *mut P) -> i32 = slot(e.0, 3);
    if enum_eps(e.0, 0, 1, &mut col) != 0 || col.is_null() { return 0; }
    let col = Com(col);
    let mut n = 0u32;
    let count: unsafe extern "system" fn(P, *mut u32) -> i32 = slot(col.0, 3);
    count(col.0, &mut n);
    for d in 0..n {
        let mut dev = null_mut();
        let item: unsafe extern "system" fn(P, u32, *mut P) -> i32 = slot(col.0, 4);
        if item(col.0, d, &mut dev) != 0 || dev.is_null() { continue; }
        let dev = Com(dev);
        let mut mgr = null_mut();
        let activate: unsafe extern "system" fn(P, *const GUID, u32, P, *mut P) -> i32 = slot(dev.0, 3);
        if activate(dev.0, &IID_MGR2, 23, null_mut(), &mut mgr) != 0 || mgr.is_null() { continue; }
        let mgr = Com(mgr);
        let mut sess = null_mut();
        let get_enum: unsafe extern "system" fn(P, *mut P) -> i32 = slot(mgr.0, 5);
        if get_enum(mgr.0, &mut sess) != 0 || sess.is_null() { continue; }
        let sess = Com(sess);
        let mut cnt = 0i32;
        let scount: unsafe extern "system" fn(P, *mut i32) -> i32 = slot(sess.0, 3);
        scount(sess.0, &mut cnt);
        for i in 0..cnt {
            let mut ctl = null_mut();
            let get: unsafe extern "system" fn(P, i32, *mut P) -> i32 = slot(sess.0, 4);
            if get(sess.0, i, &mut ctl) != 0 || ctl.is_null() { continue; }
            let ctl = Com(ctl);
            let Some(ctl2) = qi(ctl.0, &IID_CTL2) else { continue };
            let mut pid = 0u32;
            let get_pid: unsafe extern "system" fn(P, *mut u32) -> i32 = slot(ctl2.0, 14);
            get_pid(ctl2.0, &mut pid);
            if !pids.contains(&pid) { continue; }
            let Some(vol) = qi(ctl.0, &IID_CHVOL) else { continue };
            let mut ch = 0u32;
            let chcount: unsafe extern "system" fn(P, *mut u32) -> i32 = slot(vol.0, 3);
            chcount(vol.0, &mut ch);
            let set: unsafe extern "system" fn(P, u32, f32, *const GUID) -> i32 = slot(vol.0, 4);
            for c in 0..ch { set(vol.0, c, level, &GUID_NULL); }
            changed += 1;
        }
    }
    changed
}

#[derive(Default)]
pub struct Muter { muted: bool, com: bool }

impl Muter {
    fn init(&mut self) { if !self.com { unsafe { CoInitializeEx(null_mut(), 0); } self.com = true; } }

    /// Call regularly from ONE thread.
    pub fn tick(&mut self, enabled: bool) {
        self.init();
        if !enabled { if self.muted { self.restore(); } return; }
        let pids = game_pids();
        if pids.is_empty() { self.muted = false; return; }
        let want = !game_is_foreground(&pids);
        // re-apply every tick while muted: the game can open new audio sessions at any time
        if want || self.muted {
            let n = unsafe { set_game_volume(&pids, if want { 0.0 } else { 1.0 }) };
            if n > 0 || !want { self.muted = want; }
        }
    }

    /// Put the volume back (call before exiting): never leave the game muted.
    pub fn restore(&mut self) {
        self.init();
        let pids = game_pids();
        if !pids.is_empty() { unsafe { set_game_volume(&pids, 1.0); } }
        self.muted = false;
    }
}
