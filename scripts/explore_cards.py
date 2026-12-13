"""Read-only exploration: find hand cards / Fam tricks in memory and dump their reflected fields."""
import re
import struct
import sys

from ue import UE

KEY = re.compile(r"Skill|Trick|Hand|Card|Rule|Effect", re.I)


def val(u, base, name, typ, off, f):
    p = u.p
    a = base + off
    try:
        if typ in ("IntProperty",):
            return p.i32(a)
        if typ in ("FloatProperty",):
            return round(p.f32(a), 3)
        if typ == "DoubleProperty":
            return round(struct.unpack("<d", p.read(a, 8))[0], 3)
        if typ in ("BoolProperty", "ByteProperty", "EnumProperty"):
            return p.read(a, 1)[0]
        if typ in ("ObjectProperty", "ClassProperty", "WeakObjectProperty", "SoftObjectProperty"):
            o = p.u64(a)
            return f"{u.obj_name(o)}<{u.obj_name(u.obj_class(o))}>@{o:x}" if p.valid_ptr(o) else hex(o)
        if typ in ("ArrayProperty", "SetProperty"):
            data, n = p.u64(a), p.i32(a + 8)
            items = []
            if p.valid_ptr(data) and 0 <= n < 64:
                for i in range(n):
                    o = p.u64(data + i * 8)
                    items.append(f"{u.obj_name(o)}<{u.obj_name(u.obj_class(o))}>" if p.valid_ptr(o) else hex(o))
            return f"n={n} " + ", ".join(items)
        if typ == "NameProperty":
            return u.fname(a)
    except Exception as e:  # noqa: BLE001
        return f"err {e}"
    return ""


def dump(u, o, title=None):
    cls = u.obj_class(o)
    print(f"\n=== {title or u.obj_name(o)} <{u.obj_name(cls)}> @{o:x}")
    for n, t, off, f in u.props(cls):
        print(f"  {off:#06x} {t:20s} {n:40s} {val(u, o, n, t, off, f)}")


def main():
    u = UE()
    mode = sys.argv[1] if len(sys.argv) > 1 else "classes"
    objs = list(u.object_ptrs())
    if mode == "classes":
        for o in objs:
            cn = u.obj_name(u.obj_class(o))
            if cn in ("Class", "BlueprintGeneratedClass"):
                n = u.obj_name(o)
                if n.startswith(("BCS_", "BP_", "GA_", "DA_")) and KEY.search(n):
                    print(n)
    elif mode == "props":
        for name in sys.argv[2:]:
            c = u.find_class(name)
            print(f"\n## {name} @{c:x}")
            for n, t, off, f in u.props(c):
                print(f"  {off:#06x} {t:20s} {n}")
    elif mode == "inst":
        # dump live instances whose class name matches arg regex (skip CDO/archetypes)
        pat = re.compile(sys.argv[2])
        for o in objs:
            flags = u.p.u32(o + 8)
            if flags & 0x30:
                continue
            cn = u.obj_name(u.obj_class(o))
            if pat.search(cn):
                dump(u, o)


if __name__ == "__main__":
    main()
