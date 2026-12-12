#!/usr/bin/env python3
"""Backend HTTP/JSON server for the Xenoblade Chronicles X (Switch 2 Edition) Linux Installer & Launcher."""
import argparse
import configparser
import datetime
import hashlib
import http.server
import json
import os
import re
import shutil
import signal
import socketserver
import subprocess
import sys
import threading
import time
import urllib.request
import zipfile
from pathlib import Path
from urllib.parse import urlparse

import managers as MGR

IS_XC2 = False

APP_VERSION = "1.0.7"
GITHUB_REPO = "leitoga/XCX-PC-PORT"
GITHUB_LATEST_API = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"

_WIN_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
_SERVER_REF = None
_LAST_ACTIVITY = time.time()
_CLIENT_SEEN = False
_SHUTDOWN_REQUESTED = False

INSTALLER_DIR = Path(__file__).resolve().parent
APPDIR = Path(os.environ["APPDIR"]).resolve() if os.environ.get("APPDIR") else None
BUNDLE_ROOT = (APPDIR / "usr" / "share" / "xcx-port") if APPDIR else INSTALLER_DIR.parent
DEFAULT_INSTALL_ROOT = (Path.home() / "Games" / "XenobladeX-Switch2-Port") if APPDIR else INSTALLER_DIR.parent
PORT_ROOT = Path(os.environ.get("XCX_INSTALL_DIR", str(DEFAULT_INSTALL_ROOT))).expanduser().resolve()
UI_DIR = INSTALLER_DIR / "ui"
NUP_EXTRACTOR = INSTALLER_DIR / "tools" / "nup-extraer.py"

_LAUNCHER_CFG_DIR = (
    (Path(os.environ.get("LOCALAPPDATA", "")) / "XenobladeX-Switch2-Port")
    if (os.name == "nt" and os.environ.get("LOCALAPPDATA"))
    else (Path.home() / ".config" / "XenobladeX-Switch2-Port")
)
_LAUNCHER_CFG_FILE = _LAUNCHER_CFG_DIR / "launcher.json"


def _load_saved_port_root():
    try:
        if _LAUNCHER_CFG_FILE.is_file():
            data = json.loads(_LAUNCHER_CFG_FILE.read_text(encoding="utf-8"))
            p = data.get("port_root", "")
            if p:
                cand = Path(p).expanduser().resolve()
                if cand.is_dir():
                    return cand
    except Exception:
        pass
    return None


def _save_port_root(p: Path):
    try:
        _LAUNCHER_CFG_DIR.mkdir(parents=True, exist_ok=True)
        _LAUNCHER_CFG_FILE.write_text(json.dumps({"port_root": str(p.resolve())}, indent=2), encoding="utf-8")
    except Exception:
        pass


if os.name == "nt" and not os.environ.get("XCX_INSTALL_DIR"):
    _saved_root = _load_saved_port_root()
    if _saved_root is not None:
        PORT_ROOT = _saved_root



def install_state_file():
    return PORT_ROOT / "xcx-install.json"


def now_iso():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


_HW_CACHE = None

def _detect_gpu_info():
    gpu_name = "Vulkan GPU"
    gpu_vendor = "unknown"
    vram_mb = 0
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=3,
            creationflags=_WIN_NO_WINDOW,
        ).strip()
        if out:
            parts = [p.strip() for p in out.splitlines()[0].split(",")]
            if parts and parts[0]:
                gpu_name = parts[0]
                gpu_vendor = "nvidia"
            if len(parts) > 1 and parts[1].isdigit():
                vram_mb = int(parts[1])
    except Exception:
        pass

    if gpu_vendor == "unknown" and os.name == "nt":
        try:
            ps = (
                "Get-CimInstance Win32_VideoController | "
                "Select-Object Name,AdapterRAM | ConvertTo-Json -Compress"
            )
            pout = subprocess.check_output(
                ["powershell", "-NoProfile", "-Command", ps],
                stderr=subprocess.DEVNULL,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=5,
                creationflags=_WIN_NO_WINDOW,
            ).strip()
            if pout:
                items = json.loads(pout)
                if isinstance(items, dict):
                    items = [items]
                # Prefer discrete GPU (NVIDIA/AMD/Intel Arc) over Basic Display / integrated
                scored = []
                for it in items:
                    nm = str(it.get("Name") or "").strip()
                    low = nm.lower()
                    if not nm or "basic display" in low or "virtual" in low or "parsec" in low:
                        continue
                    ram = int(it.get("AdapterRAM") or 0)
                    ram_mb = int(ram / (1024 * 1024)) if ram > 0 else 0
                    if "nvidia" in low or "geforce" in low or "rtx" in low or "gtx" in low:
                        vnd, prio = "nvidia", 3
                    elif "amd" in low or "radeon" in low:
                        vnd, prio = "amd", (3 if ("rx " in low or "pro " in low or "vega" in low) else 2)
                    elif "intel" in low:
                        vnd, prio = "intel", (2 if "arc" in low else 1)
                    else:
                        vnd, prio = "unknown", 0
                    scored.append((prio, ram_mb, nm, vnd))
                if scored:
                    scored.sort(reverse=True)
                    _, ram_mb, nm, vnd = scored[0]
                    gpu_name = nm
                    gpu_vendor = vnd
                    if ram_mb > 0:
                        vram_mb = ram_mb
        except Exception:
            pass

    if gpu_vendor == "unknown" and os.name != "nt":
        try:
            vout = subprocess.check_output(
                ["vulkaninfo", "--summary"],
                stderr=subprocess.DEVNULL,
                text=True,
                timeout=3,
            )
            cur_vendor = ""
            for line in vout.splitlines():
                s = line.strip()
                if s.startswith("vendorID"):
                    if "0x1002" in s.lower():
                        cur_vendor = "amd"
                    elif "0x8086" in s.lower():
                        cur_vendor = "intel"
                    elif "0x10de" in s.lower():
                        cur_vendor = "nvidia"
                elif s.startswith("deviceName"):
                    name = s.split("=", 1)[1].strip()
                    if "llvmpipe" in name.lower():
                        cur_vendor = ""
                        continue
                    if cur_vendor in ("amd", "intel", "nvidia") or gpu_name == "Vulkan GPU":
                        gpu_name = name
                        if cur_vendor:
                            gpu_vendor = cur_vendor
                        if gpu_vendor in ("amd", "nvidia"):
                            break
        except Exception:
            pass

    if gpu_vendor == "unknown" and os.name != "nt":
        try:
            lout = subprocess.check_output(["lspci"], stderr=subprocess.DEVNULL, text=True, timeout=2)
            for line in lout.splitlines():
                low = line.lower()
                if ("vga" in low or "3d" in low or "display" in low) and ("amd" in low or "ati" in low or "radeon" in low or "intel" in low or "nvidia" in low):
                    desc = line.split(":", 2)[-1].strip()
                    if "amd" in low or "radeon" in low or "ati" in low:
                        gpu_vendor = "amd"
                    elif "nvidia" in low:
                        gpu_vendor = "nvidia"
                    elif "intel" in low:
                        gpu_vendor = "intel"
                    gpu_name = desc
                    break
        except Exception:
            pass

    if vram_mb == 0 and os.name != "nt":
        try:
            for p in Path("/sys/class/drm").glob("card*/device/mem_info_vram_total"):
                raw = p.read_text(encoding="utf-8", errors="ignore").strip()
                if raw.isdigit() and int(raw) > 0:
                    vram_mb = int(int(raw) / (1024 * 1024))
                    break
        except Exception:
            pass

    if gpu_vendor == "unknown":
        low = gpu_name.lower()
        if "nvidia" in low or "geforce" in low or "rtx" in low:
            gpu_vendor = "nvidia"
        elif "amd" in low or "radeon" in low:
            gpu_vendor = "amd"
        elif "intel" in low or "arc" in low:
            gpu_vendor = "intel"

    recommended = "dlss" if (gpu_vendor == "nvidia" and ("rtx" in gpu_name.lower() or "geforce" not in gpu_name.lower())) else "fsr3"
    if gpu_vendor == "nvidia" and "gtx" in gpu_name.lower():
        recommended = "fsr3"
    return gpu_name, gpu_vendor, vram_mb, recommended


_IGPU_NAME_HINTS = (
    "radeon(tm) graphics", "radeon graphics", "vega 3", "vega 6", "vega 7", "vega 8", "vega 10", "vega 11",
    "cezanne", "renoir", "lucienne", "barcelo", "rembrandt", "phoenix", "raven", "picasso", "van gogh",
    "hawk point", "strix", "radeon 610m", "radeon 660m", "radeon 680m", "radeon 760m", "radeon 780m", "radeon 890m",
    "uhd graphics", "iris", "hd graphics", "intel(r) graphics", "meteor lake", "lunar lake",
)


def _detect_igpu(gpu_name, gpu_vendor, vram_mb):
    """True only when the GPU the game will use is an integrated GPU / APU (shares system RAM). Never raises."""
    try:
        if gpu_vendor == "nvidia":
            return False
        if os.name != "nt":
            try:
                vout = subprocess.check_output(["vulkaninfo", "--summary"], stderr=subprocess.DEVNULL, text=True, timeout=4)
                types = [ln.split("=", 1)[1].strip() for ln in vout.splitlines() if ln.strip().startswith("deviceType")]
                if types:
                    if any("DISCRETE_GPU" in t for t in types):
                        return False
                    if any("INTEGRATED_GPU" in t for t in types):
                        return True
            except Exception:
                pass
        low = str(gpu_name or "").lower()
        if any(k in low for k in (" rx ", "rx 4", "rx 5", "rx 6", "rx 7", "rx 9", "radeon pro", "arc a", "arc b", "geforce", "rtx", "gtx")):
            return False
        if any(k in low for k in _IGPU_NAME_HINTS):
            return True
        if gpu_vendor in ("amd", "intel") and 0 < int(vram_mb or 0) <= 2048:
            return True
    except Exception:
        pass
    return False


def _detect_hardware_once():
    global _HW_CACHE
    if _HW_CACHE is not None:
        return _HW_CACHE
    cpu_threads = os.cpu_count() or 4
    ram_gb = 0.0
    if os.name == "nt":
        try:
            import ctypes
            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]
            stat = MEMORYSTATUSEX()
            stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
                ram_gb = round(stat.ullTotalPhys / (1024 ** 3), 1)
        except Exception:
            pass
    else:
        try:
            with open("/proc/meminfo", "r", encoding="utf-8") as f:
                for line in f:
                    if line.startswith("MemTotal:"):
                        ram_gb = round(int(line.split()[1]) / (1024 * 1024), 1)
                        break
        except Exception:
            pass
    gpu_name, gpu_vendor, vram_mb, recommended = _detect_gpu_info()
    _HW_CACHE = {
        "cpu_threads": cpu_threads,
        "ram_gb": ram_gb,
        "gpu_name": gpu_name,
        "gpu_vendor": gpu_vendor,
        "vram_mb": vram_mb,
        "recommended_upscaler": recommended,
        "is_igpu": _detect_igpu(gpu_name, gpu_vendor, vram_mb),
    }
    return _HW_CACHE


def _win_toolchain_info():
    if os.name != "nt":
        return None
    for base in (PORT_ROOT, BUNDLE_ROOT):
        tc_mod = base / "scripts" / "win" / "toolchain.py"
        if tc_mod.is_file():
            try:
                import importlib.util
                spec = importlib.util.spec_from_file_location("nx_win_tc", tc_mod)
                mod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mod)
                return mod.discover_toolchain(base)
            except Exception:
                pass
    return None


