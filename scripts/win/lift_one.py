#!/usr/bin/env python3
"""Windows-safe single-module lifter entrypoint (guards multiprocessing spawn)."""
import multiprocessing
import os
import sys
from pathlib import Path


def _ensure_recomp_path():
    root = Path(__file__).resolve().parents[2]
    recomp_dir = str(root / "recomp")
    if recomp_dir not in sys.path:
        sys.path.insert(0, recomp_dir)
    prev = os.environ.get("PYTHONPATH", "")
    parts = [p for p in prev.split(os.pathsep) if p]
    if recomp_dir not in parts:
        os.environ["PYTHONPATH"] = recomp_dir + (os.pathsep + prev if prev else "")


def main():
    if len(sys.argv) < 7:
        sys.exit("usage: lift_one.py <nso_path> <base_hex> <name> <site_file_or_dash> <out_dir> <jobs>")

    _ensure_recomp_path()
    from nxrecomp.program import lift_module

    nso_path = sys.argv[1]
    base = int(sys.argv[2], 16)
    name = sys.argv[3]
    site_arg = sys.argv[4].strip()
    site = None if (not site_arg or site_arg == "-" or site_arg.lower() == "none") else site_arg
    out_dir = sys.argv[5]
    jobs = max(1, int(sys.argv[6]))

    spec = {
        "kind": "nso",
        "path": nso_path,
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
    lift_module(spec, out_dir, jobs=jobs, bucket=0x40000)


if __name__ == "__main__":
    multiprocessing.freeze_support()
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
            sys.stderr.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    main()
