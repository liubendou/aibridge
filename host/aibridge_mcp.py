#!/usr/bin/env python3
"""
aibridge_mcp.py - Zero-Dependency JSON-RPC 2.0 MCP Server for AIBridge (v3.3.0, 36 Tools)
Combines the Zero-Pitfall 2026 Indie Android Dev Suite (Fast · Comprehensive · Accurate · Safe),
the 112-library 2026 Multi-Stack OSS Arsenal & Auto-Injector, Procedural Micro-SFX + AGSL Shaders,
Quantitative Perf/Jank & Visual Diff QA, Android Dev/QA Loop tools, and 4-edition Android 8-16 bridge:

Zero-Pitfall Starter, OSS Arsenal, Assets, Audit & Virtual VM Tools (7):
  - aib_env_doctor      : Auto-diagnose JDK/javac, zombie Gradle daemons, VM readiness, SDK & mirrors
  - aib_project_scaffold: Generate a 100/100 audited Compose + M3 + Edge-to-Edge + Android 16/17 app (+ --packs/--libs)
  - aib_oss_catalog     : Browse, search, recommend, inspect & auto-inject 112 verified 2026 Android/KMP/Flutter OSS libraries
  - aib_assets_gen      : Synthesize 6 royalty-free micro-SFX .wav files & 5 Android 13+ AGSL RuntimeShaders
  - aib_security_audit  : 24-point Android security, concurrency, perf, audio leak, privacy & Android 14-17 static audit
  - aib_apk_audit       : Pure-Python ELF64 16KB memory page-alignment & APK/AAB release checker
  - aib_vm_manage       : Virtual Edition manager for Android AVD / Docker Redroid + 1-2s VM snapshots

Android Dev, Performance & Visual QA Loop Tools (7):
  - aib_gradle_build   : Run Gradle tasks, extract concise errors + error_signature, locate APKs/AABs
  - aib_apk_install    : Install APK to connected device/VM & detect package/activity via aapt2
  - aib_app_launch     : Cold/warm launch package (+ optional clear/force-stop) & resolve live PID
  - aib_logcat_tail    : Structured crash/ANR/package-filtered logcat tail
  - aib_ui_tree        : Parse Android Accessibility XML into compact JSON nodes with center [x, y]
  - aib_perf_probe     : Measure cold-start ms, gfxinfo Jank % / P95 / P99 smoothness grade & PSS memory
  - aib_ui_diff        : Pure-Python pixel-level SSIM, MAE, changed bbox & magenta diff heatmap between screenshots

4-Edition Universal Device Bridge Tools (22):
  - aib_sysinfo, aib_display_set_size
  - aib_tap, aib_gesture_swipe, aib_gesture_pinch
  - aib_frame_grab, aib_reflex_capture_template, aib_reflex_arm, aib_reflex_status, aib_wait_async_event
  - aib_mem_read, aib_mem_patch, aib_snap_create, aib_snap_restore
  - aib_time_freeze, aib_time_resume, aib_time_scale, aib_telem_subscribe, aib_telem_poll
  - aib_fs_stat, aib_fs_push, aib_fs_pull
"""
import contextlib
import glob
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from aibridge_client import (
    AIBridgeClient,
    AIB_TELEM_MASK_BINDER,
    AIB_TELEM_MASK_CRASH,
    AIB_TELEM_MASK_ASYNC,
    AIB_REFLEX_MODE_COLOR_MATCH,
    AIB_REFLEX_MODE_GRID_TEMPLATE,
)

DEV_LOOP_TOOLS = {
    "aib_env_doctor",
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
}

_SCRIPTS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts")

_BOUNDS_RE = re.compile(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]")


def rgb565_to_ppm(raw: bytes, w: int, h: int, path: str):
    out = bytearray(w * h * 3)
    o = 0
    for (p,) in struct.iter_unpack("<H", raw[: w * h * 2]):
        out[o] = ((p >> 11) & 0x1F) * 255 // 31
        out[o + 1] = ((p >> 5) & 0x3F) * 255 // 63
        out[o + 2] = (p & 0x1F) * 255 // 31
        o += 3
    with open(path, "wb") as f:
        f.write(f"P6\n{w} {h}\n255\n".encode() + out)


