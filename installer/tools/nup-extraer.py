#!/usr/bin/env python3
"""Lista o extrae un .nup (formato documentado en Longshot nx2/nup.py).

    nup-extraer.py <archivo.nup>                         lista títulos y estadísticas
    nup-extraer.py <archivo.nup> --out <dir> [--only exefs|romfs] [--title N] [--dlc]

Los archivos guardados comprimidos (códec 1, o un frame zstd cuyo tamaño declarado es el del archivo y que no es un
.zs propio del juego) se descomprimen usando la librería Python `zstandard` (sin dependencias externas en Windows/Linux)
con fallback automático al comando `zstd` si está en PATH.
"""
import argparse
import io
import os
import shutil
import struct
import subprocess
import sys

try:
    import zstandard as _zstd_mod
except ImportError:
    _zstd_mod = None

ZSTD = b"\x28\xb5\x2f\xfd"
_WIN_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def _find_zstd_cli():
    return shutil.which("zstd")


class _BoundedReader:
    """File-like wrapper that reads at most `limit` bytes from an underlying binary file."""

    def __init__(self, f, limit):
        self.f = f
        self.left = limit

    def read(self, n=-1):
        if self.left <= 0:
            return b""
        if n is None or n < 0 or n > self.left:
            n = self.left
        data = self.f.read(n)
        self.left -= len(data)
        return data

    def readable(self):
        return True


def frame_content_size(head):
    if head[:4] != ZSTD or len(head) < 18:
        return None
    fhd = head[4]
    single = (fhd >> 5) & 1
    at = 5 + (0 if single else 1) + (0, 1, 2, 4)[fhd & 3]
    n = (1 if single else 0, 2, 4, 8)[fhd >> 6]
    if not n:
        return None
    size = int.from_bytes(head[at:at + n], "little")
    return size + 256 if n == 2 else size


def _decompress_prefix(raw, nbytes=4):
    if _zstd_mod is not None:
        dctx = _zstd_mod.ZstdDecompressor()
        try:
            with dctx.stream_reader(io.BytesIO(raw), read_across_frames=False) as reader:
                return reader.read(nbytes)
        except Exception:
            return b""
    zstd_cli = _find_zstd_cli()
    if zstd_cli:
        return subprocess.run(
            [zstd_cli, "-dc"],
            input=raw,
            capture_output=True,
            creationflags=_WIN_NO_WINDOW,
        ).stdout[:nbytes]
    sys.exit("ERROR: No se encontró el módulo Python 'zstandard' ni el comando 'zstd' en PATH.")


def _decompress_stream_to_file(src_f, offset, stored, expected_size, tmp_path):
    if expected_size == 0:
        with open(tmp_path, "wb"):
            pass
        return

    if _zstd_mod is not None:
        src_f.seek(offset)
        dctx = _zstd_mod.ZstdDecompressor()
        written = 0
        chunk_cap = 4 << 20
        with open(tmp_path, "wb") as g:
            try:
                with dctx.stream_reader(_BoundedReader(src_f, stored), read_across_frames=True) as reader:
                    while written < expected_size:
                        want = min(chunk_cap, expected_size - written)
                        buf = reader.read(want)
                        if not buf:
                            break
                        g.write(buf)
                        written += len(buf)
            except _zstd_mod.ZstdError:
                # Trailing bytes from the next file in the .nup can trigger ZstdError after expected_size is reached.
                if written < expected_size:
                    raise
        if written < expected_size:
            sys.exit("descompresión zstandard incompleta (%d/%d bytes)" % (written, expected_size))
        return

    zstd_cli = _find_zstd_cli()
    if not zstd_cli:
        sys.exit(
            "ERROR: No se encontró el módulo Python 'zstandard' ni el ejecutable 'zstd'. "
            "Instalá 'pip install zstandard' o agregá zstd al PATH."
        )

    with open(tmp_path, "wb") as g:
        p = subprocess.Popen(
            [zstd_cli, "-dc", "--no-check"],
            stdin=subprocess.PIPE,
            stdout=g,
            stderr=subprocess.DEVNULL,
            creationflags=_WIN_NO_WINDOW,
        )
        src_f.seek(offset)
        left = stored
        try:
            while left:
                b = src_f.read(min(left, 8 << 20))
                if not b:
                    break
                p.stdin.write(b)
                left -= len(b)
        except BrokenPipeError:
            pass
        p.stdin.close()
        p.wait()
    if os.path.getsize(tmp_path) < expected_size:
        sys.exit("descompresión zstd incompleta (%d/%d bytes)" % (os.path.getsize(tmp_path), expected_size))
    os.truncate(tmp_path, expected_size)


