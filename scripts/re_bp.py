"""Read-only: list Blueprint functions matching patterns with script sizes, and optionally dump raw bytecode to data/code/bp/."""
import sys, struct
from pathlib import Path
import bpxref as B
u, p = B.u, B.p
def listing(pats):
    funcs = B.all_functions()
    res = []
    for f in funcs:
        n = f"{B.owner(f)}::{u.obj_name(f)}"
        if any(x in n for x in pats):
            res.append((n, f, len(B.script(f))))
    return sorted(res)
if __name__ == "__main__":
    dump = "--dump" in sys.argv
    pats = [a for a in sys.argv[1:] if not a.startswith("--")]
    d = Path(__file__).resolve().parent.parent / "data" / "code" / "bp"; d.mkdir(parents=True, exist_ok=True)
    for n, f, ln in listing(pats):
        print(f"{f:#x} {ln:6d} {n}")
        if dump and ln:
            (d / (n.replace("::", "__").replace(" ", "_") + ".bin")).write_bytes(B.script(f))
