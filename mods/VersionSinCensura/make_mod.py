#!/usr/bin/env python3
"""Uncensored Version (inverse of the Ultra Censored Version) - builds the mod from YOUR OWN copy of Xenoblade Chronicles X: Definitive Edition.

Many female gear pieces have two models: the normal one, and a more covered "_us" variant that only Lin wears.
This mod does the inverse: it points those pieces back to the normal model, so Lin (and everyone) use the normal piece.

No game data ships with this mod. The script reads one table from your dump, changes which model each of those pieces
points to, and writes the result as a small splice the XCX-PC-PORT runtime lays over sts.ard at load time.

The launcher calls build() directly (installer option and Mods tab). By hand:
    python3 make_mod.py                     # reads romfs from ../../nxrt.ini ([fs] romfs), writes next to this script
    python3 make_mod.py /path/to/romfs      # or give the romfs folder (the one holding sts.arh and sts.ard)
    python3 make_mod.py --undo              # removes what this script generated
"""
import configparser
import ctypes
import ctypes.util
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
NORMAL_COL = 4                   # the column with the normal (non "_us") model
ZSTD_LEVEL = 22


class ModError(Exception):
    pass


# ---- zstd: Python 3.14 stdlib, pyzstd, the system libzstd (present on every desktop distro), or the zstd command ----
def _libzstd():
    for name in (ctypes.util.find_library("zstd"), "libzstd.so.1", "libzstd.so"):
        if not name:
            continue
        try:
            lib = ctypes.CDLL(name)
        except OSError:
            continue
        lib.ZSTD_compressBound.restype = ctypes.c_size_t
        lib.ZSTD_compressBound.argtypes = [ctypes.c_size_t]
        lib.ZSTD_compress.restype = ctypes.c_size_t
        lib.ZSTD_compress.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_int]
        lib.ZSTD_decompress.restype = ctypes.c_size_t
        lib.ZSTD_decompress.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t]
        lib.ZSTD_isError.restype = ctypes.c_uint
        lib.ZSTD_isError.argtypes = [ctypes.c_size_t]
        return lib
    return None


def _ensure_zstandard():
    try:
        import zstandard
        return zstandard
    except ImportError:
        pass
    # Check port .venv site-packages on Windows/Linux if running from system Python
    for anc in (HERE, *HERE.parents):
        for sp in (anc / ".venv" / "Lib" / "site-packages", *anc.glob(".venv/lib/python*/site-packages")):
            if sp.is_dir():
                s = str(sp)
                if s not in sys.path:
                    sys.path.insert(0, s)
                try:
                    import zstandard
                    return zstandard
                except ImportError:
                    pass
    return None


def zstd_compress(data: bytes) -> bytes:
    try:
        from compression import zstd  # Python 3.14+
        return zstd.compress(data, level=ZSTD_LEVEL)
    except ImportError:
        pass
    zstd_mod = _ensure_zstandard()
    if zstd_mod is not None:
        return zstd_mod.ZstdCompressor(level=ZSTD_LEVEL).compress(data)
    try:
        import pyzstd
        return pyzstd.compress(data, {pyzstd.CParameter.compressionLevel: ZSTD_LEVEL})
    except ImportError:
        pass
    lib = _libzstd()
    if lib:
        cap = lib.ZSTD_compressBound(len(data))
        dst = ctypes.create_string_buffer(cap)
        n = lib.ZSTD_compress(dst, cap, data, len(data), ZSTD_LEVEL)
        if lib.ZSTD_isError(n):
            raise ModError("zstd compression failed.")
        return dst.raw[:n]
    if shutil.which("zstd"):
        import subprocess
        return subprocess.run(["zstd", "-q", "-c", "--ultra", f"-{ZSTD_LEVEL}"], input=data, capture_output=True, check=True).stdout
    raise ModError("zstd not found: install Python 'zstandard' (pip install zstandard) or the zstd package.")


def zstd_decompress(data: bytes, size: int) -> bytes:
    try:
        from compression import zstd
        return zstd.decompress(data)
    except ImportError:
        pass
    zstd_mod = _ensure_zstandard()
    if zstd_mod is not None:
        return zstd_mod.ZstdDecompressor().decompress(data, max_output_size=size)
    try:
        import pyzstd
        return pyzstd.decompress(data)
    except ImportError:
        pass
    lib = _libzstd()
    if lib:
        dst = ctypes.create_string_buffer(size)
        n = lib.ZSTD_decompress(dst, size, data, len(data))
        if lib.ZSTD_isError(n) or n != size:
            raise ModError("zstd decompression failed.")
        return dst.raw[:n]
    if shutil.which("zstd"):
        import subprocess
        return subprocess.run(["zstd", "-q", "-d", "-c"], input=data, capture_output=True, check=True).stdout
    raise ModError("zstd not found: install Python 'zstandard' (pip install zstandard) or the zstd package.")


