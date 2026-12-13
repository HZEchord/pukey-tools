//! Read-only access to the game's memory. The process handle is opened with
//! PROCESS_VM_READ | PROCESS_QUERY_INFORMATION only: nothing here can write to the game.
use std::ffi::c_void;
use windows_sys::Win32::Foundation::{CloseHandle, HANDLE, INVALID_HANDLE_VALUE};
use windows_sys::Win32::System::Diagnostics::Debug::ReadProcessMemory;
use windows_sys::Win32::System::Diagnostics::ToolHelp::*;
use windows_sys::Win32::System::Memory::{VirtualQueryEx, MEMORY_BASIC_INFORMATION, MEM_COMMIT, PAGE_GUARD};
use windows_sys::Win32::System::Threading::{OpenProcess, PROCESS_QUERY_INFORMATION, PROCESS_VM_READ};

pub const GAME_EXE: &str = "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping";
pub const GAME_PREFIX: &str = "pukey_goddess";

fn wstr(buf: &[u16]) -> String {
    let n = buf.iter().position(|&c| c == 0).unwrap_or(buf.len());
    String::from_utf16_lossy(&buf[..n])
}

/// (pid, exe name) of every running process.
pub fn processes() -> Vec<(u32, String)> {
    let mut out = Vec::new();
    unsafe {
        let snap = CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0);
        if snap == INVALID_HANDLE_VALUE { return out; }
        let mut e: PROCESSENTRY32W = std::mem::zeroed();
        e.dwSize = std::mem::size_of::<PROCESSENTRY32W>() as u32;
        let mut ok = Process32FirstW(snap, &mut e);
        while ok != 0 {
            out.push((e.th32ProcessID, wstr(&e.szExeFile)));
            ok = Process32NextW(snap, &mut e);
        }
        CloseHandle(snap);
    }
    out
}

pub struct Process {
    pub pid: u32,
    h: HANDLE,
    pub base: u64,
    pub size: u64,
}
unsafe impl Send for Process {}

impl Drop for Process {
    fn drop(&mut self) { unsafe { CloseHandle(self.h); } }
}

impl Process {
    pub fn open() -> Result<Process, String> {
        let needle = GAME_EXE.to_lowercase();
        let (pid, exe) = processes().into_iter().find(|(_, n)| n.to_lowercase().contains(&needle))
            .ok_or("找不到遊戲程序，請先開啟遊戲")?;
        unsafe {
            let h = OpenProcess(PROCESS_VM_READ | PROCESS_QUERY_INFORMATION, 0, pid);
            if h.is_null() { return Err("無法開啟遊戲程序（遊戲若以系統管理員執行，本工具也要）".into()); }
            let mut p = Process { pid, h, base: 0, size: 0 };
            let snap = CreateToolhelp32Snapshot(TH32CS_SNAPMODULE | TH32CS_SNAPMODULE32, pid);
            if snap == INVALID_HANDLE_VALUE { return Err("讀不到遊戲模組，稍後重試".into()); }
            let mut m: MODULEENTRY32W = std::mem::zeroed();
            m.dwSize = std::mem::size_of::<MODULEENTRY32W>() as u32;
            let mut ok = Module32FirstW(snap, &mut m);
            while ok != 0 {
                if wstr(&m.szModule).eq_ignore_ascii_case(&exe) {
                    p.base = m.modBaseAddr as u64;
                    p.size = m.modBaseSize as u64;
                    break;
                }
                ok = Module32NextW(snap, &mut m);
            }
            CloseHandle(snap);
            if p.base == 0 { return Err("讀不到遊戲模組，稍後重試".into()); }
            Ok(p)
        }
    }

    /// Read into `buf`; returns the number of bytes actually read (0 on failure).
    pub fn read_into(&self, addr: u64, buf: &mut [u8]) -> usize {
        let mut got = 0usize;
        let ok = unsafe { ReadProcessMemory(self.h, addr as *const c_void, buf.as_mut_ptr() as *mut c_void, buf.len(), &mut got) };
        if ok == 0 { 0 } else { got }
    }
    pub fn read(&self, addr: u64, n: usize) -> Option<Vec<u8>> {
        let mut v = vec![0u8; n];
        let got = self.read_into(addr, &mut v);
        if got == 0 && n > 0 { return None; }
        v.truncate(got);
        Some(v)
    }
    fn arr<const N: usize>(&self, a: u64) -> Option<[u8; N]> {
        let mut b = [0u8; N];
        if self.read_into(a, &mut b) == N { Some(b) } else { None }
    }
    pub fn u64(&self, a: u64) -> u64 { self.arr::<8>(a).map(u64::from_le_bytes).unwrap_or(0) }
    pub fn u32(&self, a: u64) -> u32 { self.arr::<4>(a).map(u32::from_le_bytes).unwrap_or(0) }
    pub fn i32(&self, a: u64) -> i32 { self.arr::<4>(a).map(i32::from_le_bytes).unwrap_or(0) }
    pub fn u16(&self, a: u64) -> Option<u16> { self.arr::<2>(a).map(u16::from_le_bytes) }
    pub fn u8(&self, a: u64) -> Option<u8> { self.arr::<1>(a).map(|b| b[0]) }
    pub fn f32(&self, a: u64) -> Option<f32> { self.arr::<4>(a).map(f32::from_le_bytes) }
    pub fn f64(&self, a: u64) -> Option<f64> { self.arr::<8>(a).map(f64::from_le_bytes) }
    pub fn valid_ptr(&self, p: u64) -> bool { p > 0x10000 && p < 0x7FFF_FFFF_FFFF }
    pub fn alive(&self) -> bool { self.u16(self.base).is_some() }

    /// Committed, readable regions in [lo, hi): (base, size).
    pub fn regions(&self, lo: u64, hi: u64, private_only: bool) -> Vec<(u64, u64)> {
        let mut out = Vec::new();
        let mut addr = lo;
        unsafe {
            let mut mbi: MEMORY_BASIC_INFORMATION = std::mem::zeroed();
            while addr < hi {
                if VirtualQueryEx(self.h, addr as *const c_void, &mut mbi, std::mem::size_of::<MEMORY_BASIC_INFORMATION>()) == 0 { break; }
                let (base, size) = (mbi.BaseAddress as u64, mbi.RegionSize as u64);
                let prot = mbi.Protect & 0xFF;
                let readable = matches!(prot, 0x02 | 0x04 | 0x08 | 0x20 | 0x40 | 0x80);
                if mbi.State == MEM_COMMIT && readable && mbi.Protect & PAGE_GUARD == 0 && (!private_only || mbi.Type == 0x20000) {
                    out.push((base, size));
                }
                if size == 0 { break; }
                addr = base + size;
            }
        }
        out
    }

    /// Call `f(address_of_chunk, bytes)` for every readable chunk; stop when it returns Some.
    pub fn scan<T>(&self, lo: u64, hi: u64, private_only: bool, overlap: usize, mut f: impl FnMut(u64, &[u8]) -> Option<T>) -> Option<T> {
        const CHUNK: u64 = 8 << 20;
        let mut buf = vec![0u8; CHUNK as usize + overlap];
        for (base, size) in self.regions(lo, hi, private_only) {
            let mut off = 0u64;
            while off < size {
                let n = CHUNK.min(size - off);
                let want = ((n as usize) + overlap).min((size - off) as usize);
                let got = self.read_into(base + off, &mut buf[..want]);
                if got > 0 {
                    if let Some(r) = f(base + off, &buf[..got]) { return Some(r); }
                }
                off += n;
            }
        }
        None
    }
}
