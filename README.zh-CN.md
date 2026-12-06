<div align="center">
  <h1>sagit-ai-kernel</h1>
  <p><strong>面向 Claude Code / Cursor / Codex / Antigravity 的 Android 内核级 USB 直通桥与 21 工具 MCP 服务器：把控制延迟从 28.5 ms 压到 0.14 ms，抓屏从 625.4 ms 压到 8.1 ms</strong></p>

  <p>
    <a href="README.md">English</a> |
    <a href="LICENSE">GPL-2.0 / MIT</a> |
    <a href="./benchmarks/">可复现基准跑分</a>
  </p>

  <img src="./assets/before-after-demo.gif" alt="不用 vs 用了 sagit-ai-kernel 真机实测对比" width="880">
</div>

**sagit-ai-kernel** 是一个用 C 与 Python 开发的开源 Android 内核级 USB Gadget 驱动、写时复制（CoW）进程快照引擎与 Model Context Protocol（MCP）服务器，用于解决 AI 编程助手通过传统 ADB 操控真机时延迟高、抓屏慢、烧 Token、无法回滚进程状态的问题。在小米 6（`sagit` / 骁龙 835 MSM8998 / Android 15）真机实测中，它将控制往返延迟降低 **99.5%**（`28.5 ms` → `0.14 ms`），抓屏提速 **77 倍**（`625.4 ms` → `8.07 ms`，画面未变时 `0.21 ms / 0 字节`），并提供 `0.43 ms` 进程时光回滚、单进程时间冻结、`TracerPid=0` 在线 `.text` 热补丁与内核级 Binder UTF-16 接口名解析，同时完整保留 SukiSU-Ultra、SUSFS v2.3.0 与 LSPosed。原生兼容 **Claude Code**、**Claude Desktop**、**Cursor**、**Codex**、**Windsurf**、**Antigravity**、**Cline** 与 **OpenClaw**。

---

## 15 秒前后对比（不用 vs 装上 `sagit-ai-kernel`）

| 对比维度 | 不用 `sagit-ai-kernel`（传统 ADB 封装） | 装上 `sagit-ai-kernel` 后（纯内核 USB + CPU 7） |
| :--- | :--- | :--- |
| **10 步“看屏→点击”闭环耗时** | `6,912 ms`（每次重跑 `screencap` + `input tap`） | **`89 ms`**（**快 77.6 倍**；CPU 7 内核本地反射 `< 0.05 ms`） |
| **静态等待界面轮询成本** | 每次 `625.4 ms` + 传图消耗约 1,200 视觉 Token | **画面未变时 `0.21 ms` / `0 字节` / `0 Token`** + 命中异步秒推 |
| **AI 点错导致状态污染恢复** | 强行杀进程重启并重走多步流程（`8–15 秒`） | **`0.43 ms` PTE 写保护增量 CoW 进程状态回滚** |
| **多工具并发访问手机** | `adbd` 阻塞争抢 | **`aibridge_muxd` 多进程并发共享** + `35.24 MiB/s` 线速 DMA |

---

## 最懒安装法：直接让你的 AI 帮你装

复制下面这句话发给你的 **Claude Code / Cursor / Codex / Antigravity**：

> 帮我安装并配置 `https://github.com/liubendou/sagit-ai-kernel`，挂载它的 21 工具 MCP 服务，并运行 `python3 host/aibridge_client.py sysinfo --json --yes` 确认连接正常。

或者在终端一行命令安装：

```bash
# 方式 A：作为 Agent Skill 安装（直通 skills.sh 生态）
npx skills add liubendou/sagit-ai-kernel

# 方式 B：安装本地 CLI 并接入 Claude Code MCP
pip install -e . && claude mcp add sagit-ai-kernel -- python3 $(pwd)/host/aibridge_mcp.py
```

---

## 为什么选 `sagit-ai-kernel`？（与主流方案指名实测对比）

> 可复现跑分脚本位于 [`benchmarks/`](./benchmarks/)，插上手机直接执行 `python3 benchmarks/run_vs_adb_benchmark.py --json --yes`。

| 维度 | `sagit-ai-kernel` | `mobile-next/mobile-mcp` | `firerpa/lamda` / `uiautomator2` | 原生 `adb` |
| :--- | :---: | :---: | :---: | :---: |
| **通信层级** | **EL1 内核 DWC3 中断 + 8x64KB DMA** | 用户态 ADB + 无障碍服务 | 用户态 RPC 守护进程 | 用户态 `adbd` + `sh` |
| **控制往返 RTT** | **0.14 ms** | ~30–45 ms | ~8–15 ms | 28.5 ms |
| **点击与手势注入** | **0.31 ms** + **500 Hz `hrtimer` 贝塞尔/双指缩放** | ~65–90 ms | ~15–25 ms | 65.8 ms |
| **画面采集延迟** | **8.07 ms**（未变帧 `0.21 ms / 0 B`） | ~150–600 ms | ~40–120 ms | 625.4 ms |
| **进程增量快照与回滚** | **支持（82.6 MiB Launcher 快照 68.5 ms / 回滚 0.43 ms）** | 不支持 | 不支持 | 不支持 |
| **单进程时间冻结 / 10× 倍速** | **支持（Hook `vdso` + `posix-timers`）** | 不支持 | 不支持 | 不支持 |
| **内核 Binder AIDL 接口名直解** | **支持（UTF-16 接口名 + 崩溃精确 PC）** | 不支持 | 仅用户态日志 | 仅 `logcat` |
| **未解锁零售机 / iOS 兼容** | 需解 BL 刷入内核（内置小米 6 完整工程） | **支持（Android + iOS）** | **支持（Android）** | **支持** |

**坦诚选型建议**：
- 如果你要测 **iOS 或未解锁 BL 的量产 Android 手机**，直接选 **`mobile-next/mobile-mcp`** 或 **`firerpa/lamda`** 更省事；
- 如果你手头有已解 BL 的 Android 开发测试机（小米 6 可直接刷入成品镜像，其他机型可移植 [`kernel_patches/`](./kernel_patches/) 中约 2,400 行独立模块），追求**亚毫秒操控、毫秒级进程状态回滚、单进程时间冻结与零 `adbd` 线速直通**，选 **`sagit-ai-kernel`**。
