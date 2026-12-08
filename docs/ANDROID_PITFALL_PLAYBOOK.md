# Android Zero-Pitfall Playbook（快速 · 全面 · 准确 · 安全：新手避坑全指南）

这份指南覆盖新手和独立开发者做 Android App 时 **95% 的真实踩坑场景**，并且每一条都已接入 `AIBridge` 的自动化工具（`aib_env_doctor`、`aib_project_scaffold`、`aib_security_audit`、`aib_gradle_build`）——AI 会在写代码、编译和上线前自动替你拦下这些坑。

---

## 一、快速（Fast）：环境与起手 5 大劝退坑

| # | 常见踩坑现象 | 真正原因 | AIBridge 零踩坑自动解法 |
| :--- | :--- | :--- | :--- |
| 1 | `Unsupported class file major version 69` 或 `does not provide [JAVA_COMPILER]` | 本机装了 **JDK 25 / 21** 但模板用 Gradle 8.x，或系统只装了 JRE 没装同版本 `javac` | `aib_env_doctor` 自动识别 JDK 与 `javac` 匹配状态，`aib_project_scaffold` 自动切 **Gradle 9.2 + AGP 9.0+** 并内置 **Foojay JDK 21 自动补齐**（零 `sudo` 也能编译） |
| 2 | `SDK location not found` | 没配置 `ANDROID_HOME` 或缺少 `local.properties` | 脚手架自动探测 `~/Android/Sdk` 并写入 `local.properties`（且加入 `.gitignore` 防泄露本机路径） |
| 3 | `Failed to install the following Android SDK packages as some licences have not been accepted` | 没签 Android SDK 许可证 | `aib_env_doctor` 自动检测并给出一条复制即修的 `yes \| sdkmanager --licenses` |
| 4 | Gradle 第一次 Sync 卡死 30 分钟下载失败 | 网络访问 `dl.google.com` / Maven Central 丢包 | `aib_env_doctor` 实测连通性；不通时脚手架传 `--china-mirror` 自动注入阿里云官方镜像 |
| 5 | AGP 9.0 报错 `org.jetbrains.kotlin.android` 冲突 | **AGP 9.0+ 已内置 Kotlin 支持**，不能再套旧版 `kotlin-android` 插件（多数 AI 旧训练数据都会踩此坑！） | `aib_project_scaffold` 默认使用 AGP 9 内置 Kotlin 写法，且 `aib_security_audit` 自动拦截冲突插件 |

---

## 二、全面（Comprehensive）：Android 14–16 系统适配 5 大必崩坑

| # | 常见踩坑现象 | 真正原因 | 正确做法 |
| :--- | :--- | :--- | :--- |
| 6 | Android 15/16 顶部状态栏盖住标题、底部小白条盖住按钮 | Android 15 起系统强制开启 **Edge-to-Edge** 全面屏沉浸 | Activity 必须调用 `enableEdgeToEdge()`，界面外层用 Material 3 `Scaffold { innerPadding -> ... }` 或 `Modifier.windowInsetsPadding(...)`（已挂载官方 `edge-to-edge` Skill） |
| 7 | Android 14–16 一调用 `startForeground()` 立刻闪退 | 缺少 `android:foregroundServiceType` 声明与对应权限 | `<service>` 必须显式写 `foregroundServiceType`（如 `dataSync`/`mediaPlayback`/`specialUse`）并申请对应权限（`aib_security_audit` 自动拦） |
| 8 | 直接读写 `/sdcard/xxx` 报 `Permission denied` | Android 10–16 强制推行分区存储（Scoped Storage） | 应用私有文件存 `context.filesDir` / `cacheDir`；用户选文件用 `ActivityResultContracts.OpenDocument`；媒体文件用 `MediaStore` |
| 9 | 通知发不出来不报错也没弹窗 | Android 13+ 新增运行时 `POST_NOTIFICATIONS` 权限 | 目标 API ≥ 33 必须先动态申请 `Manifest.permission.POST_NOTIFICATIONS` |
| 10 | 一升级数据库 App 直接闪退 `IllegalStateException: Migration didn't properly handle` | 改了 Room `@Entity` 字段但忘了升版本号或写 `Migration` | 每次改表结构递增 `version` 并补写 `Migration(old, new)`，开发期仅在 Debug 允许回退 |

