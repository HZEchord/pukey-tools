"""Read-only process memory access for Windows (ctypes, no third-party deps).

The process handle is opened with PROCESS_VM_READ | PROCESS_QUERY_INFORMATION only,
so nothing here can write to or modify the game.
"""
import ctypes
import ctypes.wintypes as wt
import struct

PROCESS_VM_READ = 0x0010
PROCESS_QUERY_INFORMATION = 0x0400
TH32CS_SNAPPROCESS = 0x2
TH32CS_SNAPMODULE = 0x8 | 0x10
MEM_COMMIT = 0x1000
PAGE_GUARD = 0x100
PAGE_NOACCESS = 0x01
READABLE = {0x02, 0x04, 0x08, 0x20, 0x40, 0x80}

k32 = ctypes.WinDLL("kernel32", use_last_error=True)


class PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [("dwSize", wt.DWORD), ("cntUsage", wt.DWORD), ("th32ProcessID", wt.DWORD),
                ("th32DefaultHeapID", ctypes.c_void_p), ("th32ModuleID", wt.DWORD),
                ("cntThreads", wt.DWORD), ("th32ParentProcessID", wt.DWORD),
                ("pcPriClassBase", ctypes.c_long), ("dwFlags", wt.DWORD),
                ("szExeFile", ctypes.c_wchar * 260)]


class MODULEENTRY32W(ctypes.Structure):
    _fields_ = [("dwSize", wt.DWORD), ("th32ModuleID", wt.DWORD), ("th32ProcessID", wt.DWORD),
                ("GlblcntUsage", wt.DWORD), ("ProccntUsage", wt.DWORD),
                ("modBaseAddr", ctypes.c_void_p), ("modBaseSize", wt.DWORD),
                ("hModule", ctypes.c_void_p), ("szModule", ctypes.c_wchar * 256),
                ("szExePath", ctypes.c_wchar * 260)]


class MEMORY_BASIC_INFORMATION(ctypes.Structure):
    _fields_ = [("BaseAddress", ctypes.c_void_p), ("AllocationBase", ctypes.c_void_p),
                ("AllocationProtect", wt.DWORD), ("PartitionId", wt.WORD),
                ("RegionSize", ctypes.c_size_t), ("State", wt.DWORD),
                ("Protect", wt.DWORD), ("Type", wt.DWORD)]


k32.CreateToolhelp32Snapshot.restype = wt.HANDLE
k32.OpenProcess.restype = wt.HANDLE
k32.ReadProcessMemory.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_void_p,
                                  ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
k32.VirtualQueryEx.argtypes = [wt.HANDLE, ctypes.c_void_p,
                               ctypes.POINTER(MEMORY_BASIC_INFORMATION), ctypes.c_size_t]
k32.VirtualQueryEx.restype = ctypes.c_size_t


def find_pid(exe_substr):
    snap = k32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    e = PROCESSENTRY32W()
    e.dwSize = ctypes.sizeof(e)
    try:
        ok = k32.Process32FirstW(snap, ctypes.byref(e))
        while ok:
            if exe_substr.lower() in e.szExeFile.lower():
                return e.th32ProcessID, e.szExeFile
            ok = k32.Process32NextW(snap, ctypes.byref(e))
    finally:
        k32.CloseHandle(snap)
    return None, None


class Process:
    def __init__(self, exe_substr="PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping"):
        self.pid, self.exe = find_pid(exe_substr)
        if not self.pid:
            raise RuntimeError("找不到遊戲程序，請先開啟遊戲")
        self.h = k32.OpenProcess(PROCESS_VM_READ | PROCESS_QUERY_INFORMATION, False, self.pid)
        if not self.h:
            raise ctypes.WinError(ctypes.get_last_error())
        self.base, self.size = self._module(self.exe)

    def _module(self, name):
        snap = k32.CreateToolhelp32Snapshot(TH32CS_SNAPMODULE, self.pid)
        m = MODULEENTRY32W()
        m.dwSize = ctypes.sizeof(m)
        try:
            ok = k32.Module32FirstW(snap, ctypes.byref(m))
            while ok:
                if m.szModule.lower() == name.lower():
                    return m.modBaseAddr, m.modBaseSize
                ok = k32.Module32NextW(snap, ctypes.byref(m))
        finally:
            k32.CloseHandle(snap)
        raise RuntimeError("module not found")

    def read(self, addr, n):
        buf = ctypes.create_string_buffer(n)
        got = ctypes.c_size_t()
        if not k32.ReadProcessMemory(self.h, ctypes.c_void_p(addr), buf, n, ctypes.byref(got)):
            return None
        return buf.raw[:got.value]

    def u64(self, a):
        b = self.read(a, 8)
        return struct.unpack("<Q", b)[0] if b and len(b) == 8 else 0

    def u32(self, a):
        b = self.read(a, 4)
        return struct.unpack("<I", b)[0] if b and len(b) == 4 else 0

    def i32(self, a):
        b = self.read(a, 4)
        return struct.unpack("<i", b)[0] if b and len(b) == 4 else 0

    def f32(self, a):
        b = self.read(a, 4)
        return struct.unpack("<f", b)[0] if b and len(b) == 4 else 0.0

    def regions(self, lo=0, hi=0x7FFFFFFFFFFF, private_only=False):
        mbi = MEMORY_BASIC_INFORMATION()
        addr = lo
        while addr < hi:
            if not k32.VirtualQueryEx(self.h, ctypes.c_void_p(addr), ctypes.byref(mbi), ctypes.sizeof(mbi)):
                break
            base = mbi.BaseAddress or 0
            size = mbi.RegionSize
            prot = mbi.Protect & 0xFF
            if (mbi.State == MEM_COMMIT and prot in READABLE and not (mbi.Protect & PAGE_GUARD)
                    and (not private_only or mbi.Type == 0x20000)):
                yield base, size
            addr = base + size

    def scan(self, needle, lo=0, hi=0x7FFFFFFFFFFF, private_only=False, limit=50, chunk=16 << 20):
        hits = []
        for base, size in self.regions(lo, hi, private_only):
            off = 0
            while off < size:
                n = min(chunk, size - off)
                data = self.read(base + off, min(n + len(needle) - 1, size - off))
                if data:
                    i = data.find(needle)
                    while i != -1:
                        hits.append(base + off + i)
                        if len(hits) >= limit:
                            return hits
                        i = data.find(needle, i + 1)
                off += n
        return hits

    def valid_ptr(self, p):
        return 0x10000 < p < 0x7FFFFFFFFFFF
