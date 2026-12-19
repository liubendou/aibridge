#!/usr/bin/env python3
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "host"))
from aibridge_client import AIBridgeClient

def main():
    cli = AIBridgeClient()
    try:
        b1, ms1, _ = cli.fs_push(
            os.path.join(ROOT, "out", "aib_feeder.jar"),
            "/data/local/tmp/aib_feeder.jar",
            mode=0o644,
        )
        b2, ms2, _ = cli.fs_push(
            os.path.join(ROOT, "out", "aib_feeder.jar"),
            "/data/adb/service.d/aib_feeder.jar",
            mode=0o644,
        )
        b3, ms3, _ = cli.fs_push(
            os.path.join(ROOT, "device", "aibridge_boot_service.sh"),
            "/data/adb/service.d/99_aibridge_feeder.sh",
            mode=0o755,
        )
        print(f"[OK] Installed boot feeder service via AIBridge: jar={b2}B ({ms2:.1f}ms), script={b3}B ({ms3:.1f}ms)")
    finally:
        cli.close()

if __name__ == "__main__":
    main()
