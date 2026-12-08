# 5 大活跃高星 Awesome 榜单 PR 文案 + 顶流社区 Show & Tell

## 1. `punkpeye/awesome-mcp-servers`（98.9k Stars，分类：`Embedded System` 或 `Developer Tools`）
- **插入的一行格式**：
```markdown
- [liubendou/aibridge](https://github.com/liubendou/aibridge) 🐍 🏎️ 🐧 - Universal 3-tier Android bridge and 31-tool MCP server for Android 8–16 (unrooted DEX, Magisk/KernelSU/APatch module, and Linux 4.4–6.6+ EL1 kernel USB delivering 0.14ms RTT, 8ms frame grab, and 0.43ms CoW process rollback).
```
- **PR Title**：`Add AIBridge (Universal 3-tier Android & Linux 4.4-6.6+ kernel MCP server)`
- **PR Body**：
```markdown
Adds `AIBridge`, an open-source universal Android bridge and zero-dependency 31-tool Python stdio MCP server (`host/aibridge_mcp.py`) supporting Android 8–16 across three automatic tiers: zero-install unrooted DEX mode, a universal Magisk/KernelSU/APatch root module, and a portable Linux 4.4–6.6+ EL1 USB gadget kernel mode (`0.14ms` RTT, `8.07ms` frame capture, `0.43ms` CoW rollback).
- License: MIT / GPL-2.0
- Tested with Claude Code, Cursor, Codex, and Antigravity.
```

---

## 2. `sickn33/agentic-awesome-skills`（50.9k Stars）& `VoltAgent/awesome-agent-skills`
- **插入的一行格式**：
```markdown
- **[AIBridge](https://github.com/liubendou/aibridge)** (`npx skills add liubendou/aibridge`) - Universal 3-tier Android control skill & 31-tool MCP server (unrooted Android 8–16, Magisk/KernelSU module, and 0.14ms Linux 4.4–6.6+ EL1 kernel USB with CoW process rollback).
```

---

## 3. `ComposioHQ/awesome-claude-skills`（81.1k Stars）
- **插入的一行格式**：
```markdown
- [AIBridge](https://github.com/liubendou/aibridge) - Let Claude Code drive any Android 8–16 phone via a 31-tool MCP server (auto-adapting across unrooted DEX, Magisk/KernelSU/APatch, and 0.14ms EL1 kernel USB with 0.43ms CoW rollback).
```

---

## 4. `Arindam200/awesome-ai-apps`（17.3k Stars）
- **插入的一行格式**：
```markdown
- **[AIBridge](https://github.com/liubendou/aibridge)** - Universal Android 8–16 bridge & 31-tool MCP server replacing slow ADB loops across unrooted phones, Magisk/KernelSU root modules, and Linux 4.4–6.6+ kernels.
```

---

## 5. `WenyuChiou/awesome-agentic-ai-zh`（9.2k Stars，中文 Agent 合集）
- **插入的一行格式**：
```markdown
- [AIBridge](https://github.com/liubendou/aibridge) - 覆盖免 Root、Magisk/KernelSU 通用模块与 Linux 4.4–6.6+ 内核直通的三层全机型 Android 31 工具 MCP / Skill（最高 0.14ms 控制延迟、8ms 抓屏与 0.43ms CoW 进程状态回滚）。
```

---

## 6. 顶流宿主仓库 `Show and Tell` 讨论帖（发在 `modelcontextprotocol/servers` Discussions）
- **Title**：`Show & Tell: AIBridge – Universal 3-Tier Android MCP Server (Unrooted, Magisk/KSU & 0.14ms Linux 4.4-6.6+ Kernel Mode)`
- **Body**：
```markdown
Sharing **AIBridge v3.1** (`https://github.com/liubendou/aibridge`), a zero-dependency 31-tool Python stdio MCP server (`host/aibridge_mcp.py`) designed to eliminate slow ADB polling loops when AI coding agents test physical Android hardware.

A single `AIBridgeClient(backend="auto")` interface automatically adapts across three tiers:
1. **Tier 3 (Unrooted Android 8–16)**: Zero-install 16 KB architecture-independent DEX agent (`device/prebuilt/aibridge_agent.jar`) over a persistent loopback TCP binary protocol (`127.0.0.1:27183`) with `since_seq` zero-byte idle frame dedup and on-device `4x4` grid visual reflex.
2. **Tier 2 (Rooted Phones — Zero Kernel Compile)**: Flashable 17 KB Magisk/KernelSU/SukiSU/APatch module adding `/proc/<pid>/mem` R/W and memory snapshots across Snapdragon, Dimensity, Tensor, and Exynos.
3. **Tier 1 (EL1 Kernel Mode — Linux `4.4 → 6.6+`, Non-GKI & GKI)**: Automated `scripts/patch_any_kernel.py` + `aibridge_compat.h` delivering `0.14 ms` USB RTT, `0.31 ms` 500 Hz `hrtimer` Bezier/pinch gestures, `8.07 ms` frame capture (`0.21 ms / 0 B` idle), `0.43 ms` CoW process rollback, per-app time freeze, and UTF-16 Binder AIDL tracing.

All C kernel modules, Java universal agent, and Python MCP code are open-source!
```
