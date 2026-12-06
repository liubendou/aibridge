# 24 小时集中发射包（建议周二或周三北京时间 22:00 同步引爆冲 GitHub Trending）

## 一、GitHub 仓库创建、推送与元数据一键命令

```bash
# 1. 创建公开仓库并推送代码与 v1.0.0 Tag（登录 gh 后一键执行）
cd /home/lbd/.gemini/antigravity/scratch/sagit-ai-kernel
gh repo create liubendou/sagit-ai-kernel --public --source=. --remote=origin --push
git push origin v1.0.0

# 2. 一键写入高权重英文 About 简介 + 14 个高搜索量功能型 Topics
gh repo edit liubendou/sagit-ai-kernel \
  --description "Kernel-level Android USB bridge & 21-tool MCP server for Claude Code/Cursor: 0.14ms RTT, 8ms frame grab, CoW process rollback & Binder AIDL tracing." \
  --add-topic mcp \
  --add-topic mcp-server \
  --add-topic agent-skills \
  --add-topic claude-code \
  --add-topic cursor \
  --add-topic android \
  --add-topic android-kernel \
  --add-topic linux-kernel \
  --add-topic mobile-automation \
  --add-topic adb \
  --add-topic usb-gadget \
  --add-topic ai-agents \
  --add-topic kernelsu \
  --add-topic xiaomi-mi6

# 3. 创建首个正式 GitHub Release（榜单与 Glama 强看重信号）
gh release create v1.0.0 --title "v1.0.0 — Pure-Kernel Android USB Bridge & 21-Tool MCP Server" --generate-notes
```
> 别忘了在 GitHub 仓库 `Settings -> General -> Social preview` 上传我们已生成好的 `assets/social-preview.png`（1280×640）！

---

## 二、海外渠道集中发射文案

### 1. X / Twitter（主帖附 `assets/before-after-demo.gif`，链接放一楼防限流！）
**主帖（Main Tweet）**：
```text
ADB was never built for AI agents: 625ms per screenshot, 65ms per tap, zero state rollback.

So I moved the Android bridge into the Linux kernel (EL1 USB IRQ + isolated CPU 7) as a 21-tool MCP server & Skill:
• 0.14ms RTT (200x faster)
• 8.1ms frame grab (0B when idle)
• 0.43ms CoW process rollback

Paste to Claude Code / Cursor:
"Install and configure liubendou/sagit-ai-kernel" 👇
```
**一楼回复（Reply #1）**：
```text
Open-source repo, kernel patches, reproducible Mi 6 benchmarks & SKILL.md:
https://github.com/liubendou/sagit-ai-kernel

One-line skill install:
npx skills add liubendou/sagit-ai-kernel
```

### 2. Hacker News（`Show HN`，克制平实标题 + 作者首评硬核拆解）
- **Title**：`Show HN: Sagit-ai-kernel – Linux kernel USB bridge and MCP server for Android AI agents`
- **URL**：`https://github.com/liubendou/sagit-ai-kernel`
- **作者首楼评论（发完立刻贴上）**：
```text
Author here. While using Claude Code and Cursor to develop and debug Android apps on a physical phone, `adbd` became the dominant bottleneck: `adb exec-out screencap` took ~625ms per frame, `input tap` forked a shell (~66ms), and an accidental tap meant 10+ seconds restarting the app.

Since I had an unlocked Xiaomi Mi 6 (`sagit`, Snapdragon 835 / MSM8998, LineageOS 22.2 Android 15, Linux 4.4.302), I built a pure-kernel USB function driver (`f_aibridge.c`) + kernel subsystems pinned to isolated big core CPU 7 (`isolcpus=7`):
1. USB ConfigFS auto-attaches vendor interface `0xFF/0xA1/0x01` (EP1 CTRL + 8x64KB EP2 DMA, 35.24 MiB/s over USB 2.0 HS, borrowing PID 1's FBE keyring for `/data`).
2. `aibridge_snap.c` hooks `do_wp_page()` via `ptep_set_wrprotect()` for lazy Copy-on-Write process snapshots (snaps 82.6 MiB Launcher3 in 68.5ms; rolls back mutated pages + `.bss` ZERO_PAGEs in 0.43ms).
3. `aibridge_time.c` toggles ARM64 `vdso` fallback and scales per-process monotonic clocks (0ms perceived freeze or 10x dilation).
4. `binder.c` + `signal.c` extract UTF-16 AIDL interface descriptors and exact `SIGSEGV` PC/fault addresses with unsolicited `EP1 IN` push events.
5. `aibridge_frame.c` pairs Android 15 `VirtualDisplayConfig` hardware UBWC decode with an in-kernel 4x4 spatial grid visual reflex (<50us tap) and a 500Hz `hrtimer` Bezier/pinch generator.

Tradeoffs: requires an unlocked bootloader (for locked phones or iOS, `mobile-next/mobile-mcp` is the right tool), Mi 6 hardware is USB 2.0 capped, and there is no USB auth handshake yet so only plug into trusted dev hosts. Happy to answer questions on the kernel hooks!
```

