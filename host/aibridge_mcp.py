#!/usr/bin/env python3
"""
aibridge_mcp.py - Zero-Dependency JSON-RPC 2.0 MCP Server for AIBridge (v3.5.0, Unrooted-First)
Defaults to `--profile studio` (23 tools, 100% unrooted/pure-ADB safe — zero root or memory tools).
Optional profiles: `studio` (23), `lite` (30), `root` (38), `kernel` / `all` (43) via `--profile` or `AIBRIDGE_PROFILE`.

Zero-Pitfall Starter, OSS Arsenal, Assets, Audit & Virtual VM Tools (7):
  - aib_env_doctor      : Auto-diagnose JDK/javac, zombie Gradle daemons, VM readiness, SDK & mirrors
  - aib_project_scaffold: Generate a 100/100 audited Compose + M3 + Edge-to-Edge + Android 16/17 app (+ --packs/--libs)
  - aib_oss_catalog     : Browse, search, recommend, inspect & auto-inject 112 verified 2026 Android/KMP/Flutter OSS libraries
  - aib_assets_gen      : Synthesize 6 royalty-free micro-SFX .wav files & 5 Android 13+ AGSL RuntimeShaders
  - aib_security_audit  : 24-point Android security, concurrency, perf, audio leak, privacy & Android 14-17 static audit
  - aib_apk_audit       : Pure-Python ELF64 16KB memory page-alignment & APK/AAB release checker
  - aib_vm_manage       : Virtual Edition manager for Android AVD / Docker Redroid + 1-2s VM snapshots

Android Dev, Performance & Visual QA Loop Tools (12):
  - aib_gradle_build   : Run Gradle tasks, extract concise errors + JUnit failed_tests + error_signature, locate APKs/AABs
  - aib_apk_install    : Install APK to connected device/VM & detect package/activity via aapt2
  - aib_app_launch     : Cold/warm launch package (+ optional clear/force-stop) & resolve live PID
  - aib_logcat_tail    : Structured crash/ANR/package-filtered logcat tail
  - aib_ui_tree        : Parse Android Accessibility XML into compact JSON nodes with center [x, y]
  - aib_perf_probe     : Measure cold-start ms, gfxinfo Jank % / P95 / P99 smoothness grade & PSS memory
  - aib_ui_diff        : Pure-Python pixel-level SSIM, MAE, changed bbox & magenta diff heatmap between screenshots
  - aib_devices        : List connected ADB devices/emulators with inferred Virtual/Lite edition
  - aib_screenshot     : Capture full-res or RGB565->PNG screenshot (inline MCP image/png content)
  - aib_input_text     : Type safely escaped ASCII text into the focused Android input field
  - aib_keyevent       : Send named/numeric Android key event (HOME, BACK, ENTER, KEYCODE_*, etc.)
  - aib_open_url       : Open an HTTP(S) URL or custom-scheme Android deep link (ACTION_VIEW)

4-Edition Universal Device Bridge Tools (22):
  - aib_sysinfo, aib_display_set_size
  - aib_tap, aib_gesture_swipe, aib_gesture_pinch
  - aib_frame_grab, aib_reflex_capture_template, aib_reflex_arm, aib_reflex_status, aib_wait_async_event
  - aib_mem_read, aib_mem_patch, aib_snap_create, aib_snap_restore
  - aib_time_freeze, aib_time_resume, aib_time_scale, aib_telem_subscribe, aib_telem_poll
  - aib_fs_stat, aib_fs_push, aib_fs_pull
"""
from __future__ import annotations

import argparse
import base64
import contextlib
import hashlib
import json
import os
import re
import shlex
import shutil
import struct
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path

if __package__:
    from .aibridge_client import (
        AIBridgeClient,
        AgentCommandError,
        AIB_TELEM_MASK_BINDER,
        AIB_TELEM_MASK_CRASH,
        AIB_TELEM_MASK_ASYNC,
        AIB_REFLEX_MODE_COLOR_MATCH,
        AIB_REFLEX_MODE_GRID_TEMPLATE,
    )
else:
    _ROOT = str(Path(__file__).resolve().parent.parent)
    if _ROOT not in sys.path:
        sys.path.insert(0, _ROOT)
    from aibridge_client import (
        AIBridgeClient,
        AgentCommandError,
        AIB_TELEM_MASK_BINDER,
        AIB_TELEM_MASK_CRASH,
        AIB_TELEM_MASK_ASYNC,
        AIB_REFLEX_MODE_COLOR_MATCH,
        AIB_REFLEX_MODE_GRID_TEMPLATE,
    )

from aibridge._common import (
    VERSION,
    adb_base,
    find_sdk_tool,
    get_oem_install_hint,
    get_oem_touch_hint,
    load_script_module,
    rgb565_to_png,
    validate_activity,
    validate_package_name,
    validate_serial,
)
from aibridge.cli import list_connected_devices

SUPPORTED_MCP_PROTOCOLS = ("2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25")

DEV_LOOP_TOOLS = {
    "aib_env_doctor",
    "aib_speedup",
    "aib_run",
    "aib_project_scaffold",
    "aib_oss_catalog",
    "aib_assets_gen",
    "aib_security_audit",
    "aib_apk_audit",
    "aib_vm_manage",
    "aib_gradle_build",
    "aib_apk_install",
    "aib_app_launch",
    "aib_logcat_tail",
    "aib_ui_tree",
    "aib_perf_probe",
    "aib_ui_diff",
    "aib_devices",
    "aib_input_text",
    "aib_keyevent",
    "aib_screenshot",
    "aib_open_url",
}

_STUDIO_INPUT_TOOLS = {
    "aib_tap",
    "aib_gesture_swipe",
}

_LITE_BRIDGE_TOOLS = {
    "aib_sysinfo",
    "aib_display_set_size",
    "aib_gesture_pinch",
    "aib_frame_grab",
    "aib_fs_stat",
    "aib_fs_push",
    "aib_fs_pull",
}

_ROOT_EXTRA_TOOLS = {
    "aib_mem_read",
    "aib_mem_patch",
    "aib_snap_create",
    "aib_snap_restore",
    "aib_reflex_capture_template",
    "aib_reflex_arm",
    "aib_reflex_status",
    "aib_wait_async_event",
}

_READ_ONLY_TOOLS = {
    "aib_devices",
    "aib_sysinfo",
    "aib_ui_tree",
    "aib_ui_diff",
    "aib_security_audit",
    "aib_apk_audit",
    "aib_logcat_tail",
    "aib_screenshot",
    "aib_frame_grab",
    "aib_fs_stat",
    "aib_mem_read",
    "aib_reflex_status",
    "aib_reflex_capture_template",
    "aib_telem_poll",
    "aib_wait_async_event",
}

_DESTRUCTIVE_TOOLS = {
    "aib_mem_patch",
    "aib_snap_restore",
    "aib_fs_push",
    "aib_vm_manage",
    "aib_apk_install",
    "aib_app_launch",
    "aib_project_scaffold",
    "aib_oss_catalog",
    "aib_assets_gen",
    "aib_time_freeze",
    "aib_time_scale",
}

_KEYEVENT_MAP = {
    "HOME": "KEYCODE_HOME",
    "BACK": "KEYCODE_BACK",
    "ENTER": "KEYCODE_ENTER",
    "DEL": "KEYCODE_DEL",
    "BACKSPACE": "KEYCODE_DEL",
    "TAB": "KEYCODE_TAB",
    "ESC": "KEYCODE_ESCAPE",
    "ESCAPE": "KEYCODE_ESCAPE",
    "APP_SWITCH": "KEYCODE_APP_SWITCH",
    "RECENTS": "KEYCODE_APP_SWITCH",
    "VOLUME_UP": "KEYCODE_VOLUME_UP",
    "VOLUME_DOWN": "KEYCODE_VOLUME_DOWN",
    "POWER": "KEYCODE_POWER",
    "WAKEUP": "KEYCODE_WAKEUP",
    "SLEEP": "KEYCODE_SLEEP",
    "SPACE": "KEYCODE_SPACE",
    "DPAD_UP": "KEYCODE_DPAD_UP",
    "DPAD_DOWN": "KEYCODE_DPAD_DOWN",
    "DPAD_LEFT": "KEYCODE_DPAD_LEFT",
    "DPAD_RIGHT": "KEYCODE_DPAD_RIGHT",
    "DPAD_CENTER": "KEYCODE_DPAD_CENTER",
}

_URL_RE = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*://[^\s\x00-\x1f]+$")

_BOUNDS_RE = re.compile(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]")


def _script(mod_name: str):
    return load_script_module(mod_name, __package__, __file__)


def rgb565_to_ppm(raw: bytes, w: int, h: int, path: str):
    if w <= 0 or h <= 0 or len(raw) < w * h * 2:
        raise ValueError(f"Invalid RGB565 frame buffer ({len(raw)} bytes for {w}x{h})")
    out = bytearray(w * h * 3)
    o = 0
    for (p,) in struct.iter_unpack("<H", raw[: w * h * 2]):
        out[o] = ((p >> 11) & 0x1F) * 255 // 31
        out[o + 1] = ((p >> 5) & 0x3F) * 255 // 63
        out[o + 2] = (p & 0x1F) * 255 // 31
        o += 3
    dst = Path(os.path.expanduser(path))
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(f"P6\n{w} {h}\n255\n".encode("ascii") + out)


def _adb_base(serial: str = "") -> list[str]:
    return adb_base(serial)


def _get_device_prop(serial: str, prop: str) -> str:
    try:
        p = subprocess.run(
            _adb_base(serial) + ["shell", "getprop", prop],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, timeout=4,
        )
        return p.stdout.strip() if p.returncode == 0 else ""
    except Exception:
        return ""


