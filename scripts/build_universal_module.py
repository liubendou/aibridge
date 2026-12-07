#!/usr/bin/env python3
"""
build_universal_module.py - Builds a universal Magisk / KernelSU / SukiSU / APatch
flashable ZIP module (`dist/aibridge-universal-module.zip`) that enables AIBridge
Tier 2 (Root Universal Mode) on virtually ANY rooted Android 8-16 phone (Snapdragon,
Dimensity, Tensor, Exynos) with zero kernel compilation!
"""
import argparse
import hashlib
import json
import os
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

MODULE_PROP = """id=aibridge_universal
name=AIBridge Universal AI Agent Engine
version=v2.0.0
versionCode=20000
author=liubendou
description=Universal low-latency AI control, adaptive RGB565 frame capture, on-device visual reflex, and 21-tool MCP backend for Android 8-16 (Magisk / KernelSU / APatch).
"""

CUSTOMIZE_SH = """#!/system/bin/sh
ui_print "************************************************"
ui_print "  AIBridge v2.0.0 — Universal Android AI Engine "
ui_print "  Supports Android 8-16 | ARM64 / ARM32 / x86   "
ui_print "************************************************"
set_perm "$MODPATH/service.sh" 0 0 0755
set_perm "$MODPATH/aibridge_agent.jar" 0 0 0644
ui_print "[OK] Installed. Reboot to auto-start on prime CPU core!"
"""

UPDATE_BINARY = """#!/sbin/sh
umask 022
ui_print() { echo "$1"; }
OUTFD=$2
ZIPFILE=$3
MODPATH=/data/adb/modules_update/aibridge_universal
mkdir -p "$MODPATH"
unzip -o "$ZIPFILE" -x 'META-INF/*' -d "$MODPATH" >&2
chmod 0755 "$MODPATH/service.sh"
chmod 0644 "$MODPATH/aibridge_agent.jar"
"""

UPDATER_SCRIPT = "#MAGISK\n"


def main() -> int:
    ap = argparse.ArgumentParser(description="Build universal Magisk/KernelSU/APatch module zip")
    ap.add_argument("--out", default=str(ROOT / "dist" / "aibridge-universal-module.zip"))
    ap.add_argument("--json", action="store_true")
    ap.add_argument("-y", "--yes", "--non-interactive", action="store_true")
    args = ap.parse_args()

    jar_path = ROOT / "device" / "prebuilt" / "aibridge_agent.jar"
    svc_path = ROOT / "device" / "aibridge_boot_service.sh"
    if not jar_path.is_file():
        raise FileNotFoundError(f"Missing prebuilt agent jar: {jar_path}")

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("META-INF/com/google/android/update-binary", UPDATE_BINARY)
        zf.writestr("META-INF/com/google/android/updater-script", UPDATER_SCRIPT)
        zf.writestr("module.prop", MODULE_PROP)
        zf.writestr("customize.sh", CUSTOMIZE_SH)
        zf.write(svc_path, "service.sh")
        zf.write(jar_path, "aibridge_agent.jar")

    sz = out_path.stat().st_size
    sha = hashlib.sha256(out_path.read_bytes()).hexdigest()
    res = {"ok": True, "path": str(out_path), "bytes": sz, "sha256": sha}
    print(json.dumps(res, indent=2) if args.json else f"[OK] Built {out_path} ({sz} bytes, sha256={sha[:16]}...)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
