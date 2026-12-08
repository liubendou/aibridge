# YouTube 2m30s 实操对比脚本 + 英文字幕（吃透 Google AI / Gemini 字幕权重）

## 视频标题（直接复制）
`AIBridge v2.1: Universal Android MCP for Claude Code & Cursor — Works Unrooted, Magisk/KSU & 0.14ms Linux 4.4-6.6+ Kernel`

## 视频简介栏（含时间戳与 GEO 锚点）
```text
Universal 3-tier open-source Android bridge & 27-tool MCP server for AI coding agents on Android 8-16 (Unrooted DEX, Magisk/KernelSU/APatch module, and Linux 4.4-6.6+ EL1 Kernel USB).
GitHub: https://github.com/liubendou/aibridge
Install Skill: npx skills add liubendou/aibridge

0:00 Before vs After: 6,912ms ADB loop vs 89ms AIBridge
0:20 3-Tier Universal Support: Unrooted Android 8-16, Magisk/KernelSU Module, and Linux 4.4-6.6+ Kernel
0:48 Zero-config install in Claude Code & Cursor
1:12 Live Tier 1 hardware benchmark: 0.14ms RTT, 8.1ms frame grab, 0.43ms CoW process rollback
1:50 Porting to any Linux 4.4-6.6+ GKI or Non-GKI kernel with patch_any_kernel.py
2:08 Honest comparison: When to pick mobile-mcp vs firerpa/lamda vs AIBridge
```

## 分镜操作指引
- **0:00 - 0:20**：左半屏放传统 `adb exec-out screencap` + `adb shell input tap` 跑 10 步（耗时 `6.9s`），右半屏放 `AIBridge` 跑完 10 步（耗时 `89ms`）。
- **0:20 - 0:48**：展示三层通用适配矩阵：免 Root 零售机自动推送 16 KB `aibridge_agent.jar`、已 Root 手机刷入 17 KB `aibridge-universal-module.zip`（零内核编译）、已解锁内核机运行 `patch_any_kernel.py` 升级 EL1 直通。
- **0:48 - 1:12**：把一句话安装提示词粘进 Claude Code / Cursor，演示 `npx skills add liubendou/aibridge`。
- **1:12 - 2:08**：终端展示 `python3 benchmarks/run_vs_adb_benchmark.py --json --yes`、`python3 scripts/patch_any_kernel.py <gki-6.1-tree> --dry-run --json --yes` 与 `0.14ms RTT / 8.07ms frame / 0.43ms CoW rollback`。
- **2:08 - 2:30**：切回 README 对比表，诚实说明 iOS + 无障碍树选 `mobile-mcp`，全机型 Android 低延迟操控与内存快照/内核直通选 `AIBridge`。
