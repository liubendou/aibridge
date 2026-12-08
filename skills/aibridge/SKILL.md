---
name: aibridge
description: Zero-pitfall 2026 Android indie dev studio & 3-tier universal device bridge (31-tool MCP server): auto-fixes JDK 21/Gradle daemon pile-up, scaffolds 100/100 Android 16/17 Compose+M3 apps, runs 20-point security/concurrency/privacy audits + 16KB ELF APK/AAB checks, builds APKs, and drives any Android 8-16 phone.
---

# AIBridge Skill

`AIBridge` gives AI coding agents (Claude Code, Cursor, Codex, Windsurf, Antigravity, Cline, OpenClaw) a unified **31-tool MCP interface** built around **Fast · Comprehensive · Accurate · Safe** 2026 Android development:

| Tier | Target Phones | Setup Required | Capabilities |
| :--- | :--- | :--- | :--- |
| **Tier 1: EL1 Kernel Mode** | Any unlocked Android kernel (Linux `4.4 → 6.6+`, Non-GKI & GKI; prebuilt for Xiaomi Mi 6 `sagit`) | Patch with `scripts/patch_any_kernel.py` or flash prebuilt boot image | `0.14 ms` USB RTT, `0.31 ms` 500 Hz `hrtimer` gestures, `8.07 ms` frame grab (`0.21 ms / 0 B` idle), `35.24 MiB/s` DMA, `0.43 ms` CoW rollback, time freeze/scale, `TracerPid=0` `.text` patch, Binder UTF-16 AIDL radar |
| **Tier 2: Universal Root Mode** | ~99% of rooted Android 8–16 phones (Snapdragon, Dimensity, Tensor, Exynos; ARM64/ARM32/x86_64) | Flash `aibridge-universal-module.zip` in Magisk / KernelSU / SukiSU / APatch (zero kernel compile) | Persistent `AibUniversalAgent` (`device/prebuilt/aibridge_agent.jar`), auto screen resolution detection, direct `InputManager` taps/Bezier swipe/pinch, on-device RGB + `4×4` grid reflex, `/proc/<pid>/mem` R/W + memory snapshots, TCP file streaming |
| **Tier 3: Universal Unrooted Mode** | Any unmodified retail Android 8–16 phone with USB Debugging | Zero install — `AIBridgeClient(backend="auto")` auto-pushes `aibridge_agent.jar` over `adb` | Direct `InputManager` gestures, auto-scaled frame grab + `since_seq` zero-byte idle check, on-device visual reflex & async push, persistent TCP tunnel (`127.0.0.1:27183`) |

## Companion Indie-Dev Skills
- **`android-indie-flow`**: Mandatory 6-question requirements interview → 1-page `APP_SPEC.md` + 2026 open-source stack selector → user sign-off BEFORE business code.
- **`android-aibridge-qa`**: Automated `aib_gradle_build` → `aib_apk_install` → `aib_app_launch` → `aib_frame_grab` + `aib_ui_tree` → `aib_logcat_tail` verification loop.
- **Official Google Android Skills Sync**: `python3 scripts/sync_official_android_skills.py --json --yes` pulls curated Apache-2.0 skills (`jetpack-compose-performance`, `navigation-3`, `edge-to-edge`, `testing-setup`, `anr-audit-and-fix`) from `github.com/android/skills`.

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

## MCP Registration (31 Tools)

```bash
pip install -e .
claude mcp add aibridge -- python3 $(pwd)/host/aibridge_mcp.py
```

Exposed tools (`serverInfo.name = "aibridge"`, `v3.1.0`):
- **Zero-Pitfall Starter, Security & 16KB Binary Guardrails (4)**: `aib_env_doctor` (zero-sudo JDK 21 + zombie daemon cleaner + mirror probe), `aib_project_scaffold` (2s Android 16/17 Compose+M3+lifecycle Flow+PrivacyGate app), `aib_security_audit` (20-point security/concurrency/privacy/Android 14–17 audit), `aib_apk_audit` (pure-Python 16KB ELF64 page-alignment & APK/AAB asset scanner)
- **Android Build & QA Loop (5)**: `aib_gradle_build` (with `error_signature` loop breaker + daemon RAM telemetry), `aib_apk_install`, `aib_app_launch`, `aib_logcat_tail`, `aib_ui_tree`
- **System & Display (2)**: `aib_sysinfo`, `aib_display_set_size`
- **Input & Gestures (3)**: `aib_tap`, `aib_gesture_swipe`, `aib_gesture_pinch`
- **Vision & Async Visual Reflex (5)**: `aib_frame_grab`, `aib_reflex_capture_template`, `aib_reflex_arm`, `aib_reflex_status`, `aib_wait_async_event`
- **Memory & Rollback (4)**: `aib_mem_read`, `aib_mem_patch`, `aib_snap_create`, `aib_snap_restore`
- **Time & Telemetry (5, Tier 1)**: `aib_time_freeze`, `aib_time_resume`, `aib_time_scale`, `aib_telem_subscribe`, `aib_telem_poll`
- **High-Speed Files (3)**: `aib_fs_stat`, `aib_fs_push`, `aib_fs_pull`

## Universal Kernel Patcher (Linux 4.4 → 6.6+, Non-GKI & GKI)

```bash
python3 scripts/patch_any_kernel.py /path/to/android-kernel --dry-run --json --yes
python3 scripts/patch_any_kernel.py /path/to/android-kernel --apply --yes
```
