<div align="center">
  <h1>sagit-ai-kernel</h1>
  <p><strong>Kernel-Level USB Bridge &amp; 21-Tool MCP Server for Claude Code, Cursor, Codex, and Antigravity — Cutting Android Control Latency from 28.5 ms to 0.14 ms and Frame Capture from 625.4 ms to 8.1 ms</strong></p>

  <p>
    <a href="https://github.com/liubendou/sagit-ai-kernel/releases"><img src="https://img.shields.io/github/v/release/liubendou/sagit-ai-kernel" alt="Release"></a>
    <a href="LICENSE"><img src="https://img.shields.io/badge/License-GPLv2%20%2F%20MIT-blue.svg" alt="License"></a>
    <a href="https://modelcontextprotocol.io"><img src="https://img.shields.io/badge/MCP-21%20Tools-green.svg" alt="MCP"></a>
    <a href="README.zh-CN.md">简体中文</a>
  </p>

  <img src="./assets/before-after-demo.gif" alt="Before and After: Standard ADB vs sagit-ai-kernel Live Benchmark" width="880">
</div>

**sagit-ai-kernel** is an open-source C and Python kernel-level USB gadget driver, Copy-on-Write process state engine, and Model Context Protocol (MCP) server built for AI coding agents operating physical Android hardware (Xiaomi Mi 6 `sagit` / Qualcomm Snapdragon 835 MSM8998 / LineageOS 22.2 Android 15). Instead of routing every agent action through userspace `adbd`, shell forks, and PNG `screencap` serialization, it binds a dedicated 4-endpoint vendor USB interface (`0xFF/0xA1/0x01`) pinned to an isolated 2.45 GHz Kryo 280 big core (`CPU 7`). In live hardware benchmarks, it reduces control round-trip latency by **99.5%** (`28.5 ms` to `0.14 ms`), accelerates screen capture by **77x** (`625.4 ms` to `8.07 ms`, or `0.21 ms` with `0 bytes` transferred when idle), and adds kernel primitives unavailable in ADB—including `0.43 ms` CoW process rollback, `0 ms` perceived per-app time freeze, `ptrace`-less live `.text` patching, and Binder UTF-16 AIDL interface decoding—while preserving SukiSU-Ultra, SUSFS v2.3.0, and LSPosed. Built for **Claude Code**, **Claude Desktop**, **Cursor**, **Codex**, **Windsurf**, **Antigravity**, **Cline**, **Roo Code**, and **OpenClaw**.

---

## Before / After: Without vs. With `sagit-ai-kernel`

| Dimension | Without `sagit-ai-kernel` (Raw ADBWrapper) | With `sagit-ai-kernel` (Kernel USB + CPU 7) |
| :--- | :--- | :--- |
| **10-Step Perceive-and-Tap Loop** | `6,912 ms` (`screencap` + `input tap` x 10) | **`89 ms`** (**77.6x faster**; `0.04 ms` in-kernel reflex) |
| **Idle Screen Polling Overhead** | `625.4 ms` + ~1.5 MB PNG + ~1,200 VLM tokens/poll | **`0.21 ms` + `0 bytes` + `0 tokens`** when frame unchanged |
| **App State Recovery on Bad Input** | Force-stop, relaunch, re-navigate (`8–15 s`) | **`0.43 ms` CoW memory rollback** (`dirty_pages` only) |
| **Concurrent Host Agent Access** | `adbd` bottleneck / port contention | **`aibridge_muxd` multi-client sharing** + `35.24 MiB/s` DMA |

---

## Zero-Friction Setup: Ask Your AI to Install It

Paste this prompt directly into **Claude Code**, **Cursor**, **Codex**, or **Antigravity**:

> Help me install and configure `https://github.com/liubendou/sagit-ai-kernel`, register its 21-tool MCP server, and run `python3 host/aibridge_client.py sysinfo --json --yes` to verify the link.

Or install from the terminal in one command:

