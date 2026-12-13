"""Read-only: disassemble a function of the running game by module offset (uses capstone from tools/pylibs)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools" / "pylibs"))
import capstone  # noqa: E402
from capstone import x86_const as X  # noqa: E402

from mem import Process  # noqa: E402

p = Process()
md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
md.detail = True


def func(rva, maxlen=0x1200):
    """Linear sweep from rva until a ret/jmp that no earlier forward branch jumps past."""
    code = p.read(p.base + rva, maxlen)
    out, far, calls = [], 0, []
    for ins in md.disasm(code, rva):
        out.append(ins)
        if ins.id == X.X86_INS_CALL and ins.operands[0].type == X.X86_OP_IMM:
            calls.append(ins.operands[0].imm)
        if X.X86_GRP_JUMP in ins.groups and ins.operands[0].type == X.X86_OP_IMM:
            t = ins.operands[0].imm
            if rva <= t < rva + maxlen:
                far = max(far, t)
        if (ins.id in (X.X86_INS_RET, X.X86_INS_INT3) or ins.id == X.X86_INS_JMP) and ins.address >= far:
            break
    return out, calls


def show(rva, title=""):
    ins_list, calls = func(rva)
    print(f"\n;;; {title} @ +{rva:#x}  ({len(ins_list)} instructions)")
    for i in ins_list:
        print(f"  {i.address:08x}  {i.mnemonic:8s} {i.op_str}")
    return calls


if __name__ == "__main__":
    for a in sys.argv[1:]:
        show(int(a, 16), a)
