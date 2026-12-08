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

## Phase 3: Vertical Slice Implementation (垂直切片编码)

Once the user approves `APP_SPEC.md`:
1. **Activate relevant official Android skills** on demand (e.g. `jetpack-compose-performance`, `navigation-3`, `edge-to-edge`, `testing-setup`) so generated code complies with 2026 Android 15/16 standards on the first try.
2. **Build slice-by-slice** (each slice = working UI + ViewModel state + persistence + minimal unit test), planning at most 15–20 concrete steps per cycle.
3. **Never write giant uncompiled batches**: compile with `aib_gradle_build` after every slice.

---

## Phase 4: Real-Device Verification via `AIBridge` (真机秒级闭环验收)

Hand off every completed slice to the **`android-aibridge-qa`** loop:
1. Build APK (`aib_gradle_build`) → Install (`aib_apk_install`) → Launch (`aib_app_launch`).
2. Inspect live UI (`aib_frame_grab` + `aib_ui_tree`) against `APP_SPEC.md` acceptance criteria.
3. Exercise core user flows (`aib_tap`, `aib_gesture_swipe`) and confirm zero crashes/ANRs (`aib_logcat_tail` + `aib_telem_poll`).
4. Before risky destructive flows on Tier 1/2 devices, snapshot (`aib_snap_create`) and roll back cleanly (`aib_snap_restore`).
