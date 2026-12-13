"""Mute the game in the Windows volume mixer while its window is not in the foreground.

Only talks to Windows (Core Audio session volume + foreground window); never touches the game.
Uses IChannelAudioVolume because ISimpleAudioVolume is not exposed on sessions on this Windows
build. All COM calls must stay on one thread (the caller's), which is initialised as MTA.
"""
import ctypes
import ctypes.wintypes as wt
import uuid

from mem import PROCESSENTRY32W, TH32CS_SNAPPROCESS, k32

GAME_PREFIX = "pukey_goddess"

ole32 = ctypes.WinDLL("ole32")
user32 = ctypes.WinDLL("user32")
user32.GetForegroundWindow.restype = wt.HWND
ole32.CoCreateInstance.argtypes = [ctypes.c_void_p, ctypes.c_void_p, wt.DWORD, ctypes.c_void_p,
                                   ctypes.POINTER(ctypes.c_void_p)]
ole32.CoCreateInstance.restype = ctypes.c_long


def _guid(s):
    return (ctypes.c_byte * 16).from_buffer_copy(uuid.UUID(s).bytes_le)


CLSID_ENUM = _guid("BCDE0395-E52F-467C-8E3D-C4579291692E")
IID_ENUM = _guid("A95664D2-9614-4F35-A746-DE8DB63617E6")
IID_MGR2 = _guid("77AA99A0-1BD6-484F-8BC7-2C654C9A9B6F")
IID_CTL2 = _guid("BFB7FF88-7239-4FC9-8FA2-07C950BE9C6D")
IID_CHVOL = _guid("1C158861-B533-4B30-B1CF-E853E51C59B8")
GUID_NULL = _guid("00000000-0000-0000-0000-000000000000")


def _call(obj, index, *args, argtypes=()):
    """Call COM vtable slot `index` on interface pointer `obj`; returns HRESULT."""
    vtbl = ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    fn = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *argtypes)(vtbl[index])
    return fn(obj, *args)


def _release(obj):
    if obj:
        _call(obj, 2)


def _qi(obj, iid):
    out = ctypes.c_void_p()
    hr = _call(obj, 0, ctypes.byref(iid), ctypes.byref(out), argtypes=(ctypes.c_void_p, ctypes.c_void_p))
    return out if hr == 0 and out else None


def game_pids():
    pids = set()
    snap = k32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    e = PROCESSENTRY32W()
    e.dwSize = ctypes.sizeof(e)
    try:
        ok = k32.Process32FirstW(snap, ctypes.byref(e))
        while ok:
            if e.szExeFile.lower().startswith(GAME_PREFIX):
                pids.add(e.th32ProcessID)
            ok = k32.Process32NextW(snap, ctypes.byref(e))
    finally:
        k32.CloseHandle(snap)
    return pids


def game_is_foreground(pids):
    pid = wt.DWORD()
    user32.GetWindowThreadProcessId(user32.GetForegroundWindow(), ctypes.byref(pid))
    return pid.value in pids


def _game_volumes(pids):
    """Yield an IChannelAudioVolume pointer for every audio session owned by the game
    (on every active output device). The caller must not keep them: released after each yield."""
    enum = ctypes.c_void_p()
    if ole32.CoCreateInstance(CLSID_ENUM, None, 23, IID_ENUM, ctypes.byref(enum)) != 0:
        return
    col = ctypes.c_void_p()
    try:
        if _call(enum, 3, 0, 1, ctypes.byref(col), argtypes=(ctypes.c_int, wt.DWORD, ctypes.c_void_p)) != 0:
            return
        n = ctypes.c_uint()
        _call(col, 3, ctypes.byref(n), argtypes=(ctypes.c_void_p,))
        for d in range(n.value):
            dev, mgr, sess = ctypes.c_void_p(), ctypes.c_void_p(), ctypes.c_void_p()
            try:
                if _call(col, 4, d, ctypes.byref(dev), argtypes=(ctypes.c_uint, ctypes.c_void_p)) != 0:
                    continue
                if _call(dev, 3, ctypes.byref(IID_MGR2), 23, None, ctypes.byref(mgr),
                         argtypes=(ctypes.c_void_p, wt.DWORD, ctypes.c_void_p, ctypes.c_void_p)) != 0:
                    continue
                if _call(mgr, 5, ctypes.byref(sess), argtypes=(ctypes.c_void_p,)) != 0:
                    continue
                cnt = ctypes.c_int()
                _call(sess, 3, ctypes.byref(cnt), argtypes=(ctypes.c_void_p,))
                for i in range(cnt.value):
                    ctl = ctypes.c_void_p()
                    if _call(sess, 4, i, ctypes.byref(ctl), argtypes=(ctypes.c_int, ctypes.c_void_p)) != 0:
                        continue
                    ctl2 = _qi(ctl, IID_CTL2)
                    vol = None
                    try:
                        if not ctl2:
                            continue
                        pid = wt.DWORD()
                        _call(ctl2, 14, ctypes.byref(pid), argtypes=(ctypes.c_void_p,))
                        if pid.value in pids:
                            vol = _qi(ctl, IID_CHVOL)
                            if vol:
                                yield vol
                    finally:
                        _release(vol)
                        _release(ctl2)
                        _release(ctl)
            finally:
                _release(sess)
                _release(mgr)
                _release(dev)
    finally:
        _release(col)
        _release(enum)


def set_game_volume(pids, level):
    """Set every channel of every game audio session to `level` (0.0–1.0). Returns sessions changed."""
    changed = 0
    for vol in _game_volumes(pids):
        ch = ctypes.c_uint()
        _call(vol, 3, ctypes.byref(ch), argtypes=(ctypes.c_void_p,))
        for c in range(ch.value):
            _call(vol, 4, c, ctypes.c_float(level), ctypes.byref(GUID_NULL),
                  argtypes=(ctypes.c_uint, ctypes.c_float, ctypes.c_void_p))
        changed += 1
    return changed


class BackgroundMuter:
    """Call tick() regularly from ONE thread. Mutes the game when it is not the foreground
    window and restores it when it is; restore() puts the volume back (call before exiting)."""

    def __init__(self):
        self.enabled = False
        self.muted = False
        self._com = False

    def _init_com(self):
        if not self._com:
            ole32.CoInitializeEx(None, 0)  # COINIT_MULTITHREADED
            self._com = True

    def tick(self):
        self._init_com()
        if not self.enabled:
            if self.muted:
                self.restore()
            return
        pids = game_pids()
        if not pids:
            self.muted = False
            return
        want_mute = not game_is_foreground(pids)
        # re-apply every tick while muted: the game can open new audio sessions at any time
        if want_mute or self.muted:
            if set_game_volume(pids, 0.0 if want_mute else 1.0) or not want_mute:
                self.muted = want_mute

    def restore(self):
        self._init_com()
        pids = game_pids()
        if pids:
            set_game_volume(pids, 1.0)
        self.muted = False
