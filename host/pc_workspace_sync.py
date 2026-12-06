#!/usr/bin/env python3
"""
pc_workspace_sync.py - Zero-ADB Real-Time PC Workspace -> Android /data Sync
Watches a local host directory (e.g. app/build/outputs/apk/debug/) and streams
modified artifacts directly into Xiaomi Mi 6 /data/local/tmp/pc_workspace/ over
our FBE-enabled 30 MiB/s pure-kernel EP2 DMA channel (zero adb push!).
"""
import argparse
import os
import sys
import time
from aibridge_client import AIBridgeClient


def scan_files(root: str):
    out = {}
    for dirpath, _, filenames in os.walk(root):
        for fn in filenames:
            p = os.path.join(dirpath, fn)
            rel = os.path.relpath(p, root)
            try:
                st = os.stat(p)
                out[rel] = (st.st_mtime_ns, st.st_size, p)
            except OSError:
                pass
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("local_dir", help="Local host directory to mirror")
    ap.add_argument("--remote-dir", default="/data/local/tmp")
    ap.add_argument("--once", action="store_true", help="Sync once and exit")
    ap.add_argument("--interval", type=float, default=0.3)
    args = ap.parse_args()

    cli = AIBridgeClient()
    seen = {}
    try:
        while True:
            cur = scan_files(args.local_dir)
            for rel, (mtime, size, local_p) in cur.items():
                if seen.get(rel) != (mtime, size):
                    dst = os.path.join(args.remote_dir, os.path.basename(rel))
                    done, ms, mbps = cli.fs_push(local_p, dst, 0o644)
                    print(f"[SYNC Zero-ADB] {rel} -> {dst} ({done} B in {ms:.1f} ms, {mbps:.1f} MiB/s)")
                    seen[rel] = (mtime, size)
            if args.once:
                break
            time.sleep(args.interval)
    finally:
        cli.close()


if __name__ == "__main__":
    main()
