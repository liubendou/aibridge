# Changelog

All notable changes to AIBridge are documented in this file.

## [3.5.0] — 2026-12-21

### Driven by Real-World Unrooted Android 16 Production Usage ([`liubendou/localmesh-router`](https://github.com/liubendou/localmesh-router))
- **Pure-Python Binary AXML Manifest & ABI Bloat Auditor (`scripts/aib_apk_check.py`)**:
  - Added zero-dependency binary AXML parser (`inspect_manifest_flags`) reading `RES_STRING_POOL_TYPE`, `RES_XML_RESOURCE_MAP_TYPE`, and `RES_XML_START_ELEMENT_TYPE` directly from `AndroidManifest.xml` to report `test_only`, `debuggable`, `sideloadable`, and `abis`.
  - Emits `MEDIUM APK-05-TEST-ONLY` when AGP `-Pandroid.injected.build.abi` or `android:testOnly="true"` blocks manual sideloading.
  - Emits `INFO APK-06-EMULATOR-ABI-BLOAT` when `.apk` bundles unused `x86_64` native libraries alongside `arm64-v8a` (reporting exact MiB savings; guided `localmesh-router` from `54.00 MiB` → `20.30 MiB`, −62.4%).
- **First-Class Rust JNI + NDK Toolchain Support (`aib_env_doctor` & `aib_project_scaffold`)**:
  - `aib_env_doctor` adds non-blocking `checks["native_jni"]` probing Android NDK (`$ANDROID_NDK_HOME` / `$ANDROID_HOME/ndk/*`), `rustc`/`cargo`, and the `aarch64-linux-android` Rust target.
  - `aib_project_scaffold` adds `with_rust_jni=True` / `--with-rust-jni`, generating a 100/100-audited 16 KB-aligned Rust JNI template (`rust/.cargo/config.toml` with `-Wl,-z,max-page-size=16384`, portable `scripts/build-rust-android.sh`, `NativeBridge.kt`, ProGuard `-keep`, and `abiFilters("arm64-v8a")`).
- **Unrooted OEM Resilience & Live Runtime Assertions (`aib_apk_install`, `aib_app_launch`, `aib_run`)**:
  - `aib_apk_install` adds `allow_test_only=True` (`-t`), `timeout_sec=90` catching `TimeoutExpired` cleanly, and `fallback_push_download=True` pushing to `/sdcard/Download/<apk>` when OEM confirmation dialogs (e.g., vivo OriginOS / MIUI) time out or return `INSTALL_FAILED_USER_RESTRICTED`.
  - `aib_app_launch` and `aib_run` pass `--user 0` on `pm clear` / `am force-stop`, fixing multi-user/clone-app OEM errors (such as OriginOS `user 666`).
  - `aib_run` adds `sideloadable=True` (omits `-Pandroid.injected.build.abi` so the built APK is cleanly shareable) and `assert_ui_contains` / `--assert-ui` (case-insensitive live UI-tree behavioral assertions returning `failed_stage="assert_ui"` + `missing_ui_texts` on mismatch).
- **Regression Tests**: Expanded `tests/test_aibridge_studio.py` from 25 → **28 tests** (all passing in `<2s`).

## [3.4.0] — 2026-12-19

### Unrooted-First Positioning & Packaging
- **Default MCP profile changed to `studio` (23 tools, unrooted-safe)**: `aibridge-mcp` now starts in `studio` mode by default instead of `all`, exposing zero root/memory/kernel tools out of the box and running `aib_tap` / `aib_gesture_swipe` over pure ADB (no `su` probe, no JAR push required). Opt into `lite` (30), `root` (38), or `kernel`/`all` (43) via `--profile` or `AIBRIDGE_PROFILE`.
- **Pure-MIT PyPI package**: Added `MANIFEST.in` excluding optional `kernel_patches/**` and `include/uapi/**` (`GPL-2.0-only`) from `aibridge` PyPI builds, set `license = "MIT"` in `pyproject.toml`, and moved Root/Kernel documentation into `docs/KERNEL_AND_ROOT_EDITION.md`.
- **Rewritten `README.md` & `README.zh-CN.md`**: Focused on everyday unrooted Android development speed and honest positioning alongside Google's `Android CLI` and `mobile-mcp`.

