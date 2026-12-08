<div align="center">
  <h1>AIBridge</h1>
  <p><strong>Zero-Pitfall 2026 Android/KMP/Flutter Dev Studio, 112-Library OSS Arsenal, Micro-SFX &amp; AGSL Shader Kit, Perf/Visual-Diff QA &amp; 36-Tool MCP Server (4 Editions: Virtual · Lite · Root · Kernel)</strong></p>

  <p>
    <a href="https://github.com/liubendou/aibridge/releases"><img src="https://img.shields.io/github/v/release/liubendou/aibridge" alt="Release"></a>
    <a href="LICENSE"><img src="https://img.shields.io/badge/License-GPLv2%20%2F%20MIT-blue.svg" alt="License"></a>
    <a href="https://modelcontextprotocol.io"><img src="https://img.shields.io/badge/MCP-36%20Tools-green.svg" alt="MCP"></a>
    <a href="docs/OSS_LIBRARY_ARSENAL.md"><img src="https://img.shields.io/badge/2026%20OSS%20Arsenal-112%20Libs-blue.svg" alt="112 Libs"></a>
    <a href="README.zh-CN.md">简体中文</a>
  </p>

  <img src="./assets/before-after-demo.gif" alt="Before and After: Standard ADB vs AIBridge Live Benchmark" width="880">
</div>

**AIBridge v3.3** is an open-source **Zero-Pitfall 2026 Multi-Stack Mobile Dev Studio**, **112-Library Open-Source Arsenal & Auto-Injector**, **Procedural Micro-SFX & AGSL Shader Generator**, **Quantitative Perf/Jank & Visual Diff QA Engine**, and **36-tool Model Context Protocol (MCP) server** designed around **Fast · Comprehensive · Accurate · Safe** Android development. It integrates a zero-sudo JDK 21 / SDK / daemon RAM / mirror environment doctor (`aib_env_doctor`), a 2-second Golden Version Matrix Compose + Material 3 + Edge-to-Edge + Android 16/17 scaffolder with one-command OSS packs (`aib_project_scaffold`), a curated 112-library 2026 Android/KMP/Flutter UI/Animation/Motion/Micro-UX/Audio/3D/AI catalog & idempotent injector (`aib_oss_catalog` — see [OSS_LIBRARY_ARSENAL.md](./docs/OSS_LIBRARY_ARSENAL.md)), a royalty-free 6-sound micro-SFX `.wav` synthesizer & 5 Android 13+ AGSL RuntimeShader generator (`aib_assets_gen`, live-compiled in [examples/aibridge-showcase](./examples/aibridge-showcase)), a 24-point static security/perf/audio-leak/privacy/Android 14–17 auditor (`aib_security_audit`), a pure-Python ELF64 16KB memory page-alignment & APK/AAB release checker (`aib_apk_audit`), quantitative cold-start/`gfxinfo` Jank % + pixel-level SSIM visual diff QA (`aib_perf_probe`, `aib_ui_diff`), the Indie-4 spec-first workflow (`skills/android-indie-flow/`), curated official Google `android/skills` syncing, and 22 device bridge primitives spanning **4 standard editions** (`Virtual`, `Lite`, `Root`, `Kernel`). Built for **Claude Code**, **Claude Desktop**, **Cursor**, **Codex**, **Windsurf**, **Antigravity**, **Cline**, **Roo Code**, and **OpenClaw**.

---

## 2026 Open-Source Library Arsenal (112 Verified Libraries · 10 Packs · Micro-SFX & AGSL Kit)

Stop letting AI hallucinate dead Accompanist modules, deprecated ExoPlayer 2, or mismatched Maven/pub.dev versions. **`aib_oss_catalog`** ([full 112-library matrix](./docs/OSS_LIBRARY_ARSENAL.md)) covers **Android/Compose, KMP/CMP, 3D Filament/SceneView, Security/Sentry, and 21 Flutter 2026 packages** — plus **`aib_assets_gen`** drops in 6 royalty-free Apple-grade `.wav` micro-SFX files (`res/raw/sfx_*.wav`) and 5 Android 13+ AGSL RuntimeShaders (`AgslShaders.kt` with Android 8–12 fallbacks), verified live-compiled in [`examples/aibridge-showcase`](./examples/aibridge-showcase):

