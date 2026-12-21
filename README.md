<div align="center">
  <h1>AIBridge</h1>
  <p><strong>Unrooted-first Android dev accelerator &amp; MCP server — faster edit-build-verify loops on any stock Android phone or emulator.</strong></p>

  <p>
    <a href="https://github.com/liubendou/aibridge/releases"><img src="https://img.shields.io/github/v/release/liubendou/aibridge" alt="Release"></a>
    <a href="LICENSE"><img src="https://img.shields.io/badge/PyPI%20License-MIT-blue.svg" alt="MIT License"></a>
    <a href="https://modelcontextprotocol.io"><img src="https://img.shields.io/badge/MCP-23%20default%20(up%20to%2043)-green.svg" alt="MCP"></a>
    <a href="CHANGELOG.md">Changelog</a> ·
    <a href="docs/TROUBLESHOOTING.md">Troubleshooting</a> ·
    <a href="README.zh-CN.md">简体中文</a>
  </p>
</div>

**AIBridge** is a zero-dependency Python CLI and MCP server designed to cut the real bottlenecks in Android app development — slow Gradle builds, repetitive multi-step AI agent loops, broken JDK/SDK setups, OEM debugging quirks, and pre-release checks (such as Google Play's 16 KB page-size rule).

**No bootloader unlock, no root, and no kernel patching required.** Out of the box, `aibridge` and `aibridge-mcp` (`--profile studio`, default) run on stock, unrooted Android 8–16 phones (USB or Wi-Fi) and Android emulators via standard ADB, exposing **zero** root or memory-editing tools. The PyPI package is pure **MIT** and safe for work laptops.

*(Optional rooted/kernel power-user features are isolated in [`docs/KERNEL_AND_ROOT_EDITION.md`](./docs/KERNEL_AND_ROOT_EDITION.md) and excluded from the PyPI package.)*

---

## Why AIBridge? (Real Inner-Loop Bottlenecks)

| Pain Point | What `AIBridge` Does | Command / MCP Tool |
| :--- | :--- | :--- |
| **5–6 LLM tool calls per edit** (`build` → `install` → `launch` → `screenshot` → `logcat`) | Runs ABI-filtered parallel/cached Gradle build, `--fastdeploy` install (with fallback), deep-link launch straight to the edited screen, wake-screen, inline PNG screenshot, optional UI tree, and error logcat in **one call** | `aibridge run` / `aib_run` |
| **Slow Gradle builds on existing projects** | Scans `gradle.properties`, `libs.versions.toml`, and Gradle scripts for missing `parallel`, `caching`, `configuration-cache`, `nonTransitiveRClass`, `kotlin.caching`, undersized JVM heap, legacy `kapt`, `enableJetifier`, dynamic `+`/`-SNAPSHOT` versions, and daemon pile-ups; `--apply` writes only safe, reversible `gradle.properties` flags | `aibridge speedup --apply` / `aib_speedup` |
| **Unrooted retail phone setup friction** | Probes Android version, ABI, screen size, `unauthorized`/`offline`/udev fixes, nearby Android 11–16 Wi-Fi debugging via `adb mdns services`, one-step pairing, local port reverse, and exact OEM toggle hints (Xiaomi, OPPO, OnePlus, realme, vivo, iQOO, Huawei, Honor, Samsung, Meizu, Nubia, Motorola) | `aibridge devices --diagnose`, `aibridge pair`, `aibridge reverse` |
| **Broken JDK / slow Maven downloads** | Detects JRE-only `javac` mismatches, installs portable SHA-256-verified Eclipse Temurin JDK 21 into `~/.aibridge/jdks/jdk-21` (Linux/macOS, no `sudo`), cleans stale Gradle daemons, and probes Google/Central/Aliyun mirror latency | `aibridge doctor --auto-fix` / `aib_env_doctor` |
| **Pre-release surprises (no SDK needed for APK check)** | 24-point static audit + pure-Python **AXML binary manifest parser** (`test_only` / `debuggable` / `sideloadable` + `APK-06` unused `x86_64` ABI bloat detector) + ELF64 16 KB page-alignment verifier | `aibridge audit`, `aibridge apk-audit` |
| **Starting a new Compose or Rust JNI app** | Scaffolds an AGP 9/8 + Compose + Material 3 + Edge-to-Edge project (plus optional `--with-rust-jni` 16 KB-aligned Rust JNI template, adaptive icons, signing template, fast `gradle.properties`, OSS packs, 6 `.wav` SFX & 5 AGSL shaders) | `aibridge scaffold --with-rust-jni`, `aibridge catalog`, `aibridge assets` |
| **Real-World Proof ([`liubendou/localmesh-router`](https://github.com/liubendou/localmesh-router))** | Built & verified a full Rust JNI + Jetpack Compose Android 16 app with **0 Android Studio launches**: Gradle build **`30.27s → 6.88s`** (4.4×; `2.59s` cached clean), APK **`54.00 → 20.30 MiB`** (−62.4%, `10 DEX → 1 DEX`), **`100/100`** audit, **`5/5` 16 KB PASS** & `test_only=false` | [`localmesh-router` Case Study](https://github.com/liubendou/localmesh-router/blob/main/docs/aibridge-case-study.md) |

---

## Quick Start (Unrooted Phone or Emulator)

```bash
# Install from a checkout (zero external Python dependencies, Python >= 3.9)
git clone https://github.com/liubendou/aibridge.git
cd aibridge
pip install -e .

# 1. Check JDK / SDK / Gradle daemons / mirrors
aibridge doctor --json

# 2. Connect an unrooted phone (USB Debugging) and diagnose OEM toggles / ABI / Wi-Fi mDNS
aibridge devices --diagnose

#    Optional: pair an unrooted Android 11-16 phone over Wi-Fi (no USB cable)
aibridge pair 192.168.1.50:41234 123456 --connect 192.168.1.50:37891

#    Optional: forward phone localhost:8080 -> host localhost:8080
aibridge reverse 8080

# 3. Check & speed up an existing Android project's Gradle config
aibridge speedup ./MyExistingApp
aibridge speedup ./MyExistingApp --apply

# 4. Build (device ABI only) -> fastdeploy install -> launch -> check crashes in one command
aibridge run ./MyExistingApp --deep-link "myapp://settings" --save-screenshot /tmp/screen.png

# 5. Audit source code (24 checks) and verify 16 KB ELF64 alignment (no Android SDK needed)
aibridge audit ./MyExistingApp --json
aibridge apk-audit ./MyExistingApp/app/build/outputs/apk/debug/app-debug.apk --json
```

### Register MCP Server (Claude Code / Cursor / Codex / Antigravity / Android Studio)

```bash
# Claude Code (defaults to --profile studio: 23 unrooted-safe tools)
claude mcp add aibridge -- aibridge-mcp
```

Or add to `.mcp.json` / `~/.cursor/mcp.json` / Android Studio `Tools > AI > MCP Servers`:

```json
{
  "mcpServers": {
    "aibridge": {
      "command": "aibridge-mcp"
    }
  }
}
```

Or install the companion Agent Skills (`skills.sh` compatible):

```bash
npx skills add liubendou/aibridge
```

---

## Default MCP Toolset (`--profile studio`, 23 Tools)

Every tool includes standard MCP `annotations` (`readOnlyHint`, `destructiveHint`, `idempotentHint`, `openWorldHint`). The default `studio` profile uses pure ADB and contains **no** root, memory, or kernel tools:

- **Inner Loop & Build (6)**: `aib_run` (supports `sideloadable=true` non-`testOnly` builds & `assert_ui_contains` live UI assertions), `aib_speedup`, `aib_gradle_build` (with JUnit XML `failed_tests` + `error_signature`), `aib_apk_install` (`-t`, `--fastdeploy`, OEM timeout fallback to `/sdcard/Download/`), `aib_app_launch` (`--user 0` multi-user OEM safe), `aib_logcat_tail`
- **Device & UI Interaction (8)**: `aib_devices` (`diagnose=true`), `aib_screenshot` (inline `image/png`), `aib_ui_tree` (`--compressed` retry + idle hint), `aib_tap`, `aib_gesture_swipe`, `aib_input_text`, `aib_keyevent`, `aib_open_url`
- **Environment, Scaffold & Assets (4)**: `aib_env_doctor` (incl. Android NDK + Rust `aarch64-linux-android` JNI check), `aib_project_scaffold` (incl. `with_rust_jni=true` 16 KB template), `aib_oss_catalog`, `aib_assets_gen`
- **Audit, Perf & VM (5)**: `aib_security_audit`, `aib_apk_audit` (pure-Python ELF64 16 KB + binary AXML `testOnly`/`debuggable` + `x86_64` ABI bloat check), `aib_perf_probe`, `aib_ui_diff`, `aib_vm_manage` (AVD with auto `arm64-v8a` on Apple Silicon; Docker Redroid on Linux only)

Need the optional persistent unrooted DEX agent, rooted memory snapshots, or custom kernel hooks? Pass `--profile lite` (30), `root` (38), or `kernel` / `all` (43) — see [`docs/KERNEL_AND_ROOT_EDITION.md`](./docs/KERNEL_AND_ROOT_EDITION.md).

---

## How AIBridge Compares & Complements Other Tools

| Tool | Best At | How It Relates to AIBridge |
| :--- | :--- | :--- |
| **Google `Android CLI` + `android/skills`** | Official SDK setup, headless Compose Preview rendering without an emulator, R8/APK size analysis, Crashlytics | **Complementary.** Use `Android CLI` for official docs/Compose Previews; add `AIBridge` for `aib_run` 1-call loops, `aib_speedup` Gradle tuning, pure-Python 16 KB ELF64 checks, 24-point China/Play privacy & perf audits, zero-sudo JDK 21 + Aliyun mirrors, and OEM unrooted device diagnostics. |
| **`mobile-next/mobile-mcp`** | Cross-platform **iOS + Android** accessibility automation | Choose `mobile-mcp` if you need iOS automation. Choose `AIBridge` for Android build/speedup/audit + single-call run loops + OEM unrooted phone hints. |
| **Raw `adb` / `gradlew`** | Universal low-level CLI | AIBridge wraps them into structured JSON, concise error tails, ABI-filtered builds, `--fastdeploy` retries, and safe escaping. |

---

## Honest Notes & Limitations

- **Android only** (Android 8–16 / API 26–36 for device agent; API 24+ for scaffolded apps). No iOS support.
- **OSS catalog (`data/oss_catalog.json`)**: Contains 112 curated entries checked weekly by [`.github/workflows/catalog-health.yml`](./.github/workflows/catalog-health.yml) (`aibridge catalog verify-urls`). For **Flutter** libraries, `aibridge catalog install` does not edit `pubspec.yaml` and instead prints `flutter pub add ...`. For **KMP** modules that declare `commonMain.dependencies` instead of a top-level `dependencies {}` block, dependencies must be wired manually (a clear warning is returned).
- **Non-ASCII text input**: `aib_input_text` wraps `adb shell input text` and supports ASCII only (use ADBKeyboard IME or clipboard paste for CJK/emoji).
- **Chinese OEM unrooted phones**: Stock HyperOS/ColorOS/OriginOS/HarmonyOS/One UI may require enabling one extra Developer Option toggle (e.g., *Install via USB*, *USB debugging (Security settings)*, *Disable permission monitoring*, or disabling Samsung *Auto Blocker*). Run `aibridge devices --diagnose` to see the exact toggle for your device.
- **Docker Redroid**: Requires a Linux kernel with `binder_linux` (`/dev/binderfs`). On macOS and Windows, use Android AVD (`aibridge vm avd-create`).

---

## Optional: Root & Kernel Editions

For QA engineers, security researchers, or kernel developers who want:
- **`Lite`** persistent unrooted DEX agent (`localabstract:aibridge_agent`, UID-authenticated, `chmod 0444` for Android 14+ Safer DCL)
- **`Root`** universal Magisk / KernelSU / SukiSU / APatch module (`/proc/<pid>/mem` R/W & snapshots)
- **`Kernel`** Linux 4.4–6.6+ EL1 USB gadget (`kernel_patches/new_files/`, CoW rollback, time dilation, Binder tracing)

see **[`docs/KERNEL_AND_ROOT_EDITION.md`](./docs/KERNEL_AND_ROOT_EDITION.md)** and **[`kernel_patches/README.md`](./kernel_patches/README.md)**.

---

## Documentation & License

- [CHANGELOG.md](./CHANGELOG.md) — Release history
- [docs/TROUBLESHOOTING.md](./docs/TROUBLESHOOTING.md) — ADB, Wi-Fi pairing, OEM toggles, macOS/Windows, `uiautomator`
- [docs/ANDROID_PITFALL_PLAYBOOK.md](./docs/ANDROID_PITFALL_PLAYBOOK.md) — Android 14–17 engineering pitfalls
- [docs/OSS_LIBRARY_ARSENAL.md](./docs/OSS_LIBRARY_ARSENAL.md) — Full curated catalog table
- [SECURITY.md](./SECURITY.md) — Security model & reporting
- **License**: The `aibridge` PyPI package and all userspace code are licensed under **MIT** ([`LICENSE`](./LICENSE)). Optional `kernel_patches/**` and `include/uapi/linux/**` (excluded from PyPI builds via `MANIFEST.in`) are **GPL-2.0-only** ([`LICENSES/GPL-2.0-only.txt`](./LICENSES/GPL-2.0-only.txt)).