def _adb_base(serial: str = "") -> list[str]:
    adb = shutil.which("adb")
    if not adb:
        cand = os.path.expanduser("~/Android/Sdk/platform-tools/adb")
        adb = cand if os.path.isfile(cand) else "adb"
    cmd = [adb]
    if serial:
        cmd += ["-s", serial]
    return cmd


def _find_aapt2() -> str:
    found = shutil.which("aapt2")
    if found:
        return found
    sdk_roots = [
        os.environ.get("ANDROID_HOME", ""),
        os.environ.get("ANDROID_SDK_ROOT", ""),
        os.path.expanduser("~/Android/Sdk"),
    ]
    for root in sdk_roots:
        if not root:
            continue
        cands = sorted(glob.glob(os.path.join(root, "build-tools", "*", "aapt2")), reverse=True)
        if cands:
            return cands[0]
    return ""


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
        if _SCRIPTS_DIR not in sys.path:
            sys.path.insert(0, _SCRIPTS_DIR)
        import aib_doctor
        return aib_doctor.run_doctor(
            skip_network=bool(args.get("skip_network", False)),
            auto_fix=bool(args.get("auto_fix", False)),
            clean_daemons=bool(args.get("clean_daemons", False)),
        )

    if name == "aib_apk_audit":
        from pathlib import Path
        if _SCRIPTS_DIR not in sys.path:
            sys.path.insert(0, _SCRIPTS_DIR)
        import aib_apk_check
        art = Path(os.path.expanduser(str(args["artifact_path"]))).resolve()
        return aib_apk_check.audit_apk(art)

    if name == "aib_vm_manage":
        if _SCRIPTS_DIR not in sys.path:
            sys.path.insert(0, _SCRIPTS_DIR)
        import aib_vm
        return aib_vm.dispatch(str(args["action"]), args)

    if name == "aib_oss_catalog":
        from pathlib import Path
        if _SCRIPTS_DIR not in sys.path:
            sys.path.insert(0, _SCRIPTS_DIR)
        import aib_catalog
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
            )
        if action == "inspect":
            pdir = Path(os.path.expanduser(str(args["project_dir"]))).resolve()
            return aib_catalog.inspect_project(pdir)
        raise ValueError(f"Unknown aib_oss_catalog action: {action}")

    if name == "aib_assets_gen":
        from pathlib import Path
        if _SCRIPTS_DIR not in sys.path:
            sys.path.insert(0, _SCRIPTS_DIR)
        import aib_assets
        pdir = Path(os.path.expanduser(str(args["project_dir"]))).resolve()
        return aib_assets.generate_into_project(
            project_dir=pdir,
            include_sfx=bool(args.get("include_sfx", True)),
            include_shaders=bool(args.get("include_shaders", True)),
        )

    if name == "aib_perf_probe":
        if _SCRIPTS_DIR not in sys.path:
            sys.path.insert(0, _SCRIPTS_DIR)
        import aib_perf
        return aib_perf.run_perf_probe(
            package_name=str(args["package_name"]),
            activity=str(args.get("activity", "")),
            serial=str(args.get("serial", "")),
            measure_cold_start=bool(args.get("measure_cold_start", False)),
            reset_stats=bool(args.get("reset_stats", False)),
        )

    if name == "aib_ui_diff":
        from pathlib import Path
        if _SCRIPTS_DIR not in sys.path:
            sys.path.insert(0, _SCRIPTS_DIR)
        import aib_perf
        out_diff = Path(os.path.expanduser(str(args["out_diff_ppm"]))).resolve() if args.get("out_diff_ppm") else None
        return aib_perf.compute_ui_diff(
            before_path=Path(os.path.expanduser(str(args["before_path"]))).resolve(),
            after_path=Path(os.path.expanduser(str(args["after_path"]))).resolve(),
            threshold=int(args.get("threshold", 12)),
            out_diff_ppm=out_diff,
        )

    if name == "aib_project_scaffold":
        from pathlib import Path
        if _SCRIPTS_DIR not in sys.path:
            sys.path.insert(0, _SCRIPTS_DIR)
        import aib_scaffold
        return aib_scaffold.scaffold_project(
            app_name=str(args["app_name"]),
            package_name=str(args["package_name"]),
            out_dir=Path(os.path.expanduser(str(args["out_dir"]))).resolve(),
            profile_name=str(args.get("profile", "auto")),
            china_mirror=bool(args.get("china_mirror", False)),
            bootstrap_wrapper=bool(args.get("bootstrap_wrapper", True)),
            packs=list(args.get("packs") or []) or None,
            libs=list(args.get("libs") or []) or None,
        )

    if name == "aib_security_audit":
        from pathlib import Path
        if _SCRIPTS_DIR not in sys.path:
            sys.path.insert(0, _SCRIPTS_DIR)
        import aib_security_audit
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

        gradlew = os.path.join(proj, "gradlew")
        if os.path.isfile(gradlew):
            os.chmod(gradlew, os.stat(gradlew).st_mode | 0o111)
            cmd = [gradlew, task, "--console=plain", *extra]
        else:
            gradle_bin = shutil.which("gradle")
            if not gradle_bin:
                raise RuntimeError("Neither ./gradlew nor system gradle found in project_dir/PATH")
            cmd = [gradle_bin, task, "--console=plain", *extra]

        if args.get("clean_stale_daemons", False):
            try:
                if _SCRIPTS_DIR not in sys.path:
                    sys.path.insert(0, _SCRIPTS_DIR)
                import aib_doctor
                aib_doctor.detect_gradle_daemons(clean=True)
            except Exception:
                pass

        env = dict(os.environ)
        if _SCRIPTS_DIR not in sys.path:
            sys.path.insert(0, _SCRIPTS_DIR)
        try:
            import aib_doctor
            best_jdk = aib_doctor.find_best_full_jdk()
            if best_jdk.get("home"):
                env["JAVA_HOME"] = best_jdk["home"]
                env["PATH"] = os.path.join(best_jdk["home"], "bin") + os.pathsep + env.get("PATH", "")
        except Exception:
            pass

        t0 = time.perf_counter()
        proc = subprocess.run(cmd, cwd=proj, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=timeout_sec)
        elapsed_ms = round((time.perf_counter() - t0) * 1000, 1)
        lines = proc.stdout.splitlines()
        err_lines = [
            ln for ln in lines
            if ln.startswith("e: ") or any(k in ln for k in ("error:", "FAILURE:", "Exception:", "What went wrong:", "> Compilation error"))
        ][-40:]
        err_sig = hashlib.sha1("\n".join(err_lines[:10]).encode("utf-8", errors="ignore")).hexdigest()[:12] if (proc.returncode != 0 and err_lines) else ""
        daemon_info = {}
        try:
            import aib_doctor
            daemon_info = aib_doctor.detect_gradle_daemons(clean=False)
        except Exception:
            pass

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

        return {
            "ok": proc.returncode == 0,
            "exit_code": proc.returncode,
            "elapsed_ms": elapsed_ms,
            "command": cmd,
            "apks": apks[:8],
            "errors": err_lines,
            "error_signature": err_sig,
            "gradle_daemons": {"count": daemon_info.get("daemon_count", 0), "total_rss_mb": daemon_info.get("total_rss_mb", 0.0), "status": daemon_info.get("status", "ok")},
            "tail": lines[-30:],
        }

    if name == "aib_apk_install":
        apk_path = os.path.abspath(os.path.expanduser(args["apk_path"]))
        if not os.path.isfile(apk_path):
            raise ValueError(f"APK not found: {apk_path}")
        serial = str(args.get("serial", ""))
        cmd = _adb_base(serial) + ["install"]
        if args.get("replace", True):
            cmd.append("-r")
        if args.get("grant_permissions", True):
            cmd.append("-g")
        cmd.append(apk_path)

        t0 = time.perf_counter()
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=120)
        out = {
            "ok": proc.returncode == 0 and "Success" in proc.stdout,
            "exit_code": proc.returncode,
            "elapsed_ms": round((time.perf_counter() - t0) * 1000, 1),
            "output": proc.stdout.strip(),
            "apk_path": apk_path,
        }
        out.update(_inspect_apk_metadata(apk_path))
        return out

    if name == "aib_app_launch":
        pkg = str(args["package_name"]).strip()
        act = str(args.get("activity", "")).strip()
        serial = str(args.get("serial", ""))
        adb = _adb_base(serial)

        if args.get("clear_data", False):
            subprocess.run(adb + ["shell", "pm", "clear", pkg], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15)
        if args.get("force_stop", False):
            subprocess.run(adb + ["shell", "am", "force-stop", pkg], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15)

        t0 = time.perf_counter()
        if act:
            comp = act if "/" in act else f"{pkg}/{act}"
            proc = subprocess.run(adb + ["shell", "am", "start", "-W", "-n", comp], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=30)
        else:
            proc = subprocess.run(
                adb + ["shell", "monkey", "-p", pkg, "-c", "android.intent.category.LAUNCHER", "1"],
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=30,
            )

        pid = 0
        for _ in range(10):
            p_res = subprocess.run(adb + ["shell", "pidof", "-s", pkg], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, timeout=5)
            txt = p_res.stdout.strip()
            if txt.isdigit():
                pid = int(txt)
                break
            time.sleep(0.15)

        return {
            "ok": proc.returncode == 0,
            "package_name": pkg,
            "pid": pid,
            "elapsed_ms": round((time.perf_counter() - t0) * 1000, 1),
            "output": proc.stdout.strip()[-400:],
        }

    if name == "aib_logcat_tail":
        serial = str(args.get("serial", ""))
        pkg = str(args.get("package_name", "")).strip()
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
            subprocess.run(adb + ["shell", "uiautomator", "dump", "/sdcard/aib_window_dump.xml"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20)
            p2 = subprocess.run(adb + ["exec-out", "cat", "/sdcard/aib_window_dump.xml"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, errors="replace", timeout=10)
            xml_text = p2.stdout

        nodes = parse_ui_tree_xml(xml_text, max_nodes=max_nodes, interactive_only=interactive_only)
        return {
            "ok": True,
            "elapsed_ms": round((time.perf_counter() - t0) * 1000, 1),
            "node_count": len(nodes),
            "nodes": nodes,
        }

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
    {"name": "aib_telem_subscribe", "description": "Enable/disable kernel Binder AIDL & crash signal radar (Tier 1).", "inputSchema": {"type": "object", "properties": {"filter_pid": {"type": "integer", "default": 0}, "binder": {"type": "boolean", "default": True}, "crash": {"type": "boolean", "default": True}}}},
    {"name": "aib_telem_poll", "description": "Poll captured kernel Binder AIDL & fatal crash events (Tier 1).", "inputSchema": {"type": "object", "properties": {}}},
    {"name": "aib_fs_push", "description": "High-speed file push (EP2 DMA in Tier 1; persistent TCP in Tier 2/3).", "inputSchema": {"type": "object", "properties": {"local_path": {"type": "string"}, "remote_path": {"type": "string"}}, "required": ["local_path", "remote_path"]}},
    {"name": "aib_fs_pull", "description": "High-speed file pull (EP2 DMA in Tier 1; persistent TCP in Tier 2/3).", "inputSchema": {"type": "object", "properties": {"remote_path": {"type": "string"}, "local_path": {"type": "string"}, "max_bytes": {"type": "integer", "default": 16777216}}, "required": ["remote_path", "local_path"]}},
    {"name": "aib_frame_grab", "description": "Grab latest screen frame (~8ms RGB565 in Tier 1, 0 bytes if unchanged via since_seq); optionally save PPM to save_ppm_path.", "inputSchema": {"type": "object", "properties": {"since_seq": {"type": "integer", "default": 0}, "save_ppm_path": {"type": "string"}}}},
    {"name": "aib_reflex_arm", "description": "Arm on-device visual reflex: wait for ROI RGB or 4x4 grid template match and auto-tap with zero host polling.", "inputSchema": {"type": "object", "properties": {"x": {"type": "integer"}, "y": {"type": "integer"}, "w": {"type": "integer"}, "h": {"type": "integer"}, "r": {"type": "integer"}, "g": {"type": "integer"}, "b": {"type": "integer"}, "tolerance": {"type": "integer", "default": 15}, "tap_x": {"type": "integer"}, "tap_y": {"type": "integer"}, "grid_hex": {"type": "string"}, "disarm": {"type": "boolean", "default": False}}}},
    {"name": "aib_reflex_status", "description": "Query on-device visual reflex status (armed, triggered, frames_scanned, last_rgb, last_mad).", "inputSchema": {"type": "object", "properties": {}}},
    {"name": "aib_reflex_capture_template", "description": "Capture 4x4 spatial luminance/chroma grid template from live ROI for structural icon/text matching.", "inputSchema": {"type": "object", "properties": {"x": {"type": "integer"}, "y": {"type": "integer"}, "w": {"type": "integer"}, "h": {"type": "integer"}}, "required": ["x", "y", "w", "h"]}},
    {"name": "aib_gesture_swipe", "description": "Smooth quadratic Bezier swipe or drag-and-drop (500Hz hrtimer in Tier 1).", "inputSchema": {"type": "object", "properties": {"x0": {"type": "integer"}, "y0": {"type": "integer"}, "x1": {"type": "integer"}, "y1": {"type": "integer"}, "cx": {"type": "integer", "default": -1}, "cy": {"type": "integer", "default": -1}, "duration_ms": {"type": "integer", "default": 250}, "hold_end_ms": {"type": "integer", "default": 0}}, "required": ["x0", "y0", "x1", "y1"]}},
    {"name": "aib_gesture_pinch", "description": "Simultaneous 2-finger pinch/zoom gesture (500Hz hrtimer in Tier 1).", "inputSchema": {"type": "object", "properties": {"f0_x0": {"type": "integer"}, "f0_y0": {"type": "integer"}, "f0_x1": {"type": "integer"}, "f0_y1": {"type": "integer"}, "f1_x0": {"type": "integer"}, "f1_y0": {"type": "integer"}, "f1_x1": {"type": "integer"}, "f1_y1": {"type": "integer"}, "duration_ms": {"type": "integer", "default": 300}}, "required": ["f0_x0", "f0_y0", "f0_x1", "f0_y1", "f1_x0", "f1_y0", "f1_x1", "f1_y1"]}},
    {"name": "aib_fs_stat", "description": "Exact file stat (exists, size, mode, mtime_ns) with FBE support.", "inputSchema": {"type": "object", "properties": {"remote_path": {"type": "string"}}, "required": ["remote_path"]}},
    {"name": "aib_wait_async_event", "description": "Zero-polling wait for unsolicited push events (REFLEX_HIT, CRASH, GESTURE_DONE).", "inputSchema": {"type": "object", "properties": {"timeout_ms": {"type": "integer", "default": 3000}}}},
    {"name": "aib_display_set_size", "description": "Configure physical display width/height for resolution-independent touch scaling on any Android phone.", "inputSchema": {"type": "object", "properties": {"width": {"type": "integer"}, "height": {"type": "integer"}, "rotation": {"type": "integer", "default": 0}}, "required": ["width", "height"]}},
    {"name": "aib_gradle_build", "description": "Run a Gradle task (default assembleDebug) inside an Android project, extract concise compiler errors + loop circuit-breaker error_signature, monitor Gradle daemon RAM pile-up, and locate generated APKs/AABs.", "inputSchema": {"type": "object", "properties": {"project_dir": {"type": "string"}, "task": {"type": "string", "default": "assembleDebug"}, "extra_args": {"type": "array", "items": {"type": "string"}}, "clean_stale_daemons": {"type": "boolean", "default": False}, "timeout_sec": {"type": "integer", "default": 300}}, "required": ["project_dir"]}},
    {"name": "aib_apk_install", "description": "Install an APK onto a connected Android device (-r -g by default) and report package_name & launchable_activity via aapt2.", "inputSchema": {"type": "object", "properties": {"apk_path": {"type": "string"}, "grant_permissions": {"type": "boolean", "default": True}, "replace": {"type": "boolean", "default": True}, "serial": {"type": "string", "default": ""}}, "required": ["apk_path"]}},
    {"name": "aib_app_launch", "description": "Launch an Android app package/activity (optional clear_data or force_stop) and return its live PID.", "inputSchema": {"type": "object", "properties": {"package_name": {"type": "string"}, "activity": {"type": "string", "default": ""}, "clear_data": {"type": "boolean", "default": False}, "force_stop": {"type": "boolean", "default": False}, "serial": {"type": "string", "default": ""}}, "required": ["package_name"]}},
    {"name": "aib_logcat_tail", "description": "Fetch crash/ANR/package-filtered logcat tail for rapid runtime diagnosis without flooding context.", "inputSchema": {"type": "object", "properties": {"package_name": {"type": "string", "default": ""}, "pid": {"type": "integer", "default": 0}, "level": {"type": "string", "default": "E"}, "lines": {"type": "integer", "default": 80}, "clear_after": {"type": "boolean", "default": False}, "serial": {"type": "string", "default": ""}}}},
    {"name": "aib_ui_tree", "description": "Dump and parse Android Accessibility UI tree into compact JSON nodes with text, res_id, bounds, and center [x, y] coordinates for aib_tap.", "inputSchema": {"type": "object", "properties": {"serial": {"type": "string", "default": ""}, "max_nodes": {"type": "integer", "default": 120}, "interactive_only": {"type": "boolean", "default": False}}}},
    {"name": "aib_env_doctor", "description": "Zero-pitfall Android environment doctor: checks full JDK/javac match, Android SDK/licenses/build-tools, disk space, Gradle Daemon RAM pile-up, Maven mirror latency, and connected Android devices. Pass auto_fix=true or clean_daemons=true to self-heal.", "inputSchema": {"type": "object", "properties": {"skip_network": {"type": "boolean", "default": False}, "auto_fix": {"type": "boolean", "default": False}, "clean_daemons": {"type": "boolean", "default": False}}}},
    {"name": "aib_project_scaffold", "description": "Scaffold a 100/100 audited modern Android project (Compose + Material 3 + Edge-to-Edge + collectAsStateWithLifecycle + Android 16/17 adaptive + UDF + R8 + Golden AGP 9/8 catalog) with optional 2026 OSS preset packs (ui_delight, motion_fx, micro_ux, audio_pro, ai_chat, data_pro, media_camera, perf_qa) and individual libraries.", "inputSchema": {"type": "object", "properties": {"app_name": {"type": "string"}, "package_name": {"type": "string"}, "out_dir": {"type": "string"}, "profile": {"type": "string", "default": "auto"}, "china_mirror": {"type": "boolean", "default": False}, "bootstrap_wrapper": {"type": "boolean", "default": True}, "packs": {"type": "array", "items": {"type": "string"}}, "libs": {"type": "array", "items": {"type": "string"}}}, "required": ["app_name", "package_name", "out_dir"]}},
    {"name": "aib_oss_catalog", "description": "Curated 2026 Multi-Stack Open-Source Library Arsenal (112 libraries across 15 domains: Android/Compose UI, Glass, Animation, Micro-UX, Audio/Waveforms/Oboe/Vosk, Vision, Charts, Nav3/MVI, KMP, 3D Filament/SceneView, Security/Sentry & Flutter 2026) with 10 preset packs, recommender, legacy dep audit, and idempotent Gradle/ProGuard/Kotlin/SFX/AGSL injection.", "inputSchema": {"type": "object", "properties": {"action": {"type": "string", "enum": ["list", "search", "recommend", "install", "inspect"]}, "category": {"type": "string", "default": ""}, "ecosystem": {"type": "string", "default": ""}, "query": {"type": "string", "default": ""}, "prompt": {"type": "string", "default": ""}, "project_dir": {"type": "string", "default": ""}, "packs": {"type": "array", "items": {"type": "string"}}, "libs": {"type": "array", "items": {"type": "string"}}, "kmp_only": {"type": "boolean", "default": False}, "safe_16kb_only": {"type": "boolean", "default": False}, "write_starters": {"type": "boolean", "default": True}, "max_libs": {"type": "integer", "default": 12}}, "required": ["action"]}},
    {"name": "aib_assets_gen", "description": "Generate 6 royalty-free Apple-grade micro-SFX .wav files (tap/toggle/pop/confirm/success/error) into app/src/main/res/raw/ and 5 Android 13+ AGSL RuntimeShader Compose modifiers (auroraMesh, liquidGlowBorder, tactileRipple, frostedGrain, liquidProgress) with automatic Android 8-12 fallbacks.", "inputSchema": {"type": "object", "properties": {"project_dir": {"type": "string"}, "include_sfx": {"type": "boolean", "default": True}, "include_shaders": {"type": "boolean", "default": True}}, "required": ["project_dir"]}},
    {"name": "aib_perf_probe", "description": "Quantitative Android performance probe: measures cold-start TotalTime/WaitTime ms (am start -W), parses dumpsys gfxinfo for Jank %, P50/P90/P95/P99 frame times and A+/A/B/C smoothness grade, plus live PSS memory.", "inputSchema": {"type": "object", "properties": {"package_name": {"type": "string"}, "activity": {"type": "string", "default": ""}, "serial": {"type": "string", "default": ""}, "measure_cold_start": {"type": "boolean", "default": False}, "reset_stats": {"type": "boolean", "default": False}}, "required": ["package_name"]}},
    {"name": "aib_ui_diff", "description": "Pure-Python visual regression engine: compares before/after PPM or PNG screenshots, computing block-SSIM, MAE, changed pixel %, changed bounding box, and optional magenta diff heatmap image.", "inputSchema": {"type": "object", "properties": {"before_path": {"type": "string"}, "after_path": {"type": "string"}, "threshold": {"type": "integer", "default": 12}, "out_diff_ppm": {"type": "string", "default": ""}}, "required": ["before_path", "after_path"]}},
    {"name": "aib_security_audit", "description": "Run 24-point 2026 Android production, security, perf & media audit (secrets, keystores, cleartext, exported components, SSL/WebView, Android 14-17 FGS/Edge-to-Edge/large-screen/reflection, GlobalScope/CancellationException/collectAsState, Nav2+Nav3 mix, China privacy SDK init, R8 keep rules, fake mocks, mutable UiState stability, audio/media handle leaks, IconButton accessibility, deprecated legacy deps).", "inputSchema": {"type": "object", "properties": {"project_dir": {"type": "string"}}, "required": ["project_dir"]}},
    {"name": "aib_apk_audit", "description": "Pure-Python APK/AAB binary auditor: verifies Google Play API 35+ mandatory 16KB ELF64 PT_LOAD & ZIP alignment for all 64-bit native .so libraries, DEX count, size, and scans assets for leaked keystores or API keys.", "inputSchema": {"type": "object", "properties": {"artifact_path": {"type": "string"}}, "required": ["artifact_path"]}},
    {"name": "aib_vm_manage", "description": "AIBridge Virtual Edition manager: inspect KVM/AVD/Docker readiness, create/start/stop headless Android AVDs or Docker Redroid containers, and run 1-2s full-VM snapshots (snapshot_save / snapshot_load / snapshot_list).", "inputSchema": {"type": "object", "properties": {"action": {"type": "string", "enum": ["status", "avd_list", "avd_create", "avd_start", "avd_stop", "snapshot_save", "snapshot_load", "snapshot_list", "snapshot_delete", "redroid_start", "redroid_stop"]}, "name": {"type": "string"}, "api_level": {"type": "integer", "default": 35}, "serial": {"type": "string", "default": "emulator-5554"}, "tag": {"type": "string", "default": "aibridge_snap"}, "headless": {"type": "boolean", "default": True}, "port": {"type": "integer", "default": 5555}, "image": {"type": "string", "default": "redroid/redroid:16.0.0-latest"}, "container_name": {"type": "string", "default": "aibridge-redroid"}}, "required": ["action"]}},
]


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


def main():
    cli = None
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        req = json.loads(line)
        rid = req.get("id")
        method = req.get("method")
        try:
            if method == "initialize":
                res = {"protocolVersion": "2024-11-05", "capabilities": {"tools": {}}, "serverInfo": {"name": "aibridge", "version": "3.3.0"}}
            elif method == "tools/list":
                res = {"tools": TOOLS}
            elif method == "tools/call":
                p = req["params"]
                tname = p["name"]
                targs = p.get("arguments", {})
                if tname in DEV_LOOP_TOOLS:
                    out = handle_dev_tool(tname, targs)
                else:
                    if cli is None:
                        with contextlib.redirect_stdout(sys.stderr):
                            cli = AIBridgeClient()
                    try:
                        out = handle_tool(cli, tname, targs)
                    except OSError:
                        with contextlib.suppress(Exception):
                            cli.close()
                        cli = None
                        raise
                res = {"content": [{"type": "text", "text": json.dumps(out, ensure_ascii=False)}]}
            else:
                res = {}
            if rid is not None:
                sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": rid, "result": res}) + "\n")
                sys.stdout.flush()
        except Exception as e:
            if rid is not None:
                sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": rid, "error": {"code": -32000, "message": str(e)}}) + "\n")
                sys.stdout.flush()


if __name__ == "__main__":
    main()