def detect_system():
    hw = _detect_hardware_once()
    win_tc = _win_toolchain_info() if os.name == "nt" else None
    if os.name == "nt":
        tools = {
            "clang": bool((win_tc and win_tc.get("clang_cl")) or shutil.which("clang-cl") or shutil.which("clang++")),
            "zstd": True,  # Python zstandard is installed automatically in .venv
            "ar": bool((win_tc and win_tc.get("llvm_lib")) or shutil.which("llvm-lib") or shutil.which("lib")),
            "msvc": bool(win_tc and win_tc.get("msvc")),
            "sdk": bool(win_tc and win_tc.get("sdk_inc")),
            "picker": True,
        }
    else:
        tools = {
            "clang": bool(shutil.which("clang++")),
            "zstd": bool(shutil.which("zstd")),
            "ar": bool(shutil.which("ar")),
            "picker": True,
        }
    return {
        "cpu_threads": hw["cpu_threads"],
        "ram_gb": hw["ram_gb"],
        "gpu_name": hw["gpu_name"],
        "gpu_vendor": hw["gpu_vendor"],
        "vram_mb": hw["vram_mb"],
        "recommended_upscaler": hw["recommended_upscaler"],
        "is_igpu": bool(hw.get("is_igpu")),
        "tools": tools,
        "win_toolchain": win_tc,
    }

def load_install_json():
    f = install_state_file()
    if f.exists():
        try:
            return json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"format": 1, "release": "xcx-ns2-linux-1.0", "inputs": {}, "steps": {}}


def save_install_json(data):
    f = install_state_file()
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def count_shaders():
    spv_dir = PORT_ROOT / "run" / "shader_cache" / "spirv"
    if not spv_dir.is_dir():
        spv_dir = BUNDLE_ROOT / "run" / "shader_cache" / "spirv"
    if not spv_dir.is_dir():
        return 0
    try:
        return sum(1 for e in os.scandir(spv_dir) if e.name.endswith(".spv"))
    except Exception:
        return 0



_SHADER_LOCK = threading.Lock()   # /api/regen_shaders: one at a time, and no launch while it runs


def _game_alive():
    """Linux: an xcx_boot of this install that is alive (not a zombie)."""
    if os.name == "nt":
        return False
    exe = str((PORT_ROOT / "build" / "boot" / "xcx_boot").resolve())
    for d in Path("/proc").iterdir():
        if not d.name.isdigit():
            continue
        try:
            if (d / "comm").read_text().strip() != "xcx_boot":
                continue
            state = next((l.split()[1] for l in (d / "status").read_text().splitlines() if l.startswith("State:")), "")
            if state != "Z" and os.path.realpath(d / "exe").removesuffix(" (deleted)") == exe:
                return True
        except (OSError, StopIteration, IndexError):
            continue
    return False


def regenerate_shaders():
    """Launcher button "Regenerate shaders": throws away the install's translated shaders and the caches built from them
    (the runtime's preload pack and the Vulkan pipeline cache) and copies the AppImage's shaders in again.
    Kept: pipeline_keys.bin and shader_order.txt, the lists of pipelines and shaders the game uses, so the next start
    builds them all ahead again from the fresh shaders; run/missing (shaders the game asked for that have no translation)."""
    if not _SHADER_LOCK.acquire(blocking=False):
        return {"ok": False, "error": "busy"}
    try:
        if _game_alive():
            return {"ok": False, "error": "game_running"}
        cache = PORT_ROOT / "run" / "shader_cache"
        src, dst = BUNDLE_ROOT / "run" / "shader_cache" / "spirv", cache / "spirv"
        same = src.resolve() == dst.resolve()
        if not same and (not (src / "results.tsv").is_file() or not any(src.glob("*.spv"))):
            return {"ok": False, "error": "no_bundled_shaders"}
        freed = 0

        def drop(p):
            nonlocal freed
            try:
                if p.is_dir() and not p.is_symlink():
                    freed += sum(f.stat().st_size for f in p.rglob("*") if f.is_file())
                    shutil.rmtree(p)
                elif p.exists() or p.is_symlink():
                    freed += p.stat().st_size if p.is_file() else 0
                    p.unlink()
            except OSError:
                pass

        # Caches built from the translated shaders: the runtime makes them again on the next start.
        for p in (cache / "spirv.preload.pack", cache / "spirv.preload.pack.new", PORT_ROOT / "run" / "pipeline_cache.bin"):
            drop(p)
        for p in list(cache.glob("spirv.preload.pack.*")) + list((PORT_ROOT / "run").glob("pipeline_cache.bin.*")):
            drop(p)
        if same:   # running from the source tree: its shader folder is the source, keep it
            return {"ok": True, "shaders": count_shaders(), "freed_mb": round(freed / 1048576), "copied": False}
        # Copy beside, then swap, so a failed copy leaves the old shaders in place.
        tmp, old = cache / "spirv.regen-new", cache / "spirv.regen-old"
        drop(tmp)
        drop(old)
        cache.mkdir(parents=True, exist_ok=True)
        try:
            shutil.copytree(src, tmp)
        except OSError as e:
            drop(tmp)
            return {"ok": False, "error": f"copy failed: {e}"}
        if dst.exists():
            os.replace(dst, old)
        os.replace(tmp, dst)
        drop(old)
        return {"ok": True, "shaders": count_shaders(), "freed_mb": round(freed / 1048576), "copied": True}
    finally:
        _SHADER_LOCK.release()

def port_status():
    exefs_main = PORT_ROOT / "dump" / "exefs" / "main"
    romfs_ard = PORT_ROOT / "dump" / "romfs" / "sts.ard"
    is_win = (os.name == "nt")
    boot_bin = (PORT_ROOT / "build" / "boot-win" / "xcx_boot.exe") if is_win else (PORT_ROOT / "build" / "boot" / "xcx_boot")
    jugar_sh = (PORT_ROOT / "run" / "jugar.bat") if is_win else (PORT_ROOT / "run" / "jugar.sh")
    shaders = count_shaders()
    state = load_install_json()
    return {
        "port_root": str(PORT_ROOT),
        "bundle_root": str(BUNDLE_ROOT),
        "is_appimage": APPDIR is not None,
        "is_windows": is_win,
        "dump_ready": exefs_main.exists() and romfs_ard.exists(),
        "exefs_ready": exefs_main.exists(),
        "romfs_ready": romfs_ard.exists(),
        "binary_ready": boot_bin.exists() and (is_win or os.access(boot_bin, os.X_OK)),
        "launcher_ready": jugar_sh.exists(),
        "shader_count": shaders,
        "installed": boot_bin.exists() and exefs_main.exists() and romfs_ard.exists(),
        "install_json": state,
    }


def pick_path(mode, initial=""):
    start = initial if initial and os.path.exists(initial) else str(Path.home())
    if os.name == "nt":
        # Prefer tkinter native Windows Vista/10/11 dialog (fast & guaranteed topmost above Edge)
        try:
            import tkinter as tk
            from tkinter import filedialog

            root = tk.Tk()
            root.withdraw()
            root.attributes("-topmost", True)
            root.lift()
            root.focus_force()
            if mode == "nup":
                p = filedialog.askopenfilename(
                    parent=root,
                    title="Select Xenoblade X Switch 2 Dump (.nup)",
                    initialdir=start if os.path.isdir(start) else os.path.dirname(start),
                    filetypes=[("Switch 2 NUP", "*.nup"), ("All files", "*.*")],
                )
            elif mode == "mod_zip":
                p = filedialog.askopenfilename(
                    parent=root,
                    title="Select Mod Archive (.zip)",
                    initialdir=start if os.path.isdir(start) else str(Path.home()),
                    filetypes=[("ZIP archive", "*.zip"), ("All files", "*.*")],
                )
            elif mode == "save_file":
                p = filedialog.askopenfilename(
                    parent=root,
                    title="Select Save File or Backup (.zip / .sav)",
                    initialdir=start if os.path.isdir(start) else str(Path.home()),
                    filetypes=[("Save / Backup", "*.zip *.sav"), ("All files", "*.*")],
                )
            elif mode == "dump_dir":
                p = filedialog.askdirectory(
                    parent=root,
                    title="Select Extracted Dump Folder (contains exefs/ and romfs/)",
                    initialdir=start if os.path.isdir(start) else str(Path.home()),
                )
            else:
                p = filedialog.askdirectory(
                    parent=root,
                    title="Select Installation Folder",
                    initialdir=start if os.path.isdir(start) else str(Path.home()),
                )
            root.destroy()
            return {"ok": True, "path": p} if p else {"ok": False, "cancelled": True}
        except Exception:
            pass

        # Fallback: PowerShell WinForms with an explicit TopMost owner Form so it never opens behind Edge
        if mode == "nup":
            ps = (
                "Add-Type -AssemblyName System.Windows.Forms; "
                "$f = New-Object System.Windows.Forms.Form; $f.TopMost = $true; $f.StartPosition = 'CenterScreen'; "
                "$d = New-Object System.Windows.Forms.OpenFileDialog; "
                "$d.Title = 'Select Xenoblade X Switch 2 Dump (.nup)'; "
                "$d.Filter = 'Switch 2 NUP (*.nup)|*.nup|All files (*.*)|*.*'; "
                "if ($d.ShowDialog($f) -eq 'OK') { Write-Output $d.FileName }; $f.Dispose()"
            )
        else:
            ps = (
                "Add-Type -AssemblyName System.Windows.Forms; "
                "$f = New-Object System.Windows.Forms.Form; $f.TopMost = $true; $f.StartPosition = 'CenterScreen'; "
                "$d = New-Object System.Windows.Forms.FolderBrowserDialog; "
                "$d.Description = 'Select Folder'; "
                "if ($d.ShowDialog($f) -eq 'OK') { Write-Output $d.SelectedPath }; $f.Dispose()"
            )
        try:
            res = subprocess.run(
                ["powershell", "-NoProfile", "-STA", "-Command", ps],
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                creationflags=_WIN_NO_WINDOW,
            )
            p = res.stdout.strip()
            return {"ok": True, "path": p} if p else {"ok": False, "cancelled": True}
        except Exception as e:
            return {"ok": False, "error": str(e)}
    def _clean_host_env():
        env = os.environ.copy()
        for k in (
            "LD_LIBRARY_PATH", "LD_PRELOAD", "APPDIR", "APPIMAGE", "ARGV0", "OWD",
            "GTK_PATH", "GTK_EXE_PREFIX", "GTK_DATA_PREFIX", "GDK_PIXBUF_MODULE_FILE",
            "QT_PLUGIN_PATH", "QML2_IMPORT_PATH", "XDG_DATA_DIRS_ORIG",
        ):
            env.pop(k, None)
        return env

    title_map = {
        "nup": "Select Xenoblade X Switch 2 Dump (.nup)",
        "mod_zip": "Select Mod Archive (.zip)",
        "image": "Select Image",
        "save_file": "Select Save File or Backup (.zip / .sav)",
        "dump_dir": "Select Extracted Dump Folder (contains exefs/ and romfs/)",
        "install_dir": "Select Installation Folder",
    }
    title = title_map.get(mode, "Select Installation Folder")
    is_dir = mode not in ("nup", "mod_zip", "image", "save_file")

    candidates = []
    for tool in ("zenity", "kdialog", "yad", "qarma", "matedialog"):
        exe = shutil.which(tool)
        if not exe:
            continue
        if tool in ("zenity", "qarma", "matedialog"):
            cmd = [exe, "--file-selection", f"--filename={start}/", f"--title={title}"]
            if mode == "nup":
                cmd += ["--file-filter=Switch 2 NUP (*.nup)|*.nup", "--file-filter=All files|*"]
            elif mode == "mod_zip":
                cmd += ["--file-filter=ZIP (*.zip)|*.zip", "--file-filter=All files|*"]
            elif mode == "image":
                cmd += ["--file-filter=Images|*.png *.jpg *.jpeg *.webp *.PNG *.JPG *.JPEG *.WEBP", "--file-filter=All files|*"]
            elif mode == "save_file":
                cmd += ["--file-filter=Save / Backup (*.zip *.sav)|*.zip *.sav", "--file-filter=All files|*"]
            elif is_dir:
                cmd += ["--directory"]
            candidates.append((tool, cmd))
        elif tool == "yad":
            cmd = [exe, "--file", f"--filename={start}/", f"--title={title}"]
            if is_dir:
                cmd += ["--directory"]
            elif mode == "nup":
                cmd += ["--file-filter=Switch 2 NUP (*.nup)|*.nup", "--file-filter=All files|*"]
            elif mode == "mod_zip":
                cmd += ["--file-filter=ZIP (*.zip)|*.zip", "--file-filter=All files|*"]
            elif mode == "image":
                cmd += ["--file-filter=Images|*.png *.jpg *.jpeg *.webp *.PNG *.JPG *.JPEG *.WEBP", "--file-filter=All files|*"]
            elif mode == "save_file":
                cmd += ["--file-filter=Save / Backup (*.zip *.sav)|*.zip *.sav", "--file-filter=All files|*"]
            candidates.append((tool, cmd))
        elif tool == "kdialog":
            if mode == "nup":
                cmd = [exe, "--title", title, "--getopenfilename", start, "*.nup|Switch 2 NUP (*.nup)"]
            elif mode == "mod_zip":
                cmd = [exe, "--title", title, "--getopenfilename", start, "*.zip|ZIP (*.zip)"]
            elif mode == "image":
                cmd = [exe, "--title", title, "--getopenfilename", start, "*.png *.jpg *.jpeg *.webp|Images"]
            elif mode == "save_file":
                cmd = [exe, "--title", title, "--getopenfilename", start, "*.zip *.sav|Save / Backup"]
            else:
                cmd = [exe, "--title", title, "--getexistingdirectory", start]
            candidates.append((tool, cmd))

    host_env = _clean_host_env()
    for tool, cmd in candidates:
        try:
            res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=host_env)
            if res.returncode == 0:
                p = res.stdout.strip()
                if p:
                    return {"ok": True, "path": p}
                return {"ok": False, "cancelled": True}
            # returncode 1 (or 252 for yad) with empty stderr typically means user clicked Cancel
            err_txt = (res.stderr or "").strip()
            if res.returncode in (1, 252) and ("cannot open display" not in err_txt.lower() and "gtk-warning" not in err_txt.lower() and "symbol lookup error" not in err_txt.lower() and "error while loading shared libraries" not in err_txt.lower()):
                return {"ok": False, "cancelled": True}
        except Exception:
            continue

    # No working native dialog found -> trigger built-in web UI file/folder picker
    return {"ok": False, "fallback": True, "start": start, "mode": mode}


