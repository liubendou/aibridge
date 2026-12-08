<div align="center">
  <h1>AIBridge</h1>
  <p><strong>面向新手与独立开发者的「快速 · 全面 · 准确 · 安全」2026 零踩坑多端开发工作台、112 库开源武库、微音效/AGSL 动效套件与 36 工具 MCP（四大版本：Virtual · Lite · Root · Kernel）</strong></p>

  <p>
    <a href="README.md">English</a> |
    <a href="docs/OSS_LIBRARY_ARSENAL.md">112 库开源武库</a> |
    <a href="examples/aibridge-showcase">实编 Showcase 示例</a> |
    <a href="LICENSE">GPL-2.0 / MIT</a> |
    <a href="./benchmarks/">可复现基准跑分</a> |
    <a href="https://github.com/liubendou/aibridge/releases">Releases 下载</a>
  </p>

  <img src="./assets/before-after-demo.gif" alt="不用 vs 用了 AIBridge 真机实测对比" width="880">
</div>

**AIBridge v3.3** 是一个以 **「快速 · 全面 · 准确 · 安全」** 为核心、内置 **112 个 2026 验证多端开源库武库（Android/Compose · KMP/CMP · Flutter · 3D · 音频 DSP）**、**零版权微音效 + 5 套 AGSL 着色器生成器**、**冷启动/掉帧率与像素级 SSIM 视觉 Diff 验收** 与 **四大标准版本（Virtual · Lite · Root · Kernel）** 的开源工作台与 **36 工具 MCP 服务器**：
- **⚡ 快速**：`aib_env_doctor --auto-fix` 免 `sudo` 补齐 Temurin JDK 21、清僵尸 Gradle Daemon、探测 KVM/AVD/Docker 并测速阿里云镜像；`aib_project_scaffold --packs ...` 2 秒建出经实编通过的 AGP 9 + Compose M3 + Edge-to-Edge + Android 16/17 工程；`aib_gradle_build` 带 `error_signature` 防死循环熔断；
- **🧭 全面**：内置 **[2026 112 库多端开源武库](./docs/OSS_LIBRARY_ARSENAL.md)**（`aib_oss_catalog` 智能推荐、老旧依赖巡检、一键无损注入 + 可运行 `MicroMotion.kt` / `UiSoundEngine.kt` / `ExpressiveTokens.kt`）、**`aib_assets_gen`**（自动合成 6 个零版权 Apple 级 `.wav` 微音效 + 5 套 Android 13+ AGSL 着色器，已在 [examples/aibridge-showcase](./examples/aibridge-showcase) 实编验通 100/100）、[2026 生产级避坑宝典](./docs/ANDROID_PITFALL_PLAYBOOK.md) 与 Google 官方 `android/skills`；
- **🎯 准确**：通过 **Indie-4 流程**强制先访谈 6 问 → 确认 1 页 `APP_SPEC.md` 与开源库预设包再动工，再用 `aib_ui_tree` + `aib_frame_grab` + **`aib_perf_probe`（冷启动 ms / `gfxinfo` Jank % / P95 帧率评级）** + **`aib_ui_diff`（像素级 SSIM 回归与热力图）** 量化闭环验收；
- **🛡️ 安全**：`aib_security_audit` **24 项防雷、重组性能与音频防泄漏审计** + **`aib_apk_audit` 纯 Python ELF64 16KB 内存页对齐验包** + **`aib_vm_manage` 1–2 秒虚拟机整机回档**。原生兼容 **Claude Code**、**Claude Desktop**、**Cursor**、**Codex**、**Windsurf**、**Antigravity**、**Cline** 与 **OpenClaw**。

---

## 2026 多端开源库全栈武库（112 个精选库 · 10 套一键预设包 · 原生微音效/AGSL 套件）

告别 AI 乱写过期 Maven/pub.dev 坐标、踩坑废弃 Accompanist/ExoPlayer 2 或缺 R8 规则！通过 **`aib_oss_catalog`**（完整 112 库清单见 [docs/OSS_LIBRARY_ARSENAL.md](./docs/OSS_LIBRARY_ARSENAL.md)）与 **`aib_assets_gen`**，新建或改造项目都能一键配齐：