| Preset Pack (`--packs`) | Included Highlights (2026 Latest Stable) |
| :--- | :--- |
| **`ui_delight`** | **Haze 2.1** frosted glass, **Squircle 2.0**, **Lucide** 1,500+ icons, **Sonner** stacked toasts, **MaterialKolor 6.1**, **SplashScreen 1.2** + `ExpressiveTokens.kt` + 5 **AGSL Shaders** |
| **`motion_fx`** | **Lottie 6.7**, **Konfetti 2.2**, **Compose Shimmer 1.5**, **Graphics Shapes 1.1**, **Orbital 0.4** + 5 **AGSL Shaders** (catalog also includes **Rive 11.17**, **Compottie 2.3**, **Backdrop 2.0** Liquid Glass, **SceneView 4.76** 3D) |
| **`micro_ux`** | **Reorderable 3.1**, **Swipe2 1.3**, **Cascade 2.3**, **DynamicAnimation 1.1**, **Immutable Collections 0.5** + runnable **`MicroMotion.kt`** (`pressBounce`, `shakeOnTrigger`, `HapticPreset`) |
| **`audio_pro`** | **Media3 1.11** (ExoPlayer + Compose UI + Session + Transformer/Effect/HLS/DASH), **AudioWaveform 1.1**, **Oboe 1.11**, **Vosk 0.3.75** offline ASR + **`UiSoundEngine.kt`** + **6 Royalty-Free `.wav` Micro-SFX** |
| **`ai_chat` / `data_pro` / `media_camera`** | **Markdown M3**, **Ktor 3.4**, **Vico 3.4** charts, **Calendar 2.10**, **Room 2.8**, **DataStore 1.3**, **Paging 3.5**, **Coil 3.7**, **Telephoto 0.19**, **CameraX Compose 1.7**, **Quickie**, **LiteRT 2.4**, **MediaPipe GenAI**, **MapLibre 13.8** |
| **`kmp_pro` / `security_obs` / `perf_qa`** | **SQLDelight 2.4**, **Decompose 3.6**, **Cupertino CMP 3.0**, **Google Tink 1.23**, **Sentry 8.67**, **Rebugger 1.0**, **Paparazzi/Roborazzi**, **ProfileInstaller 1.4**, **LeakCanary 2.14**, **Turbine 1.2** (+ 21 **Flutter 2026** packages!) |

```bash
# Scaffold a polished Android app with UI Glass, Motion FX, Tactile Micro-UX & Pro Audio + 6 WAV SFX + 5 AGSL Shaders:
python3 scripts/aib_scaffold.py --name SonicGlass --package com.indie.sonicglass --out ./SonicGlass --packs ui_delight,motion_fx,micro_ux,audio_pro --json --yes

# Or synthesize micro-SFX + AGSL shaders, measure Jank % / cold-start, and run pixel-level SSIM visual diff:
python3 scripts/aib_assets.py generate --project ./MyApp --json --yes
python3 scripts/aib_perf.py perf --package com.indie.myapp --cold-start --json --yes
python3 scripts/aib_perf.py diff --before /tmp/v1.ppm --after /tmp/v2.ppm --out-diff /tmp/diff.ppm --json --yes
```

---

## 4 Pillars of Zero-Pitfall Android Development (Fast · Comprehensive · Accurate · Safe)

