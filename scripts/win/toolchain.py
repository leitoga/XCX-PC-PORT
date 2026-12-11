#!/usr/bin/env python3
"""Auto-discovery for Windows x64 LLVM (clang-cl, lld-link, llvm-lib), MSVC CRT, and Windows 10/11 SDK."""
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import urllib.request
from pathlib import Path

_WIN_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
PORTABLE_LLVM_URL = (
    "https://github.com/llvm/llvm-project/releases/download/llvmorg-23.1.6/"
    "clang%2Bllvm-23.1.6-x86_64-pc-windows-msvc.tar.zst"
)
_KEEP_LLVM_BIN = {
    "clang.exe", "clang++.exe", "clang-cl.exe",
    "lld.exe", "lld-link.exe", "ld.lld.exe",
    "llvm-ar.exe", "llvm-lib.exe", "llvm-rc.exe", "llvm-mt.exe",
}


def _ver_key(name):
    nums = [int(x) for x in re.findall(r"\d+", name)]
    return tuple(nums) if nums else (0,)


def _vs_install_paths():
    paths = []
    vswhere = Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / (
        r"Microsoft Visual Studio\Installer\vswhere.exe"
    )
    if vswhere.is_file():
        try:
            out = subprocess.check_output(
                [
                    str(vswhere),
                    "-all",
                    "-products",
                    "*",
                    "-requires",
                    "Microsoft.VisualStudio.Component.VC.Tools.x86.x64",
                    "-property",
                    "installationPath",
                ],
                stderr=subprocess.DEVNULL,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=8,
                creationflags=_WIN_NO_WINDOW,
            )
            for line in out.splitlines():
                p = Path(line.strip())
                if p.is_dir() and p not in paths:
                    paths.append(p)
        except Exception:
            pass

    # Direct filesystem scan fallback (VS 2022 / 2019 / BuildTools)
    for pf_var in ("ProgramFiles", "ProgramFiles(x86)"):
        base = Path(os.environ.get(pf_var, "")) / "Microsoft Visual Studio"
        if not base.is_dir():
            continue
        for year in sorted(base.iterdir(), reverse=True):
            if not year.is_dir():
                continue
            for edition in ("Enterprise", "Professional", "Community", "Preview", "BuildTools"):
                cand = year / edition
                if (cand / "VC" / "Tools" / "MSVC").is_dir() and cand not in paths:
                    paths.append(cand)
    return paths


def find_llvm_tool(name, root=None):
    """Locate an LLVM binary (e.g. clang-cl.exe, lld-link.exe, llvm-lib.exe) on Windows."""
    exe = name if name.lower().endswith(".exe") else f"{name}.exe"
    hit = shutil.which(name) or shutil.which(exe)
    if hit:
        return hit

    candidates = []
    if root:
        candidates.append(Path(root) / "tools" / "llvm" / "bin")
    for env_var in ("LLVM_HOME", "LLVM_DIR"):
        if os.environ.get(env_var):
            candidates.append(Path(os.environ[env_var]) / "bin")
    candidates.extend([
        Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "LLVM" / "bin",
        Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "LLVM" / "bin",
        Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "LLVM" / "bin",
        Path.home() / "scoop" / "apps" / "llvm" / "current" / "bin",
        Path.home() / "scoop" / "shims",
        Path(r"C:\ProgramData\chocolatey\bin"),
    ])
    for vs in _vs_install_paths():
        candidates.append(vs / "VC" / "Tools" / "Llvm" / "x64" / "bin")
        candidates.append(vs / "VC" / "Tools" / "Llvm" / "bin")

    for d in candidates:
        p = d / exe
        if p.is_file():
            return str(p)
    return None


def find_msvc_dir():
    """Return the newest MSVC toolset directory (contains include/ and lib/x64/)."""
    # Check existing VCToolsInstallDir first
    env_vc = os.environ.get("VCToolsInstallDir", "").strip()
    if env_vc:
        p = Path(env_vc)
        if (p / "include" / "vcruntime.h").is_file() and (p / "lib" / "x64" / "libcmt.lib").is_file():
            return p

    best = None
    best_ver = (-1,)
    for vs in _vs_install_paths():
        msvc_root = vs / "VC" / "Tools" / "MSVC"
        if not msvc_root.is_dir():
            continue
        for ver_dir in msvc_root.iterdir():
            if not ver_dir.is_dir():
                continue
            if (ver_dir / "include" / "vcruntime.h").is_file() and (ver_dir / "lib" / "x64" / "libcmt.lib").is_file():
                k = _ver_key(ver_dir.name)
                if k > best_ver:
                    best_ver = k
                    best = ver_dir
    return best


