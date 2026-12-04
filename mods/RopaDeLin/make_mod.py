#!/usr/bin/env python3
"""Lin's Outfits for everyone - builds the mod from YOUR OWN copy of Xenoblade Chronicles X: Definitive Edition.

Many female gear pieces have two models: the normal one, and a more covered "_us" variant that only Lin wears.
This mod makes every character wear Lin's variant of those pieces.

No game data ships with this mod. The script reads one table from your dump, changes which model each of those pieces
points to, and writes the result as a small splice the XCX-PC-PORT runtime lays over sts.ard at load time.

Usage:
    python3 make_mod.py                     # reads romfs from ../../nxrt.ini ([fs] romfs), writes next to this script
    python3 make_mod.py /path/to/romfs      # or give the romfs folder (the one holding sts.arh and sts.ard)
    python3 make_mod.py --undo              # removes what this script generated
"""
import configparser
import hashlib
import shutil
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TABLE_HASH = 0x40CC7494          # the gear model table (hashed name)
FILE_HASH = 0x4FEC95D41839AD42   # the sts.arh entry that holds it
FILE_USIZE = 9968848             # its decompressed size in the supported game version
STRING_COLS = range(4, 10)       # the six model columns
LIN_COL = 8                      # the column Lin uses (5th of the six model columns)


def zstd_compress(data: bytes) -> bytes:
    try:
        from compression import zstd  # Python 3.14+
        return zstd.compress(data, level=22)
    except ImportError:
        pass
    try:
        import pyzstd
        return pyzstd.compress(data, {pyzstd.CParameter.compressionLevel: 22})
    except ImportError:
        pass
    import subprocess
    if shutil.which("zstd"):
        return subprocess.run(["zstd", "-q", "-c", "--ultra", "-22"], input=data, capture_output=True, check=True).stdout
    sys.exit("Need zstd: use Python 3.14+, or `pip install pyzstd`, or install the zstd command.")


def zstd_decompress(data: bytes) -> bytes:
    try:
        from compression import zstd
        return zstd.decompress(data)
    except ImportError:
        pass
    try:
        import pyzstd
        return pyzstd.decompress(data)
    except ImportError:
        pass
    import subprocess
    return subprocess.run(["zstd", "-q", "-d", "-c"], input=data, capture_output=True, check=True).stdout


def find_romfs(args):
    if args:
        return Path(args[0]).expanduser()
    for ini in (HERE.parent.parent / "nxrt.ini", HERE.parent.parent / "run" / "nxrt.ini"):
        if ini.exists():
            cp = configparser.ConfigParser(strict=False, inline_comment_prefixes=(";",))
            cp.read(ini, encoding="utf-8")
            r = cp.get("fs", "romfs", fallback="")
            if r:
                p = Path(r)
                return p if p.is_absolute() else (ini.parent / p)
    sys.exit("Could not find the romfs. Run: python3 make_mod.py /path/to/romfs")


def locate(arh: bytes):
    if arh[:4] != b"arh2":
        sys.exit("sts.arh is not the expected format (arh2).")
    count = struct.unpack_from("<I", arh, 4)[0]
    off = 0
    for i in range(count):
        h, c, u = struct.unpack_from("<QII", arh, 16 + 16 * i)
        if h == FILE_HASH:
            return off, c, u
        off = (off + c + 15) & ~15
    sys.exit("The gear table was not found in sts.arh: unsupported game version.")


def patch_table(d: bytearray) -> int:
    n_tables = struct.unpack_from("<I", d, 8)[0]
    for t in struct.unpack_from(f"<{n_tables}I", d, 16):
        cols, rows, base, _, co, ho, ro, rl, so, sl = struct.unpack_from("<10I", d, t + 8)
        if struct.unpack_from("<I", d, t + so + 1)[0] != TABLE_HASH:
            continue
        types = [d[t + co + 3 * c] for c in range(cols)]
        sizes = {1: 1, 2: 2, 3: 4, 4: 1, 5: 2, 6: 4, 7: 4, 8: 4, 9: 4, 10: 1, 11: 4, 12: 1, 13: 2}
        pos = [sum(sizes[x] for x in types[:c]) for c in range(cols)]
        if cols != 12 or any(types[c] != 7 for c in STRING_COLS):
            sys.exit("The gear table has an unexpected layout: unsupported game version.")
        changed = 0
        for r in range(rows):
            p = t + ro + r * rl
            lin_off = struct.unpack_from("<I", d, p + pos[LIN_COL])[0]
            s = t + so + lin_off
            name = bytes(d[s:d.index(b"\0", s)])
            if not name.endswith(b"_us"):
                continue
            for c in STRING_COLS:
                struct.pack_into("<I", d, p + pos[c], lin_off)
            changed += 1
        return changed
    sys.exit("The gear table was not found: unsupported game version.")


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    out_dir = HERE / ".ard" / "sts"
    if "--undo" in sys.argv:
        shutil.rmtree(HERE / ".ard", ignore_errors=True)
        print("Removed the generated splice. The mod now does nothing.")
        return
    romfs = find_romfs(args)
    arh_p, ard_p = romfs / "sts.arh", romfs / "sts.ard"
    if not arh_p.exists() or not ard_p.exists():
        sys.exit(f"sts.arh / sts.ard not found in {romfs}")
    off, c, u = locate(arh_p.read_bytes())
    if u != FILE_USIZE:
        sys.exit("Unexpected table size: unsupported game version.")
    with open(ard_p, "rb") as f:
        f.seek(off)
        rec = f.read(c)
    if rec[:4] != b"xbc1" or struct.unpack_from("<I", rec, 4)[0] != 3:
        sys.exit("Unexpected record format.")
    _, usz, csz = struct.unpack_from("<III", rec, 4)
    data = bytearray(zstd_decompress(rec[0x30:0x30 + csz]))
    if len(data) != usz or data[:4] != b"BDAT":
        sys.exit("Could not read the gear table.")
    changed = patch_table(data)
    comp = zstd_compress(bytes(data))
    if len(comp) > c - 0x30:
        sys.exit("The patched table does not fit in its slot.")
    new = bytearray(rec[:0x30])
    struct.pack_into("<I", new, 12, len(comp))
    new += comp
    new += b"\0" * (c - len(new))
    shutil.rmtree(HERE / ".ard", ignore_errors=True)
    out_dir.mkdir(parents=True)
    (HERE / "romfs").mkdir(exist_ok=True)
    out = out_dir / f"{off:x}.bin"
    out.write_bytes(new)
    print(f"OK: {changed} gear pieces now use Lin's model for every character.")
    print(f"Wrote {out.relative_to(HERE)} ({len(new)} bytes, sha256 {hashlib.sha256(new).hexdigest()[:16]}...)")


if __name__ == "__main__":
    main()