### Added
- **1-call inner loop (`aibridge run` / MCP `aib_run`)**: Auto-detects connected device ABI (`-Pandroid.injected.build.abi`), runs parallel/cached Gradle build, installs via `--fastdeploy` (with automatic retry fallback), launches (optionally via `deep_link` straight to the edited screen), wakes the display, and returns inline PNG screenshot + error logcat + optional UI tree in a single call.
- **Gradle build-speed optimizer (`aibridge speedup` / MCP `aib_speedup`, `scripts/aib_speedup.py`)**: Audits any existing or new Android/Gradle project for missing `parallel`, `caching`, `configuration-cache`, `nonTransitiveRClass`, `kotlin.caching.enabled`, undersized `org.gradle.jvmargs`, legacy `kotlin-kapt`, `android.enableJetifier=true`, dynamic `+`/`-SNAPSHOT` versions, and daemon pile-ups. `--apply` writes only safe, reversible `gradle.properties` flags.
- **Unrooted device diagnostics & port reverse**:
  - `aibridge devices --diagnose` (and `aib_devices(diagnose=True)`): Probes Android version, ABI, screen size, per-brand OEM touch & USB-install toggles (Xiaomi, OPPO, OnePlus, realme, vivo, iQOO, Huawei, Honor, Samsung, Meizu, Nubia, Motorola, Nothing), actionable `unauthorized`/`offline`/`no permissions` fixes, and nearby Android 11–16 Wireless Debugging services via `adb mdns services`.
  - `aibridge reverse <port> [remote_port]`: Wraps `adb reverse` (`--list`, `--remove`) so unrooted phones can reach local host APIs (`127.0.0.1:<port>`).
- **Weekly catalog health workflow**: Added `.github/workflows/catalog-health.yml` to periodically run `aib_catalog.py verify-urls`.

### Fixed
- **Android 14+ unrooted agent launch (`WritableDex`)**: `AIBridgeClient` now removes any prior read-only copy, pushes `aibridge_agent.jar`, runs `chmod 0444` (required by Android 14+ Safer Dynamic Code Loading), logs startup output to `/data/local/tmp/aibridge_agent.log` (surfaced on error), skips `su` on `lite`/`virtual` (or `AIBRIDGE_NO_ROOT=1`), and uses fast `command -v su` gating in `auto` mode.
- **Resilient `AibUniversalAgent` on restricted ROMs**: Wrapped `DisplayManager` / `createVirtualDisplay` initialization in `try/catch` so the agent stays running for control/input/FS when an unrooted ROM restricts mirroring (returning `-ENOSYS` on `OP_FRAME_GRAB`); `aib_screenshot(full_res=False)` falls back automatically to `adb exec-out screencap -p`. Tracks `inputBlockedByOem` so subsequent `OP_INPUT_GESTURE` calls return `-13` instead of failing silently in the background thread.
- **Unrooted install & touch diagnostics**: `aib_apk_install` supports `--fastdeploy` with transparent fallback and returns actionable hints for `INSTALL_FAILED_USER_RESTRICTED` (per-OEM), `INSTALL_FAILED_UPDATE_INCOMPATIBLE`, `INSTALL_FAILED_TEST_ONLY`, `INSTALL_FAILED_INSUFFICIENT_STORAGE`, `INSTALL_FAILED_OLDER_SDK`, and `INSTALL_FAILED_NO_MATCHING_ABIS`. `AIBridgeClient` `wireless` connect and ADB input fallback now surface clear errors and OEM hints instead of swallowing them.
- **QA skill drift**: Fixed `skills/android-aibridge-qa/SKILL.md` (`36-tool` → `v3.4.0`, nonexistent `boot_avd`/`start_redroid` → `avd_start`/`redroid_start`, updated loop to prefer `aib_run` and `aib_screenshot`).
- **Catalog coordinate fixes**: Fixed 3 entries flagged by `verify-urls` (`swipe2` `me.saket.swipe2:swipe2` → `me.saket.swipe:swipe:1.3.0`; `litert` `maven_repo` → `google` & `2.4.0` → `2.5.0`; `mediapipe_genai` `maven_repo` → `google`).
- **Scaffold `gradle.properties`**: Added `org.gradle.configuration-cache=true`, `org.gradle.configuration-cache.problems=warn`, and `kotlin.caching.enabled=true` to newly generated projects.

## [3.3.1] — 2026-12-18

