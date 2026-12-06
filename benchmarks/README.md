# Reproducible Hardware Benchmarks (`sagit-ai-kernel` vs. Standard ADB)

All numbers below were measured live on physical **Xiaomi Mi 6 (`sagit`, Qualcomm Snapdragon 835 MSM8998, 6 GB RAM, LineageOS 22.2 Android 15, Kernel `4.4.302-perf-aibridge`)** over USB 2.0 High-Speed (`480 Mbps`).

## Run Locally in 10 Seconds

```bash
python3 benchmarks/run_vs_adb_benchmark.py --json --yes
python3 scripts/verify_v2_integrated.py
python3 scripts/verify_v5_upgrades.py
```

## Measured Results Summary

| Benchmark Workload | Standard `adb` | `sagit-ai-kernel` v5 | Speedup / Gain |
|---|---:|---:|---:|
| Control Round-Trip (`x500`) | `28.50 ms` | **`0.140 ms`** (`min 0.101 ms`) | **203.5x faster** |
| Touchscreen Tap (`x200`) | `65.80 ms` | **`0.315 ms`** (`min 0.235 ms`) | **208.9x faster** |
| Live Screen Capture (`270x480 RGB565`) | `625.40 ms` | **`8.070 ms`** | **77.5x faster** |
| Unchanged Screen Check (`since_seq`) | `625.40 ms` | **`0.214 ms` (`0 bytes` sent)** | **2,922x faster / 100% VLM token savings** |
| EP2 `8x64KB` Bulk Sink DMA (`8 MiB`) | ~12–18 MiB/s | **`35.24 MiB/s`** | Near USB 2.0 physical ceiling |
| Zero-ADB FBE `/data/local/tmp` Pull (`2 MiB`) | `adbd` mediated | **`29.75 MiB/s`** (SHA-256 verified) | Direct kernel `init` keyring |
| CoW Process Snapshot (`target_probe`) | Unsupported | **`0.77 ms`** (`0` upfront page copies) | Hardware PTE Write-Protect |
| CoW Process Snapshot (`Launcher3`, `82.6 MiB`) | Unsupported | **`68.52 ms`** (`21,158` pages, `32` threads) | Scales to commercial ART apps |
| CoW Process Rollback (`dirty_pages` only) | Force-restart (`~10 s`) | **`0.426 ms`** | **>20,000x faster recovery** |
