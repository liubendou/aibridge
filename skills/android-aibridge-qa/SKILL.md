---
name: android-aibridge-qa
description: Automated Android build, 1-call aib_run inner loop, Gradle speedup check, 24-point security/perf/audio & 16KB APK audit, UI inspection, touch testing, cold-start/gfxinfo Jank % probe, pixel-level SSIM visual diff, and crash/ANR diagnosis using AIBridge MCP (v3.4.0, unrooted-first). Use after implementing each Android vertical slice or debugging on unrooted/virtual or rooted Android 8-16 devices.
---

# Android AIBridge QA Loop（快速编译 → 装机 → 截图/控件核验 → 零崩溃验收）

Use this runbook after every Android feature slice or bug fix so the user receives a **live-verified** build rather than untested code. Everything below works on **stock unrooted Android 8–16 phones** and emulators using the default `aibridge-mcp` `--profile studio` (23 tools).

## Fast Path: 1-Call Inner Loop (`aib_run`)

For routine UI or feature edits, avoid burning 5–6 separate tool calls. Call **`aib_run`** once:

- `aib_run(project_dir=<path>, deep_link=<optional_url>, include_screenshot=True, include_ui_tree=True)`
- Automatically detects the connected device's ABI (`-Pandroid.injected.build.abi`), runs parallel/cached Gradle build, installs with `--fastdeploy` (auto-fallback if unsupported), launches directly to `deep_link` (if given), wakes the screen, and returns an inline PNG screenshot + compact interactive UI tree + error logcat in one response.
- If the build fails with the same `error_signature` twice in a row, stop and change strategy instead of looping.
- If installation returns `INSTALL_FAILED_USER_RESTRICTED` or `INSTALL_FAILED_UPDATE_INCOMPATIBLE`, surface the returned `hint` to the user immediately.

## Step-by-Step Loop (When Debugging Deeper)

1. **Check Device Readiness (Unrooted-First)**
   - Call `aib_devices(diagnose=True)` to inspect connected phones/emulators, Android version, ABI, OEM toggle hints (e.g. Xiaomi *USB debugging (Security settings)* / *Install via USB*, OPPO *Disable permission monitoring*, vivo *USB simulated clicking*, Samsung *Auto Blocker*), and nearby Android 11–16 Wi-Fi debugging services (mDNS).
   - If no device is attached, call `aib_vm_manage(action="status")` or `aib_vm_manage(action="avd_start", name=<avd>)` (or `action="redroid_start"` on Linux hosts with `binder_linux`).

2. **Speed Up & Build**
   - For slow existing projects, call `aib_speedup(project_dir=<path>)` (and optionally `apply=True` for safe `gradle.properties` flags).
   - Run `aib_gradle_build(project_dir=<path>, task="assembleDebug")` (or `testDebugUnitTest` to inspect structured `failed_tests` from JUnit XML).

3. **Install & Launch**
   - Call `aib_apk_install(apk_path=<apk>, grant_permissions=True, fast_deploy=True)`.
   - Call `aib_app_launch(package_name=<pkg>, force_stop=True)` (or `aib_open_url(url=<deep_link>, package_name=<pkg>)`).

4. **Visual + Structural Inspection**
   - Call `aib_screenshot(full_res=True, return_image=True)` for an inline readable PNG (automatically works on all unrooted phones via `screencap`).
   - Call `aib_ui_tree(interactive_only=True)` for exact clickable `text`, `res_id`, `bounds`, and `center: [x, y]` coordinates. *(If `uiautomator` reports `could not get idle state` due to an infinite animation, rely on `aib_screenshot` or temporarily set `animator_duration_scale 0`.)*

5. **Drive Flows & Check Logs**
   - Interact using `aib_tap(x, y)`, `aib_gesture_swipe(...)`, `aib_input_text(text=...)`, and `aib_keyevent(key=...)`. *(On default `studio` profile, these run over pure ADB and surface exact OEM toggle hints if blocked.)*
   - Before destructive flows on an AVD, save/restore a full-VM snapshot via `aib_vm_manage(action="snapshot_save" / "snapshot_load", serial=..., snapshot_tag="clean_state")`.
   - Call `aib_logcat_tail(package_name=<pkg>, pid=<pid>, level="E")` to confirm `has_crash: false` and `has_anr: false`.

6. **Pre-Ship Audits & Perf**
   - Call `aib_security_audit(project_dir=<path>)` (24-point check; target 0 CRITICAL / 0 HIGH).
   - Call `aib_apk_audit(artifact_path=<apk_or_aab>)` (16 KB ELF64 page-alignment & asset scan).
   - Optionally verify performance with `aib_perf_probe(package_name=<pkg>, measure_cold_start=True)` and visual regressions with `aib_ui_diff(before_path=..., after_path=...)`.