---

## 三、准确（Accurate）：AI 写代码跑偏与性能卡顿 5 大坑

| # | 常见踩坑现象 | 真正原因 | 正确做法 |
| :--- | :--- | :--- | :--- |
| 11 | AI 写了一大堆代码，跑起来和自己想的完全不是一回事 | 没对齐需求直接“盲写” | 强制走 **`android-indie-flow`（Indie-4 流程）**：先回答 6 个核心问题 → 确认 1 页 `APP_SPEC.md` → 拍板后才准写代码 |
| 12 | 起手就照搬大厂拆 20 个 Gradle 模块，改一行代码编 3 分钟 | 过度设计，把团队治理成本搬到了独立开发上 | 起步用**单模块按 Feature 分包**（`ui/`、`data/`、`feature/<name>/`），遵循精简版 *Now in Android* 单向数据流（`UiState` + `StateFlow`） |
| 13 | 列表滑动掉帧、输入框卡顿 | 在 Composable 里直接做耗时计算、传不稳定 Lambda/List 导致疯狂重组 | 按需加载 Google 官方 `jetpack-compose-performance` Skill；`LazyColumn` 必加 `key`；耗时钟表/IO 全放 `Dispatchers.IO` |
| 14 | 界面突然弹出「应用无响应 (ANR)」 | 主线程做文件/网络/Room 同步读写或死锁 | 用 `aib_logcat_tail` / `aib_telem_poll` 抓取 ANR 栈并调用官方 `anr-audit-and-fix` Skill |
| 15 | 改一个 Bug 顺手把别的页面改坏，真机测试还要一遍遍重录账号 | 缺少自动化真机回归与状态回滚 | 每个切片走 **`android-aibridge-qa`** 闭环：`aib_gradle_build` → `aib_apk_install` → `aib_ui_tree` + `aib_frame_grab` → `aib_logcat_tail`（Tier 1/2 高风险前先 `aib_snap_create` 毫秒回滚） |

---

## 四、安全（Safe）：防密钥泄露与防应用商店拒审 5 大雷区

| # | 高危雷区 | 后果 | AIBridge 自动拦截项 |
| :--- | :--- | :--- | :--- |
| 16 | 把 API Key / 密钥直接写进 Kotlin 代码或提交到 GitHub | 反编译 APK（`jadx`）10 秒偷走密钥刷爆账单 | `aib_security_audit` `SEC-01-SECRET` 自动扫描并拦截 |
| 17 | 把 `.jks` / `.keystore` 签名文件提交进 Git 或忘备份 | 泄露等于丢掉 App 所有权；丢失将永远无法覆盖更新老用户 | 脚手架 `.gitignore` 默认拦截 `*.jks`/`*.keystore`，`SEC-02` 实时告警 |
| 18 | Manifest 写死 `usesCleartextTraffic="true"` 或 `debuggable="true"`，或代码跳过 SSL 证书校验 | 遭 Wi-Fi 中间人劫持、直接被 Google Play / 国内商店拒审 | `SEC-03`、`SEC-04`、`SEC-06` 自动拦截 |
| 19 | 给非入口 Activity/Service/Provider 设 `exported="true"` 且不加权限；或 WebView 暴露 `addJavascriptInterface` | 手机上任意恶意 App 可直接越权调用你的内部功能或偷数据 | `SEC-05`、`SEC-07` 自动拦截 |
| 20 | Release 包不开 `isMinifyEnabled = true` 或不测混淆后的包 | APK 体积虚胖 2–4 倍、源码裸奔；或开了混淆忘加序列化 keep 规则导致上线闪退 | 脚手架默认开启 R8 压缩+混淆并配好 `proguard-rules.pro`，上线前必须用 `aib_gradle_build(task="assembleRelease")` 实机跑通 |
