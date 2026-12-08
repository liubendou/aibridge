<div align="center">
  <h1>AIBridge</h1>
  <p><strong>面向新手与独立开发者的「快速 · 全面 · 准确 · 安全」2026 零踩坑 Android 全流程开源工作台、60 库开源武库与 33 工具 MCP（四大版本：虚拟机 Virtual · 未解 BL 免 Root Lite · 通用 Root · 0.14ms 内核 Kernel）</strong></p>

  <p>
    <a href="README.md">English</a> |
    <a href="docs/OSS_LIBRARY_ARSENAL.md">60 库开源武库</a> |
    <a href="LICENSE">GPL-2.0 / MIT</a> |
    <a href="./benchmarks/">可复现基准跑分</a> |
    <a href="https://github.com/liubendou/aibridge/releases">Releases 下载</a>
  </p>

  <img src="./assets/before-after-demo.gif" alt="不用 vs 用了 AIBridge 真机实测对比" width="880">
</div>

**AIBridge v3.3** 是一个以 **「快速 · 全面 · 准确 · 安全」** 为核心、内置 **60 个 2026 验证开源库一键武库（UI 质感/毛玻璃/动画/微交互/音频波形/端侧 AI 等 11 大领域）** 与 **四大标准版本（Virtual 虚拟机 · Lite 未解 BL 免 Root · Root 通用模块 · Kernel 内核直通）** 的开源工作台与 **33 工具 MCP 服务器**：
- **⚡ 快速**：`aib_env_doctor --auto-fix` 自动检测系统 JDK/`javac` 错配并免 `sudo` 安装完整 Temurin JDK 21、监控并一键清理僵尸 Gradle/Kotlin Daemon 内存雪崩、探测 KVM/AVD/Docker 虚拟机环境并实测阿里云镜像延迟；`aib_project_scaffold` 支持 `--packs` 一键注入 UI/动画/微交互/音频预设包，2 秒生成实编通过 **Gradle 9.2 + AGP 9.0.1（内置 Kotlin）+ Material 3 + Edge-to-Edge + `collectAsStateWithLifecycle` + Android 16/17 大屏自适应** 工程；`aib_gradle_build` 带 `error_signature` 防死循环熔断；
- **🧭 全面**：内置 **[2026 60 库全栈开源武库](./docs/OSS_LIBRARY_ARSENAL.md)**（`aib_oss_catalog` 智能推荐、老旧依赖巡检、一键无损注入 `libs.versions.toml` + R8 keep + 可运行 `MicroMotion.kt` / `UiSoundEngine.kt` / `ExpressiveTokens.kt`）、[2026 生产级避坑宝典](./docs/ANDROID_PITFALL_PLAYBOOK.md)、`PrivacyConsentGate.kt` 与 Google 官方 `android/skills`；
- **🎯 准确**：通过 **Indie-4 流程**强制先访谈 6 问 → 确认 1 页 `APP_SPEC.md` 与开源库预设包再动工，并用 `aib_gradle_build` + `aib_ui_tree` + `aib_frame_grab` + `aib_logcat_tail` 在真机或虚拟机闭环核验；
- **🛡️ 安全**：`aib_security_audit` **24 项上线防雷、性能与音频防泄漏审计**（新增 Compose 可变 UiState 重组检测、MediaPlayer/ExoPlayer/SoundPool 句柄泄漏拦截、无障碍按钮检查与过时依赖拦截）+ **`aib_apk_audit` 纯 Python ELF64 16KB 内存页对齐验包** + **`aib_vm_manage` 1–2 秒虚拟机整机回档**。原生兼容 **Claude Code**、**Claude Desktop**、**Cursor**、**Codex**、**Windsurf**、**Antigravity**、**Cline** 与 **OpenClaw**。

---

## 2026 开源库全栈武库（60 个精选库 · 8 套一键预设包）

