"""Dump DA_LocalizeTextData_* assets into TSV (key, zh-Hant, en, ja).

Read-only: reads extracted legacy assets under ../extracted, writes ../data/text/*.tsv.
Layout observed: header list of 15 culture codes, then repeated [key, 15 strings].
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "extracted/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Text"
OUT = ROOT / "data/text"
KEY_RE = re.compile(r"^[A-Za-z0-9_\-]+$")


def read_fstrings(d: bytes):
    i, out = 0, []
    n_total = len(d)
    while i < n_total - 4:
        n = int.from_bytes(d[i:i + 4], "little", signed=True)
        if 1 <= n < 20000 and i + 4 + n <= n_total and d[i + 4 + n - 1] == 0:
            s = d[i + 4:i + 4 + n - 1]
            if all(32 <= c < 127 or c in (9, 10, 13) for c in s):
                out.append(s.decode())
                i += 4 + n
                continue
        if -20000 < n <= -1 and i + 4 - 2 * n <= n_total and d[i + 4 - 2 * n - 2:i + 4 - 2 * n] == b"\0\0":
            try:
                out.append(d[i + 4:i + 4 - 2 * n - 2].decode("utf-16le"))
                i += 4 - 2 * n
                continue
            except UnicodeDecodeError:
                pass
        i += 1
    return out


def parse(strings):
    try:
        start = strings.index("ja")
    except ValueError:
        return [], []
    langs = [s.lower() for s in strings[start:start + 15]]
    rows, i = [], start + 15
    while i + 15 < len(strings):
        key = strings[i]
        if KEY_RE.match(key):
            vals = strings[i + 1:i + 16]
            rows.append((key, vals))
            i += 16
        else:
            i += 1
    return langs, rows


def clean(s):
    return s.replace("\r", "").replace("\n", "\\n").replace("\t", " ")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for f in sorted(SRC.glob("*.uexp")):
        langs, rows = parse(read_fstrings(f.read_bytes()))
        if not rows:
            print("skip", f.name)
            continue
        zh, en, ja = langs.index("zh-hant"), langs.index("en"), langs.index("ja")
        name = f.stem.replace("DA_LocalizeTextData_", "")
        with open(OUT / f"{name}.tsv", "w", encoding="utf-8") as o:
            o.write("key\tzh-Hant\ten\tja\n")
            for key, v in rows:
                o.write(f"{key}\t{clean(v[zh])}\t{clean(v[en])}\t{clean(v[ja])}\n")
        print(f"{name}: {len(rows)} rows")


if __name__ == "__main__":
    sys.exit(main())