def list_fs_entries(path="", mode="install_dir", show_hidden=False):
    """List directory contents for the built-in cross-distro web file/folder picker."""
    is_dir_mode = mode not in ("nup", "mod_zip", "image", "save_file")
    ext_map = {
        "nup": {".nup"},
        "mod_zip": {".zip"},
        "image": {".png", ".jpg", ".jpeg", ".webp"},
        "save_file": {".zip", ".sav"},
    }
    allowed_exts = ext_map.get(mode)

    target = Path(path).expanduser() if path else Path.home()
    if target.is_file():
        target = target.parent
    while not target.exists() and target != target.parent:
        target = target.parent
    if not target.exists() or not target.is_dir():
        target = Path.home()
    try:
        target = target.resolve()
    except Exception:
        pass

    parent = str(target.parent) if target.parent != target else ""

    # Quick places (Home, common XDG folders, mounted external drives)
    places = []
    seen = set()
    def _add_place(label, p):
        try:
            pp = Path(p)
            if pp.is_dir():
                sp = str(pp)
                if sp not in seen:
                    seen.add(sp)
                    places.append({"label": label, "path": sp})
        except Exception:
            pass

    home = Path.home()
    _add_place("Home", home)
    for sub in ("Desktop", "Escritorio", "Downloads", "Descargas", "Documents", "Documentos", "Games", "Juegos"):
        _add_place(sub, home / sub)
    if os.name != "nt":
        user = os.environ.get("USER") or os.environ.get("LOGNAME") or ""
        for mount_base in (Path("/run/media") / user if user else None, Path("/media") / user if user else None, Path("/media"), Path("/mnt")):
            if mount_base and mount_base.is_dir():
                try:
                    for child in sorted(mount_base.iterdir()):
                        if child.is_dir():
                            _add_place(child.name, child)
                except Exception:
                    pass
        _add_place("/", Path("/"))
    else:
        for ch in "CDEFGHIJKLMNOPQRSTUVWXYZ":
            drv = Path(f"{ch}:/")
            if drv.exists():
                _add_place(f"{ch}:", drv)

    dirs = []
    files = []
    try:
        for entry in os.scandir(target):
            name = entry.name
            if not show_hidden and name.startswith("."):
                continue
            try:
                is_d = entry.is_dir(follow_symlinks=True)
            except OSError:
                continue
            if is_d:
                dirs.append({"name": name, "path": str(Path(target) / name), "is_dir": True, "size": 0})
            elif not is_dir_mode:
                ext = Path(name).suffix.lower()
                if allowed_exts is None or ext in allowed_exts:
                    try:
                        sz = entry.stat(follow_symlinks=True).st_size
                    except OSError:
                        sz = 0
                    files.append({"name": name, "path": str(Path(target) / name), "is_dir": False, "size": sz})
    except PermissionError:
        return {"ok": False, "error": "Permission denied.", "path": str(target), "parent": parent, "places": places, "entries": []}
    except Exception as e:
        return {"ok": False, "error": str(e), "path": str(target), "parent": parent, "places": places, "entries": []}

    dirs.sort(key=lambda x: x["name"].lower())
    files.sort(key=lambda x: x["name"].lower())
    return {
        "ok": True,
        "path": str(target),
        "parent": parent,
        "is_dir_mode": is_dir_mode,
        "places": places,
        "entries": dirs + files,
    }


# ---- INI quick settings helpers -------------------------------------------------------------------------
def read_ini_kv(path):
    data = {}
    section = ""
    if not path.exists():
        return data
    for raw in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or line.startswith(";"):
            continue
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1].strip().lower()
            data.setdefault(section, {})
        elif "=" in line:
            k, v = line.split("=", 1)
            data.setdefault(section, {})[k.strip().lower()] = v.strip()
    return data


