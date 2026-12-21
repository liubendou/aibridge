<div align="center">
  <h1>AIBridge</h1>
  <p><strong>免 Root 优先的安卓开发提速器与 MCP 服务器 —— 让任意普通安卓手机或模拟器上的「改代码 → 编译 → 验证」更快。</strong></p>

  <p>
    <a href="README.md">English</a> ·
    <a href="docs/TROUBLESHOOTING.md">排障指南</a> ·
    <a href="CHANGELOG.md">更新日志</a> ·
    <a href="docs/OSS_LIBRARY_ARSENAL.md">开源库目录</a> ·
    <a href="LICENSE">MIT（PyPI 主包）</a> ·
    <a href="https://github.com/liubendou/aibridge/releases">Releases</a>
  </p>
</div>

**AIBridge** 是一个零外部依赖的 Python CLI 与 MCP 服务器，专门解决安卓日常开发中最耗时的真实瓶颈：Gradle 编译慢、AI 代理每改一行要调 5–6 轮工具、JDK/SDK/镜像环境报错、国产未 Root 手机的调试开关坑，以及上线前体检（如 Google Play 16 KB 页对齐与隐私合规）。

**无需解锁 Bootloader、无需 Root、无需刷内核。** 默认情况下，`aibridge` 和 `aibridge-mcp`（默认 `--profile studio`）完全基于标准 ADB 运行在任意**未解 BL、未 Root 的量产安卓 8–16 手机**（USB 或无线调试）和模拟器上，**不暴露任何 Root、改内存或内核工具**。发布的 PyPI 包为**纯 MIT 协议**，可放心安装在公司电脑上。

*（可选的 Root / 自定义内核高级模式已独立整理至 [`docs/KERNEL_AND_ROOT_EDITION.md`](./docs/KERNEL_AND_ROOT_EDITION.md)，且不包含在 PyPI 安装包中。）*

---

## 它真正帮你省下哪些时间？

