# 5 大活跃高星 Awesome 榜单 PR 文案 + 顶流社区 Show & Tell

## 1. `punkpeye/awesome-mcp-servers`（98.9k Stars，分类：`Embedded System` 或 `Developer Tools`）
- **插入的一行格式**：
```markdown
- [liubendou/sagit-ai-kernel](https://github.com/liubendou/sagit-ai-kernel) 🐍 🏎️ 🐧 - Kernel-level Android USB gadget bridge and 21-tool MCP server delivering 0.14ms RTT, 8ms frame capture, Copy-on-Write process rollback, per-app time dilation, and Binder AIDL tracing.
```
- **PR Title**：`Add sagit-ai-kernel (Kernel-level Android USB MCP server)`
- **PR Body**：
```markdown
Adds `sagit-ai-kernel`, an open-source kernel-space Android USB bridge and zero-dependency 21-tool Python stdio MCP server (`host/aibridge_mcp.py`) for controlling, snapshotting/rolling back, and tracing physical Android hardware at sub-millisecond latency.
- License: MIT / GPL-2.0
- Tested with Claude Code, Cursor, Codex, and Antigravity.
```

---

## 2. `sickn33/agentic-awesome-skills`（50.9k Stars）& `VoltAgent/awesome-agent-skills`
- **插入的一行格式**：
```markdown
- **[sagit-ai-kernel](https://github.com/liubendou/sagit-ai-kernel)** (`npx skills add liubendou/sagit-ai-kernel`) - Sub-millisecond kernel-level Android control, 8ms screen capture, and Copy-on-Write process rollback skill for Claude Code, Cursor, Codex, and Antigravity.
```

---

## 3. `ComposioHQ/awesome-claude-skills`（81.1k Stars）
- **插入的一行格式**：
```markdown
- [sagit-ai-kernel](https://github.com/liubendou/sagit-ai-kernel) - Let Claude Code drive physical Android hardware via a pure-kernel USB bridge (0.14ms RTT, 8ms frame grab, 0.43ms process rollback, and 21 MCP tools).
```

---

## 4. `Arindam200/awesome-ai-apps`（17.3k Stars）
- **插入的一行格式**：
```markdown
- **[sagit-ai-kernel](https://github.com/liubendou/sagit-ai-kernel)** - AI-native Linux kernel USB gadget + 21-tool MCP server that replaces slow ADB loops on physical Android devices (77x faster frame capture + CoW time-travel process rollback).
```

---

## 5. `WenyuChiou/awesome-agentic-ai-zh`（9.2k Stars，中文 Agent 合集）
- **插入的一行格式**：
```markdown
- [sagit-ai-kernel](https://github.com/liubendou/sagit-ai-kernel) - 绕过传统 ADB 的 Android 内核级 USB 直通桥与 21 工具 MCP / Skill（0.14ms 控制延迟、8ms 抓屏、0.43ms 写时复制进程状态回滚与 Binder 接口解析）。
```

---

## 6. 顶流宿主仓库 `Show and Tell` 讨论帖（发在 `modelcontextprotocol/servers` Discussions）
- **Title**：`Show & Tell: Kernel-Space Android USB MCP Server (0.14ms RTT + CoW Process Rollback)`
- **Body**：
```markdown
Sharing an experiment pushing MCP below userspace on Android: **sagit-ai-kernel** (`https://github.com/liubendou/sagit-ai-kernel`).

Most mobile MCP servers wrap `adb shell` + `screencap` (~625ms/frame). By implementing a dedicated ConfigFS DWC3 USB function (`f_aibridge.c`) pinned to an isolated big core (`CPU 7`) and hooking `do_wp_page()`, `vdso.c`, and `binder.c`, our zero-dependency Python stdio MCP server (`host/aibridge_mcp.py`, 21 tools) achieves:
- `0.14 ms` control ping RTT & `0.31 ms` touch injection + 500 Hz `hrtimer` Bezier/pinch gestures
- `8.07 ms` frame capture (`0.21 ms` / `0 bytes` when unchanged) + `< 50 us` in-kernel `4x4` spatial grid reflex
- `0.43 ms` Copy-on-Write process rollback (`aib_snap_create` / `aib_snap_restore`)
- Multi-client sharing via `host/aibridge_muxd.py`

All C kernel modules and Python MCP code are open-source!
```