def _adb_input_action(name: str, args: dict) -> dict:
    """Pure-ADB tap/swipe helper for unrooted phones (zero agent push, surfaces OEM toggle hints)."""
    serial = validate_serial(str(args.get("serial", "")))
    adb = _adb_base(serial)
    t0 = time.perf_counter()
    if name == "aib_tap":
        x, y = int(args["x"]), int(args["y"])
        hold = int(float(args.get("hold_ms", 5)))
        if hold >= 200:
            input_cmd = ["swipe", str(x), str(y), str(x), str(y), str(hold)]
        else:
            input_cmd = ["tap", str(x), str(y)]
    elif name == "aib_gesture_swipe":
        input_cmd = [
            "swipe",
            str(int(args["x0"])), str(int(args["y0"])),
            str(int(args["x1"])), str(int(args["y1"])),
            str(int(args.get("duration_ms", 250))),
        ]
    else:
        raise ValueError(f"Unsupported pure-ADB input tool: {name}")
    proc = subprocess.run(adb + ["shell", "input", *input_cmd], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=15)
    out_txt = (proc.stdout or "").strip()
    if proc.returncode != 0 or "SecurityException" in out_txt or "INJECT_EVENTS" in out_txt:
        mfr = _get_device_prop(serial, "ro.product.manufacturer")
        hint = get_oem_touch_hint(mfr)
        raise PermissionError(f"Touch injection blocked on device: {out_txt or 'exit ' + str(proc.returncode)}. {hint}".strip())
    res: dict = {"ok": True, "transport": "adb_input", "elapsed_ms": round((time.perf_counter() - t0) * 1000, 1)}
    if name == "aib_gesture_swipe":
        res["started"] = True
    return res


def _install_failure_hint(out_txt: str, serial: str, pkg: str = "") -> str:
    if "INSTALL_FAILED_USER_RESTRICTED" in out_txt:
        mfr = _get_device_prop(serial, "ro.product.manufacturer")
        return get_oem_install_hint(mfr)
    if "INSTALL_FAILED_UPDATE_INCOMPATIBLE" in out_txt or "INSTALL_PARSE_FAILED_INCONSISTENT_CERTIFICATES" in out_txt:
        target = pkg or "<package_name>"
        return f"Existing install uses a different signing key. Run `adb uninstall {target}` and retry."
    if "INSTALL_FAILED_TEST_ONLY" in out_txt:
        return "APK has android:testOnly=true. Remove it from AndroidManifest or install with `adb install -t`."
    if "INSTALL_FAILED_INSUFFICIENT_STORAGE" in out_txt:
        return "Device storage is full; free space on the phone/emulator and retry."
    if "INSTALL_FAILED_OLDER_SDK" in out_txt:
        return "Device Android version is below the APK's minSdk."
    if "INSTALL_FAILED_NO_MATCHING_ABIS" in out_txt:
        return "APK does not include native libraries matching this device's CPU ABI (re-run without mismatched ABI filter)."
    return ""


def _find_aapt2() -> str:
    return find_sdk_tool("aapt2", ["build-tools/*/aapt2"])


def _inspect_apk_metadata(apk_path: str) -> dict:
    aapt2 = _find_aapt2()
    if not aapt2 or not os.path.isfile(apk_path):
        return {}
    try:
        out = subprocess.check_output([aapt2, "dump", "badging", apk_path], text=True, stderr=subprocess.DEVNULL, timeout=15)
        pkg_m = re.search(r"package:\s+name='([^']+)'", out)
        act_m = re.search(r"launchable-activity:\s+name='([^']+)'", out)
        res = {}
        if pkg_m:
            res["package_name"] = pkg_m.group(1)
        if act_m:
            res["launchable_activity"] = act_m.group(1)
        return res
    except Exception:
        return {}