### Breaking Security Changes
- **`AibUniversalAgent` transport (`Virtual` / `Lite` / `Root`)**: Replaced the unauthenticated `127.0.0.1:27183` TCP listener with an abstract Unix-domain socket (`localabstract:aibridge_agent`, forwarded via dynamic `adb forward tcp:0`) that verifies kernel peer credentials (`uid ∈ {0, 2000}`). Opt-in legacy TCP mode (`AIBRIDGE_LEGACY_TCP=1` / `tcp:<port>`) now refuses to start unless `AIBRIDGE_TOKEN` (≥ 16 chars) is provided and authenticated via `OP_AUTH`.
- **Host multiplexer (`aibridge-muxd`)**: Replaced `pickle` framing with length-prefixed JSON + base64 (128 MiB cap), added a strict method allowlist, and moved the default socket out of `/tmp` into a `0700` directory (`$XDG_RUNTIME_DIR` or `~/.aibridge/run`) created under `umask(0o177)`.
- **Kernel `/proc/aibridge_frame`**: Restricted permissions from `0666` to `0600` (root-only).

### Added
- **Unified `aibridge` CLI** (`aibridge/cli.py`): Exposes `doctor`, `scaffold`, `catalog`, `assets`, `audit`, `apk-audit`, `perf`, `diff`, `vm`, `devices`, `pair`, `mcp`, `muxd`, `sync-skills`, `build-agent`, `build-module`, `patch-kernel`, plus all existing device commands (`sysinfo`, `bench`, `push`, `stat`, `telem`) — works cleanly after `pip install aibridge` with no local `scripts/` directory.
- **5 new MCP tools (36 → 41)**: `aib_devices`, `aib_input_text` (safe shell-escaped ASCII), `aib_keyevent`, `aib_screenshot` (full-res PNG or fast RGB565→PNG with inline MCP `image/png` `ImageContent`), and `aib_open_url` (validated `ACTION_VIEW` deep link).
- **MCP `--profile` & Tool Annotations**: Filter advertised & callable tools via `aibridge-mcp --profile studio|lite|root|kernel|all` (or `AIBRIDGE_PROFILE`). Every tool now declares MCP `readOnlyHint`, `destructiveHint`, `idempotentHint`, and `openWorldHint`.
- **Multi-device MCP targeting**: All 22 bridge tools now accept optional `serial`, `wireless`, and `backend`, backed by a per-device client pool and ephemeral `adb forward tcp:0` ports.
- **Production scaffold defaults**: Generates Android 8+ adaptive vector launcher icons + API 24–25 96×96 PNG mipmap fallbacks, `keystore.properties.example` + conditional `signingConfigs.release` reading `keystore.properties` or `AIB_KEYSTORE_*` env vars, and `--force` overwrite guard.
- **OSS catalog plugin automation & verification**: Automatically writes required Gradle plugins into `libs.versions.toml` `[plugins]`, root `build.gradle.kts`, and module `build.gradle.kts` (`ksp` + `room-compiler`, `kotlin-serialization`, `sqldelight`, `paparazzi`, `roborazzi`), returns `setup_notes`, supports `--module` (auto-detecting `app`, `composeApp`, `shared`), and adds `aibridge catalog verify-urls` to HEAD-check coordinates.
- **Reproducible agent build**: Added `scripts/build_agent_jar.py` (`javac --release 8` + `d8 --min-api 26`).
- **Cross-platform & docs**: Added macOS x64/arm64 support in `aib_doctor` portable JDK auto-install, host-native AVD ABI auto-detection (`arm64-v8a` on Apple Silicon), `docs/TROUBLESHOOTING.md`, `kernel_patches/README.md`, and verbatim `LICENSES/GPL-2.0-only.txt`.

