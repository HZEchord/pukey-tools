"""Read-only: find direct call/jmp sites in the game module that target given function offsets."""
import struct, sys
from mem import Process

def find(targets, p=None):
    p = p or Process()
    targets = set(targets); hits = []
    CH = 0x400000
    for start in range(0, p.size, CH):
        buf = p.read(p.base + start, min(CH + 8, p.size - start))
        if not buf:
            continue
        i = -1
        for op in (b"\xe8", b"\xe9"):
            i = buf.find(op)
            while i != -1 and i + 5 <= len(buf):
                rel = struct.unpack_from("<i", buf, i + 1)[0]
                t = start + i + 5 + rel
                if t in targets:
                    hits.append((start + i, op[0], t))
                i = buf.find(op, i + 1)
    return sorted(set(hits))

if __name__ == "__main__":
    for site, op, t in find([int(a, 16) for a in sys.argv[1:]]):
        print(f"{site:#x} {'call' if op == 0xe8 else 'jmp '} -> {t:#x}")