| Pillar | What Pitfall It Eliminates | Built-In `AIBridge v3.3` Tooling |
| :--- | :--- | :--- |
| **Fast** | JRE-only `javac` mismatch, JDK 25 vs Gradle 8 crashes, Gradle Daemon RAM pile-up, slow Maven downloads | **`aib_env_doctor(auto_fix=True)`** (zero-sudo Temurin JDK 21 + zombie daemon cleaner + Aliyun latency probe) + **`aib_project_scaffold`** (2s Golden Matrix Compose+M3+Android 16/17 project) + `error_signature` build-loop circuit breaker |
| **Comprehensive** | Android 14–17 FGS/reflection/large-screen breaks, Edge-to-Edge overlap, `collectAsState` background drain, Nav2/Nav3 mixing, China privacy SDK-before-consent redline | **[2026 Playbook](./docs/ANDROID_PITFALL_PLAYBOOK.md)** + **`sync_official_android_skills.py`** (official Google `jetpack-compose-performance`, `navigation-3`, `edge-to-edge`, `testing-setup`, `anr-audit-and-fix`) + starter `PrivacyConsentGate.kt` |
| **Accurate** | AI blind-coding the wrong app, `GlobalScope`/`!!`/swallowed `CancellationException`, fake `Context` mock tests | **`android-indie-flow`** (6-question interview → 1-page `APP_SPEC.md` sign-off before coding) + live-compiled Golden Version Catalog + **`aib_ui_tree` + `aib_frame_grab`** dual verification |
| **Safe** | Leaked API keys / `.jks` keystores, 4KB `.so` Play Store 16KB rejection, audio/media leaks, unstable Compose UiState, R8 Release crashes | **`aib_security_audit`** (24-point `0–100` static audit) + **`aib_apk_audit`** (pure-Python ELF64 16KB page-alignment & APK/AAB asset scanner) + **Virtual** 1–2s VM snapshots (`aib_vm_manage`) & **Root / Kernel** `aib_snap_create/restore` rollback |

---

## 4 Editions — One Unified 36-Tool MCP (Zero Phone → Locked-BL → Root → Kernel)

`AIBridgeClient(backend="auto")` automatically detects your environment and selects the best edition with **zero code changes**:

