#!/usr/bin/env python3
"""Parallel Windows x64 compiler & archiver for lifted Switch 2 modules (clang-cl + llvm-lib)."""
import concurrent.futures
import ctypes
import hashlib
import os
import subprocess
import sys
import threading
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
ROOT = SCRIPT_DIR.parents[1]
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from toolchain import discover_toolchain, format_missing_help

_WIN_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
MODULES = ("main", "sdk", "subsdk0", "rtld")

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def _cpu_simd_flags():
    flags = ["-msse4.2", "-mpopcnt"]
    if os.environ.get("NX_NO_SIMD_FLAGS") or os.environ.get("NX_NO_FMA"):
        return []
    try:
        # PF_AVX2_INSTRUCTIONS_AVAILABLE = 40
        if os.name == "nt" and ctypes.windll.kernel32.IsProcessorFeaturePresent(40):
            flags.extend(["-mavx2", "-mfma", "-mf16c", "-mbmi2"])
    except Exception:
        pass
    return flags


def main():
    os.chdir(ROOT)
    tc = discover_toolchain(ROOT)
    if not tc["ok"]:
        print(format_missing_help(tc), file=sys.stderr, flush=True)
        return 1

    clang_cl = tc["clang_cl"]
    llvm_lib = tc["llvm_lib"]
    imsvc_flags = tc["imsvc_flags"]
    inc_dir = ROOT / "recomp" / "include"

    lift_root = ROOT / "build" / "lift"
    files = []
    for mod in MODULES:
        mdir = lift_root / mod
        if mdir.is_dir():
            files.extend(sorted(mdir.glob("*.cpp")))
    if not files:
        print("ERROR: No lifted C++ files found in build/lift/*/*.cpp", file=sys.stderr, flush=True)
        return 1

    (ROOT / "build" / "obj-win").mkdir(parents=True, exist_ok=True)
    (ROOT / "build" / "lib-win").mkdir(parents=True, exist_ok=True)

    simd = _cpu_simd_flags()
    h = hashlib.md5()
    for hdr in ("neon.h", "fpexact.h"):
        hp = inc_dir / "nxrecomp" / hdr
        if hp.is_file():
            h.update(hp.read_bytes())
    sig = f"O2 {' '.join(simd)} {h.hexdigest()[:12]}"
    sig_file = ROOT / "build" / "obj-win" / ".flags"
    if not sig_file.is_file() or sig_file.read_text(encoding="utf-8").strip() != sig:
        for old_obj in (ROOT / "build" / "obj-win").glob("*/*.obj"):
            try:
                old_obj.unlink()
            except OSError:
                pass

    print(f"Using clang-cl: {clang_cl}", flush=True)
    print(f"Using MSVC: {tc['msvc']}", flush=True)
    print(f"Using Windows SDK: {tc['sdk_inc']}", flush=True)
    print(f"a compilar: {len(files)} ({sig})", flush=True)

    jobs = max(1, (os.cpu_count() or 4) - 1)
    env_jobs = os.environ.get("JOBS", "").strip()
    if env_jobs.isdigit() and int(env_jobs) > 0:
        jobs = int(env_jobs)
    if not (env_jobs.isdigit() and int(env_jobs) > 0):
        # Low-RAM guard (e.g. 16 GB APU systems): cap parallel clang-cl jobs so the build never runs out of memory.
        try:
            class _MS(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                            ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                            ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
            _st = _MS()
            _st.dwLength = ctypes.sizeof(_MS)
            if os.name == "nt" and ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(_st)):
                _memg = int(_st.ullTotalPhys / (1024 ** 3))
                if 0 < _memg < 20:
                    _cap = max(2, _memg * 2 // 5)
                    if jobs > _cap:
                        print(f"RAM {_memg} GB: limiting parallel jobs {jobs} -> {_cap}", flush=True)
                        jobs = _cap
        except Exception:
            pass

    stop_event = threading.Event()
    print_lock = threading.Lock()

    base_flags = [
        clang_cl,
        "--target=x86_64-pc-windows-msvc",
        "/nologo",
        "/std:c++20",
        "/O2",
        "/MT",
        "/w",
        "/EHs-c-",
        "/GR-",
        "/GS-",
        "-fno-strict-aliasing",
        "-ffp-contract=off",
        "-fno-math-errno",
        "-mcx16",
        *simd,
        "-DNOMINMAX",
        "-DWIN32_LEAN_AND_MEAN",
        "-D_CRT_SECURE_NO_WARNINGS",
        *imsvc_flags,
        f"/I{inc_dir}",
    ]

    def compile_one(src: Path):
        if stop_event.is_set():
            return True, ""
        mod = src.parent.name
        obj_dir = ROOT / "build" / "obj-win" / mod
        obj_dir.mkdir(parents=True, exist_ok=True)
        obj = obj_dir / f"{src.stem}.obj"
        if obj.is_file() and obj.stat().st_mtime >= src.stat().st_mtime:
            with print_lock:
                print(f"ok {src} (cached)", flush=True)
            return True, ""

        cmd = [
            *base_flags,
            f"/I{src.parent}",
            "/c",
            str(src),
            f"/Fo{obj}",
        ]
        res = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            creationflags=_WIN_NO_WINDOW,
        )
        if res.returncode != 0:
            stop_event.set()
            return False, f"FAIL {src}\n{res.stdout}"
        with print_lock:
            print(f"ok {src}", flush=True)
        return True, ""

    failed_msg = None
    with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as ex:
        futures = [ex.submit(compile_one, f) for f in files]
        for fut in concurrent.futures.as_completed(futures):
            ok, msg = fut.result()
            if not ok and failed_msg is None:
                failed_msg = msg

    if failed_msg:
        print(failed_msg, file=sys.stderr, flush=True)
        return 1

    sig_file.write_text(sig + "\n", encoding="utf-8")

    for mod in MODULES:
        lib_path = ROOT / "build" / "lib-win" / f"nxmod_{mod}.lib"
        if lib_path.exists():
            lib_path.unlink()
        objs = sorted((ROOT / "build" / "obj-win" / mod).glob("*.obj"))
        if not objs:
            print(f"ERROR: No compiled .obj files found for module '{mod}'", file=sys.stderr, flush=True)
            return 1
        rsp_path = ROOT / "build" / "obj-win" / f"{mod}_objs.rsp"
        rsp_path.write_text("\n".join(f'"{o.as_posix()}"' for o in objs) + "\n", encoding="utf-8")
        res = subprocess.run(
            [llvm_lib, "/nologo", f"/out:{lib_path}", f"@{rsp_path}"],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            creationflags=_WIN_NO_WINDOW,
        )
        if res.returncode != 0:
            print(f"FAIL archiving {lib_path}:\n{res.stdout}", file=sys.stderr, flush=True)
            return 1
        print(f"archived {lib_path.name} ({len(objs)} objs)", flush=True)

    print("WIN_COMPILE_OK", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