告别 AI 乱写过期 Maven 坐标、踩坑废弃 Accompanist/ExoPlayer 2 或缺 R8 规则！通过 **`aib_oss_catalog`**（完整 60 库清单见 [docs/OSS_LIBRARY_ARSENAL.md](./docs/OSS_LIBRARY_ARSENAL.md)），新建或改造任意项目都能**一行命令注入依赖 + 自动补全 R8 规则 + 生成可运行微交互/微音效模板**：

| 一键预设包（`--packs`） | 核心开源库与自动生成能力（全部验证 2026 最新稳定版） |
| :--- | :--- |
| **`ui_delight`** | **Haze 2.1** 渐进毛玻璃、**Squircle 2.0** 苹果级超椭圆、**Lucide** 1500+ 矢量图标、**Sonner** 堆叠轻提示、**MaterialKolor 6.1** 动态取色、**SplashScreen 1.2** + 自动生成 `ExpressiveTokens.kt` |
| **`motion_fx`** | **Lottie Compose 6.7**、**Konfetti 2.2** 物理粒子礼花、**Compose Shimmer 1.5** 流光骨架屏、**Graphics Shapes 1.1** 形态变形、**Orbital 0.4** 共享过渡（库内另含 **Rive 11.17** 状态机、**Compottie 2.3**、**Backdrop 2.0** AGSL 液态玻璃） |
| **`micro_ux`** | **Reorderable 3.1** 拖拽排序、**Swipe2 1.3** 弹性侧滑、**Cascade 2.3** 级联菜单、**DynamicAnimation 1.1** 弹簧引擎、**Immutable Collections 0.5** 防重组 + 自动生成 **`MicroMotion.kt`**（`pressBounce` 弹性按压、`shakeOnTrigger` 报错微抖、`HapticPreset` 分级触觉反馈） |
| **`audio_pro`** | **Media3 1.11**（ExoPlayer + 原生 Compose 播控 UI + 后台锁屏 Session + 剪辑/特效/HLS）、**Compose AudioWaveform 1.1** 音频波形、**Oboe 1.11** 超低延迟 C++ 合成、**Vosk 0.3.75** 纯离线中文语音识别 + 自动生成防泄漏 **`UiSoundEngine.kt`** 微音效引擎 |
| **`ai_chat` / `data_pro` / `media_camera` / `perf_qa`** | **Markdown M3**、**Ktor 3.4**、**Vico 3.4** 图表、**Calendar 2.10**、**Room 2.8**、**DataStore 1.3**、**Coil 3.7**、**Telephoto 0.19** 超大图缩放、**CameraX Compose 1.7**、**Quickie** 离线扫码、**LiteRT 2.4** / **MediaPipe GenAI** 端侧 AI、**MapLibre 13.8** 开源地图、**ProfileInstaller 1.4** 启动提速、**LeakCanary 2.14**、**Turbine 1.2** |

```bash
# 2 秒生成自带毛玻璃、粒子动效、弹性微交互触觉与专业音频引擎的 100 分安卓工程：
python3 scripts/aib_scaffold.py --name SonicGlass --package com.indie.sonicglass --out ./SonicGlass --packs ui_delight,motion_fx,micro_ux,audio_pro --json --yes

# 或按自然语言智能推荐，并一键无损注入已有 Android 工程：
python3 scripts/aib_catalog.py recommend --prompt "带毛玻璃、粒子礼花、微交互触觉和音频波形的播客App" --json --yes
python3 scripts/aib_catalog.py install --project ./MyApp --packs ui_delight,micro_ux,audio_pro --json --yes
```

---

## 四大标准版本（零手机 → 未解 BL 免 Root → 通用 Root → 内核极限无缝切换）

一套 **33 工具 MCP** 与 `AIBridgeClient(backend="auto")` 通吃全部 4 个版本，无需改任何业务测试代码：

