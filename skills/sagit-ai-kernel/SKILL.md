---
name: sagit-ai-kernel
description: >-
  Use this skill when the user wants to control, inspect, benchmark, hot-patch,
  time-freeze, snapshot/rollback, or stream files and frames on an Android
  device equipped with sagit-ai-kernel (Xiaomi Mi 6 / AIBridge USB Gadget) at
  sub-millisecond latency without ADB overhead.
---

# sagit-ai-kernel Agent Skill

## Trigger Scenarios
- User wants low-latency Android UI automation, touch/swipe/pinch injection, or 8 ms screen frame capture without slow `adb screencap` loops;
- User needs kernel-level capabilities unavailable in `mobile-mcp` or `adb`: Copy-on-Write process rollback (`snap_create` / `snap_restore`), per-app time freeze/dilation, `ptrace`-less memory patching, Binder AIDL interface tracing, or wire-speed FBE `/data` file sync.

## Execution Steps
1. Verify the kernel USB bridge non-interactively with structured JSON output:
   ```bash
   python3 host/aibridge_client.py sysinfo --json --yes
   ```
2. If running multiple tools concurrently (e.g., MCP server + `pc_workspace_sync.py`), start the local USB multiplexer daemon once in the background:
   ```bash
   python3 host/aibridge_muxd.py &
   ```
3. Prefer calling the 21 native MCP tools exposed by `host/aibridge_mcp.py` (`aib_frame_grab` with `since_seq` to avoid transferring unchanged frames, `aib_gesture_swipe`, `aib_snap_create` / `aib_snap_restore`, `aib_wait_async_event`) or run CLI commands with `--json --yes` and check exit code `0`.

## Pitfalls & Rules
- Always pass `--json --yes` when invoking `host/aibridge_client.py` or `benchmarks/run_vs_adb_benchmark.py` from an automated agent.
- Before flashing a modified boot image to `/dev/block/sde40`, always test in RAM first via `./scripts/flash_boot_safe.sh --ram-boot`.
- When polling screen state in a loop, pass `since_seq=<previous_frame_seq>` to `aib_frame_grab` (0.21 ms, 0 bytes when unchanged) or arm `aib_reflex_arm` + `aib_wait_async_event` instead of busy-polling full frames.
