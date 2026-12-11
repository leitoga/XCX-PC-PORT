#!/usr/bin/env python3
"""Downloads and caches official NVIDIA-signed Streamline v2.14.16 + DLSS 4 DLLs on Windows
using HTTP Range requests (downloads only ~55 MB of production x64 DLLs instead of the 263 MB SDK).
DLLs are cached in %LOCALAPPDATA%\\nxrt\\streamline\\ and shared across all Xenoblade ports.
"""
import os
import shutil
import struct
import sys
import urllib.request
import zlib
from pathlib import Path

STREAMLINE_URL = (
    "https://github.com/NVIDIA-RTX/Streamline/releases/download/v2.14.16/streamline-sdk-v2.14.16.zip"
)
WANT_DLLS = {
    "bin/x64/sl.interposer.dll": "sl.interposer.dll",
    "bin/x64/sl.common.dll": "sl.common.dll",
    "bin/x64/sl.dlss.dll": "sl.dlss.dll",
    "bin/x64/nvngx_dlss.dll": "nvngx_dlss.dll",
    "bin/x64/sl.dlss_g.dll": "sl.dlss_g.dll",
    "bin/x64/nvngx_dlssg.dll": "nvngx_dlssg.dll",
    "bin/x64/sl.reflex.dll": "sl.reflex.dll",
    "bin/x64/sl.pcl.dll": "sl.pcl.dll",
    "bin/x64/NvLowLatencyVk.dll": "NvLowLatencyVk.dll",
}
REQUIRED_DLLS = ("sl.interposer.dll", "sl.common.dll", "sl.dlss.dll", "nvngx_dlss.dll")


def cache_dir() -> Path:
    la = os.environ.get("LOCALAPPDATA", "")
    base = (Path(la) / "nxrt" / "streamline") if la else (Path.home() / ".nxrt" / "streamline")
    return base


def has_streamline(d: Path) -> bool:
    return all((d / n).is_file() and (d / n).stat().st_size > 16384 for n in REQUIRED_DLLS)


def _http_range(url: str, start: int, end: int, timeout: int = 120) -> bytes:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "nxrt-win-installer", "Range": f"bytes={start}-{end}"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def download_streamline_to_cache(log=print) -> bool:
    cdir = cache_dir()
    if has_streamline(cdir):
        return True
    cdir.mkdir(parents=True, exist_ok=True)

    log("Downloading official NVIDIA Streamline v2.14.16 + DLSS 4 DLLs (one-time shared cache)...")
    head_req = urllib.request.Request(STREAMLINE_URL, method="HEAD", headers={"User-Agent": "nxrt-win-installer"})
    with urllib.request.urlopen(head_req, timeout=30) as resp:
        total_sz = int(resp.headers.get("Content-Length", "0") or 0)
        final_url = resp.geturl()
    if total_sz < 1_000_000:
        raise RuntimeError("Unexpected Content-Length for Streamline SDK")

    # Read EOCD + Central Directory via HTTP Range
    tail_len = min(65536, total_sz)
    tail = _http_range(final_url, total_sz - tail_len, total_sz - 1, timeout=30)
    eocd = tail.rfind(b"PK\x05\x06")
    if eocd < 0:
        raise RuntimeError("ZIP EOCD not found in Streamline SDK")
    cd_sz, cd_off = struct.unpack_from("<II", tail, eocd + 12)
    cd = _http_range(final_url, cd_off, cd_off + cd_sz - 1, timeout=30)

    pos = 0
    entries = []
    while pos < len(cd) and cd[pos:pos + 4] == b"PK\x01\x02":
        comp_method, _, _, crc32, comp_sz, uncomp_sz, nlen, elen, clen = struct.unpack_from(
            "<HHHHIIIHH", cd, pos + 10
        )
        # Re-read properly with exact ZIP CD offsets
        comp_method = struct.unpack_from("<H", cd, pos + 10)[0]
        crc32, comp_sz, uncomp_sz = struct.unpack_from("<III", cd, pos + 16)
        nlen, elen, clen = struct.unpack_from("<HHH", cd, pos + 28)
        lh_off = struct.unpack_from("<I", cd, pos + 42)[0]
        name = cd[pos + 46:pos + 46 + nlen].decode("utf-8", "ignore")
        pos += 46 + nlen + elen + clen
        if name in WANT_DLLS:
            entries.append((name, WANT_DLLS[name], comp_method, crc32, comp_sz, uncomp_sz, lh_off))

    if not entries:
        raise RuntimeError("Streamline DLL entries not found in ZIP central directory")

    for idx, (src_name, dst_name, method, expected_crc, comp_sz, uncomp_sz, lh_off) in enumerate(entries, 1):
        dst_path = cdir / dst_name
        if dst_path.is_file() and dst_path.stat().st_size == uncomp_sz:
            continue
        # Fetch local header + compressed payload in a single range request
        lh = _http_range(final_url, lh_off, lh_off + 30 - 1, timeout=30)
        if lh[:4] != b"PK\x03\x04":
            raise RuntimeError(f"Bad local header for {src_name}")
        ln, le = struct.unpack_from("<HH", lh, 26)
        data_start = lh_off + 30 + ln + le
        log(f"  [{idx}/{len(entries)}] {dst_name} ({comp_sz / 1048576:.1f} MB)...")
        raw = _http_range(final_url, data_start, data_start + comp_sz - 1, timeout=120)
        if method == 0:
            out = raw
        elif method == 8:
            out = zlib.decompress(raw, -zlib.MAX_WBITS)
        else:
            raise RuntimeError(f"Unsupported ZIP compression method {method} for {src_name}")
        if (zlib.crc32(out) & 0xFFFFFFFF) != expected_crc or len(out) != uncomp_sz:
            raise RuntimeError(f"CRC/size mismatch for {dst_name}")
        tmp = dst_path.with_suffix(".dll.part")
        tmp.write_bytes(out)
        os.replace(tmp, dst_path)

    return has_streamline(cdir)


def ensure_streamline_for_port(port_root: Path, log=print) -> bool:
    dst_dir = Path(port_root) / "build" / "boot-win" / "upscalers" / "streamline"
    if has_streamline(dst_dir):
        return True
    try:
        if not download_streamline_to_cache(log=log):
            return False
        dst_dir.mkdir(parents=True, exist_ok=True)
        cdir = cache_dir()
        copied = 0
        for dst_name in WANT_DLLS.values():
            s = cdir / dst_name
            if s.is_file():
                shutil.copy2(s, dst_dir / dst_name)
                copied += 1
        log(f"NVIDIA Streamline + DLSS 4 ready ({copied} signed DLLs in {dst_dir}).")
        return has_streamline(dst_dir)
    except Exception as e:
        log(f"DLSS Streamline download skipped ({e}); built-in Native Vulkan FSR 3.1 remains available.")
        return False


if __name__ == "__main__":
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[2]
    ok = ensure_streamline_for_port(root)
    sys.exit(0 if ok else 1)
