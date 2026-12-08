<div align="center">
  <h1>AIBridge</h1>
  <p><strong>面向新手与独立开发者的「快速 · 全面 · 准确 · 安全」2026 零踩坑 Android 全流程开源工作台与 31 工具 MCP 服务器：免 sudo JDK 21 + 僵尸 Daemon 清理 + 20 项防雷审计 + 16KB 页对齐 APK/AAB 验包 + 真机三层直通</strong></p>

  <p>
    <a href="README.md">English</a> |
    <a href="LICENSE">GPL-2.0 / MIT</a> |
    <a href="./benchmarks/">可复现基准跑分</a> |
    <a href="https://github.com/liubendou/aibridge/releases">Releases 下载</a>
  </p>

  <img src="./assets/before-after-demo.gif" alt="不用 vs 用了 AIBridge 真机实测对比" width="880">
</div>

**AIBridge v3.1** 是一个以 **「快速 · 全面 · 准确 · 安全」** 为核心、直接击穿 2026 年 Android Bench 2.0 揭示的 9 大 AI 安卓开发痛点而打造的开源工作台与 **31 工具 MCP 服务器**：
- **⚡ 快速**：`aib_env_doctor --auto-fix` 自动检测系统 JDK/`javac` 错配并免 `sudo` 安装完整 Temurin JDK 21、监控并一键清理僵尸 Gradle/Kotlin Daemon 内存雪崩、实测阿里云镜像延迟；`aib_project_scaffold` 2 秒生成实编通过 **Gradle 9.2 + AGP 9.0.1（内置 Kotlin）+ Material 3 + Edge-to-Edge + `collectAsStateWithLifecycle` + Android 16/17 大屏自适应** 工程；`aib_gradle_build` 带 `error_signature` 防死循环熔断；
- **🧭 全面**：内置 [2026 生产级 9 大痛点避坑宝典](./docs/ANDROID_PITFALL_PLAYBOOK.md)、合规延迟初始化模板 `PrivacyConsentGate.kt` 与一键同步 Google 官方 `android/skills`（`jetpack-compose-performance`、`navigation-3`、`edge-to-edge`、`testing-setup`、`anr-audit-and-fix`）；
- **🎯 准确**：通过 **Indie-4 流程**强制先访谈 6 问 → 确认 1 页 `APP_SPEC.md` 再动工，并用 `aib_gradle_build` + `aib_ui_tree` + `aib_frame_grab` + `aib_logcat_tail` 在真机闭环核验；
- **🛡️ 安全**：`aib_security_audit` **20 项上线防雷静态扫描**（覆盖密钥/keystore、明文 HTTP、导出组件、SSL/WebView、`GlobalScope`/误吞 `CancellationException`、`collectAsState` 后台泄漏、Android 16/17 锁屏方向与反射禁用、Nav2/Nav3 混用、国内隐私前置初始化红线、R8 keep 遗漏与假 Mock 单测）+ **`aib_apk_audit` 纯 Python ELF64 16KB 内存页对齐验包**，且三层真机驱动自动适配：
- **免 Root 任意零售安卓 8–16 手机（Tier 3）**：无需刷机，首次连接自动推送架构无关的 16 KB 通用引擎 `aibridge_agent.jar`；
- **已 Root 的 99% 安卓 8–16 手机（Tier 2）**：高通骁龙 / 联发科天玑 / 谷歌 Tensor / 三星 Exynos 全通吃，在 Magisk / KernelSU / SukiSU / APatch 直接刷入通用模块 `aibridge-universal-module.zip`，零内核编译解锁 `/proc/<pid>/mem` 读写与内存快照；
- **已解锁内核源码的 Linux 4.4–6.6+ 手机（Tier 1）**：通过通用补丁器 `scripts/patch_any_kernel.py`（兼容老架构 MDSS 与现代 GKI DRM/KMS，已去除分辨率与核心数硬编码）一键移植至 EL1 内核态。在小米 6（`sagit` / Android 15）实机测得控制 RTT **`0.14 ms`**（降低 99.5%）、抓屏 **`8.07 ms`**（未变帧 `0.21 ms / 0 字节`）、`0.43 ms` CoW 进程回滚、单进程时间冻结与 Binder UTF-16 接口名直解。原生兼容 **Claude Code**、**Claude Desktop**、**Cursor**、**Codex**、**Windsurf**、**Antigravity**、**Cline** 与 **OpenClaw**。

---

## 三层全机型兼容矩阵（一套 27 工具 MCP 覆盖开发闭环与多数 Android 手机）

| 兼容层级 | 适配手机范围 | 部署方式 | 核心能力 |
| :--- | :--- | :--- | :--- |
| **Tier 1：EL1 内核直通版** | 任意 Linux `4.4 → 6.6+` 可编译内核机型（Non-GKI MDSS & GKI DRM/KMS；内置小米 6 成品镜像） | 运行 `scripts/patch_any_kernel.py` 自动打补丁或直接刷入预编译内核 | **`0.14 ms`** USB RTT、**`0.31 ms`** 500 Hz `hrtimer` 贝塞尔/双指缩放、**`8.07 ms`** 抓屏（未变帧 `0.21 ms / 0 B`）、**`35.24 MiB/s`** DMA、**`0.43 ms`** PTE 写保护 CoW 回滚、单进程时间冻结/10×、Binder UTF-16 雷达 |
| **Tier 2：通用 Root 模块版** | **99% 已 Root 的 Android 8–16 手机**（ARM64/ARM32/x86_64，自动适配任意屏幕分辨率与核心数，**零内核编译**） | 在 Magisk / KernelSU / SukiSU / APatch 刷入 `aibridge-universal-module.zip` | 开机常驻 `AibUniversalAgent`（`127.0.0.1:27183`）、屏幕分辨率自适应、直调 `InputManager` 手势、端侧 RGB + `4×4` 网格视觉反射与异步秒推、`/proc/<pid>/mem` 读写与内存快照、TCP 文件直传 |
| **Tier 3：免 Root 通用版** | **任意开启 USB 调试的零售 Android 8–16 手机** | **零安装** — Host SDK 自动推送 `aibridge_agent.jar` 并建连 | 持久化二进制 TCP 协议（告别逐次 `adb shell` 进程 fork）、`InputManager` 平滑手势、自适应缩放抓屏 + `since_seq` 零字节去重、端侧视觉反射 |