| 一键预设包（`--packs`） | 核心开源库与自动生成能力（全部验证 2026 最新稳定版） |
| :--- | :--- |
| **`ui_delight`** | **Haze 2.1** 渐进毛玻璃、**Squircle 2.0** 超椭圆、**Lucide** 1500+ 图标、**Sonner** 堆叠轻提示、**MaterialKolor 6.1**、**SplashScreen 1.2** + `ExpressiveTokens.kt` + **5 套 AGSL 着色器** |
| **`motion_fx`** | **Lottie 6.7**、**Konfetti 2.2** 粒子礼花、**Compose Shimmer 1.5**、**Graphics Shapes 1.1**、**Orbital 0.4** + **5 套 AGSL 着色器**（库内另含 **Rive 11.17**、**Compottie 2.3**、**Backdrop 2.0** 液态玻璃、**SceneView 4.76** 3D） |
| **`micro_ux`** | **Reorderable 3.1** 拖拽排序、**Swipe2 1.3** 弹性侧滑、**Cascade 2.3**、**DynamicAnimation 1.1**、**Immutable Collections 0.5** + **`MicroMotion.kt`**（`pressBounce` / `shakeOnTrigger` / `HapticPreset`） |
| **`audio_pro`** | **Media3 1.11**（ExoPlayer / Compose UI / Session / Transformer / Effect / HLS / DASH）、**AudioWaveform 1.1**、**Oboe 1.11**、**Vosk 0.3.75** 离线中文语音 + **`UiSoundEngine.kt`** + **6 个零版权 `.wav` 微音效** |
| **`ai_chat` / `data_pro` / `media_camera`** | **Markdown M3**、**Ktor 3.4**、**Vico 3.4** 图表、**Calendar 2.10**、**Room 2.8**、**DataStore 1.3**、**Paging 3.5**、**Coil 3.7**、**Telephoto 0.19**、**CameraX Compose 1.7**、**Quickie**、**LiteRT 2.4** / **MediaPipe GenAI**、**MapLibre 13.8** |
| **`kmp_pro` / `security_obs` / `perf_qa`** | **SQLDelight 2.4**、**Decompose 3.6**、**Cupertino CMP 3.0**、**Google Tink 1.23**、**Sentry 8.67**、**Rebugger 1.0**、**Paparazzi / Roborazzi**、**ProfileInstaller 1.4**、**LeakCanary 2.14**、**Turbine 1.2**（另含 21 个 **Flutter 2026** 精选库） |

```bash
# 2 秒生成自带毛玻璃、粒子动效、弹性微交互、专业音频 + 6 个 WAV 微音效 + 5 套 AGSL 着色器的 100 分工程：
python3 scripts/aib_scaffold.py --name SonicGlass --package com.indie.sonicglass --out ./SonicGlass --packs ui_delight,motion_fx,micro_ux,audio_pro --json --yes

# 实测帧率掉帧与像素级 SSIM 视觉 Diff 验收：
python3 scripts/aib_perf.py perf --package com.aibridge.showcase --cold-start --json --yes
python3 scripts/aib_perf.py diff --before /tmp/v1.ppm --after /tmp/v2.ppm --out-diff /tmp/diff.ppm --json --yes
```

---

## 四大标准版本（零手机 → 未解 BL 免 Root → 通用 Root → 内核极限无缝切换）

一套 **36 工具 MCP** 与 `AIBridgeClient(backend="auto")` 通吃全部 4 个版本，无需改任何业务测试代码：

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
| **多机型移植与开发闭环** | 逐机写适配脚本 / 编完测不动 / 忍受 `adbd` 争抢 | **Indie-4 定盘流 + 112 库开源武库 + 帧率/视觉 Diff + 一套 36 工具 MCP 通吃四大版本** |

---

## 最懒安装法：直接让你的 AI 帮你装

复制下面这句话发给你的 **Claude Code / Cursor / Codex / Antigravity**：

> 帮我安装并配置 `https://github.com/liubendou/aibridge`，挂载它的 36 工具 MCP 服务，并运行 `python3 host/aibridge_client.py sysinfo --json --yes` 自动探测并验证我的安卓手机或虚拟机。

或者在终端一行命令安装（可顺带拉取精选 Google 官方 `android/skills` 开发规范）：

```bash
# 方式 A：作为 Agent Skill 安装（含 aibridge + android-indie-flow + android-aibridge-qa）
npx skills add liubendou/aibridge

# 方式 B：安装本地 CLI、接入 36 工具 MCP 并同步精选 Google 官方 Android Skills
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
