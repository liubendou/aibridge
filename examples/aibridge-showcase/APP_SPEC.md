# APP_SPEC — 一页纸产品与技术定盘单（确认后再写代码）

> **铁律**：在开发者明确回复「确认 / 开干」之前，禁止生成业务代码。本文档控制在 1~2 屏以内，作为整个 MVP 的唯一事实源（Single Source of Truth）。

## 1. 一句话定位与目标用户
- **软件名称**：`AIBridge Showcase`
- **一句话价值**：`<用 1 句话说明帮谁解决什么具体问题>`
- **核心 3 个高频场景**：
  1. `<场景 1>`
  2. `<场景 2>`
  3. `<场景 3>`

## 2. 页面清单与核心流转图
```text
[启动/首页] ──→ [核心操作页] ──→ [结果/详情页]
     └────────→ [设置/记录页]
```
| 页面 | 核心元素 | 关键交互 | 验收标准（真机可测） |
| :--- | :--- | :--- | :--- |
| `<首页>` | `<列表/按钮/状态卡>` | `<点击/下拉/搜索>` | `<冷启动 <1s，空态/有数据态均正常显示>` |
| `<详情/编辑页>` | `<表单/预览>` | `<保存/返回>` | `<保存后杀进程重启数据不丢失>` |

## 3. MVP 边界（明确第一版「不做」什么）
- **本版必做（P0）**：`<最多 3~5 项>`
- **明确延后（Out of Scope）**：`<例如：多端云同步、社交分享、复杂皮肤系统、埋点后台>`

## 4. 数据模型与存储（极简版）
- **数据形态**：`纯本地离线` / `本地优先 + 云同步` / `调用外部 API`
- **核心实体**：
  - `EntityA(id, title, status, createdAt)`
  - `EntityB(...)`

## 5. 视觉风格与参考基准
- **风格关键词**：`<例如：Material 3 动态取色 / 极简暗黑工具风 / 卡片高对比>`
- **参考软件**：`<如有，写 1~2 款参考 App>`
- **Android 15/16 适配**：开启 Edge-to-Edge（全面屏沉浸式 Insets + 软键盘避让）

## 6. 开源技术栈选型（已锁定）
- **路线选择**：`路线 A（纯原生 Kotlin + Jetpack Compose + Material 3）` / `路线 B（KMP + Compose Multiplatform）` / `路线 C（Flutter + Riverpod）`
- **架构精简策略**：源自 Google *Now in Android* 单向数据流（`UiState` + `StateFlow` + `ViewModel`），独立开发起步采用**单模块按 Feature 分包**（`ui/`、`data/`、`feature/<name>/`），拒绝过早拆分多模块拖慢编译。
- **核心开源库与一键武库预设包**（通过 `aib_oss_catalog` 检索/自动注入 60+ 2026 验证库）：
  - **推荐预设包（`--packs`）**：`ui_delight`（毛玻璃/超椭圆/Lucide/Sonner） / `motion_fx`（Lottie/粒子礼花/骨架屏/形态变形） / `micro_ux`（拖拽排序/侧滑/弹性按压+触觉 `MicroMotion.kt`） / `audio_pro`（Media3/波形/`UiSoundEngine.kt` 微音效） / `ai_chat` / `data_pro` / `media_camera` / `perf_qa`
  - **UI 与质感**：`Jetpack Compose + Material 3 (1.5 Expressive)` / `Navigation 3` / `Haze 2.1` / `Squircle`
  - **动画、微交互与音频（按需）**：`Lottie / Compottie / Rive` · `Konfetti` · `Reorderable / Swipe2` · `Media3 / Oboe / AudioWaveform / Vosk`
  - **存储与网络**：`Room` + `DataStore` · `Koin` · `Ktor 3` + `kotlinx.serialization` + `Coil 3`
  - **后端 BaaS（按需）**：`无` / `Supabase` / `PocketBase` / `Firebase`

## 7. 垂直切片交付计划（每次做完 1 个完整可用切片）
1. **Slice 1**：工程脚手架 + 主题/导航 + 首页静态与本地假数据 → **AIBridge 真机装包截图确认风格**
2. **Slice 2**：核心业务写入/持久化（Room/DataStore）+ 单元测试 → **AIBridge 真机点击流 + 重启验证**
3. **Slice 3**：边界状态（空态/错误态/权限）+ 零崩溃/ANR 验收 → **正式交付**

---
**确认栏**：请回复 **「确认开干」**，或直接指出任意一条要修改的地方（例如增删页面、换技术栈、改风格）。
