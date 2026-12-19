# Optional Root & Kernel Editions

Most Android developers do **not** need this document. The default `aibridge` CLI and `aibridge-mcp` (`--profile studio`, 23 tools) run on **100% stock, locked-bootloader, unrooted Android 8–16 phones** and emulators using standard ADB, with zero root, zero kernel patches, and a pure **MIT** PyPI package.

This guide documents the **optional** opt-in editions for QA engineers, security researchers, and hardware/kernel tinkerers who run rooted test devices or compile custom Android kernels.

> **Licensing note**: `kernel_patches/**` and `include/uapi/linux/**` are licensed under **GPL-2.0-only** ([`LICENSES/GPL-2.0-only.txt`](../LICENSES/GPL-2.0-only.txt)) and are excluded from the `aibridge` PyPI package (`MANIFEST.in`). They are kept in a self-contained subtree so they can be mirrored into a standalone `aibridge-kernel` repository cleanly.

---

## 1. Opt-In MCP Profiles

Start `aibridge-mcp` with an explicit `--profile` (or set `AIBRIDGE_PROFILE`):

| Profile | Tools | Target | Extra Capabilities |
| :--- | :---: | :--- | :--- |
| `studio` *(default)* | 23 | Unrooted phones & emulators (pure ADB) | `aib_run`, `aib_speedup`, build/install/launch/logcat, screenshot, UI tree, tap/swipe/text/key/deep-link, doctor, scaffold, catalog, assets, audit, apk-audit, perf, diff, vm |
| `lite` | 30 | Unrooted phones + optional persistent DEX agent | Adds `aib_sysinfo`, `aib_display_set_size`, `aib_gesture_pinch`, `aib_frame_grab` (RGB565 + `since_seq` dedup), `aib_fs_stat`, `aib_fs_push`, `aib_fs_pull` |
| `root` | 38 | Rooted test devices (Magisk / KernelSU / APatch) | Adds `aib_mem_read`, `aib_mem_patch`, `aib_snap_create`, `aib_snap_restore`, `aib_reflex_*`, `aib_wait_async_event` |
| `kernel` / `all` | 43 | Custom Linux 4.4–6.6+ EL1 kernel builds | Adds `aib_time_freeze`, `aib_time_resume`, `aib_time_scale`, `aib_telem_subscribe`, `aib_telem_poll` |

Example `.mcp.json` for a rooted test device:

```json
{
  "mcpServers": {
    "aibridge": {
      "command": "aibridge-mcp",
      "args": ["--profile", "root"]
    }
  }
}
```

---

## 2. `Lite` Edition (Unrooted Persistent DEX Agent)

When using `--profile lite` or `AIBridgeClient(backend="lite")`, `AIBridge` pushes `device/prebuilt/aibridge_agent.jar` (~17 KB DEX, compiled with `javac --release 8` + `d8 --min-api 26`) to `/data/local/tmp/aibridge_agent.jar` with `chmod 0444` (required by Android 14+ Safer Dynamic Code Loading) and runs it as `uid=2000` (`shell`) over an abstract Unix socket (`localabstract:aibridge_agent`) checking peer UID `∈ {0, 2000}`.

- If an unrooted stock ROM restricts `VirtualDisplay` mirroring for `uid=2000`, `AibUniversalAgent` stays up for control/input/FS and `aib_screenshot` falls back to `adb exec-out screencap -p`.
- Startup logs are written to `/data/local/tmp/aibridge_agent.log` and surfaced automatically if launch fails.
- Rebuilding the agent JAR from source:
  ```bash
  aibridge build-agent --json
  ```

---

## 3. `Root` Edition (Universal Magisk / KernelSU / SukiSU / APatch Module)

Runs the same `aibridge_agent.jar` as a boot-persistent daemon (`uid=0`) on rooted ARM64/ARM32/x86_64 Android 8–16 devices without compiling a kernel:

```bash
aibridge build-module --json
# Flash dist/aibridge-universal-module.zip in Magisk / KernelSU / SukiSU / APatch & reboot.
```

Adds `/proc/<pid>/mem` read/write and userspace memory snapshots (`aib_snap_create` / `aib_snap_restore`), direct `/data` file transfers, and `FLAG_SECURE` surface capture when running as `uid=0`.

---

## 4. `Kernel` Edition (Linux 4.4–6.6+ EL1 USB Gadget)

See [`kernel_patches/README.md`](../kernel_patches/README.md) for the canonical source layout (`kernel_patches/new_files/`), the automated vs. manual hook boundary, and the Xiaomi Mi 6 (`sagit`) reference patch (`sagit_ai_kernel_final.patch`).

```bash
# Dry-run automated Kbuild / DRM / MDSS registration on a kernel source tree
aibridge patch-kernel /path/to/android-kernel --dry-run --json --yes
aibridge patch-kernel /path/to/android-kernel --apply --yes

# Multi-client local Unix-socket multiplexer (0700 socket dir, JSON + base64)
aibridge-muxd &

# Reference Mi 6 (sagit) safe RAM-boot & flash helpers
./scripts/flash_boot_safe.sh --ram-boot out/boot_ai_final.img
./scripts/flash_boot_safe.sh --flash out/boot_ai_final.img
./scripts/flash_boot_safe.sh --restore-orig
```

### Reference Kernel-Mode Microbenchmarks (Xiaomi Mi 6 / Android 15)

Measured against standard `adb` via [`benchmarks/run_vs_adb_benchmark.py`](../benchmarks/run_vs_adb_benchmark.py) on a single Mi 6 (`sagit`) with the custom kernel flashed (not representative of unrooted `studio` mode):

| Operation | Raw `adb` | `Kernel` Edition (EL1 USB) |
| :--- | :---: | :---: |
| Control ping RTT | `28.5 ms` | `0.14 ms` |
| Touch injection | `65.8 ms` | `0.31 ms` |
| Frame capture | `625.4 ms` (full-res PNG) | `8.07 ms` (cached `270×480` RGB565; `0.21 ms` / `0 B` unchanged) |
| Bulk DMA push/sink | — | `35.24 MiB/s` |
| Process CoW rollback | — | `0.43 ms` |
