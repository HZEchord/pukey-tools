"""Offline+reflection: decode unversioned-property data assets from the project's extracted packages, using the
running game's reflection (read-only) only to learn property order/types.  usage: uasset_data.py <ClassName> <path> [...]
Writes nothing; prints JSON. Import: load(class_name, path) -> dict."""
import json, struct, sys
from pathlib import Path
import uasset_bp as U
import dump_assets as D
u, p, L = D.u, D.p, D.u.LAYOUT

def schema(st):
    """Properties in serialization order: own ChildProperties list first, then the super chain."""
    return D.fprops(st)

class R:
    def __init__(self, pkg, data): self.k = pkg; self.d = data; self.i = 0
    def u8(self): v = self.d[self.i]; self.i += 1; return v
    def u16(self): v = struct.unpack_from("<H", self.d, self.i)[0]; self.i += 2; return v
    def i32(self): v = struct.unpack_from("<i", self.d, self.i)[0]; self.i += 4; return v
    def f32(self): v = struct.unpack_from("<f", self.d, self.i)[0]; self.i += 4; return v
    def name(self):
        a, b = struct.unpack_from("<ii", self.d, self.i); self.i += 8; return self.k.fn(a, b)
    def fstr(self):
        n = self.i32()
        if n == 0: return ""
        if n < 0:
            s = self.d[self.i:self.i - 2 * n - 2].decode("utf-16-le"); self.i += -2 * n; return s
        s = self.d[self.i:self.i + n - 1].decode("latin1"); self.i += n; return s
    def header(self):
        frags, zero_bits = [], 0
        while True:
            v = self.u16()
            skip, has_zero, last, num = v & 0x7F, bool(v & 0x80), bool(v & 0x100), v >> 9
            frags.append((skip, num, has_zero))
            if has_zero: zero_bits += num
            if last: break
        mask = 0
        if zero_bits:
            nbytes = 1 if zero_bits <= 8 else 2 if zero_bits <= 16 else ((zero_bits + 31) // 32) * 4
            mask = int.from_bytes(self.d[self.i:self.i + nbytes], "little"); self.i += nbytes
        out, idx, zb = [], 0, 0
        for skip, num, has_zero in frags:
            idx += skip
            for _ in range(num):
                z = False
                if has_zero: z = bool(mask >> zb & 1); zb += 1
                out.append((idx, z)); idx += 1
        return out
    def struct(self, st):
        sch = schema(st); out = {}
        for idx, zero in self.header():
            n, t, off, f = sch[idx]
            try:
                out[n] = self.zero(t) if zero else self.value(t, f)
            except ValueError as ex:
                out["_stopped"] = f"{n}: {ex}"; self.partial = True; break
        return out
    @staticmethod
    def zero(t): return {"BoolProperty": False, "FloatProperty": 0.0, "ArrayProperty": [], "StructProperty": {}}.get(t, 0)
    def value(self, t, f):
        if t == "IntProperty": return self.i32()
        if t == "FloatProperty": return round(self.f32(), 4)
        if t in ("BoolProperty", "ByteProperty", "EnumProperty"): return self.u8()
        if t == "NameProperty": return self.name()
        if t == "StrProperty": return self.fstr()
        if t in ("ObjectProperty", "ClassProperty"): return self.k.obj(self.i32())
        if t in ("SoftObjectProperty", "SoftClassProperty"):
            pk = self.name(); an = self.name(); sub = self.fstr(); return an if an != "None" else None
        if t == "StructProperty":
            st = p.u64(f + 0x70); sn = u.obj_name(st)
            if sn == "GameplayTag": return self.name()
            if sn == "Vector2D": return struct.unpack_from("<2d", self.d, (self.i, self.__setattr__("i", self.i + 16))[0])
            return self.struct(st)
        if t == "ArrayProperty":
            inner = p.u64(f + 0x78); it = u.field_type(inner); n = self.i32()
            return [self.value(it, inner) for _ in range(n)]
        if t == "TextProperty":
            self.i32(); h = struct.unpack_from("<b", self.d, self.i)[0]; self.i += 1
            if h == -1:
                return self.fstr() if self.i32() else ""
            if h == 0:
                self.fstr(); k = self.fstr(); return self.fstr() or k
            if h == 11:
                tb = self.name(); return f"{tb}:{self.fstr()}"
            raise ValueError(f"text history {h} at {self.i:#x}")
        if t == "MapProperty":
            raise ValueError(f"map at {self.i:#x}")
        raise ValueError(f"unsupported {t} at {self.i:#x}")

def load(class_name, path):
    pkg = U.Pkg(path)
    cls = u.find_class(class_name)
    e = [e for e in pkg.exports if e[3] == pkg.name][0]
    r = R(pkg, pkg.x[e[5]:e[5] + e[4]])
    return r.struct(cls)

if __name__ == "__main__":
    cn = sys.argv[1]
    for a in sys.argv[2:]:
        print(Path(a).stem, json.dumps(load(cn, a), ensure_ascii=False))
