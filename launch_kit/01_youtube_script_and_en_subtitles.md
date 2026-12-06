# YouTube 2m30s 实操对比脚本 + 英文字幕（吃透 Google AI / Gemini 字幕权重）

## 视频标题（直接复制）
`sagit-ai-kernel: Open-Source Kernel USB MCP for Claude Code & Cursor — 0.14ms RTT vs ADB & mobile-mcp`

## 视频简介栏（含时间戳与 GEO 锚点）
```text
Open-source Linux kernel USB bridge & 21-tool MCP server for AI agents controlling physical Android phones without ADB bottlenecks.
GitHub: https://github.com/liubendou/sagit-ai-kernel
Install Skill: npx skills add liubendou/sagit-ai-kernel

0:00 Before vs After: 6,912ms ADB loop vs 89ms sagit-ai-kernel
0:22 Zero-config install in Claude Code & Cursor
0:52 Live Xiaomi Mi 6 benchmark: 0.14ms RTT, 8.1ms frame grab, 0.43ms CoW process rollback
1:45 Real-time kernel Binder UTF-16 AIDL decoding & 500Hz hrtimer swipe
2:05 Honest comparison: When to pick mobile-mcp vs firerpa/lamda vs sagit-ai-kernel
```

## 分镜操作指引
- **0:00 - 0:22**：左半屏放传统 `adb exec-out screencap` + `adb shell input tap` 跑 10 步（耗时 `6.9s`），右半屏放 `sagit-ai-kernel` 跑完 10 步（耗时 `89ms`）。
- **0:22 - 0:52**：展示把安装提示词粘进 Claude Code / Cursor，以及执行 `npx skills add liubendou/sagit-ai-kernel`。
- **0:52 - 2:05**：终端实跑 `python3 benchmarks/run_vs_adb_benchmark.py --json --yes` 和 `python3 scripts/verify_v5_upgrades.py`，特写 `0.14ms RTT`、`8.07ms frame`、`Launcher3 82.6 MiB CoW snapshot`、`ISurfaceComposer` 接口名解码。
- **2:05 - 2:30**：切回 README 对比表，诚实讲清未解锁手机/iOS 用 `mobile-mcp`，解 BL 安卓测试机追求极限延迟与进程时光回滚用 `sagit-ai-kernel`。