def parse_ui_tree_xml(xml_text: str, max_nodes: int = 120, interactive_only: bool = False) -> list[dict]:
    start = xml_text.find("<?xml")
    if start < 0:
        start = xml_text.find("<hierarchy")
    if start < 0:
        raise ValueError("No valid UI hierarchy XML returned by uiautomator")
    end = xml_text.rfind("</hierarchy>")
    clean_xml = xml_text[start : end + len("</hierarchy>")] if end >= 0 else xml_text[start:]

    root = ET.fromstring(clean_xml)
    nodes: list[dict] = []
    for elem in root.iter("node"):
        if len(nodes) >= max_nodes:
            break
        text = (elem.attrib.get("text") or "").strip()
        desc = (elem.attrib.get("content-desc") or "").strip()
        res_id = (elem.attrib.get("resource-id") or "").strip()
        cls = (elem.attrib.get("class") or "").split(".")[-1]
        clickable = elem.attrib.get("clickable") == "true"
        scrollable = elem.attrib.get("scrollable") == "true"
        enabled = elem.attrib.get("enabled", "true") == "true"
        bounds_str = elem.attrib.get("bounds") or ""

        if interactive_only and not (clickable or scrollable):
            continue
        if not interactive_only and not (text or desc or res_id or clickable or scrollable):
            continue

        m = _BOUNDS_RE.match(bounds_str)
        if not m:
            continue
        x1, y1, x2, y2 = map(int, m.groups())
        if x2 <= x1 or y2 <= y1:
            continue
        item = {
            "class": cls,
            "bounds": [x1, y1, x2, y2],
            "center": [(x1 + x2) // 2, (y1 + y2) // 2],
            "clickable": clickable,
            "scrollable": scrollable,
            "enabled": enabled,
        }
        if text:
            item["text"] = text
        if desc:
            item["desc"] = desc
        if res_id:
            item["res_id"] = res_id.split("/")[-1]
        nodes.append(item)
    return nodes


def handle_dev_tool(name: str, args: dict) -> dict:
    if name == "aib_env_doctor":
        aib_doctor = _script("aib_doctor")
        return aib_doctor.run_doctor(
            skip_network=bool(args.get("skip_network", False)),
            auto_fix=bool(args.get("auto_fix", False)),
            clean_daemons=bool(args.get("clean_daemons", False)),
        )

    if name == "aib_speedup":
        aib_speedup = _script("aib_speedup")
        pdir = Path(os.path.expanduser(str(args["project_dir"]))).resolve()
        if bool(args.get("apply", False)):
            return aib_speedup.apply_safe_fixes(pdir)
        return aib_speedup.analyze_project(pdir)

    if name == "aib_run":
        t0 = time.perf_counter()
        proj = os.path.abspath(os.path.expanduser(str(args["project_dir"])))
        serial = validate_serial(str(args.get("serial", "")))
        task = str(args.get("task", "assembleDebug")).strip() or "assembleDebug"
        skip_build = bool(args.get("skip_build", False))
        apk_path = str(args.get("apk_path", "")).strip()
        abi_filter = bool(args.get("abi_filter", True))
        sideloadable = bool(args.get("sideloadable", False))
        fast_deploy = bool(args.get("fast_deploy", True))
        clear_data = bool(args.get("clear_data", False))
        wait_ms = max(0, min(int(args.get("wait_ms", 800)), 10000))
        deep_link = str(args.get("deep_link", "")).strip()
        pkg = str(args.get("package_name", "")).strip()
        act = str(args.get("activity", "")).strip()
        include_screenshot = bool(args.get("include_screenshot", True))
        return_image = bool(args.get("return_image", True))
        save_screenshot = str(args.get("save_screenshot", "")).strip()
        include_ui_tree = bool(args.get("include_ui_tree", False))
        assert_ui_contains = [str(x) for x in (args.get("assert_ui_contains") or []) if str(x).strip()]
        timeout_sec = int(args.get("timeout_sec", 300))

        stages: dict = {}
        abi_used = ""
        if not skip_build and not apk_path:
            extra = [str(x) for x in (args.get("extra_args") or [])]
            if abi_filter and not sideloadable and not any("android.injected.build.abi" in x for x in extra):
                detected_abi = _get_device_prop(serial, "ro.product.cpu.abi")
                if detected_abi and re.match(r"^[A-Za-z0-9_-]+$", detected_abi):
                    abi_used = detected_abi
                    extra.append(f"-Pandroid.injected.build.abi={detected_abi}")
            if "--parallel" not in extra:
                extra.append("--parallel")
            if "--build-cache" not in extra:
                extra.append("--build-cache")
            build_res = handle_dev_tool("aib_gradle_build", {
                "project_dir": proj,
                "task": task,
                "extra_args": extra,
                "timeout_sec": timeout_sec,
            })
            stages["build"] = {
                "ok": build_res["ok"],
                "elapsed_ms": build_res.get("elapsed_ms", 0),
                "error_signature": build_res.get("error_signature", ""),
                "errors": build_res.get("errors", []),
                "failed_tests": build_res.get("failed_tests", []),
            }
            if not build_res.get("ok"):
                return {
                    "ok": False,
                    "failed_stage": "build",
                    "elapsed_ms": round((time.perf_counter() - t0) * 1000, 1),
                    "abi_used": abi_used,
                    "error": build_res.get("error") or (build_res.get("errors") or ["Gradle build failed"])[-1],
                    "stages": stages,
                    "tail": build_res.get("tail", [])[-15:],
                }
            built_apks = [a["path"] for a in (build_res.get("apks") or []) if a["path"].endswith(".apk")]
            if not built_apks:
                return {
                    "ok": False,
                    "failed_stage": "build",
                    "elapsed_ms": round((time.perf_counter() - t0) * 1000, 1),
                    "error": f"Gradle task '{task}' succeeded but no .apk output was found under {proj}.",
                    "stages": stages,
                }
            apk_path = built_apks[0]
        elif apk_path:
            apk_path = os.path.abspath(os.path.expanduser(apk_path))

        if apk_path:
            inst_res = handle_dev_tool("aib_apk_install", {
                "apk_path": apk_path,
                "serial": serial,
                "replace": True,
                "grant_permissions": True,
                "fast_deploy": fast_deploy,
            })
            stages["install"] = inst_res
            if not inst_res.get("ok"):
                return {
                    "ok": False,
                    "failed_stage": "install",
                    "elapsed_ms": round((time.perf_counter() - t0) * 1000, 1),
                    "apk_path": apk_path,
                    "error": inst_res.get("output", "APK install failed"),
                    "hint": inst_res.get("hint", ""),
                    "stages": stages,
                }
            if not pkg:
                pkg = inst_res.get("package_name", "")
            if not act:
                act = inst_res.get("launchable_activity", "")

        if not pkg:
            return {
                "ok": False,
                "failed_stage": "launch",
                "elapsed_ms": round((time.perf_counter() - t0) * 1000, 1),
                "error": "Could not determine package_name (install aapt2 or pass `package_name` explicitly).",
                "stages": stages,
            }
        pkg = validate_package_name(pkg)

        # Best-effort wake screen so unrooted phones/emulators render the foreground frame
        with contextlib.suppress(Exception):
            subprocess.run(_adb_base(serial) + ["shell", "input", "keyevent", "KEYCODE_WAKEUP"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=3)

        pid = 0
        if deep_link:
            adb = _adb_base(serial)
            if clear_data:
                subprocess.run(adb + ["shell", "pm", "clear", "--user", "0", pkg], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15)
            subprocess.run(adb + ["shell", "am", "force-stop", "--user", "0", pkg], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10)
            launch_res = handle_dev_tool("aib_open_url", {"url": deep_link, "package_name": pkg, "serial": serial})
            if launch_res.get("ok"):
                for _ in range(8):
                    pr = subprocess.run(adb + ["shell", "pidof", "-s", pkg], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, timeout=4)
                    if pr.stdout.strip().isdigit():
                        pid = int(pr.stdout.strip())
                        break
                    time.sleep(0.12)
                launch_res["pid"] = pid
        else:
            launch_res = handle_dev_tool("aib_app_launch", {
                "package_name": pkg,
                "activity": act,
                "clear_data": clear_data,
                "force_stop": True,
                "serial": serial,
            })
            pid = int(launch_res.get("pid", 0))
        stages["launch"] = launch_res
        if not launch_res.get("ok"):
            return {
                "ok": False,
                "failed_stage": "launch",
                "elapsed_ms": round((time.perf_counter() - t0) * 1000, 1),
                "package_name": pkg,
                "error": launch_res.get("output", "App launch failed"),
                "stages": stages,
            }

        if wait_ms > 0:
            time.sleep(wait_ms / 1000.0)

        log_res: dict = {}
        try:
            log_res = handle_dev_tool("aib_logcat_tail", {"package_name": pkg, "pid": pid, "level": "E", "lines": 25, "serial": serial})
        except Exception as e:
            log_res = {"ok": False, "error": str(e)}
        stages["logcat"] = log_res

        img_part = None
        if include_screenshot:
            try:
                sc_res = handle_dev_tool("aib_screenshot", {
                    "full_res": True,
                    "return_image": return_image,
                    "save_path": save_screenshot,
                    "serial": serial,
                })
                mcp_c = sc_res.pop("_mcp_content", None)
                if mcp_c and mcp_c[0].get("type") == "image":
                    img_part = mcp_c[0]
                stages["screenshot"] = sc_res
            except Exception as e:
                stages["screenshot"] = {"ok": False, "error": str(e)}

        if include_ui_tree or assert_ui_contains:
            try:
                stages["ui_tree"] = handle_dev_tool("aib_ui_tree", {
                    "serial": serial,
                    "interactive_only": not bool(assert_ui_contains),
                    "max_nodes": 200 if assert_ui_contains else 80,
                })
            except Exception as e:
                stages["ui_tree"] = {"ok": False, "error": str(e)}

        missing_ui_texts: list[str] = []
        if assert_ui_contains:
            ui_tree_res = stages.get("ui_tree") or {}
            if not ui_tree_res.get("ok"):
                missing_ui_texts = list(assert_ui_contains)
            else:
                hay = "\n".join(
                    f"{n.get('text', '')}\n{n.get('desc', '')}"
                    for n in (ui_tree_res.get("nodes") or [])
                ).lower()
                missing_ui_texts = [needle for needle in assert_ui_contains if needle.lower() not in hay]

        has_crash = bool(log_res.get("has_crash", False))
        has_anr = bool(log_res.get("has_anr", False))
        summary = {
            "ok": not (has_crash or has_anr or missing_ui_texts),
            "elapsed_ms": round((time.perf_counter() - t0) * 1000, 1),
            "abi_used": abi_used,
            "sideloadable_build": sideloadable,
            "apk_path": apk_path,
            "package_name": pkg,
            "pid": pid,
            "deep_link": deep_link,
            "has_crash": has_crash,
            "has_anr": has_anr,
            "stages": stages,
        }
        if has_crash or has_anr:
            summary["failed_stage"] = "runtime"
            summary["error"] = "Crash or ANR detected in logcat after launch; see stages.logcat.lines."
        elif missing_ui_texts:
            summary["failed_stage"] = "assert_ui"
            summary["missing_ui_texts"] = missing_ui_texts
            summary["error"] = f"UI assertion failed: missing {missing_ui_texts}"
        if img_part is not None:
            summary["_mcp_content"] = [img_part, {"type": "text", "text": json.dumps(summary, ensure_ascii=False)}]
        return summary

    if name == "aib_apk_audit":
        aib_apk_check = _script("aib_apk_check")
        art = Path(os.path.expanduser(str(args["artifact_path"]))).resolve()
        return aib_apk_check.audit_apk(art)

    if name == "aib_vm_manage":
        aib_vm = _script("aib_vm")
        return aib_vm.dispatch(str(args["action"]), args)

    if name == "aib_oss_catalog":
        aib_catalog = _script("aib_catalog")
        action = str(args["action"])
        if action == "list":
            return aib_catalog.list_libraries(
                category=str(args.get("category", "")),
                kmp_only=bool(args.get("kmp_only", False)),
                safe_16kb_only=bool(args.get("safe_16kb_only", False)),
                ecosystem=str(args.get("ecosystem", "")),
            )
        if action == "search":
            return aib_catalog.list_libraries(
                category=str(args.get("category", "")),
                query=str(args.get("query", "")),
                kmp_only=bool(args.get("kmp_only", False)),
                safe_16kb_only=bool(args.get("safe_16kb_only", False)),
                ecosystem=str(args.get("ecosystem", "")),
            )
        if action == "recommend":
            return aib_catalog.recommend_for_prompt(
                prompt=str(args.get("prompt", "")),
                max_libs=int(args.get("max_libs", 12)),
            )
        if action == "install":
            pdir = Path(os.path.expanduser(str(args["project_dir"]))).resolve()
            return aib_catalog.install_into_project(
                project_dir=pdir,
                packs=list(args.get("packs") or []),
                libs=list(args.get("libs") or []),
                write_starters=bool(args.get("write_starters", True)),
                module=str(args.get("module", "")),
            )
        if action == "inspect":
            pdir = Path(os.path.expanduser(str(args["project_dir"]))).resolve()
            return aib_catalog.inspect_project(pdir)
        raise ValueError(f"Unknown aib_oss_catalog action: {action}")

    if name == "aib_assets_gen":
        aib_assets = _script("aib_assets")
        pdir = Path(os.path.expanduser(str(args["project_dir"]))).resolve()
        return aib_assets.generate_into_project(
            project_dir=pdir,
            include_sfx=bool(args.get("include_sfx", True)),
            include_shaders=bool(args.get("include_shaders", True)),
            overwrite=bool(args.get("overwrite", True)),
        )

    if name == "aib_perf_probe":
        aib_perf = _script("aib_perf")
        return aib_perf.run_perf_probe(
            package_name=validate_package_name(str(args["package_name"])),
            activity=validate_activity(str(args.get("activity", ""))),
            serial=validate_serial(str(args.get("serial", ""))),
            measure_cold_start=bool(args.get("measure_cold_start", False)),
            reset_stats=bool(args.get("reset_stats", False)),
        )

    if name == "aib_ui_diff":
        aib_perf = _script("aib_perf")
        out_diff = Path(os.path.expanduser(str(args["out_diff_ppm"]))).resolve() if args.get("out_diff_ppm") else None
        return aib_perf.compute_ui_diff(
            before_path=Path(os.path.expanduser(str(args["before_path"]))).resolve(),
            after_path=Path(os.path.expanduser(str(args["after_path"]))).resolve(),
            threshold=int(args.get("threshold", 12)),
            out_diff_ppm=out_diff,
        )

    if name == "aib_project_scaffold":
        aib_scaffold = _script("aib_scaffold")
        return aib_scaffold.scaffold_project(
            app_name=str(args["app_name"]),
            package_name=str(args["package_name"]),
            out_dir=Path(os.path.expanduser(str(args["out_dir"]))).resolve(),
            profile_name=str(args.get("profile", "auto")),
            china_mirror=bool(args.get("china_mirror", False)),
            bootstrap_wrapper=bool(args.get("bootstrap_wrapper", True)),
            packs=list(args.get("packs") or []) or None,
            libs=list(args.get("libs") or []) or None,
            with_rust_jni=bool(args.get("with_rust_jni", False)),
            force=bool(args.get("force", False)),
        )

    if name == "aib_security_audit":
        aib_security_audit = _script("aib_security_audit")
        pdir = Path(os.path.expanduser(str(args["project_dir"]))).resolve()
        if not pdir.is_dir():
            raise ValueError(f"project_dir does not exist: {pdir}")
        return aib_security_audit.audit_project(pdir)

    if name == "aib_gradle_build":
        proj = os.path.abspath(os.path.expanduser(args["project_dir"]))
        if not os.path.isdir(proj):
            raise ValueError(f"project_dir does not exist: {proj}")
        task = str(args.get("task", "assembleDebug")).strip() or "assembleDebug"
        extra = [str(x) for x in (args.get("extra_args") or [])]
        timeout_sec = int(args.get("timeout_sec", 300))

        gradlew_name = "gradlew.bat" if os.name == "nt" else "gradlew"
        gradlew = os.path.join(proj, gradlew_name)
        if os.path.isfile(gradlew):
            if os.name != "nt":
                os.chmod(gradlew, os.stat(gradlew).st_mode | 0o111)
            cmd = [gradlew, task, "--console=plain", *extra]
        else:
            gradle_bin = shutil.which("gradle")
            if not gradle_bin:
                raise RuntimeError("Neither ./gradlew nor system gradle found in project_dir/PATH")
            cmd = [gradle_bin, task, "--console=plain", *extra]

        aib_doctor = None
        with contextlib.suppress(Exception):
            aib_doctor = _script("aib_doctor")

        if args.get("clean_stale_daemons", False) and aib_doctor:
            with contextlib.suppress(Exception):
                aib_doctor.detect_gradle_daemons(clean=True)

        env = dict(os.environ)
        if aib_doctor:
            with contextlib.suppress(Exception):
                cur_java = env.get("JAVA_HOME", "")
                cur_major, _, cur_javac = aib_doctor._probe_jdk_home(cur_java) if cur_java else (0, "", False)
                if not (cur_javac and cur_major >= 17):
                    best_jdk = aib_doctor.find_best_full_jdk()
                    if best_jdk.get("home"):
                        env["JAVA_HOME"] = best_jdk["home"]
                        env["PATH"] = os.path.join(best_jdk["home"], "bin") + os.pathsep + env.get("PATH", "")

        t0 = time.perf_counter()
        try:
            proc = subprocess.run(cmd, cwd=proj, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=timeout_sec)
        except subprocess.TimeoutExpired as te:
            tail_txt = (te.stdout or "").splitlines()[-30:] if isinstance(te.stdout, str) else []
            return {
                "ok": False,
                "exit_code": -1,
                "timed_out": True,
                "elapsed_ms": round((time.perf_counter() - t0) * 1000, 1),
                "command": cmd,
                "error": f"Gradle build timed out after {timeout_sec}s",
                "tail": tail_txt,
            }
        elapsed_ms = round((time.perf_counter() - t0) * 1000, 1)
        lines = proc.stdout.splitlines()
        err_lines = [
            ln for ln in lines
            if ln.startswith("e: ") or any(k in ln for k in ("error:", "FAILURE:", "Exception:", "What went wrong:", "> Compilation error"))
        ][-40:]
        norm_err = "\n".join(re.sub(r"0x[0-9a-fA-F]+|\d{2}:\d{2}:\d{2}", "<X>", ln) for ln in err_lines[:10])
        err_sig = hashlib.sha1(norm_err.encode("utf-8", errors="ignore")).hexdigest()[:12] if (proc.returncode != 0 and err_lines) else ""
        daemon_info = {}
        if aib_doctor:
            with contextlib.suppress(Exception):
                daemon_info = aib_doctor.detect_gradle_daemons(clean=False)

        apks = []
        if proc.returncode == 0:
            for root_dir, dirs, files in os.walk(proj):
                dirs[:] = [d for d in dirs if d not in (".git", ".gradle", ".idea")]
                for fn in files:
                    if fn.endswith((".apk", ".aab")):
                        full = os.path.join(root_dir, fn)
                        st = os.stat(full)
                        apks.append({"path": full, "size_bytes": st.st_size, "mtime": round(st.st_mtime, 1)})
            apks.sort(key=lambda x: x["mtime"], reverse=True)

        failed_tests: list[dict] = []
        if proc.returncode != 0 and "test" in task.lower():
            for root_dir, dirs, files in os.walk(proj):
                dirs[:] = [d for d in dirs if d not in (".git", ".gradle", ".idea")]
                if "test-results" not in root_dir:
                    continue
                for fn in sorted(files):
                    if not (fn.startswith("TEST-") and fn.endswith(".xml")):
                        continue
                    with contextlib.suppress(Exception):
                        troot = ET.parse(os.path.join(root_dir, fn)).getroot()
                        for tc in troot.iter("testcase"):
                            fail = tc.find("failure")
                            if fail is None:
                                fail = tc.find("error")
                            if fail is not None:
                                failed_tests.append({
                                    "classname": tc.attrib.get("classname", ""),
                                    "name": tc.attrib.get("name", ""),
                                    "message": (fail.attrib.get("message") or (fail.text or "").strip())[:300],
                                })
                                if len(failed_tests) >= 20:
                                    break
                if len(failed_tests) >= 20:
                    break

        return {
            "ok": proc.returncode == 0,
            "exit_code": proc.returncode,
            "elapsed_ms": elapsed_ms,
            "command": cmd,
            "apks": apks[:8],
            "errors": err_lines,
            "failed_tests": failed_tests,
            "error_signature": err_sig,
            "gradle_daemons": {"count": daemon_info.get("daemon_count", 0), "total_rss_mb": daemon_info.get("total_rss_mb", 0.0), "status": daemon_info.get("status", "ok")},
            "tail": lines[-30:],
        }

    if name == "aib_apk_install":
        apk_path = os.path.abspath(os.path.expanduser(args["apk_path"]))
        if not os.path.isfile(apk_path):
            raise ValueError(f"APK not found: {apk_path}")
        serial = validate_serial(str(args.get("serial", "")))
        replace = bool(args.get("replace", True))
        grant = bool(args.get("grant_permissions", True))
        allow_test_only = bool(args.get("allow_test_only", True))
        want_fast = bool(args.get("fast_deploy", True)) and replace
        timeout_sec = max(5, int(args.get("timeout_sec", 90)))
        fallback_push_download = bool(args.get("fallback_push_download", False))

        def _build_install_cmd(use_fast: bool) -> list[str]:
            c = _adb_base(serial) + ["install"]
            if replace:
                c.append("-r")
            if allow_test_only:
                c.append("-t")
            if grant:
                c.append("-g")
            if use_fast:
                c.append("--fastdeploy")
            c.append(apk_path)
            return c

        t0 = time.perf_counter()
        used_fast = want_fast
        timed_out = False
        exit_code = -1
        out_txt = ""
        try:
            proc = subprocess.run(_build_install_cmd(used_fast), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=timeout_sec)
            exit_code = proc.returncode
            out_txt = (proc.stdout or "").strip()
            if used_fast and not (exit_code == 0 and "Success" in out_txt) and "INSTALL_FAILED_" not in out_txt:
                # Older adb or devices without fastdeploy support: retry transparently with standard install
                used_fast = False
                proc = subprocess.run(_build_install_cmd(False), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=timeout_sec)
                exit_code = proc.returncode
                out_txt = (proc.stdout or "").strip()
        except subprocess.TimeoutExpired:
            timed_out = True
            exit_code = -1
            out_txt = f"adb install timed out after {timeout_sec}s (user confirmation prompt may be waiting on screen)."

        ok = (not timed_out) and exit_code == 0 and ("Success" in out_txt)
        meta = _inspect_apk_metadata(apk_path)
        out: dict = {
            "ok": ok,
            "exit_code": exit_code,
            "timed_out": timed_out,
            "fast_deploy_used": used_fast and ok,
            "elapsed_ms": round((time.perf_counter() - t0) * 1000, 1),
            "output": out_txt,
            "apk_path": apk_path,
        }
        out.update(meta)
        if not ok:
            hint = _install_failure_hint(out_txt, serial, meta.get("package_name", ""))
            if not hint and timed_out:
                mfr = _get_device_prop(serial, "ro.product.manufacturer")
                hint = get_oem_install_hint(mfr)
            if hint:
                out["hint"] = hint
            if fallback_push_download and (timed_out or "INSTALL_FAILED_USER_RESTRICTED" in out_txt):
                remote_path = f"/sdcard/Download/{os.path.basename(apk_path)}"
                try:
                    push_proc = subprocess.run(
                        _adb_base(serial) + ["push", apk_path, remote_path],
                        stdout=subprocess.PIPE,
                        stderr=subprocess.STDOUT,
                        text=True,
                        timeout=60,
                    )
                    if push_proc.returncode == 0:
                        out["fallback_pushed_path"] = remote_path
                except Exception:
                    pass
        return out

    if name == "aib_app_launch":
        pkg = validate_package_name(str(args["package_name"]))
        act = validate_activity(str(args.get("activity", "")))
        serial = validate_serial(str(args.get("serial", "")))
        adb = _adb_base(serial)

        if args.get("clear_data", False):
            subprocess.run(adb + ["shell", "pm", "clear", "--user", "0", pkg], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15)
        if args.get("force_stop", False):
            subprocess.run(adb + ["shell", "am", "force-stop", "--user", "0", pkg], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15)

        t0 = time.perf_counter()
        if act:
            comp = act if "/" in act else f"{pkg}/{act}"
            proc = subprocess.run(adb + ["shell", "am", "start", "-W", "-n", comp], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=30)
        else:
            proc = subprocess.run(
                adb + ["shell", "monkey", "-p", pkg, "-c", "android.intent.category.LAUNCHER", "1"],
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=30,
            )

        out_txt = proc.stdout.strip()
        launch_failed = any(
            marker in out_txt
            for marker in ("Error type ", "Error:", "Exception occurred", "monkey aborted", "No activities found")
        )
        pid = 0
        if proc.returncode == 0 and not launch_failed:
            for _ in range(10):
                p_res = subprocess.run(adb + ["shell", "pidof", "-s", pkg], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, timeout=5)
                txt = p_res.stdout.strip()
                if txt.isdigit():
                    pid = int(txt)
                    break
                time.sleep(0.15)

        return {
            "ok": proc.returncode == 0 and not launch_failed,
            "package_name": pkg,
            "pid": pid,
            "elapsed_ms": round((time.perf_counter() - t0) * 1000, 1),
            "output": out_txt[-400:],
        }

    if name == "aib_logcat_tail":
        serial = validate_serial(str(args.get("serial", "")))
        raw_pkg = str(args.get("package_name", "")).strip()
        pkg = validate_package_name(raw_pkg) if raw_pkg else ""
        pid = int(args.get("pid", 0))
        level = str(args.get("level", "E")).strip().upper()[:1] or "E"
        if level not in ("V", "D", "I", "W", "E", "F"):
            level = "E"
        max_lines = max(1, min(int(args.get("lines", 80)), 400))
        adb = _adb_base(serial)

        if pkg and pid <= 0:
            p_res = subprocess.run(adb + ["shell", "pidof", "-s", pkg], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, timeout=5)
            if p_res.stdout.strip().isdigit():
                pid = int(p_res.stdout.strip())

        cmd = adb + ["logcat", "-d", "-v", "threadtime", f"*:{level}"]
        if pid > 0:
            cmd = adb + ["logcat", "-d", "-v", "threadtime", f"--pid={pid}", f"*:{level}"]
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace", timeout=20)
        raw_lines = proc.stdout.splitlines()

        if pkg and pid <= 0:
            filtered = [ln for ln in raw_lines if pkg in ln or "FATAL EXCEPTION" in ln or "ANR in" in ln or "AndroidRuntime" in ln]
        else:
            filtered = raw_lines

        tail = filtered[-max_lines:]
        joined = "\n".join(tail)
        if args.get("clear_after", False):
            subprocess.run(adb + ["logcat", "-c"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10)
        return {
            "ok": proc.returncode == 0,
            "pid": pid,
            "level": level,
            "count": len(tail),
            "has_crash": ("FATAL EXCEPTION" in joined) or ("Fatal signal" in joined),
            "has_anr": "ANR in " in joined,
            "lines": tail,
        }

    if name == "aib_ui_tree":
        serial = str(args.get("serial", ""))
        max_nodes = max(1, min(int(args.get("max_nodes", 120)), 500))
        interactive_only = bool(args.get("interactive_only", False))
        adb = _adb_base(serial)

        t0 = time.perf_counter()
        proc = subprocess.run(adb + ["exec-out", "uiautomator", "dump", "/dev/tty"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, errors="replace", timeout=20)
        xml_text = proc.stdout
        if "<hierarchy" not in xml_text:
            remote_tmp = "/data/local/tmp/aib_window_dump.xml"
            dump_err = ""
            try:
                for extra_flag in ([], ["--compressed"]):
                    dp = subprocess.run(adb + ["shell", "uiautomator", "dump", *extra_flag, remote_tmp], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=20)
                    p2 = subprocess.run(adb + ["exec-out", "cat", remote_tmp], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, errors="replace", timeout=10)
                    if "<hierarchy" in p2.stdout:
                        xml_text = p2.stdout
                        break
                    dump_err = dp.stdout.strip()
            finally:
                with contextlib.suppress(Exception):
                    subprocess.run(adb + ["shell", "rm", "-f", remote_tmp], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)
            if "<hierarchy" not in xml_text and "idle state" in dump_err.lower():
                raise RuntimeError(
                    "uiautomator could not reach idle state (likely an active infinite animation such as Lottie or auroraMeshBackground). "
                    "Use `aib_screenshot` or temporarily run `adb shell settings put global animator_duration_scale 0`."
                )

        nodes = parse_ui_tree_xml(xml_text, max_nodes=max_nodes, interactive_only=interactive_only)
        return {
            "ok": True,
            "elapsed_ms": round((time.perf_counter() - t0) * 1000, 1),
            "node_count": len(nodes),
            "nodes": nodes,
        }

    if name == "aib_devices":
        res = list_connected_devices(diagnose=bool(args.get("diagnose", False)))
        if res.get("ok") and res.get("count", 0) == 0:
            res["hint"] = "No devices attached. Plug in an unrooted phone via USB Debugging, start an AVD with `aib_vm_manage`, or run `aibridge pair <ip:port> <code>` for Wi-Fi debugging."
        return res

    if name == "aib_input_text":
        text = str(args["text"])
        if not text:
            raise ValueError("text must be non-empty")
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in text):
            raise ValueError("text cannot contain control characters; use `aib_keyevent` for ENTER/TAB/DEL.")
        if not text.isascii():
            raise ValueError("Android `adb shell input text` supports ASCII only; install ADBKeyboard IME or paste via clipboard for non-ASCII/CJK text.")
        serial = validate_serial(str(args.get("serial", "")))
        adb = _adb_base(serial)
        # Android `input text` expands `%s` to space and passes literal `%` through (does not unescape `%%`).
        escaped = text.replace(" ", "%s")
        proc = subprocess.run(adb + ["shell", f"input text {shlex.quote(escaped)}"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=15)
        if args.get("press_enter", False) and proc.returncode == 0:
            subprocess.run(adb + ["shell", "input", "keyevent", "KEYCODE_ENTER"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10)
        return {"ok": proc.returncode == 0, "length": len(text), "output": proc.stdout.strip()}

    if name == "aib_keyevent":
        raw_key = str(args["key"]).strip().upper()
        serial = validate_serial(str(args.get("serial", "")))
        if raw_key.isdigit():
            code = raw_key
        elif raw_key in _KEYEVENT_MAP:
            code = _KEYEVENT_MAP[raw_key]
        elif re.match(r"^KEYCODE_[A-Z0-9_]+$", raw_key):
            code = raw_key
        else:
            raise ValueError(f"Unsupported key {args['key']!r}. Use a numeric keycode, KEYCODE_*, or one of: {sorted(_KEYEVENT_MAP)}")
        adb = _adb_base(serial)
        proc = subprocess.run(adb + ["shell", "input", "keyevent", code], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=10)
        return {"ok": proc.returncode == 0, "key": code, "output": proc.stdout.strip()}

    if name == "aib_screenshot":
        serial = validate_serial(str(args.get("serial", "")))
        full_res = bool(args.get("full_res", True))
        return_image = bool(args.get("return_image", True))
        save_path = str(args.get("save_path", "")).strip()
        t0 = time.perf_counter()
        png_bytes = b""
        w = h = 0
        source = ""
        if not full_res:
            try:
                with contextlib.redirect_stdout(sys.stderr):
                    with AIBridgeClient(serial=serial) as tmp_cli:
                        meta, raw = tmp_cli.frame_grab(0)
                if raw:
                    w, h = int(meta["width"]), int(meta["height"])
                    png_bytes = rgb565_to_png(raw, w, h)
                    source = "agent_rgb565_png"
            except Exception:
                # Unrooted ROMs that restrict VirtualDisplay/app_process fall back seamlessly to screencap
                png_bytes = b""
        if not png_bytes:
            adb = _adb_base(serial)
            proc = subprocess.run(adb + ["exec-out", "screencap", "-p"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=20)
            if proc.returncode != 0 or len(proc.stdout) < 24 or not proc.stdout.startswith(b"\x89PNG\r\n\x1a\n"):
                raise RuntimeError(f"screencap failed: {proc.stderr.decode('utf-8', errors='replace').strip()}")
            png_bytes = proc.stdout
            w, h = struct.unpack(">II", png_bytes[16:24])
            source = "adb_screencap_png"
        saved = ""
        if save_path:
            dst = Path(os.path.expanduser(save_path)).resolve()
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(png_bytes)
            saved = str(dst)
        info = {
            "ok": True,
            "width": w,
            "height": h,
            "bytes": len(png_bytes),
            "source": source,
            "elapsed_ms": round((time.perf_counter() - t0) * 1000, 1),
            "saved_path": saved,
        }
        if return_image:
            info["_mcp_content"] = [
                {"type": "image", "data": base64.b64encode(png_bytes).decode("ascii"), "mimeType": "image/png"},
                {"type": "text", "text": json.dumps(info, ensure_ascii=False)},
            ]
        return info

    if name == "aib_open_url":
        url = str(args["url"]).strip()
        if not _URL_RE.match(url):
            raise ValueError(f"Invalid URL / deep link: {url!r} (expected e.g. https://example.com or myapp://home)")
        serial = validate_serial(str(args.get("serial", "")))
        pkg_raw = str(args.get("package_name", "")).strip()
        pkg_part = f" {validate_package_name(pkg_raw)}" if pkg_raw else ""
        adb = _adb_base(serial)
        proc = subprocess.run(
            adb + ["shell", f"am start -W -a android.intent.action.VIEW -d {shlex.quote(url)}{pkg_part}"],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=20,
        )
        out_txt = proc.stdout.strip()
        failed = any(m in out_txt for m in ("Error type ", "Error:", "Exception occurred"))
        return {"ok": proc.returncode == 0 and not failed, "url": url, "output": out_txt[-400:]}

    raise ValueError(f"Unknown dev tool: {name}")


TOOLS = [
    {"name": "aib_sysinfo", "description": "Get AIBridge status & active 4-edition backend (Kernel / Root / Virtual / Lite, OEM hints, features, uptime).", "inputSchema": {"type": "object", "properties": {}}},
    {"name": "aib_tap", "description": "Low-latency touchscreen tap (0.3ms in Tier 1 kernel mode; direct InputManager in Tier 2/3).", "inputSchema": {"type": "object", "properties": {"x": {"type": "integer"}, "y": {"type": "integer"}, "hold_ms": {"type": "number", "default": 5}}, "required": ["x", "y"]}},
    {"name": "aib_mem_read", "description": "Cross-process memory read from target PID (ptrace-less in Tier 1; /proc/mem in Tier 2).", "inputSchema": {"type": "object", "properties": {"pid": {"type": "integer"}, "addr": {"type": "string"}, "length": {"type": "integer"}}, "required": ["pid", "addr", "length"]}},
    {"name": "aib_mem_patch", "description": "Cross-process memory write or live .text code hot-patch.", "inputSchema": {"type": "object", "properties": {"pid": {"type": "integer"}, "addr": {"type": "string"}, "hex_bytes": {"type": "string"}, "exec_patch": {"type": "boolean", "default": True}}, "required": ["pid", "addr", "hex_bytes"]}},
    {"name": "aib_time_freeze", "description": "EL1 freeze target app and pause its perceived monotonic clock (Tier 1).", "inputSchema": {"type": "object", "properties": {"pid": {"type": "integer"}}, "required": ["pid"]}},
    {"name": "aib_time_resume", "description": "Resume frozen target app with 0ms perceived elapsed time (Tier 1).", "inputSchema": {"type": "object", "properties": {"pid": {"type": "integer"}}, "required": ["pid"]}},
    {"name": "aib_time_scale", "description": "Set target app time dilation multiplier, e.g. 10.0 (Tier 1).", "inputSchema": {"type": "object", "properties": {"pid": {"type": "integer"}, "scale": {"type": "number"}}, "required": ["pid", "scale"]}},
    {"name": "aib_snap_create", "description": "Create millisecond process memory+register snapshot (CoW in Tier 1; /proc/mem in Tier 2).", "inputSchema": {"type": "object", "properties": {"pid": {"type": "integer"}, "snap_id": {"type": "integer", "default": 0}}, "required": ["pid"]}},
    {"name": "aib_snap_restore", "description": "Time-travel rollback process memory (+optional regs) to saved snapshot.", "inputSchema": {"type": "object", "properties": {"pid": {"type": "integer"}, "snap_id": {"type": "integer", "default": 0}, "with_regs": {"type": "boolean", "default": False}}, "required": ["pid"]}},
    {"name": "aib_telem_subscribe", "description": "Enable/disable kernel Binder AIDL & crash signal radar (Tier 1).", "inputSchema": {"type": "object", "properties": {"filter_pid": {"type": "integer", "default": 0}, "binder": {"type": "boolean", "default": True}, "crash": {"type": "boolean", "default": True}, "async_push": {"type": "boolean", "default": True}}}},
    {"name": "aib_telem_poll", "description": "Poll captured kernel Binder AIDL & fatal crash events (Tier 1).", "inputSchema": {"type": "object", "properties": {}}},
    {"name": "aib_fs_push", "description": "High-speed file push (EP2 DMA in Tier 1; persistent socket in Tier 2/3, up to 60 MiB).", "inputSchema": {"type": "object", "properties": {"local_path": {"type": "string"}, "remote_path": {"type": "string"}}, "required": ["local_path", "remote_path"]}},
    {"name": "aib_fs_pull", "description": "High-speed file pull (EP2 DMA in Tier 1; persistent socket in Tier 2/3). max_bytes=0 pulls the full file (up to 32 MiB in universal agent mode).", "inputSchema": {"type": "object", "properties": {"remote_path": {"type": "string"}, "local_path": {"type": "string"}, "max_bytes": {"type": "integer", "default": 0}}, "required": ["remote_path", "local_path"]}},
    {"name": "aib_frame_grab", "description": "Grab latest screen frame (~8ms RGB565 in Tier 1, 0 bytes if unchanged via since_seq); optionally save PPM to save_ppm_path.", "inputSchema": {"type": "object", "properties": {"since_seq": {"type": "integer", "default": 0}, "save_ppm_path": {"type": "string"}}}},
    {"name": "aib_reflex_arm", "description": "Arm on-device visual reflex: wait for ROI RGB or 4x4 grid template match and auto-tap with zero host polling.", "inputSchema": {"type": "object", "properties": {"x": {"type": "integer"}, "y": {"type": "integer"}, "w": {"type": "integer"}, "h": {"type": "integer"}, "r": {"type": "integer"}, "g": {"type": "integer"}, "b": {"type": "integer"}, "tolerance": {"type": "integer", "default": 15}, "tap_x": {"type": "integer"}, "tap_y": {"type": "integer"}, "grid_hex": {"type": "string"}, "async_push": {"type": "boolean", "default": True}, "disarm": {"type": "boolean", "default": False}}}},
    {"name": "aib_reflex_status", "description": "Query on-device visual reflex status (armed, triggered, frames_scanned, last_rgb, last_mad).", "inputSchema": {"type": "object", "properties": {}}},
    {"name": "aib_reflex_capture_template", "description": "Capture 4x4 spatial luminance/chroma grid template from live ROI for structural icon/text matching.", "inputSchema": {"type": "object", "properties": {"x": {"type": "integer"}, "y": {"type": "integer"}, "w": {"type": "integer"}, "h": {"type": "integer"}}, "required": ["x", "y", "w", "h"]}},
    {"name": "aib_gesture_swipe", "description": "Smooth quadratic Bezier swipe or drag-and-drop (500Hz hrtimer in Tier 1).", "inputSchema": {"type": "object", "properties": {"x0": {"type": "integer"}, "y0": {"type": "integer"}, "x1": {"type": "integer"}, "y1": {"type": "integer"}, "cx": {"type": "integer", "default": -1}, "cy": {"type": "integer", "default": -1}, "duration_ms": {"type": "integer", "default": 250}, "hold_end_ms": {"type": "integer", "default": 0}}, "required": ["x0", "y0", "x1", "y1"]}},
    {"name": "aib_gesture_pinch", "description": "Simultaneous 2-finger pinch/zoom gesture (500Hz hrtimer in Tier 1).", "inputSchema": {"type": "object", "properties": {"f0_x0": {"type": "integer"}, "f0_y0": {"type": "integer"}, "f0_x1": {"type": "integer"}, "f0_y1": {"type": "integer"}, "f1_x0": {"type": "integer"}, "f1_y0": {"type": "integer"}, "f1_x1": {"type": "integer"}, "f1_y1": {"type": "integer"}, "duration_ms": {"type": "integer", "default": 300}}, "required": ["f0_x0", "f0_y0", "f0_x1", "f0_y1", "f1_x0", "f1_y0", "f1_x1", "f1_y1"]}},
    {"name": "aib_fs_stat", "description": "Exact file stat (exists, size, mode, mtime_ns) with FBE support.", "inputSchema": {"type": "object", "properties": {"remote_path": {"type": "string"}}, "required": ["remote_path"]}},
    {"name": "aib_wait_async_event", "description": "Zero-polling wait for unsolicited push events (REFLEX_HIT, CRASH, GESTURE_DONE).", "inputSchema": {"type": "object", "properties": {"timeout_ms": {"type": "integer", "default": 3000}}}},
    {"name": "aib_display_set_size", "description": "Configure physical display width/height for resolution-independent touch scaling on any Android phone.", "inputSchema": {"type": "object", "properties": {"width": {"type": "integer"}, "height": {"type": "integer"}, "rotation": {"type": "integer", "default": 0}}, "required": ["width", "height"]}},
    {"name": "aib_gradle_build", "description": "Run a Gradle task (default assembleDebug) inside an Android project, extract concise compiler errors + loop circuit-breaker error_signature, monitor Gradle daemon RAM pile-up, and locate generated APKs/AABs.", "inputSchema": {"type": "object", "properties": {"project_dir": {"type": "string"}, "task": {"type": "string", "default": "assembleDebug"}, "extra_args": {"type": "array", "items": {"type": "string"}}, "clean_stale_daemons": {"type": "boolean", "default": False}, "timeout_sec": {"type": "integer", "default": 300}}, "required": ["project_dir"]}},
    {"name": "aib_apk_install", "description": "Install an APK onto a connected unrooted/rooted Android device (-r -t -g --fastdeploy with auto-fallback), handle OEM install timeouts with optional push to /sdcard/Download/, report package_name & launchable_activity via aapt2, and provide actionable OEM install hints.", "inputSchema": {"type": "object", "properties": {"apk_path": {"type": "string"}, "grant_permissions": {"type": "boolean", "default": True}, "replace": {"type": "boolean", "default": True}, "allow_test_only": {"type": "boolean", "default": True}, "fast_deploy": {"type": "boolean", "default": True}, "timeout_sec": {"type": "integer", "default": 90}, "fallback_push_download": {"type": "boolean", "default": False}, "serial": {"type": "string", "default": ""}}, "required": ["apk_path"]}},
    {"name": "aib_app_launch", "description": "Launch an Android app package/activity (optional clear_data or force_stop) and return its live PID.", "inputSchema": {"type": "object", "properties": {"package_name": {"type": "string"}, "activity": {"type": "string", "default": ""}, "clear_data": {"type": "boolean", "default": False}, "force_stop": {"type": "boolean", "default": False}, "serial": {"type": "string", "default": ""}}, "required": ["package_name"]}},
    {"name": "aib_logcat_tail", "description": "Fetch crash/ANR/package-filtered logcat tail for rapid runtime diagnosis without flooding context.", "inputSchema": {"type": "object", "properties": {"package_name": {"type": "string", "default": ""}, "pid": {"type": "integer", "default": 0}, "level": {"type": "string", "default": "E"}, "lines": {"type": "integer", "default": 80}, "clear_after": {"type": "boolean", "default": False}, "serial": {"type": "string", "default": ""}}}},
    {"name": "aib_ui_tree", "description": "Dump and parse Android Accessibility UI tree into compact JSON nodes with text, res_id, bounds, and center [x, y] coordinates for aib_tap.", "inputSchema": {"type": "object", "properties": {"serial": {"type": "string", "default": ""}, "max_nodes": {"type": "integer", "default": 120}, "interactive_only": {"type": "boolean", "default": False}}}},
    {"name": "aib_env_doctor", "description": "Zero-pitfall Android environment doctor: checks full JDK/javac match, Android SDK/licenses/build-tools, disk space, Gradle Daemon RAM pile-up, Maven mirror latency, and connected Android devices. Pass auto_fix=true or clean_daemons=true to self-heal.", "inputSchema": {"type": "object", "properties": {"skip_network": {"type": "boolean", "default": False}, "auto_fix": {"type": "boolean", "default": False}, "clean_daemons": {"type": "boolean", "default": False}}}},
    {"name": "aib_project_scaffold", "description": "Scaffold a 100/100 audited modern Android project (Compose + Material 3 + Edge-to-Edge + collectAsStateWithLifecycle + Android 15-17 adaptive + UDF + R8 + Golden AGP 9/8 catalog) with optional 16KB Rust JNI bridge (with_rust_jni), 2026 OSS preset packs, and individual libraries.", "inputSchema": {"type": "object", "properties": {"app_name": {"type": "string"}, "package_name": {"type": "string"}, "out_dir": {"type": "string"}, "profile": {"type": "string", "default": "auto"}, "china_mirror": {"type": "boolean", "default": False}, "bootstrap_wrapper": {"type": "boolean", "default": True}, "with_rust_jni": {"type": "boolean", "default": False}, "packs": {"type": "array", "items": {"type": "string"}}, "libs": {"type": "array", "items": {"type": "string"}}, "force": {"type": "boolean", "default": False}}, "required": ["app_name", "package_name", "out_dir"]}},
    {"name": "aib_oss_catalog", "description": "Curated 2026 Multi-Stack Open-Source Library Arsenal (112 libraries across 15 domains: Android/Compose UI, Glass, Animation, Micro-UX, Audio/Waveforms/Oboe/Vosk, Vision, Charts, Nav3/MVI, KMP, 3D Filament/SceneView, Security/Sentry & Flutter 2026) with 10 preset packs, recommender, legacy dep audit, and idempotent Gradle/ProGuard/Kotlin/SFX/AGSL injection.", "inputSchema": {"type": "object", "properties": {"action": {"type": "string", "enum": ["list", "search", "recommend", "install", "inspect"]}, "category": {"type": "string", "default": ""}, "ecosystem": {"type": "string", "default": ""}, "query": {"type": "string", "default": ""}, "prompt": {"type": "string", "default": ""}, "project_dir": {"type": "string", "default": ""}, "module": {"type": "string", "default": "", "description": "Optional Gradle module name (default: auto-detect app / composeApp / shared)."}, "packs": {"type": "array", "items": {"type": "string"}}, "libs": {"type": "array", "items": {"type": "string"}}, "kmp_only": {"type": "boolean", "default": False}, "safe_16kb_only": {"type": "boolean", "default": False}, "write_starters": {"type": "boolean", "default": True}, "max_libs": {"type": "integer", "default": 12}}, "required": ["action"]}},
    {"name": "aib_assets_gen", "description": "Generate 6 royalty-free micro-SFX .wav files (tap/toggle/pop/confirm/success/error) into app/src/main/res/raw/ and 5 Android 13+ AGSL RuntimeShader Compose modifiers (auroraMeshBackground, liquidGlowBorder, tactileRippleOverlay, frostedGrainOverlay, liquidProgressFill) with automatic Android 8-12 fallbacks.", "inputSchema": {"type": "object", "properties": {"project_dir": {"type": "string"}, "include_sfx": {"type": "boolean", "default": True}, "include_shaders": {"type": "boolean", "default": True}, "overwrite": {"type": "boolean", "default": True}}, "required": ["project_dir"]}},
    {"name": "aib_perf_probe", "description": "Quantitative Android performance probe: measures cold-start TotalTime/WaitTime ms (am start -W), parses dumpsys gfxinfo for Jank %, P50/P90/P95/P99 frame times and A+/A/B/C smoothness grade, plus live PSS memory.", "inputSchema": {"type": "object", "properties": {"package_name": {"type": "string"}, "activity": {"type": "string", "default": ""}, "serial": {"type": "string", "default": ""}, "measure_cold_start": {"type": "boolean", "default": False}, "reset_stats": {"type": "boolean", "default": False}}, "required": ["package_name"]}},
    {"name": "aib_ui_diff", "description": "Pure-Python visual regression engine: compares before/after PPM or PNG screenshots, computing block-SSIM, MAE, changed pixel %, changed bounding box, and optional magenta diff heatmap image.", "inputSchema": {"type": "object", "properties": {"before_path": {"type": "string"}, "after_path": {"type": "string"}, "threshold": {"type": "integer", "default": 12}, "out_diff_ppm": {"type": "string", "default": ""}}, "required": ["before_path", "after_path"]}},
    {"name": "aib_security_audit", "description": "Run 24-point 2026 Android production, security, perf & media audit (secrets, keystores, cleartext, exported components, SSL/WebView, Android 14-17 FGS/Edge-to-Edge/large-screen/reflection, GlobalScope/CancellationException/collectAsState, Nav2+Nav3 mix, China privacy SDK init, R8 keep rules, fake mocks, mutable UiState stability, audio/media handle leaks, IconButton accessibility, deprecated legacy deps).", "inputSchema": {"type": "object", "properties": {"project_dir": {"type": "string"}}, "required": ["project_dir"]}},
    {"name": "aib_apk_audit", "description": "Pure-Python APK/AAB binary auditor: verifies Google Play API 35+ mandatory 16KB ELF64 PT_LOAD & ZIP alignment for all 64-bit native .so libraries, DEX count, size, and scans assets for leaked keystores or API keys.", "inputSchema": {"type": "object", "properties": {"artifact_path": {"type": "string"}}, "required": ["artifact_path"]}},
    {"name": "aib_vm_manage", "description": "AIBridge Virtual Edition manager: inspect KVM/AVD/Docker readiness, create/start/stop headless Android AVDs or Docker Redroid containers, and run 1-2s full-VM snapshots (snapshot_save / snapshot_load / snapshot_list).", "inputSchema": {"type": "object", "properties": {"action": {"type": "string", "enum": ["status", "avd_list", "avd_create", "avd_start", "avd_stop", "snapshot_save", "snapshot_load", "snapshot_list", "snapshot_delete", "redroid_start", "redroid_stop"]}, "name": {"type": "string"}, "api_level": {"type": "integer", "default": 35}, "abi": {"type": "string", "default": "", "description": "Optional AVD ABI (defaults to host-native: arm64-v8a on Apple Silicon, x86_64 on x64)."}, "image_tag": {"type": "string", "default": "google_apis"}, "serial": {"type": "string", "default": "emulator-5554"}, "snapshot_tag": {"type": "string", "default": "aibridge_snap"}, "tag": {"type": "string", "description": "Deprecated alias for snapshot_tag (on snapshot_*) or image_tag (on avd_create)."}, "headless": {"type": "boolean", "default": True}, "port": {"type": "integer", "default": 5555}, "image": {"type": "string", "default": "redroid/redroid:16.0.0-latest"}, "container_name": {"type": "string", "default": "aibridge-redroid"}}, "required": ["action"]}},
    {"name": "aib_devices", "description": "List connected Android devices and emulators (serial, state, model, inferred edition). Pass diagnose=true to probe Android version, ABI, OEM touch/install toggles (for unrooted phones), and nearby Android 11-16 Wi-Fi debugging mDNS services.", "inputSchema": {"type": "object", "properties": {"diagnose": {"type": "boolean", "default": False}}}},
    {"name": "aib_input_text", "description": "Type ASCII text into the currently focused Android input field (safely shell-escaped; spaces encoded via %s).", "inputSchema": {"type": "object", "properties": {"text": {"type": "string"}, "press_enter": {"type": "boolean", "default": False}, "serial": {"type": "string", "default": ""}}, "required": ["text"]}},
    {"name": "aib_keyevent", "description": "Send an Android key event (HOME, BACK, ENTER, DEL, TAB, ESC, RECENTS, VOLUME_UP, VOLUME_DOWN, POWER, KEYCODE_*, or numeric code).", "inputSchema": {"type": "object", "properties": {"key": {"type": "string"}, "serial": {"type": "string", "default": ""}}, "required": ["key"]}},
    {"name": "aib_screenshot", "description": "Capture a readable PNG screenshot (full-resolution via screencap by default, or fast RGB565->PNG when full_res=false) and optionally return it inline as MCP image/png content.", "inputSchema": {"type": "object", "properties": {"full_res": {"type": "boolean", "default": True}, "return_image": {"type": "boolean", "default": True}, "save_path": {"type": "string", "default": ""}, "serial": {"type": "string", "default": ""}}}},
    {"name": "aib_open_url", "description": "Open an HTTP(S) URL or custom-scheme Android deep link (ACTION_VIEW) on a connected device/emulator.", "inputSchema": {"type": "object", "properties": {"url": {"type": "string"}, "package_name": {"type": "string", "default": ""}, "serial": {"type": "string", "default": ""}}, "required": ["url"]}},
    {"name": "aib_run", "description": "Fast 1-call Android inner loop (no root required): auto-detects connected device ABI (or sideloadable=true to skip injected ABI), installs via --fastdeploy, launches (--user 0 safe), waits for first frame, and returns inline PNG screenshot + error logcat + optional UI tree / assert_ui_contains checks.", "inputSchema": {"type": "object", "properties": {"project_dir": {"type": "string"}, "task": {"type": "string", "default": "assembleDebug"}, "serial": {"type": "string", "default": ""}, "package_name": {"type": "string", "default": ""}, "activity": {"type": "string", "default": ""}, "deep_link": {"type": "string", "default": ""}, "apk_path": {"type": "string", "default": ""}, "skip_build": {"type": "boolean", "default": False}, "abi_filter": {"type": "boolean", "default": True}, "sideloadable": {"type": "boolean", "default": False}, "fast_deploy": {"type": "boolean", "default": True}, "clear_data": {"type": "boolean", "default": False}, "wait_ms": {"type": "integer", "default": 800}, "include_screenshot": {"type": "boolean", "default": True}, "return_image": {"type": "boolean", "default": True}, "save_screenshot": {"type": "string", "default": ""}, "include_ui_tree": {"type": "boolean", "default": False}, "assert_ui_contains": {"type": "array", "items": {"type": "string"}}, "extra_args": {"type": "array", "items": {"type": "string"}}, "timeout_sec": {"type": "integer", "default": 300}}, "required": ["project_dir"]}},
    {"name": "aib_speedup", "description": "Analyze any existing Android/Gradle project for build-speed bottlenecks (parallel, build cache, configuration cache, JVM heap, nonTransitiveRClass, kotlin.caching, legacy kapt, Jetifier, dynamic versions, zombie daemons). Pass apply=true to safely write reversible gradle.properties fixes.", "inputSchema": {"type": "object", "properties": {"project_dir": {"type": "string"}, "apply": {"type": "boolean", "default": False}}, "required": ["project_dir"]}},
]

# Attach multi-device selectors to all 22 bridge tools & MCP Tool Annotations to every tool
for _tool in TOOLS:
    _tname = _tool["name"]
    if _tname not in DEV_LOOP_TOOLS:
        _props = _tool["inputSchema"].setdefault("properties", {})
        _props.setdefault("serial", {"type": "string", "default": "", "description": "Optional ADB device serial (e.g. emulator-5554) for multi-device setups."})
        _props.setdefault("wireless", {"type": "string", "default": "", "description": "Optional Android 11-16 wireless debugging host:port."})
        _props.setdefault("backend", {"type": "string", "default": "auto", "enum": ["auto", "kernel", "root", "lite", "virtual", "universal"]})
    _ro = _tname in _READ_ONLY_TOOLS
    _dest = _tname in _DESTRUCTIVE_TOOLS
    _tool["annotations"] = {
        "readOnlyHint": _ro,
        "destructiveHint": False if _ro else _dest,
        "idempotentHint": _ro,
        "openWorldHint": _tname in ("aib_env_doctor", "aib_vm_manage", "aib_gradle_build", "aib_run", "aib_open_url"),
    }


def tools_for_profile(profile: str) -> list[dict]:
    """Filter advertised MCP tools by edition profile to reduce schema token overhead and avoid accidental root/kernel calls."""
    p = (profile or "all").strip().lower()
    if p in ("all", "kernel"):
        return TOOLS
    if p == "studio":
        allowed = DEV_LOOP_TOOLS | _STUDIO_INPUT_TOOLS
    elif p == "lite":
        allowed = DEV_LOOP_TOOLS | _STUDIO_INPUT_TOOLS | _LITE_BRIDGE_TOOLS
    elif p == "root":
        allowed = DEV_LOOP_TOOLS | _STUDIO_INPUT_TOOLS | _LITE_BRIDGE_TOOLS | _ROOT_EXTRA_TOOLS
    else:
        raise ValueError(f"Unknown MCP profile {profile!r}; valid: studio, lite, root, kernel, all")
    return [t for t in TOOLS if t["name"] in allowed]


def handle_tool(cli: AIBridgeClient, name: str, args: dict):
    if name == "aib_sysinfo":
        return cli.sysinfo()
    if name == "aib_tap":
        t0 = time.perf_counter()
        cli.touch(1, int(args["x"]), int(args["y"]))
        hold = float(args.get("hold_ms", 5))
        if hold > 0:
            time.sleep(hold / 1000.0)
        cli.touch(0, int(args["x"]), int(args["y"]))
        return {"ok": True, "elapsed_ms": round((time.perf_counter() - t0) * 1000, 3)}
    if name == "aib_mem_read":
        data = cli.mem_read(int(args["pid"]), int(args["addr"], 0), int(args["length"]))
        return {"hex": data.hex(), "len": len(data)}
    if name == "aib_mem_patch":
        n = cli.mem_write(int(args["pid"]), int(args["addr"], 0), bytes.fromhex(args["hex_bytes"]), bool(args.get("exec_patch", True)))
        return {"written": n}
    if name == "aib_time_freeze":
        cli.time_freeze(int(args["pid"]))
        return {"frozen": int(args["pid"])}
    if name == "aib_time_resume":
        cli.time_resume(int(args["pid"]))
        return {"resumed": int(args["pid"])}
    if name == "aib_time_scale":
        cli.time_scale(int(args["pid"]), float(args["scale"]))
        return {"pid": int(args["pid"]), "scale": float(args["scale"])}
    if name == "aib_snap_create":
        return cli.snap_create(int(args["pid"]), int(args.get("snap_id", 0)))
    if name == "aib_snap_restore":
        return cli.snap_restore(int(args["pid"]), int(args.get("snap_id", 0)), bool(args.get("with_regs", False)))
    if name == "aib_telem_subscribe":
        m = (
            (AIB_TELEM_MASK_BINDER if args.get("binder", True) else 0)
            | (AIB_TELEM_MASK_CRASH if args.get("crash", True) else 0)
            | (AIB_TELEM_MASK_ASYNC if args.get("async_push", True) else 0)
        )
        cli.telem_subscribe(int(args.get("filter_pid", 0)), m)
        return {"subscribed_mask": m}
    if name == "aib_telem_poll":
        return {"events": cli.telem_poll()}
    if name == "aib_fs_push":
        done, ms, mbps = cli.fs_push(args["local_path"], args["remote_path"])
        return {"bytes": done, "ms": round(ms, 2), "mib_per_s": round(mbps, 2)}
    if name == "aib_fs_pull":
        t0 = time.perf_counter()
        raw = cli.fs_pull(args["remote_path"], int(args.get("max_bytes", 0)))
        with open(args["local_path"], "wb") as f:
            f.write(raw)
        dt = time.perf_counter() - t0
        return {"bytes": len(raw), "ms": round(dt * 1000, 2), "mib_per_s": round((len(raw) / 1048576.0) / max(dt, 1e-6), 2)}
    if name == "aib_fs_stat":
        return cli.fs_stat(args["remote_path"])
    if name == "aib_frame_grab":
        meta, raw = cli.frame_grab(int(args.get("since_seq", 0)))
        ppm_path = args.get("save_ppm_path")
        if ppm_path and raw:
            rgb565_to_ppm(raw, meta["width"], meta["height"], ppm_path)
            meta["saved_ppm"] = ppm_path
        return meta
    if name == "aib_reflex_capture_template":
        t = cli.reflex_capture_template(int(args["x"]), int(args["y"]), int(args["w"]), int(args["h"]))
        return {"valid": t["valid"], "avg_rgb": t["avg_rgb"], "grid_hex": t["grid_hex"]}
    if name == "aib_reflex_arm":
        if args.get("disarm", False):
            cli.reflex_arm(0)
            return {"armed": False}
        grid_hex = args.get("grid_hex", "")
        mode = AIB_REFLEX_MODE_GRID_TEMPLATE if grid_hex else AIB_REFLEX_MODE_COLOR_MATCH
        cli.reflex_arm(
            mode, int(args["x"]), int(args["y"]), int(args["w"]), int(args["h"]),
            int(args.get("r", 0)), int(args.get("g", 0)), int(args.get("b", 0)),
            int(args.get("tolerance", 15)),
            int(args.get("tap_x", -1)), int(args.get("tap_y", -1)),
            1, bool(args.get("async_push", True)),
            bytes.fromhex(grid_hex) if grid_hex else b"",
        )
        return {"armed": True, "mode": mode}
    if name == "aib_reflex_status":
        return cli.reflex_status()
    if name == "aib_gesture_swipe":
        cli.gesture_swipe(
            int(args["x0"]), int(args["y0"]), int(args["x1"]), int(args["y1"]),
            int(args.get("duration_ms", 250)), int(args.get("cx", -1)), int(args.get("cy", -1)),
            int(args.get("hold_end_ms", 0)),
        )
        return {"started": True}
    if name == "aib_gesture_pinch":
        cli.gesture_pinch(
            (int(args["f0_x0"]), int(args["f0_y0"])), (int(args["f0_x1"]), int(args["f0_y1"])),
            (int(args["f1_x0"]), int(args["f1_y0"])), (int(args["f1_x1"]), int(args["f1_y1"])),
            int(args.get("duration_ms", 300)),
        )
        return {"started": True}
    if name == "aib_wait_async_event":
        return cli.wait_async_event(int(args.get("timeout_ms", 3000)))
    if name == "aib_display_set_size":
        cli.display_set_size(int(args["width"]), int(args["height"]), int(args.get("rotation", 0)))
        return {"ok": True, "width": int(args["width"]), "height": int(args["height"])}
    raise ValueError(f"Unknown tool: {name}")


def _write_jsonrpc(payload: dict) -> None:
    sys.stdout.write(json.dumps(payload, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def main(argv: list[str] | None = None):
    if hasattr(sys.stdin, "reconfigure"):
        sys.stdin.reconfigure(encoding="utf-8")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="AIBridge JSON-RPC 2.0 stdio MCP Server")
    ap.add_argument(
        "--profile",
        default=os.environ.get("AIBRIDGE_PROFILE", "studio"),
        choices=["studio", "lite", "root", "kernel", "all"],
        help="Restrict exposed MCP tools (default: studio [23 unrooted-safe tools], or $AIBRIDGE_PROFILE)",
    )
    parsed = ap.parse_args(argv if argv is not None else sys.argv[1:])
    active_tools = tools_for_profile(parsed.profile)
    active_names = {t["name"] for t in active_tools}
    clients: dict[tuple[str, str, str], AIBridgeClient] = {}
    try:
        for line in sys.stdin:
            line = line.strip()
            if not line:
                continue
            try:
                req = json.loads(line)
            except json.JSONDecodeError as e:
                _write_jsonrpc({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": f"Parse error: {e}"}})
                continue
            if not isinstance(req, dict):
                _write_jsonrpc({"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Invalid Request"}})
                continue
            rid = req.get("id")
            method = req.get("method")
            try:
                if method == "initialize":
                    params = req.get("params") or {}
                    req_ver = params.get("protocolVersion", "") if isinstance(params, dict) else ""
                    proto = req_ver if req_ver in SUPPORTED_MCP_PROTOCOLS else SUPPORTED_MCP_PROTOCOLS[0]
                    res = {"protocolVersion": proto, "capabilities": {"tools": {}}, "serverInfo": {"name": "aibridge", "version": VERSION}}
                elif method == "ping":
                    res = {}
                elif method == "tools/list":
                    res = {"tools": active_tools}
                elif method == "tools/call":
                    p = req.get("params") or {}
                    tname = p["name"]
                    targs = p.get("arguments") or {}
                    try:
                        if tname not in active_names:
                            raise PermissionError(
                                f"Tool '{tname}' is disabled under MCP profile '{parsed.profile}'. "
                                "Restart aibridge-mcp with --profile root, kernel, or all (or set AIBRIDGE_PROFILE)."
                            )
                        if tname in DEV_LOOP_TOOLS:
                            out = handle_dev_tool(tname, targs)
                        else:
                            key = (
                                str(targs.get("backend", "auto") or "auto"),
                                str(targs.get("serial", "") or ""),
                                str(targs.get("wireless", "") or ""),
                            )
                            cli = clients.get(key)
                            if tname in _STUDIO_INPUT_TOOLS and parsed.profile == "studio" and key[0] == "auto" and cli is None:
                                # Default studio profile is 100% pure-ADB/unrooted (no agent push or su probe)
                                out = _adb_input_action(tname, targs)
                            else:
                                try:
                                    if cli is None:
                                        with contextlib.redirect_stdout(sys.stderr):
                                            cli = AIBridgeClient(backend=key[0], serial=key[1], wireless=key[2])
                                        clients[key] = cli
                                    out = handle_tool(cli, tname, targs)
                                except (ConnectionError, AgentCommandError) as ce:
                                    if cli is not None and isinstance(ce, ConnectionError):
                                        with contextlib.suppress(Exception):
                                            cli.close()
                                        clients.pop(key, None)
                                    if tname in _STUDIO_INPUT_TOOLS and key[0] in ("auto", "lite", "virtual"):
                                        out = _adb_input_action(tname, targs)
                                    else:
                                        raise
                                except TimeoutError:
                                    raise
                                except OSError:
                                    if cli is not None:
                                        with contextlib.suppress(Exception):
                                            cli.close()
                                        clients.pop(key, None)
                                    raise
                        if isinstance(out, dict) and "_mcp_content" in out:
                            res = {"content": out["_mcp_content"]}
                        else:
                            res = {"content": [{"type": "text", "text": json.dumps(out, ensure_ascii=False)}]}
                    except Exception as te:
                        res = {
                            "isError": True,
                            "content": [{"type": "text", "text": json.dumps({"ok": False, "error": str(te), "error_type": type(te).__name__}, ensure_ascii=False)}],
                        }
                elif rid is None:
                    # JSON-RPC notification (e.g. notifications/initialized) — no reply per spec
                    continue
                else:
                    _write_jsonrpc({"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": f"Method not found: {method}"}})
                    continue
                if rid is not None:
                    _write_jsonrpc({"jsonrpc": "2.0", "id": rid, "result": res})
            except Exception as e:
                if rid is not None:
                    _write_jsonrpc({"jsonrpc": "2.0", "id": rid, "error": {"code": -32000, "message": str(e)}})
    finally:
        for cli in clients.values():
            with contextlib.suppress(Exception):
                cli.close()
        clients.clear()


if __name__ == "__main__":
    main()
