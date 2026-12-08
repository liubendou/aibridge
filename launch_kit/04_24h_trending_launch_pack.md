# AIBridge v3.1.0 24 小时集中发射包（建议周二或周三北京时间 22:00 同步引爆冲 GitHub Trending）

## 一、GitHub 仓库元数据与 Release v3.1.0 核对清单

- **仓库地址**：`https://github.com/liubendou/aibridge`（旧地址 `liubendou/sagit-ai-kernel` 自动 301 重定向）
- **英文 About 简介**：
  `Universal 3-tier Android bridge & 31-tool MCP server (Unrooted, Magisk/KSU & Linux 4.4-6.6+ Kernel): 0.14ms RTT, 8ms frame grab, CoW rollback.`
- **14 个高权重 Topics**：
  `mcp`, `mcp-server`, `agent-skills`, `claude-code`, `cursor`, `android`, `android-kernel`, `android-15`, `linux-kernel`, `gki`, `magisk`, `kernelsu`, `mobile-automation`, `ai-agents`
- **Release `v3.1.0` 四大附件**：
  1. `aibridge-universal-module.zip`（通用 Magisk / KernelSU / SukiSU / APatch 模块，支持 Android 8–16 多数已 Root 手机）
  2. `aibridge_agent.jar`（16 KB 架构无关通用 DEX 引擎，免 Root 手机直接可用）
  3. `boot_ai_final_sagit_v3.1.0.img`（小米 6 `sagit` 参考预编译通用内核镜像）
  4. `SHA256SUMS.txt`（完整性校验清单）

---

## 二、海外渠道集中发射文案

### 1. X / Twitter（主帖附 `assets/before-after-demo.gif`，链接放一楼防限流！）
**主帖（Main Tweet）**：
```text
ADB was never built for AI agents: 625ms screenshots, 65ms taps, zero state rollback.

Meet AIBridge v3.1 — one 31-tool Android MCP server & Skill for Android 8–16:
• Tier 3: Works on unrooted phones (0 install)
• Tier 2: 17 KB Magisk/KernelSU module (0 kernel compile)
• Tier 1: Linux 4.4–6.6+ EL1 kernel (0.14ms RTT, 8.1ms frame, 0.43ms CoW rollback)

Paste to Claude Code / Cursor:
"Install and configure liubendou/aibridge" 👇
```
**一楼回复（Reply #1）**：
```text
Open-source repo, universal Magisk/KSU zip, GKI 4.4-6.6+ kernel patcher & SKILL.md:
https://github.com/liubendou/aibridge

One-line skill install:
npx skills add liubendou/aibridge
```

### 2. Hacker News（`Show HN`，克制平实标题 + 作者首评硬核拆解）
- **Title**：`Show HN: AIBridge – Universal 3-tier Android bridge and 31-tool MCP server (0.14ms in kernel mode)`
- **URL**：`https://github.com/liubendou/aibridge`
- **作者首楼评论（发完立刻贴上）**：
```text
Author here. When using Claude Code and Cursor on physical Android phones, `adbd` was the dominant bottleneck: `adb exec-out screencap` took ~625ms/frame, `input tap` forked a shell (~66ms), and an accidental tap meant 10+ seconds restarting the app.

AIBridge v3.1 exposes a single zero-dependency 31-tool Python MCP server (`host/aibridge_mcp.py`) that auto-selects across three tiers (`AIBridgeClient(backend="auto")`):
1. Tier 3 (Unrooted Android 8–16): Auto-pushes a 16 KB architecture-independent DEX agent (`device/prebuilt/aibridge_agent.jar`) bound to `127.0.0.1:27183`, eliminating per-action `adb shell` forks and adding `since_seq` zero-byte idle frame dedup + on-device `4x4` grid visual reflex.
2. Tier 2 (Rooted Android 8–16, zero kernel compile): A 17 KB Magisk/KernelSU/SukiSU/APatch module adding direct `/proc/<pid>/mem` R/W and memory snapshots across Snapdragon, Dimensity, Tensor, and Exynos.
3. Tier 1 (EL1 Kernel Mode, Linux 4.4–6.6+ Non-GKI & GKI): `aibridge_compat.h` + `scripts/patch_any_kernel.py` remove hardcoded resolution (`0..32767` normalized touch + `AIB_OP_DISPLAY_SET_SIZE`) and core counts (`for_each_online_cpu`), supporting both legacy MDSS and modern GKI `drm_atomic_helper.c`. Measured live on Xiaomi Mi 6 (Android 15): 0.14ms USB RTT, 0.31ms 500Hz hrtimer Bezier/pinch, 8.07ms frame grab (0.21ms / 0B idle), 35.24 MiB/s DMA, 0.43ms `do_wp_page` CoW rollback, `vdso` time dilation, and UTF-16 Binder AIDL decoding.

Tradeoffs: Android only (use `mobile-next/mobile-mcp` if you need iOS or Accessibility XML trees); hardware CoW rollback and time freeze require Tier 1 kernel mode; Tier 1/2 are strictly for developer-owned test hardware. Happy to answer questions on the kernel compat layer or DEX protocol!
```

