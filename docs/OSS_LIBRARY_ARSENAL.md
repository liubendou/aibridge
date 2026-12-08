# AIBridge 2026 Android 开源库全栈武库（70 个精选库 · 8 套一键预设包）

> 版本目录：`2026.12` · 全部支持通过 `aib_oss_catalog` MCP 工具或 `python3 scripts/aib_catalog.py install` 一键无损注入任意 Android 工程（自动补全 `gradle/libs.versions.toml`、`app/build.gradle.kts`、R8 `proguard-rules.pro`、JitPack 按需配置及可运行 Kotlin 微交互/微音效模板）。

## 一、8 套一键组合预设包（开箱即用）

```bash
# 创建新工程时一键自带 UI 质感 + 动效 + 微交互触觉 + 专业音频包：
python3 scripts/aib_scaffold.py --name MyApp --package com.indie.myapp --out ./MyApp --packs ui_delight,motion_fx,micro_ux,audio_pro --json --yes

# 或无损注入到任意已有 Android 工程：
python3 scripts/aib_catalog.py install --project ./MyApp --packs ui_delight,micro_ux,audio_pro --json --yes
```

| 预设包 ID | 名称 | 包含开源库与自动生成模板 |
| :--- | :--- | :--- |
| `ui_delight` | **高级 UI 质感与毛玻璃包** | 毛玻璃 Haze 2.1 + 超椭圆圆角 + 1500+ Lucide 图标 + 弹性 Sonner 轻提示 + 动态配色 MaterialKolor + 官方零白屏启动页 + 自动生成 ExpressiveTokens.kt |
| `motion_fx` | **旗舰动画与视觉特效包** | Lottie 矢量动画 + Konfetti 物理粒子礼花 + Compose Shimmer 流光骨架屏 + 官方多边形形态变形 + Orbital 共享元素过渡 |
| `micro_ux` | **顶级微交互与物理触觉包** | 拖拽排序 Reorderable + 弹性侧滑 Swipe2 + 级联菜单 Cascade + 物理弹簧 DynamicAnimation + 不可变集合防重组 + 自动生成 MicroMotion.kt（按压回弹/错误微抖/分级触觉反馈） |
| `audio_pro` | **专业音频播放、波形与微音效包** | Google Media3 ExoPlayer + 原生 Compose 播控 UI + 后台锁屏 MediaSession + 渐变音频波形图 + 自动生成生命周期安全的 UiSoundEngine.kt 微音效引擎 |
| `ai_chat` | **AI 对话与端侧智能包** | Markdown M3 渲染 + Ktor 3 流式 SSE + 零反射 JSON 序列化 + Coil 3 图片 + 流光骨架屏 |
| `data_pro` | **数据可视化与离线生产力包** | Vico M3 专业图表 + Kizitonwose 日历 + DataStore 异步配置 + Room 本地数据库 + WorkManager 后台任务 |
| `media_camera` | **影像缩放与扫码体验包** | Coil 3 异步图片 + Telephoto 超大图双指缩放 + CameraX Compose 相机 + Quickie 离线扫码 + QRose 艺术二维码 |
| `perf_qa` | **上线级性能护航与单测包** | Baseline ProfileInstaller 启动提速 + LeakCanary 内存泄漏侦测 + Turbine Flow 单测 + 不可变集合零重组 |

## 二、11 大领域 60 个 2026 精选开源库清单

### UI 组件库与设计系统（UI Kits & Design Systems · 12）

