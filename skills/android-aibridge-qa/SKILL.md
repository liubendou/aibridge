---
name: android-aibridge-qa
description: Automated Android build, 24-point security/perf/audio & 16KB APK audit, install, UI inspection, touch testing, cold-start/gfxinfo Jank % probe, pixel-level SSIM visual diff, crash/ANR diagnosis, and state-rollback verification loop using AIBridge's 36-tool MCP server across 4 editions. Use after implementing each Android vertical slice or when debugging bugs on virtual or physical Android 8-16 devices.
---

# Android AIBridge QA Loop（编译 → 装机 → 视觉与控件双核验 → 零崩溃验收）

Use this runbook after every Android feature slice or bug fix so the user receives a **live-verified** build rather than untested code.

## The 6-Step Closed Verification Loop

1. **Build & Pre-Flight Audit Locally (No Shell Parsing Guesswork)**
   - Call `aib_gradle_build(project_dir=<path>, task="assembleDebug")`.
   - On build failure, read the structured `errors` tail and `error_signature` directly (if the same `error_signature` repeats twice, stop and change strategy — never burn tokens looping).
   - Before shipping or finishing a major slice, run `aib_security_audit(project_dir=<path>)` (require 0 CRITICAL / 0 HIGH) and `aib_apk_audit(artifact_path=<apk>)` (verify 16KB ELF64 page alignment & zero leaked secrets).
   - On success, read the discovered APK path from `apks[0]["path"]`.

2. **Probe Connected Target (4-Edition Auto-Detect)**
   - Call `aib_sysinfo()` to confirm the active edition: **`Kernel` (`kernel_usb` / `mux`)**, **`Root` (`universal_root`)**, **`Virtual` (AVD / Docker Redroid)**, or **`Lite` (locked-BL unrooted Android 8–16 USB or `--wireless <ip:port>`)**.
   - If no physical device is connected, call `aib_vm_manage(action="status")` or `boot_avd` / `start_redroid` to launch **`Virtual` Edition** cleanly.
   - On locked-BL Chinese OEM phones (`Lite` Edition), check `oem_touch_hint` in `sysinfo` if touch injection is restricted.

3. **Install & Launch Cleanly**
   - Call `aib_apk_install(apk_path=<apk>, grant_permissions=True)`.
   - Call `aib_app_launch(package_name=<pkg>, force_stop=True)` to cold-start and obtain the live `pid`.
   - If the app has a non-1080p or foldable display in `Kernel` mode, sync geometry via `aib_display_set_size(width, height)`.

4. **Dual-Mode Visual + Structural Inspection**
   - Call `aib_frame_grab(since_seq=0, save_ppm_path="/tmp/aib_screen.ppm")` for sub-10ms live visual verification (or pass previous `since_seq` when waiting for UI settles — `0 bytes` transferred if unchanged).
   - Call `aib_ui_tree(interactive_only=True)` to get exact clickable nodes, `text`, `res_id`, and pixel `center: [x, y]` coordinates — combining Accessibility precision with AIBridge's sub-millisecond touch injection!

5. **Execute User Flows & Guard With Snapshots**
   - Before testing destructive flows (delete item, reset account, stress input):
     - On **`Virtual` Edition** (AVD), save/restore a 1–2s full-VM snapshot via `aib_vm_manage(action="snapshot_save" / "snapshot_load", serial=..., tag="clean_state")`.
     - On **`Root` / `Kernel` Editions**, snapshot process memory via `aib_snap_create(pid=<pid>, snap_id=0)` and revert instantly with `aib_snap_restore(pid=<pid>, snap_id=0)`.
   - Drive the flows from `APP_SPEC.md` using `aib_tap(x, y)`, `aib_gesture_swipe(...)`, `aib_gesture_pinch(...)`, or `aib_reflex_arm(...)` + `aib_wait_async_event(...)`.

6. **Audit Zero Crashes, Smooth 60/120Hz Frame Budget & Visual Diff**
   - Call `aib_logcat_tail(package_name=<pkg>, pid=<pid>, level="E")` to check for `FATAL EXCEPTION`, uncaught Kotlin exceptions, or `ANR in` traces.
   - Call `aib_perf_probe(package_name=<pkg>, measure_cold_start=True)` to verify cold-start latency, `gfxinfo` Jank % (`A+` / `A`), P95/P99 frame ms, and live PSS memory.
   - Compare before/after screenshots with `aib_ui_diff(before_path=..., after_path=..., out_diff_ppm=...)` to verify exact UI changes (`ssim`, `changed_pixel_percent`, `changed_bbox`).
   - On `Kernel` Edition devices, also enable `aib_telem_subscribe(filter_pid=<pid>, binder=True, crash=True)` and check `aib_telem_poll()` for native `SIGSEGV` PC/fault addresses and Binder AIDL calls.
   - If an ANR appears, activate the `anr-audit-and-fix` skill to diagnose main-thread blocking before retrying.
