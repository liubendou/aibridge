#!/usr/bin/env python3
"""
pc_workspace_sync.py - Zero-ADB Real-Time PC Workspace -> Android /data Sync
Watches a local host directory (e.g. app/build/outputs/apk/debug/) and streams
modified artifacts into Android over AIBridge's active backend (preserving
relative subdirectories instead of flattening basenames).
"""
from __future__ import annotations

import argparse
import os
import posixpath
import sys
import time
from pathlib import Path

if __package__:
    from .aibridge_client import AIBridgeClient
else:
    _ROOT = str(Path(__file__).resolve().parent.parent)
    if _ROOT not in sys.path:
        sys.path.insert(0, _ROOT)
    from aibridge_client import AIBridgeClient


def scan_files(root: str) -> dict[str, tuple[int, int, str]]:
    out: dict[str, tuple[int, int, str]] = {}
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


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("local_dir", help="Local host directory to mirror")
    ap.add_argument("--remote-dir", default="/data/local/tmp")
    ap.add_argument("--backend", choices=["auto", "kernel", "root", "lite", "virtual", "universal"], default="auto")
    ap.add_argument("--serial", default="")
    ap.add_argument("--once", action="store_true", help="Sync once and exit")
    ap.add_argument("--interval", type=float, default=0.3)
    args = ap.parse_args()

    cli = AIBridgeClient(backend=args.backend, serial=args.serial)
    seen: dict[str, tuple[int, int]] = {}
    try:
        while True:
            cur = scan_files(args.local_dir)
            for rel, (mtime, size, local_p) in cur.items():
                if seen.get(rel) != (mtime, size):
                    rel_posix = rel.replace(os.sep, "/")
                    dst = posixpath.join(args.remote_dir, rel_posix)
                    done, ms, mbps = cli.fs_push(local_p, dst, 0o644)
                    print(f"[SYNC] {rel} -> {dst} ({done} B in {ms:.1f} ms, {mbps:.1f} MiB/s)")
                    seen[rel] = (mtime, size)
            if args.once:
                break
            time.sleep(args.interval)
        return 0
    finally:
        cli.close()


if __name__ == "__main__":
    raise SystemExit(main())
