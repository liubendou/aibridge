#!/usr/bin/env python3
"""
build_agent_jar.py - Reproducibly compile device/AibUniversalAgent.java into a DEX JAR
(`device/prebuilt/aibridge_agent.jar`) using `javac --release 8` + Android SDK `android.jar` + `d8`.
"""
from __future__ import annotations

import argparse
import glob
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

try:
    from aibridge._common import find_android_sdk, find_sdk_tool
except ImportError:
    _ROOT = str(Path(__file__).resolve().parent.parent)
    if _ROOT not in sys.path:
        sys.path.insert(0, _ROOT)
    from aibridge._common import find_android_sdk, find_sdk_tool

ROOT = Path(__file__).resolve().parent.parent


def _find_android_jar() -> str:
    sdk = find_android_sdk()
    if not sdk:
        return ""
    # Prefer API >= 31 so AttributionSource compiles cleanly (guarded at runtime for API 26-30)
    jars = sorted(glob.glob(os.path.join(sdk, "platforms", "android-*", "android.jar")), reverse=True)
    return jars[0] if jars else ""


def build_jar(out_path: Path, min_api: int = 26) -> dict:
    src = ROOT / "device" / "AibUniversalAgent.java"
    if not src.is_file():
        raise FileNotFoundError(f"Missing source: {src}")
    javac = shutil.which("javac")
    if not javac:
        portable = Path.home() / ".aibridge" / "jdks" / "jdk-21" / "bin" / ("javac.exe" if os.name == "nt" else "javac")
        javac = str(portable) if portable.is_file() else ""
    if not javac:
        raise FileNotFoundError("javac not found in PATH or ~/.aibridge/jdks/jdk-21")
    android_jar = _find_android_jar()
    if not android_jar:
        raise FileNotFoundError("android.jar not found under ANDROID_HOME/platforms/android-*/")
    d8 = find_sdk_tool("d8", ["build-tools/*/d8"])
    if not d8:
        raise FileNotFoundError("d8 not found under ANDROID_HOME/build-tools/*/")

    with tempfile.TemporaryDirectory() as tmp:
        classes_dir = Path(tmp) / "classes"
        classes_dir.mkdir()
        subprocess.run(
            [
                javac,
                "--release", "8",
                "-cp", android_jar,
                "-d", str(classes_dir),
                str(src),
            ],
            check=True,
        )
        class_files = sorted(str(p) for p in classes_dir.rglob("*.class"))
        out_path.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            [
                d8,
                "--min-api", str(min_api),
                "--lib", android_jar,
                "--output", str(out_path),
                *class_files,
            ],
            check=True,
        )

    sha = hashlib.sha256(out_path.read_bytes()).hexdigest()
    return {
        "ok": True,
        "output": str(out_path),
        "bytes": out_path.stat().st_size,
        "sha256": sha,
        "min_api": min_api,
        "android_jar": android_jar,
        "d8": d8,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Compile device/AibUniversalAgent.java into device/prebuilt/aibridge_agent.jar")
    ap.add_argument("--out", default=str(ROOT / "device" / "prebuilt" / "aibridge_agent.jar"))
    ap.add_argument("--min-api", type=int, default=26)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("-y", "--yes", "--non-interactive", action="store_true")
    args = ap.parse_args()
    res = build_jar(Path(args.out).expanduser().resolve(), min_api=args.min_api)
    print(json.dumps(res, indent=2) if args.json else f"[OK] Built {res['output']} ({res['bytes']} bytes, sha256={res['sha256'][:16]}...)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
