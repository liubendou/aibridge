#!/usr/bin/env python3
"""
aibridge_mcp.py - Minimal Zero-Dependency JSON-RPC 2.0 MCP Server for sagit-ai-kernel
Exposes Xiaomi Mi 6 pure-kernel USB superpowers directly as MCP tools for AI coding agents:
  - aib_sysinfo        : Check isolated CPU 7 kernel worker & active features
  - aib_tap            : 0.3ms in-IRQ direct touchscreen tap (200x+ faster than ADB)
  - aib_mem_read       : ptrace-less cross-process memory read
  - aib_mem_patch      : ptrace-less memory write / live read-only .text hot-patch
  - aib_time_freeze    : Freeze target app thread group + pause its monotonic clock (0ms elapsed)
  - aib_time_resume    : Resume frozen app seamlessly
  - aib_time_scale     : Continuous time dilation (e.g. 5x..20x)
  - aib_snap_create    : Millisecond process memory + registers snapshot
  - aib_snap_restore   : Millisecond time-travel rollback to saved snapshot
  - aib_telem_subscribe/poll : Live kernel Binder IPC + fatal SIGSEGV PC/fault radar
  - aib_fs_push / pull : Zero-ADB pure-kernel wire-speed file push/pull (incl. FBE /data) over EP2 64KB DMA
  - aib_frame_grab     : High-speed MDSS/VirtualDisplay RGB565 frame capture (~6-8ms, 0ms when unchanged)
  - aib_reflex_arm/status : Isolated CPU 7 local visual reflex engine (ROI RGB match -> <50us direct kernel tap)
"""
import json
import struct
import sys
import time
from aibridge_client import (
    AIBridgeClient,
    AIB_TELEM_MASK_BINDER,
    AIB_TELEM_MASK_CRASH,
    AIB_TELEM_MASK_ASYNC,
    AIB_REFLEX_MODE_COLOR_MATCH,
    AIB_REFLEX_MODE_GRID_TEMPLATE,
)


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