```bash
# Option A: Install as an Agent Skill (skills.sh compatible)
npx skills add liubendou/sagit-ai-kernel

# Option B: Install Python CLI & register MCP server into Claude Code
pip install -e . && claude mcp add sagit-ai-kernel -- python3 $(pwd)/host/aibridge_mcp.py
```

---

## Comparison: `sagit-ai-kernel` vs. Mainstream Android Agent Tools

> Reproducible benchmark scripts are in [`benchmarks/`](./benchmarks/). Run `python3 benchmarks/run_vs_adb_benchmark.py --json --yes` on live hardware.

| Metric / Capability | `sagit-ai-kernel` | `mobile-next/mobile-mcp` | `firerpa/lamda` / `uiautomator2` | Raw `adb` (`platform-tools`) |
| :--- | :---: | :---: | :---: | :---: |
| **Transport Layer** | **EL1 Kernel DWC3 USB IRQ + 8x64KB DMA** | Userspace ADB + Accessibility | Userspace RPC Daemon (`atx`/gRPC) | Userspace `adbd` + `sh` fork |
| **Control Ping RTT** | **0.14 ms** (min `0.101 ms`) | ~30–45 ms | ~8–15 ms | 28.5 ms |
| **Touch Tap Latency** | **0.31 ms** + **500 Hz `hrtimer` Bezier/Pinch** | ~65–90 ms | ~15–25 ms | 65.8 ms |
| **Screen Frame Capture** | **8.07 ms** (`0.21 ms` unchanged, `0 B`) | ~150–600 ms | ~40–120 ms | 625.4 ms |
| **On-Device Visual Reflex** | **`< 0.05 ms` in-kernel (RGB + 4x4 Grid)** | Host round-trip required | Host/Python script required | Not supported |
| **CoW Process Snapshot / Rollback** | **`0.43 ms` restore (`do_wp_page` CoW)** | Not supported | Not supported | Not supported |
| **Per-App Time Freeze / 10x Scale** | **Supported (`vdso` + `posix-timers`)** | Not supported | Not supported | Not supported |
| **`ptrace`-less `.text` Live Patch** | **`0.43 ms` (`TracerPid = 0`)** | Not supported | Frida (userspace hook) | Not supported |
| **Kernel Binder AIDL Decoding** | **UTF-16 interface token + Crash PC** | Not supported | Userspace logcat only | `logcat` text |
| **Zero-ADB FBE `/data` Bulk I/O** | **35.24 MiB/s DMA + exact `FS_STAT`** | Via `adb push/pull` | HTTP/gRPC upload | Via `adbd` |
| **Unmodified Stock Phones / iOS** | Requires unlocked BL (`sagit` tree included) | **Yes (Android + iOS)** | **Yes (Android)** | **Yes** |

### Honest Selection Guide (When to Choose Which)
- **Choose `mobile-next/mobile-mcp`** if you need cross-platform **iOS + stock unrooted Android** UI automation via Accessibility trees without flashing a custom boot image.
- **Choose `firerpa/lamda` or `uiautomator2`** if you manage fleets of unmodified retail Android devices over Wi-Fi/RPC.
- **Choose `sagit-ai-kernel`** if you have an unlocked Android test device (native Xiaomi Mi 6 `sagit` build ready; portable ~2,400 LoC kernel patch for other Linux 4.x/5.x trees) and want **sub-millisecond hardware control, 8 ms vision loops, millisecond CoW process rollback, per-app time dilation, and kernel-level Binder/crash telemetry** inside Claude Code, Cursor, or Antigravity.

---

## 30-Second Minimal Example

```bash
# 1. Non-interactive JSON health & benchmark check (AI-friendly exit codes)
python3 host/aibridge_client.py sysinfo --json --yes
python3 host/aibridge_client.py bench --json --yes

# 2. Start multi-client USB multiplexer so MCP + file sync + CLI run concurrently
python3 host/aibridge_muxd.py &
```