def find_windows_sdk():
    """Return (include_ver_dir, lib_ver_dir) for the newest installed Windows 10/11 SDK."""
    kits_roots = [
        Path(os.environ.get("WindowsSdkDir", "")) if os.environ.get("WindowsSdkDir") else None,
        Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Windows Kits" / "10",
        Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Windows Kits" / "10",
    ]
    best = None
    best_ver = (-1,)
    for kr in kits_roots:
        if not kr or not kr.is_dir():
            continue
        inc_root = kr / "Include"
        lib_root = kr / "Lib"
        if not inc_root.is_dir() or not lib_root.is_dir():
            continue
        for ver_dir in inc_root.iterdir():
            if not ver_dir.is_dir():
                continue
            lib_dir = lib_root / ver_dir.name
            if (
                (ver_dir / "ucrt" / "stdio.h").is_file()
                and (ver_dir / "um" / "Windows.h").is_file()
                and (lib_dir / "ucrt" / "x64" / "libucrt.lib").is_file()
                and (lib_dir / "um" / "x64" / "kernel32.lib").is_file()
            ):
                k = _ver_key(ver_dir.name)
                if k > best_ver:
                    best_ver = k
                    best = (ver_dir, lib_dir)
    return best


def discover_toolchain(root=None):
    """Discover all required Windows x64 toolchain paths and compiler/linker flags."""
    clang_cl = find_llvm_tool("clang-cl", root)
    lld_link = find_llvm_tool("lld-link", root)
    llvm_lib = find_llvm_tool("llvm-lib", root)

    msvc = find_msvc_dir()
    sdk = find_windows_sdk()

    imsvc_flags = []
    libpath_flags = []
    if msvc:
        imsvc_flags.append(f"/imsvc{msvc / 'include'}")
        libpath_flags.append(f"/libpath:{msvc / 'lib' / 'x64'}")
    if sdk:
        inc_dir, lib_dir = sdk
        for sub in ("ucrt", "shared", "um", "winrt", "cppwinrt"):
            p = inc_dir / sub
            if p.is_dir():
                imsvc_flags.append(f"/imsvc{p}")
        for sub in ("ucrt", "um"):
            p = lib_dir / sub / "x64"
            if p.is_dir():
                libpath_flags.append(f"/libpath:{p}")

    missing = []
    if not clang_cl:
        missing.append("clang-cl (LLVM)")
    if not lld_link:
        missing.append("lld-link (LLVM)")
    if not llvm_lib:
        missing.append("llvm-lib (LLVM)")
    if not msvc:
        missing.append("MSVC C++ Build Tools (VC/Tools/MSVC)")
    if not sdk:
        missing.append("Windows 10/11 SDK (Windows Kits/10)")

    return {
        "ok": len(missing) == 0,
        "missing": missing,
        "clang_cl": clang_cl,
        "lld_link": lld_link,
        "llvm_lib": llvm_lib,
        "msvc": str(msvc) if msvc else None,
        "sdk_inc": str(sdk[0]) if sdk else None,
        "sdk_lib": str(sdk[1]) if sdk else None,
        "imsvc_flags": imsvc_flags,
        "libpath_flags": libpath_flags,
    }