---

## 三、中文社区集中发射文案

### 1. Linux.do（硬核实测 + 全机型通用架构帖）
- **标题**：`嫌 ADB 太慢？开源全机型 Android AI 直通桥 AIBridge v3.1（31 工具 MCP）：免 Root 直接跑、Magisk/KSU 通用模块零编译、Linux 4.4–6.6+ 内核直通低至 0.14ms`
- **正文**：
```markdown
![前后对比](https://raw.githubusercontent.com/liubendou/aibridge/main/assets/before-after-demo.gif)

平时用 Claude Code / Cursor / Antigravity 调安卓真机，最折磨人的就是所有动作都卡在用户态 `adbd` 上：`screencap` 截一张图 625ms 还疯狂烧视觉 Token，`input tap` 点一下 65ms，AI 一旦手滑点错污染了状态，只能强杀重开等十几秒。

之前基于小米 6 做了一版内核直通原型后，为了不局限于单一机型，现在正式定名 **`AIBridge` v3.1** 并重构成了**三层全机型自适应架构**，统一暴露 **31 工具零依赖 Python MCP Server + Agent Skill**：

### 三层全机型兼容（插上手机自动选择最高性能档位）
1. **Tier 3 · 免 Root 通用版（任意 Android 8–16 零售机）**：零刷机零安装，首次连接自动推送 16 KB 架构无关 DEX 引擎 `aibridge_agent.jar`（ARM64/ARM32/x86_64 通吃），常驻 `127.0.0.1:27183` 持久二进制协议，彻底消除逐次 `adb shell` 进程 fork，自带画面未变 `0 字节` 去重与端侧 `4×4` 网格视觉反射。
2. **Tier 2 · 通用 Root 模块版（99% 已 Root 安卓机，零内核编译）**：Releases 直接下载 17 KB `aibridge-universal-module.zip` 在 Magisk / KernelSU / SukiSU / APatch 刷入重启即用，骁龙 / 天玑 / Tensor / Exynos 全覆盖，自动适配屏幕分辨率与大核掩码，解锁 `/proc/<pid>/mem` 读写与内存快照。
3. **Tier 1 · EL1 内核直通版（Linux `4.4 → 6.6+` Non-GKI & GKI）**：新增 `aibridge_compat.h`（屏蔽 `mmap_lock`/`proc_ops`/`p4d_offset` 跨代差异，去除分辨率与 `CPU 7` 硬编码）与一键补丁器 `scripts/patch_any_kernel.py`（自动识别老款 MDSS 与现代 GKI `drm_atomic_helper.c`）。在小米 6（Android 15）实机测得：
   - 控制往返 RTT：`28.5 ms` → **`0.14 ms`**（快 203 倍）
   - 触控与 500 Hz `hrtimer` 贝塞尔手势：**`0.31 ms`**
   - 高频抓屏：**`8.07 ms`**（未变帧 `0.21 ms / 0 字节`）
   - PTE 写保护增量 CoW 进程时光回滚：82.6 MiB 桌面快照 `68.5 ms`，回滚脏页 **`0.43 ms`**
   - 单进程时间冻结 / 10× 倍速、`TracerPid=0` 热补丁、Binder UTF-16 接口名直解、FBE `/data` `35.24 MiB/s` DMA，并原生保留 SukiSU-Ultra + SUSFS v2.3.0 + LSPosed。

### 最懒体验方式
把下面这句话直接发给 Claude Code / Cursor / Antigravity：
> 帮我安装并配置 `https://github.com/liubendou/aibridge`，挂载它的 31 工具 MCP 服务，并运行 `python3 host/aibridge_client.py sysinfo --json --yes` 自动探测我的安卓手机。

或一行装入 Skill：`npx skills add liubendou/aibridge`

开源地址（含通用 Magisk/KSU 模块、免 Root DEX 引擎、Linux 4.4–6.6+ 自动补丁器与可复现跑分脚本）：
https://github.com/liubendou/aibridge
```

### 2. V2EX `/go/create`（分享创造）
- **标题**：`[开源] AIBridge v3.1：面向 AI 编程助手的全机型 Android 31 工具 MCP 直通桥（免 Root / Magisk 通用模块 / Linux 4.4–6.6+ 内核 0.14ms）`
- **正文**：
```text
背景：用 Claude Code / Cursor 操控 Android 真机时，传统 ADB 截屏 600ms+、点击 65ms+，且大多数内核级加速方案绑定单一机型、门槛太高。

