"""Offline: decode Blueprint bytecode from the project's own extracted legacy packages (extracted/**.uasset+.uexp).
Does not touch the game. usage: uasset_bp.py <path-without-extension or .uasset> [...]
Writes data/code/bp_disk/<Asset>__<Function>.txt.  Offsets shown are in-memory script offsets (jump targets match)."""
import struct, sys
from pathlib import Path
import kismet
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "code" / "bp_disk"

class Pkg:
    def __init__(self, path):
        path = Path(path).with_suffix(".uasset")
        self.h = h = path.read_bytes()
        self.x = path.with_suffix(".uexp").read_bytes()
        self.name = path.stem
        # locate summary fields relative to the end of the PackageName FString
        ln = struct.unpack_from("<i", h, 0x34)[0]
        o = 0x38 + ln
        (self.flags, self.ncount, self.noff) = struct.unpack_from("<Iii", h, o)
        self.total_header = struct.unpack_from("<i", h, 0x2c)[0]
        # scan the following ints for (ExportCount, ExportOffset, ImportCount, ImportOffset)
        ints = struct.unpack_from("<40i", h, o + 12)
        self.ecount = self.eoff = self.icount = self.ioff = None
        for k in range(len(ints) - 3):
            ec, eo, ic, io = ints[k:k + 4]
            if 0 < ec < 5000 and 0 < ic < 5000 and self.noff < io < eo < len(h) and (eo - io) == ic * 32:
                self.ecount, self.eoff, self.icount, self.ioff = ec, eo, ic, io
                break
        if self.ecount is None:
            raise RuntimeError("summary layout not recognised")
        self.names = []
        p = self.noff
        for _ in range(self.ncount):
            n = struct.unpack_from("<i", h, p)[0]; p += 4
            if n < 0:
                s = h[p:p - 2 * n - 2].decode("utf-16-le"); p += -2 * n
            else:
                s = h[p:p + n - 1].decode("latin1"); p += n
            p += 4
            self.names.append(s)
        self.imports = []
        for i in range(self.icount):
            b = self.ioff + i * 32
            cp, _, cn, _, outer, on, onum, _ = struct.unpack_from("<iiiiiiii", h, b)
            self.imports.append((self.names[cn], outer, self.fn(on, onum)))
        esz = (self.total_header - self.eoff) // self.ecount if False else None
        # export entry size: find by trying sizes so that SerialOffset/Size chain is consistent
        self.exports = []
        for size in range(72, 140, 4):
            ok, ex = True, []
            for i in range(self.ecount):
                b = self.eoff + i * size
                if b + size > len(h): ok = False; break
                cls, sup, tmpl, outer, on, onum, oflags, ssize, soff = struct.unpack_from("<iiiiiiIqq", h, b)
                if not (0 <= on < self.ncount and 0 < ssize < len(self.x) + 1 and self.total_header <= soff <= self.total_header + len(self.x)):
                    ok = False; break
                ex.append((cls, sup, outer, self.fn(on, onum), ssize, soff - self.total_header))
            if ok:
                self.exports = ex; self.esize = size; break
        if not self.exports:
            raise RuntimeError("export table layout not recognised")
    def fn(self, idx, num=0):
        n = self.names[idx] if 0 <= idx < len(self.names) else f"?name{idx}"
        return n if num == 0 else f"{n}_{num - 1}"
    def obj(self, idx):
        if idx == 0: return "null"
        if idx < 0:
            i = -idx - 1
            if i >= len(self.imports): return f"?imp{idx}"
            cn, outer, on = self.imports[i]
            if cn == "Function" and outer < 0 and -outer - 1 < len(self.imports):
                return f"{self.imports[-outer - 1][2]}::{on}"
            return on
        i = idx - 1
        return self.exports[i][3] if i < len(self.exports) else f"?exp{idx}"

