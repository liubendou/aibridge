#!/usr/bin/env python3
"""
aibridge.cli - Unified developer CLI entrypoint for AIBridge (`aibridge <command>`).

Works identically after `pip install aibridge` (without a local `scripts/` folder)
and inside a git checkout (`python3 -m aibridge.cli` or `python3 aibridge/cli.py`).
"""
from __future__ import annotations

import argparse
import importlib
import json
import re
import subprocess
import sys
from pathlib import Path

try:
    from aibridge._common import (
        VERSION,
        adb_base,
        find_adb,
        get_oem_install_hint,
        get_oem_touch_hint,
        load_script_module,
        validate_serial,
    )
except ImportError:
    _ROOT = str(Path(__file__).resolve().parent.parent)
    if _ROOT not in sys.path:
        sys.path.insert(0, _ROOT)
    from aibridge._common import (
        VERSION,
        adb_base,
        find_adb,
        get_oem_install_hint,
        get_oem_touch_hint,
        load_script_module,
        validate_serial,
    )


def _load_host(mod_name: str):
    if __package__ and __package__.startswith("aibridge"):
        try:
            return importlib.import_module(f"aibridge.host.{mod_name}")
        except ImportError:
            pass
    root = Path(__file__).resolve().parent.parent
    hdir = str(root / "host")
    if hdir not in sys.path:
        sys.path.insert(0, hdir)
    return importlib.import_module(mod_name)


def _load_script(mod_name: str):
    caller_pkg = "aibridge.cli" if (__package__ and __package__.startswith("aibridge")) else None
    try:
        return load_script_module(mod_name, caller_pkg, __file__)
    except ImportError:
        return load_script_module(mod_name, None, __file__)


def _invoke_main(mod, prog: str, argv: list[str]) -> int:
    old_argv = sys.argv
    sys.argv = [prog, *argv]
    try:
        rc = mod.main()
        return int(rc) if rc is not None else 0
    finally:
        sys.argv = old_argv


