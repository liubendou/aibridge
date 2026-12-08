---
name: android-indie-flow
description: Lean big-tech-inspired 4-step workflow (Indie-4 Flow) for solo and indie Android developers. MANDATORY whenever starting a new Android app or major feature: forces a concise 6-question requirements interview, open-source stack selection, and a 1-page APP_SPEC.md sign-off BEFORE writing business code, then builds in vertical slices verified live on real hardware via AIBridge.
---

# Android Indie-4 Flow（先定盘、再选栈、垂直构建、真机验收）

Adapted from **GitHub Spec Kit** (spec as source of truth), **obra/superpowers** (Socratic clarification before coding), and **Google Now in Android** (Unidirectional Data Flow), stripped of corporate ceremony for fast solo/indie Android development.

## Hard Gate: Never Blind-Code an Android App

Whenever the user asks to create a new Android app, prototype, or major feature (e.g. *"帮我做一个安卓记账/工具/播放器 App"*), you **MUST NOT** immediately scaffold Gradle files or generate Kotlin/Dart business code. Execute **Phase 1 → Phase 2** first and obtain explicit user sign-off!

---

## Phase 1: 6-Question Requirements Interview (先说清长什么样)

Ask the user concisely (group into a single structured prompt or `ask_question` choices — never interrogate over 10 slow turns) covering these 6 points (skip any point the user already clearly specified):

1. **核心目的与 3 个高频动作**：一句话说明这个 App 解决什么问题？用户打开后最常做的 3 件事是什么？
2. **核心页面与流转**：大概需要哪几个页面（如首页/新建页/详情页/设置页）？有没有核心交互细节？
3. **平台与生命周期**：只做 Android，还是近期要同步发 iOS / 桌面端？
4. **数据与联网**：纯本地离线、需要云端账号同步，还是需要调用第三方/AI API？
5. **视觉风格与参考对象**：偏哪种风格（Material 3 极简 / 暗黑极客风 / 卡片清新风）？有没有参考的现成 App？
6. **首版 MVP 边界（不做清单）**：第一版最希望先跑通哪 1~2 个核心爽点？哪些次要功能可以先砍掉？

---

## Phase 2: 1-Page `APP_SPEC.md` + 2026 Open-Source Stack Selection

After the user answers, synthesize a concise **1-page spec** using `templates/APP_SPEC_TEMPLATE.md` (save as `APP_SPEC.md` in the target project root once created, or present inline first) and recommend ONE open-source stack from the matrix below:

| App Profile | Recommended 2026 Open-Source Stack | Indie Engineering Notes |
| :--- | :--- | :--- |
| **Track A: Pure Native Android** (Utilities, system/hardware tools, Widgets/Glance, foreground services, top performance) | **Kotlin + Jetpack Compose + Material 3** + **Navigation 3** + `ViewModel/StateFlow` (UDF) + **Room** + **DataStore** + **Koin** + **Ktor / Coil 3** | Start with a **single Gradle module organized by feature packages** (`core/`, `data/`, `feature/<name>/`) to keep builds fast; follow Google *Now in Android* UDF without premature 20-module sprawl. |
| **Track B: Android-First, Smooth Path to iOS / Desktop** | **Kotlin Multiplatform (KMP) + Compose Multiplatform (CMP)** + Multiplatform Jetpack ViewModel / Room KMP + Ktor + Koin | One Kotlin codebase sharing business logic and UI with native performance and direct Android API access. |
| **Track C: Ultra-Fast Cross-Platform MVP / Heavy Custom Animation / OTA Fixes** | **Flutter (Impeller) + Riverpod** + Drift/Isar + **Shorebird** (OTA patches) | Fastest visual iteration across Android + iOS with pixel-identical UI and store-bypass hotfixes. |
| **Backend BaaS (Only if cloud needed)** | **Offline-first (None)** / **Supabase** or **PocketBase** (open-source self-hostable) / **Firebase** | Never hand-roll auth/ops infrastructure for an indie MVP. |

### Sign-Off Rule
End Phase 2 by explicitly asking the user to **confirm or adjust** `APP_SPEC.md` (pages, visual style, out-of-scope cuts, chosen stack). **Wait for user confirmation before writing application code.**

---

## Phase 3: Zero-Pitfall Environment, Scaffold & Vertical Slices (快速 · 准确 · 安全)

Once the user approves `APP_SPEC.md`:
1. **Auto-check & auto-fix environment (快速)**: call `aib_env_doctor(auto_fix=True)`. If the host has JRE-only Java (missing `javac`) or JDK < 17, `aib_env_doctor` auto-installs portable Eclipse Temurin JDK 21 into `~/.aibridge/jdks/jdk-21` with zero `sudo` and detects whether `--china-mirror` is faster.
2. **Recommend & lock 2026 OSS Library Packs**: call `aib_oss_catalog(action="recommend", prompt=<app summary>)` to match the best curated UI/Glass, Animation, Visual FX, Micro-Interaction/Haptics, Audio/Waveform, Charts, and AI packs (`--packs ui_delight,motion_fx,micro_ux,audio_pro,...`) into `APP_SPEC.md`.
3. **Generate a 100/100 audited starter project in 2 seconds (零报错起手)**: call `aib_project_scaffold(app_name, package_name, out_dir, china_mirror=<from doctor>, packs=<approved packs>)` to scaffold a Golden Version Matrix (AGP 9.0.1 + Gradle 9.2.0 built-in Kotlin, or AGP 8.7.3 on JDK 17) Material 3 + Edge-to-Edge + UDF + R8 project with `APP_SPEC.md`, verified Version Catalog entries, R8 keep rules, runnable `MicroMotion.kt` / `UiSoundEngine.kt` / `ExpressiveTokens.kt` helpers, and strict `.gitignore`.
4. **Activate relevant official Android skills** on demand (`jetpack-compose-performance`, `navigation-3`, `edge-to-edge`, `testing-setup`, `anr-audit-and-fix`) and consult `docs/ANDROID_PITFALL_PLAYBOOK.md` & `docs/OSS_LIBRARY_ARSENAL.md`.
5. **Build slice-by-slice**: compile with `aib_gradle_build` after every slice, and run `aib_security_audit(project_dir)` (24-point audit, **0 CRITICAL / 0 HIGH**), `aib_oss_catalog(action="inspect", project_dir=...)` (legacy dep check), and `aib_apk_audit(artifact_path)` (Google Play 16KB ELF64 page-alignment verification) before shipping.

---

## Phase 4: Virtual / Real-Device Verification via `AIBridge` (真机/虚拟机秒级闭环验收)

Hand off every completed slice to the **`android-aibridge-qa`** loop (works across all 4 editions: `Virtual` AVD/Redroid, `Lite` locked-BL USB/Wi-Fi, `Root`, and `Kernel`):
1. Build APK (`aib_gradle_build`) → Install (`aib_apk_install`) → Launch (`aib_app_launch`).
2. Inspect live UI (`aib_frame_grab` + `aib_ui_tree`) against `APP_SPEC.md` acceptance criteria.
3. Exercise core user flows (`aib_tap`, `aib_gesture_swipe`) and confirm zero crashes/ANRs (`aib_logcat_tail` + `aib_telem_poll`).
4. Before risky destructive flows, snapshot and roll back cleanly via `aib_vm_manage` (`Virtual` 1–2s VM snapshots) or `aib_snap_create` / `aib_snap_restore` (`Root` / `Kernel`).