### Fixed
- **Packaging (`pip install`)**: Moved modules under the `aibridge` namespace (`aibridge.host`, `aibridge.scripts`), stopped polluting top-level `host`/`scripts`, excluded internal `promo_*`/`verify_*`/`fastboot_*` scripts from the wheel, bumped `setuptools>=77.0.3` for PEP 639 license metadata, fixed `aibridge_client` relative imports, added `resolve_data_file` across checkout/venv/user-site/`--target`, and configured `pytest` `testpaths = ["tests"]`.
- **Scaffold & Showcase launcher bug**: Fixed `android.intent.category.CATEGORY_LAUNCHER` → `android.intent.category.LAUNCHER` (apps previously had no launchable home-screen activity).
- **TOML cross-section key collision**: Scoped `_insert_into_toml_section` deduplication to the target `[section]`, fixing 8 single-word aliases (`okhttp`, `retrofit`, `amplituda`, `qrose`, `turbine`, `compottie`, `timber`, `rebugger`) and 4 preset packs (`media_camera`, `perf_qa`, `kmp_pro`, `security_obs`). Also switched `dependencies {}` insertion to brace-balanced scanning, preserved user-edited starter files on re-install (`overwrite=False`), and added word-boundary matching for short ASCII keywords.
- **`aib_vm.py` `avd-create` default `--tag`**: Separated `--image-tag` (`google_apis`) from `--snapshot-tag` (`aibridge_snap`), fixed missing `serial` `KeyError`, captured emulator crash logs, and added fail-fast checks for Redroid on non-Linux hosts.
- **MCP resilience & security**: Caught invalid JSON (`-32700`), added `protocolVersion` negotiation, `ping`, `-32601` for unknown methods, MCP `isError: true` on tool failures, disconnect eviction via `ConnectionError` (without tearing down on `TimeoutError`), strict `adb shell` parameter validation, JUnit XML failure parsing in `aib_gradle_build`, and `uiautomator --compressed` retry with idle-state guidance.
- **Generated AGSL shaders & SFX**: Switched all 5 AGSL shaders to premultiplied alpha, seamless `2π` integer multipliers, `rememberShaderTimeState` draw-phase reads (eliminating per-frame recomposition & API < 33 overhead), and cached `ShaderBrush`; switched SFX chirps to phase-accumulated synthesis with 2 ms tail fades; hardened `UiSoundEngine` with `applicationContext` and synchronized release guards.
- **Auditor / Perf / APK / Doctor**: Stripped comments and added balanced-paren scanning in `aib_security_audit` (plus AGP 9 `alias(libs.plugins.kotlin.android)`, `MediaPlayer.create`, empty `checkServerTrusted`, and `PROJ-00-NOT-ANDROID`); fixed `aib_perf` false-positive `ok: True` on ADB failure / 0 frames, PNG interlace check, and mean 8×8 block-SSIM; streamed ELF64 headers in `aib_apk_check` with `p_offset ≡ p_vaddr (mod 16384)` checks; added SHA-256 verification, `tarfile` `filter="data"`, and numeric semver sorting to `aib_doctor`.
- **Device agent & Magisk module**: Fixed Android 8–11 `AttributionSource` crash via API 31 subclass, retained `VirtualDisplay` reference against GC, returned `-EACCES`/`-EPERM` on failed touch injection so OEM ADB fallback actually works, guarded last-row `ImageReader` stride reads, stripped ARM64 TBI tags in `untagAddr`, synchronized `snapSlots`, and updated `build_universal_module.py` to `v3.3.1` with official Magisk `util_functions.sh` bootstrap.
- **Kernel patcher & C drivers**: Fixed mid-line Makefile corruption in `patch_any_kernel.py`, reported unpatched deep hooks honestly as `manual_hook_required`, fixed `aibridge_frame.c` `width*height*2` OOB read and `proc_remove` ABBA deadlock, fixed `aibridge_snap.c` `wp_lock` UAF and Linux 6.1/6.5 compatibility, and fixed `f_aibridge.c` `frame_lock` leak and `CONFIG_AIBRIDGE_SELINUX_BYPASS` guard.

### Removed / Repo Hygiene
- Removed unused third-party `susfs.{c,h}` / `susfs_def.h`, duplicate `aibridge_universal_kernel.patch` / `sagit_ai_kernel_v2.patch`, and drifted legacy `kernel_patches/{drivers,include,kernel}` copies.
- Moved `scripts/promo_*` to `tools/promo/` and untracked `launch_kit/` / `assets/promo/` (added to `.gitignore`).
- Removed all hardcoded machine-specific home directory paths from `scripts/`.

## [3.3.0] — 2026-12-09

- Initial 36-tool MCP server, 112-library OSS arsenal, procedural micro-SFX & 5 AGSL shaders, `aib_perf_probe` / `aib_ui_diff`, 24-point static auditor, and `examples/aibridge-showcase`.