def install_portable_llvm(dest_dir=None, log=print, progress_cb=None):
    """Download and extract portable LLVM (clang-cl, lld-link, llvm-lib) on Windows without admin or winget."""
    import zstandard

    if dest_dir is None:
        local_app = os.environ.get("LOCALAPPDATA", "")
        dest_dir = (Path(local_app) / "Programs" / "LLVM") if local_app else (Path.home() / "LLVM")
    dest_dir = Path(dest_dir)
    tmp_dir = Path(os.environ.get("TEMP", str(dest_dir.parent)))
    tmp_dir.mkdir(parents=True, exist_ok=True)
    archive = tmp_dir / "clang+llvm-23.1.6-x86_64-pc-windows-msvc.tar.zst"
    part = archive.with_suffix(".part")

    if not (archive.is_file() and archive.stat().st_size > 200_000_000):
        log("Downloading official LLVM 23.1.6 portable toolchain (~263 MB, no admin/winget needed)...")
        req = urllib.request.Request(PORTABLE_LLVM_URL, headers={"User-Agent": "xcx-switch2-port-installer"})
        with urllib.request.urlopen(req, timeout=180) as resp:
            total = int(resp.headers.get("Content-Length", "0") or 0)
            got = 0
            last_pct = -10
            with open(part, "wb") as out:
                while True:
                    chunk = resp.read(1 << 20)
                    if not chunk:
                        break
                    out.write(chunk)
                    got += len(chunk)
                    if total > 0:
                        pct = int(got * 100 / total)
                        if pct >= last_pct + 10:
                            last_pct = pct
                            log(f"  LLVM download: {pct}% ({got / (1024 * 1024):.1f}/{total / (1024 * 1024):.1f} MB)")
                            if progress_cb:
                                progress_cb(pct)
        os.replace(part, archive)

    log(f"Extracting LLVM toolchain into {dest_dir}...")
    dest_dir.mkdir(parents=True, exist_ok=True)
    dctx = zstandard.ZstdDecompressor(max_window_size=1 << 31)
    extracted = 0
    with open(archive, "rb") as f:
        with dctx.stream_reader(f) as reader:
            with tarfile.open(fileobj=reader, mode="r|") as tf:
                for m in tf:
                    parts = Path(m.name).parts
                    if len(parts) < 2:
                        continue
                    rel = Path(*parts[1:])
                    rel_posix = rel.as_posix()
                    want = False
                    if len(rel.parts) == 2 and rel.parts[0] == "bin":
                        nm = rel.parts[1].lower()
                        if nm in _KEEP_LLVM_BIN or nm.endswith(".dll"):
                            want = True
                    elif rel_posix.startswith("lib/clang/"):
                        want = True
                    if not want:
                        continue
                    out_path = dest_dir / rel
                    if m.isdir():
                        out_path.mkdir(parents=True, exist_ok=True)
                    elif m.isfile():
                        out_path.parent.mkdir(parents=True, exist_ok=True)
                        src_f = tf.extractfile(m)
                        if src_f is not None:
                            with open(out_path, "wb") as out:
                                shutil.copyfileobj(src_f, out, length=1 << 20)
                            extracted += 1
                    elif m.islnk() or m.issym():
                        target_path = out_path.parent / Path(m.linkname).name
                        out_path.parent.mkdir(parents=True, exist_ok=True)
                        if target_path.is_file():
                            shutil.copy2(target_path, out_path)
                            extracted += 1

    bin_dir = dest_dir / "bin"
    for alias, base in (("clang-cl.exe", "clang.exe"), ("lld-link.exe", "lld.exe"), ("llvm-lib.exe", "llvm-ar.exe")):
        a_p = bin_dir / alias
        b_p = bin_dir / base
        if not a_p.is_file() and b_p.is_file():
            shutil.copy2(b_p, a_p)
            extracted += 1
    try:
        archive.unlink()
    except Exception:
        pass
    log(f"Portable LLVM ready ({extracted} files in {dest_dir}).")
    return dest_dir


def format_missing_help(tc):
    lines = ["Missing Windows build toolchain component(s): " + ", ".join(tc["missing"])]
    if any("LLVM" in m for m in tc["missing"]):
        lines.append(
            "  -> LLVM (clang-cl, lld-link, llvm-lib) will be downloaded automatically, or download manually from "
            "https://github.com/llvm/llvm-project/releases"
        )
    if any("MSVC" in m or "Windows" in m for m in tc["missing"]):
        lines.append(
            "  -> Install Visual Studio Build Tools with 'Desktop development with C++' workload: "
            "https://visualstudio.microsoft.com/visual-cpp-build-tools/"
        )
    return "\n".join(lines)


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[2]
    if len(sys.argv) > 1 and sys.argv[1] == "--install-llvm":
        install_portable_llvm()
    print(json.dumps(discover_toolchain(root), indent=2))
