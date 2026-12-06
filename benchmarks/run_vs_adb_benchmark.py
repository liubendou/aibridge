#!/usr/bin/env python3
"""
Reproducible side-by-side benchmark: Standard ADB vs. sagit-ai-kernel Pure-Kernel USB Bridge.
Supports --json and --yes / --non-interactive for AI coding agents.
"""
import argparse
import contextlib
import json
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "host"))
from aibridge_client import AIBridgeClient


def bench_adb() -> dict:
    t0 = time.perf_counter()
    for _ in range(5):
        subprocess.run(["adb", "shell", "true"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    adb_rtt_ms = ((time.perf_counter() - t0) / 5.0) * 1000.0

    t0 = time.perf_counter()
    for _ in range(3):
        subprocess.run(["adb", "shell", "input", "tap", "10", "10"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    adb_tap_ms = ((time.perf_counter() - t0) / 3.0) * 1000.0

    t0 = time.perf_counter()
    subprocess.run(["adb", "exec-out", "screencap", "-p"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    adb_frame_ms = (time.perf_counter() - t0) * 1000.0
    return {"rtt_ms": round(adb_rtt_ms, 2), "tap_ms": round(adb_tap_ms, 2), "frame_ms": round(adb_frame_ms, 2)}


def bench_aibridge() -> dict:
    cli = AIBridgeClient()
    try:
        for _ in range(10):
            cli.ctrl_rpc(0x0001, b"warm")
        t0 = time.perf_counter()
        for _ in range(200):
            cli.ctrl_rpc(0x0001, b"ping")
        rtt_ms = ((time.perf_counter() - t0) / 200.0) * 1000.0

        t0 = time.perf_counter()
        for _ in range(100):
            cli.touch(1, 10, 10)
            cli.touch(0, 10, 10)
        tap_ms = ((time.perf_counter() - t0) / 100.0) * 1000.0

        meta, _ = cli.frame_grab(0)
        idle_meta, _ = cli.frame_grab(meta["frame_seq"])
        return {
            "rtt_ms": round(rtt_ms, 3),
            "tap_ms": round(tap_ms, 3),
            "frame_ms": round(meta["grab_ms"], 3),
            "idle_frame_ms": round(idle_meta["grab_ms"], 3),
        }
    finally:
        cli.close()


def main() -> int:
    ap = argparse.ArgumentParser(description="Benchmark Standard ADB vs sagit-ai-kernel")
    ap.add_argument("--json", action="store_true", help="Emit machine-readable JSON output")
    ap.add_argument("-y", "--yes", "--non-interactive", action="store_true", help="Run non-interactively")
    ap.add_argument("--skip-adb", action="store_true", help="Benchmark only pure-kernel AIBridge")
    args = ap.parse_args()

    with contextlib.redirect_stdout(sys.stderr if args.json else sys.stdout):
        aib = bench_aibridge()
        adb = None if args.skip_adb else bench_adb()
    out = {
        "device": "Xiaomi Mi 6 (sagit / MSM8998 / Android 15)",
        "aibridge": aib,
        "adb": adb,
        "speedup": {
            "rtt_x": round(adb["rtt_ms"] / aib["rtt_ms"], 1) if adb else None,
            "tap_x": round(adb["tap_ms"] / aib["tap_ms"], 1) if adb else None,
            "frame_x": round(adb["frame_ms"] / aib["frame_ms"], 1) if adb else None,
        },
    }
    if args.json:
        print(json.dumps(out, indent=2))
    else:
        print(f"AIBridge: RTT={aib['rtt_ms']} ms | Tap={aib['tap_ms']} ms | Frame={aib['frame_ms']} ms (idle {aib['idle_frame_ms']} ms)")
        if adb:
            print(f"Std ADB : RTT={adb['rtt_ms']} ms | Tap={adb['tap_ms']} ms | Frame={adb['frame_ms']} ms")
            print(f"Speedup : RTT {out['speedup']['rtt_x']}x | Tap {out['speedup']['tap_x']}x | Frame {out['speedup']['frame_x']}x")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