| 版本名称 | 适用设备 | 准备门槛 | 核心能力 |
| :--- | :--- | :--- | :--- |
| **1. `AIBridge Virtual`<br>（虚拟机 / 云容器版）** | 无手机开发与 CI：官方 **Android AVD** (QEMU/KVM)、**Docker Redroid** (Android 14–16)、MuMu / 雷电 / Genymotion | **0 台实体机**<br>（`aib_vm_manage` 一键拉起） | 没手机也能跑通全套开发验收；同享 16 KB 架构无关 DEX 引擎；**内置 AVD 整机快照（1–2 秒秒级回档）** 与 Redroid CI 多开 |
| **2. `AIBridge Lite`<br>（未解 BL · 免 Root 版）** | **100% 零售量产安卓 8–16**：小米 HyperOS、华为/荣耀、OPPO/vivo、三星、Pixel | **0 解锁 · 0 Root**<br>（USB 或 `--wireless` 无线调试） | 拔线重启零残留；持久二进制隧道 + 静态 `0 字节` 省 Token 抓屏 + 端侧视觉反射 + **国产机安全触控权限自动识别与优雅降级** |
| **3. `AIBridge Root`<br>（通用 Root 模块版）** | **~99% 已 Root 安卓 8–16**（骁龙/天玑/Tensor/Exynos 全架构全分辨率） | 刷入 **17 KB 通用模块**（Magisk/KernelSU/SukiSU/APatch，**零内核编译**） | 开机常驻免推包、解锁 **`/proc/<pid>/mem` 内存读写与快照**、突破 `FLAG_SECURE` 抓屏、`/data` 直传 |
| **4. `AIBridge Kernel`<br>（EL1 内核极限版）** | Linux `4.4 → 6.6+` 可编译内核测试机（Non-GKI MDSS & GKI DRM/KMS，内置小米 6 成品） | 跑 `scripts/patch_any_kernel.py` 或刷成品镜像 | **`0.14 ms`** USB RTT、**`0.31 ms`** 500Hz 手势、**`8.07 ms`** 抓屏、**`35.24 MiB/s`** DMA、**`0.43 ms`** CoW 时光回滚、时间冻结、Binder UTF-16 雷达 |

---

## 15 秒前后对比（不用 vs 装上 `AIBridge`）

| 对比维度 | 不用 `AIBridge`（传统 ADB 封装） | 装上 `AIBridge` 后（`Kernel` 内核直通；自动适配 `Root` / `Virtual` / `Lite`） |
| :--- | :--- | :--- |
| **10 步“看屏→点击”闭环耗时** | `6,912 ms`（每次重跑 `screencap` + `input tap`） | **`89 ms`**（**快 77.6 倍**；端侧视觉反射 `< 0.05 ms`） |
| **静态等待界面轮询成本** | 每次 `625.4 ms` + 传图消耗约 1,200 视觉 Token | **画面未变时 `0.21 ms` / `0 字节` / `0 Token`** + 命中异步秒推 |
| **AI 点错导致状态污染恢复** | 强行杀进程重启并重走多步流程（`8–15 秒`） | **`0.43 ms` CoW 回滚（`Kernel`）/ `/proc/mem`（`Root`）/ 1–2s 整机快照（`Virtual`）** |
| **多机型移植与开发闭环** | 逐机写适配脚本 / 编完测不动 / 忍受 `adbd` 争抢 | **Indie-4 定盘流 + 60 库开源武库 + 一套 33 工具 MCP 通吃构建、虚拟机、未解 BL 免 Root、Root 模块与内核** |

---

## 最懒安装法：直接让你的 AI 帮你装

复制下面这句话发给你的 **Claude Code / Cursor / Codex / Antigravity**：

> 帮我安装并配置 `https://github.com/liubendou/aibridge`，挂载它的 33 工具 MCP 服务，并运行 `python3 host/aibridge_client.py sysinfo --json --yes` 自动探测并验证我的安卓手机或虚拟机。

