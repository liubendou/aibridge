---
name: aibridge
description: Control any Android 8-16 phone from AI coding agents via AIBridge's 3-tier universal engine (Unrooted ADB DEX, Rooted Magisk/KernelSU/APatch module, or Linux 4.4-6.6+ EL1 Kernel USB bridge) and 22-tool MCP server. Use when driving real Android devices for sub-millisecond control, low-latency vision loops, CoW process snapshots, time dilation, or porting AIBridge to custom kernels.
---

# AIBridge Skill

`AIBridge` gives AI coding agents (Claude Code, Cursor, Codex, Windsurf, Antigravity, Cline, OpenClaw) a single 22-tool MCP interface that automatically adapts to any connected Android 8–16 phone across three tiers:

| Tier | Target Phones | Setup Required | Capabilities |
| :--- | :--- | :--- | :--- |
| **Tier 1: EL1 Kernel Mode** | Any unlocked Android kernel (Linux `4.4 → 6.6+`, Non-GKI & GKI; prebuilt for Xiaomi Mi 6 `sagit`) | Patch with `scripts/patch_any_kernel.py` or flash prebuilt boot image | `0.14 ms` USB RTT, `0.31 ms` 500 Hz `hrtimer` gestures, `8.07 ms` frame grab (`0.21 ms / 0 B` idle), `35.24 MiB/s` DMA, `0.43 ms` CoW rollback, time freeze/scale, `TracerPid=0` `.text` patch, Binder UTF-16 AIDL radar |
| **Tier 2: Universal Root Mode** | ~99% of rooted Android 8–16 phones (Snapdragon, Dimensity, Tensor, Exynos; ARM64/ARM32/x86_64) | Flash `aibridge-universal-module.zip` in Magisk / KernelSU / SukiSU / APatch (zero kernel compile) | Persistent `AibUniversalAgent` (`device/prebuilt/aibridge_agent.jar`), auto screen resolution detection, direct `InputManager` taps/Bezier swipe/pinch, on-device RGB + `4×4` grid reflex, `/proc/<pid>/mem` R/W + memory snapshots, TCP file streaming |
| **Tier 3: Universal Unrooted Mode** | Any unmodified retail Android 8–16 phone with USB Debugging | Zero install — `AIBridgeClient(backend="auto")` auto-pushes `aibridge_agent.jar` over `adb` | Direct `InputManager` gestures, auto-scaled frame grab + `since_seq` zero-byte idle check, on-device visual reflex & async push, file push/pull over persistent TCP tunnel (`127.0.0.1:27183`) |

## Quick Start

```bash
# 1. Verify active tier and hardware metrics (auto-selects mux -> kernel_usb -> universal_root -> universal_shell)
python3 host/aibridge_client.py sysinfo --json --yes

# 2. Force a specific backend or multi-device serial if needed
python3 host/aibridge_client.py --backend universal --serial <ADB_SERIAL> sysinfo --json --yes

# 3. Start multi-client USB multiplexer (recommended for Tier 1 when sharing USB across processes)
python3 host/aibridge_muxd.py &

# 4. Run side-by-side benchmark against standard ADB
python3 benchmarks/run_vs_adb_benchmark.py --json --yes
```

## MCP Registration (22 Tools)

```bash
pip install -e .
claude mcp add aibridge -- python3 $(pwd)/host/aibridge_mcp.py
```

Exposed tools (`serverInfo.name = "aibridge"`):
- **System & Display**: `aib_sysinfo`, `aib_display_set_size`
- **Input & Gestures**: `aib_tap`, `aib_gesture_swipe`, `aib_gesture_pinch`
- **Vision & Async Visual Reflex**: `aib_frame_grab`, `aib_reflex_capture_template`, `aib_reflex_arm`, `aib_reflex_status`, `aib_wait_async_event`
- **Memory & Rollback**: `aib_mem_read`, `aib_mem_patch`, `aib_snap_create`, `aib_snap_restore`
- **Time & Telemetry (Tier 1)**: `aib_time_freeze`, `aib_time_resume`, `aib_time_scale`, `aib_telem_subscribe`, `aib_telem_poll`
- **Zero-ADB / High-Speed Files**: `aib_fs_stat`, `aib_fs_push`, `aib_fs_pull`

## Universal Kernel Patcher (Linux 4.4 → 6.6+, Non-GKI & GKI)

Port Tier 1 EL1 Kernel Mode to any Android kernel source tree:

```bash
# Dry-run compatibility audit on any Android kernel source tree
python3 scripts/patch_any_kernel.py /path/to/android-kernel --dry-run --json --yes

# Apply aibridge_compat.h + core C modules + DRM/KMS or MDSS hooks + ConfigFS wiring
python3 scripts/patch_any_kernel.py /path/to/android-kernel --apply --yes
```

## Best Practices for Agents
1. **Always pass `--json --yes`** when invoking CLI tools (`aibridge_client.py`, `patch_any_kernel.py`, `run_vs_adb_benchmark.py`).
2. **Avoid redundant screenshot polling**: pass `since_seq` to `aib_frame_grab` (returns `0 bytes` when unchanged) or arm `aib_reflex_arm` + `aib_wait_async_event`.
3. **Sync resolution on multi-display / foldable devices**: call `aib_display_set_size(width, height)` when screen geometry changes so normalized `0..32767` touch coordinates stay pixel-exact.
4. **Snapshot before risky UI or memory experiments**: call `aib_snap_create(pid)` before mutating state and `aib_snap_restore(pid, snap_id)` to revert cleanly.
