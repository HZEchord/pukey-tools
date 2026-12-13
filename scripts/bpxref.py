"""Read-only: which Blueprint functions (bytecode) reference given native UFunctions / classes by pointer."""
import struct, sys
from ue import UE
u = UE(); p = u.p; L = u.LAYOUT
SCRIPT = 0x60  # UStruct::Script (TArray<uint8>) in this build; verified by finding hits

def all_functions():
    out = []
    for o in u.object_ptrs():
        try:
            if u.obj_name(u.obj_class(o)) == "Function":
                out.append(o)
        except Exception:
            pass
    return out

def script(f):
    data, n = p.u64(f + SCRIPT), p.u32(f + SCRIPT + 8)
    if not p.valid_ptr(data) or not 0 < n < 0x40000:
        return b""
    return p.read(data, n) or b""

def owner(o):
    try:
        return u.obj_name(p.u64(o + 0x20))
    except Exception:
        return "?"

if __name__ == "__main__":
    pats = sys.argv[1:]
    funcs = all_functions()
    byaddr = {f: f"{owner(f)}::{u.obj_name(f)}" for f in funcs}
    targets = {f: n for f, n in byaddr.items() if any(x in n for x in pats)}
    print(len(funcs), "functions;", len(targets), "targets")
    for f in funcs:
        s = script(f)
        if not s:
            continue
        hit = [n for t, n in targets.items() if struct.pack("<Q", t) in s]
        if hit:
            print(f"\n{byaddr[f]}  (script {len(s)} bytes) references: {hit}")
            # every UFunction pointer in the bytecode, in order = rough call sequence
            seq = []
            for i in range(0, len(s) - 7):
                v = struct.unpack_from("<Q", s, i)[0]
                if v in byaddr and (not seq or seq[-1] != byaddr[v]):
                    seq.append(byaddr[v])
            print("   calls:", " > ".join(x.split("::", 1)[1] if x.startswith("Kismet") else x for x in seq)[:3000])
