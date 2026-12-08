---
name: aibridge
description: Zero-pitfall 2026 Android/KMP/Flutter dev studio, 112-library OSS arsenal, micro-SFX & AGSL shader kit, perf/visual-diff QA & 36-tool MCP server across 4 editions: Virtual, Lite, Root, and Kernel.
---

# AIBridge Skill (4 Editions · 112-Lib Multi-Stack OSS Arsenal · 36 MCP Tools)

`AIBridge` gives AI coding agents (Claude Code, Cursor, Codex, Windsurf, Antigravity, Cline, OpenClaw) a unified **36-tool MCP interface** built around **Fast · Comprehensive · Accurate · Safe** 2026 Android development, a **112-library Multi-Stack OSS Arsenal (`aib_oss_catalog` + 10 `--packs`)**, **zero-copyright micro-SFX & 5 AGSL shaders (`aib_assets_gen`)**, **perf/jank & SSIM visual diff (`aib_perf_probe`, `aib_ui_diff`)**, and **4 standard editions**:

| Edition | Target Devices | Setup Required | Capabilities |
| :--- | :--- | :--- | :--- |
| **1. `AIBridge Virtual`** | Android AVD (QEMU/KVM), Docker Redroid (Android 14–16), MuMu, LDPlayer, Genymotion | **0 physical phones** (`aib_vm_manage`) | Full dev/QA loop without hardware, 16 KB DEX agent, **1–2s full-VM snapshots (`snapshot_save`/`snapshot_load`)**, multi-container CI |
| **2. `AIBridge Lite`** | **100% locked-BL unrooted Android 8–16** (Xiaomi HyperOS, Huawei/Honor, OPPO/vivo, Samsung, Pixel) | **0 unlock · 0 root** (USB or `--wireless <ip:port>`) | Zero-residue persistent TCP agent (`UID 2000`), `since_seq` zero-byte idle frame check, `4×4` grid visual reflex, auto OEM touch hints & graceful fallback |
| **3. `AIBridge Root`** | ~99% of rooted Android 8–16 phones (Snapdragon/Dimensity/Tensor/Exynos) | Flash 17 KB `aibridge-universal-module.zip` in Magisk/KernelSU/SukiSU/APatch | Boot-persistent daemon, `/proc/<pid>/mem` R/W + snapshots, `FLAG_SECURE` screen grab, `/data` streaming |
| **4. `AIBridge Kernel`** | Any unlocked Linux `4.4 → 6.6+` kernel (Non-GKI MDSS & GKI DRM/KMS; Mi 6 prebuilt included) | `scripts/patch_any_kernel.py` or prebuilt boot image | `0.14 ms` USB RTT, `0.31 ms` 500 Hz `hrtimer` gestures, `8.07 ms` frame grab (`0.21 ms / 0 B` idle), `35.24 MiB/s` DMA, `0.43 ms` CoW rollback, time freeze/scale, Binder UTF-16 radar |

## Companion Indie-Dev Skills
- **`android-indie-flow`**: Mandatory 6-question requirements interview → 1-page `APP_SPEC.md` + 2026 open-source stack selector → user sign-off BEFORE business code.
- **`android-aibridge-qa`**: Automated `aib_gradle_build` → `aib_apk_install` → `aib_app_launch` → `aib_frame_grab` + `aib_ui_tree` → `aib_logcat_tail` verification loop.
- **Official Google Android Skills Sync**: `python3 scripts/sync_official_android_skills.py --json --yes` pulls curated Apache-2.0 skills (`jetpack-compose-performance`, `navigation-3`, `edge-to-edge`, `testing-setup`, `anr-audit-and-fix`) from `github.com/android/skills`.

## Quick Start

```bash
# 1. Auto-detect active edition (Kernel -> Root -> Virtual -> Lite)
python3 host/aibridge_client.py sysinfo --json --yes

# 2. Connect to a locked-BL Android 11-16 phone over Wi-Fi Wireless Debugging (no USB cable!)
python3 host/aibridge_client.py --backend lite --wireless 192.168.1.50:37891 sysinfo --json --yes

# 3. Manage Virtual Edition (AVD / Docker Redroid + 1-2s full-VM snapshots)
python3 scripts/aib_vm.py status --json --yes
python3 scripts/aib_vm.py snapshot-save --serial emulator-5554 --tag clean_state --json --yes

# 4. Run zero-pitfall environment doctor (zero-sudo JDK 21 + daemon cleaner + VM & mirror check)
python3 scripts/aib_doctor.py --auto-fix --json --yes
# 5. Recommend or inject 112 verified 2026 Android/KMP/Flutter OSS libraries + Micro-SFX & AGSL shaders
python3 scripts/aib_catalog.py recommend --prompt "Podcast app with frosted glass, haptics, and waveform" --json --yes
python3 scripts/aib_catalog.py install --project ./MyApp --packs ui_delight,motion_fx,micro_ux,audio_pro --json --yes
python3 scripts/aib_assets.py generate --project ./MyApp --json --yes
python3 scripts/aib_perf.py perf --package com.indie.myapp --cold-start --json --yes
```

## MCP Registration (36 Tools)

```bash
pip install -e .
claude mcp add aibridge -- python3 $(pwd)/host/aibridge_mcp.py
```

Exposed tools (`serverInfo.name = "aibridge"`, `v3.3.0`):
- **Zero-Pitfall Starter, 112-Lib OSS Arsenal, Micro-SFX/AGSL, 24-Point Audit, 16KB Binary & Virtual VM (7)**: `aib_env_doctor`, `aib_project_scaffold`, `aib_oss_catalog`, `aib_assets_gen`, `aib_security_audit`, `aib_apk_audit`, `aib_vm_manage`
- **Android Build, Perf/Jank & Visual Diff QA Loop (7)**: `aib_gradle_build`, `aib_apk_install`, `aib_app_launch`, `aib_logcat_tail`, `aib_ui_tree`, `aib_perf_probe`, `aib_ui_diff`
- **System & Display (2)**: `aib_sysinfo`, `aib_display_set_size`
- **Input & Gestures (3)**: `aib_tap`, `aib_gesture_swipe`, `aib_gesture_pinch`
- **Vision & Async Visual Reflex (5)**: `aib_frame_grab`, `aib_reflex_capture_template`, `aib_reflex_arm`, `aib_reflex_status`, `aib_wait_async_event`
- **Memory & Rollback (4)**: `aib_mem_read`, `aib_mem_patch`, `aib_snap_create`, `aib_snap_restore`
- **Time & Telemetry (5, Kernel Edition)**: `aib_time_freeze`, `aib_time_resume`, `aib_time_scale`, `aib_telem_subscribe`, `aib_telem_poll`
- **High-Speed Files (3)**: `aib_fs_stat`, `aib_fs_push`, `aib_fs_pull`
