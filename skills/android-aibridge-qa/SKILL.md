---
name: android-aibridge-qa
description: Automated Android build, install, UI inspection, touch testing, crash/ANR diagnosis, and state-rollback verification loop using AIBridge's 27-tool MCP server. Use after implementing each Android vertical slice or when debugging bugs on physical Android 8-16 devices.
---

# Android AIBridge QA Loop（编译 → 装机 → 视觉与控件双核验 → 零崩溃验收）

Use this runbook after every Android feature slice or bug fix so the user receives a **live-verified** build rather than untested code.

## The 6-Step Closed Verification Loop

1. **Build Locally (No Shell Parsing Guesswork)**
   - Call `aib_gradle_build(project_dir=<path>, task="assembleDebug")`.
   - On build failure, read the structured `errors` tail directly, fix root cause, and rebuild before touching the phone.
   - On success, read the discovered APK path from `apks[0]["path"]`.

2. **Probe Connected Phone (3-Tier Auto-Detect)**
   - Call `aib_sysinfo()` to confirm whether the connected phone is running **Tier 1 (`kernel_usb` / `mux`)**, **Tier 2 (`universal_root`)**, or **Tier 3 (`universal_shell`, unrooted Android 8–16)**.

3. **Install & Launch Cleanly**
   - Call `aib_apk_install(apk_path=<apk>, grant_permissions=True)`.
   - Call `aib_app_launch(package_name=<pkg>, force_stop=True)` to cold-start and obtain the live `pid`.
   - If the app has a non-1080p or foldable display in Tier 1 mode, sync geometry via `aib_display_set_size(width, height)`.

4. **Dual-Mode Visual + Structural Inspection**
   - Call `aib_frame_grab(since_seq=0, save_ppm_path="/tmp/aib_screen.ppm")` for sub-10ms live visual verification (or pass previous `since_seq` when waiting for UI settles — `0 bytes` transferred if unchanged).
   - Call `aib_ui_tree(interactive_only=True)` to get exact clickable nodes, `text`, `res_id`, and pixel `center: [x, y]` coordinates — combining Accessibility precision with AIBridge's sub-millisecond touch injection!

5. **Execute User Flows & Guard With Snapshots**
   - On Tier 1/2 devices, before testing destructive flows (delete item, reset account, stress input), call `aib_snap_create(pid=<pid>, snap_id=0)` so you can revert instantly with `aib_snap_restore(pid=<pid>, snap_id=0)`.
   - Drive the flows from `APP_SPEC.md` using `aib_tap(x, y)`, `aib_gesture_swipe(...)`, `aib_gesture_pinch(...)`, or `aib_reflex_arm(...)` + `aib_wait_async_event(...)`.

6. **Audit Zero Crashes & Zero ANRs**
   - Call `aib_logcat_tail(package_name=<pkg>, pid=<pid>, level="E")` to check for `FATAL EXCEPTION`, uncaught Kotlin exceptions, or `ANR in` traces.
   - On Tier 1 devices, also enable `aib_telem_subscribe(filter_pid=<pid>, binder=True, crash=True)` and check `aib_telem_poll()` for native `SIGSEGV` PC/fault addresses and Binder AIDL calls.
   - If an ANR appears, activate the `anr-audit-and-fix` skill to diagnose main-thread blocking before retrying.