```python
from host.aibridge_client import AIBridgeClient

with AIBridgeClient() as cli:  # Auto-shares via /tmp/aibridge_mux.sock if muxd is running
    meta, pixels = cli.frame_grab(last_seq=0)        # 8.07 ms RGB565 frame
    cli.gesture_swipe(540, 1400, 540, 600, 120)      # 500 Hz kernel hrtimer Bezier swipe
    ev = cli.wait_async_event(timeout_ms=1000)       # Zero-polling EP1 IN GESTURE_DONE push
    print(meta["grab_ms"], ev["event_type"])
```

---

## Host Ecosystem Configuration (Claude Code / Cursor / Codex / Antigravity)

Add to `.mcp.json`, `~/.cursor/mcp.json`, or Antigravity MCP settings:

```json
{
  "mcpServers": {
    "sagit-ai-kernel": {
      "command": "python3",
      "args": ["/absolute/path/to/sagit-ai-kernel/host/aibridge_mcp.py"]
    }
  }
}
```

Exposes **21 tools**: `aib_sysinfo`, `aib_tap`, `aib_gesture_swipe`, `aib_gesture_pinch`, `aib_frame_grab`, `aib_reflex_capture_template`, `aib_reflex_arm`, `aib_reflex_status`, `aib_wait_async_event`, `aib_mem_read`, `aib_mem_patch`, `aib_snap_create`, `aib_snap_restore`, `aib_time_freeze`, `aib_time_resume`, `aib_time_scale`, `aib_telem_subscribe`, `aib_telem_poll`, `aib_fs_stat`, `aib_fs_push`, `aib_fs_pull`.

---

## Safe Kernel Flashing & Rollback (Xiaomi Mi 6 `sagit`)

```bash
# Step 1: Zero-flash RAM boot first (0 bytes written to flash; reboot restores stock)
./scripts/flash_boot_safe.sh --ram-boot out/boot_ai_final.img

# Step 2: Persist to /dev/block/sde40 with automatic SHA-256 readback verification
./scripts/flash_boot_safe.sh --flash out/boot_ai_final.img

# Instant rollback to untouched stock boot_orig.img at any time
./scripts/flash_boot_safe.sh --restore-orig
```

---

## FAQ

### 1. How is `sagit-ai-kernel` different from `mobile-next/mobile-mcp`?
`mobile-mcp` wraps userspace ADB and Accessibility services (~30–90 ms action latency, ~150–600 ms screenshots, no memory/time/snapshot primitives). `sagit-ai-kernel` moves the USB endpoint, input device, CoW page-fault tracker, `vdso` clock scaler, and Binder/signal hooks directly into the Linux kernel (`EL1`), cutting RTT to `0.14 ms` and adding process rollback and live `.text` patching.

### 2. Can I port `sagit-ai-kernel` to other Android devices beyond Xiaomi Mi 6?
Yes. The core modules (`f_aibridge.c`, `aibridge_snap.c`, `aibridge_time.c`, `aibridge_telem.c`, `aibridge_frame.c`) are standalone C files in [`kernel_patches/new_files/`](./kernel_patches/new_files/) plus a clean diff in [`kernel_patches/sagit_ai_kernel_final.patch`](./kernel_patches/sagit_ai_kernel_final.patch) adaptable to any ConfigFS DWC3 Android kernel tree.

### 3. Does it break KernelSU, SUSFS, or LSPosed?
No. The build natively integrates **SukiSU-Ultra (`builtin` v40600)** and **SUSFS v2.3.0 (`NON-GKI`)** with all 9 hiding features enabled, verified live alongside ZygiskNext and `lspd`.

## License

Kernel patches and GPL kernel modules are licensed under **GPL-2.0**; host Python SDK, multiplexer daemon, MCP server, and Agent Skill files are dual-licensed under **MIT / GPL-2.0** (see [LICENSE](./LICENSE)).
