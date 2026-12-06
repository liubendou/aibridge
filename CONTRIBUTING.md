# Contributing to `sagit-ai-kernel`

Contributions porting `f_aibridge.c` and `aibridge_snap.c` to additional SoCs/kernels (e.g., GKI 5.10 / 5.15 / 6.1 / 6.6) or improving MCP tooling are welcome!

## Pre-PR Checklist
1. Ensure Python syntax and MCP JSON-RPC `initialize` + `tools/list` pass without hardware attached:
   ```bash
   python3 -m py_compile host/*.py benchmarks/*.py scripts/*.py
   ```
2. Keep CLI flags backward-compatible with `--json` and `--yes` / `--non-interactive`.
3. On physical hardware changes, always verify via `./scripts/flash_boot_safe.sh --ram-boot` first and attach output from `benchmarks/run_vs_adb_benchmark.py --json --yes`.
