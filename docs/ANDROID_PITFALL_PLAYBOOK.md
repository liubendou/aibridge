# Android Zero-Pitfall Playbook（2026 生产级 9 大痛点全链路避坑与自动拦截指南）

结合 2026 年底行业实测（含 Google **Android Bench 2.0** 长程评测揭示的最后 15% 翻车规律）与 Android 15 / 16 / 17 新规、Google Play 16KB 页对齐与国内隐私合规红线，这份宝典把每一条高频坑都绑定到了 `AIBridge v3.2`（32 工具 MCP · 四大版本）的**自动化代码门禁**上。

---

## 一、构建、版本生态与 Daemon 内存雪崩（快速）

| # | 2026 真实痛点 | AIBridge v3.2 自动化拦截与解法 |
| :--- | :--- | :--- |
| 1 | 系统装了 JRE 缺 `javac` 或 JDK 25 撞崩 Gradle 8 | `aib_env_doctor(auto_fix=True)` 检测 `bin/javac` 错配并免 `sudo` 自动装齐 Temurin JDK 21 至 `~/.aibridge/jdks/jdk-21` |
| 2 | AGP 9.0+ 内置 Kotlin 却仍套用 `org.jetbrains.kotlin.android` 或旧 `kotlin-kapt` | `aib_project_scaffold` 锁死 AGP 9.0.1 + Gradle 9.2.0 内置 Kotlin 模板；`aib_security_audit` 自动拦截 `PITFALL-12-AGP9-KOTLIN` 与 `UI-16-AGP9-KAPT` |
| 3 | AI 编译循环导致 **Gradle / Kotlin Daemon Pile-up** 吃爆几十 GB 内存 | `aib_env_doctor(clean_daemons=True)` 监控并一键回收僵尸守护进程；`aib_gradle_build` 每次回报守护进程数与 RAM 占用；脚手架默认写死 `-Xmx2048m -XX:MaxMetaspaceSize=512m` |
| 4 | 长编译报错栈引发 AI 改 A 错 B 烧干 Token 死循环 | `aib_gradle_build` 自动输出精简报错与 `error_signature`（连续两次相同签名立即停手换思路，严禁硬试） |
| 5 | 海外 Maven 限速导致 `kotlin-compiler-embeddable` 卡死超时 | `aib_env_doctor` 实测对比 `maven.aliyun.com` 与 Maven Central 延迟，`aib_project_scaffold(china_mirror=True)` 一键写入阿里云镜像 |

---

## 二、Jetpack Compose、Navigation 3 与 Android 16 / 17 适配（全面）

| # | 2026 真实痛点 | AIBridge v3.2 自动化拦截与解法 |
| :--- | :--- | :--- |
| 6 | Android 15–17 强制 **Edge-to-Edge** 导致顶部状态栏与底部小白条遮挡按钮 | 脚手架默认 `enableEdgeToEdge()` + Material 3 `Scaffold` Insets；`PITFALL-10-EDGE-TO-EDGE` 自动拦截遗漏；挂载官方 `edge-to-edge` Skill |
| 7 | Android 16/17 在 ≥600dp 平板/折叠屏无视 `screenOrientation="portrait"` 与 `resizeableActivity="false"` | 脚手架默认无方向锁定 + 开启预测性返回 `enableOnBackInvokedCallback="true"`；`UI-15-ORIENTATION-LOCK` / `UI-15-RESIZEABLE` 自动拦截 |
| 8 | AI 混写 **Navigation 2（`NavHost`）** 与 **Navigation 3（`NavDisplay` / `entryProvider`）** | `UI-16-NAV-MIX` 自动拦截范式串台；已挂载 Google 官方 `navigation-3`（39 篇配方） |
| 9 | Compose 重组风暴、盲写 UI 看不见遮挡与截断 | 按需加载官方 `jetpack-compose-performance` Skill；每个切片通过 `aib_ui_tree` + `aib_frame_grab` 做真机控件树 + 视觉双核验 |

---

## 三、Kotlin 并发、生命周期与假单测陷阱（准确）

