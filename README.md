<div align="center">
  <h1>AIBridge</h1>
  <p><strong>Zero-Pitfall 2026 Android Indie Dev Studio &amp; 31-Tool MCP Server for Claude Code, Cursor, Codex, and Antigravity — Fast · Comprehensive · Accurate · Safe: Auto JDK 21/Daemon Doctor, Android 16/17 Compose+M3 Scaffolder, 20-Point Auditor, 16KB ELF APK/AAB Checker, Indie-4 Flow &amp; 3-Tier Android 8–16 Bridge (0.14 ms Kernel RTT)</strong></p>

  <p>
    <a href="https://github.com/liubendou/aibridge/releases"><img src="https://img.shields.io/github/v/release/liubendou/aibridge" alt="Release"></a>
    <a href="LICENSE"><img src="https://img.shields.io/badge/License-GPLv2%20%2F%20MIT-blue.svg" alt="License"></a>
    <a href="https://modelcontextprotocol.io"><img src="https://img.shields.io/badge/MCP-31%20Tools-green.svg" alt="MCP"></a>
    <a href="README.zh-CN.md">简体中文</a>
  </p>

  <img src="./assets/before-after-demo.gif" alt="Before and After: Standard ADB vs AIBridge Live Benchmark" width="880">
</div>

**AIBridge v3.0** is an open-source **Zero-Pitfall Android Indie Dev Studio** and **30-tool Model Context Protocol (MCP) server** designed around **Fast · Comprehensive · Accurate · Safe** Android development so even first-time builders avoid environment traps, version conflicts, blind AI rewrites, and security/store-rejection bugs. It integrates a zero-sudo JDK 21 / SDK / mirror environment doctor (`aib_env_doctor`), a 2-second Golden Version Matrix Compose + Material 3 + Edge-to-Edge scaffolder (`aib_project_scaffold`, verified live on Gradle 9.2 + AGP 9.0.1), a 12-point static security & Android 14–16 crash auditor (`aib_security_audit`), a 20-pitfall playbook ([ANDROID_PITFALL_PLAYBOOK.md](./docs/ANDROID_PITFALL_PLAYBOOK.md)), the Indie-4 spec-first workflow (`skills/android-indie-flow/`), curated official Google `android/skills` syncing, 5 Gradle/APK/UI-tree/Logcat dev-loop tools, and 22 three-tier hardware control primitives (`AIBridgeClient(backend="auto")` across unrooted Android 8–16 DEX, Magisk/KernelSU/SukiSU/APatch universal root module, and Linux `4.4 → 6.6+` EL1 Kernel Mode at `0.14 ms` RTT, `8.07 ms` frame capture, and `0.43 ms` CoW rollback). Built for **Claude Code**, **Claude Desktop**, **Cursor**, **Codex**, **Windsurf**, **Antigravity**, **Cline**, **Roo Code**, and **OpenClaw**.

---

## 4 Pillars of Zero-Pitfall Android Development (Fast · Comprehensive · Accurate · Safe)

| Pillar | What Pitfall It Eliminates | Built-In `AIBridge v3.0` Tooling |
| :--- | :--- | :--- |
| **Fast** | JRE-only `javac` mismatch, JDK 25 vs Gradle 8 crashes, Gradle Daemon RAM pile-up, slow Maven downloads | **`aib_env_doctor(auto_fix=True)`** (zero-sudo Temurin JDK 21 + zombie daemon cleaner + Aliyun latency probe) + **`aib_project_scaffold`** (2s Golden Matrix Compose+M3+Android 16/17 project) + `error_signature` build-loop circuit breaker |
| **Comprehensive** | Android 14–17 FGS/reflection/large-screen breaks, Edge-to-Edge overlap, `collectAsState` background drain, Nav2/Nav3 mixing, China privacy SDK-before-consent redline | **[2026 Playbook](./docs/ANDROID_PITFALL_PLAYBOOK.md)** + **`sync_official_android_skills.py`** (official Google `jetpack-compose-performance`, `navigation-3`, `edge-to-edge`, `testing-setup`, `anr-audit-and-fix`) + starter `PrivacyConsentGate.kt` |
| **Accurate** | AI blind-coding the wrong app, `GlobalScope`/`!!`/swallowed `CancellationException`, fake `Context` mock tests | **`android-indie-flow`** (6-question interview → 1-page `APP_SPEC.md` sign-off before coding) + live-compiled Golden Version Catalog + **`aib_ui_tree` + `aib_frame_grab`** dual verification |
| **Safe** | Leaked API keys / `.jks` keystores, 4KB `.so` Play Store 16KB rejection, cleartext HTTP, exported components, R8 Release crashes | **`aib_security_audit`** (20-point `0–100` static audit) + **`aib_apk_audit`** (pure-Python ELF64 16KB page-alignment & APK/AAB asset scanner) + Tier 1/2 `aib_snap_create/restore` rollback |

