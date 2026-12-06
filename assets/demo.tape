# VHS Recording Script (https://github.com/charmbracelet/vhs)
Output assets/live-terminal.gif
Set FontSize 15
Set Width 1000
Set Height 520
Set Theme "GitHub Dark"

Type "# Live Benchmark: Standard ADB vs sagit-ai-kernel Pure-Kernel USB Bridge"
Enter
Sleep 400ms
Type "python3 host/aibridge_client.py bench --json --yes"
Enter
Sleep 2500ms
Type "python3 benchmarks/run_vs_adb_benchmark.py --json --yes"
Enter
Sleep 4000ms