| # | 2026 真实痛点 | AIBridge v3.2 自动化拦截与解法 |
| :--- | :--- | :--- |
| 10 | 滥用 `!!` 埋 NPE、用 `GlobalScope` 泄漏、`catch(Exception)` 误吞 `CancellationException` | `aib_security_audit` 自动拦截 `LIFECYCLE-13-FORCE-UNWRAP`、`LIFECYCLE-13-GLOBALSCOPE`、`LIFECYCLE-13-SWALLOW-CANCEL` |
| 11 | Compose 中用 `collectAsState()` 导致 App 切后台仍持续空转耗电 | 脚手架默认 `collectAsStateWithLifecycle()`；`LIFECYCLE-14-COLLECT-STATE` 自动拦截裸 `collectAsState()` |
| 12 | AI 盲写需求跑偏、老项目架构漂移、只 Mock `Context` 的自嗨式假单测 | 强制执行 `android-indie-flow`（6 问定盘 → 1 页 `APP_SPEC.md` 确认后再动工）；`TEST-20-FAKE-MOCKS` 拦截过度 Mock Android Context 的无效单测 |

---

## 四、发布暗雷、国内合规与安全防线（安全）

| # | 2026 真实痛点 | AIBridge v3.2 自动化拦截与解法 |
| :--- | :--- | :--- |
| 13 | 硬编码 API Key（行业 72% AI App 中招）或把 `.jks` / `.keystore` 提交上 Git / 打包进 APK | 源码层 `SEC-01-SECRET` / `SEC-02-KEYSTORE` + 二进制层 `aib_apk_audit`（`APK-01` / `APK-02`）双重拦截 |
| 14 | **Google Play API 35+ 强制 16KB 内存页对齐**（4KB 老 `.so` 上传即拒审） | 新增纯 Python ELF64 解析工具 **`aib_apk_audit`**（无需 `readelf`），直接核验每个 `arm64-v8a` / `x86_64` `.so` 的 `PT_LOAD p_align >= 16384` 及 ZIP 偏移 16KB 对齐 |
| 15 | **国内隐私合规红线**：在 `Application.onCreate()` 静默初始化友盟/微信/Bugly/极光等 SDK | 脚手架内置 `PrivacyConsentGate.kt` 延迟初始化范式；`CN-PRIVACY-17-SDK-INIT` 自动拦截违规前置初始化 |
| 16 | **Debug 正常、Release R8 混淆后闪退**（Gson / 微信 `WXEntryActivity` 被裁剪） | 脚手架默认开启 `isMinifyEnabled = true` + `isShrinkResources = true`；`R8-19-MISSING-KEEP` 拦截缺 keep 规则 |
| 17 | **Android 14–17 系统收紧**：缺 `foregroundServiceType` 必崩、Android 17 禁止反射改内部 `final` 字段/`MessageQueue` | `PITFALL-09-FGS-TYPE` 与 `ANDROID17-18-REFLECTION` 自动拦截 |
| 18 | 明文 HTTP、Manifest 写死 `debuggable="true"`、无权限 `exported="true"`、SSL 证书绕过、WebView 注入 | `SEC-03` ~ `SEC-08` 全量静态扫描拦截，交付前要求 **0 CRITICAL / 0 HIGH** |
| 19 | 端侧 AI（Gemini Nano / AICore）硬件长尾 & **AppFunctions** 误触发风险 | 端侧 AI 必须设计「端侧优先 + 云端优雅降级 + 4K 上下文分块」；AppFunctions 敏感写操作必须加显式用户二次确认与细粒度权限校验 |
| 20 | **无实体安卓机**，或手头**未解 BL 国产零售机**（小米 HyperOS / OPPO / vivo / 华为）禁注触控 / 缺无线调试 | **`Virtual` 虚拟机版**（`aib_vm_manage` 一键拉起 AVD / Docker Redroid + 1–2s 整机快照回档）与 **`Lite` 未解 BL 版**（支持 Android 11–16 `--wireless <ip:port>` 无线调试 + 自动识别国产 OEM 安全触控权限并安全降级） |
