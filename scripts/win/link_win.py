#!/usr/bin/env python3
"""Links build/boot-win/xcx_boot.exe on Windows x64 using clang-cl + lld-link."""
import os
import subprocess
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
ROOT = SCRIPT_DIR.parents[1]
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from toolchain import discover_toolchain, find_llvm_tool, format_missing_help

_WIN_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def _run(cmd, label):
    res = subprocess.run(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        creationflags=_WIN_NO_WINDOW,
    )
    if res.stdout:
        print(res.stdout, end="" if res.stdout.endswith("\n") else "\n", flush=True)
    if res.returncode != 0:
        print(f"ERROR: {label} failed (exit code {res.returncode})", file=sys.stderr, flush=True)
        return False
    return True


def _compile_icon_res(obj_dir: Path):
    ico = None
    for cand in (
        ROOT / "run" / "assets" / "installer_icon.ico",
        ROOT / "installer" / "ui" / "assets" / "installer_icon.ico",
    ):
        if cand.is_file():
            ico = cand
            break
    if not ico:
        return None
    rc_tool = find_llvm_tool("llvm-rc", ROOT)
    if not rc_tool:
        return None
    rc_file = obj_dir / "game_icon.rc"
    res_file = obj_dir / "game_icon.res"
    esc = str(ico).replace("\\", "\\\\")
    rc_file.write_text(f'1 ICON "{esc}"\n', encoding="utf-8")
    r = subprocess.run(
        [rc_tool, "/fo", str(res_file), str(rc_file)],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        creationflags=_WIN_NO_WINDOW,
    )
    return res_file if (r.returncode == 0 and res_file.is_file()) else None


def main():
    os.chdir(ROOT)
    tc = discover_toolchain(ROOT)
    if not tc["ok"]:
        print(format_missing_help(tc), file=sys.stderr, flush=True)
        return 1

    clang_cl = tc["clang_cl"]
    lld_link = tc["lld_link"]

    r_dir = ROOT / "runtime-src"
    g_dir = ROOT / "build" / "runtime-win"
    out_dir = ROOT / "build" / "boot-win"
    obj_dir = out_dir / "obj"
    obj_dir.mkdir(parents=True, exist_ok=True)

    required_libs = [
        ROOT / "build" / "lib-win" / "nxmod_main.lib",
        ROOT / "build" / "lib-win" / "nxmod_sdk.lib",
        ROOT / "build" / "lib-win" / "nxmod_subsdk0.lib",
        ROOT / "build" / "lib-win" / "nxmod_rtld.lib",
        g_dir / "nxrt_gfx.lib",
        g_dir / "nxrt.lib",
        g_dir / "nxrt_imgui.lib",
        g_dir / "nxrt_tiling.lib",
        g_dir / "nxrt_volk.lib",
        g_dir / "nxrt_zstd.lib",
        g_dir / "nxrt_astc2bc7.lib",
        g_dir / "_deps" / "sdl3-build" / "SDL3-static.lib",
        ROOT / "build" / "win-deps" / "install" / "lib" / "opus.lib",
    ]
    optional_media_libs = [
        ROOT / "build" / "win-deps" / "install" / "lib" / "vpx.lib",
        ROOT / "build" / "win-deps" / "install" / "lib" / "vorbis.lib",
        ROOT / "build" / "win-deps" / "install" / "lib" / "ogg.lib",
        ROOT / "build" / "win-deps" / "install" / "lib" / "dav1d.lib",
    ]
    extra_media_libs = [p for p in optional_media_libs if p.is_file()]

    missing_libs = [str(p) for p in required_libs if not p.is_file()]
    if missing_libs:
        print("ERROR: Missing required static library(ies) for Windows linking:", file=sys.stderr)
        for p in missing_libs:
            print(f"  - {p}", file=sys.stderr)
        return 1

    inc_flags = [
        *tc["imsvc_flags"],
        f"/I{r_dir / 'include'}",
        f"/I{ROOT / 'recomp' / 'include'}",
        f"/I{ROOT / 'src'}",
        f"/I{g_dir / '_deps'}",
        f"/I{g_dir / '_deps' / 'volk-src'}",
        f"/I{g_dir / '_deps' / 'vulkan_headers-src' / 'include'}",
        f"/I{g_dir / '_deps' / 'vma-src' / 'include'}",
        f"/I{g_dir / '_deps' / 'sdl3-src' / 'include'}",
        f"/I{ROOT / 'build' / 'win-deps' / 'install' / 'include'}",
    ]
    cc_flags = [
        clang_cl,
        "--target=x86_64-pc-windows-msvc",
        "/nologo",
        "/std:c++latest",
        "/O2",
        "/MT",
        "/EHsc",
        "/w",
        "-fno-strict-aliasing",
        "-DNOMINMAX",
        "-DWIN32_LEAN_AND_MEAN",
        "-D_CRT_SECURE_NO_WARNINGS",
        "-D_WIN32_WINNT=0x0A00",
        "-DUNICODE",
        "-D_UNICODE",
        '-DXCX_DEFAULT_EXEFS="dump/exefs"',
        *inc_flags,
    ]

    boot_srcs = [
        "src/xcx_boot.cpp",
        "src/xcxns2/xcxns2_game.cpp",
    ]
    boot_objs = []
    for rel_src in boot_srcs:
        src_p = ROOT / rel_src
        obj_p = obj_dir / (src_p.stem + ".obj")
        print(f"Compiling {rel_src}...", flush=True)
        if not _run([*cc_flags, "/c", str(src_p), f"/Fo{obj_p}"], f"compile {rel_src}"):
            return 1
        boot_objs.append(obj_p)

    icon_res = _compile_icon_res(obj_dir)

    out_exe = out_dir / "xcx_boot.exe"
    sys_libs = [
        "kernel32.lib", "user32.lib", "gdi32.lib", "winmm.lib", "imm32.lib",
        "ole32.lib", "oleaut32.lib", "version.lib", "uuid.lib", "advapi32.lib",
        "setupapi.lib", "shell32.lib", "shlwapi.lib", "dbghelp.lib", "ws2_32.lib",
        "bcrypt.lib", "xinput.lib", "dwmapi.lib", "dxgi.lib", "d3d11.lib",
        "wintrust.lib", "crypt32.lib", "cfgmgr32.lib", "comdlg32.lib", "psapi.lib",
        "mfplat.lib", "mfuuid.lib", "mfreadwrite.lib",
    ]
    link_cmd = [
        lld_link,
        "/nologo",
        "/machine:x64",
        "/subsystem:console",
        "/opt:ref",
        "/opt:icf",
        "/stack:67108864",
        "/highentropyva:no",
        *tc["libpath_flags"],
        *[str(o) for o in boot_objs],
        *([str(icon_res)] if icon_res else []),
        *[str(p) for p in required_libs],
        *[str(p) for p in extra_media_libs],
        *sys_libs,
        f"/map:{out_dir / 'xcx_boot.map'}",
        f"/out:{out_exe}",
    ]
    print(f"Linking {out_exe}...", flush=True)
    if not _run(link_cmd, "link xcx_boot.exe"):
        return 1

    if not out_exe.is_file():
        print(f"ERROR: Linker completed but {out_exe} was not created.", file=sys.stderr, flush=True)
        return 1

    size_mb = out_exe.stat().st_size / (1024 * 1024)
    print(f"Built {out_exe} ({size_mb:.1f} MB)", flush=True)
    print("WIN_LINK_OK", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
