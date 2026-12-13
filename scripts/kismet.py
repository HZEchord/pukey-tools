"""Read-only: minimal Kismet (Blueprint VM) bytecode decoder for this UE 5.x build.
usage:  kismet.py <Owner::Func substring> [...]      -> decode live scripts (also saves to data/code/bp/*.txt)
        kismet.py --file <path.bin> [...]             -> decode dumped raw scripts (pointer names from data/code/bp/_ptrs.json)
Script names (FScriptName) are 12 bytes in memory: ComparisonIndex, DisplayIndex, Number."""
import json, struct, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
BPDIR = ROOT / "data" / "code" / "bp"
NAME_SIZE = 12

class Dec:
    def __init__(self, code, resolve_ptr, resolve_name):
        self.c = code; self.i = 0; self.rp = resolve_ptr; self.rn = resolve_name; self.lines = []
    def u8(self):  v = self.c[self.i]; self.i += 1; return v
    def u16(self): v = struct.unpack_from("<H", self.c, self.i)[0]; self.i += 2; return v
    def u32(self): v = struct.unpack_from("<I", self.c, self.i)[0]; self.i += 4; return v
    def i32(self): v = struct.unpack_from("<i", self.c, self.i)[0]; self.i += 4; return v
    def u64(self): v = struct.unpack_from("<Q", self.c, self.i)[0]; self.i += 8; return v
    def f32(self): v = struct.unpack_from("<f", self.c, self.i)[0]; self.i += 4; return v
    def f64(self): v = struct.unpack_from("<d", self.c, self.i)[0]; self.i += 8; return v
    def ptr(self): return self.rp(self.u64())
    def name(self):
        idx, _disp, num = struct.unpack_from("<III", self.c, self.i); self.i += NAME_SIZE
        n = self.rn(idx); return n if num == 0 else f"{n}_{num-1}"
    def astr(self):
        e = self.c.index(b"\0", self.i); s = self.c[self.i:e].decode("latin1"); self.i = e + 1; return s
    def wstr(self):
        j = self.i
        while self.c[j:j+2] != b"\0\0": j += 2
        s = self.c[self.i:j].decode("utf-16-le", "replace"); self.i = j + 2; return s
    def args(self, end):
        out = []
        while self.c[self.i] != end: out.append(self.expr())
        self.u8(); return out
    def expr(self):
        op = self.u8()
        if op in (0x00, 0x01, 0x02, 0x48, 0x6C): return {0:"L.",1:"self.",2:"Default.",0x48:"Out.",0x6C:"Sparse."}[op] + self.ptr()
        if op == 0x04: return "return " + self.expr()
        if op == 0x06: return f"goto @{self.u32():04x}"
        if op == 0x07: t = self.u32(); return f"if not ({self.expr()}) goto @{t:04x}"
        if op == 0x09: self.u16(); self.u8(); return "assert " + self.expr()
        if op == 0x0B: return "nothing"
        if op == 0x0C: return "nothingInt"
        if op == 0x0F: self.u64(); a = self.expr(); return f"{a} = {self.expr()}"
        if op in (0x14, 0x5F, 0x60, 0x43, 0x44): a = self.expr(); return f"{a} = {self.expr()}"
        if op == 0x11: p_ = self.ptr(); return f"bitfield({p_},{self.u8()})"
        if op in (0x12, 0x19, 0x1A):
            o = self.expr(); self.u32(); self.u64(); return f"{o}.{self.expr()}"
        if op in (0x13, 0x2E, 0x52, 0x54, 0x55): c = self.ptr(); return f"cast<{c}>({self.expr()})"
        if op == 0x15: return "endparm"
        if op == 0x17: return "self"
        if op == 0x18: self.u32(); return f"skip({self.expr()})"
        if op in (0x1B, 0x45): n = self.name(); return f"{n}({', '.join(self.args(0x16))})"
        if op in (0x1C, 0x46, 0x68): f = self.ptr(); return f"{f}({', '.join(self.args(0x16))})"
        if op == 0x1D: return str(self.i32())
        if op == 0x1E: return f"{self.f32():g}f"
        if op == 0x1F: return repr(self.astr())
        if op == 0x20: return "obj:" + self.ptr()
        if op == 0x21: return "name:" + self.name()
        if op == 0x22: return "rot(%g,%g,%g)" % (self.f64(), self.f64(), self.f64())
        if op == 0x23: return "vec(%g,%g,%g)" % (self.f64(), self.f64(), self.f64())
        if op == 0x24 or op == 0x2C: return str(self.u8())
        if op == 0x25: return "0"
        if op == 0x26: return "1"
        if op == 0x27: return "true"
        if op == 0x28: return "false"
        if op == 0x29:
            t = self.u8()
            if t == 0: return "text()"
            if t == 1: a = self.expr(); b = self.expr(); c = self.expr(); return f"text({a})"
            if t in (2, 3): return f"text({self.expr()})"
            if t in (4, 5): self.u64(); a = self.expr(); b = self.expr(); return f"text(table {a},{b})"
            raise ValueError(f"text type {t}")
        if op == 0x2A: return "None"
        if op == 0x2B: return "transform(" + ",".join("%g" % self.f64() for _ in range(10)) + ")"
        if op == 0x2D: return "NoInterface"
        if op == 0x2F: s = self.ptr(); self.i32(); return f"{s}{{{', '.join(self.args(0x30))}}}"
        if op == 0x31: a = self.expr(); return f"{a} = [{', '.join(self.args(0x32))}]"
        if op == 0x33: return "prop:" + self.ptr()
        if op == 0x34: return repr(self.wstr())
        if op == 0x35 or op == 0x36: return str(self.u64())
        if op == 0x37: return f"{self.f64():g}"
        if op == 0x38: t = self.u8(); return f"conv{t:#x}({self.expr()})"
        if op == 0x39: a = self.expr(); self.i32(); return f"{a} = set[{', '.join(self.args(0x3A))}]"
        if op == 0x3B: a = self.expr(); self.i32(); return f"{a} = map[{', '.join(self.args(0x3C))}]"
        if op == 0x3D: self.u64(); self.i32(); return f"set[{', '.join(self.args(0x3E))}]"
        if op == 0x3F: self.u64(); self.u64(); self.i32(); return f"map[{', '.join(self.args(0x40))}]"
        if op == 0x41: return "vec3f(%g,%g,%g)" % (self.f32(), self.f32(), self.f32())
        if op == 0x42: p_ = self.ptr(); return f"{self.expr()}.{p_}"
        if op == 0x4B: return "delegate:" + self.name()
        if op == 0x4C: return f"push @{self.u32():04x}"
        if op == 0x4D: return "pop/return-to-flow"
        if op == 0x4E: return f"computed goto ({self.expr()})"
        if op == 0x4F: return f"if not ({self.expr()}) pop"
        if op in (0x50, 0x5A, 0x5E, 0x4A): return "trace"
        if op == 0x51: return f"iface({self.expr()})"
        if op == 0x53: return "END"
        if op == 0x5B: return f"skipoffset {self.u32():#x}"
        if op == 0x5C: a = self.expr(); return f"{a} += {self.expr()}"
        if op == 0x5D: return f"clear({self.expr()})"
        if op == 0x61: n = self.name(); a = self.expr(); return f"bind({a} -> {n} on {self.expr()})"
        if op == 0x62: a = self.expr(); return f"{a} -= {self.expr()}"
        if op == 0x63: self.u64(); a = self.expr(); return f"broadcast {a}({', '.join(self.args(0x16))})"
        if op == 0x64: p_ = self.ptr(); return f"persistent.{p_} = {self.expr()}"
        if op == 0x65: self.u64(); self.i32(); return f"[{', '.join(self.args(0x66))}]"
        if op == 0x67: return f"soft({self.expr()})"
        if op == 0x69:
            n = self.u16(); self.u32(); idx = self.expr(); cases = []
            for _ in range(n):
                k = self.expr(); self.u32(); cases.append(f"{k}: {self.expr()}")
            return f"switch({idx}){{{'; '.join(cases)}; default: {self.expr()}}}"
        if op == 0x6A:
            t = self.u8()
            if t in (4,): self.i += NAME_SIZE
            return "instr"
        if op == 0x6B: a = self.expr(); return f"{a}[{self.expr()}]"
        if op == 0x6D: return f"fieldpath({self.expr()})"
        if op in (0x70, 0x71, 0x72): return f"rtfm{op:#x}"
        raise ValueError(f"unknown opcode {op:#04x} at {self.i-1:#x}")
    def run(self):
        while self.i < len(self.c):
            at = self.i
            try:
                s = self.expr()
            except Exception as ex:  # noqa: BLE001
                self.lines.append(f"@{at:04x}  !! decode error: {ex}  bytes={self.c[at:at+24].hex()}")
                break
            self.lines.append(f"@{at:04x}  {s}")
        return self.lines

