"""Minimal read-only Unreal Engine 5 reflection walker (FNamePool, GUObjectArray, FProperty)."""
import struct

from mem import Process

UOBJ_CLASS, UOBJ_NAME, UOBJ_OUTER, UOBJ_INDEX = 0x10, 0x18, 0x20, 0x0C


class UE:
    def __init__(self, proc=None):
        self.p = proc or Process()
        self._names = {}
        self.namepool = self._find_namepool()
        self.objarray, self.item_size = self._find_objarray()
        self._layout = None

    # ---------- FName ----------
    def _find_namepool(self):
        p = self.p
        for h in p.scan(b"None", private_only=True, limit=4000):
            if p.read(h + 6, 12) == b"ByteProperty":
                blk = h - 2
                refs = p.scan(struct.pack("<Q", blk), lo=p.base, hi=p.base + p.size, limit=5)
                if refs:
                    return refs[0] - 0x10
        raise RuntimeError("FNamePool not found")

    def name(self, idx):
        if idx in self._names:
            return self._names[idx]
        block, off = idx >> 16, (idx & 0xFFFF) * 2
        bp = self.p.u64(self.namepool + 0x10 + block * 8)
        s = "?"
        if bp:
            hdr = self.p.read(bp + off, 2)
            if hdr:
                h = struct.unpack("<H", hdr)[0]
                wide, ln = h & 1, h >> 6
                raw = self.p.read(bp + off + 2, ln * (2 if wide else 1)) or b""
                s = raw.decode("utf-16le" if wide else "latin1", "replace")
        self._names[idx] = s
        return s

    def fname(self, addr):
        idx, num = struct.unpack("<II", self.p.read(addr, 8) or b"\0" * 8)
        n = self.name(idx)
        return n if num == 0 else f"{n}_{num - 1}"

    # ---------- GUObjectArray ----------
    # UE 5.8 (this build) has two object tables:
    #  * a module-anchored index table { Item32* Items; int32 Num; int32 Max } (32-byte items,
    #    UObject* at +8) that is missing some objects, and
    #  * the complete heap item array (24-byte items, UObject* at +0) with no static pointer to it.
    # We use the module table for Num and to get object #0, then locate the complete array by
    # scanning for a pointer to object #0 and validating InternalIndex. Cached per process id.
    ITEM_OBJ = 0
    # When frozen into an exe, keep the cache in %LOCALAPPDATA%\PukeyOverlay instead of the temp unpack dir.
    CACHE = (__import__("pathlib").Path(__import__("os").environ.get("LOCALAPPDATA", ".")) / "PukeyOverlay"
             / "objarray_cache.txt") if getattr(__import__("sys"), "frozen", False) else         __import__("pathlib").Path(__file__).resolve().parent.parent / "data" / "objarray_cache.txt"

    def _find_objarray(self):
        p = self.p
        anchor = None
        for base, size in p.regions(p.base, p.base + p.size):
            data = p.read(base, size)
            if not data:
                continue
            for off in range(0, len(data) - 16, 8):
                items, num, mx = struct.unpack_from("<Qii", data, off)
                if not (p.valid_ptr(items) and 10000 < num <= mx <= 0x4000000):
                    continue
                if all(p.u32(p.u64(items + i * 32 + 8) + UOBJ_INDEX) == i for i in range(1, 32)):
                    anchor = base + off
                    break
            if anchor:
                break
        if not anchor:
            raise RuntimeError("object index table not found")
        self.num_addr = anchor + 8
        try:
            pid, addr = self.CACHE.read_text().split()
            if int(pid) == p.pid and self._valid_items(int(addr, 16)):
                return int(addr, 16), 24
        except (OSError, ValueError):
            pass
        obj0 = p.u64(p.u64(anchor) + 8)
        for h in p.scan(struct.pack("<Q", obj0), limit=200):
            if self._valid_items(h):
                self.CACHE.parent.mkdir(parents=True, exist_ok=True)
                self.CACHE.write_text(f"{p.pid} {h:x}")
                return h, 24
        raise RuntimeError("GUObjectArray not found")

    def _valid_items(self, items):
        return all(self.p.u32(self.p.u64(items + i * 24) + UOBJ_INDEX) == i for i in range(1, 64))

    def num_objects(self):
        return self.p.i32(self.num_addr)

    def items_base(self):
        return self.objarray

    def obj(self, i):
        return self.p.u64(self.objarray + i * self.item_size + self.ITEM_OBJ)

    def object_ptrs(self):
        """All live UObject pointers: union of the module index table (+8 / +16 slots)
        and the heap item array (which does not see newly spawned objects)."""
        p, n = self.p, self.num_objects()
        anchor = self.num_addr - 8
        A = p.read(p.u64(anchor), n * 32) or b""
        B = p.read(self.objarray, n * 24) or b""
        seen = set()
        for i in range(n):
            for raw, off in ((A, i * 32 + 8), (A, i * 32 + 16), (B, i * 24)):
                if off + 8 <= len(raw):
                    o = struct.unpack_from("<Q", raw, off)[0]
                    if o and o not in seen and o & 7 == 0 and p.valid_ptr(o):
                        seen.add(o)
        return seen

    def objects(self):
        for i in range(self.num_objects()):
            o = self.obj(i)
            if o:
                yield i, o
        known = {self.obj(i) for i in range(self.num_objects())}
        for o in self.object_ptrs() - known:
            if self.p.valid_ptr(self.obj_class(o)):
                yield -1, o

    def obj_name(self, o):
        return self.fname(o + UOBJ_NAME)

    def obj_class(self, o):
        return self.p.u64(o + UOBJ_CLASS)

    def full_name(self, o):
        parts, cur = [], o
        while cur:
            parts.append(self.obj_name(cur))
            cur = self.p.u64(cur + UOBJ_OUTER)
        return self.obj_name(self.obj_class(o)) + " " + ".".join(reversed(parts))

    def find_objects(self, class_name=None, name=None, limit=None):
        out = []
        for _, o in self.objects():
            if name and self.obj_name(o) != name:
                continue
            if class_name and self.obj_name(self.obj_class(o)) != class_name:
                continue
            out.append(o)
            if limit and len(out) >= limit:
                break
        return out

    def is_a(self, o, class_name):
        c = self.obj_class(o)
        L = self.layout()
        while c:
            if self.obj_name(c) == class_name:
                return True
            c = self.p.u64(c + L["super"])
        return False

    # ---------- reflection layout (verified against this UE 5.8 build) ----------
    LAYOUT = {
        "super": 0x40,       # UStruct::SuperStruct
        "children": 0x48,    # UStruct::Children (UFunctions)
        "childprops": 0x50,  # UStruct::ChildProperties (FField*)
        "fclass": 0x08,      # FField::ClassPrivate (FFieldClass*, name at +8)
        "fnext": 0x18,       # FField::Next
        "fname": 0x20,       # FField::NamePrivate
        "arraydim": 0x30,
        "elemsize": 0x34,
        "offset": 0x44,      # FProperty::Offset_Internal
    }

    def prop_offset(self, class_name, prop_name):
        c = self.find_class(class_name)
        for n, _, off, _ in self.props(c):
            if n == prop_name:
                return off
        raise KeyError(f"{class_name}.{prop_name}")

    def layout(self):
        return self.LAYOUT

    def field_type(self, f):
        return self.fname(self.p.u64(f + self.LAYOUT["fclass"]) + 8)

    def _raw_props(self, cls, L):
        out, f = [], self.p.u64(cls + L["childprops"])
        while self.p.valid_ptr(f) and len(out) < 500:
            out.append((f, self.fname(f + L["fname"])))
            f = self.p.u64(f + L["fnext"])
        return out

    def props(self, cls, inherited=True):
        """Return list of (name, type, offset, field_addr)."""
        L = self.layout()
        res, c = [], cls
        while c:
            for f, n in self._raw_props(c, L):
                res.append((n, self.field_type(f), self.p.i32(f + L["offset"]), f))
            if not inherited:
                break
            c = self.p.u64(c + L["super"])
        return res

    def find_class(self, name):
        for o in self.find_objects(name=name):
            if self.obj_name(self.obj_class(o)) in ("Class", "BlueprintGeneratedClass"):
                return o
        return 0