def update_ini_keys(path, updates):
    """Preserve comments and formatting while updating [section] key = value pairs."""
    lines = path.read_text(encoding="utf-8", errors="ignore").splitlines() if path.exists() else []
    remaining = {sec.lower(): {k.lower(): str(v) for k, v in kvs.items()} for sec, kvs in updates.items()}
    out = []
    cur_sec = ""

    def flush_section(sec):
        if sec in remaining and remaining[sec]:
            for k, v in list(remaining[sec].items()):
                out.append(f"{k} = {v}")
            remaining[sec].clear()

    for raw in lines:
        s = raw.strip()
        if s.startswith("[") and s.endswith("]"):
            flush_section(cur_sec)
            cur_sec = s[1:-1].strip().lower()
            out.append(raw)
        elif "=" in s and not s.startswith("#") and not s.startswith(";"):
            k = s.split("=", 1)[0].strip().lower()
            if cur_sec in remaining and k in remaining[cur_sec]:
                out.append(f"{k} = {remaining[cur_sec].pop(k)}")
            else:
                out.append(raw)
        else:
            out.append(raw)
    flush_section(cur_sec)
    for sec, kvs in remaining.items():
        if kvs:
            out.append("")
            out.append(f"[{sec}]")
            for k, v in kvs.items():
                out.append(f"{k} = {v}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(out) + "\n", encoding="utf-8")


VALID_UPSCALERS = ("auto", "dlss", "fsr3", "taau", "fsr1", "nis", "bilinear")


def normalize_upscaler(val):
    u = str(val or "auto").strip().lower()
    if u == "spatial":
        return "bilinear"
    if u == "fsr":
        return "fsr3"
    return u if u in VALID_UPSCALERS else "auto"


def upscaler_from_ini(ctrl, nxrt):
    dlss_up = str(nxrt.get("dlss", {}).get("upscaler", "") or "").strip().lower()
    up_mode = str(ctrl.get("upscale", {}).get("mode") or nxrt.get("upscale", {}).get("mode") or "auto").strip().lower()
    if up_mode == "fsr1":
        return "fsr1"
    if up_mode == "nis":
        return "nis"
    if dlss_up == "auto" or up_mode == "auto":
        return "auto"
    if dlss_up == "fsr3" or up_mode == "fsr3":
        return "fsr3"
    if dlss_up == "taau":
        return "taau"
    if dlss_up in ("bilinear", "spatial"):
        return "bilinear"
    if dlss_up in ("dlss", "dlaa") or up_mode in ("dlss", "dlaa"):
        return "dlss"
    return "auto"


def upscaler_to_ini(upscaler):
    u = normalize_upscaler(upscaler)
    mapping = {
        "auto": ("auto", "auto"),
        "dlss": ("dlss", "dlss"),
        "fsr3": ("fsr3", "fsr3"),
        "taau": ("taau", "off"),
        "fsr1": ("bilinear", "fsr1"),
        "nis": ("bilinear", "nis"),
        "bilinear": ("bilinear", "off"),
    }
    return mapping.get(u, ("auto", "auto"))


def get_quick_settings():
    ctrl = read_ini_kv(PORT_ROOT / "run" / "controls.ini")
    nxrt = read_ini_kv(PORT_ROOT / "run" / "nxrt.ini")
    am_res = nxrt.get("am", {}).get("resolution", "3840x2160")
    out_h = 2160
    if "1080" in am_res:
        out_h = 1080
    elif "1440" in am_res:
        out_h = 1440
    upscaler = upscaler_from_ini(ctrl, nxrt)
    qual = (nxrt.get("dlss", {}).get("quality") or ctrl.get("upscale", {}).get("quality") or "native").strip().lower()
    sharp_raw = nxrt.get("dlss", {}).get("sharpness") or nxrt.get("upscale", {}).get("sharpness") or "0.25"
    preset = (nxrt.get("dlss", {}).get("preset") or "M").strip()
    return {
        "avatar_bust": int(ctrl.get("tweaks", {}).get("avatar_bust", "100") or 100),
        "party_bust": int(ctrl.get("tweaks", {}).get("party_bust", "100") or 100),
        "avatar_glutes": int(ctrl.get("tweaks", {}).get("avatar_glutes", "100") or 100),
        "party_glutes": int(ctrl.get("tweaks", {}).get("party_glutes", "100") or 100),
        "game_language": (ctrl.get("tweaks", {}).get("language") or nxrt.get("system", {}).get("language") or "auto") or "auto",
        "out_height": out_h,
        "window_mode": ctrl.get("display", {}).get("window_mode", "borderless"),
        "vsync": ctrl.get("display", {}).get("vsync", "1") in ("1", "true", "on"),
        "fps_limit": ctrl.get("display", {}).get("fps_limit", "auto"),
        "anisotropy": int(ctrl.get("display", {}).get("anisotropy", "16") or 16),
        "upscaler": upscaler,
        "dlss_mode": ctrl.get("upscale", {}).get("mode", "auto"),
        "dlss_quality": qual,
        "sharpness": float(sharp_raw or 0.25),
        "dlss_preset": preset,
        "fps_show": ctrl.get("fps", {}).get("show", "1") in ("1", "true", "on"),
        "menu_lang": ctrl.get("fps", {}).get("menu_lang", "en"),
    }


def save_quick_settings(payload):
    out_h = int(payload.get("out_height", 2160))
    res_map = {1080: "1920x1080", 1440: "2560x1440", 2160: "3840x2160"}
    am_res = res_map.get(out_h, "3840x2160")
    bust = max(70, min(140, int(payload.get("avatar_bust", 100))))
    party_bust = max(70, min(140, int(payload.get("party_bust", 100))))
    glutes = max(85, min(135, int(payload.get("avatar_glutes", 100))))
    party_glutes = max(85, min(135, int(payload.get("party_glutes", 100))))
    aniso = int(payload.get("anisotropy", 16))
    sharp = max(0.0, min(1.0, float(payload.get("sharpness", 0.25))))
    upscaler = normalize_upscaler(payload.get("upscaler") or payload.get("dlss_mode") or "auto")
    dlss_up, up_mode = upscaler_to_ini(upscaler)
    qual = str(payload.get("dlss_quality", "native") or "native").strip().lower()
    preset = str(payload.get("dlss_preset", "M") or "M").strip()
    glang = (payload.get("game_language", "auto") or "auto").strip()

    update_ini_keys(
        PORT_ROOT / "run" / "controls.ini",
        {
            "tweaks": {
                "avatar_bust": bust,
                "party_bust": party_bust,
                "avatar_glutes": glutes,
                "party_glutes": party_glutes,
                "language": glang or "auto",
            },
            "display": {
                "window_mode": payload.get("window_mode", "borderless"),
                "vsync": "1" if payload.get("vsync", True) else "0",
                "fps_limit": str(payload.get("fps_limit", "auto")),
                "anisotropy": aniso,
            },
            "upscale": {
                "mode": up_mode,
                "quality": qual,
                "sharpness": f"{sharp:.2f}",
            },
            "fps": {
                "show": "1" if payload.get("fps_show", True) else "0",
                "menu_lang": payload.get("menu_lang", "en"),
            },
        },
    )
    nxrt_up = {
        "am": {"resolution": am_res},
        "upscale": {
            "mode": up_mode,
            "quality": qual,
            "sharpness": f"{sharp:.2f}",
        },
        "dlss": {
            "upscaler": dlss_up,
            "quality": qual,
            "sharpness": f"{sharp:.2f}",
            "preset": preset,
        },
    }
    if glang and glang.lower() != "auto":
        nxrt_up["system"] = {"language": glang}
    else:
        nxrt_up["system"] = {"language": ""}
    update_ini_keys(PORT_ROOT / "run" / "nxrt.ini", nxrt_up)
    return get_quick_settings()


# ---- Patch helper for lifted c_000c.cpp & c_000d.cpp (separated Avatar vs Party bust & glute hooks) ----
def patch_lifted_avatar_bust():
    c_file = PORT_ROOT / "build" / "lift" / "main" / "c_000c.cpp"
    d_file = PORT_ROOT / "build" / "lift" / "main" / "c_000d.cpp"
    if not c_file.exists() or not d_file.exists():
        return False, "c_000c.cpp or c_000d.cpp not found after lift"

    msgs = []
    c_src = c_file.read_text(encoding="utf-8")
    if "xcx_apply_character_bust" not in c_src:
        if "xcx_apply_avatar_bust" in c_src:
            c_src = c_src.replace(
                'extern "C" void xcx_apply_avatar_bust(uint32_t is_female, float* out_xyz);',
                'extern "C" void xcx_apply_character_bust(uint64_t app_ptr, uint32_t is_female, float* out_xyz);',
                1,
            ).replace(
                "xcx_apply_avatar_bust(is_female, bxyz);",
                "xcx_apply_character_bust(c->x[19], is_female, bxyz);",
                1,
            )
            c_file.write_text(c_src, encoding="utf-8")
            msgs.append("Upgraded c_000c.cpp bust hook")
        else:
            decl_target = '#include <nxrecomp/cxx.h>\n#include "funcs.h"'
            decl_repl = decl_target + '\nextern "C" void xcx_apply_character_bust(uint64_t app_ptr, uint32_t is_female, float* out_xyz);'
            call_target = "  c->x[30] = 0x710033fac4ULL; f_71003667f8(c);\n  c->x[1] = (uint64_t)(c->x[19] + 720ULL);"
            call_repl = (
                "  c->x[30] = 0x710033fac4ULL; f_71003667f8(c);\n"
                "  {\n"
                "    const uint32_t is_female = rd32(c->x[19] + 736ULL);\n"
                "    float bxyz[3] = {1.0f, 1.0f, 1.0f};\n"
                "    xcx_apply_character_bust(c->x[19], is_female, bxyz);\n"
                "    uint32_t bx, by, bz;\n"
                "    __builtin_memcpy(&bx, &bxyz[0], 4);\n"
                "    __builtin_memcpy(&by, &bxyz[1], 4);\n"
                "    __builtin_memcpy(&bz, &bxyz[2], 4);\n"
                "    wr32(c->x[19] + 720ULL, bx);\n"
                "    wr32(c->x[19] + 724ULL, by);\n"
                "    wr32(c->x[19] + 728ULL, bz);\n"
                "  }\n"
                "  c->x[1] = (uint64_t)(c->x[19] + 720ULL);"
            )
            if decl_target not in c_src or call_target not in c_src:
                return False, "Could not locate f_710033fa20 hook point in c_000c.cpp"
            c_src = c_src.replace(decl_target, decl_repl, 1).replace(call_target, call_repl, 1)
            c_file.write_text(c_src, encoding="utf-8")
            msgs.append("Injected c_000c.cpp bust hook")

    d_src = d_file.read_text(encoding="utf-8")
    if "xcx_apply_skin_bone_scale" not in d_src:
        d_decl_target = '#include <nxrecomp/cxx.h>\n#include "funcs.h"'
        d_decl_repl = (
            d_decl_target
            + '\nextern "C" void xcx_note_appearance_avatar(uint64_t app_ptr, uint32_t has_face_color);'
            + '\nextern "C" void xcx_apply_skin_bone_scale(uint64_t skel_holder, int32_t bone_idx, float* mat16);'
        )
        avt_target = "  c->x[30] = 0x7100340dd0ULL; f_71003f586c(c);"
        avt_repl = avt_target + "\n  xcx_note_appearance_avatar(c->x[19], (uint32_t)(c->x[0] & 0xffULL));"
        fn_target = "void f_71003662c0(Ctx *__restrict c) {\n  c->fn = 0x71003662c0ULL;"
        fn_repl = fn_target + "\n  int32_t xcx_cur_bone = -1;"
        bone_target = (
            "  if (cond(c, 0)) goto L_7100366364;\n"
            "  {  uint64_t a = c->x[20] + 0ULL; c->x[12] = (uint64_t)(rd64(a));  }"
        )
        bone_repl = (
            "  if (cond(c, 0)) goto L_7100366364;\n"
            "  xcx_cur_bone = (int32_t)c->x[13];\n"
            "  {  uint64_t a = c->x[20] + 0ULL; c->x[12] = (uint64_t)(rd64(a));  }"
        )
        mat_target = (
            "  {  uint64_t a = c->x[8] + 24ULL; wrv(a, &c->v[2], 4);  }\n"
            "  {  uint64_t a = c->x[19] + 424ULL; c->x[12] = (uint64_t)(rd32(a));  }"
        )
        mat_repl = (
            "  {  uint64_t a = c->x[8] + 24ULL; wrv(a, &c->v[2], 4);  }\n"
            "  xcx_apply_skin_bone_scale(rd64(c->x[19] + 184ULL), xcx_cur_bone, reinterpret_cast<float*>(c->x[8] - 32ULL));\n"
            "  {  uint64_t a = c->x[19] + 424ULL; c->x[12] = (uint64_t)(rd32(a));  }"
        )
        for t in (d_decl_target, avt_target, fn_target, bone_target, mat_target):
            if t not in d_src:
                return False, f"Could not locate hook target in c_000d.cpp: {t[:48]}"
        d_src = (
            d_src.replace(d_decl_target, d_decl_repl, 1)
            .replace(avt_target, avt_repl, 1)
            .replace(fn_target, fn_repl, 1)
            .replace(bone_target, bone_repl, 1)
            .replace(mat_target, mat_repl, 1)
        )
        d_file.write_text(d_src, encoding="utf-8")
        msgs.append("Injected c_000d.cpp avatar & glutes hooks")

    if not msgs:
        return True, "Character bust & glutes hooks already present"
    return True, "; ".join(msgs)


# ---- Resumable 4-stage installer runner -----------------------------------------------------------------
class InstallJob:
    def __init__(self):
        self.lock = threading.Lock()
        self.running = False
        self.cancelled = False
        self.proc = None
        self.step = "idle"
        self.progress = 0.0
        self.message = "Ready"
        self.error = ""
        self.started_at = 0.0
        self.logs = []
        self.steps_state = {
            "extract": "pending",
            "lift": "pending",
            "compile": "pending",
            "prepare": "pending",
        }

    def log(self, line):
        with self.lock:
            self.logs.append(line.rstrip())
            if len(self.logs) > 300:
                self.logs = self.logs[-300:]

    def snapshot(self):
        with self.lock:
            elapsed = (time.time() - self.started_at) if self.running and self.started_at else 0.0
            return {
                "running": self.running,
                "step": self.step,
                "progress": round(self.progress, 1),
                "message": self.message,
                "error": self.error,
                "elapsed": round(elapsed, 1),
                "steps": dict(self.steps_state),
                "logs": self.logs[-80:],
            }

    def cancel(self):
        with self.lock:
            self.cancelled = True
            p = self.proc
        if p and p.poll() is None:
            try:
                p.terminate()
            except Exception:
                pass

    def run_cmd(self, cmd, cwd, on_line=None):
        self.log("$ " + " ".join(str(x) for x in cmd))
        kw = {
            "cwd": str(cwd),
            "stdout": subprocess.PIPE,
            "stderr": subprocess.STDOUT,
            "text": True,
            "encoding": "utf-8",
            "errors": "replace",
            "bufsize": 1,
        }
        if os.name == "nt":
            kw["creationflags"] = _WIN_NO_WINDOW
        p = subprocess.Popen(cmd, **kw)
        with self.lock:
            self.proc = p
        for line in p.stdout:
            self.log(line)
            if on_line:
                on_line(line)
            with self.lock:
                if self.cancelled:
                    p.terminate()
                    break
        rc = p.wait()
        with self.lock:
            self.proc = None
        return rc

    def start(self, source_path, source_mode, force_rebuild=False, dest_path="", game_language="auto", upscaler="auto", extra_mods=None):
        global PORT_ROOT
        with self.lock:
            if self.running:
                return False, "An installation is already running."
            if dest_path:
                PORT_ROOT = Path(dest_path).expanduser().resolve()
                _save_port_root(PORT_ROOT)
            self.running = True
            self.cancelled = False
            self.error = ""
            self.started_at = time.time()
            self.logs = []
            self.progress = 0.0
            self.step = "extract"
            self.message = "Starting installation..."
            self.steps_state = {k: "pending" for k in self.steps_state}
            self.extra_mods = [m for m in (extra_mods or []) if m in BUNDLED_MODS]

        t = threading.Thread(target=self._worker, args=(source_path, source_mode, force_rebuild, game_language, upscaler), daemon=True)
        t.start()
        return True, "Started"

    def _stage_bundle_into_dest(self):
        """When running from a read-only AppImage or staging into a new folder, copy/refresh build scaffolding & runtime libs."""
        if BUNDLE_ROOT.resolve() == PORT_ROOT.resolve():
            return
        PORT_ROOT.mkdir(parents=True, exist_ok=True)
        self.log(f"Staging port runtime & toolchain into {PORT_ROOT}...")
        if os.name == "nt":
            refresh_dirs = (
                "recomp", "scripts", "sites", "src", "runtime-src/include",
                "build/runtime-win", "build/win-deps", "run/assets", "installer",
            )
            for rel in refresh_dirs:
                s = BUNDLE_ROOT / rel
                d = PORT_ROOT / rel
                if s.exists():
                    d.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copytree(s, d, dirs_exist_ok=True)
            for exe_cand in (BUNDLE_ROOT / "XenobladeX-Installer.exe", BUNDLE_ROOT / "installer" / "XenobladeX-Installer.exe"):
                if exe_cand.is_file():
                    dst_exe = PORT_ROOT / "XenobladeX-Installer.exe"
                    try:
                        if not dst_exe.exists() or exe_cand.resolve() != dst_exe.resolve():
                            shutil.copy2(exe_cand, dst_exe)
                    except OSError:
                        pass
                    break
            for rel_file in ("run/jugar.bat",):
                s = BUNDLE_ROOT / rel_file
                d = PORT_ROOT / rel_file
                if s.exists():
                    d.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(s, d)
            for rel_file in ("run/nxrt.ini", "run/controls.ini"):
                s = BUNDLE_ROOT / rel_file
                d = PORT_ROOT / rel_file
                if s.exists() and not d.exists():
                    d.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(s, d)
        else:
            dirs = ("recomp", "scripts", "sites", "src", "runtime-src/include", "build/runtime-ngx", "third_party/ngx-sdk", "run/assets")
            for rel in dirs:
                s = BUNDLE_ROOT / rel
                d = PORT_ROOT / rel
                if s.exists() and not d.exists():
                    d.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copytree(s, d)
            for rel_file in ("run/nxrt.ini", "run/controls.ini", "run/jugar.sh"):
                s = BUNDLE_ROOT / rel_file
                d = PORT_ROOT / rel_file
                if s.exists() and not d.exists():
                    d.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(s, d)
        m_src = BUNDLE_ROOT / "mods"
        m_dst = PORT_ROOT / "mods"
        if m_src.is_dir():
            shutil.copytree(m_src, m_dst, dirs_exist_ok=True)
        spv_src = BUNDLE_ROOT / "run" / "shader_cache" / "spirv"
        spv_dst = PORT_ROOT / "run" / "shader_cache" / "spirv"
        if spv_src.is_dir() and not spv_dst.exists():
            spv_dst.parent.mkdir(parents=True, exist_ok=True)
            self.log("Copying pre-validated SPIR-V shaders...")
            shutil.copytree(spv_src, spv_dst)

    def _ensure_venv(self):
        vpy = (PORT_ROOT / ".venv" / "Scripts" / "python.exe") if os.name == "nt" else (PORT_ROOT / ".venv" / "bin" / "python")
        vpip = (PORT_ROOT / ".venv" / "Scripts" / "pip.exe") if os.name == "nt" else (PORT_ROOT / ".venv" / "bin" / "pip")
        if vpy.exists():
            if os.name == "nt":
                chk = subprocess.run(
                    [str(vpy), "-c", "import capstone, lz4, elftools, zstandard"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    creationflags=_WIN_NO_WINDOW,
                )
                if chk.returncode == 0:
                    return vpy
            else:
                return vpy
        if not vpy.exists():
            self.log("Creating Python .venv for ARM64 lifter & NUP extractor...")
            rc = self.run_cmd([sys.executable, "-m", "venv", str(PORT_ROOT / ".venv")], PORT_ROOT)
            if rc != 0:
                raise RuntimeError("Failed to create Python venv.")
        if os.name == "nt":
            pkgs = ["capstone==5.0.9", "lz4", "pyelftools", "zstandard"]
            self.log("Installing Windows Python dependencies (capstone, lz4, pyelftools, zstandard)...")
            rc = self.run_cmd([str(vpy), "-m", "pip", "install", "--quiet", "--disable-pip-version-check", *pkgs], PORT_ROOT)
            if rc != 0:
                raise RuntimeError("Failed to install Python dependencies in .venv.")
        else:
            req = PORT_ROOT / "recomp" / "requirements.txt"
            rc = self.run_cmd([str(vpip), "install", "--quiet", "-r", str(req)], PORT_ROOT)
            if rc != 0:
                raise RuntimeError("Failed to install lifter Python dependencies from recomp/requirements.txt.")
        return vpy

    def _ensure_win_llvm(self, vpy):
        if os.name != "nt":
            return
        tc_script = PORT_ROOT / "scripts" / "win" / "toolchain.py"
        if not tc_script.is_file():
            return
        import importlib.util
        spec = importlib.util.spec_from_file_location("nx_win_tc_inst", tc_script)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        tc = mod.discover_toolchain(PORT_ROOT)
        if tc["ok"]:
            return
        missing = tc.get("missing") or []
        need_msvc = any(("MSVC" in m or "Windows" in m) for m in missing)
        if need_msvc:
            raise RuntimeError(mod.format_missing_help(tc))
        # Only LLVM is missing -> auto-download portable LLVM 23.1.6 using .venv's zstandard!
        with self.lock:
            self.message = "Downloading portable LLVM 23.1.6 toolchain..."
        rc = self.run_cmd([str(vpy), "-u", str(tc_script), "--install-llvm"], PORT_ROOT)
        if rc != 0:
            raise RuntimeError("Automatic portable LLVM download failed. Check internet connection.")

    def _worker(self, source_path, source_mode, force_rebuild, game_language="auto", upscaler="auto"):
        try:
            self._stage_bundle_into_dest()
            state = load_install_json()
            src = Path(source_path).expanduser().resolve() if source_path else None
            dump_dir = PORT_ROOT / "dump"

            # ---- STEP 1: EXTRACT / VALIDATE DUMP (0..25%) ----
            with self.lock:
                self.step = "extract"
                self.steps_state["extract"] = "active"
                self.message = "Checking & extracting game dump..."
            t0 = time.time()
            exefs_main = dump_dir / "exefs" / "main"
            romfs_ard = dump_dir / "romfs" / "sts.ard"

            if not force_rebuild and exefs_main.exists() and romfs_ard.exists() and not source_path:
                self.log("Existing extracted dump detected in dump/ — skipping extraction.")
            else:
                if not src or not src.exists():
                    if exefs_main.exists() and romfs_ard.exists():
                        self.log("Using existing dump/ directory.")
                    else:
                        raise RuntimeError("Please select a valid .nup dump file or an extracted dump folder (exefs + romfs).")
                elif source_mode == "nup" or src.is_file():
                    if not NUP_EXTRACTOR.exists():
                        raise RuntimeError("nup-extraer.py tool missing from installer/tools/")
                    dump_dir.mkdir(parents=True, exist_ok=True)
                    def on_ext(line):
                        m = re.search(r"romfs\s+([0-9.]+)/([0-9.]+)\s+GB", line)
                        if m:
                            cur, tot = float(m.group(1)), max(0.1, float(m.group(2)))
                            with self.lock:
                                self.progress = min(24.0, (cur / tot) * 24.0)
                                self.message = f"Extracting RomFS ({cur:.1f} / {tot:.1f} GB)..."
                    ext_py = str(self._ensure_venv()) if os.name == "nt" else sys.executable
                    rc = self.run_cmd([ext_py, "-u", str(NUP_EXTRACTOR), str(src), "--out", str(dump_dir)], PORT_ROOT, on_ext)
                    if rc != 0:
                        raise RuntimeError(f"Extraction failed (exit code {rc}). Check log for details.")
                else:
                    # User picked an already-extracted folder containing exefs/ and romfs/
                    if not (src / "exefs" / "main").exists() or not (src / "romfs" / "sts.ard").exists():
                        raise RuntimeError("Selected folder must contain exefs/main and romfs/sts.ard.")
                    if src != dump_dir:
                        if dump_dir.is_symlink():
                            dump_dir.unlink()
                        elif dump_dir.exists():
                            if os.name == "nt":
                                subprocess.run(["cmd", "/c", "rmdir", str(dump_dir)], creationflags=_WIN_NO_WINDOW)
                            if dump_dir.exists():
                                shutil.rmtree(dump_dir)
                        if os.name == "nt":
                            # NTFS directory junction works without Administrator privileges
                            rc = subprocess.run(["cmd", "/c", "mklink", "/J", str(dump_dir), str(src)], creationflags=_WIN_NO_WINDOW).returncode
                            if rc != 0:
                                shutil.copytree(src, dump_dir)
                        else:
                            dump_dir.symlink_to(src)
                        self.log(f"Linked dump/ -> {src}")

            if not (dump_dir / "exefs" / "main").exists() or not (dump_dir / "romfs" / "sts.ard").exists():
                raise RuntimeError("Dump verification failed: exefs/main or romfs/sts.ard missing.")

            state["steps"]["extract"] = {"finished": now_iso(), "seconds": round(time.time() - t0, 1)}
            save_install_json(state)
            with self.lock:
                self.steps_state["extract"] = "done"
                self.progress = 25.0

            # ---- STEP 2: LIFT & PATCH (25..45%) ----
            with self.lock:
                self.step = "lift"
                self.steps_state["lift"] = "active"
                self.message = "Lifting Switch 2 ARM64 binaries to C++..."
            t0 = time.time()
            lift_main = PORT_ROOT / "build" / "lift" / "main" / "c_000c.cpp"
            if force_rebuild or not lift_main.exists():
                vpy = self._ensure_venv()
                lift_cmd = (
                    [str(vpy), "-u", str(PORT_ROOT / "scripts" / "win" / "lift_win.py")]
                    if os.name == "nt"
                    else ["bash", str(PORT_ROOT / "scripts" / "lift.sh")]
                )
                rc = self.run_cmd(lift_cmd, PORT_ROOT)
                if rc != 0:
                    raise RuntimeError(f"Lifting failed (exit code {rc}).")
            else:
                self.log("Lifted C++ sources already present in build/lift/ — reusing.")

            ok_patch, patch_msg = patch_lifted_avatar_bust()
            self.log(patch_msg)
            if not ok_patch:
                raise RuntimeError(patch_msg)

            state["steps"]["lift"] = {"finished": now_iso(), "seconds": round(time.time() - t0, 1)}
            save_install_json(state)
            with self.lock:
                self.steps_state["lift"] = "done"
                self.progress = 45.0

            # ---- STEP 3: COMPILE & LINK (45..88%) ----
            with self.lock:
                self.step = "compile"
                self.steps_state["compile"] = "active"
                self.message = "Compiling lifted C++ & linking xcx_boot..."
            t0 = time.time()
            boot_bin = (PORT_ROOT / "build" / "boot-win" / "xcx_boot.exe") if os.name == "nt" else (PORT_ROOT / "build" / "boot" / "xcx_boot")
            need_relink = False
            if os.name == "nt" and boot_bin.exists():
                bt = boot_bin.stat().st_mtime
                for _lib in ("nxrt.lib", "nxrt_gfx.lib"):
                    _lp = PORT_ROOT / "build" / "runtime-win" / _lib
                    if _lp.is_file() and _lp.stat().st_mtime > bt:
                        need_relink = True
            if force_rebuild or not boot_bin.exists() or need_relink:
                if os.name == "nt":
                    _vpy = self._ensure_venv()
                    self._ensure_win_llvm(_vpy)
                total_units = [135]
                done_units = [0]
                def on_comp(line):
                    m = re.match(r"a compilar:\s*(\d+)", line.strip())
                    if m:
                        total_units[0] = max(1, int(m.group(1)))
                    elif line.startswith("ok "):
                        done_units[0] += 1
                        frac = min(1.0, done_units[0] / total_units[0])
                        with self.lock:
                            self.progress = 45.0 + frac * 35.0
                            self.message = f"Compiling lifted modules ({done_units[0]}/{total_units[0]})..."
                comp_cmd = (
                    [sys.executable, "-u", str(PORT_ROOT / "scripts" / "win" / "compile_win.py")]
                    if os.name == "nt"
                    else ["bash", str(PORT_ROOT / "scripts" / "compile.sh")]
                )
                rc = self.run_cmd(comp_cmd, PORT_ROOT, on_comp)
                if rc != 0:
                    raise RuntimeError(f"Compilation failed (exit code {rc}).")
                with self.lock:
                    self.progress = 82.0
                    self.message = "Linking xcx_boot with native DLSS 4 runtime..."
                link_cmd = (
                    [sys.executable, "-u", str(PORT_ROOT / "scripts" / "win" / "link_win.py")]
                    if os.name == "nt"
                    else ["bash", str(PORT_ROOT / "scripts" / "link.sh")]
                )
                rc = self.run_cmd(link_cmd, PORT_ROOT)
                if rc != 0:
                    raise RuntimeError(f"Linking failed (exit code {rc}).")
            else:
                self.log("xcx_boot binary already compiled & linked — reusing.")

            state["steps"]["compile"] = {"finished": now_iso(), "seconds": round(time.time() - t0, 1)}
            save_install_json(state)
            with self.lock:
                self.steps_state["compile"] = "done"
                self.progress = 88.0

            # ---- STEP 4: PREPARE ASSETS & SHADERS (88..100%) ----
            with self.lock:
                self.step = "prepare"
                self.steps_state["prepare"] = "active"
                self.message = "Verifying 9,351 SPIR-V shaders, menu assets & launcher..."
            t0 = time.time()
            assets_dst = PORT_ROOT / "run" / "assets"
            assets_dst.mkdir(parents=True, exist_ok=True)
            for fname in ("menu_logo.png", "splash.png"):
                s = BUNDLE_ROOT / "run" / "assets" / fname
                d = assets_dst / fname
                if s.exists() and s.resolve() != d.resolve():
                    shutil.copy2(s, d)
            for fname in ("menu_bg.png", "menu_logo.png"):
                s = UI_DIR / "assets" / fname
                d = assets_dst / fname
                if s.exists() and not d.exists():
                    shutil.copy2(s, d)
            spv_count = count_shaders()
            self.log(f"Verified shader cache: {spv_count} SPIR-V shaders ready.")
            jugar = PORT_ROOT / "run" / "jugar.sh"
            if jugar.exists():
                os.chmod(jugar, 0o755)
            # Rewrite nxrt.ini paths to match this installation directory
            nxrt_updates = {
                "fs": {"romfs": str(PORT_ROOT / "dump" / "romfs"), "save_dir": "save"},
                "nvn": {
                    "shader_cache": str(PORT_ROOT / "run" / "shader_cache" / "spirv"),
                    "dump_missing": str(PORT_ROOT / "run" / "missing"),
                },
            }
            if (PORT_ROOT / "dump" / "dlc").is_dir():
                nxrt_updates["aoc"] = {"dir": str(PORT_ROOT / "dump" / "dlc")}
            dlss_up, up_mode = upscaler_to_ini(upscaler or "auto")
            nxrt_updates["upscale"] = {"mode": up_mode}
            nxrt_updates["dlss"] = {"upscaler": dlss_up}
            update_ini_keys(PORT_ROOT / "run" / "nxrt.ini", nxrt_updates)
            update_ini_keys(PORT_ROOT / "run" / "controls.ini", {"upscale": {"mode": up_mode}})
            self.log(f"Configured upscaler: {normalize_upscaler(upscaler)}")
            # Performance profile (additive): "auto" applies the APU profile ONLY on an integrated GPU, once per install
            # (marker [perf] profile in nxrt.ini); "apu" forces it; "dedicated" writes nothing. Dedicated GPUs keep the shipped defaults.
            try:
                _perf_req = str(getattr(self, "perf_profile", "auto") or "auto").strip().lower()
                _nx_ini = PORT_ROOT / "run" / "nxrt.ini"
                _ct_ini = PORT_ROOT / "run" / "controls.ini"
                _nx_now = read_ini_kv(_nx_ini)
                _hw_p = _detect_hardware_once()
                _apply_apu = _perf_req == "apu" or (
                    _perf_req == "auto" and _hw_p.get("is_igpu") and not _nx_now.get("perf", {}).get("profile")
                )
                if _apply_apu:
                    _ct_now = read_ini_kv(_ct_ini)
                    _nx_apu = {"am": {"resolution": "1920x1080"}, "perf": {"profile": "apu"}}
                    _ct_apu = {}
                    if normalize_upscaler(upscaler or "auto") == "auto":
                        _nx_apu["upscale"] = {"mode": "fsr3", "quality": "balanced"}
                        _nx_apu["dlss"] = {"upscaler": "fsr3", "quality": "balanced"}
                        _ct_apu["upscale"] = {"mode": "fsr3", "quality": "balanced"}
                    _disp = {}
                    if "anisotropy" in _ct_now.get("display", {}):
                        _disp["anisotropy"] = "4"
                    if "astc_quality" in _ct_now.get("display", {}):
                        _disp["astc_quality"] = "fast"
                    if _disp:
                        _ct_apu["display"] = _disp
                    update_ini_keys(_nx_ini, _nx_apu)
                    if _ct_apu:
                        update_ini_keys(_ct_ini, _ct_apu)
                    self.log("Performance profile: APU / integrated GPU (1080p + FSR 3.1 Balanced, anisotropy 4, ASTC fast). Change anytime in Settings.")
                elif _perf_req == "dedicated":
                    self.log("Performance profile: dedicated GPU (shipped defaults kept).")
            except Exception as _perf_err:
                self.log(f"Performance profile skipped: {_perf_err}")
            if os.name == "nt":
                # Windows NVIDIA Vulkan requires whole-pool import (chunk_mb=0, granule_mb=32) to prevent VK_ERROR_DEVICE_LOST;
                # compile_priority=idle + present_mode=mailbox prevent background shader workers and FIFO VSync stalls.
                update_ini_keys(
                    PORT_ROOT / "run" / "nxrt.ini",
                    {
                        "nvn": {"pool_import_granule_mb": "32", "pool_import_chunk_mb": "0", "compile_priority": "idle"},
                        "gfx": {"present_mode": "mailbox"},
                    },
                )
            if game_language:
                update_ini_keys(PORT_ROOT / "run" / "controls.ini", {"tweaks": {"language": game_language}})
                sys_lang = "" if game_language.lower() == "auto" else game_language
                update_ini_keys(PORT_ROOT / "run" / "nxrt.ini", {"system": {"language": sys_lang}})
                self.log(f"Configured game language: {game_language}")
            if os.name == "nt":
                hw_now = _detect_hardware_once()
                want_up = normalize_upscaler(upscaler or "auto")
                if hw_now.get("gpu_vendor") == "nvidia" and hw_now.get("recommended_upscaler") == "dlss" and want_up in ("auto", "dlss"):
                    up_script = PORT_ROOT / "scripts" / "win" / "upscalers_win.py"
                    if up_script.is_file():
                        with self.lock:
                            self.message = "Setting up NVIDIA Streamline & DLSS 4..."
                        self.run_cmd([sys.executable, "-u", str(up_script), str(PORT_ROOT)], PORT_ROOT)
                _save_port_root(PORT_ROOT)
            extra_list = getattr(self, "extra_mods", [])
            built_mods = []
            for mod_name in extra_list:
                try:
                    r = install_bundled_mod(mod_name, self.log)
                    if r.get("ok"):
                        built_mods.append(mod_name)
                    else:
                        self.log(f"Mod {mod_name} was not installed: {r.get('error')}")
                except Exception as _mod_err:
                    self.log(f"Mod {mod_name} was not installed: {_mod_err}")
            if len(built_mods) > 1:
                self.log(f"Both mods built ({', '.join(built_mods)}). Active: {built_mods[-1]} (switch or disable anytime in Mods tab).")
            state["steps"]["prepare"] = {
                "finished": now_iso(),
                "seconds": round(time.time() - t0, 1),
                "shaders": spv_count,
            }
            try:
                sc = create_desktop_shortcut()
                if sc.get("ok"):
                    self.log(f"Created launcher shortcut: {sc.get('path')}")
            except Exception as _sc_err:
                self.log(f"Shortcut note: {_sc_err}")
            save_install_json(state)

            with self.lock:
                self.steps_state["prepare"] = "done"
                self.progress = 100.0
                self.step = "done"
                self.message = "Installation complete! Ready to play at 4K 60 FPS."
                self.running = False
            globals()["_LAST_ACTIVITY"] = time.time()
        except Exception as e:
            self.log(f"ERROR: {e}")
            with self.lock:
                if self.step in self.steps_state:
                    self.steps_state[self.step] = "error"
                self.error = str(e)
                self.message = f"Failed: {e}"
                self.running = False


JOB = InstallJob()


# ---- GitHub Releases Auto-Updater -----------------------------------------------------------------------
def _ver_tuple(tag):
    nums = re.findall(r"\d+", str(tag or "0"))
    return tuple(int(x) for x in nums[:3]) if nums else (0, 0, 0)


class Updater:
    def __init__(self):
        self.lock = threading.Lock()
        self.checking = False
        self.downloading = False
        self.progress = 0.0
        self.current = APP_VERSION
        self.latest = APP_VERSION
        self.update_available = False
        self.asset_name = ""
        self.asset_url = ""
        self.release_url = f"https://github.com/{GITHUB_REPO}/releases"
        self.notes = ""
        self.message = ""
        self.applied = False

    def snapshot(self):
        with self.lock:
            return {
                "repo": GITHUB_REPO,
                "current": self.current,
                "latest": self.latest,
                "checking": self.checking,
                "downloading": self.downloading,
                "progress": round(self.progress, 1),
                "update_available": self.update_available,
                "asset_name": self.asset_name,
                "release_url": self.release_url,
                "notes": self.notes,
                "message": self.message,
                "applied": self.applied,
            }

    def check_async(self):
        with self.lock:
            if self.checking or self.downloading:
                return
            self.checking = True
            self.message = ""
        threading.Thread(target=self._check_worker, daemon=True).start()

    def _check_worker(self):
        try:
            req = urllib.request.Request(
                GITHUB_LATEST_API,
                headers={"User-Agent": f"XCX-PC-PORT/{APP_VERSION}", "Accept": "application/vnd.github+json"},
            )
            with urllib.request.urlopen(req, timeout=8) as resp:
                rel = json.loads(resp.read().decode("utf-8"))
            tag = str(rel.get("tag_name", "")).lstrip("vV")
            html_url = rel.get("html_url", self.release_url)
            notes = (rel.get("body") or "")[:500]
            want_suffix = "-Windows.zip" if os.name == "nt" else ".AppImage"
            asset_name, asset_url = "", ""
            for a in rel.get("assets", []):
                n = a.get("name", "")
                if n.endswith(want_suffix):
                    asset_name = n
                    asset_url = a.get("browser_download_url", "")
                    break
            avail = bool(tag and _ver_tuple(tag) > _ver_tuple(APP_VERSION) and asset_url)
            with self.lock:
                self.latest = tag or APP_VERSION
                self.release_url = html_url
                self.notes = notes
                self.asset_name = asset_name
                self.asset_url = asset_url
                self.update_available = avail
                self.message = f"Update v{self.latest} available" if avail else f"Up to date (v{APP_VERSION})"
        except Exception as e:
            with self.lock:
                self.message = f"Update check skipped ({type(e).__name__})"
        finally:
            with self.lock:
                self.checking = False

    def apply_async(self):
        with self.lock:
            if self.downloading or not self.asset_url:
                return False, "No update asset available."
            self.downloading = True
            self.progress = 0.0
            self.applied = False
            self.message = f"Downloading {self.asset_name}..."
            url = self.asset_url
            name = self.asset_name
        threading.Thread(target=self._apply_worker, args=(url, name), daemon=True).start()
        return True, "Downloading update..."

    def _apply_worker(self, url, name):
        try:
            tmp_dir = PORT_ROOT / ".update_tmp"
            tmp_dir.mkdir(parents=True, exist_ok=True)
            dst_file = tmp_dir / name
            req = urllib.request.Request(url, headers={"User-Agent": f"XCX-PC-PORT/{APP_VERSION}"})
            with urllib.request.urlopen(req, timeout=60) as resp:
                total = int(resp.headers.get("Content-Length", "0") or 0)
                got = 0
                with open(dst_file, "wb") as out:
                    while True:
                        chunk = resp.read(256 * 1024)
                        if not chunk:
                            break
                        out.write(chunk)
                        got += len(chunk)
                        if total > 0:
                            with self.lock:
                                self.progress = min(98.0, (got / total) * 98.0)

            if os.name != "nt":
                os.chmod(dst_file, 0o755)
                appimage = os.environ.get("APPIMAGE", "")
                if appimage and os.path.exists(appimage):
                    target = Path(appimage)
                    backup = target.with_suffix(".AppImage.old")
                    if backup.exists():
                        backup.unlink()
                    shutil.copy2(dst_file, target.with_suffix(".AppImage.new"))
                    os.chmod(target.with_suffix(".AppImage.new"), 0o755)
                    os.replace(target.with_suffix(".AppImage.new"), target)
                    shutil.rmtree(tmp_dir, ignore_errors=True)
                    with self.lock:
                        self.progress = 100.0
                        self.applied = True
                        self.message = f"Updated to v{self.latest}! Restarting..."
                    threading.Timer(1.2, lambda: os.execv(str(target), [str(target)])).start()
                else:
                    final_dst = PORT_ROOT / "dist" / name
                    final_dst.parent.mkdir(parents=True, exist_ok=True)
                    shutil.move(str(dst_file), str(final_dst))
                    shutil.rmtree(tmp_dir, ignore_errors=True)
                    with self.lock:
                        self.progress = 100.0
                        self.applied = True
                        self.message = f"Downloaded to {final_dst}"
            else:
                # Windows: extract updated zip over PORT_ROOT preserving user dump/, save/, controls.ini, nxrt.ini
                preserve = {"run/controls.ini", "run/nxrt.ini"}
                with zipfile.ZipFile(dst_file, "r") as zf:
                    for member in zf.infolist():
                        parts = Path(member.filename).parts
                        if len(parts) < 2:
                            continue
                        rel = Path(*parts[1:])
                        rel_posix = rel.as_posix()
                        if rel_posix in preserve and (PORT_ROOT / rel).exists():
                            continue
                        if member.is_dir():
                            (PORT_ROOT / rel).mkdir(parents=True, exist_ok=True)
                        else:
                            dst_path = PORT_ROOT / rel
                            dst_path.parent.mkdir(parents=True, exist_ok=True)
                            if dst_path.suffix.lower() == ".exe" and dst_path.exists():
                                old_path = dst_path.with_name(dst_path.name + ".old")
                                try:
                                    if old_path.exists():
                                        old_path.unlink()
                                    dst_path.rename(old_path)
                                except Exception:
                                    pass
                            with zf.open(member) as src, open(dst_path, "wb") as out:
                                shutil.copyfileobj(src, out)
                shutil.rmtree(tmp_dir, ignore_errors=True)
                with self.lock:
                    self.progress = 100.0
                    self.applied = True
                    self.message = f"Updated to v{self.latest}! Please reopen XenobladeX-Installer.exe."
        except Exception as e:
            with self.lock:
                self.message = f"Update failed: {e}"
        finally:
            with self.lock:
                self.downloading = False


UPDATER = Updater()


# ---- Bundled mods generated from the user's own dump ----------------------------------------------------------
# Only the mods named here are offered by the installer and the Mods tab. Each ships a make_mod.py with
# build(romfs, mod_dir) and is_built(mod_dir); no game data ships with them.
BUNDLED_MODS = {
    "VersionUltraCensurada": {
        "title": {"en": "Ultra Censored Version", "es": "Versión Ultra Censurada"},
        "desc": {
            "en": "Every character wears the ultra-censored version of the gear pieces that have one.",
            "es": "Todas las chicas usan la versión ultra censurada de las prendas que la tienen.",
        },
        "conflicts": ["VersionSinCensura"],
    },
    "VersionSinCensura": {
        "title": {"en": "Uncensored Version", "es": "Versión Sin Censura"},
        "desc": {
            "en": "Lin and everyone else use the uncensored version of those gear pieces again.",
            "es": "Lin y el resto vuelven a usar la versión sin censura de esas prendas.",
        },
        "conflicts": ["VersionUltraCensurada"],
    },
}
_BUNDLED_LOCK = threading.Lock()


def _bundled_mod_script(name):
    for base in (BUNDLE_ROOT / "mods" / name, PORT_ROOT / "mods" / name, PORT_ROOT / "run" / "mods" / name):
        f = base / "make_mod.py"
        if f.is_file():
            return f
    return None


def _load_mod_module(script):
    import importlib.util
    spec = importlib.util.spec_from_file_location(f"bundled_mod_{script.parent.name}", script)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def bundled_mods_status():
    out = []
    for name, meta in BUNDLED_MODS.items():
        script = _bundled_mod_script(name)
        dst = PORT_ROOT / "run" / "mods" / name
        built = False
        if script and dst.is_dir():
            try:
                built = bool(_load_mod_module(script).is_built(dst))
            except Exception:
                built = False
        out.append({"name": name, "title": meta["title"], "desc": meta["desc"], "available": bool(script),
                    "installed": dst.is_dir(), "built": built})
    return out


def install_bundled_mod(name, log=None):
    """Copies a bundled mod into run/mods, builds it from this install's romfs and enables it."""
    if name not in BUNDLED_MODS:
        return {"ok": False, "error": "Unknown mod."}
    script = _bundled_mod_script(name)
    if not script:
        return {"ok": False, "error": "This mod is not included in this build."}
    romfs = PORT_ROOT / "dump" / "romfs"
    if not (romfs / "sts.arh").is_file():
        return {"ok": False, "error": "Install the game first (dump/romfs not found)."}
    with _BUNDLED_LOCK:
        dst = PORT_ROOT / "run" / "mods" / name
        dst.mkdir(parents=True, exist_ok=True)
        for f in ("make_mod.py", "README.md"):
            src = script.parent / f
            if src.is_file() and src.resolve() != (dst / f).resolve():
                shutil.copy2(src, dst / f)
        try:
            # Expose .venv site-packages (for zstandard on Windows) when invoked from system Python
            for _sp in (PORT_ROOT / ".venv" / "Lib" / "site-packages", BUNDLE_ROOT / ".venv" / "Lib" / "site-packages"):
                if _sp.is_dir() and str(_sp) not in sys.path:
                    sys.path.insert(0, str(_sp))
            msg = _load_mod_module(dst / "make_mod.py").build(romfs, dst)
        except Exception as e:
            if log:
                log(f"Mod {name}: {e}")
            return {"ok": False, "error": str(e)}
        nxrt_ini = PORT_ROOT / "run" / "nxrt.ini"
        disabled = [x for x in MGR._read_disabled_mods(nxrt_ini) if x != name]
        for other in BUNDLED_MODS.get(name, {}).get("conflicts", []):
            if other not in disabled:
                disabled.append(other)
        update_ini_keys(nxrt_ini, {"fs": {"mods": "mods"}, "mods": {"disabled": ",".join(disabled)}})
    if log:
        log(f"Mod {name}: {msg}")
    return {"ok": True, "message": msg}


def install_shortcut_icon(fallback):
    """Install a named icon so the desktop never shows a cached old logo. Returns the Icon= value."""
    name = "xcx-switch2"
    base = Path.home() / ".local" / "share" / "icons" / "hicolor"
    try:
        for size in (256, 512):
            dst = base / f"{size}x{size}" / "apps"
            dst.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(UI_DIR / "assets" / f"icon_{size}.png", dst / f"{name}.png")
        return name
    except OSError:
        return str(fallback)


def refresh_runtime_libs():
    """After an update: bring the install's prebuilt runtime libraries up to date and relink the game once."""
    if BUNDLE_ROOT.resolve() == PORT_ROOT.resolve():
        return True, ""

    def digest(p):
        h = hashlib.sha256()
        with open(p, "rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                h.update(chunk)
        return h.hexdigest()

    if os.name == "nt":
        src_dir = BUNDLE_ROOT / "build" / "runtime-win"
        dst_dir = PORT_ROOT / "build" / "runtime-win"
        link_py = PORT_ROOT / "scripts" / "win" / "link_win.py"
        if not src_dir.is_dir() or not dst_dir.is_dir() or not link_py.is_file():
            return True, ""
        changed = []
        for s in sorted(src_dir.glob("nxrt*.lib")):
            d = dst_dir / s.name
            if not d.exists() or d.stat().st_size != s.stat().st_size or digest(d) != digest(s):
                changed.append((s, d))
        if not changed:
            return True, ""
        saved = []
        for s, d in changed:
            if d.exists():
                bak = d.with_name(d.name + ".prev")
                shutil.copy2(d, bak)
                saved.append((bak, d))
            shutil.copy2(s, d)
        log_path = PORT_ROOT / "run" / "runtime_update.log"
        with open(log_path, "w", encoding="utf-8") as out:
            out.write("Updated Windows runtime libraries: " + ", ".join(s.name for s, _ in changed) + "\n")
            out.flush()
            rc = subprocess.call(
                [sys.executable, "-u", str(link_py)],
                cwd=str(PORT_ROOT),
                stdout=out,
                stderr=subprocess.STDOUT,
                creationflags=_WIN_NO_WINDOW,
            )
        if rc != 0:
            for bak, d in saved:
                os.replace(bak, d)
            return False, f"Relinking with updated runtime failed (see {log_path})."
        for bak, _ in saved:
            bak.unlink(missing_ok=True)
        return True, f"Updated {len(changed)} Windows runtime libraries and relinked."

    src_dir = BUNDLE_ROOT / "build" / "runtime-ngx"
    dst_dir = PORT_ROOT / "build" / "runtime-ngx"
    link = PORT_ROOT / "scripts" / "link.sh"
    if not src_dir.is_dir() or not dst_dir.is_dir() or not link.exists():
        return True, ""
    changed = []
    for s in sorted(src_dir.glob("libnxrt*.a")):
        d = dst_dir / s.name
        if not d.exists() or d.stat().st_size != s.stat().st_size or digest(d) != digest(s):
            changed.append((s, d))
    if not changed:
        return True, ""
    saved = []
    for s, d in changed:
        if d.exists():
            bak = d.with_name(d.name + ".prev")
            shutil.copy2(d, bak)
            saved.append((bak, d))
        shutil.copy2(s, d)
    log_path = PORT_ROOT / "run" / "runtime_update.log"
    with open(log_path, "w", encoding="utf-8") as out:
        out.write("Updated runtime libraries: " + ", ".join(s.name for s, _ in changed) + "\n")
        out.flush()
        rc = subprocess.call(["bash", str(link)], cwd=str(PORT_ROOT), stdout=out, stderr=subprocess.STDOUT)
    if rc != 0:
        for bak, d in saved:
            os.replace(bak, d)
        with open(log_path, "a", encoding="utf-8") as out:
            out.write("\nLink failed; restored the previous runtime libraries.\n")
            out.flush()
            subprocess.call(["bash", str(link)], cwd=str(PORT_ROOT), stdout=out, stderr=subprocess.STDOUT)
        return False, f"Relinking with the updated runtime failed (see {log_path})."
    for bak, _ in saved:
        bak.unlink(missing_ok=True)
    return True, f"Updated {len(changed)} runtime libraries and relinked."

def create_desktop_shortcut():
    if os.name == "nt":
        icon_dst = PORT_ROOT / "run" / "assets" / "installer_icon.ico"
        if not icon_dst.is_file():
            for cand_ico in (
                UI_DIR / "assets" / "installer_icon.ico",
                BUNDLE_ROOT / "installer" / "ui" / "assets" / "installer_icon.ico",
                BUNDLE_ROOT / "run" / "assets" / "installer_icon.ico",
            ):
                if cand_ico.is_file():
                    icon_dst.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(cand_ico, icon_dst)
                    break

        target_exe = PORT_ROOT / "XenobladeX-Installer.exe"
        if not target_exe.is_file():
            for cand_exe in (BUNDLE_ROOT / "XenobladeX-Installer.exe", BUNDLE_ROOT / "installer" / "XenobladeX-Installer.exe"):
                if cand_exe.is_file():
                    try:
                        shutil.copy2(cand_exe, target_exe)
                    except OSError:
                        target_exe = cand_exe
                    break
        if not target_exe.is_file():
            target_exe = PORT_ROOT / "run" / "jugar.bat"

        lnk_name = "Xenoblade Chronicles X Definitive Edition.lnk"
        tgt_s = str(target_exe).replace("'", "''")
        wd_s = str(PORT_ROOT).replace("'", "''")
        ico_s = str(icon_dst if icon_dst.is_file() else target_exe).replace("'", "''")
        desc_s = "Xenoblade Chronicles X Definitive Edition".replace("'", "''")
        ps = (
            "$ws = New-Object -ComObject WScript.Shell; "
            "$desk = [Environment]::GetFolderPath('Desktop'); "
            "$prog = [Environment]::GetFolderPath('Programs'); "
            "$paths = @(); "
            "foreach ($dir in @($desk, $prog)) { "
            "  if ($dir -and (Test-Path $dir)) { "
            f"    $lnk = Join-Path $dir '{lnk_name}'; "
            "    $s = $ws.CreateShortcut($lnk); "
            f"    $s.TargetPath = '{tgt_s}'; "
            f"    $s.WorkingDirectory = '{wd_s}'; "
            f"    $s.IconLocation = '{ico_s},0'; "
            f"    $s.Description = '{desc_s}'; "
            "    $s.Save(); "
            "    $paths += $lnk; "
            "  } "
            "}; "
            "Write-Output ($paths -join '|')"
        )
        res = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            creationflags=_WIN_NO_WINDOW,
        )
        created = [p.strip() for p in res.stdout.strip().split("|") if p.strip()]
        if res.returncode != 0 or not created:
            return {"ok": False, "error": res.stderr.strip() or "Failed to create Windows shortcuts"}
        return {
            "ok": True,
            "path": created[0],
            "start_menu_path": created[1] if len(created) > 1 else "",
            "paths": created,
        }

    apps_dir = Path.home() / ".local" / "share" / "applications"
    apps_dir.mkdir(parents=True, exist_ok=True)
    icon_path = PORT_ROOT / "run" / "assets" / "menu_logo.png"
    if not icon_path.exists():
        icon_path.parent.mkdir(parents=True, exist_ok=True)
        src_ico = UI_DIR / "assets" / "menu_logo.png"
        if src_ico.exists():
            shutil.copy2(src_ico, icon_path)
    appimage = os.environ.get("APPIMAGE", "")
    jugar_sh = PORT_ROOT / "run" / "jugar.sh"
    inst_bin = PORT_ROOT / "installer" / "xcx-installer"
    if appimage and os.path.exists(appimage):
        exec_cmd = f'env XCX_INSTALL_DIR="{PORT_ROOT}" "{appimage}"'
    elif inst_bin.exists():
        exec_cmd = f'"{inst_bin}"'
    else:
        exec_cmd = f'bash "{jugar_sh}"'
    desktop_entry = (
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=Xenoblade Chronicles X: Definitive Edition\n"
        "Comment=Xenoblade Chronicles X: Definitive Edition\n"
        f"Exec={exec_cmd}\n"
        f"Path={PORT_ROOT}\n"
        f"Icon={install_shortcut_icon(icon_path)}\n"
        "Terminal=false\n"
        "Categories=Game;\n"
    )
    target = apps_dir / "xcx-switch2.desktop"
    target.write_text(desktop_entry, encoding="utf-8")
    os.chmod(target, 0o755)
    return {"ok": True, "path": str(target)}

class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(UI_DIR), **kwargs)

    def log_message(self, fmt, *args):
        pass  # keep terminal clean

    def _send_json(self, obj, code=200):
        raw = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def _read_json(self):
        n = int(self.headers.get("Content-Length", "0") or 0)
        if n <= 0:
            return {}
        return json.loads(self.rfile.read(n).decode("utf-8"))

    def do_GET(self):
        global _LAST_ACTIVITY, _CLIENT_SEEN
        _LAST_ACTIVITY = time.time()
        _CLIENT_SEEN = True
        p = urlparse(self.path).path
        if p == "/api/status":
            return self._send_json({
                "system": detect_system(),
                "port": port_status(),
                "job": JOB.snapshot(),
                "settings": get_quick_settings(),
                "updater": UPDATER.snapshot(),
            })
        if p == "/api/settings":
            return self._send_json(get_quick_settings())
        if p == "/api/mods":
            res = MGR.list_mods(PORT_ROOT)
            res["bundled"] = bundled_mods_status()
            return self._send_json(res)
        if p == "/api/saves":
            return self._send_json(MGR.list_saves(PORT_ROOT, IS_XC2))
        if p == "/api/saves/xc2/read":
            return self._send_json(MGR.xc2_read_save(PORT_ROOT))
        return super().do_GET()

    def do_POST(self):
        global _LAST_ACTIVITY, _CLIENT_SEEN, _SHUTDOWN_REQUESTED
        _LAST_ACTIVITY = time.time()
        _CLIENT_SEEN = True
        p = urlparse(self.path).path
        if p == "/api/shutdown":
            _SHUTDOWN_REQUESTED = True
            self._send_json({"ok": True})
            if _SERVER_REF is not None:
                threading.Timer(0.15, _SERVER_REF.shutdown).start()
            return
        body = self._read_json()
        if p == "/api/pick":
            return self._send_json(pick_path(body.get("mode", "nup"), body.get("initial", "")))
        if p == "/api/fs/list":
            return self._send_json(list_fs_entries(body.get("path", ""), body.get("mode", "install_dir"), bool(body.get("show_hidden", False))))
        if p == "/api/install":
            JOB.perf_profile = str(body.get("perf_profile", "auto") or "auto").strip().lower()
            ok, msg = JOB.start(
                body.get("source", ""),
                body.get("mode", "nup"),
                bool(body.get("force", False)),
                body.get("dest", ""),
                body.get("game_language", "auto"),
                body.get("upscaler", "auto"),
                body.get("extra_mods") or [],
            )
            return self._send_json({"ok": ok, "message": msg})
        if p == "/api/cancel":
            JOB.cancel()
            return self._send_json({"ok": True})
        if p == "/api/settings":
            return self._send_json({"ok": True, "settings": save_quick_settings(body)})
        if p == "/api/regen_shaders":
            res = regenerate_shaders()
            return self._send_json(res, 200 if res.get("ok") else 409)
        if p == "/api/launch":
            if _SHADER_LOCK.locked():
                return self._send_json({"ok": False, "error": "regenerating_shaders"}, 409)
            if os.name == "nt":
                boot_exe = PORT_ROOT / "build" / "boot-win" / "xcx_boot.exe"
                if not boot_exe.is_file():
                    return self._send_json({"ok": False, "error": "xcx_boot.exe not found. Please install the port first."}, 404)
                bat = PORT_ROOT / "run" / "jugar.bat"
                if not bat.is_file():
                    return self._send_json({"ok": False, "error": "run/jugar.bat not found"}, 404)
                ok_rt, rt_msg = refresh_runtime_libs()
                if not ok_rt:
                    return self._send_json({"ok": False, "error": rt_msg}, 500)
                flags = getattr(subprocess, "CREATE_NEW_CONSOLE", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
                subprocess.Popen(["cmd", "/c", str(bat)], cwd=str(PORT_ROOT / "run"), creationflags=flags)
                return self._send_json({"ok": True})
            jugar = PORT_ROOT / "run" / "jugar.sh"
            if not jugar.exists():
                return self._send_json({"ok": False, "error": "run/jugar.sh not found"}, 404)
            ok_rt, rt_msg = refresh_runtime_libs()
            if not ok_rt:
                return self._send_json({"ok": False, "error": rt_msg}, 500)
            subprocess.Popen(["bash", str(jugar)], cwd=str(PORT_ROOT / "run"), start_new_session=True)
            return self._send_json({"ok": True})
        if p == "/api/shortcut":
            return self._send_json(create_desktop_shortcut())
        if p == "/api/open_folder":
            sub = body.get("sub", "")
            target = (PORT_ROOT / sub) if sub else PORT_ROOT
            target.mkdir(parents=True, exist_ok=True)
            if os.name == "nt":
                os.startfile(str(target))
                return self._send_json({"ok": True, "path": str(target)})
            env = dict(os.environ)
            appdir_str = env.get("APPDIR", "")
            for k in ("APPIMAGE", "APPDIR", "ARGV0", "OWD"):
                env.pop(k, None)
            if appdir_str and env.get("LD_LIBRARY_PATH"):
                parts = [x for x in env["LD_LIBRARY_PATH"].split(":") if x and not x.startswith(appdir_str)]
                if parts:
                    env["LD_LIBRARY_PATH"] = ":".join(parts)
                else:
                    env.pop("LD_LIBRARY_PATH", None)
            desktop = env.get("XDG_CURRENT_DESKTOP", "").upper()
            cmds = []
            if "KDE" in desktop and shutil.which("dolphin"):
                cmds.append(["dolphin", "--new-window", str(target)])
            cmds.extend([
                ["gio", "open", str(target)],
                ["xdg-open", str(target)],
                ["kioclient", "exec", str(target)],
                ["dolphin", "--new-window", str(target)],
                ["nautilus", str(target)],
                ["thunar", str(target)],
            ])
            for cmd in cmds:
                if shutil.which(cmd[0]):
                    try:
                        subprocess.Popen(
                            cmd,
                            env=env,
                            stdin=subprocess.DEVNULL,
                            stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL,
                            start_new_session=True,
                            close_fds=True,
                        )
                        return self._send_json({"ok": True, "path": str(target), "launcher": cmd[0]})
                    except OSError:
                        continue
            return self._send_json({"ok": False, "error": f"No file manager found to open {target}"}, 500)
        if p == "/api/mods/toggle":
            name = body.get("name", "")
            enabled = bool(body.get("enabled", True))
            res = MGR.toggle_mod(PORT_ROOT, name, enabled, update_ini_keys)
            if enabled:
                for other in BUNDLED_MODS.get(name, {}).get("conflicts", []):
                    MGR.toggle_mod(PORT_ROOT, other, False, update_ini_keys)
                res = MGR.list_mods(PORT_ROOT)
                res["bundled"] = bundled_mods_status()
            return self._send_json(res)
        if p == "/api/mods/bundled":
            r = install_bundled_mod(str(body.get("name", "")))
            res = MGR.list_mods(PORT_ROOT)
            res["bundled"] = bundled_mods_status()
            res.update({"ok": r.get("ok", False), "message": r.get("message", ""), "error": r.get("error", "")})
            return self._send_json(res)
        if p == "/api/mods/import":
            return self._send_json(MGR.import_mod(PORT_ROOT, body.get("path", ""), update_ini_keys))
        if p == "/api/mods/delete":
            return self._send_json(MGR.delete_mod(PORT_ROOT, body.get("name", ""), update_ini_keys))
        if p == "/api/saves/backup":
            return self._send_json(MGR.create_save_backup(PORT_ROOT, body.get("label", "")))
        if p == "/api/saves/restore":
            return self._send_json(MGR.restore_save_backup(PORT_ROOT, body.get("name", "")))
        if p == "/api/saves/delete":
            return self._send_json(MGR.delete_save_backup(PORT_ROOT, body.get("name", "")))
        if p == "/api/saves/import":
            return self._send_json(MGR.import_save(PORT_ROOT, body.get("path", "")))
        if p == "/api/saves/xc2/write":
            return self._send_json(MGR.xc2_write_save(PORT_ROOT, body))
        if p == "/api/update/check":
            UPDATER.check_async()
            return self._send_json({"ok": True, "updater": UPDATER.snapshot()})
        if p == "/api/update/apply":
            ok, msg = UPDATER.apply_async()
            return self._send_json({"ok": ok, "message": msg, "updater": UPDATER.snapshot()})
        return self._send_json({"ok": False, "error": "Unknown endpoint"}, 404)


class ThreadingHTTPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def main():
    global _SERVER_REF, _LAST_ACTIVITY
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=0)
    ap.add_argument("--auto-exit", action="store_true", help="Exit automatically after browser disconnects")
    args = ap.parse_args()
    srv = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    _SERVER_REF = srv
    _LAST_ACTIVITY = time.time()
    port = srv.server_address[1]
    UPDATER.check_async()

    if args.auto_exit:
        def _watchdog():
            while not _SHUTDOWN_REQUESTED:
                time.sleep(2.0)
                idle = time.time() - _LAST_ACTIVITY
                # Keep alive while an install/update job is actively running or picker is open
                if JOB.running or UPDATER.downloading:
                    continue
                if (_CLIENT_SEEN and idle > 180.0) or (not _CLIENT_SEEN and idle > 60.0):
                    srv.shutdown()
                    break
        threading.Thread(target=_watchdog, daemon=True).start()

    print(f"XCX_INSTALLER_READY http://127.0.0.1:{port}", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()