# ---- the game data -----------------------------------------------------------------------------------------------
def romfs_from_ini(mod_dir: Path) -> Path:
    for ini in (mod_dir.parent.parent / "nxrt.ini", mod_dir.parent.parent / "run" / "nxrt.ini"):
        if ini.exists():
            cp = configparser.ConfigParser(strict=False, inline_comment_prefixes=(";",), interpolation=None)
            cp.read(ini, encoding="utf-8")
            r = cp.get("fs", "romfs", fallback="")
            if r:
                p = Path(r).expanduser()
                return p if p.is_absolute() else (ini.parent / p)
    raise ModError("Could not find the romfs. Run: python3 make_mod.py /path/to/romfs")


def locate(arh: bytes):
    if arh[:4] != b"arh2":
        raise ModError("sts.arh is not the expected format (arh2).")
    count = struct.unpack_from("<I", arh, 4)[0]
    off = 0
    for i in range(count):
        h, c, u = struct.unpack_from("<QII", arh, 16 + 16 * i)
        if h == FILE_HASH:
            return off, c, u
        off = (off + c + 15) & ~15
    raise ModError("The gear table was not found in sts.arh: unsupported game version.")


def patch_table(d: bytearray) -> int:
    sizes = {1: 1, 2: 2, 3: 4, 4: 1, 5: 2, 6: 4, 7: 4, 8: 4, 9: 4, 10: 1, 11: 4, 12: 1, 13: 2}
    n_tables = struct.unpack_from("<I", d, 8)[0]
    for t in struct.unpack_from(f"<{n_tables}I", d, 16):
        cols, rows, base, _, co, ho, ro, rl, so, sl = struct.unpack_from("<10I", d, t + 8)
        if struct.unpack_from("<I", d, t + so + 1)[0] != TABLE_HASH:
            continue
        types = [d[t + co + 3 * c] for c in range(cols)]
        if cols != 12 or any(types[c] != 7 for c in STRING_COLS):
            raise ModError("The gear table has an unexpected layout: unsupported game version.")
        pos = [sum(sizes[x] for x in types[:c]) for c in range(cols)]
        changed = 0
        for r in range(rows):
            p = t + ro + r * rl
            lin_off = struct.unpack_from("<I", d, p + pos[LIN_COL])[0]
            s = t + so + lin_off
            if not bytes(d[s:d.index(b"\0", s)]).endswith(b"_us"):
                continue
            normal_off = struct.unpack_from("<I", d, p + pos[NORMAL_COL])[0]
            for c in STRING_COLS:
                struct.pack_into("<I", d, p + pos[c], normal_off)
            changed += 1
        return changed
    raise ModError("The gear table was not found: unsupported game version.")


def build(romfs: Path, mod_dir: Path = HERE) -> str:
    """Writes <mod_dir>/.ard/sts/<offset>.bin (and an empty romfs/) from the dump at romfs. Returns a summary."""
    romfs, mod_dir = Path(romfs), Path(mod_dir)
    arh_p, ard_p = romfs / "sts.arh", romfs / "sts.ard"
    if not arh_p.exists() or not ard_p.exists():
        raise ModError(f"sts.arh / sts.ard not found in {romfs}")
    off, c, u = locate(arh_p.read_bytes())
    if u != FILE_USIZE:
        raise ModError("Unexpected table size: unsupported game version.")
    with open(ard_p, "rb") as f:
        f.seek(off)
        rec = f.read(c)
    if rec[:4] != b"xbc1" or struct.unpack_from("<I", rec, 4)[0] != 3:
        raise ModError("Unexpected record format.")
    _, usz, csz = struct.unpack_from("<III", rec, 4)
    data = bytearray(zstd_decompress(rec[0x30:0x30 + csz], usz))
    if len(data) != usz or data[:4] != b"BDAT":
        raise ModError("Could not read the gear table.")
    changed = patch_table(data)
    comp = zstd_compress(bytes(data))
    if len(comp) > c - 0x30:
        raise ModError("The patched table does not fit in its slot.")
    new = bytearray(rec[:0x30])
    struct.pack_into("<I", new, 12, len(comp))
    new += comp
    new += b"\0" * (c - len(new))
    # Write next to the final place, then swap, so a failed run never leaves half a mod.
    tmp = mod_dir / ".ard.tmp"
    shutil.rmtree(tmp, ignore_errors=True)
    (tmp / "sts").mkdir(parents=True)
    (tmp / "sts" / f"{off:x}.bin").write_bytes(new)
    shutil.rmtree(mod_dir / ".ard", ignore_errors=True)
    tmp.rename(mod_dir / ".ard")
    (mod_dir / "romfs").mkdir(exist_ok=True)
    return f"{changed} gear pieces now use the NORMAL model (Lin included)."


def is_built(mod_dir: Path = HERE) -> bool:
    d = Path(mod_dir) / ".ard" / "sts"
    return d.is_dir() and any(p.suffix == ".bin" for p in d.iterdir())


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if "--undo" in sys.argv:
        shutil.rmtree(HERE / ".ard", ignore_errors=True)
        print("Removed the generated splice. The mod now does nothing.")
        return
    try:
        romfs = Path(args[0]).expanduser() if args else romfs_from_ini(HERE)
        print("OK: " + build(romfs, HERE))
    except ModError as e:
        sys.exit(f"Error: {e}")


if __name__ == "__main__":
    main()