| Edition | Target Devices | Setup Requirement | Core Capabilities |
| :--- | :--- | :--- | :--- |
| **1. `AIBridge Virtual`** | **Android AVD** (QEMU/KVM), **Docker Redroid** (Android 14–16), MuMu, LDPlayer, Genymotion | **0 physical phones** (`aib_vm_manage` one-command boot) | Full zero-pitfall dev & QA loop with no phone; architecture-independent 16 KB DEX agent; **1–2s full-VM snapshots (`snapshot_save` / `snapshot_load`)**; CI multi-container concurrency |
| **2. `AIBridge Lite`** | **100% locked-BL, unrooted retail Android 8–16** (Xiaomi HyperOS, Huawei/Honor, OPPO/vivo, Samsung, Pixel) | **0 unlock · 0 root** (USB Debugging or Android 11–16 `--wireless <ip:port>`) | Zero-residue persistent binary TCP agent (`UID 2000`), `since_seq` zero-byte idle frame dedup, on-device `4×4` grid visual reflex, plus **auto OEM touch-permission hints & graceful fallback** |
| **3. `AIBridge Root`** | **~99% of rooted Android 8–16 phones** (Snapdragon / Dimensity / Tensor / Exynos; ARM64/32/x86_64) | Flash 17 KB [`aibridge-universal-module.zip`](https://github.com/liubendou/aibridge/releases) in Magisk / KernelSU / SukiSU / APatch (**0 kernel compile**) | Boot-persistent daemon, **`/proc/<pid>/mem` R/W & memory snapshots**, `FLAG_SECURE` screen capture, direct `/data` streaming |
| **4. `AIBridge Kernel`** | Any unlocked Linux `4.4 → 6.6+` Android kernel (Non-GKI MDSS & GKI DRM/KMS; Mi 6 `sagit` prebuilt included) | Run `scripts/patch_any_kernel.py` or flash prebuilt boot image | **`0.14 ms`** USB RTT, **`0.31 ms`** 500 Hz `hrtimer` Bezier/Pinch, **`8.07 ms`** frame grab (`0.21 ms / 0 B` idle), **`35.24 MiB/s`** DMA, **`0.43 ms`** CoW rollback, time freeze/10× scale, Binder UTF-16 AIDL radar |

---

## Before / After: Without vs. With `AIBridge`

| Dimension | Without `AIBridge` (Raw ADB Wrapper) | With `AIBridge` (`Kernel` EL1 USB; Auto-Fallbacks to `Root` / `Virtual` / `Lite`) |
| :--- | :--- | :--- |
| **10-Step Perceive-and-Tap Loop** | `6,912 ms` (`screencap` + `input tap` × 10) | **`89 ms`** (**77.6× faster**; `< 0.05 ms` on-device reflex) |
| **Idle Screen Polling Overhead** | `625.4 ms` + ~1.5 MB PNG + ~1,200 VLM tokens/poll | **`0.21 ms` + `0 bytes` + `0 tokens`** when frame unchanged |
| **App State Recovery on Bad Input** | Force-stop, relaunch, re-navigate (`8–15 s`) | **`0.43 ms` CoW rollback (`Kernel`) / `/proc/mem` (`Root`) / 1–2s VM snapshots (`Virtual`)** |
| **Multi-Device Portability** | Per-action `adb shell` forks on every phone | **One 36-tool MCP across 112-Lib Arsenal, Micro-SFX/AGSL, Perf/Diff QA & 4 Editions (`Virtual` · `Lite` · `Root` · `Kernel`)** |

---

## Zero-Friction Setup: Ask Your AI to Install It

Paste this prompt directly into **Claude Code**, **Cursor**, **Codex**, or **Antigravity**:

> Help me install and configure `https://github.com/liubendou/aibridge`, register its 36-tool MCP server, and run `python3 host/aibridge_client.py sysinfo --json --yes` to auto-detect my connected Android phone or emulator.

Or install from the terminal in one command:

```bash
# Option A: Install as an Agent Skill (skills.sh compatible)
npx skills add liubendou/aibridge

# Option B: Install Python CLI & register 36-tool MCP server into Claude Code
pip install -e . && claude mcp add aibridge -- python3 $(pwd)/host/aibridge_mcp.py
```

---

## Comparison: `AIBridge` vs. Mainstream Android Agent Tools

> Reproducible benchmark scripts are in [`benchmarks/`](./benchmarks/). Run `python3 benchmarks/run_vs_adb_benchmark.py --json --yes` on any connected Android phone.

| Metric / Capability | `AIBridge` (4 Editions: `Virtual` / `Lite` / `Root` / `Kernel`) | `mobile-next/mobile-mcp` | `firerpa/lamda` / `uiautomator2` | Raw `adb` (`platform-tools`) |
| :--- | :---: | :---: | :---: | :---: |
| **Zero-Phone Virtual / CI (AVD & Redroid)** | **Yes (`Virtual` Edition + 1–2s VM Snapshots)** | Manual AVD setup | Manual container | Manual AVD |
| **Locked-BL Unrooted Retail Phones** | **Yes (`Lite` USB + `--wireless` + OEM Fallback, Android 8–16)** | **Yes (Android + iOS)** | **Yes (Android)** | **Yes** |
| **Rooted Magisk/KSU Zero-Compile** | **Yes (`Root` 17 KB Universal Module, ARM64/32/x86)** | Userspace ADB only | Userspace RPC | `su` shell only |
| **Linux 4.4–6.6+ EL1 Kernel Mode** | **Yes (`Kernel` Auto-Patcher + Normalized Touch + Prime CPU)** | Not supported | Not supported | Not supported |
| **Control Ping RTT** | **0.14 ms** (`Kernel`) / persistent TCP (`Virtual` / `Lite` / `Root`) | ~30–45 ms | ~8–15 ms | 28.5 ms |
| **Touch & Gesture Injection** | **0.31 ms** + **500 Hz Bezier/Pinch** | ~65–90 ms | ~15–25 ms | 65.8 ms |
| **Screen Frame Capture** | **8.07 ms** (`0.21 ms` unchanged, `0 B`) | ~150–600 ms | ~40–120 ms | 625.4 ms |
| **On-Device Visual Reflex** | **RGB + `4×4` Grid + Zero-Polling Async Push** | Host round-trip required | Host/Python script required | Not supported |
| **State Snapshot / Rollback** | **`0.43 ms` CoW (`Kernel`) / `/proc/mem` (`Root`) / 1–2s VM (`Virtual`)** | Not supported | Not supported | Not supported |
| **Per-App Time Freeze / 10× Scale** | **Supported (`Kernel` `vdso` + `posix-timers`)** | Not supported | Not supported | Not supported |
| **Kernel Binder AIDL Decoding** | **UTF-16 interface token + Crash PC (`Kernel`)** | Not supported | Userspace logcat only | `logcat` text |
| **iOS Support** | Android only (8–16) | **Yes (Android + iOS)** | Android only | Android only |

### Honest Selection Guide (When to Choose Which)
- **Choose `mobile-next/mobile-mcp`** if you need cross-platform **iOS + Android** UI automation primarily through Accessibility XML trees.
- **Choose `firerpa/lamda` or `uiautomator2`** if you manage large Wi-Fi/cloud fleets using existing `uiautomator2` Python scripts.
- **Choose `AIBridge`** if you want **one 32-tool MCP & zero-pitfall Indie-4 Android studio that diagnoses/fixes JDK 21, scaffolds & audits Android 16/17 apps (20-point + 16KB ELF64), works with zero physical phones (`Virtual` AVD/Redroid + 1–2s snapshots), plugs into locked-BL retail Android 8–16 phones over USB or Wi-Fi (`Lite`), unlocks memory R/W & snapshots via a 17 KB Magisk/KernelSU/APatch module (`Root`), and scales seamlessly to `0.14 ms` EL1 `Kernel` mode with CoW rollback, time dilation, and Binder AIDL tracing**.

---

## 30-Second Minimal Example

```bash
# 1. Auto-detect active edition (Kernel -> Root -> Virtual -> Lite)
python3 host/aibridge_client.py sysinfo --json --yes

# 2. Lite Edition over Android 11-16 Wi-Fi Wireless Debugging (locked-BL, zero USB cable)
python3 host/aibridge_client.py --backend lite --wireless 192.168.1.50:37891 sysinfo --json --yes

# 3. Virtual Edition (AVD / Docker Redroid + 1-2s full-VM snapshots)
python3 scripts/aib_vm.py status --json --yes
python3 scripts/aib_vm.py snapshot-save --serial emulator-5554 --tag clean_state --json --yes

# 4. Start multi-client USB multiplexer (Kernel Edition concurrent host access)
python3 host/aibridge_muxd.py &
```

```python
from host.aibridge_client import AIBridgeClient

with AIBridgeClient(backend="auto") as cli:
    info = cli.sysinfo()                             # Auto-selects Kernel / Root / Virtual / Lite
    meta, pixels = cli.frame_grab(last_seq=0)        # RGB565 frame (0 bytes if unchanged)
    cli.gesture_swipe(540, 1400, 540, 600, 120)      # Smooth Bezier swipe (500 Hz hrtimer in Kernel)
    ev = cli.wait_async_event(timeout_ms=1000)       # Zero-polling GESTURE_DONE / REFLEX_HIT push
    print(info["edition"], info["backend"], meta["grab_ms"], ev["event_type"])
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

Exposes **36 tools** (7 zero-pitfall/OSS-arsenal/assets/VM + 7 Android build/perf/visual-diff QA + 22 device bridge):
- **Zero-Pitfall Starter, 112-Lib OSS Arsenal, Micro-SFX/AGSL, 24-Point Audit, 16KB Binary & VM Edition (7)**: `aib_env_doctor`, `aib_project_scaffold`, `aib_oss_catalog`, `aib_assets_gen`, `aib_security_audit`, `aib_apk_audit`, `aib_vm_manage`
- **Build, Perf/Jank & Visual Diff QA Loop (7)**: `aib_gradle_build`, `aib_apk_install`, `aib_app_launch`, `aib_logcat_tail`, `aib_ui_tree`, `aib_perf_probe`, `aib_ui_diff`
- **4-Edition Device Bridge (22)**: `aib_sysinfo`, `aib_display_set_size`, `aib_tap`, `aib_gesture_swipe`, `aib_gesture_pinch`, `aib_frame_grab`, `aib_reflex_capture_template`, `aib_reflex_arm`, `aib_reflex_status`, `aib_wait_async_event`, `aib_mem_read`, `aib_mem_patch`, `aib_snap_create`, `aib_snap_restore`, `aib_time_freeze`, `aib_time_resume`, `aib_time_scale`, `aib_telem_subscribe`, `aib_telem_poll`, `aib_fs_stat`, `aib_fs_push`, `aib_fs_pull`.

### Indie-4 Spec-First Workflow & Official Android Skills (`v2.1.0`)
- **`skills/android-indie-flow/SKILL.md` + `templates/APP_SPEC_TEMPLATE.md`**: Enforces a lean 6-question interview, 2026 open-source stack selection (Jetpack Compose + Material 3 / KMP + CMP / Flutter), and 1-page `APP_SPEC.md` sign-off *before* writing business code.
- **`skills/android-aibridge-qa/SKILL.md`**: Automated `aib_gradle_build` → `aib_apk_install` → `aib_app_launch` → `aib_frame_grab` + `aib_ui_tree` → `aib_logcat_tail` verification loop.
- **Sync curated official Google [`android/skills`](https://github.com/android/skills) (Apache-2.0)** in one command:
  ```bash
  python3 scripts/sync_official_android_skills.py --json --yes
  ```

---

## Installing `Root` Edition (Universal Magisk/KSU) or Porting `Kernel` Edition (Linux 4.4–6.6+)

```bash
# Root Edition (Zero kernel compile — ~99% of rooted Android 8-16 phones):
# Download dist/aibridge-universal-module.zip from Releases (or build locally):
python3 scripts/build_universal_module.py
# Flash dist/aibridge-universal-module.zip in Magisk / KernelSU / SukiSU / APatch & reboot.

# Kernel Edition (Port EL1 Kernel Mode to any Linux 4.4 - 6.6+ GKI or Non-GKI kernel source tree):
python3 scripts/patch_any_kernel.py /path/to/android-kernel --dry-run --json --yes
python3 scripts/patch_any_kernel.py /path/to/android-kernel --apply --yes

# Reference prebuilt boot image safe RAM-boot & flash (Xiaomi Mi 6 sagit):
./scripts/flash_boot_safe.sh --ram-boot out/boot_ai_final.img
./scripts/flash_boot_safe.sh --flash out/boot_ai_final.img
./scripts/flash_boot_safe.sh --restore-orig
```

---

## FAQ

### 1. Do I need a physical phone, an unlocked bootloader, or a Xiaomi Mi 6 to use `AIBridge`?
No. Starting with **v3.2.0**, `AIBridge` ships with **4 standard editions** sharing one 32-tool MCP interface: **`Virtual`** runs with **0 physical phones** on Android AVD or Docker Redroid (with 1–2s full-VM snapshots via `aib_vm_manage`); **`Lite`** works immediately on **100% locked-BL unrooted Android 8–16 phones** over USB or Wi-Fi (`--wireless <ip:port>`) with automatic Chinese OEM touch-permission hints & graceful fallback; **`Root`** installs as a 17 KB flashable Magisk/KernelSU/SukiSU/APatch zip (zero kernel compilation); and **`Kernel`** provides `aibridge_compat.h` + `scripts/patch_any_kernel.py` to patch Linux `4.4 → 6.6+` Non-GKI MDSS and modern GKI DRM/KMS kernels without hardcoded screen resolution or CPU core assumptions.

### 2. How is `AIBridge` different from `mobile-next/mobile-mcp`?
`mobile-mcp` wraps userspace ADB and Accessibility trees (~30–90 ms action latency, ~150–600 ms screenshots, no build/audit studio or memory/snapshot/time primitives). `AIBridge` adds a full zero-pitfall Android dev studio (JDK 21 doctor, AGP 9 scaffolder, 20-point security auditor, 16KB ELF64 checker, `aib_vm_manage`), eliminates per-command ADB shell forks on every phone/VM via a persistent binary DEX agent (`Virtual` / `Lite` / `Root`), and steps all the way down to Linux `EL1` (`Kernel`) for `0.14 ms` USB RTT, `8.07 ms` frame capture, `0.43 ms` PTE CoW rollback, per-app time dilation, and Binder UTF-16 AIDL tracing.

### 3. Does `Root` / `Kernel` edition break KernelSU, SukiSU-Ultra, SUSFS, or LSPosed?
No. The `Root` universal module follows standard Magisk/KernelSU/APatch `service.sh` conventions, and the `Kernel` Mi 6 reference build natively integrates **SukiSU-Ultra (`builtin` v40600)** and **SUSFS v2.3.0** alongside ZygiskNext and LSPosed.

## License

Kernel patches and GPL kernel modules are licensed under **GPL-2.0**; host Python SDK, multiplexer daemon, MCP server, universal DEX agent, and Agent Skill files are dual-licensed under **MIT / GPL-2.0** (see [LICENSE](./LICENSE)).
