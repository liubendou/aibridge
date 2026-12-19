#!/usr/bin/env python3
"""
aib_perf.py - Quantitative Android Performance Probe & Pixel-Level UI Visual Diff (AIBridge v3.3)
Zero-dependency Python tooling for AI coding agents to verify smooth 60/120Hz animations and catch
visual UI regressions automatically:
  1. aib_perf_probe (`perf`):
     - Measures real cold/warm launch time (`am start -W` -> TotalTime / WaitTime ms)
     - Parses `dumpsys gfxinfo <pkg>` into Total Frames, Janky Frames, Jank %, P50/P90/P95/P99 frame ms,
       and grades animation smoothness (`A+` <= 2% jank, `A` <= 5%, `B` <= 12%, `C` > 12%)
     - Reports live PSS memory (`dumpsys meminfo <pkg>`)
  2. aib_ui_diff (`diff`):
     - Pure-Python binary PPM (P6) and PNG (via stdlib zlib + struct!) reader
     - Computes exact pixel diff ratio, MAE (0-255), block-level SSIM (0.0-1.0), bounding box of changed UI region,
       and optionally renders a side-by-side / magenta-highlighted diff PPM image for visual inspection!

Usage:
  python3 scripts/aib_perf.py perf --package com.indie.myapp --reset-stats --json --yes
  python3 scripts/aib_perf.py diff --before /tmp/a.ppm --after /tmp/b.ppm --out-diff /tmp/diff.ppm --json --yes
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import zlib
from pathlib import Path

try:
    from aibridge._common import (
        adb_base,
        validate_activity,
        validate_package_name,
        validate_serial,
    )
except ImportError:
    _ROOT = str(Path(__file__).resolve().parent.parent)
    if _ROOT not in sys.path:
        sys.path.insert(0, _ROOT)
    from aibridge._common import (
        adb_base,
        validate_activity,
        validate_package_name,
        validate_serial,
    )

MAX_IMAGE_PIXELS = 64_000_000


def parse_gfxinfo(text: str) -> dict:
    """Parse Android `dumpsys gfxinfo <pkg>` output into structured frame-timing & jank metrics."""
    res: dict = {
        "total_frames": 0,
        "janky_frames": 0,
        "jank_percent": 0.0,
        "p50_ms": 0.0,
        "p90_ms": 0.0,
        "p95_ms": 0.0,
        "p99_ms": 0.0,
        "missed_vsync": 0,
        "slow_ui_thread": 0,
        "slow_bitmap_uploads": 0,
        "smoothness_grade": "N/A",
    }
    m_tot = re.search(r"Total frames rendered:\s*(\d+)", text)
    if m_tot:
        res["total_frames"] = int(m_tot.group(1))
    m_jank = re.search(r"Janky frames:\s*(\d+)\s*\(([\d.]+)%\)", text)
    if m_jank:
        res["janky_frames"] = int(m_jank.group(1))
        res["jank_percent"] = float(m_jank.group(2))
    elif res["total_frames"] > 0:
        res["jank_percent"] = round(res["janky_frames"] * 100.0 / res["total_frames"], 2)

    for pct, key in ((50, "p50_ms"), (90, "p90_ms"), (95, "p95_ms"), (99, "p99_ms")):
        mp = re.search(rf"{pct}th percentile:\s*([\d.]+)ms", text)
        if mp:
            res[key] = float(mp.group(1))

    for pat, key in (
        (r"Number Missed Vsync:\s*(\d+)", "missed_vsync"),
        (r"Number Slow UI thread:\s*(\d+)", "slow_ui_thread"),
        (r"Number Slow bitmap uploads:\s*(\d+)", "slow_bitmap_uploads"),
    ):
        mm = re.search(pat, text)
        if mm:
            res[key] = int(mm.group(1))

    if res["total_frames"] > 0:
        jp = res["jank_percent"]
        p95 = res["p95_ms"]
        if jp <= 2.0 and (p95 == 0.0 or p95 <= 16.67):
            res["smoothness_grade"] = "A+"
        elif jp <= 5.0 and (p95 == 0.0 or p95 <= 20.0):
            res["smoothness_grade"] = "A"
        elif jp <= 12.0:
            res["smoothness_grade"] = "B"
        else:
            res["smoothness_grade"] = "C"
    return res


def parse_meminfo(text: str) -> dict:
    m_pss = re.search(r"TOTAL PSS:\s*(\d+)", text)
    if not m_pss:
        m_pss = re.search(r"TOTAL\s+(\d+)\s+\d+", text)
    pss_kb = int(m_pss.group(1)) if m_pss else 0
    return {"total_pss_kb": pss_kb, "total_pss_mb": round(pss_kb / 1024.0, 2)}


def run_perf_probe(
    package_name: str,
    activity: str = "",
    serial: str = "",
    measure_cold_start: bool = False,
    reset_stats: bool = False,
) -> dict:
    package_name = validate_package_name(package_name)
    activity = validate_activity(activity)
    serial = validate_serial(serial)
    try:
        adb = adb_base(serial)
    except FileNotFoundError as e:
        return {"ok": False, "error": str(e)}

    if reset_stats:
        subprocess.run(adb + ["shell", "dumpsys", "gfxinfo", package_name, "reset"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=15)

    launch_ms = None
    if measure_cold_start:
        subprocess.run(adb + ["shell", "am", "force-stop", package_name], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=15)
        comp = (activity if "/" in activity else f"{package_name}/{activity}") if activity else ""
        if not comp:
            res_cmd = subprocess.run(adb + ["shell", "cmd", "package", "resolve-activity", "--brief", package_name], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=15)
            lines = [ln.strip() for ln in res_cmd.stdout.splitlines() if "/" in ln]
            comp = lines[-1] if lines else ""
        if comp:
            p = subprocess.run(adb + ["shell", "am", "start", "-W", "-S", "-n", comp], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=30)
            m_tot = re.search(r"TotalTime:\s*(\d+)", p.stdout)
            m_wait = re.search(r"WaitTime:\s*(\d+)", p.stdout)
            launch_ms = {
                "component": comp,
                "total_time_ms": int(m_tot.group(1)) if m_tot else 0,
                "wait_time_ms": int(m_wait.group(1)) if m_wait else 0,
            }

    gfx_proc = subprocess.run(adb + ["shell", "dumpsys", "gfxinfo", package_name], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=20)
    if gfx_proc.returncode != 0 or any(m in gfx_proc.stdout for m in ("error: no devices", "error: device", "Can't find service")):
        return {"ok": False, "package_name": package_name, "error": gfx_proc.stdout.strip()[-400:] or f"adb exited {gfx_proc.returncode}"}
    if "No process found" in gfx_proc.stdout:
        return {"ok": False, "package_name": package_name, "error": f"No running process found for {package_name}; launch the app first or pass measure_cold_start=True."}

    mem_proc = subprocess.run(adb + ["shell", "dumpsys", "meminfo", package_name], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=20)

    gfx = parse_gfxinfo(gfx_proc.stdout)
    mem = parse_meminfo(mem_proc.stdout)
    pass_budget: bool | None = None
    if gfx["total_frames"] > 0:
        pass_budget = gfx["jank_percent"] <= 5.0 and (gfx["p95_ms"] == 0.0 or gfx["p95_ms"] <= 16.67)

    return {
        "ok": True,
        "package_name": package_name,
        "cold_start": launch_ms,
        "gfxinfo": gfx,
        "memory": mem,
        "pass_60fps_budget": pass_budget,
    }


def _read_ppm(path: Path) -> tuple[int, int, bytes]:
    data = path.read_bytes()
    if not data.startswith(b"P6"):
        raise ValueError(f"{path}: expected binary P6 PPM")
    idx = 2
    tokens = []
    n = len(data)
    while len(tokens) < 3 and idx < n:
        while idx < n and data[idx] in b" \t\r\n":
            idx += 1
        if idx < n and data[idx] == ord("#"):
            while idx < n and data[idx] != ord("\n"):
                idx += 1
            continue
        start = idx
        while idx < n and data[idx] not in b" \t\r\n":
            idx += 1
        tokens.append(int(data[start:idx]))
    idx += 1  # single whitespace byte after maxval
    w, h, _maxv = tokens
    rgb = data[idx : idx + w * h * 3]
    if len(rgb) < w * h * 3:
        raise ValueError(f"{path}: truncated PPM payload")
    return w, h, rgb


def _paeth(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    return b if pb <= pc else c


def _read_png_rgb(path: Path) -> tuple[int, int, bytes]:
    raw = path.read_bytes()
    if raw[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"{path}: invalid PNG signature")
    pos = 8
    w = h = bit_depth = color_type = interlace = 0
    idat = bytearray()
    while pos + 12 <= len(raw):
        clen, ctype = struct.unpack(">I4s", raw[pos : pos + 8])
        if pos + 12 + clen > len(raw):
            raise ValueError(f"{path}: truncated PNG chunk {ctype!r}")
        cdata = raw[pos + 8 : pos + 8 + clen]
        pos += 12 + clen
        if ctype == b"IHDR" and len(cdata) >= 13:
            w, h, bit_depth, color_type, _comp, _filt, interlace = struct.unpack(">IIBBBBB", cdata[:13])
        elif ctype == b"IDAT":
            idat.extend(cdata)
        elif ctype == b"IEND":
            break
    if w <= 0 or h <= 0 or w * h > MAX_IMAGE_PIXELS:
        raise ValueError(f"{path}: invalid PNG dimensions {w}x{h}")
    if interlace != 0:
        raise ValueError(f"{path}: interlaced (Adam7) PNGs are not supported by the pure-Python decoder")
    if bit_depth != 8 or color_type not in (2, 6):
        raise ValueError(f"{path}: unsupported PNG format (bit_depth={bit_depth}, color_type={color_type}; need 8-bit RGB/RGBA)")
    bpp = 3 if color_type == 2 else 4
    stride = w * bpp
    expected_len = h * (stride + 1)
    decomp_obj = zlib.decompressobj()
    decomp = decomp_obj.decompress(bytes(idat), expected_len + 1)
    if len(decomp) < expected_len:
        raise ValueError(f"{path}: truncated PNG IDAT payload ({len(decomp)} < {expected_len})")
    prev = bytearray(stride)
    rgb = bytearray(w * h * 3)
    src = 0
    dst = 0
    for _ in range(h):
        ftype = decomp[src]
        src += 1
        row = bytearray(decomp[src : src + stride])
        src += stride
        if ftype == 1:
            for i in range(bpp, stride):
                row[i] = (row[i] + row[i - bpp]) & 0xFF
        elif ftype == 2:
            for i in range(stride):
                row[i] = (row[i] + prev[i]) & 0xFF
        elif ftype == 3:
            for i in range(stride):
                a = row[i - bpp] if i >= bpp else 0
                row[i] = (row[i] + ((a + prev[i]) >> 1)) & 0xFF
        elif ftype == 4:
            for i in range(stride):
                a = row[i - bpp] if i >= bpp else 0
                b = prev[i]
                c = prev[i - bpp] if i >= bpp else 0
                row[i] = (row[i] + _paeth(a, b, c)) & 0xFF
        prev = row
        if bpp == 3:
            rgb[dst : dst + w * 3] = row
            dst += w * 3
        else:
            for x in range(w):
                si = x * 4
                rgb[dst] = row[si]
                rgb[dst + 1] = row[si + 1]
                rgb[dst + 2] = row[si + 2]
                dst += 3
    return w, h, bytes(rgb)


def _load_rgb(path: Path) -> tuple[int, int, bytes]:
    with open(path, "rb") as f:
        hdr = f.read(8)
    if hdr.startswith(b"P6"):
        return _read_ppm(path)
    if hdr == b"\x89PNG\r\n\x1a\n":
        return _read_png_rgb(path)
    raise ValueError(f"Unsupported image format for {path} (supported: binary P6 .ppm and 8-bit RGB/RGBA .png)")


def compute_ui_diff(
    before_path: Path,
    after_path: Path,
    threshold: int = 12,
    out_diff_ppm: Path | None = None,
) -> dict:
    w1, h1, rgb1 = _load_rgb(before_path)
    w2, h2, rgb2 = _load_rgb(after_path)
    if (w1, h1) != (w2, h2):
        return {
            "ok": False,
            "error": f"Resolution mismatch: before={w1}x{h1} vs after={w2}x{h2}",
            "before_size": [w1, h1],
            "after_size": [w2, h2],
        }

    total_px = w1 * h1
    changed_px = 0
    abs_err_sum = 0
    min_x, min_y, max_x, max_y = w1, h1, -1, -1
    diff_img = bytearray(len(rgb2)) if out_diff_ppm else None

    # Mean block-SSIM over an 8x8 tile grid (tracks per-tile first/second moments & covariance)
    gw, gh = min(8, w1), min(8, h1)
    nb = gw * gh
    sum1 = [0.0] * nb
    sum2 = [0.0] * nb
    sq1 = [0.0] * nb
    sq2 = [0.0] * nb
    cross = [0.0] * nb
    counts = [0] * nb

    step = 1 if total_px <= 400_000 else 2
    sampled_px = 0
    for y in range(0, h1, step):
        by = (y * gh) // h1
        row_off = y * w1 * 3
        for x in range(0, w1, step):
            i = row_off + x * 3
            r1, g1, b1 = rgb1[i], rgb1[i + 1], rgb1[i + 2]
            r2, g2, b2 = rgb2[i], rgb2[i + 1], rgb2[i + 2]
            dr = abs(r1 - r2)
            dg = abs(g1 - g2)
            db = abs(b1 - b2)
            d = dr if (dr >= dg and dr >= db) else (dg if dg >= db else db)
            abs_err_sum += dr + dg + db
            sampled_px += 1

            bi = by * gw + (x * gw) // w1
            y1 = 0.299 * r1 + 0.587 * g1 + 0.114 * b1
            y2 = 0.299 * r2 + 0.587 * g2 + 0.114 * b2
            sum1[bi] += y1
            sum2[bi] += y2
            sq1[bi] += y1 * y1
            sq2[bi] += y2 * y2
            cross[bi] += y1 * y2
            counts[bi] += 1

            if d > threshold:
                changed_px += 1
                if x < min_x:
                    min_x = x
                if y < min_y:
                    min_y = y
                if x > max_x:
                    max_x = x
                if y > max_y:
                    max_y = y

    if diff_img is not None:
        for i in range(0, len(rgb2), 3):
            d = max(abs(rgb1[i] - rgb2[i]), abs(rgb1[i + 1] - rgb2[i + 1]), abs(rgb1[i + 2] - rgb2[i + 2]))
            if d > threshold:
                diff_img[i] = 255
                diff_img[i + 1] = 36
                diff_img[i + 2] = 132
            else:
                diff_img[i] = rgb2[i] >> 1
                diff_img[i + 1] = rgb2[i + 1] >> 1
                diff_img[i + 2] = rgb2[i + 2] >> 1
        out_diff_ppm.parent.mkdir(parents=True, exist_ok=True)
        out_diff_ppm.write_bytes(f"P6\n{w1} {h1}\n255\n".encode("ascii") + bytes(diff_img))

    # Mean local SSIM across populated tiles
    c1, c2 = (0.01 * 255) ** 2, (0.03 * 255) ** 2
    ssim_sum = 0.0
    valid_tiles = 0
    for k in range(nb):
        cnt = counts[k]
        if cnt == 0:
            continue
        mu1 = sum1[k] / cnt
        mu2 = sum2[k] / cnt
        var1 = max(0.0, sq1[k] / cnt - mu1 * mu1)
        var2 = max(0.0, sq2[k] / cnt - mu2 * mu2)
        cov = cross[k] / cnt - mu1 * mu2
        ssim_sum += ((2 * mu1 * mu2 + c1) * (2 * cov + c2)) / ((mu1 * mu1 + mu2 * mu2 + c1) * (var1 + var2 + c2))
        valid_tiles += 1
    ssim = ssim_sum / max(valid_tiles, 1)

    changed_ratio = round(changed_px * 100.0 / max(sampled_px, 1), 3)
    mae = round(abs_err_sum / max(sampled_px * 3, 1), 3)

    return {
        "ok": True,
        "resolution": [w1, h1],
        "sampled_step": step,
        "exact_pixel_check": step == 1,
        "identical": (changed_px == 0 and abs_err_sum == 0),
        "within_threshold": changed_px == 0,
        "changed_pixel_percent": changed_ratio,
        "mean_abs_error": mae,
        "ssim": round(max(0.0, min(1.0, ssim)), 5),
        "changed_bbox": [min_x, min_y, max_x, max_y] if changed_px > 0 else None,
        "diff_image_path": str(out_diff_ppm) if out_diff_ppm else "",
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="AIBridge Android Performance Probe & Pixel-Level UI Visual Diff")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_perf = sub.add_parser("perf", help="Measure cold-start time, gfxinfo frame jank %, P95/P99 ms & PSS memory")
    p_perf.add_argument("--package", required=True, dest="package_name")
    p_perf.add_argument("--activity", default="")
    p_perf.add_argument("--serial", default="")
    p_perf.add_argument("--cold-start", action="store_true")
    p_perf.add_argument("--reset-stats", action="store_true")
    p_perf.add_argument("--json", action="store_true")
    p_perf.add_argument("-y", "--yes", "--non-interactive", action="store_true")

    p_diff = sub.add_parser("diff", help="Compute SSIM, changed % & bounding box between two PPM/PNG screenshots")
    p_diff.add_argument("--before", required=True)
    p_diff.add_argument("--after", required=True)
    p_diff.add_argument("--threshold", type=int, default=12)
    p_diff.add_argument("--out-diff", default="")
    p_diff.add_argument("--json", action="store_true")
    p_diff.add_argument("-y", "--yes", "--non-interactive", action="store_true")

    args = ap.parse_args()
    if args.cmd == "perf":
        res = run_perf_probe(
            package_name=args.package_name,
            activity=args.activity,
            serial=args.serial,
            measure_cold_start=args.cold_start,
            reset_stats=args.reset_stats,
        )
    else:
        out_diff = Path(args.out_diff).expanduser().resolve() if args.out_diff else None
        res = compute_ui_diff(
            before_path=Path(args.before).expanduser().resolve(),
            after_path=Path(args.after).expanduser().resolve(),
            threshold=args.threshold,
            out_diff_ppm=out_diff,
        )

    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0 if res.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
