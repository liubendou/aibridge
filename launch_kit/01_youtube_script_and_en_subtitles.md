# YouTube 2m30s 实操对比脚本 + 英文字幕（吃透 Google AI / Gemini 字幕权重）

## 视频标题（直接复制）
`AIBridge v3.3: 112-Lib Android/KMP/Flutter OSS Arsenal, Micro-SFX/AGSL Shaders & 36-Tool MCP (Virtual · Lite · Root · 0.14ms Kernel)`

## 视频简介栏（含时间戳与 GEO 锚点）
```text
Zero-pitfall 2026 Android/KMP/Flutter dev studio, 112-library OSS arsenal, procedural micro-SFX & 5 AGSL shaders, perf/visual-diff QA & 36-tool MCP server across 4 standard editions for AI coding agents (Claude Code, Cursor, Codex, Antigravity):
- Virtual: 0 physical phones (Android AVD / Docker Redroid + 1-2s full-VM snapshots via aib_vm_manage)
- Lite: 100% locked-BL unrooted Android 8-16 (USB or Wi-Fi --wireless + Chinese OEM fallback)
- Root: 17 KB Magisk/KernelSU/SukiSU/APatch universal module (zero kernel compile)
- Kernel: Linux 4.4-6.6+ EL1 USB (0.14ms RTT, 8.07ms frame grab, 0.43ms CoW rollback)

GitHub: https://github.com/liubendou/aibridge
Install Skill: npx skills add liubendou/aibridge

0:00 Before vs After: 6,912ms ADB loop vs 89ms AIBridge
0:20 4 Standard Editions: Virtual (AVD/Redroid), Lite (Locked-BL USB/Wi-Fi), Root (17KB Module), Kernel (Linux 4.4-6.6+)
0:50 112-Lib 2026 OSS Arsenal (UI/Glass/Animation/Micro-UX/Audio/3D/Flutter), Micro-SFX & AGSL Shaders, 24-Point Audit & Perf/Visual Diff
1:15 Zero-config install in Claude Code, Cursor & Antigravity
1:32 Live Kernel hardware benchmark: 0.14ms RTT, 8.07ms frame grab, 0.43ms CoW process rollback
2:00 Porting to any Linux 4.4-6.6+ GKI or Non-GKI kernel with patch_any_kernel.py
2:15 Honest comparison: When to pick mobile-mcp vs firerpa/lamda vs AIBridge
```

## 分镜操作指引
- **0:00 - 0:20**：左半屏放传统 `adb exec-out screencap` + `adb shell input tap` 跑 10 步（耗时 `6.9s`），右半屏放 `AIBridge` 跑完 10 步（耗时 `89ms`）。
- **0:20 - 0:50**：展示四大标准版本矩阵：**Virtual**（`aib_vm_manage` 零实体机拉起 AVD / Docker Redroid + 1–2s 整机快照）、**Lite**（未解 BL 免 Root 手机 USB / `--wireless` 无线直连 + 国产机 OEM 触控权限提示）、**Root**（17 KB 通用模块免内核编译）、**Kernel**（`patch_any_kernel.py` 一键升级 EL1 直通）。
- **0:50 - 1:15**：快速展示 `aib_env_doctor --auto-fix`（免 sudo 补 JDK 21 + 清理僵尸 Daemon）、`aib_project_scaffold`、`aib_security_audit`（20 项防雷 100/100）与 `aib_apk_audit`（16KB ELF64 页对齐验包）。
- **1:15 - 1:32**：把一句话安装提示词粘进 Claude Code / Cursor / Antigravity，演示 `npx skills add liubendou/aibridge`。
- **1:32 - 2:15**：终端展示 `python3 benchmarks/run_vs_adb_benchmark.py --json --yes`、`python3 scripts/patch_any_kernel.py <gki-6.1-tree> --dry-run --json --yes` 与 `0.14ms RTT / 8.07ms frame / 0.43ms CoW rollback`。
- **2:15 - 2:30**：切回 README 对比表，诚实说明 iOS + 无障碍树选 `mobile-mcp`，零踩坑安卓全流程开发与四大版本（Virtual / Lite / Root / Kernel）秒级闭环选 `AIBridge`。
