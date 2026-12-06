# AGENTS.md

## Common Commands (Run Directly)
- Install Python CLI & MCP entrypoints: `pip install -e .`
- Non-interactive device health check: `python3 host/aibridge_client.py sysinfo --json --yes`
- Run live vs-ADB benchmark: `python3 benchmarks/run_vs_adb_benchmark.py --json --yes`
- Start multi-client USB multiplexer: `python3 host/aibridge_muxd.py &`
- Run full v5 hardware regression suite: `python3 scripts/verify_v5_upgrades.py`
- Incremental kernel build (~11s): `./scripts/build_kernel.sh`
- Zero-flash RAM boot test: `./scripts/flash_boot_safe.sh --ram-boot out/boot_ai_final.img`

## Directory Map
- `host/`: Zero-dependency Python `libusb` SDK (`aibridge_client.py`), 21-tool MCP server (`aibridge_mcp.py`), multi-client Unix-socket multiplexer (`aibridge_muxd.py`), and Zero-ADB workspace sync (`pc_workspace_sync.py`).
- `kernel_patches/`: Portable standalone kernel modules (`new_files/`) and unified patch (`sagit_ai_kernel_final.patch`).
- `device/`: Android 15 `VirtualDisplayConfig` hardware frame feeder (`AibFrameFeeder.java`) and boot auto-start script (`aibridge_boot_service.sh`).
- `benchmarks/`: Reproducible side-by-side latency & throughput benchmarks against standard `adb`.
- `skills/sagit-ai-kernel/`: Distributable Agent Skill (`npx skills add liubendou/sagit-ai-kernel`).
- `scripts/`: Safe flash/RAM-boot/restore scripts and live hardware verification suites.

## Engineering Guardrails
- Keep all CLI commands compatible with `--json` and `-y` / `--yes` / `--non-interactive`.
- Keep `host/aibridge_mcp.py` `stdout` strictly pure JSON-RPC 2.0 frames (route any diagnostic logs to `stderr`).
- Always verify kernel changes via `--ram-boot` before writing to `/dev/block/sde40`.
- Whenever UAPI opcodes or MCP tool schemas change, update `README.md`, `README.zh-CN.md`, and `skills/sagit-ai-kernel/SKILL.md` together.