def live_resolvers():
    import bpxref as B
    u, p = B.u, B.p
    cache = {}
    def rp(v):
        if v == 0: return "null"
        if v in cache: return cache[v]
        r = f"?{v:#x}"
        try:
            fc = p.u64(v + 8)
            t = u.fname(fc + 8) if p.valid_ptr(fc) else ""
            if t.endswith("Property"):
                r = u.fname(v + 0x20)
            else:
                cn = u.obj_name(u.obj_class(v))
                if cn and cn != "?":
                    r = (f"{B.owner(v)}::" if cn == "Function" else "") + u.obj_name(v)
        except Exception:
            pass
        cache[v] = r; return r
    return rp, u.name, B

def file_resolvers():
    m = json.loads((BPDIR / "_ptrs.json").read_text(encoding="utf-8"))
    from ue import UE
    u = UE()
    def rp(v):
        if v == 0: return "null"
        e = m.get(hex(v))
        if not e: return f"?{v:#x}"
        if e[0] == "prop": return e[2]
        return (f"{e[3]}::" if e[1] == "Function" else "") + e[2]
    return rp, u.name

if __name__ == "__main__":
    a = sys.argv[1:]
    BPDIR.mkdir(parents=True, exist_ok=True)
    if a and a[0] == "--file":
        rp, rn = file_resolvers()
        for f in a[1:]:
            code = Path(f).read_bytes()
            lines = Dec(code, rp, rn).run()
            Path(f).with_suffix(".txt").write_text("\n".join(lines), encoding="utf-8")
            print(f, len(code), "bytes ->", len(lines), "statements", "(ERROR)" if "!!" in lines[-1] else "")
    else:
        rp, rn, B = live_resolvers()
        for f in B.all_functions():
            n = f"{B.owner(f)}::{B.u.obj_name(f)}"
            if any(x in n for x in a):
                code = B.script(f)
                if not code: continue
                lines = Dec(code, rp, rn).run()
                fn = "".join(c if c.isalnum() or c in "_-" else "_" for c in n.replace("::", "__"))[:150]
                (BPDIR / (fn + ".txt")).write_text("\n".join(lines), encoding="utf-8")
                print(n, len(code), "bytes ->", len(lines), "statements", "(ERROR)" if "!!" in lines[-1] else "")