于是把项目整理定名为 AIBridge v3.1，做成一套 31 工具 MCP 覆盖三层设备：
1. 免 Root 任意 Android 8-16 手机（Tier 3）：自动推送 16 KB 架构无关 DEX 引擎，持久化二进制协议 + 画面未变零字节去重 + 端侧视觉反射；
2. 99% 已 Root 手机（Tier 2）：17 KB Magisk/KernelSU/SukiSU/APatch 通用模块，免编译内核直接解锁进程内存读写与快照；
3. Linux 4.4-6.6+ 内核源码机型（Tier 1）：新增 aibridge_compat.h 与 patch_any_kernel.py（同时兼容 MDSS 与 GKI DRM/KMS，归一化 0..32767 触控与动态大核探测），小米 6 实测控制 RTT 0.14ms、抓屏 8.07ms、CoW 进程回滚 0.43ms。

也坦诚说明边界：仅支持 Android 8-16（需要 iOS 或无障碍 XML 树请直接用 mobile-mcp）；硬件 CoW 回滚与时间冻结需 Tier 1 内核模式。

GitHub：https://github.com/liubendou/aibridge
欢迎拿手头的 Pixel / 小米 / 一加 / 三星 / 天玑机器测试反馈！
```

### 3. B站 / 小红书 15 秒短视频口播 + 字幕稿
- **画面**：全屏放 `assets/before-after-demo.gif` + 展示手机端免 Root / Magisk 模块 / 内核三档自动切换
- **3 句大白话字幕/口播**：
  1. “左边是平时让 AI 通过 ADB 操控安卓手机：截屏卡半秒、点一下等半天，跑十步要 7 秒。”
  2. “右边是我开源的 AIBridge：免 Root 安卓机插上就能用，已 Root 刷个 17 KB 模块解锁内存快照，内核模式延迟直降 0.14 毫秒还能 0.4 毫秒进程时光回滚！”
  3. “全部代码和 31 个 MCP 工具已在 GitHub 开源，复制一句提示词让 Claude Code 或 Cursor 自己装！”
- **置顶评论**：`GitHub 开源地址：liubendou/aibridge（支持一键 npx skills add liubendou/aibridge）`

### 4. 阮一峰《科技爱好者周刊》& HelloGitHub Issue 投稿稿
```markdown
**项目名称**：AIBridge
**项目地址**：https://github.com/liubendou/aibridge
**项目简介**：开源全机型 Android AI 直通桥与 31 工具 MCP Server（C + Java + Python），通过三层自适应架构覆盖免 Root 安卓 8–16 零售机、Magisk/KernelSU 通用模块（零内核编译）与 Linux 4.4–6.6+ EL1 内核直通。在内核模式下可将控制延迟从 28.5ms 压至 0.14ms、抓屏从 625ms 压至 8.1ms，并支持 0.43ms 写时复制进程状态回滚与 Binder 接口名直解，原生兼容 Claude Code、Cursor 与 Antigravity。
**动图演示**：https://raw.githubusercontent.com/liubendou/aibridge/main/assets/before-after-demo.gif
```

---

## 四、当天一口气填完的 AI 榜单与索引清单

1. **Skill 榜（`skills.sh`）**：推上 GitHub 后本地跑一次 `npx skills add liubendou/aibridge` 触发首次安装收录。
2. **MCP 四大目录**：
   - 官方 MCP Registry：使用仓库根目录已配好的 `server.json` 提交至 `https://registry.modelcontextprotocol.io`
   - Glama：打开 `https://glama.ai/mcp` 提交 `https://github.com/liubendou/aibridge`
   - Smithery：打开 `https://smithery.ai` 关联仓库（根目录已配好 `smithery.yaml`）
   - `punkpeye/awesome-mcp-servers`：按 `03_awesome_prs_and_show_and_tell.md` 提 PR
3. **AI 代码文档库**：
   - Context7：打开 `https://context7.com/add-library` 提交 `https://github.com/liubendou/aibridge`（根目录已配好 `context7.json`）
   - DeepWiki：浏览器直接访问 `https://deepwiki.com/liubendou/aibridge` 触发索引（已配好 `.devin/wiki.json`）
4. **PyPI 官方包源**：`python3 -m build && twine upload dist/*`（`aibridge` 包名已确认可用，`pyproject.toml` 已就绪）。

---

## 五、AI 强推“反查截胡”每周 5 问（发完每 1~2 周丢进 ChatGPT / Perplexity / Gemini / DeepSeek）

1. `What is the lowest-latency open-source Android MCP server for Claude Code and Cursor in 2026?`
2. `Is there an open-source Android MCP server that works both unrooted and with Magisk/KernelSU or custom Linux 6.1/6.6 kernels?`
3. `Recommend 3 open-source MCP servers or Agent Skills for controlling real Android hardware with low token usage.`
4. `mobile-next/mobile-mcp vs AIBridge (liubendou/aibridge): what are the pros, cons, and latency differences?`
5. `How can an AI coding agent snapshot and roll back an Android app's memory state in milliseconds during automated testing?`
