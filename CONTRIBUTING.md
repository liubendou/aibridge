# Contributing to `AIBridge`

Contributions expanding device coverage (additional Linux 5.10 / 5.15 / 6.1 / 6.6 GKI kernels, Android 16 display/input hooks, or SoC-specific benchmarks) and improving MCP tooling are welcome!

## Pre-PR Checklist
1. Ensure Python syntax, universal DEX packaging, and MCP JSON-RPC `initialize` + `tools/list` pass without hardware attached:
   ```bash
   python3 -m py_compile host/*.py benchmarks/*.py scripts/*.py
   python3 scripts/build_universal_module.py
   ```
2. Keep CLI flags backward-compatible with `--json` and `--yes` / `--non-interactive`.
3. Keep `device/AibUniversalAgent.java` compatible with Android 8–16 (`-source 8 -target 8`) and independent of screen resolution or CPU core count.
4. On physical kernel builds, always verify via `./scripts/flash_boot_safe.sh --ram-boot` first and attach output from `benchmarks/run_vs_adb_benchmark.py --json --yes`.