| 真实痛点 | `AIBridge` 怎么做 | 命令 / MCP 工具 |
| :--- | :--- | :--- |
| **每改一次代码，AI 要调 5–6 轮工具**（编包 → 安装 → 启动 → 截图 → 看日志） | **1 次调用走完闭环**：自动按连机 ABI 裁剪编译、开启并行与构建缓存、`--fastdeploy` 增量安装（失败自动回退）、支持 `deep_link` 直达正在改的页面、唤醒屏幕、返回内联 PNG 截图 + 崩溃日志 + 可选 UI 树 | `aibridge run` / `aib_run` |
| **已有老项目 Gradle 编译慢** | 扫描 `gradle.properties`、`libs.versions.toml` 与 Gradle 脚本：检查是否缺 `parallel` / `caching` / `configuration-cache` / `nonTransitiveRClass` / `kotlin.caching`、JVM 堆内存过小、残留 `kapt`、`enableJetifier=true`、动态 `+`/`-SNAPSHOT` 版本及僵尸 Daemon；`--apply` 只写入安全可回退的 `gradle.properties` 项 | `aibridge speedup --apply` / `aib_speedup` |
| **未 Root 国产真机连不上 / 点不动 / 装不上** | 一键探测安卓版本、ABI、分辨率、`unauthorized`/`offline`/udev 修复方法、局域网 `adb mdns services` 无线调试设备、一键配对、本地端口反向映射，以及精确到品牌的开发者选项开关提示（小米、OPPO、一加、真我、vivo、iQOO、华为、荣耀、三星、魅族、努比亚、摩托罗拉） | `aibridge devices --diagnose`、`aibridge pair`、`aibridge reverse` |
| **JDK 缺 `javac` / 镜像下载慢** | 识别 JRE/JDK 不匹配，免 `sudo` 安装带 SHA-256 校验的便携 Eclipse Temurin JDK 21（Linux/macOS），清理僵尸 Gradle Daemon，并实测 Google / Central / 阿里云镜像延迟 | `aibridge doctor --auto-fix` / `aib_env_doctor` |
| **发版前踩雷（验包无需安装 Android SDK）** | 24 项静态体检 + 纯 Python **二进制 AXML 清单解析**（检测 `test_only` / `debuggable` / `sideloadable` 与 `APK-06` `x86_64` 冗余提示）+ ELF64 16 KB 页对齐校验 | `aibridge audit`、`aibridge apk-audit` |
| **从零建 Compose / Rust JNI 新工程** | 生成 AGP 9/8 + Compose + Material 3 + Edge-to-Edge 模板（支持 `--with-rust-jni` 一键生成 16 KB 对齐 Rust JNI 模板、自适应图标、签名模板、加速版 `gradle.properties`、开源库包与微音效/AGSL 着色器） | `aibridge scaffold --with-rust-jni`、`aibridge catalog`、`aibridge assets` |
| **真实生产级实测案例（[`liubendou/localmesh-router`](https://github.com/liubendou/localmesh-router)）** | 在未 Root Android 16 真机 **0 次启动 Android Studio** 完成全栈 Rust JNI + Compose 软路由/内网应用：同机 Gradle 构建 **`30.27s → 6.88s`**（4.4×，缓存 clean `2.59s`）、APK **`54.00 → 20.30 MiB`**（−62.4%，`10 DEX → 1 DEX`）、安全审计 **`100/100`**、**`5/5` 16 KB + `test_only=false` PASS** | [`localmesh-router` 实战实录](https://github.com/liubendou/localmesh-router/blob/main/docs/aibridge-case-study.md) |

---

## 快速开始（普通未 Root 手机或模拟器）

```bash
# 从源码安装（零第三方 Python 依赖，Python >= 3.9）
git clone https://github.com/liubendou/aibridge.git
cd aibridge
pip install -e .

# 1. 体检 JDK / SDK / Gradle Daemon / 镜像延迟
aibridge doctor --json

# 2. 插上未 Root 手机（开启 USB 调试），查看 ABI、OEM 开关提示与附近无线调试设备
aibridge devices --diagnose

#    可选：免数据线配对安卓 11-16 无线调试
aibridge pair 192.168.1.50:41234 123456 --connect 192.168.1.50:37891

#    可选：把手机 127.0.0.1:8080 映射到电脑本地后端接口
aibridge reverse 8080

# 3. 检查并安全加速已有安卓项目的 Gradle 配置
aibridge speedup ./MyExistingApp
aibridge speedup ./MyExistingApp --apply

# 4. 一步完成：按设备 ABI 编译 -> fastdeploy 安装 -> 启动 -> 截图与崩溃检查
aibridge run ./MyExistingApp --deep-link "myapp://settings" --save-screenshot /tmp/screen.png

# 5. 运行 24 项源码审计与 16 KB 页对齐验包（无需 Android SDK）
aibridge audit ./MyExistingApp --json
aibridge apk-audit ./MyExistingApp/app/build/outputs/apk/debug/app-debug.apk --json
```

### 接入 MCP（Claude Code / Cursor / Codex / Antigravity / Android Studio）

```bash
# Claude Code（默认启动 --profile studio：23 个免 Root 安全工具）
claude mcp add aibridge -- aibridge-mcp
```

或在 `.mcp.json` / `~/.cursor/mcp.json` / Android Studio `Tools > AI > MCP Servers` 中添加：

```json
{
  "mcpServers": {
    "aibridge": {
      "command": "aibridge-mcp"
    }
  }
}
```

也可以安装配套 Agent Skills（兼容 `skills.sh`）：

```bash
npx skills add liubendou/aibridge
```

---

## 默认 MCP 工具集（`--profile studio`，23 个免 Root 工具）

每个工具均声明了标准 MCP `annotations`（`readOnlyHint`、`destructiveHint`、`idempotentHint`、`openWorldHint`）。默认 `studio` 档全部走标准 ADB，**不含** Root、内存读写或内核工具：

- **编译与内循环（6）**：`aib_run`（支持 `sideloadable=true` 免 `testOnly` 构建与 `assert_ui_contains` 实时 UI 断言）、`aib_speedup`、`aib_gradle_build`（含 JUnit XML 失败用例提取与 `error_signature`）、`aib_apk_install`（`-t`、`--fastdeploy` 及国产 OEM 弹窗超时自动 `fallback_push_download` 推入 `/sdcard/Download/`）、`aib_app_launch`（兼容 `--user 0` 防 OriginOS `user 666` 报错）、`aib_logcat_tail`
- **设备与界面交互（8）**：`aib_devices`（支持 `diagnose=true`）、`aib_screenshot`（内联 PNG）、`aib_ui_tree`（`--compressed` 重试与动画阻塞提示）、`aib_tap`、`aib_gesture_swipe`、`aib_input_text`、`aib_keyevent`、`aib_open_url`
- **环境、脚手架与资源（4）**：`aib_env_doctor`（新增 Android NDK + Rust `aarch64-linux-android` 体检）、`aib_project_scaffold`（新增 `with_rust_jni=true` 16 KB 模板）、`aib_oss_catalog`、`aib_assets_gen`
- **审计、性能与虚拟机（5）**：`aib_security_audit`、`aib_apk_audit`（纯 Python ELF64 16 KB + 二进制 AXML `testOnly`/`debuggable` + `x86_64` ABI 体积膨胀检查）、`aib_perf_probe`、`aib_ui_diff`、`aib_vm_manage`（Apple Silicon 自动选 `arm64-v8a` AVD；Docker Redroid 仅支持 Linux）

如需可选的免 Root 常驻 DEX Agent、Root 内存快照或自定义内核挂钩，可显式传入 `--profile lite`（30）、`root`（38）或 `kernel` / `all`（43）——详见 [`docs/KERNEL_AND_ROOT_EDITION.md`](./docs/KERNEL_AND_ROOT_EDITION.md)。

---

## 与官方工具 / 主流项目的关系（坦诚定位）

| 工具 | 最擅长 | 与 AIBridge 的关系 |
| :--- | :--- | :--- |
| **Google `Android CLI` + `android/skills`** | 官方 SDK 管理、无需模拟器直接渲染 Compose Preview、R8/APK 体积分析、Crashlytics | **互补共存。** 官方文档与 Compose Preview 直接用 `Android CLI`；`AIBridge` 补齐 `aib_run` 一步闭环、`aib_speedup` Gradle 提速、无 SDK 16 KB ELF64 验包、24 项含中国隐私合规的静态审计、免 `sudo` JDK 21 + 国内镜像、以及国产未 Root 手机诊断。 |
| **`mobile-next/mobile-mcp`** | 跨平台 **iOS + Android** 无障碍树操控 | 需要 iOS 自动化选 `mobile-mcp`；专注安卓开发提速、Gradle 优化、验包与国产真机体验选 `AIBridge`。 |

---

## 已知边界与注意事项

- **仅支持 Android**，不支持 iOS。
- **开源库目录（`data/oss_catalog.json`）**：含 112 个条目，由 [`.github/workflows/catalog-health.yml`](./.github/workflows/catalog-health.yml) 每周定时巡检（`aibridge catalog verify-urls`）。其中 **Flutter** 库不会自动修改 `pubspec.yaml`，仅打印 `flutter pub add ...` 命令；使用 `commonMain.dependencies` 的 **KMP** 模块需手动将依赖行写入对应 sourceSet（工具会明确提示）。
- **中文/非 ASCII 输入**：`aib_input_text` 基于 `adb shell input text`，仅支持 ASCII（输入中文请使用 ADBKeyboard 输入法或剪贴板）。
- **国产未 Root 手机**：HyperOS / ColorOS / OriginOS / HarmonyOS / One UI 通常需要额外打开一项开发者选项（如「USB 安装」「USB 调试（安全设置）」「禁止权限监控」或关闭三星「自动拦截」），运行 `aibridge devices --diagnose` 可直接查看对应品牌的精确提示。
- **Docker Redroid**：仅支持带 `binder_linux` 的 Linux 宿主机；macOS 与 Windows 请使用 Android AVD。

---

## 许可证

- **`aibridge` PyPI 主包与全部用户态代码**：**MIT**（见 [`LICENSE`](./LICENSE)）。
- **可选的 `kernel_patches/**` 与 `include/uapi/linux/**`**：**GPL-2.0-only**（见 [`LICENSES/GPL-2.0-only.txt`](./LICENSES/GPL-2.0-only.txt)），已通过 `MANIFEST.in` 排除在 PyPI 安装包之外。
