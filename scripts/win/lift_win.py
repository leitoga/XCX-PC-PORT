#!/usr/bin/env python3
"""Lifts the Switch 2 modules for xcxns2 to C++ on Windows (spawn-safe)."""
import multiprocessing
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MODS = (
    ("main", 0x7100000000),
    ("sdk", 0x7500000000),
    ("subsdk0", 0x7600000000),
    ("rtld", 0x7700000000),
)


def _ensure_recomp_path():
    recomp_dir = str(ROOT / "recomp")
    if recomp_dir not in sys.path:
        sys.path.insert(0, recomp_dir)
    prev = os.environ.get("PYTHONPATH", "")
    parts = [p for p in prev.split(os.pathsep) if p]
    if recomp_dir not in parts:
        os.environ["PYTHONPATH"] = recomp_dir + (os.pathsep + prev if prev else "")


def main():
    os.chdir(ROOT)
    _ensure_recomp_path()
    from nxrecomp.program import lift_module

    jobs = max(1, (os.cpu_count() or 4) - 2)
    env_jobs = os.environ.get("JOBS", "").strip()
    if env_jobs.isdigit() and int(env_jobs) > 0:
        jobs = int(env_jobs)

    for name, base in MODS:
        out_dir = ROOT / "build" / "lift" / name
        if (out_dir / f"module_{name}.cpp").is_file():
            print(f"{name} already lifted", flush=True)
            continue

        nso_path = ROOT / "dump" / "exefs" / name
        if not nso_path.is_file():
            print(f"ERROR: Missing ExeFS module: {nso_path}", file=sys.stderr, flush=True)
            return 1

        site_path = ROOT / "sites" / f"sites-{name}.txt"
        site = str(site_path) if site_path.is_file() else None

        print(f"== {name} (0x{base:x})", flush=True)
        spec = {
            "kind": "nso",
            "path": str(nso_path),
            "base": base,
            "name": name,
            "game": "xcxns2",
            "patches": None,
            "sites": site,
            "census": None,
            "counters": None,
            "fps_sites": None,
            "index": None,
        }
        lift_module(spec, str(out_dir), jobs=jobs, bucket=0x40000)

    # Always inject Avatar & Party bust + glutes hooks into lifted main/c_000c.cpp & c_000d.cpp
    try:
        inst_dir = str(ROOT / "installer")
        if inst_dir not in sys.path:
            sys.path.insert(0, inst_dir)
        import backend as _xcx_be
        _xcx_be.PORT_ROOT = ROOT
        ok_p, msg_p = _xcx_be.patch_lifted_avatar_bust()
        print(f"Hooks: {msg_p}", flush=True)
        if not ok_p:
            print(f"WARNING: {msg_p}", file=sys.stderr, flush=True)
    except Exception as _e:
        print(f"WARNING: could not auto-apply bust/glutes hook: {_e}", file=sys.stderr, flush=True)

    print("LIFT_OK", flush=True)
    return 0


if __name__ == "__main__":
    multiprocessing.freeze_support()
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
            sys.stderr.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    sys.exit(main())