class DiskDec(kismet.Dec):
    """Serialized form: object pointers are 4-byte package indices, property pointers are FFieldPath
    (count, names, owner index), names are 8 bytes. self.m tracks the in-memory offset."""
    def __init__(self, code, pkg):
        super().__init__(code, None, None); self.pkg = pkg; self.m = 0
    def u8(self):  self.m += 1; return super().u8()
    def u16(self): self.m += 2; return super().u16()
    def u32(self): self.m += 4; return super().u32()
    def i32(self): self.m += 4; return super().i32()
    def f32(self): self.m += 4; return super().f32()
    def f64(self): self.m += 8; return super().f64()
    def u64(self):   # only reached for pointer skips in the base class -> treat as object/prop pointer
        return self._ptr_raw()
    def astr(self):
        i0 = self.i; s = super().astr(); self.m += self.i - i0; return s
    def wstr(self):
        i0 = self.i; s = super().wstr(); self.m += self.i - i0; return s
    def name(self):
        idx, num = struct.unpack_from("<ii", self.c, self.i); self.i += 8; self.m += 12
        return self.pkg.fn(idx, num)
    PROP_OPS = True
    def _obj(self):
        v = struct.unpack_from("<i", self.c, self.i)[0]; self.i += 4; self.m += 8
        return self.pkg.obj(v)
    def _prop(self):
        n = struct.unpack_from("<i", self.c, self.i)[0]; self.i += 4
        if not 0 <= n < 16: raise ValueError(f"bad fieldpath count {n}")
        parts = []
        for _ in range(n):
            idx, num = struct.unpack_from("<ii", self.c, self.i); self.i += 8
            parts.append(self.pkg.fn(idx, num))
        self.i += 4  # owner struct package index
        self.m += 8
        return ".".join(reversed(parts)) if parts else "null"
    def _ptr_raw(self): return self._prop()
    def ptr(self): raise NotImplementedError
    def expr(self):
        at = self.i
        op = self.c[self.i]
        # opcodes whose pointer operand is a UObject (package index) rather than a property path
        if op in (0x1C, 0x46, 0x68):
            self.u8(); f = self._obj(); return f"{f}({', '.join(self.args(0x16))})"
        if op in (0x13, 0x2E, 0x52, 0x54, 0x55):
            self.u8(); c = self._obj(); return f"cast<{c}>({self.expr()})"
        if op == 0x20: self.u8(); return "obj:" + self._obj()
        if op == 0x2F:
            self.u8(); s = self._obj(); self.i32(); return f"{s}{{{', '.join(self.args(0x30))}}}"
        if op == 0x63:
            self.u8(); self._obj(); a = self.expr(); return f"broadcast {a}({', '.join(self.args(0x16))})"
        if op == 0x29:
            self.u8(); t = self.u8()
            if t == 0: return "text()"
            if t == 1: a = self.expr(); self.expr(); self.expr(); return f"text({a})"
            if t in (2, 3): return f"text({self.expr()})"
            if t in (4, 5): self._obj(); a = self.expr(); b = self.expr(); return f"text(table {a},{b})"
            raise ValueError("text")
        if op in (0x00, 0x01, 0x02, 0x48, 0x6C):
            self.u8(); return {0: "L.", 1: "self.", 2: "Default.", 0x48: "Out.", 0x6C: "Sparse."}[op] + self._prop()
        if op in (0x11, 0x33, 0x42, 0x64):
            self.u8(); p_ = self._prop()
            if op == 0x11: return f"bitfield({p_},{self.u8()})"
            if op == 0x33: return "prop:" + p_
            if op == 0x42: return f"{self.expr()}.{p_}"
            return f"persistent.{p_} = {self.expr()}"
        return super().expr()
    def run(self):
        while self.i < len(self.c):
            at = self.m
            try:
                s = self.expr()
            except Exception as ex:  # noqa: BLE001
                self.lines.append(f"@{at:04x}  !! decode error: {ex}  disk={self.i:#x} bytes={self.c[self.i:self.i+24].hex()}")
                break
            self.lines.append(f"@{at:04x}  {s}")
            if s == "END": break
        return self.lines

def find_script(data):
    """Locate (memsize, disksize, script) inside a serialized UFunction export. The script is preceded by
    two int32 (in-memory size, serialized size) and ends with EX_EndOfScript close to the end of the export
    (only the function flags etc. follow). The serialized size may exceed the in-memory size."""
    best = None
    for tail in range(8, 64):
        end = len(data) - tail
        if end < 9 or data[end - 1] != 0x53: continue
        for o in range(0, end - 8):
            mem, disk = struct.unpack_from("<ii", data, o)
            if disk > 0 and 0 < mem < 0x100000 and o + 8 + disk == end:
                if best is None or disk > best[1]:
                    best = (mem, disk, data[o + 8:end])
    return best

def decode_pkg(path, only=None):
    pkg = Pkg(path)
    OUT.mkdir(parents=True, exist_ok=True)
    res = []
    for cls, sup, outer, name, ssize, soff in pkg.exports:
        if pkg.obj(cls) != "Function": continue
        if only and not any(x in name for x in only): continue
        fs = find_script(pkg.x[soff:soff + ssize])
        if not fs: continue
        mem, disk, code = fs
        d = DiskDec(code, pkg); lines = d.run()
        import re as _re
        starts = {int(l[1:5], 16) for l in lines}
        tg = {int(t, 16) for l in lines for t in _re.findall(r"(?:goto|push) @([0-9a-f]{4})", l)}
        ok = bool(lines) and lines[-1].endswith("END") and d.m == mem and tg <= starts
        fn = "".join(c if c.isalnum() or c in "_-" else "_" for c in f"{pkg.name}__{name}")[:150]
        (OUT / (fn + ".txt")).write_text("\n".join(lines), encoding="utf-8")
        res.append((name, mem, disk, len(lines), ok))
    return pkg, res

if __name__ == "__main__":
    for a in sys.argv[1:]:
        pkg, res = decode_pkg(a)
        for name, mem, disk, n, ok in res:
            print(f"{pkg.name}::{name}  mem={mem} disk={disk} statements={n} {'OK' if ok else 'CHECK'}")