TOOLS = [
    {"name": "aib_sysinfo", "description": "Get sagit-ai-kernel status (CPU7 worker, features, uptime).", "inputSchema": {"type": "object", "properties": {}}},
    {"name": "aib_tap", "description": "Sub-millisecond pure-kernel IRQ touchscreen tap.", "inputSchema": {"type": "object", "properties": {"x": {"type": "integer"}, "y": {"type": "integer"}, "hold_ms": {"type": "number", "default": 5}}, "required": ["x", "y"]}},
    {"name": "aib_mem_read", "description": "ptrace-less kernel memory read from target PID.", "inputSchema": {"type": "object", "properties": {"pid": {"type": "integer"}, "addr": {"type": "string"}, "length": {"type": "integer"}}, "required": ["pid", "addr", "length"]}},
    {"name": "aib_mem_patch", "description": "ptrace-less kernel memory write or live .text code hot-patch.", "inputSchema": {"type": "object", "properties": {"pid": {"type": "integer"}, "addr": {"type": "string"}, "hex_bytes": {"type": "string"}, "exec_patch": {"type": "boolean", "default": True}}, "required": ["pid", "addr", "hex_bytes"]}},
    {"name": "aib_time_freeze", "description": "EL1 freeze target app and pause its perceived monotonic clock.", "inputSchema": {"type": "object", "properties": {"pid": {"type": "integer"}}, "required": ["pid"]}},
    {"name": "aib_time_resume", "description": "Resume frozen target app with 0ms perceived elapsed time.", "inputSchema": {"type": "object", "properties": {"pid": {"type": "integer"}}, "required": ["pid"]}},
    {"name": "aib_time_scale", "description": "Set target app time dilation multiplier (e.g. 10.0).", "inputSchema": {"type": "object", "properties": {"pid": {"type": "integer"}, "scale": {"type": "number"}}, "required": ["pid", "scale"]}},
    {"name": "aib_snap_create", "description": "Create millisecond process memory+register snapshot.", "inputSchema": {"type": "object", "properties": {"pid": {"type": "integer"}, "snap_id": {"type": "integer", "default": 0}}, "required": ["pid"]}},
    {"name": "aib_snap_restore", "description": "Time-travel rollback process memory (+optional regs) to snapshot.", "inputSchema": {"type": "object", "properties": {"pid": {"type": "integer"}, "snap_id": {"type": "integer", "default": 0}, "with_regs": {"type": "boolean", "default": False}}, "required": ["pid"]}},
    {"name": "aib_telem_subscribe", "description": "Enable/disable kernel Binder & crash signal radar.", "inputSchema": {"type": "object", "properties": {"filter_pid": {"type": "integer", "default": 0}, "binder": {"type": "boolean", "default": True}, "crash": {"type": "boolean", "default": True}}}},
    {"name": "aib_telem_poll", "description": "Poll captured kernel Binder & fatal crash events.", "inputSchema": {"type": "object", "properties": {}}},
    {"name": "aib_fs_push", "description": "Zero-ADB pure-kernel wire-speed file push (supports FBE /data/local/tmp, /data/adb, etc.) over EP2 DMA.", "inputSchema": {"type": "object", "properties": {"local_path": {"type": "string"}, "remote_path": {"type": "string"}}, "required": ["local_path", "remote_path"]}},
    {"name": "aib_fs_pull", "description": "Zero-ADB pure-kernel wire-speed file pull (supports FBE /data/local/tmp, /data/adb, etc.) over EP2 DMA.", "inputSchema": {"type": "object", "properties": {"remote_path": {"type": "string"}, "local_path": {"type": "string"}, "max_bytes": {"type": "integer", "default": 16777216}}, "required": ["remote_path", "local_path"]}},
    {"name": "aib_frame_grab", "description": "Grab latest screen frame (~6-8ms full RGB565, ~0.2ms if unchanged); optionally save PPM to save_ppm_path.", "inputSchema": {"type": "object", "properties": {"since_seq": {"type": "integer", "default": 0}, "save_ppm_path": {"type": "string"}}}},
    {"name": "aib_reflex_arm", "description": "Arm isolated CPU 7 local visual reflex: wait for ROI average RGB match and auto-tap directly in kernel (<50us).", "inputSchema": {"type": "object", "properties": {"x": {"type": "integer"}, "y": {"type": "integer"}, "w": {"type": "integer"}, "h": {"type": "integer"}, "r": {"type": "integer"}, "g": {"type": "integer"}, "b": {"type": "integer"}, "tolerance": {"type": "integer", "default": 15}, "tap_x": {"type": "integer"}, "tap_y": {"type": "integer"}, "disarm": {"type": "boolean", "default": False}}}},
    {"name": "aib_reflex_status", "description": "Query CPU 7 local visual reflex status (armed, triggered, frames_scanned, last_rgb, last_mad, mdss_commit_seq).", "inputSchema": {"type": "object", "properties": {}}},
    {"name": "aib_reflex_capture_template", "description": "Capture 4x4 spatial luminance/chroma grid template from live ROI for structural icon/text matching.", "inputSchema": {"type": "object", "properties": {"x": {"type": "integer"}, "y": {"type": "integer"}, "w": {"type": "integer"}, "h": {"type": "integer"}}, "required": ["x", "y", "w", "h"]}},
    {"name": "aib_gesture_swipe", "description": "In-kernel 500Hz hrtimer smooth quadratic Bezier swipe or drag-and-drop (single USB packet).", "inputSchema": {"type": "object", "properties": {"x0": {"type": "integer"}, "y0": {"type": "integer"}, "x1": {"type": "integer"}, "y1": {"type": "integer"}, "cx": {"type": "integer", "default": -1}, "cy": {"type": "integer", "default": -1}, "duration_ms": {"type": "integer", "default": 250}, "hold_end_ms": {"type": "integer", "default": 0}}, "required": ["x0", "y0", "x1", "y1"]}},
    {"name": "aib_gesture_pinch", "description": "In-kernel 500Hz hrtimer 2-finger simultaneous pinch/zoom gesture.", "inputSchema": {"type": "object", "properties": {"f0_x0": {"type": "integer"}, "f0_y0": {"type": "integer"}, "f0_x1": {"type": "integer"}, "f0_y1": {"type": "integer"}, "f1_x0": {"type": "integer"}, "f1_y0": {"type": "integer"}, "f1_x1": {"type": "integer"}, "f1_y1": {"type": "integer"}, "duration_ms": {"type": "integer", "default": 300}}, "required": ["f0_x0", "f0_y0", "f0_x1", "f0_y1", "f1_x0", "f1_y0", "f1_x1", "f1_y1"]}},
    {"name": "aib_fs_stat", "description": "Exact kernel file stat (exists, size, mode, mtime_ns) with FBE support.", "inputSchema": {"type": "object", "properties": {"remote_path": {"type": "string"}}, "required": ["remote_path"]}},
    {"name": "aib_wait_async_event", "description": "Zero-polling wait for unsolicited push events (REFLEX_HIT, CRASH, GESTURE_DONE).", "inputSchema": {"type": "object", "properties": {"timeout_ms": {"type": "integer", "default": 3000}}}},
    {"name": "aib_display_set_size", "description": "Configure physical display width/height for resolution-independent touch scaling on any Android phone.", "inputSchema": {"type": "object", "properties": {"width": {"type": "integer"}, "height": {"type": "integer"}, "rotation": {"type": "integer", "default": 0}}, "required": ["width", "height"]}},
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
                res = {"protocolVersion": "2024-11-05", "capabilities": {"tools": {}}, "serverInfo": {"name": "aibridge", "version": "2.0.0"}}
            elif method == "tools/list":
                res = {"tools": TOOLS}
            elif method == "tools/call":
                if cli is None:
                    import contextlib
                    with contextlib.redirect_stdout(sys.stderr):
                        cli = AIBridgeClient()
                p = req["params"]
                out = handle_tool(cli, p["name"], p.get("arguments", {}))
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