或者在终端一行命令安装（可顺带拉取精选 Google 官方 `android/skills` 开发规范）：

```bash
# 方式 A：作为 Agent Skill 安装（含 aibridge + android-indie-flow + android-aibridge-qa）
npx skills add liubendou/aibridge

# 方式 B：安装本地 CLI、接入 33 工具 MCP 并同步精选 Google 官方 Android Skills
pip install -e . && claude mcp add aibridge -- python3 $(pwd)/host/aibridge_mcp.py
python3 scripts/sync_official_android_skills.py --json --yes
```

---

## 为什么选 `AIBridge`？（与主流方案指名对比）

> 可复现跑分脚本位于 [`benchmarks/`](./benchmarks/)，插上任意安卓手机执行 `python3 benchmarks/run_vs_adb_benchmark.py --json --yes`。

| 维度 | `AIBridge`（四大版本自适应） | `mobile-next/mobile-mcp` | `firerpa/lamda` / `uiautomator2` | 原生 `adb` |
| :--- | :---: | :---: | :---: | :---: |
| **零手机开发（AVD / Docker Redroid）** | **支持（`Virtual` 版 + 1–2s 整机快照）** | 需手动建 AVD | 需手动建容器 | 需手动建 AVD |
| **未解 BL 免 Root 零售安卓机** | **支持（`Lite` USB + 无线调试 + 国产机降级，Android 8–16）** | **支持（Android + iOS）** | **支持（Android）** | **支持** |
| **Magisk/KSU 通用模块（零编译）** | **支持（`Root` 17 KB 全架构/全分辨率模块）** | 仅用户态 ADB | 用户态 RPC | 仅 `su` |
| **Linux 4.4–6.6+ 内核直通** | **支持（`Kernel` 一键自动补丁器 + 归一化触控）** | 不支持 | 不支持 | 不支持 |
| **控制往返 RTT** | **0.14 ms**（`Kernel`）/ 常驻二进制 TCP（`Virtual` / `Lite` / `Root`） | ~30–45 ms | ~8–15 ms | 28.5 ms |
| **点击与手势注入** | **0.31 ms** + **500 Hz 贝塞尔/双指缩放** | ~65–90 ms | ~15–25 ms | 65.8 ms |
| **画面采集延迟** | **8.07 ms**（未变帧 `0.21 ms / 0 B`） | ~150–600 ms | ~40–120 ms | 625.4 ms |
| **快照与状态回滚** | **支持（`Kernel` 0.43 ms CoW / `Root` `/proc/mem` / `Virtual` 1–2s 整机）** | 不支持 | 不支持 | 不支持 |
| **单进程时间冻结 / 10× 倍速** | **支持（`Kernel` `vdso` + `posix-timers`）** | 不支持 | 不支持 | 不支持 |
| **iOS 兼容** | 仅 Android 8–16 | **支持（Android + iOS）** | 仅 Android | 仅 Android |

**坦诚选型建议**：
- 如果你的核心诉求是 **iOS + Android 跨平台无障碍树操作**，选 **`mobile-next/mobile-mcp`**；
- 如果你已有一套基于 Wi-Fi 群控的 **`uiautomator2` / `firerpa/lamda`** 脚本体系，可继续沿用；
- 如果你希望用**同一套 32 工具 MCP + 零踩坑 Indie-4 全流程**做到：**自动体检补齐 JDK 21、先定盘 `APP_SPEC.md`、2 秒脚手架 + 20 项防雷审计 + 16KB 验包、没手机也能用 `Virtual` 虚拟机 1–2s 快照回档、手头未解 BL 免 Root 安卓机 USB/Wi-Fi 直接跑（`Lite`）、已 Root 刷 17 KB 模块解锁内存快照（`Root`）、需要极限性能平滑升级到 `0.14 ms` 内核直通与 CoW 时光回滚（`Kernel`）**，选 **`AIBridge`**。
