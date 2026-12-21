# AGENTS.md

## Common Commands (Run Directly)
- Install unified Python CLI (`aibridge`), MCP (`aibridge-mcp`), and muxd (`aibridge-muxd`): `pip install -e .`
- Fast 1-step unrooted inner loop (ABI-filtered build -> fastdeploy install -> launch -> screenshot & crash check): `aibridge run ./MyApp --deep-link "myapp://home" --json`
- Analyze / safely optimize slow Gradle builds on existing projects: `aibridge speedup ./MyApp --json` / `aibridge speedup ./MyApp --apply --json`
- List connected ADB devices & diagnose unrooted OEM toggles / ABI / nearby Wi-Fi mDNS: `aibridge devices --diagnose --json`
- Pair & connect unrooted Android 11–16 phone over Wi-Fi Wireless Debugging: `aibridge pair <pair_ip:port> <6digit_code> --connect <ip:port>`
- Forward phone localhost port to host API (unrooted dev): `aibridge reverse 8080`
- Run MCP server (default `--profile studio`: 23 unrooted-safe pure-ADB tools; optional `lite`=30, `root`=38, `kernel`/`all`=43): `aibridge-mcp`
- Start multi-client USB multiplexer (`Kernel` Edition): `aibridge-muxd &`
- Dry-run universal kernel patcher on any Linux 4.4–6.6+ tree: `aibridge patch-kernel /path/to/kernel --dry-run --json --yes`
- Zero-pitfall Android env doctor (auto-fixes missing JDK 21 on Linux/macOS with zero sudo): `aibridge doctor --auto-fix --json --yes`
- Scaffold a 100/100 audited Compose+M3+Edge-to-Edge app in 2s (with launcher icons, signing template & optional OSS packs): `aibridge scaffold --name MyApp --package com.indie.myapp --out ./MyApp --packs ui_delight,motion_fx,micro_ux,audio_pro --json --yes`
- Recommend, verify URLs, or inject 112 verified 2026 Android/KMP/Flutter OSS libraries (auto-injects required Gradle plugins): `aibridge catalog recommend --prompt "..." --json --yes` / `aibridge catalog install --project ./MyApp --packs ui_delight,micro_ux,audio_pro --json --yes`
- Generate 6 royalty-free micro-SFX `.wav` files & 5 Android 13+ AGSL shaders: `aibridge assets generate --project ./MyApp --json --yes`
- Run quantitative cold-start / `gfxinfo` Jank % probe or pixel-level SSIM visual diff: `aibridge perf --package com.indie.myapp --cold-start --json --yes` / `aibridge diff --before a.ppm --after b.ppm --json --yes`
- Run 24-point 2026 Android security/concurrency/perf/audio-leak/privacy/Android 14–17 audit: `aibridge audit ./MyApp --json --yes`
- Run full Python studio regression suite: `python3 -m unittest discover -s tests -v`
- Run pure-Python 16KB ELF64 page-alignment & release APK/AAB binary audit: `aibridge apk-audit ./MyApp/app/build/outputs/apk/debug/app-debug.apk --json --yes`
- Sync curated official Google Android skills (`android/skills`, Apache-2.0): `aibridge sync-skills --json --yes`
- Rebuild universal DEX agent JAR (`javac --release 8` + `d8 --min-api 26`): `aibridge build-agent --json`
- Build universal Magisk/KernelSU/SukiSU/APatch zip (`Root` Edition): `aibridge build-module --json`
- Run full `Kernel` Edition v5 hardware regression suite: `python3 scripts/verify_v5_upgrades.py`
- Incremental kernel build (Mi 6 reference tree, ~14s): `./scripts/build_kernel.sh`
- Zero-flash RAM boot test: `./scripts/flash_boot_safe.sh --ram-boot out/boot_ai_final.img`

## Directory Map
- `aibridge/`: Packaged Python namespace (`__init__.py`, `_common.py` shared `VERSION = "3.5.0"` / resource lookup / OEM hints / validation / PNG helpers, and `cli.py` unified `aibridge` CLI).
- `host/`: Zero-dependency Python SDK (`aibridge_client.py` with Android 14+ `chmod 0444` DCL launch & pure-ADB fallback), MCP server (`aibridge_mcp.py`, defaulting to `--profile studio` with 23 unrooted-safe pure-ADB tools incl. `aib_run` & `aib_speedup`; optional `lite`=30, `root`=38, `kernel`/`all`=43), JSON/base64 Unix-socket multiplexer (`aibridge_muxd.py`), and workspace sync (`pc_workspace_sync.py`).
- `data/`: Machine-readable 112-library 2026 Android/KMP/Flutter open-source catalog & 10 preset packs (`oss_catalog.json`).
- `examples/aibridge-showcase/`: Live-compiled 100/100 audited & 16KB-verified Showcase Android app demonstrating Micro-UX/Haptics, 6 procedural WAV micro-SFX, and 5 AGSL RuntimeShaders.
- `device/`: Architecture-independent Android 8–16 universal DEX agent (`AibUniversalAgent.java`, prebuilt `prebuilt/aibridge_agent.jar`), deprecated frame feeder (`AibFrameFeeder.java`), and dynamic prime-core boot service (`aibridge_boot_service.sh`).
- `kernel_patches/`: Canonical standalone EL1 kernel modules + `aibridge_compat.h` (`new_files/`), Mi 6 reference patch (`sagit_ai_kernel_final.patch`), and `README.md` (explaining automated vs manual hook points).
- `scripts/`: Unrooted-first studio CLIs (`aib_doctor.py`, `aib_speedup.py`, `aib_scaffold.py`, `aib_catalog.py`, `aib_assets.py`, `aib_perf.py`, `aib_security_audit.py`, `aib_apk_check.py`, `aib_vm.py`), reproducible agent compiler (`build_agent_jar.py`), Magisk/KernelSU/APatch module packager (`build_universal_module.py`), automated GKI & Non-GKI kernel patcher (`patch_any_kernel.py`), safe flash/RAM-boot/restore scripts, and verification suites.
- `tools/promo/`: Internal promo video/audio rendering helpers (excluded from the PyPI wheel by `setup.py`).
- `benchmarks/`: Reproducible side-by-side latency & throughput benchmarks against standard `adb`.
- `skills/`: Distributable Agent Skills (`aibridge`, `android-indie-flow` Indie-4 spec-first workflow, and `android-aibridge-qa` live verification loop) via `npx skills add liubendou/aibridge`.
- `templates/`: 1-page `APP_SPEC_TEMPLATE.md` sign-off sheet for solo/indie Android projects.

## Engineering Guardrails
- Keep all CLI commands compatible with `--json` and `-y` / `--yes` / `--non-interactive`.
- Keep `host/aibridge_mcp.py` `stdout` strictly pure JSON-RPC 2.0 frames (route any diagnostic logs to `stderr`).
- Keep `device/prebuilt/aibridge_agent.jar` compiled with `-source 8 -target 8` DEX bytecode so it runs across ARM64, ARM32, and x86_64 Android 8–16 phones without recompilation.
- Always verify kernel changes via `--ram-boot` before writing to a boot partition.
- Whenever UAPI opcodes or MCP tool schemas change, update `README.md`, `README.zh-CN.md`, and `skills/aibridge/SKILL.md` together.