---

## 3-Tier Universal Compatibility (Works on Most Android Phones)

`AIBridgeClient(backend="auto")` automatically probes the highest available tier on any connected Android phone while keeping the **exact same 27-tool MCP interface**:

| Tier | Supported Devices | Installation Effort | Core Capabilities |
| :--- | :--- | :--- | :--- |
| **Tier 1: EL1 Kernel Mode** | Any unlocked Linux `4.4 → 6.6+` Android kernel (Non-GKI MDSS & GKI DRM/KMS; Snapdragon / Dimensity / Tensor / Exynos; prebuilt Mi 6 `sagit` image included) | Run `scripts/patch_any_kernel.py` or flash prebuilt boot image | **`0.14 ms`** USB RTT, **`0.31 ms`** 500 Hz `hrtimer` Bezier/Pinch, **`8.07 ms`** frame grab (`0.21 ms / 0 B` idle), **`35.24 MiB/s`** DMA, **`0.43 ms`** PTE CoW rollback, per-app time freeze/10× scale, `TracerPid=0` `.text` patch, Binder UTF-16 AIDL radar |
| **Tier 2: Universal Root Mode** | **~99% of rooted Android 8–16 phones** (ARM64 / ARM32 / x86_64, any screen resolution, zero kernel compilation) | Flash [`aibridge-universal-module.zip`](https://github.com/liubendou/aibridge/releases) in Magisk / KernelSU / SukiSU / APatch | Persistent `AibUniversalAgent` on `127.0.0.1:27183`, auto screen geometry, direct `InputManager` gestures, on-device RGB + `4×4` grid visual reflex + async push, `/proc/<pid>/mem` R/W + memory snapshots, TCP file streaming |
| **Tier 3: Universal Unrooted Mode** | **Any stock unrooted Android 8–16 phone** with USB Debugging enabled | **Zero install** — auto-deploys 16 KB `device/prebuilt/aibridge_agent.jar` on first call | Direct `InputManager` taps/Bezier swipe/pinch, auto-scaled frame grab with `since_seq` zero-byte idle dedup, on-device visual reflex, persistent TCP binary protocol (no per-action `adb shell` fork overhead) |

---

## Before / After: Without vs. With `AIBridge`

| Dimension | Without `AIBridge` (Raw ADB Wrapper) | With `AIBridge` (Tier 1 Kernel USB; Auto-Fallbacks to Tier 2/3) |
| :--- | :--- | :--- |
| **10-Step Perceive-and-Tap Loop** | `6,912 ms` (`screencap` + `input tap` × 10) | **`89 ms`** (**77.6× faster**; `< 0.05 ms` on-device reflex) |
| **Idle Screen Polling Overhead** | `625.4 ms` + ~1.5 MB PNG + ~1,200 VLM tokens/poll | **`0.21 ms` + `0 bytes` + `0 tokens`** when frame unchanged |
| **App State Recovery on Bad Input** | Force-stop, relaunch, re-navigate (`8–15 s`) | **`0.43 ms` CoW memory rollback** (`dirty_pages` only) |
| **Multi-Device Portability** | Per-action `adb shell` forks on every phone | **One 27-tool MCP across Build/QA, Unrooted, Magisk/KSU & Kernel 4.4–6.6+** |

---

## Zero-Friction Setup: Ask Your AI to Install It

Paste this prompt directly into **Claude Code**, **Cursor**, **Codex**, or **Antigravity**:

> Help me install and configure `https://github.com/liubendou/aibridge`, register its 27-tool MCP server, and run `python3 host/aibridge_client.py sysinfo --json --yes` to auto-detect my connected Android phone.

Or install from the terminal in one command:

```bash
# Option A: Install as an Agent Skill (skills.sh compatible)
npx skills add liubendou/aibridge

# Option B: Install Python CLI & register 27-tool MCP server into Claude Code
pip install -e . && claude mcp add aibridge -- python3 $(pwd)/host/aibridge_mcp.py
```

---

## Comparison: `AIBridge` vs. Mainstream Android Agent Tools

> Reproducible benchmark scripts are in [`benchmarks/`](./benchmarks/). Run `python3 benchmarks/run_vs_adb_benchmark.py --json --yes` on any connected Android phone.

| Metric / Capability | `AIBridge` (Tier 1 Kernel / Tier 2–3 Universal) | `mobile-next/mobile-mcp` | `firerpa/lamda` / `uiautomator2` | Raw `adb` (`platform-tools`) |
| :--- | :---: | :---: | :---: | :---: |
| **Unrooted Retail Android Phones** | **Yes (Tier 3 Auto-DEX, Android 8–16)** | **Yes (Android + iOS)** | **Yes (Android)** | **Yes** |
| **Rooted Magisk/KSU Zero-Compile** | **Yes (Tier 2 Universal Module, ARM64/32/x86)** | Userspace ADB only | Userspace RPC | `su` shell only |
| **Linux 4.4–6.6+ EL1 Kernel Mode** | **Yes (Auto-Patcher + Normalized Touch + Prime CPU)** | Not supported | Not supported | Not supported |
| **Control Ping RTT** | **0.14 ms** (Tier 1) / persistent TCP (Tier 2–3) | ~30–45 ms | ~8–15 ms | 28.5 ms |
| **Touch & Gesture Injection** | **0.31 ms** + **500 Hz Bezier/Pinch** | ~65–90 ms | ~15–25 ms | 65.8 ms |
| **Screen Frame Capture** | **8.07 ms** (`0.21 ms` unchanged, `0 B`) | ~150–600 ms | ~40–120 ms | 625.4 ms |
| **On-Device Visual Reflex** | **RGB + `4×4` Grid + Zero-Polling Async Push** | Host round-trip required | Host/Python script required | Not supported |
| **Process Snapshot / Rollback** | **`0.43 ms` CoW (Tier 1) / `/proc/mem` (Tier 2)** | Not supported | Not supported | Not supported |
| **Per-App Time Freeze / 10× Scale** | **Supported (Tier 1 `vdso` + `posix-timers`)** | Not supported | Not supported | Not supported |
| **Kernel Binder AIDL Decoding** | **UTF-16 interface token + Crash PC (Tier 1)** | Not supported | Userspace logcat only | `logcat` text |
| **iOS Support** | Android only (8–16) | **Yes (Android + iOS)** | Android only | Android only |

### Honest Selection Guide (When to Choose Which)
- **Choose `mobile-next/mobile-mcp`** if you need cross-platform **iOS + Android** UI automation primarily through Accessibility XML trees.
- **Choose `firerpa/lamda` or `uiautomator2`** if you manage large Wi-Fi/cloud fleets using existing `uiautomator2` Python scripts.
- **Choose `AIBridge`** if you want **one 27-tool MCP & Indie-4 spec-first Android workflow that builds, installs, inspects UI trees/logcat, runs immediately on unrooted Android 8–16 phones, unlocks memory R/W & snapshots via a flashable Magisk/KernelSU/APatch module on rooted phones, and scales seamlessly to `0.14 ms` EL1 Kernel Mode with CoW rollback, time dilation, and Binder AIDL tracing** when you patch or flash a Linux `4.4–6.6+` kernel.

---

## 30-Second Minimal Example

```bash
# 1. Auto-detect connected Android device (Tier 1 Kernel -> Tier 2 Root -> Tier 3 Unrooted)
python3 host/aibridge_client.py sysinfo --json --yes

# 2. Target a specific backend or device serial
python3 host/aibridge_client.py --backend universal --serial <DEVICE_SERIAL> sysinfo --json --yes

# 3. Start multi-client USB multiplexer (Tier 1 concurrent host access)
python3 host/aibridge_muxd.py &
```

```python
from host.aibridge_client import AIBridgeClient

with AIBridgeClient(backend="auto") as cli:
    info = cli.sysinfo()                             # Auto-selects kernel_usb / universal_root / universal_shell
    meta, pixels = cli.frame_grab(last_seq=0)        # RGB565 frame (0 bytes if unchanged)
    cli.gesture_swipe(540, 1400, 540, 600, 120)      # Smooth Bezier swipe (500 Hz hrtimer in Tier 1)
    ev = cli.wait_async_event(timeout_ms=1000)       # Zero-polling GESTURE_DONE / REFLEX_HIT push
    print(info["backend"], meta["grab_ms"], ev["event_type"])
```

---

## Host Ecosystem Configuration (Claude Code / Cursor / Codex / Antigravity)

Add to `.mcp.json`, `~/.cursor/mcp.json`, or Antigravity MCP settings:

```json
{
  "mcpServers": {
    "aibridge": {
      "command": "python3",
      "args": ["/absolute/path/to/aibridge/host/aibridge_mcp.py"]
    }
  }
}
```

Exposes **31 tools** (4 zero-pitfall starter/security/binary + 5 Android build/QA + 22 three-tier device bridge):
- **Zero-Pitfall Starter, Security & 16KB Binary Guardrails (4)**: `aib_env_doctor`, `aib_project_scaffold`, `aib_security_audit`, `aib_apk_audit`
- **Build & QA Loop (5)**: `aib_gradle_build`, `aib_apk_install`, `aib_app_launch`, `aib_logcat_tail`, `aib_ui_tree`
- **3-Tier Device Bridge (22)**: `aib_sysinfo`, `aib_display_set_size`, `aib_tap`, `aib_gesture_swipe`, `aib_gesture_pinch`, `aib_frame_grab`, `aib_reflex_capture_template`, `aib_reflex_arm`, `aib_reflex_status`, `aib_wait_async_event`, `aib_mem_read`, `aib_mem_patch`, `aib_snap_create`, `aib_snap_restore`, `aib_time_freeze`, `aib_time_resume`, `aib_time_scale`, `aib_telem_subscribe`, `aib_telem_poll`, `aib_fs_stat`, `aib_fs_push`, `aib_fs_pull`.

### Indie-4 Spec-First Workflow & Official Android Skills (`v2.1.0`)
- **`skills/android-indie-flow/SKILL.md` + `templates/APP_SPEC_TEMPLATE.md`**: Enforces a lean 6-question interview, 2026 open-source stack selection (Jetpack Compose + Material 3 / KMP + CMP / Flutter), and 1-page `APP_SPEC.md` sign-off *before* writing business code.
- **`skills/android-aibridge-qa/SKILL.md`**: Automated `aib_gradle_build` → `aib_apk_install` → `aib_app_launch` → `aib_frame_grab` + `aib_ui_tree` → `aib_logcat_tail` verification loop.
- **Sync curated official Google [`android/skills`](https://github.com/android/skills) (Apache-2.0)** in one command:
  ```bash
  python3 scripts/sync_official_android_skills.py --json --yes
  ```

---

## Installing Tier 2 (Universal Root) or Porting Tier 1 (Any Linux 4.4–6.6+ Kernel)

```bash
# Tier 2 (Zero kernel compile — ~99% of rooted Android 8-16 phones):
# Download dist/aibridge-universal-module.zip from Releases (or build locally):
python3 scripts/build_universal_module.py
# Flash dist/aibridge-universal-module.zip in Magisk / KernelSU / SukiSU / APatch & reboot.

# Tier 1 (Port EL1 Kernel Mode to any Linux 4.4 - 6.6+ GKI or Non-GKI kernel source tree):
python3 scripts/patch_any_kernel.py /path/to/android-kernel --dry-run --json --yes
python3 scripts/patch_any_kernel.py /path/to/android-kernel --apply --yes

# Reference prebuilt boot image safe RAM-boot & flash (Xiaomi Mi 6 sagit):
./scripts/flash_boot_safe.sh --ram-boot out/boot_ai_final.img
./scripts/flash_boot_safe.sh --flash out/boot_ai_final.img
./scripts/flash_boot_safe.sh --restore-orig
```

---

## FAQ

### 1. Do I need a Xiaomi Mi 6 or a custom kernel to use `AIBridge`?
No. Starting with **v2.0.0**, `AIBridge` ships with a 3-tier universal architecture. Any retail Android 8–16 phone with USB Debugging works immediately in **Tier 3** (zero install); any rooted phone works in **Tier 2** via the flashable Magisk/KernelSU/SukiSU/APatch zip (zero kernel compilation); and **Tier 1** provides `aibridge_compat.h` + `scripts/patch_any_kernel.py` to patch Linux `4.4 → 6.6+` Non-GKI MDSS and modern GKI DRM/KMS kernels without hardcoded screen resolution or CPU core assumptions.

### 2. How is `AIBridge` different from `mobile-next/mobile-mcp`?
`mobile-mcp` wraps userspace ADB and Accessibility trees (~30–90 ms action latency, ~150–600 ms screenshots, no memory/snapshot/time primitives). `AIBridge` eliminates per-command ADB shell forks on every phone via a persistent binary DEX agent (Tier 2/3) and can step all the way down to Linux `EL1` (Tier 1) for `0.14 ms` USB RTT, `8.07 ms` frame capture, `0.43 ms` PTE CoW rollback, per-app time dilation, and Binder UTF-16 AIDL tracing.

### 3. Does Tier 1/2 break KernelSU, SukiSU-Ultra, SUSFS, or LSPosed?
No. The Tier 2 universal module follows standard Magisk/KernelSU/APatch `service.sh` conventions, and the Tier 1 Mi 6 reference build natively integrates **SukiSU-Ultra (`builtin` v40600)** and **SUSFS v2.3.0** alongside ZygiskNext and LSPosed.

## License

Kernel patches and GPL kernel modules are licensed under **GPL-2.0**; host Python SDK, multiplexer daemon, MCP server, universal DEX agent, and Agent Skill files are dual-licensed under **MIT / GPL-2.0** (see [LICENSE](./LICENSE)).
