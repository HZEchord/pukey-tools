"""Read-only: dump the reflected contents of the game's data assets (rules, drinks, cards, decks)
from the running game's memory into data/assets_dump.txt. Used to build the offline simulator."""
import struct
import sys
from pathlib import Path

from ue import UE

u = UE()
p = u.p
L = u.LAYOUT
INNER = 0x78   # FArrayProperty::Inner / FStructProperty::Struct / FMapProperty::ValueProp
MAPKEY = 0x70  # FMapProperty::KeyProp


def fprops(struct_ptr):
    out, c = [], struct_ptr
    while p.valid_ptr(c):
        for f, n in u._raw_props(c, L):
            out.append((n, u.field_type(f), p.i32(f + L["offset"]), f))
        c = p.u64(c + L["super"])
    return out


def objname(o):
    try:
        return u.obj_name(o) if p.valid_ptr(o) and p.valid_ptr(u.obj_class(o)) else None
    except Exception:
        return None


def value(addr, f, typ, depth):
    try:
        if typ == "IntProperty":
            return p.i32(addr)
        if typ in ("UInt32Property",):
            return p.u32(addr)
        if typ == "FloatProperty":
            return round(p.f32(addr), 4)
        if typ == "DoubleProperty":
            return round(struct.unpack("<d", p.read(addr, 8))[0], 4)
        if typ in ("BoolProperty",):
            boff, mask = p.read(f + 0x71, 1)[0], p.read(f + 0x72, 1)[0] or 0xFF  # FBoolProperty ByteOffset/ByteMask
            return bool(p.read(addr + boff, 1)[0] & mask)
        if typ in ("ByteProperty", "EnumProperty", "Int8Property"):
            return p.read(addr, 1)[0]
        if typ == "NameProperty":
            return u.fname(addr)
        if typ == "StrProperty":
            d, n = p.u64(addr), p.i32(addr + 8)
            return p.read(d, (n - 1) * 2).decode("utf-16-le", "replace") if p.valid_ptr(d) and 0 < n < 512 else ""
        if typ in ("ObjectProperty", "ClassProperty"):
            return objname(p.u64(addr))
        if typ in ("SoftObjectProperty", "SoftClassProperty"):
            # TSoftObjectPtr: weak ptr (8) then FSoftObjectPath {PackageName, AssetName, SubPath}
            a, b = u.fname(addr + 0x8), u.fname(addr + 0x10)
            return "soft:" + (b if b and b != "None" else str(a).rsplit("/", 1)[-1])
        if typ == "TextProperty":
            return "text"
        if depth <= 0:
            return "…"
        if typ == "StructProperty":
            st = p.u64(f + 0x70)  # FStructProperty::Struct (FProperty is 0x70 bytes in this build)
            return {n: value(addr + off, ff, t, depth - 1) for n, t, off, ff in fprops(st)}
        if typ == "ArrayProperty":
            inner = p.u64(f + INNER)
            it, isz = u.field_type(inner), p.i32(inner + L["elemsize"])
            d, n = p.u64(addr), p.i32(addr + 8)
            if not p.valid_ptr(d) or not 0 < n <= 400:
                return []
            return [value(d + i * isz, inner, it, depth - 1) for i in range(n)]
        if typ == "MapProperty":
            kf, vf = p.u64(f + MAPKEY), p.u64(f + INNER)
            kt, vt = u.field_type(kf), u.field_type(vf)
            voff, vsz = p.i32(vf + L["offset"]), p.i32(vf + L["elemsize"])
            pair = (voff + vsz + 7) & ~7
            stride = pair + 8
            d, n = p.u64(addr), p.i32(addr + 8)
            if not p.valid_ptr(d) or not 0 < n <= 400:
                return {}
            bits_inline = int.from_bytes(p.read(addr + 0x10, 16), "little")
            bits_ptr = p.u64(addr + 0x20)
            out = {}
            for i in range(n):
                if n <= 128:
                    ok = bits_inline >> i & 1
                else:
                    b = p.read(bits_ptr + i // 8, 1)
                    ok = b and b[0] >> (i % 8) & 1
                if ok:
                    e = d + i * stride
                    out[str(value(e, kf, kt, depth - 1))] = value(e + voff, vf, vt, depth - 1)
            return out
    except Exception as ex:  # noqa: BLE001
        return f"err:{ex}"
    return f"<{typ}>"


def dump(o, depth=5):
    cls = u.obj_class(o)
    return {n: value(o + off, f, t, depth) for n, t, off, f in u.props(cls)
            if n not in ("NativeClass",)}


def main():
    import json
    want = sys.argv[1:] or ["DataAsset"]
    out = {}
    for o in u.object_ptrs():
        try:
            cn = u.obj_name(u.obj_class(o))
            if p.u32(o + 8) & 0x30:
                continue
        except Exception:
            continue
        if cn.startswith("BCS_") and any(w in cn for w in want):
            name = u.obj_name(o)
            if name.startswith(("DA_", "DT_")):
                out[f"{cn}:{name}"] = dump(o)
    dest = Path(__file__).resolve().parent.parent / "data" / "assets_dump.json"
    dest.write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    print(len(out), "assets ->", dest)
    from collections import Counter
    print(Counter(k.split(":")[0] for k in out))


if __name__ == "__main__":
    main()
