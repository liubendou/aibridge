#!/usr/bin/env python3
"""
build_universal_module.py - Builds a universal Magisk / KernelSU / SukiSU / APatch
flashable ZIP module (`dist/aibridge-universal-module.zip`) that enables AIBridge
Tier 2 (Root Universal Mode) on virtually ANY rooted Android 8-16 phone (Snapdragon,
Dimensity, Tensor, Exynos) with zero kernel compilation!
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import zipfile
from pathlib import Path

try:
    from aibridge._common import VERSION, resolve_data_file
except ImportError:
    _ROOT = str(Path(__file__).resolve().parent.parent)
    if _ROOT not in sys.path:
        sys.path.insert(0, _ROOT)
    from aibridge._common import VERSION, resolve_data_file

ROOT = Path(__file__).resolve().parent.parent
_VER_PARTS = (VERSION.split(".") + ["0", "0"])[:3]
VERSION_CODE = int(_VER_PARTS[0]) * 10000 + int(_VER_PARTS[1]) * 100 + int(_VER_PARTS[2])

MODULE_PROP = f"""id=aibridge_universal
name=AIBridge Universal AI Agent Engine
version=v{VERSION}
versionCode={VERSION_CODE}
author=liubendou
description=Optional Root Edition backend for AIBridge: boot-persistent UID-authenticated localabstract agent, adaptive RGB565 frame capture, and on-device visual reflex for Android 8-16 (Magisk / KernelSU / APatch).
"""

CUSTOMIZE_SH = f"""#!/system/bin/sh
ui_print "************************************************"
ui_print "  AIBridge v{VERSION} — Universal Android AI Engine "
ui_print "  Supports Android 8-16 | ARM64 / ARM32 / x86   "
ui_print "************************************************"
set_perm "$MODPATH/service.sh" 0 0 0755
set_perm "$MODPATH/aibridge_agent.jar" 0 0 0644
ui_print "[OK] Installed. Reboot to auto-start on prime CPU core!"
"""

# Official Magisk module installer bootstrap (delegates to util_functions.sh -> customize.sh -> SELinux perms)
UPDATE_BINARY = """#!/sbin/sh
umask 022
ui_print() { echo "$1"; }
require_new_magisk() {
  ui_print "*******************************"
  ui_print " Please install Magisk v20.4+! "
  ui_print "*******************************"
  exit 1
}
OUTFD=$2
ZIPFILE=$3
mount /data 2>/dev/null
[ -f /data/adb/magisk/util_functions.sh ] || require_new_magisk
. /data/adb/magisk/util_functions.sh
[ $MAGISK_VER_CODE -lt 20400 ] && require_new_magisk
install_module
exit 0
"""

UPDATER_SCRIPT = "#MAGISK\n"


def main() -> int:
    ap = argparse.ArgumentParser(description="Build universal Magisk/KernelSU/APatch module zip")
    ap.add_argument("--out", default=str(ROOT / "dist" / "aibridge-universal-module.zip"))
    ap.add_argument("--json", action="store_true")
    ap.add_argument("-y", "--yes", "--non-interactive", action="store_true")
    args = ap.parse_args()

    jar_path = resolve_data_file("device", "prebuilt", "aibridge_agent.jar")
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