def _discover_mdns_wireless(adb: str) -> list[dict]:
    """Best-effort discovery of nearby Android 11-16 Wireless Debugging services via `adb mdns services`."""
    try:
        p = subprocess.run([adb, "mdns", "services"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, timeout=3)
    except Exception:
        return []
    if p.returncode != 0:
        return []
    found: list[dict] = []
    for ln in p.stdout.splitlines()[1:]:
        parts = ln.strip().split()
        if len(parts) < 3:
            continue
        name, stype, endpoint = parts[0], parts[1], parts[2]
        if "_adb-tls-pairing" in stype:
            kind = "pairing"
        elif "_adb-tls-connect" in stype:
            kind = "connect"
        else:
            continue
        found.append({"name": name, "kind": kind, "endpoint": endpoint})
    return found


def _probe_device_details(adb: str, serial: str) -> dict:
    """Single-shot read-only probe for unrooted/rooted device specs, ABI, screen size & OEM hints."""
    script = (
        "echo M=$(getprop ro.product.manufacturer); "
        "echo B=$(getprop ro.product.brand); "
        "echo D=$(getprop ro.product.model); "
        "echo R=$(getprop ro.build.version.release); "
        "echo S=$(getprop ro.build.version.sdk); "
        "echo A=$(getprop ro.product.cpu.abi); "
        "echo Q=$(getprop ro.kernel.qemu); "
        "echo U=$(command -v su >/dev/null 2>&1 && echo 1 || echo 0); "
        "wm size 2>/dev/null | head -n 1"
    )
    try:
        p = subprocess.run([adb, "-s", serial, "shell", script], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, timeout=5)
    except Exception:
        return {}
    if p.returncode != 0:
        return {}
    kv: dict[str, str] = {}
    screen = ""
    for ln in p.stdout.splitlines():
        ln = ln.strip()
        if "=" in ln and ln[0].isupper() and ln[1:2] == "=":
            k, v = ln.split("=", 1)
            kv[k] = v.strip()
        elif "size:" in ln.lower():
            screen = ln.split(":", 1)[1].strip()
    mfr = kv.get("M") or kv.get("B") or ""
    sdk_str = kv.get("S", "")
    details: dict = {
        "manufacturer": mfr,
        "android_release": kv.get("R", ""),
        "sdk_int": int(sdk_str) if sdk_str.isdigit() else 0,
        "abi": kv.get("A", ""),
        "screen_size": screen,
        "rooted_binary_present": kv.get("U") == "1",
        "ready_for_unrooted_dev": True,
    }
    if kv.get("Q") == "1":
        details["is_emulator"] = True
    else:
        touch_hint = get_oem_touch_hint(mfr)
        if touch_hint:
            details["oem_touch_hint"] = touch_hint
        details["oem_install_hint"] = get_oem_install_hint(mfr)
    return details


def list_connected_devices(diagnose: bool = False) -> dict:
    """Return structured list of connected ADB devices with inferred edition & optional unrooted diagnostics."""
    adb = find_adb()
    if not adb:
        return {"ok": False, "error": "adb not found in PATH, $ADB, or Android SDK.", "devices": []}
    proc = subprocess.run([adb, "devices", "-l"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=10)
    if proc.returncode != 0:
        return {"ok": False, "error": proc.stdout.strip(), "devices": []}
    devices: list[dict] = []
    for ln in proc.stdout.splitlines()[1:]:
        ln = ln.strip()
        if not ln or ln.startswith("*"):
            continue
        parts = ln.split()
        if len(parts) < 2:
            continue
        serial, state = parts[0], parts[1]
        kv: dict[str, str] = {}
        for tok in parts[2:]:
            if ":" in tok:
                k, v = tok.split(":", 1)
                kv[k] = v
        model = kv.get("model", "").replace("_", " ")
        is_virtual = (
            serial.startswith(("emulator-", "127.0.0.1:", "localhost:"))
            or any(k in model.lower() for k in ("sdk gphone", "emulator", "redroid", "cuttlefish", "genymotion"))
        )
        entry: dict = {
            "serial": serial,
            "state": state,
            "model": model,
            "product": kv.get("product", ""),
            "transport_id": kv.get("transport_id", ""),
            "inferred_edition": "Virtual" if is_virtual else "Lite",
        }
        if state == "unauthorized":
            entry["fix"] = "Unlock the phone screen and tap 'Allow USB debugging' (check 'Always allow')."
        elif state == "offline":
            entry["fix"] = "Re-plug the USB cable, toggle USB Debugging off/on, or run `adb reconnect offline`."
        elif state == "no":
            entry["state"] = "no permissions"
            entry["fix"] = "Linux udev rule missing: install `android-sdk-platform-tools-common` (or add plugdev udev rule) and run `adb kill-server && adb start-server`."
        elif diagnose and state == "device":
            details = _probe_device_details(adb, serial)
            if details.get("is_emulator"):
                entry["inferred_edition"] = "Virtual"
            entry.update(details)
        devices.append(entry)
    out: dict = {
        "ok": True,
        "count": len(devices),
        "ready_count": sum(1 for d in devices if d["state"] == "device"),
        "devices": devices,
    }
    if diagnose:
        out["mdns_wireless_services"] = _discover_mdns_wireless(adb)
    return out


def _cmd_devices(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="aibridge devices", description="List connected Android devices and emulators")
    ap.add_argument("--diagnose", action="store_true", help="Probe Android version, ABI, OEM toggles, and nearby Wi-Fi debugging mDNS services")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    res = list_connected_devices(diagnose=args.diagnose)
    if args.json:
        print(json.dumps(res, indent=2, ensure_ascii=False))
    else:
        if not res["ok"]:
            print(f"[ERROR] {res['error']}", file=sys.stderr)
            return 1
        if not res["devices"]:
            print("No Android devices connected. Plug in an unrooted phone (USB Debugging), run `aibridge vm status`, or pair via `aibridge pair <ip:port> <code>`.")
        for d in res["devices"]:
            extra = f" Android {d['android_release']} ({d['abi']})" if d.get("android_release") else ""
            print(f"  {d['serial']:28s} {d['state']:14s} {d['inferred_edition']:8s} {d['model']}{extra}")
            if d.get("fix"):
                print(f"    -> Fix: {d['fix']}")
            if d.get("oem_touch_hint"):
                print(f"    -> Touch: {d['oem_touch_hint']}")
            if d.get("oem_install_hint"):
                print(f"    -> Install: {d['oem_install_hint']}")
        mdns = res.get("mdns_wireless_services") or []
        if mdns:
            print("\nNearby Android Wireless Debugging (mDNS):")
            for m in mdns:
                print(f"  [{m['kind']:7s}] {m['endpoint']} ({m['name']})")
    return 0 if res["ok"] else 1


def _cmd_reverse(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="aibridge reverse", description="Forward a phone localhost TCP port to your host machine (great for unrooted dev against local APIs)")
    ap.add_argument("port", nargs="?", type=int, help="Host TCP port (e.g. 8080)")
    ap.add_argument("remote_port", nargs="?", type=int, help="Optional device TCP port (defaults to host port)")
    ap.add_argument("--serial", default="")
    ap.add_argument("--remove", action="store_true", help="Remove the reverse forward for this port (or all if no port given)")
    ap.add_argument("--list", action="store_true", help="List active reverse forwards")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    adb = adb_base(args.serial)
    if args.list:
        p = subprocess.run(adb + ["reverse", "--list"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=10)
        res = {"ok": p.returncode == 0, "forwards": [ln.strip() for ln in p.stdout.splitlines() if ln.strip()]}
    elif args.remove:
        cmd = adb + ["reverse", f"--remove", f"tcp:{args.remote_port or args.port}"] if args.port else adb + ["reverse", "--remove-all"]
        p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=10)
        res = {"ok": p.returncode == 0, "output": p.stdout.strip()}
    else:
        if not args.port or not (1 <= args.port <= 65535):
            print("Provide a valid TCP port (1-65535), e.g. `aibridge reverse 8080`.", file=sys.stderr)
            return 2
        rport = args.remote_port or args.port
        if not (1 <= rport <= 65535):
            print("Provide a valid remote TCP port (1-65535).", file=sys.stderr)
            return 2
        p = subprocess.run(adb + ["reverse", f"tcp:{rport}", f"tcp:{args.port}"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=10)
        res = {"ok": p.returncode == 0, "device_port": rport, "host_port": args.port, "output": p.stdout.strip()}
    if args.json:
        print(json.dumps(res, indent=2, ensure_ascii=False))
    else:
        print(res if args.list else (f"[OK] phone 127.0.0.1:{res.get('device_port')} -> host 127.0.0.1:{res.get('host_port')}" if res["ok"] and not args.remove else (res.get("output") or "[OK]")))
    return 0 if res["ok"] else 1


def _cmd_run(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="aibridge run", description="One-command inner loop: ABI-filtered build -> fastdeploy install -> launch -> screenshot & crash check")
    ap.add_argument("project_dir", nargs="?", default=".", help="Android project directory (default: .)")
    ap.add_argument("--task", default="assembleDebug")
    ap.add_argument("--serial", default="")
    ap.add_argument("--package", dest="package_name", default="")
    ap.add_argument("--activity", default="")
    ap.add_argument("--deep-link", default="", help="Optional deep link URL to jump straight to the screen being edited")
    ap.add_argument("--apk", dest="apk_path", default="", help="Skip Gradle build and install an existing APK")
    ap.add_argument("--skip-build", action="store_true")
    ap.add_argument("--clear-data", action="store_true")
    ap.add_argument("--wait-ms", type=int, default=800)
    ap.add_argument("--save-screenshot", default="", help="Optional path to write the post-launch PNG")
    ap.add_argument("--ui-tree", action="store_true", help="Also capture compact interactive UI tree")
    ap.add_argument("--assert-ui", dest="assert_ui", action="append", default=[], help="Assert UI tree contains substring (repeatable, case-insensitive)")
    ap.add_argument("--sideloadable", action="store_true", help="Skip -Pandroid.injected.build.abi so APK is manually sideloadable")
    ap.add_argument("--no-abi-filter", action="store_true")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    mcp = _load_host("aibridge_mcp")
    res = mcp.handle_dev_tool("aib_run", {
        "project_dir": args.project_dir,
        "task": args.task,
        "serial": args.serial,
        "package_name": args.package_name,
        "activity": args.activity,
        "deep_link": args.deep_link,
        "apk_path": args.apk_path,
        "skip_build": args.skip_build or bool(args.apk_path),
        "clear_data": args.clear_data,
        "wait_ms": args.wait_ms,
        "save_screenshot": args.save_screenshot,
        "include_ui_tree": args.ui_tree,
        "assert_ui_contains": args.assert_ui,
        "sideloadable": args.sideloadable,
        "include_screenshot": bool(args.save_screenshot),
        "return_image": False,
        "abi_filter": not args.no_abi_filter,
    })
    if args.json:
        print(json.dumps(res, indent=2, ensure_ascii=False))
    else:
        status = "OK" if res.get("ok") else f"FAILED at {res.get('failed_stage', 'unknown')}"
        print(f"[{status}] elapsed={res.get('elapsed_ms')}ms pkg={res.get('package_name', '')} pid={res.get('pid', 0)}")
        if res.get("error"):
            print(f"  error: {res['error']}")
        if res.get("hint"):
            print(f"  hint : {res['hint']}")
    return 0 if res.get("ok") else 1


def _cmd_pair(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="aibridge pair", description="Pair an Android 11-16 phone over Wi-Fi Wireless Debugging")
    ap.add_argument("address", help="Pairing IP:port shown in 'Pair device with pairing code' dialog")
    ap.add_argument("code", help="6-digit Wi-Fi pairing code")
    ap.add_argument("--connect", default="", help="Optional connect IP:port shown on the main Wireless Debugging screen")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    addr = validate_serial(args.address)
    if not re.match(r"^\d{6}$", args.code.strip()):
        print("Pairing code must be a 6-digit number.", file=sys.stderr)
        return 2
    p = subprocess.run(adb_base() + ["pair", addr, args.code.strip()], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=20)
    out: dict = {"ok": p.returncode == 0 and "Successfully paired" in p.stdout, "address": addr, "output": p.stdout.strip()}
    if out["ok"] and args.connect:
        caddr = validate_serial(args.connect)
        cp = subprocess.run(adb_base() + ["connect", caddr], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=15)
        out["connect_address"] = caddr
        out["connect_output"] = cp.stdout.strip()
        out["connected"] = cp.returncode == 0 and "connected" in cp.stdout.lower()
    if args.json:
        print(json.dumps(out, indent=2, ensure_ascii=False))
    else:
        print(out["output"])
        if "connect_output" in out:
            print(out["connect_output"])
    return 0 if out["ok"] else 1


_SCRIPT_ROUTES = {
    "doctor": "aib_doctor",
    "speedup": "aib_speedup",
    "scaffold": "aib_scaffold",
    "catalog": "aib_catalog",
    "assets": "aib_assets",
    "audit": "aib_security_audit",
    "apk-audit": "aib_apk_check",
    "vm": "aib_vm",
    "sync-skills": "sync_official_android_skills",
    "build-agent": "build_agent_jar",
    "build-module": "build_universal_module",
    "patch-kernel": "patch_any_kernel",
}

_LEGACY_BRIDGE_CMDS = frozenset({"bench", "sysinfo", "telem", "push", "stat"})

_HELP_TEXT = f"""AIBridge v{VERSION} — Unrooted-First Android Dev Accelerator & MCP Server

Usage:
  aibridge <command> [options]

Fast Inner Loop & QA Commands (No Root Required):
  run            1-step ABI-filtered build -> fastdeploy install -> launch -> screenshot & crash check
  speedup        Analyze & safely optimize slow Gradle builds (gradle.properties, kapt, Jetifier)
  doctor         Diagnose JDK, Android SDK, Gradle daemons, VM readiness & mirrors
  scaffold       Generate a Compose + Material 3 + Edge-to-Edge Android project
  catalog        Browse, recommend, verify & inject curated OSS libraries (10 packs)
  assets         Generate 6 procedural micro-SFX .wav files & 5 AGSL shaders
  audit          Run 24-point static security, perf, audio & Android 14-17 audit
  apk-audit      Verify ELF64/ZIP 16KB alignment & scan APK/AAB assets (no SDK needed)
  perf           Measure cold-start ms, gfxinfo Jank % / P95 & PSS memory
  diff           Compute pixel/block-SSIM visual diff between two PPM/PNG images
  vm             Manage Android AVDs, Linux Docker Redroid & full-VM snapshots
  sync-skills    Sync curated official Google android/skills (Apache-2.0)

Device & Server Commands:
  devices        List connected ADB devices & emulators (add --diagnose for OEM toggles & Wi-Fi mDNS)
  pair           Pair Android 11-16 Wireless Debugging (IP:port + 6-digit code)
  reverse        Forward phone localhost port -> host machine (`aibridge reverse 8080`)
  mcp            Run JSON-RPC 2.0 MCP server (default: --profile studio, unrooted-first)
  muxd           Run local multi-client USB multiplexer daemon (optional Kernel edition)
  sysinfo        Query active device edition & capabilities (Virtual/Lite/Root/Kernel)
  bench          Run control/touch/DMA benchmark against connected device
  push / stat    Transfer or stat a file over the active AIBridge transport
  telem          Poll kernel Binder/crash telemetry events (optional Kernel edition)

Maintainer Commands:
  build-agent    Compile device/AibUniversalAgent.java into aibridge_agent.jar
  build-module   Package universal Magisk/KernelSU/APatch ZIP module
  patch-kernel   Register AIBridge Kbuild/DRM hooks in a Linux kernel tree

Run `aibridge <command> --help` for detailed flags.
"""


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] in ("-h", "--help"):
        print(_HELP_TEXT.rstrip())
        return 0
    if args[0] in ("-V", "--version", "version"):
        print(f"aibridge {VERSION}")
        return 0

    cmd, rest = args[0], args[1:]
    if cmd == "devices":
        return _cmd_devices(rest)
    if cmd == "pair":
        return _cmd_pair(rest)
    if cmd == "reverse":
        return _cmd_reverse(rest)
    if cmd == "run":
        return _cmd_run(rest)
    if cmd == "mcp":
        return _invoke_main(_load_host("aibridge_mcp"), "aibridge-mcp", rest)
    if cmd == "muxd":
        return _invoke_main(_load_host("aibridge_muxd"), "aibridge-muxd", rest)
    if cmd in ("perf", "diff"):
        return _invoke_main(_load_script("aib_perf"), "aibridge-perf", [cmd, *rest])
    if cmd in _SCRIPT_ROUTES:
        return _invoke_main(_load_script(_SCRIPT_ROUTES[cmd]), f"aibridge {cmd}", rest)
    if cmd in _LEGACY_BRIDGE_CMDS or cmd.startswith("-"):
        return _invoke_main(_load_host("aibridge_client"), "aibridge", args)

    print(f"Unknown aibridge command: {cmd!r}\nRun `aibridge --help` for available commands.", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