| ID | 开源库 | 2026 验证坐标 | 16KB 安全 | KMP | 核心能力 |
| :--- | :--- | :--- | :---: | :---: | :--- |
| `material3_expressive` | [Material 3 Expressive (Compose M3)](https://github.com/androidx/androidx) | `androidx.compose.material3:material3:1.5.0` | ✅ | ✅ | 2026 稳定版 Material 3 1.5.0，内置 M3 Expressive 物理弹性 MotionScheme、形态变形按钮、浮动工具栏与波浪进度条。 |
| `material3_adaptive` | [Material 3 Adaptive](https://github.com/androidx/androidx) | `androidx.compose.material3.adaptive:adaptive:1.3.0` | ✅ | ✅ | Android 16/17 强制大屏适配首选，自动提供列表-详情双栏（ListDetailPaneScaffold）与窗口尺寸感知。 |
| `compose_unstyled` | [Compose Unstyled (Composables Core)](https://github.com/composablehorizons/compose-unstyled) | `com.composables:core:1.49.9` | ✅ | ✅ | 打造苹果风/品牌专属设计系统神器：内置完整无障碍与手势的 BottomSheet、Dialog、Menu、Tabs 无样式原语。 |
| `material_kolor` | [MaterialKolor](https://github.com/jordond/MaterialKolor) | `com.materialkolor:material-kolor-material3:6.1.0` | ✅ | ✅ | 任意单个品牌色或专辑封面色一键生成符合 WCAG 对比度的完整 Material 3 明暗主题色板，支持丝滑切色动画。 |
| `squircle_shape` | [Squircle Shape](https://github.com/stoyan-vuchev/squircle-shape) | `io.github.stoyan-vuchev:squircle-shape:2.0.0` | ✅ | ✅ | 一行替换 RoundedCornerShape，瞬间获得 iOS / HyperOS 同款 G2 曲率连续超椭圆卡片与图标圆角。 |
| `lucide_icons` | [Lucide Icons for Compose](https://github.com/composablehorizons/compose-icons) | `com.composables:icons-lucide-android:2.2.1` | ✅ | ✅ | 比默认 Material Icons 更现代耐看的 1,500+ 统一描边矢量图标，R8 自动裁剪未用图标，零包体积负担。 |
| `compose_sonner` | [Compose Sonner](https://github.com/dokar3/compose-sonner) | `io.github.dokar3:sonner:0.4.0` | ✅ | ✅ | 复刻前端爆款 Sonner：支持多条轻提示卡片立体堆叠、上滑消除、成功/警告/加载态丝滑过渡。 |
| `flexible_bottomsheet` | [Flexible BottomSheet M3](https://github.com/skydoves/FlexibleBottomSheet) | `com.github.skydoves:flexible-bottomsheet-material3:0.4.0` | ✅ | ✅ | 突破原生 ModalBottomSheet 两段限制，支持小/中/大三段弹性吸附与非模态背景交互。 |
| `balloon_compose` | [Balloon Compose](https://github.com/skydoves/Balloon) | `com.github.skydoves:balloon:2.0.1` | ✅ | ✅ | 带箭头定位、弹性入场动画与高亮遮罩的新手引导/功能提示气泡组件。 |
| `splash_screen` | [AndroidX Core SplashScreen](https://github.com/androidx/androidx) | `androidx.core:core-splashscreen:1.2.0` | ✅ | Android | 统一 Android 8–17 冷启动开屏体验，彻底告别启动白屏闪烁并支持退出缩放动效。 |
| `glance_widget` | [Jetpack Glance AppWidget](https://github.com/androidx/androidx) | `androidx.glance:glance-appwidget:1.2.0` | ✅ | Android | 用类似 Compose 的声明式语法直接构建 Android 桌面小组件，告别晦涩 RemoteViews XML。 |
| `material_icons_extended` | [Compose Material Icons Extended](https://github.com/androidx/androidx) | `androidx.compose.material:material-icons-extended` (BOM) | ✅ | ✅ | 跟随 Compose BOM 的 Google 官方 2,000+ Rounded / Outlined / Filled 全套图标（Release 模式下由 R8 自动裁剪未用图标）。 |

### 矢量、状态机与共享元素动画库（Vector, State-Machine & Shared-Element Animation · 6）

| ID | 开源库 | 2026 验证坐标 | 16KB 安全 | KMP | 核心能力 |
| :--- | :--- | :--- | :---: | :---: | :--- |
| `lottie_compose` | [Lottie Compose (Airbnb)](https://github.com/airbnb/lottie-android) | `com.airbnb.android:lottie-compose:6.7.1` | ✅ | Android | 直接渲染设计师导出的 After Effects JSON / `.lottie` 矢量动画，适合空状态、加载态、勾选成功动效。 |
| `compottie` | [Compottie (Multiplatform Lottie)](https://github.com/alexzhirkevich/compottie) | `io.github.alexzhirkevich:compottie:2.3.2` | ✅ | ✅ | 100% 纯 Kotlin Compose 实现的 Lottie 引擎，支持 Android/iOS/Desktop/Web 一套动效代码通吃。 |
| `rive_android` | [Rive Android](https://github.com/rive-app/rive-android) | `app.rive:rive-android:11.17.0` | ✅ | Android | 超越传统帧动画的实时交互状态机引擎：角色眼睛跟随输入框视线、按钮按压联动、低 CPU 占用。 |
| `orbital` | [Orbital (Shared Element Motion)](https://github.com/skydoves/Orbital) | `com.github.skydoves:orbital:0.4.0` | ✅ | ✅ | 极简 DSL 实现列表卡片到详情页、小图到大图的多元素尺寸与位置丝滑联动变换。 |
| `graphics_shapes` | [AndroidX Graphics Shapes](https://github.com/androidx/androidx) | `androidx.graphics:graphics-shapes:1.1.0` | ✅ | ✅ | Material 3 Expressive 底层变形引擎：支持圆形↔星形↔扇贝↔胶囊任意平滑插值变形。 |
| `compose_animation_graphics` | [Compose Animation Graphics (AVD)](https://github.com/androidx/androidx) | `androidx.compose.animation:animation-graphics` (BOM) | ✅ | Android | 跟随 Compose BOM 管理的官方 AnimatedVectorDrawable 引擎：播放/暂停、收藏心形、底部 Tab 图标变形丝滑零依赖。 |

### 毛玻璃、液态玻璃、Shader 与粒子动效库（Blur, Liquid Glass, Shaders & Particle FX · 5）

| ID | 开源库 | 2026 验证坐标 | 16KB 安全 | KMP | 核心能力 |
| :--- | :--- | :--- | :---: | :---: | :--- |
| `haze_blur` | [Haze (Progressive Frosted Glass)](https://github.com/chrisbanes/haze) | `dev.chrisbanes.haze:haze:2.1.0` | ✅ | ✅ | Compose 生态头号毛玻璃库：支持顶栏/底栏实时背景模糊、噪点纹理与渐进式模糊渐变，丝滑 120Hz。 |
| `backdrop_liquid_glass` | [Backdrop (AGSL Liquid Glass)](https://github.com/Kyant0/AndroidLiquidGlass) | `io.github.kyant0:backdrop:2.0.1` | ✅ | Android | 基于 Android 13+ AGSL RuntimeShader 实现的实时液态玻璃透镜折射、色散高光与流体边缘动效。 |
| `cloudy_blur` | [Cloudy (Legacy-Safe Blur)](https://github.com/skydoves/Cloudy) | `com.github.skydoves:cloudy:0.7.1` | ✅ | ✅ | 兼顾 Android 8–11 旧机型的跨平台高斯模糊方案，自动在 Android 12+ 切至原生 RenderEffect。 |
| `konfetti_compose` | [Konfetti Compose](https://github.com/DanielMartinus/Konfetti) | `nl.dionsegijn:konfetti-compose:2.2.0` | ✅ | Android | 打卡完成、升级解锁、支付成功时的物理重力彩带礼花粒子爆发，情绪价值拉满。 |
| `compose_shimmer` | [Compose Shimmer](https://github.com/valentinilk/compose-shimmer) | `com.valentinilk.shimmer:compose-shimmer:1.5.0` | ✅ | ✅ | 一个 Modifier.shimmer() 让任意加载占位卡片拥有全局同步扫光效果，消除白屏焦虑。 |

### 微动作、微交互、手势与物理弹簧库（Micro-Interactions, Gestures & Spring Physics · 5）

| ID | 开源库 | 2026 验证坐标 | 16KB 安全 | KMP | 核心能力 |
| :--- | :--- | :--- | :---: | :---: | :--- |
| `reorderable` | [Reorderable (Drag & Drop)](https://github.com/Calvin-LL/Reorderable) | `sh.calvin.reorderable:reorderable:3.1.0` | ✅ | ✅ | 支持 LazyColumn / LazyRow / LazyGrid 的无抖动拖拽重排，内置边缘自动滚动与抬起弹簧动画。 |
| `swipe2` | [Swipe2 (Saket)](https://github.com/saket/swipe) | `me.saket.swipe2:swipe2:1.3.0` | ✅ | ✅ | 类似 Apple Mail / Things 3 的列表项弹性左滑删除、右滑归档，自带图标放大弹出与阻尼回弹。 |
| `cascade_menu` | [Cascade Compose](https://github.com/saket/cascade) | `me.saket.cascade:cascade-compose:2.3.0` | ✅ | Android | 优雅解决多级子菜单切换，自带共享高度缩放与左右滑动微动画。 |
| `dynamicanimation` | [AndroidX DynamicAnimation](https://github.com/androidx/androidx) | `androidx.dynamicanimation:dynamicanimation:1.1.0` | ✅ | Android | 基于真实弹簧刚度与阻尼方程的物理动画引擎，确保手势中途打断依然速度连续零瞬移。 |
| `lazycolumn_scrollbar` | [LazyColumnScrollbar](https://github.com/nanihadesuka/LazyColumnScrollbar) | `com.github.nanihadesuka.LazyColumnScrollbar:lazycolumnscrollbar:3.0.0` | ✅ | Android | 弥补 Compose 长列表默认缺滚动条痛点，支持拖动快滚、按压变粗微动效与悬浮气泡字母/日期指示器。 |

### 音频、媒体播放、波形、低延迟 DSP 与离线语音库（Audio, Playback, Waveforms, Low-Latency DSP & Offline ASR · 10）

| ID | 开源库 | 2026 验证坐标 | 16KB 安全 | KMP | 核心能力 |
| :--- | :--- | :--- | :---: | :---: | :--- |
| `media3_exoplayer` | [AndroidX Media3 ExoPlayer](https://github.com/androidx/media) | `androidx.media3:media3-exoplayer:1.11.1` | ✅ | Android | Google 官方统一媒体内核（ExoPlayer 3），原生支持音频焦点、无缝切歌、变速不变调、HLS/DASH 与 16KB 页对齐。 |
| `media3_ui_compose` | [AndroidX Media3 UI Compose](https://github.com/androidx/media) | `androidx.media3:media3-ui-compose:1.11.1` | ✅ | Android | 无需再套 AndroidView PlayerView！官方原生 Compose 播放器状态绑定与播放/暂停/进度控件。 |
| `media3_session` | [AndroidX Media3 Session](https://github.com/androidx/media) | `androidx.media3:media3-session:1.11.1` | ✅ | Android | 自动托管通知栏媒体卡片、锁屏封面控制、蓝牙耳机双击切歌与 Android Auto 联动。 |
| `media3_transformer` | [AndroidX Media3 Transformer](https://github.com/androidx/media) | `androidx.media3:media3-transformer:1.11.1` | ✅ | Android | 无需塞入几十 MB FFmpeg：用系统硬件编解码完成音频裁剪、混音淡入淡出、降噪、视频压缩导出。 |
| `oboe` | [Google Oboe (Low-Latency Audio)](https://github.com/google/oboe) | `com.google.oboe:oboe:1.11.0` | ✅ | Android | 音乐乐器、节拍器、实时耳返与变声器唯一真神：自动走 AAudio/OpenSLES 达成 <10ms 超低延迟，原生 16KB 页对齐。 |
| `compose_audiowaveform` | [Compose AudioWaveform](https://github.com/lincollincol/compose-audiowaveform) | `com.github.lincollincol:compose-audiowaveform:1.1.1` | ✅ | Android | 语音备忘录、播客与音乐卡片标配：自定义渐变笔刷、柱宽圆角、手指拖动实时定位进度。 |
| `amplituda` | [Amplituda](https://github.com/lincollincol/Amplituda) | `com.github.lincollincol:Amplituda:v2.3.1` | ⚠️ 验包 | Android | 与 Compose AudioWaveform 黄金搭档：快速从本地/网络 MP3/WAV 提取振幅数组（上线前请用 aib_apk_audit 复核 .so 16KB 对齐）。 |
| `vosk_android` | [Vosk Offline Speech Recognition](https://github.com/alphacep/vosk-android-demo) | `com.alphacephei:vosk-android:0.3.75` | ✅ | Android | 零联网零 API 费用的手机端实时语音转文字（内置中/英/日等 20+ 语言轻量模型，保护用户隐私）。 |
| `media3_effect` | [AndroidX Media3 Effect (Audio/Video FX)](https://github.com/androidx/media) | `androidx.media3:media3-effect:1.11.1` | ✅ | Android | 配合 Media3 ExoPlayer/Transformer 实现实时 GLSL 视频滤镜、音频增益均衡与多轨混音特效。 |
| `media3_hls` | [AndroidX Media3 HLS Streaming](https://github.com/androidx/media) | `androidx.media3:media3-exoplayer-hls:1.11.1` | ✅ | Android | 一键为 ExoPlayer 补齐 `.m3u8` 网络电台、有声书与自适应码率音视频流支持。 |

### 图片加载、超大图缩放、相机与扫码库（Images, Zoom, CameraX & QR/Barcode · 6）

| ID | 开源库 | 2026 验证坐标 | 16KB 安全 | KMP | 核心能力 |
| :--- | :--- | :--- | :---: | :---: | :--- |
| `coil3` | [Coil 3 Compose](https://github.com/coil-kt/coil) | `io.coil-kt.coil3:coil-compose:3.7.0` | ✅ | ✅ | Compose 时代图片加载绝对主力，原生协程、多级内存/磁盘缓存、无缝淡入动效与 KMP 跨平台。 |
| `telephoto_zoom` | [Telephoto Zoomable Image (Saket)](https://github.com/saket/telephoto) | `me.saket.telephoto:zoomable-image-coil3:0.19.0` | ✅ | ✅ | 丝滑双击/双指缩放与惯性平移，自动对超长图/高清扫描件做亚采样分块解码，永不 OOM。 |
| `camerax_compose` | [AndroidX CameraX Compose](https://github.com/androidx/androidx) | `androidx.camera:camera-compose:1.7.0` | ✅ | Android | 官方原生 CameraXViewfinder Compose 预览，抹平各大安卓厂商 Camera2 兼容性坑。 |
| `quickie_qr` | [Quickie QR Scanner (Bundled)](https://github.com/G00fY2/quickie) | `io.github.g00fy2.quickie:quickie-bundled:1.12.0` | ✅ | Android | 自带相机权限与手电筒 UI 的零样板二维码扫描器，内置离线识别引擎，国内无 GMS 手机一样秒扫。 |
| `qrose` | [QRose (Artistic QR Generator)](https://github.com/alexzhirkevich/qrose) | `io.github.alexzhirkevich:qrose:1.3.1` | ✅ | ✅ | 纯 Compose 绘制圆点/液态连接/渐变色/居中 Logo 艺术二维码，清晰矢量无锯齿。 |
| `mlkit_barcode` | [ML Kit Barcode Scanning (Bundled)](https://github.com/googlesamples/mlkit) | `com.google.mlkit:barcode-scanning:17.3.0` | ✅ | Android | 直接挂载到 CameraX ImageAnalysis 帧流上，毫秒级连续识别二维码、商品条码与快递单号。 |

### 数据图表、日历、富文本与 Markdown 库（Charts, Calendar, Rich Text & Markdown · 5）

| ID | 开源库 | 2026 验证坐标 | 16KB 安全 | KMP | 核心能力 |
| :--- | :--- | :--- | :---: | :---: | :--- |
| `vico_charts` | [Vico Charts (Compose M3)](https://github.com/patrykandpatrick/vico) | `com.patrykandpatrick.vico:compose-m3:3.4.0` | ✅ | ✅ | 记账、健身、监控、理财类 App 标配图表库：支持折线/柱状/组合/饼图、缩放平移、悬浮标尺与 M3 自动配色。 |
| `compose_charts` | [ComposeCharts (Animated)](https://github.com/ehsannarmani/ComposeCharts) | `io.github.ehsannarmani:compose-charts:1.0.0` | ✅ | ✅ | API 极简、开箱即带入场绘制动效与点击高亮弹窗，几行代码做出精致统计卡片。 |
| `kizitonwose_calendar` | [Kizitonwose Calendar Compose](https://github.com/kizitonwose/Calendar) | `com.kizitonwose.calendar:compose:2.10.1` | ✅ | ✅ | 习惯打卡、服药记录、排班表必备：支持水平/垂直月历、周历与 GitHub 同款热力图，单元格 100% 自定义。 |
| `richeditor_compose` | [Compose Rich Editor](https://github.com/MohamedRejeb/Compose-Rich-Editor) | `com.mohamedrejeb.richeditor:richeditor-compose:1.2.1` | ✅ | ✅ | 笔记、日记、文档类 App 必备：支持加粗/斜体/列表/引用/链接及 HTML ↔ Markdown 双向转换。 |
| `markdown_m3` | [Multiplatform Markdown Renderer M3](https://github.com/mikepenz/multiplatform-markdown-renderer) | `com.mikepenz:multiplatform-markdown-renderer-m3:0.46.0` | ✅ | ✅ | AI 对话流式输出、知识库与更新日志渲染首选，自动继承 Material 3 排版与色彩体系。 |

### 导航、依赖注入、状态机与重组优化库（Navigation 3, DI, MVI & Compose Stability · 6）

| ID | 开源库 | 2026 验证坐标 | 16KB 安全 | KMP | 核心能力 |
| :--- | :--- | :--- | :---: | :---: | :--- |
| `navigation3` | [Jetpack Navigation 3](https://github.com/androidx/androidx) | `androidx.navigation3:navigation3-runtime:1.3.0-alpha06` | ✅ | ✅ | 开发者直接掌控的 Compose 状态化返回栈，天然支持双栏 Scene、弹窗与多返回栈（切勿与 Nav2 混用）。 |
| `koin_compose` | [Koin Compose](https://github.com/InsertKoinIO/koin) | `io.insert-koin:koin-androidx-compose:4.2.2` | ✅ | ✅ | 独立开发者最爱：无需繁重注解处理器，编译飞快，一行 koinViewModel() 完成依赖注入。 |
| `orbit_mvi` | [Orbit MVI Compose](https://github.com/orbit-mvi/orbit-mvi) | `org.orbit-mvi:orbit-compose:12.0.1` | ✅ | ✅ | 优雅分离持久 UiState 与一次性 SideEffect（Toast/导航），杜绝屏幕旋转重复弹窗 Bug。 |
| `circuit` | [Slack Circuit](https://github.com/slackhq/circuit) | `com.slack.circuit:circuit-foundation:0.39.0` | ✅ | ✅ | Slack 开源的 Compose-first 架构：用 @Composable Presenter 驱动状态，极易测试且天然跨平台。 |
| `molecule` | [Cash App Molecule](https://github.com/cashapp/molecule) | `app.cash.molecule:molecule-runtime:2.2.0` | ✅ | ✅ | 告别复杂 Flow combine 地狱：直接用熟悉的 remember / LaunchedEffect 写出丝滑响应式 StateFlow。 |
| `immutable_collections` | [Kotlinx Immutable Collections](https://github.com/Kotlin/kotlinx.collections.immutable) | `org.jetbrains.kotlinx:kotlinx-collections-immutable:0.5.2` | ✅ | ✅ | 把 UiState 里的 List 换成 ImmutableList，Compose 编译器直接判定稳定跳过无谓重组，滑动稳跑 120fps。 |

### 网络请求、序列化与离线持久化库（Networking, Serialization & Offline Storage · 6）

| ID | 开源库 | 2026 验证坐标 | 16KB 安全 | KMP | 核心能力 |
| :--- | :--- | :--- | :---: | :---: | :--- |
| `ktor_client` | [Ktor Client (OkHttp + JSON)](https://github.com/ktorio/ktor) | `io.ktor:ktor-client-okhttp:3.4.4` | ✅ | ✅ | JetBrains 官方协程网络引擎，原生内置 SSE（Server-Sent Events）与 WebSocket，调用大模型 API 体验极佳。 |
| `okhttp5` | [OkHttp 5](https://github.com/square/okhttp) | `com.squareup.okhttp3:okhttp:5.5.1` | ✅ | ✅ | Android 网络层基石 5.x Kotlin 原生重构版，支持连接池复用、透明压缩与拦截器链路。 |
| `retrofit3` | [Retrofit 3](https://github.com/square/retrofit) | `com.squareup.retrofit2:retrofit:3.0.0` | ✅ | Android | 经典声明式 HTTP API 框架 3.0 稳定版，配合 kotlinx-serialization 转换器彻底摆脱 Gson R8 崩溃。 |
| `kotlinx_serialization` | [Kotlinx Serialization JSON](https://github.com/Kotlin/kotlinx.serialization) | `org.jetbrains.kotlinx:kotlinx-serialization-json:1.13.0` | ✅ | ✅ | 编译期生成解析代码、无反射开销、严格尊重 Kotlin 空安全默认值，彻底替代容易在 Release 混淆崩盘的 Gson。 |
| `room` | [AndroidX Room Database](https://github.com/androidx/androidx) | `androidx.room:room-runtime:2.8.5` | ✅ | ✅ | 离线优先 App 标配：编译期 SQL 校验 + 响应式 Flow 自动推 UI 更新 + 支持 KSP（严禁再装旧 kapt）。 |
| `datastore` | [AndroidX DataStore Preferences](https://github.com/androidx/androidx) | `androidx.datastore:datastore-preferences:1.3.0` | ✅ | ✅ | 彻底替代阻塞主线程导致 ANR 的 SharedPreferences，基于协程与 Flow 原子写入用户设置与开关状态。 |

### 端侧 AI、开源地图、生物识别与系统能力库（On-Device AI, Maps, Biometrics & System · 6）

| ID | 开源库 | 2026 验证坐标 | 16KB 安全 | KMP | 核心能力 |
| :--- | :--- | :--- | :---: | :---: | :--- |
| `litert` | [Google LiteRT (On-Device AI)](https://github.com/google-ai-edge/LiteRT) | `com.google.ai.edge.litert:litert:2.4.0` | ✅ | Android | TFLite 继任者，原生 16KB 对齐并支持高通/天玑 NPU 与 GPU 硬件加速，毫秒级运行图像分类/语音/OCR 模型。 |
| `mediapipe_genai` | [MediaPipe LLM Inference (GenAI)](https://github.com/google-ai-edge/mediapipe) | `com.google.mediapipe:tasks-genai:0.10.35` | ✅ | Android | 让 Gemma / Qwen 等端侧小参数模型直接在手机 GPU 上完全离线流式生成，零云端延迟零隐私外泄。 |
| `maplibre` | [MapLibre Native Android](https://github.com/maplibre/maplibre-native) | `org.maplibre.gl:android-sdk:13.8.0` | ✅ | Android | 完全开源无商业账单陷阱的 Vulkan 硬件加速矢量地图，支持离线瓦片、运动轨迹绘制与自定义风格。 |
| `biometric` | [AndroidX Biometric](https://github.com/androidx/androidx) | `androidx.biometric:biometric:1.4.0` | ✅ | Android | 给日记、密码箱、记账本快速接入系统原生指纹/人脸/锁屏密码二次验证。 |
| `workmanager` | [AndroidX WorkManager](https://github.com/androidx/androidx) | `androidx.work:work-runtime-ktx:2.12.0` | ✅ | Android | Android 14–17 后台收紧后的官方唯一推荐持久化调度引擎，自动适配省电策略与重启续跑。 |
| `accompanist_permissions` | [Accompanist Permissions](https://github.com/google/accompanist) | `com.google.accompanist:accompanist-permissions:0.37.3` | ✅ | Android | 优雅封装相机、麦克风、通知等运行时权限与拒权说明引导弹窗，零 Activity 回调样板代码。 |

### 启动加速、内存泄漏检测与测试库（Baseline Profiles, Leak Detection & Testing · 3）

| ID | 开源库 | 2026 验证坐标 | 16KB 安全 | KMP | 核心能力 |
| :--- | :--- | :--- | :---: | :---: | :--- |
| `profileinstaller` | [AndroidX ProfileInstaller](https://github.com/androidx/androidx) | `androidx.profileinstaller:profileinstaller:1.4.1` | ✅ | Android | 在后台预编译 Compose 热点代码，冷启动提速 25–40%，彻底消除首次滑动掉帧卡顿。 |
| `leakcanary` | [LeakCanary (Debug Only)](https://github.com/square/leakcanary) | `com.squareup.leakcanary:leakcanary-android:2.14` | ✅ | Android | 仅打入 Debug 包零上线负担：开发期自动揪出泄漏的 Activity、ViewModel、音频句柄与监听器。 |
| `turbine` | [Cash App Turbine](https://github.com/cashapp/turbine) | `app.cash.turbine:turbine:1.2.1` | ✅ | ✅ | 几行代码精准断言 ViewModel 的 StateFlow / SharedFlow 状态流转，彻底告别脆弱假单测。 |