---

## 15 秒前后对比（不用 vs 装上 `AIBridge`）

| 对比维度 | 不用 `AIBridge`（传统 ADB 封装） | 装上 `AIBridge` 后（Tier 1 内核直通；无内核自动降级 Tier 2/3） |
| :--- | :--- | :--- |
| **10 步“看屏→点击”闭环耗时** | `6,912 ms`（每次重跑 `screencap` + `input tap`） | **`89 ms`**（**快 77.6 倍**；端侧视觉反射 `< 0.05 ms`） |
| **静态等待界面轮询成本** | 每次 `625.4 ms` + 传图消耗约 1,200 视觉 Token | **画面未变时 `0.21 ms` / `0 字节` / `0 Token`** + 命中异步秒推 |
| **AI 点错导致状态污染恢复** | 强行杀进程重启并重走多步流程（`8–15 秒`） | **`0.43 ms` PTE 写保护 CoW 回滚**（Tier 2 支持 `/proc/mem` 快照） |
| **多机型移植与开发闭环** | 逐机写适配脚本 / 编完测不动 / 忍受 `adbd` 争抢 | **Indie-4 定盘流 + 一套 27 工具 MCP 通吃构建、免 Root、Root 模块与内核** |

---

## 最懒安装法：直接让你的 AI 帮你装

复制下面这句话发给你的 **Claude Code / Cursor / Codex / Antigravity**：

> 帮我安装并配置 `https://github.com/liubendou/aibridge`，挂载它的 27 工具 MCP 服务，并运行 `python3 host/aibridge_client.py sysinfo --json --yes` 自动探测并验证我的安卓手机。

或者在终端一行命令安装（可顺带拉取精选 Google 官方 `android/skills` 开发规范）：

```bash
# 方式 A：作为 Agent Skill 安装（含 aibridge + android-indie-flow + android-aibridge-qa）
npx skills add liubendou/aibridge

# 方式 B：安装本地 CLI、接入 27 工具 MCP 并同步精选 Google 官方 Android Skills
pip install -e . && claude mcp add aibridge -- python3 $(pwd)/host/aibridge_mcp.py
python3 scripts/sync_official_android_skills.py --json --yes
```

---

## 为什么选 `AIBridge`？（与主流方案指名对比）

> 可复现跑分脚本位于 [`benchmarks/`](./benchmarks/)，插上任意安卓手机执行 `python3 benchmarks/run_vs_adb_benchmark.py --json --yes`。

| 维度 | `AIBridge`（三层自适应） | `mobile-next/mobile-mcp` | `firerpa/lamda` / `uiautomator2` | 原生 `adb` |
| :--- | :---: | :---: | :---: | :---: |
| **未解锁免 Root 零售安卓机** | **支持（Tier 3 自动部署 DEX，Android 8–16）** | **支持（Android + iOS）** | **支持（Android）** | **支持** |
| **Magisk/KSU 通用模块（零编译）** | **支持（Tier 2 全架构/全分辨率）** | 仅用户态 ADB | 用户态 RPC | 仅 `su` |
| **Linux 4.4–6.6+ 内核直通** | **支持（一键自动补丁器 + 归一化触控）** | 不支持 | 不支持 | 不支持 |
| **控制往返 RTT** | **0.14 ms**（Tier 1）/ 常驻二进制 TCP（Tier 2–3） | ~30–45 ms | ~8–15 ms | 28.5 ms |
| **点击与手势注入** | **0.31 ms** + **500 Hz 贝塞尔/双指缩放** | ~65–90 ms | ~15–25 ms | 65.8 ms |
| **画面采集延迟** | **8.07 ms**（未变帧 `0.21 ms / 0 B`） | ~150–600 ms | ~40–120 ms | 625.4 ms |
| **进程快照与状态回滚** | **支持（Tier 1 CoW 0.43 ms / Tier 2 `/proc/mem`）** | 不支持 | 不支持 | 不支持 |
| **单进程时间冻结 / 10× 倍速** | **支持（Tier 1 `vdso` + `posix-timers`）** | 不支持 | 不支持 | 不支持 |
| **iOS 兼容** | 仅 Android 8–16 | **支持（Android + iOS）** | 仅 Android | 仅 Android |

**坦诚选型建议**：
- 如果你的核心诉求是 **iOS + Android 跨平台无障碍树操作**，选 **`mobile-next/mobile-mcp`**；
- 如果你已有一套基于 Wi-Fi 群控的 **`uiautomator2` / `firerpa/lamda`** 脚本体系，可继续沿用；
- 如果你希望用**同一套 27 工具 MCP + Indie-4 先定盘再动工流程**做到：**先访谈确认 1 页 `APP_SPEC.md` 与开源栈、内置 Gradle/装包/日志/控件树、插上任意免 Root 安卓机马上能跑（Tier 3）、给已 Root 手机刷一个 17 KB 通用模块即可读写进程内存与快照（Tier 2）、需要极限性能时通过自动补丁器平滑升级到 `0.14 ms` 内核直通与 CoW 时光回滚（Tier 1）**，选 **`AIBridge`**。