class Nup:
    def __init__(self, path):
        self.f = open(path, "rb")
        h = self.f.read(0x80)
        if h[:4] != b"NUP\x01":
            sys.exit("no es un NUP")
        t = self.f.read(0x30)
        if t[:4] != b"TOC\x01":
            sys.exit("sin TOC")
        nt, nd, nf, soff, ssz = struct.unpack_from("<IQQQQ", t, 4)
        self.nd = nd
        dirs_at = 0xb0 + 0x40 * nt
        files_at = dirs_at + 24 * nd
        kids_at = files_at + 80 * nf
        strings_at = 0x80 + soff
        self.f.seek(0)
        meta = self.f.read(strings_at + ssz)
        self.strings = meta[strings_at:strings_at + ssz]
        self.titles = [dict(zip(("id", "root", "exefs", "romfs", "version"), struct.unpack_from("<QIIII", meta, 0xb0 + 0x40 * i)))
                       for i in range(nt)]
        self.dirs = [struct.unpack_from("<4I", meta, dirs_at + 24 * i) for i in range(nd)]
        self.files = []
        for i in range(nf):
            at = files_at + 80 * i
            no, nl, size, off, stored = struct.unpack_from("<IIQQQ", meta, at)
            self.files.append((no, nl, size, off, stored, meta[at + 64]))
        self.kids = struct.unpack_from("<%dI" % ((strings_at - kids_at) // 4), meta, kids_at)

    def name(self, o, n):
        return self.strings[o:o + n].decode("utf-8")

    def walk(self, d, prefix=""):
        no, nl, first, count = self.dirs[d]
        for c in self.kids[first:first + count]:
            if c < self.nd:
                yield from self.walk(c, prefix + self.name(*self.dirs[c][:2]) + "/")
            else:
                r = self.files[c - self.nd]
                yield prefix + self.name(r[0], r[1]), r

    def packed(self, r, rel):
        if r[5] == 1:
            return True
        self.f.seek(r[3])
        head = self.f.read(18)
        size = frame_content_size(head)
        if size is None or size != r[2]:
            return False
        if rel.endswith(".zs"):
            # un .zs del juego que "entra justo": empaquetado solo si adentro hay zstd otra vez
            out = _decompress_prefix(self.read_raw(r[3], min(r[4] or r[2], 1 << 16)), 4)
            return out[:4] == ZSTD
        return True

    def read_raw(self, off, n):
        self.f.seek(off)
        return self.f.read(n)

    def copy(self, r, rel, dst):
        tmp = dst + ".part"
        if self.packed(r, rel):
            stored = r[4] if r[5] == 1 and r[4] else r[2] + (1 << 16)
            _decompress_stream_to_file(self.f, r[3], stored, r[2], tmp)
        else:
            with open(tmp, "wb") as g:
                self.f.seek(r[3])
                left = r[2]
                while left:
                    b = self.f.read(min(left, 8 << 20))
                    if not b:
                        sys.exit("el .nup termina antes de tiempo")
                    g.write(b)
                    left -= len(b)
        os.replace(tmp, dst)


def extract_title(n, t, out, only=None, label=""):
    for part in ("exefs", "romfs"):
        if only and part != only or t[part] == 0xffffffff:
            continue
        files = list(n.walk(t[part]))
        total = sum(r[2] for _, r in files)
        codec1 = sum(1 for _, r in files if r[5] == 1)
        print("%s%s: %d archivos, %.1f GB, %d con códec 1" % (label, part, len(files), total / 1e9, codec1), flush=True)
        if part == "exefs" and not out:
            for rel, r in files:
                print("   %-12s %10d bytes  códec %d" % (rel, r[2], r[5]))
        if not out:
            continue
        done = 0
        for rel, r in files:
            dst = os.path.join(out, part, *rel.split("/"))
            if os.path.exists(dst) and os.path.getsize(dst) == r[2]:
                done += r[2]
                continue
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            n.copy(r, rel, dst)
            done += r[2]
            print("  %s%s %.1f/%.1f GB  %s" % (label, part, done / 1e9, total / 1e9, rel), flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("nup")
    ap.add_argument("--out")
    ap.add_argument("--only", choices=("exefs", "romfs"))
    ap.add_argument("--title", type=int)
    ap.add_argument("--dlc", action="store_true",
                    help="además extrae cada contenido adicional (título sin exefs) a <out>/dlc/<id>/romfs")
    a = ap.parse_args()
    n = Nup(a.nup)
    for i, t in enumerate(n.titles):
        print("título %d: id %016X versión %d" % (i, t["id"], t["version"]), flush=True)

    if a.title is not None:
        extract_title(n, n.titles[a.title], a.out, a.only)
        return

    prog_titles = [t for t in n.titles if t["exefs"] != 0xffffffff]
    dlc_titles = [t for t in n.titles if t["exefs"] == 0xffffffff and t["romfs"] != 0xffffffff]
    if not prog_titles:
        prog_titles = list(n.titles)
        dlc_titles = []

    # 1. Extract ExeFS from the highest-version / richest Switch 2 program title (e.g. 8 modules incl. subsdk1..3)
    if not a.only or a.only == "exefs":
        best_exefs = max(
            prog_titles,
            key=lambda t: (t["version"], len(list(n.walk(t["exefs"]))), t["id"]),
        )
        print("Extrayendo exefs desde título %016X..." % best_exefs["id"], flush=True)
        extract_title(n, best_exefs, a.out, "exefs")

    if a.only == "exefs":
        return

    # 2. Extract RomFS (+ optional DLC / Switch 2 Upgrade Packs)
    prog_with_romfs = [t for t in prog_titles if t["romfs"] != 0xffffffff]
    data_t = None
    if prog_with_romfs:
        # Base + Update titles carry RomFS (XC1, XC2, XCX): extract in ascending (version, id) order
        for t in sorted(prog_with_romfs, key=lambda t: (t["version"], t["id"])):
            extract_title(n, t, a.out, "romfs")
    elif dlc_titles:
        # Switch 2 Edition where game RomFS ships inside an add-on data title (XC3): largest DLC title is main RomFS
        data_t = max(dlc_titles, key=lambda d: sum(r[2] for _, r in n.walk(d["romfs"])))
        print("RomFS del juego en el título %016X" % data_t["id"], flush=True)
        if a.out and a.dlc:
            sub = os.path.join("dlc", "%016x" % data_t["id"])
            extract_title(n, data_t, os.path.join(a.out, sub), "romfs")
            link = os.path.join(a.out, "romfs")
            if not os.path.lexists(link):
                linked = False
                if os.name == "nt":
                    abs_tgt = os.path.abspath(os.path.join(a.out, sub, "romfs"))
                    rc = subprocess.run(
                        ["cmd", "/c", "mklink", "/J", os.path.abspath(link), abs_tgt],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        creationflags=_WIN_NO_WINDOW,
                    ).returncode
                    linked = (rc == 0)
                if not linked:
                    try:
                        os.symlink(os.path.join(sub, "romfs"), link)
                        linked = True
                    except OSError:
                        pass
                if not linked:
                    extract_title(n, data_t, a.out, "romfs")
        else:
            extract_title(n, data_t, a.out, "romfs")

    if a.dlc and a.out:
        for d in dlc_titles:
            if d is data_t:
                continue
            extract_title(n, d, os.path.join(a.out, "dlc", "%016x" % d["id"]), "romfs",
                          label="dlc %016X " % d["id"])


if __name__ == "__main__":
    main()
