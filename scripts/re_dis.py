"""Read-only: disassemble functions to data/code/<name>_<rva>.asm.  usage: re_dis.py name=rva[:maxlen] ...
With 'thunk:' prefix on name, also prints direct call targets (to find the impl behind an exec thunk)."""
import sys, io, contextlib
from pathlib import Path
import disasm as D
out = Path(__file__).resolve().parent.parent / "data" / "code"
def dis(name, rva, maxlen=0x1200):
    ins, calls = D.func(rva, maxlen)
    lines = [f";;; {name} @ +{rva:#x} ({len(ins)} instructions)"]
    for i in ins:
        lines.append(f"  {i.address:08x}  {i.mnemonic:8s} {i.op_str}")
    (out / f"{name}_{rva:x}.asm").write_text("\n".join(lines), encoding="utf-8")
    return ins, calls
if __name__ == "__main__":
    for a in sys.argv[1:]:
        name, r = a.split("=")
        ml = 0x1200
        if ":" in r: r, m = r.split(":"); ml = int(m, 16)
        ins, calls = dis(name, int(r, 16), ml)
        print(name, r, len(ins), "ins; calls:", " ".join(f"{c:#x}" for c in calls))
