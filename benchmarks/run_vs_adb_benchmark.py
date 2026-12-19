#!/usr/bin/env python3
"""
Reproducible side-by-side benchmark: Standard ADB vs. AIBridge (Tier 1 Kernel / Tier 2-3 Universal).
Supports --backend, --serial, --json, and --yes / --non-interactive for AI coding agents.
"""
import argparse
import contextlib
import json
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
from aibridge import AIBridgeClient
from aibridge._common import adb_base


def _adb_cmd(serial: str, *args: str) -> list[str]:
    return adb_base(serial) + list(args)


def detect_device_label(serial: str) -> str:
    try:
        model = subprocess.check_output(_adb_cmd(serial, "shell", "getprop", "ro.product.model"), text=True, stderr=subprocess.DEVNULL, timeout=3).strip()
        rel = subprocess.check_output(_adb_cmd(serial, "shell", "getprop", "ro.build.version.release"), text=True, stderr=subprocess.DEVNULL, timeout=3).strip()
        if model:
            return f"{model} (Android {rel or '?'})"
    except Exception:
        pass
    return "Connected Android Device"


def bench_adb(serial: str) -> dict:
    t0 = time.perf_counter()
    for _ in range(5):
        subprocess.run(_adb_cmd(serial, "shell", "true"), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    adb_rtt_ms = ((time.perf_counter() - t0) / 5.0) * 1000.0

    t0 = time.perf_counter()
    for _ in range(3):
        subprocess.run(_adb_cmd(serial, "shell", "input", "tap", "10", "10"), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    adb_tap_ms = ((time.perf_counter() - t0) / 3.0) * 1000.0

    t0 = time.perf_counter()
    subprocess.run(_adb_cmd(serial, "exec-out", "screencap", "-p"), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    adb_frame_ms = (time.perf_counter() - t0) * 1000.0
    return {"rtt_ms": round(adb_rtt_ms, 2), "tap_ms": round(adb_tap_ms, 2), "frame_ms": round(adb_frame_ms, 2)}


def bench_aibridge(backend: str, serial: str, wireless: str = "") -> tuple[str, dict]:
    cli = AIBridgeClient(backend=backend, serial=serial, wireless=wireless)
    try:
        active_backend = cli.backend
        for _ in range(10):
            cli.ctrl_rpc(0x0001, b"warm")
        iters = 200 if active_backend in ("kernel_usb", "mux") else 50
        t0 = time.perf_counter()
        for _ in range(iters):
            cli.ctrl_rpc(0x0001, b"ping")
        rtt_ms = ((time.perf_counter() - t0) / float(iters)) * 1000.0

        tap_iters = 100 if active_backend in ("kernel_usb", "mux") else 20
        t0 = time.perf_counter()
        for _ in range(tap_iters):
            cli.touch(1, 10, 10)
            cli.touch(0, 10, 10)
        tap_ms = ((time.perf_counter() - t0) / float(tap_iters)) * 1000.0

        meta, _ = cli.frame_grab(0)
        idle_meta, _ = cli.frame_grab(meta["frame_seq"])
        return active_backend, {
            "rtt_ms": round(rtt_ms, 3),
            "tap_ms": round(tap_ms, 3),
            "frame_ms": round(meta["grab_ms"], 3),
            "frame_resolution": f"{meta['width']}x{meta['height']} RGB565",
            "idle_frame_ms": round(idle_meta["grab_ms"], 3),
        }
    finally:
        cli.close()


def main() -> int:
    ap = argparse.ArgumentParser(description="Benchmark Standard ADB vs AIBridge (Universal Multi-Device)")
    ap.add_argument("--backend", choices=["auto", "kernel", "root", "lite", "virtual", "universal"], default="auto", help="AIBridge transport backend")
    ap.add_argument("--serial", default="", help="Optional ADB device serial for multi-device setups")
    ap.add_argument("--wireless", default="", help="Optional Android 11-16 Wireless Debugging host:port")
    ap.add_argument("--json", action="store_true", help="Emit machine-readable JSON output")
    ap.add_argument("-y", "--yes", "--non-interactive", action="store_true", help="Run non-interactively")
    ap.add_argument("--skip-adb", action="store_true", help="Benchmark only AIBridge")
    args = ap.parse_args()

    with contextlib.redirect_stdout(sys.stderr if args.json else sys.stdout):
        active_backend, aib = bench_aibridge(args.backend, args.serial, args.wireless)
        adb = None if args.skip_adb else bench_adb(args.serial or args.wireless)
    out = {
        "device": detect_device_label(args.serial),
        "backend": active_backend,
        "aibridge": aib,
        "adb": adb,
        "speedup": {
            "rtt_x": round(adb["rtt_ms"] / aib["rtt_ms"], 1) if adb and aib["rtt_ms"] > 0 else None,
            "tap_x": round(adb["tap_ms"] / aib["tap_ms"], 1) if adb and aib["tap_ms"] > 0 else None,
            "frame_x": round(adb["frame_ms"] / aib["frame_ms"], 1) if adb and aib["frame_ms"] > 0 else None,
        },
    }
    if args.json:
        print(json.dumps(out, indent=2))
    else:
        print(f"Device  : {out['device']} | Backend: {active_backend}")
        print(f"AIBridge: RTT={aib['rtt_ms']} ms | Tap={aib['tap_ms']} ms | Frame={aib['frame_ms']} ms (idle {aib['idle_frame_ms']} ms)")
        if adb:
            print(f"Std ADB : RTT={adb['rtt_ms']} ms | Tap={adb['tap_ms']} ms | Frame={adb['frame_ms']} ms")
            print(f"Speedup : RTT {out['speedup']['rtt_x']}x | Tap {out['speedup']['tap_x']}x | Frame {out['speedup']['frame_x']}x")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
