---
name: aibridge
description: Unrooted-first Android dev accelerator & MCP server (v3.5.0): 1-call aib_run (with sideloadable & assert_ui_contains), Gradle speedup, 24-point audit, pure-Python AXML testOnly + 16KB ELF64 + ABI bloat verifier, Rust JNI 16KB scaffold, NDK/Rust doctor & OEM fallback.
---

# AIBridge Skill (v3.5.0 · Unrooted-First · Pure MIT PyPI Package)

`AIBridge` accelerates everyday Android app development on **stock, locked-bootloader, unrooted Android 8–16 phones** (USB or Wi-Fi) and emulators — no root or kernel patching required. The MCP server defaults to **`--profile studio` (23 pure-ADB, unrooted-safe tools)** and complements Google's official `Android CLI`.

## Quick Start (Unified CLI)

```bash
# 1. Check JDK / SDK / Gradle daemons / mirrors
aibridge doctor --json

# 2. List & diagnose unrooted devices (Android version, ABI, OEM toggles, nearby Wi-Fi mDNS)
aibridge devices --diagnose

# 3. Pair an unrooted Android 11-16 phone over Wi-Fi, or reverse a local API port
aibridge pair 192.168.1.50:41234 123456 --connect 192.168.1.50:37891
aibridge reverse 8080

# 4. Diagnose & safely speed up an existing project's Gradle build
aibridge speedup ./MyApp --apply --json

# 5. Fast 1-step edit-verify loop (ABI-filtered build -> fastdeploy install -> deep-link launch -> crash check)
aibridge run ./MyApp --deep-link "myapp://home" --save-screenshot /tmp/screen.png --json

# 6. 24-point static audit & pure-Python 16KB ELF64 APK/AAB check (no SDK needed)
aibridge audit ./MyApp --json
aibridge apk-audit ./MyApp/app/build/outputs/apk/debug/app-debug.apk --json
```

## MCP Registration

```bash
pip install -e .
claude mcp add aibridge -- aibridge-mcp   # defaults to --profile studio (23 unrooted-safe tools)
```

Default `--profile studio` tools (`serverInfo.name = "aibridge"`, `v3.5.0`):
- **Inner Loop & Build (6)**: `aib_run`, `aib_speedup`, `aib_gradle_build`, `aib_apk_install`, `aib_app_launch`, `aib_logcat_tail`
- **Device & UI Interaction (8)**: `aib_devices`, `aib_screenshot` (inline PNG), `aib_ui_tree`, `aib_tap`, `aib_gesture_swipe`, `aib_input_text`, `aib_keyevent`, `aib_open_url`
- **Environment, Scaffold & Assets (4)**: `aib_env_doctor`, `aib_project_scaffold`, `aib_oss_catalog`, `aib_assets_gen`
- **Audit, Perf & VM (5)**: `aib_security_audit`, `aib_apk_audit`, `aib_perf_probe`, `aib_ui_diff`, `aib_vm_manage`

Optional opt-in profiles (via `--profile` or `AIBRIDGE_PROFILE`): `lite` (30, persistent unrooted DEX agent), `root` (38), `kernel` / `all` (43) — see `docs/KERNEL_AND_ROOT_EDITION.md`.

## Companion Skills
- **`android-indie-flow`**: 6-question interview → 1-page `APP_SPEC.md` before building a new app or major feature.
- **`android-aibridge-qa`**: Automated build → install → launch → screenshot/UI-tree → crash-check verification loop (prefer `aib_run` for single-call iterations).
