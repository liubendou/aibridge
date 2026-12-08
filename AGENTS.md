# AGENTS.md

## Common Commands (Run Directly)
- Install Python CLI & MCP entrypoints: `pip install -e .`
- Auto-detect active edition (`Kernel` / `Root` / `Virtual` / `Lite`) & health check: `python3 host/aibridge_client.py sysinfo --json --yes`
- Connect Lite Edition over Wi-Fi Wireless Debugging (locked-BL Android 11–16): `python3 host/aibridge_client.py --backend lite --wireless <ip:port> sysinfo --json --yes`
- Manage Virtual Edition (AVD / Docker Redroid + 1–2s VM snapshots): `python3 scripts/aib_vm.py status --json --yes`
- Run live vs-ADB benchmark on any connected Android phone: `python3 benchmarks/run_vs_adb_benchmark.py --json --yes`
- Start multi-client USB multiplexer (`Kernel` Edition): `python3 host/aibridge_muxd.py &`
- Dry-run universal kernel patcher on any Linux 4.4–6.6+ tree: `python3 scripts/patch_any_kernel.py /path/to/kernel --dry-run --json --yes`
- Zero-pitfall Android env doctor (auto-fixes missing JDK 21 with zero sudo): `python3 scripts/aib_doctor.py --auto-fix --json --yes`
- Scaffold a 100/100 audited Compose+M3+Edge-to-Edge app in 2s (with optional OSS packs): `python3 scripts/aib_scaffold.py --name MyApp --package com.indie.myapp --out ./MyApp --packs ui_delight,motion_fx,micro_ux,audio_pro --json --yes`
- Recommend or inject 112 verified 2026 Android/KMP/Flutter OSS libraries: `python3 scripts/aib_catalog.py recommend --prompt "..." --json --yes` / `python3 scripts/aib_catalog.py install --project ./MyApp --packs ui_delight,micro_ux,audio_pro --json --yes`
- Generate 6 royalty-free micro-SFX `.wav` files & 5 Android 13+ AGSL shaders: `python3 scripts/aib_assets.py generate --project ./MyApp --json --yes`
- Run quantitative cold-start / `gfxinfo` Jank % probe or pixel-level SSIM visual diff: `python3 scripts/aib_perf.py perf --package com.indie.myapp --cold-start --json --yes` / `python3 scripts/aib_perf.py diff --before a.ppm --after b.ppm --json --yes`
- Run 24-point 2026 Android security/concurrency/perf/audio-leak/privacy/Android 14–17 audit: `python3 scripts/aib_security_audit.py ./MyApp --json --yes`
- Run full Python studio regression suite: `python3 -m unittest discover -s tests -v`
- Run pure-Python 16KB ELF64 page-alignment & release APK/AAB binary audit: `python3 scripts/aib_apk_check.py ./MyApp/app/build/outputs/apk/debug/app-debug.apk --json --yes`
- Sync curated official Google Android skills (`android/skills`, Apache-2.0): `python3 scripts/sync_official_android_skills.py --json --yes`
- Build universal Magisk/KernelSU/SukiSU/APatch zip (`Root` Edition): `python3 scripts/build_universal_module.py`
- Run full `Kernel` Edition v5 hardware regression suite: `python3 scripts/verify_v5_upgrades.py`
- Incremental kernel build (Mi 6 reference tree, ~14s): `./scripts/build_kernel.sh`
- Zero-flash RAM boot test: `./scripts/flash_boot_safe.sh --ram-boot out/boot_ai_final.img`

## Directory Map
- `host/`: Zero-dependency 4-edition auto-detecting Python SDK (`aibridge_client.py` supporting `Virtual`, `Lite` USB/Wi-Fi + OEM fallback, `Root`, and `Kernel`), 36-tool MCP server (`aibridge_mcp.py`, incl. env doctor + daemon RAM guard, Android 16/17 scaffolder with `--packs`/`--libs`, `aib_oss_catalog` 112-lib multi-stack arsenal & injector, `aib_assets_gen` micro-SFX/AGSL generator, 24-point auditor, 16KB ELF APK/AAB checker, `aib_vm_manage`, Gradle build with loop breaker, APK install, app launch, logcat, UI tree, `aib_perf_probe`, and `aib_ui_diff`), multi-client Unix-socket multiplexer (`aibridge_muxd.py`), and workspace sync (`pc_workspace_sync.py`).
- `data/`: Machine-readable 112-library 2026 Android/KMP/Flutter open-source catalog & 10 preset packs (`oss_catalog.json`).
- `examples/aibridge-showcase/`: Live-compiled 100/100 audited & 16KB-verified Showcase Android app demonstrating Micro-UX/Haptics, 6 procedural WAV micro-SFX, and 5 AGSL RuntimeShaders.
- `device/`: Architecture-independent Android 8–16 universal DEX agent (`AibUniversalAgent.java`, prebuilt `prebuilt/aibridge_agent.jar`), Android 15 hardware frame feeder (`AibFrameFeeder.java`), and dynamic prime-core boot service (`aibridge_boot_service.sh`).
- `kernel_patches/`: Portable Linux 4.4–6.6+ compat header (`new_files/aibridge_compat.h`), standalone EL1 kernel modules (`new_files/`), and universal kernel patch (`aibridge_universal_kernel.patch`).
- `scripts/`: Zero-pitfall studio CLIs (`aib_doctor.py`, `aib_scaffold.py`, `aib_catalog.py`, `aib_assets.py`, `aib_perf.py`, `aib_security_audit.py`, `aib_apk_check.py`, `aib_vm.py`), automated GKI & Non-GKI kernel patcher (`patch_any_kernel.py`), Magisk/KernelSU/APatch module packager (`build_universal_module.py`), safe flash/RAM-boot/restore scripts, and verification suites.
- `benchmarks/`: Reproducible side-by-side latency & throughput benchmarks against standard `adb`.
- `skills/`: Distributable Agent Skills (`aibridge`, `android-indie-flow` Indie-4 spec-first workflow, and `android-aibridge-qa` live verification loop) via `npx skills add liubendou/aibridge`.
- `templates/`: 1-page `APP_SPEC_TEMPLATE.md` sign-off sheet for solo/indie Android projects.

## Engineering Guardrails
- Keep all CLI commands compatible with `--json` and `-y` / `--yes` / `--non-interactive`.
- Keep `host/aibridge_mcp.py` `stdout` strictly pure JSON-RPC 2.0 frames (route any diagnostic logs to `stderr`).
- Keep `device/prebuilt/aibridge_agent.jar` compiled with `-source 8 -target 8` DEX bytecode so it runs across ARM64, ARM32, and x86_64 Android 8–16 phones without recompilation.
- Always verify kernel changes via `--ram-boot` before writing to a boot partition.
- Whenever UAPI opcodes or MCP tool schemas change, update `README.md`, `README.zh-CN.md`, and `skills/aibridge/SKILL.md` together.