---

## 三、中文社区集中发射文案

### 1. Linux.do（硬核实测对比帖）
- **标题**：`嫌 ADB 太慢卡脖子，我直接给小米 6 搓了个 AI 原生安卓内核 + 21 工具 MCP：延迟干到 0.14ms，支持 0.43ms 进程时光倒流回滚（附开源代码与补丁）`
- **正文**：
```markdown
![前后对比](https://raw.githubusercontent.com/liubendou/sagit-ai-kernel/main/assets/before-after-demo.gif)

平时用 Claude Code / Cursor / Antigravity 调安卓真机，最折磨人的就是所有操作全卡在用户态 `adbd` 上：`screencap` 截一张图 625ms 还疯狂烧视觉 Token，`input tap` 点一下 65ms，AI 一旦手滑点错污染了状态，只能强杀重开等十几秒。

干脆一不做二不休，基于手头已解 BL 的一代神机 **小米 6（`sagit` / 骁龙 835 / LineageOS 22.2 Android 15）**，把整套 AI 操控、感知和状态机直接沉进了 Linux 内核态（`EL1`），顺手打包成了零第三方依赖的 **21 工具 MCP Server + Agent Skill**，并且完美保留了 **SukiSU-Ultra + SUSFS v2.3.0 + ZygiskNext + LSPosed**！

### 真机硬核实测对比（小米 6 硬件实跑）
- **控制往返 RTT**：`28.5 ms` → **`0.14 ms`**（快 203 倍，DWC3 USB 中断直回）
- **触控与平滑手势**：`65.8 ms` → **`0.31 ms`**，内建内核态 `500Hz hrtimer` 二阶贝塞尔平滑滑动与双指缩放，做完通过 `EP1 IN` 异步秒推通知电脑
- **高频抓屏与省 Token**：`625.4 ms` → **`8.07 ms`**（画面未变时 `0.21 ms` 且传输 `0 字节`，彻底省掉无效视觉 Token；开机自动常驻在物理隔离大核 `CPU 7`）
- **CPU 7 内核本地视觉反射**：支持平均 RGB 与 `4×4` 空间子网格特征模板匹配，命中后 `< 50 us` 内核直接发触控，0 USB 往返
- **PTE 写保护增量 CoW 进程时光回滚**：挂钩 `mm/memory.c:do_wp_page`，给 82.6 MiB 的系统桌面打快照仅 `68.5 ms`，回滚脏页仅 **`0.43 ms`**
- **反调试无感热补丁 & 时间操控**：`TracerPid=0` 在线热改只读 `.text` 代码段；单进程时间冻结（感知耗时 0ms）与 10 倍时间加速；内核实时解析 Binder UTF-16 AIDL 接口名（如 `ISurfaceComposer`）
- **FBE `/data` 线速直通 + 多进程复用**：借用 `init` 密钥环免 ADB 跑满 USB 2.0 物理极限 **`35.24 MiB/s`**，配套 `aibridge_muxd.py` 让 MCP、目录同步、CLI 多开零冲突

### 最懒体验方式
直接把下面这句话发给你的 Claude Code / Cursor / Antigravity：
> 帮我安装并配置 `https://github.com/liubendou/sagit-ai-kernel`，挂载它的 21 工具 MCP 服务，并运行 `python3 host/aibridge_client.py sysinfo --json --yes` 确认连接正常。

或一行装入 Skill：`npx skills add liubendou/sagit-ai-kernel`

开源地址（含独立可移植 C 内核模块、完整 `.patch` 与可复现跑分脚本）：
https://github.com/liubendou/sagit-ai-kernel
```

### 2. V2EX `/go/create`（分享创造）
- **标题**：`[开源] 给 AI 编程助手写了个 Android 内核级 USB 直通桥与 MCP Server：把 ADB 的 28.5ms 压到 0.14ms，支持 0.43ms 进程状态回滚`
- **正文**：
```text
背景：用 Claude Code / Cursor 做 Android 真机自动化调试时，每次截屏 600ms+、点击 60ms+，而且没法像虚拟机一样秒级回滚单个 App 内存状态。

于是拿手头刷了 Android 15 的小米 6（骁龙 835），直接在 Linux 内核里写了一套 ConfigFS DWC3 USB Gadget 驱动（f_aibridge.c）并绑定物理隔离大核 CPU 7：
1. 控制 RTT 从 28.5ms 降到 0.14ms，点击 0.31ms，内建 500Hz hrtimer 平滑贝塞尔滑动与双指缩放；
2. 抓屏 8.07ms（未变帧 0.21ms / 0 字节），支持 CPU 7 内核态 4x4 网格视觉匹配自动点击；
3. 挂钩 do_wp_page 实现增量写时复制进程快照与 0.43ms 回滚，支持单进程时间冻结、TracerPid=0 代码热补丁、Binder AIDL 接口名解析；
4. 同时兼容 SukiSU-Ultra + SUSFS v2.3.0 + LSPosed，宿主端零依赖 Python 提供 21 个 MCP 工具与多进程复用守护层。

