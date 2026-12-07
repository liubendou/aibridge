# Reproducible Hardware Benchmarks (`AIBridge` vs. Standard ADB)

Baseline Tier 1 EL1 Kernel numbers below were measured live on physical **Xiaomi Mi 6 (`sagit`, Qualcomm Snapdragon 835 MSM8998, 6 GB RAM, LineageOS 22.2 Android 15, Kernel `4.4.302-perf-aibridge`)** over USB 2.0 High-Speed (`480 Mbps`).

Starting with **v2.0.0**, `run_vs_adb_benchmark.py` auto-detects any connected Android 8–16 device (Tier 1 Kernel USB, Tier 2 Universal Root, or Tier 3 Universal Unrooted) and reports the active backend alongside measured latencies.

## Run Locally on Any Connected Android Phone

```bash
# Auto-detect backend (Tier 1 -> Tier 2 -> Tier 3)
python3 benchmarks/run_vs_adb_benchmark.py --json --yes

# Force Tier 2/3 Universal mode on a specific device serial
python3 benchmarks/run_vs_adb_benchmark.py --backend universal --serial <DEVICE_SERIAL> --json --yes

# Tier 1 live kernel regression suites
python3 scripts/verify_v2_integrated.py
python3 scripts/verify_v5_upgrades.py
```

## Measured Tier 1 Hardware Results Summary (Xiaomi Mi 6 `sagit` / Android 15)

| Benchmark Workload | Standard `adb` | `AIBridge` Tier 1 (EL1 Kernel) | Speedup / Gain |
|---|---:|---:|---:|
| Control Round-Trip (`x500`) | `28.50 ms` | **`0.140 ms`** (`min 0.101 ms`) | **203.5× faster** |
| Touchscreen Tap (`x200`) | `65.80 ms` | **`0.315 ms`** (`min 0.235 ms`) | **208.9× faster** |
| Live Screen Capture (`270×480 RGB565`) | `625.40 ms` | **`8.070 ms`** | **77.5× faster** |
| Unchanged Screen Check (`since_seq`) | `625.40 ms` | **`0.214 ms` (`0 bytes` sent)** | **2,922× faster / 100% VLM token savings** |
| EP2 `8×64KB` Bulk Sink DMA (`8 MiB`) | ~12–18 MiB/s | **`35.24 MiB/s`** | Near USB 2.0 physical ceiling |
| Zero-ADB FBE `/data/local/tmp` Pull (`2 MiB`) | `adbd` mediated | **`29.75 MiB/s`** (SHA-256 verified) | Direct kernel `init` keyring |
| CoW Process Snapshot (`target_probe`) | Unsupported | **`0.77 ms`** (`0` upfront page copies) | Hardware PTE Write-Protect |
| CoW Process Snapshot (`Launcher3`, `82.6 MiB`) | Unsupported | **`68.52 ms`** (`21,158` pages, `32` threads) | Scales to commercial ART apps |
| CoW Process Rollback (`dirty_pages` only) | Force-restart (`~10 s`) | **`0.426 ms`** | **>20,000× faster recovery** |