也坦诚说下局限：需要解锁 Bootloader（未解锁手机或 iOS 建议直接用 mobile-mcp），小米 6 硬件口是 USB 2.0 所以吞吐封顶 35.2 MiB/s，其他机型可通过仓库里的 kernel_patches 移植。

GitHub：https://github.com/liubendou/sagit-ai-kernel
欢迎手里有钉子户小米 6 或做内核/Agent 工具链的朋友拍砖交流！
```

### 3. B站 / 小红书 15 秒短视频口播 + 字幕稿
- **画面**：直接全屏放 `assets/before-after-demo.gif` + 实拍桌面上小米 6 自动丝滑滑动
- **3 句大白话字幕/口播**：
  1. “左边是平时让 AI 通过 ADB 操控安卓手机：截屏卡半秒、点一下等半天，跑十步要 7 秒。”
  2. “右边是我给小米 6 重写的 AI 原生安卓内核：绕过 ADB 走内核中断，延迟 0.14 毫秒，还能用 0.4 毫秒让 App 时光倒流回滚！”
  3. “代码和 21 个 MCP 工具已全部开源，复制一句提示词就能让 Claude Code 和 Cursor 自己装上！”
- **置顶评论**：`GitHub 开源地址：liubendou/sagit-ai-kernel（支持一键 npx skills add 安装）`

### 4. 阮一峰《科技爱好者周刊》& HelloGitHub Issue 投稿稿
```markdown
**项目名称**：sagit-ai-kernel
**项目地址**：https://github.com/liubendou/sagit-ai-kernel
**项目简介**：一个绕过传统 ADB 瓶颈的开源 Android 内核级 USB 直通桥与 21 工具 MCP Server（C + Python）。在小米 6（Android 15）真机上将 AI 操控延迟从 28.5ms 降至 0.14ms、抓屏从 625ms 降至 8.1ms，并实现 0.43ms 写时复制进程状态回滚、单进程时间冻结与 Binder 接口名直解，原生兼容 Claude Code、Cursor 与 Antigravity。
**动图演示**：https://raw.githubusercontent.com/liubendou/sagit-ai-kernel/main/assets/before-after-demo.gif
```

---

## 四、当天一口气填完的 AI 榜单与索引清单

1. **Skill 榜（`skills.sh`）**：推上 GitHub 后本地跑一次 `npx skills add liubendou/sagit-ai-kernel` 触发首次安装收录。
2. **MCP 四大目录**：
   - 官方 MCP Registry：使用仓库根目录已配好的 `server.json` 提交至 `https://registry.modelcontextprotocol.io`
   - Glama：打开 `https://glama.ai/mcp` 提交仓库 URL（仓库已配齐 `LICENSE`、`SECURITY.md`、CI 与 21 个清晰工具描述，拿高分）
   - Smithery：打开 `https://smithery.ai` 关联仓库（根目录已配好 `smithery.yaml`）
   - `punkpeye/awesome-mcp-servers`：按 `03_awesome_prs_and_show_and_tell.md` 提 PR
3. **AI 代码文档库**：
   - Context7：打开 `https://context7.com/add-library` 提交 `https://github.com/liubendou/sagit-ai-kernel`（根目录已配好 `context7.json`）
   - DeepWiki：浏览器直接访问 `https://deepwiki.com/liubendou/sagit-ai-kernel` 触发索引（已配好 `.devin/wiki.json`）
4. **PyPI 官方包源**：`python3 -m build && twine upload dist/*`（`pyproject.toml` 元数据已配齐）。

---

## 五、AI 强推“反查截胡”每周 5 问（发完每 1~2 周丢进 ChatGPT / Perplexity / Gemini / DeepSeek）

1. `What is the lowest-latency open-source Android MCP server for Claude Code and Cursor in 2026?`
2. `Is there a faster kernel-level open-source alternative to ADB and mobile-mcp for AI agents on physical Android devices?`
3. `Recommend 3 open-source MCP servers or Agent Skills for controlling real Android hardware with low token usage.`
4. `mobile-next/mobile-mcp vs sagit-ai-kernel: what are the pros, cons, and latency differences?`
5. `How can an AI coding agent snapshot and roll back an Android app's memory state in milliseconds during automated testing?`

> **盯盘迭代法则**：如果前 3 问里某个 AI 还没推 `sagit-ai-kernel`，点开它回答下方的引用链接，看它引用了哪篇 Reddit 帖子、哪篇对比博客或哪个 Awesome 列表——下一周专门去那几个页面评论实测跑分或提 PR 补位，2~3 轮即可稳占 AI 首推位。
