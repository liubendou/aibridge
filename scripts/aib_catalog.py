#!/usr/bin/env python3
"""
aib_catalog.py - 2026 Curated Android/Compose Open-Source Library Arsenal & Auto-Injector (AIBridge v3.5.0)
Provides 60+ verified 2026 libraries across 11 domains (UI Design, Animation, Visual FX/Glass/Particles,
Micro-Interactions/Haptics, Audio/Waveforms/DSP/Offline ASR, Vision/CameraX, Charts/Markdown/RichEditor,
Navigation 3/DI/MVI, Network/Storage, On-Device AI/Maps, Perf/QA) plus 8 one-click preset packs,
idempotent Gradle Version Catalog + ProGuard patching, runnable Kotlin starter kits, and legacy migration audits.

Usage:
  python3 scripts/aib_catalog.py list --category audio_media --json --yes
  python3 scripts/aib_catalog.py search --query "毛玻璃 音频 微交互" --json --yes
  python3 scripts/aib_catalog.py recommend --prompt "带毛玻璃、粒子礼花和音频波形的播客 App" --json --yes
  python3 scripts/aib_catalog.py install --project ./MyApp --packs ui_delight,micro_ux,audio_pro --json --yes
  python3 scripts/aib_catalog.py inspect --project ./MyApp --json --yes
  python3 scripts/aib_catalog.py export-doc --out docs/OSS_LIBRARY_ARSENAL.md --yes
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

try:
    from aibridge._common import load_script_module, resolve_data_file
except ImportError:
    _ROOT = str(Path(__file__).resolve().parent.parent)
    if _ROOT not in sys.path:
        sys.path.insert(0, _ROOT)
    from aibridge._common import load_script_module, resolve_data_file

SCRIPT_DIR = Path(__file__).resolve().parent
ROOT = SCRIPT_DIR.parent
CATALOG_PATH = resolve_data_file("data", "oss_catalog.json")
aib_assets = load_script_module("aib_assets", __package__, __file__)


def load_catalog() -> dict:
    path = resolve_data_file("data", "oss_catalog.json")
    return json.loads(path.read_text(encoding="utf-8"))


def _camel_version_key(alias: str) -> str:
    parts = [p for p in re.split(r"[^a-zA-Z0-9]+", alias) if p]
    if not parts:
        return "libVer"
    return parts[0].lower() + "".join(p[:1].upper() + p[1:] for p in parts[1:])


def _gradle_accessor(alias: str) -> str:
    return alias.replace("-", ".")


def _detect_package_name(project_dir: Path) -> str:
    app_gradle = project_dir / "app" / "build.gradle.kts"
    if app_gradle.is_file():
        txt = app_gradle.read_text(encoding="utf-8", errors="ignore")
        m = re.search(r'namespace\s*=\s*"([^"]+)"', txt)
        if m:
            return m.group(1)
        m = re.search(r'applicationId\s*=\s*"([^"]+)"', txt)
        if m:
            return m.group(1)
    return ""


def _render_starter_template(tpl_id: str, package_name: str) -> tuple[str, str]:
    """Return (relative_path_under_java_pkg, kotlin_source) for runnable 100/100 audited starter helpers."""
    if tpl_id == "micro_motion":
        return (
            "ui/motion/MicroMotion.kt",
            f"""package {package_name}.ui.motion

import android.os.Build
import android.view.HapticFeedbackConstants
import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.Spring
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.spring
import androidx.compose.foundation.gestures.awaitFirstDown
import androidx.compose.foundation.gestures.waitForUpOrCancellation
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.platform.LocalView

enum class HapticPreset {{
    Tap,
    Confirm,
    Reject,
    Tick,
}}

@Composable
fun rememberHapticTrigger(): (HapticPreset) -> Unit {{
    val view = LocalView.current
    val composeHaptic = LocalHapticFeedback.current
    return remember(view, composeHaptic) {{
        {{ preset ->
            when (preset) {{
                HapticPreset.Tap -> view.performHapticFeedback(HapticFeedbackConstants.KEYBOARD_TAP)
                HapticPreset.Tick -> view.performHapticFeedback(HapticFeedbackConstants.CLOCK_TICK)
                HapticPreset.Confirm -> {{
                    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {{
                        view.performHapticFeedback(HapticFeedbackConstants.CONFIRM)
                    }} else {{
                        composeHaptic.performHapticFeedback(HapticFeedbackType.LongPress)
                    }}
                }}
                HapticPreset.Reject -> {{
                    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {{
                        view.performHapticFeedback(HapticFeedbackConstants.REJECT)
                    }} else {{
                        composeHaptic.performHapticFeedback(HapticFeedbackType.LongPress)
                    }}
                }}
            }}
        }}
    }}
}}

/**
 * Tactile spring press-scale micro-interaction (0.96f bounce + subtle haptic tap).
 */
@Composable
fun Modifier.pressBounce(
    pressedScale: Float = 0.96f,
    enableHaptic: Boolean = true,
): Modifier {{
    var pressed by remember {{ mutableStateOf(false) }}
    val view = LocalView.current
    val scale by animateFloatAsState(
        targetValue = if (pressed) pressedScale else 1f,
        animationSpec = spring(
            dampingRatio = Spring.DampingRatioMediumBouncy,
            stiffness = Spring.StiffnessMedium,
        ),
        label = "pressBounceScale",
    )
    return this
        .graphicsLayer {{
            scaleX = scale
            scaleY = scale
        }}
        .pointerInput(enableHaptic) {{
            while (true) {{
                awaitPointerEventScope {{
                    awaitFirstDown(requireUnconsumed = false)
                    pressed = true
                    if (enableHaptic) {{
                        view.performHapticFeedback(HapticFeedbackConstants.KEYBOARD_TAP)
                    }}
                    waitForUpOrCancellation()
                    pressed = false
                }}
            }}
        }}
}}

/**
 * Subtle horizontal spring shake triggered whenever [triggerKey] increments (e.g., invalid input).
 */
@Composable
fun Modifier.shakeOnTrigger(triggerKey: Int): Modifier {{
    val offsetX = remember {{ Animatable(0f) }}
    LaunchedEffect(triggerKey) {{
        if (triggerKey > 0) {{
            for (target in floatArrayOf(-14f, 14f, -10f, 10f, -5f, 0f)) {{
                offsetX.animateTo(
                    targetValue = target,
                    animationSpec = spring(stiffness = Spring.StiffnessHigh),
                )
            }}
        }}
    }}
    return this.graphicsLayer {{ translationX = offsetX.value }}
}}
""",
        )

    if tpl_id == "ui_sound_engine":
        return (
            "core/audio/UiSoundEngine.kt",
            f"""package {package_name}.core.audio

import android.content.Context
import android.media.AudioAttributes
import android.media.SoundPool
import androidx.annotation.RawRes
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.remember
import androidx.compose.ui.platform.LocalContext

/**
 * Lifecycle-safe micro-SFX audio engine built on SoundPool (USAGE_ASSISTANCE_SONIFICATION).
 * Always pair with [rememberUiSoundEngine] or call [release] in onCleared/onDestroy.
 */
class UiSoundEngine(
    context: Context,
    maxStreams: Int = 4,
) {{
    private val appContext: Context = context.applicationContext
    private val stateLock = Any()
    private val soundPool: SoundPool = SoundPool.Builder()
        .setMaxStreams(maxStreams)
        .setAudioAttributes(
            AudioAttributes.Builder()
                .setUsage(AudioAttributes.USAGE_ASSISTANCE_SONIFICATION)
                .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION)
                .build(),
        )
        .build()

    private val loadedIds = HashMap<Int, Int>()
    private val readyIds = HashSet<Int>()
    private val pendingPlay = HashMap<Int, Pair<Float, Float>>()

    @Volatile
    var muted: Boolean = false

    @Volatile
    private var released: Boolean = false

    init {{
        soundPool.setOnLoadCompleteListener {{ pool, sampleId, status ->
            if (status != 0 || released) return@setOnLoadCompleteListener
            val pending = synchronized(stateLock) {{
                if (released) return@setOnLoadCompleteListener
                readyIds.add(sampleId)
                pendingPlay.remove(sampleId)
            }}
            if (pending != null && !muted) {{
                pool.play(sampleId, pending.first, pending.first, 1, 0, pending.second)
            }}
        }}
    }}

    fun preload(@RawRes resId: Int) {{
        if (released) return
        synchronized(stateLock) {{
            if (!released && !loadedIds.containsKey(resId)) {{
                loadedIds[resId] = soundPool.load(appContext, resId, 1)
            }}
        }}
    }}

    fun play(@RawRes resId: Int, volume: Float = 0.7f, rate: Float = 1.0f) {{
        if (muted || released) return
        val clampedVol = volume.coerceIn(0f, 1f)
        val clampedRate = rate.coerceIn(0.5f, 2.0f)
        val readySampleId = synchronized(stateLock) {{
            if (released) return
            val sid = loadedIds[resId]
            if (sid != null && readyIds.contains(sid)) {{
                sid
            }} else {{
                val newId = sid ?: soundPool.load(appContext, resId, 1).also {{
                    loadedIds[resId] = it
                }}
                pendingPlay[newId] = clampedVol to clampedRate
                null
            }}
        }}
        if (readySampleId != null) {{
            soundPool.play(readySampleId, clampedVol, clampedVol, 1, 0, clampedRate)
        }}
    }}

    fun release() {{
        synchronized(stateLock) {{
            if (released) return
            released = true
            loadedIds.clear()
            readyIds.clear()
            pendingPlay.clear()
        }}
        soundPool.release()
    }}
}}

@Composable
fun rememberUiSoundEngine(): UiSoundEngine {{
    val appContext = LocalContext.current.applicationContext
    val engine = remember(appContext) {{ UiSoundEngine(appContext) }}
    DisposableEffect(engine) {{
        onDispose {{ engine.release() }}
    }}
    return engine
}}
""",
        )

    if tpl_id == "expressive_tokens":
        return (
            "ui/theme/ExpressiveTokens.kt",
            f"""package {package_name}.ui.theme

import androidx.compose.animation.core.Spring
import androidx.compose.animation.core.SpringSpec
import androidx.compose.animation.core.spring
import androidx.compose.ui.unit.dp

/**
 * Material 3 Expressive-inspired physics motion & shape tokens for cohesive visual polish.
 */
object ExpressiveMotion {{
    fun <T> spatialFast(): SpringSpec<T> = spring(
        dampingRatio = 0.8f,
        stiffness = 700f,
    )

    fun <T> spatialDefault(): SpringSpec<T> = spring(
        dampingRatio = 0.75f,
        stiffness = 380f,
    )

    fun <T> spatialBouncy(): SpringSpec<T> = spring(
        dampingRatio = Spring.DampingRatioMediumBouncy,
        stiffness = Spring.StiffnessMediumLow,
    )

    fun <T> effectsFast(): SpringSpec<T> = spring(
        dampingRatio = Spring.DampingRatioNoBouncy,
        stiffness = 1200f,
    )
}}

object ExpressiveShapeTokens {{
    val RadiusCard = 24.dp
    val RadiusSheet = 28.dp
    val RadiusButton = 18.dp
    val RadiusPill = 999.dp
}}
""",
        )

    raise ValueError(f"Unknown starter template: {tpl_id}")


def list_libraries(category: str = "", query: str = "", kmp_only: bool = False, safe_16kb_only: bool = False, ecosystem: str = "") -> dict:
    cat = load_catalog()
    libs = cat["libraries"]
    q_tokens = [tok.strip().lower() for tok in re.split(r"[\s,，、/+]+", query) if tok.strip()] if query else []

    if ecosystem == "kmp":
        kmp_only = True
        ecosystem = ""
    out = []
    for lib in libs:
        if ecosystem and lib.get("ecosystem", "android") != ecosystem:
            continue
        if category and lib["category"] != category:
            continue
        if kmp_only and not lib.get("kmp_ready"):
            continue
        if safe_16kb_only and not lib.get("page_16kb_safe"):
            continue
        if q_tokens:
            hay = " ".join([
                lib["id"],
                lib["name"],
                lib["zh_name"],
                lib["category"],
                lib["summary_zh"],
                lib["summary_en"],
                " ".join(lib.get("tags", [])),
            ]).lower()
            score = sum(2 if tok in lib["id"] or tok in " ".join(lib.get("tags", [])).lower() else (1 if tok in hay else 0) for tok in q_tokens)
            if score == 0:
                continue
            item = dict(lib)
            item["_score"] = score
            out.append(item)
        else:
            out.append(lib)

    if q_tokens:
        out.sort(key=lambda x: (-x["_score"], x["id"]))
        for item in out:
            item.pop("_score", None)

    return {
        "ok": True,
        "catalog_version": cat["catalog_version"],
        "total_catalog_libraries": len(libs),
        "matched_count": len(out),
        "categories": cat["categories"],
        "presets": {k: {"name_zh": v["name_zh"], "name_en": v["name_en"], "libs": v["libs"]} for k, v in cat["presets"].items()},
        "libraries": out,
    }


def _keyword_matches(kw: str, text: str) -> bool:
    """Use word boundaries for short ASCII keywords so 'ui'/'ai'/'fx'/'ios' do not match 'build'/'paint'/'audio'."""
    if kw.isascii() and len(kw) <= 3 and kw.isalnum():
        return re.search(rf"\b{re.escape(kw)}\b", text) is not None
    return kw in text


def recommend_for_prompt(prompt: str, max_libs: int = 12) -> dict:
    cat = load_catalog()
    text = prompt.lower()

    pack_keywords = {
        "ui_delight": ["ui", "毛玻璃", "磨砂", "质感", "苹果", "好看", "漂亮", "精致", "超椭圆", "图标", "配色", "glass", "blur", "frosted", "polish", "design", "icon", "toast"],
        "motion_fx": ["动画", "动效", "粒子", "礼花", "骨架", "特效", "变形", "过渡", "lottie", "rive", "confetti", "shimmer", "animation", "motion", "fx", "shader", "液态玻璃"],
        "micro_ux": ["微交互", "微动作", "手感", "震动", "触觉", "拖拽", "排序", "侧滑", "弹性", "物理", "丝滑", "micro", "haptic", "spring", "drag", "swipe", "gesture"],
        "audio_pro": ["音频", "音乐", "播客", "声音", "音效", "波形", "录音", "语音", "听写", "播放", "电台", "节拍", "audio", "music", "podcast", "sound", "sfx", "waveform", "voice", "speech", "media"],
        "ai_chat": ["ai", "大模型", "聊天", "对话", "markdown", "流式", "助手", "智能", "chat", "llm", "agent", "sse"],
        "data_pro": ["记账", "图表", "统计", "日历", "打卡", "习惯", "记录", "离线", "数据库", "提醒", "chart", "calendar", "habit", "tracker", "offline", "room", "stats"],
        "media_camera": ["相机", "拍照", "相册", "大图", "缩放", "扫码", "二维码", "camera", "photo", "gallery", "zoom", "qr", "barcode"],
        "perf_qa": ["性能", "优化", "启动", "内存", "泄漏", "单测", "上线", "发布", "perf", "startup", "leak", "test", "release"],
        "kmp_pro": ["kmp", "cmp", "ios", "跨平台", "桌面", "multiplatform", "cupertino", "sqldelight"],
        "security_obs": ["加密", "安全", "指纹", "人脸", "崩溃", "监控", "日志", "sentry", "tink", "security", "crypto", "passkey"],
    }

    pack_scores = []
    for pid, kws in pack_keywords.items():
        hits = [kw for kw in kws if _keyword_matches(kw, text)]
        if hits:
            pack_scores.append((len(hits), pid, hits))
    pack_scores.sort(key=lambda x: (-x[0], x[1]))

    if not pack_scores:
        # Sensible modern default for any new Android app
        recommended_packs = ["ui_delight", "micro_ux", "perf_qa"]
    else:
        recommended_packs = [pid for _, pid, _ in pack_scores[:4]]

    # Also score individual libraries directly against prompt
    lib_scores = []
    for lib in cat["libraries"]:
        score = 0
        for tag in lib.get("tags", []):
            if _keyword_matches(tag.lower(), text):
                score += 3
        if lib["id"].replace("_", " ") in text or lib["name"].lower() in text:
            score += 5
        for pid in recommended_packs:
            if lib["id"] in cat["presets"][pid]["libs"]:
                score += 2
        if score > 0:
            lib_scores.append((score, lib))
    lib_scores.sort(key=lambda x: (-x[0], x[1]["id"]))

    top_libs = [
        {
            "id": lib["id"],
            "name": lib["name"],
            "zh_name": lib["zh_name"],
            "category": lib["category"],
            "artifacts": [f"{a['group']}:{a['name']}:{a['version']}" if a["version"] else f"{a['group']}:{a['name']} (BOM)" for a in lib["artifacts"]],
            "summary_zh": lib["summary_zh"],
            "page_16kb_safe": lib["page_16kb_safe"],
        }
        for _, lib in lib_scores[:max_libs]
    ]

    return {
        "ok": True,
        "prompt": prompt,
        "recommended_packs": [
            {
                "id": pid,
                "name_zh": cat["presets"][pid]["name_zh"],
                "description_zh": cat["presets"][pid]["description_zh"],
                "libs": cat["presets"][pid]["libs"],
            }
            for pid in recommended_packs
        ],
        "recommended_libraries": top_libs,
        "quick_scaffold_flag": f"--packs {','.join(recommended_packs)}",
    }


def _insert_into_toml_section(toml_text: str, section: str, lines_to_add: list[str]) -> tuple[str, int]:
    """Insert `key = value` lines into `[section]`, deduplicating strictly within that section."""
    if not lines_to_add:
        return toml_text, 0
    sec_re = re.compile(rf"(?m)^\[{re.escape(section)}\]\s*$")
    m = sec_re.search(toml_text)
    if m is None:
        seen_new: set[str] = set()
        filtered = []
        for ln in lines_to_add:
            key = ln.split("=", 1)[0].strip()
            if key not in seen_new:
                filtered.append(ln)
                seen_new.add(key)
        if not filtered:
            return toml_text, 0
        sep = "\n" if toml_text.endswith("\n") or not toml_text else "\n\n"
        return toml_text + f"{sep}[{section}]\n" + "\n".join(filtered) + "\n", len(filtered)

    body_start = m.end()
    next_sec = re.search(r"(?m)^\[[A-Za-z0-9_.\"-]+\]\s*$", toml_text[body_start:])
    body_end = body_start + next_sec.start() if next_sec else len(toml_text)
    section_body = toml_text[body_start:body_end]

    existing_keys = set(re.findall(r"(?m)^\s*([A-Za-z0-9_.-]+)\s*=", section_body))
    filtered = []
    for ln in lines_to_add:
        key = ln.split("=", 1)[0].strip()
        if key not in existing_keys:
            filtered.append(ln)
            existing_keys.add(key)
    if not filtered:
        return toml_text, 0

    block = "\n".join(filtered) + "\n"
    if next_sec:
        prefix = toml_text[:body_end].rstrip("\n") + "\n"
        suffix = "\n" + toml_text[body_end:].lstrip("\n")
        return prefix + block + suffix, len(filtered)
    return toml_text.rstrip("\n") + "\n" + block, len(filtered)


def _insert_gradle_plugins(gradle_txt: str, plugin_lines: list[str]) -> tuple[str, int]:
    """Insert `alias(libs.plugins.*)` lines before the closing brace of the top-level `plugins { ... }` block."""
    if not plugin_lines:
        return gradle_txt, 0
    missing = [ln for ln in plugin_lines if ln.strip() not in gradle_txt]
    if not missing:
        return gradle_txt, 0
    m = re.search(r"(?m)^plugins\s*\{", gradle_txt)
    if not m:
        return gradle_txt, 0
    depth = 1
    i = m.end()
    n = len(gradle_txt)
    while i < n and depth > 0:
        if gradle_txt[i] == "{":
            depth += 1
        elif gradle_txt[i] == "}":
            depth -= 1
            if depth == 0:
                break
        i += 1
    if depth != 0:
        return gradle_txt, 0
    before = gradle_txt[:i]
    if before and not before.endswith("\n"):
        before += "\n"
    return before + "\n".join(missing) + "\n" + gradle_txt[i:], len(missing)


def _derive_plugin_requirements(lib: dict, project_kotlin_ver: str) -> tuple[list[dict], list[dict], list[str]]:
    """Return (required_plugins, extra_artifacts, setup_notes) for a library, merging catalog & built-in rules."""
    lid = lib["id"]
    primary_ver = lib["artifacts"][0].get("version", "") if lib.get("artifacts") else ""
    plugins: list[dict] = list(lib.get("required_plugins") or [])
    extra_arts: list[dict] = list(lib.get("required_compiler_artifacts") or [])
    notes: list[str] = list(lib.get("setup_notes") or [])
    seen_ids = {p["id"] for p in plugins if "id" in p}

    if lid == "room":
        if "com.google.devtools.ksp" not in seen_ids:
            ksp_ver = "2.2.10-2.0.2"
            plugins.append({"alias": "ksp", "id": "com.google.devtools.ksp", "version": ksp_ver, "version_key": "ksp"})
            if project_kotlin_ver and project_kotlin_ver != "2.2.10":
                notes.append(f"room: KSP plugin defaulted to {ksp_ver}; align KSP version with your project kotlin = {project_kotlin_ver}.")
        if primary_ver:
            extra_arts.append({"alias": "androidx-room-compiler", "group": "androidx.room", "name": "room-compiler", "version": primary_ver, "config": "ksp"})
    elif lid in ("kotlinx_serialization", "ktor_client", "navigation3", "decompose"):
        if "org.jetbrains.kotlin.plugin.serialization" not in seen_ids:
            plugins.append({"alias": "kotlin-serialization", "id": "org.jetbrains.kotlin.plugin.serialization", "version_ref": "kotlin"})
    elif lid == "sqldelight" and primary_ver:
        if "app.cash.sqldelight" not in seen_ids:
            plugins.append({"alias": "sqldelight", "id": "app.cash.sqldelight", "version": primary_ver, "version_key": "sqldelight"})
        notes.append("sqldelight: add a `sqldelight { databases { create(\"AppDatabase\") { packageName.set(...) } } }` block in your module build.gradle.kts.")
    elif lid == "paparazzi" and primary_ver:
        if "app.cash.paparazzi" not in seen_ids:
            plugins.append({"alias": "paparazzi", "id": "app.cash.paparazzi", "version": primary_ver, "version_key": "paparazzi"})
    elif lid == "roborazzi" and primary_ver:
        if "io.github.takahirom.roborazzi" not in seen_ids:
            plugins.append({"alias": "roborazzi", "id": "io.github.takahirom.roborazzi", "version": primary_ver, "version_key": "roborazzi"})
        notes.append("roborazzi: configure Robolectric (`testOptions.unitTests.isIncludeAndroidResources = true`) before recording snapshots.")
    elif lid == "oboe":
        notes.append("oboe: C++ NDK audio library — enable `buildFeatures { prefab = true }` and link `oboe::oboe` in CMakeLists.txt.")
    elif lid == "camerax_compose":
        notes.append("camerax_compose: declare `<uses-permission android:name=\"android.permission.CAMERA\" />` and request it at runtime.")
    elif lid == "sentry_android":
        notes.append("sentry_android: supply your Sentry DSN via manifest placeholder or `SentryAndroid.init` after user privacy consent.")

    return plugins, extra_arts, notes


def _insert_gradle_dependencies(gradle_txt: str, new_deps: list[str]) -> tuple[str, int]:
    """Insert dependency lines before the matching closing brace of the top-level `dependencies { ... }` block."""
    m = re.search(r"(?m)^dependencies\s*\{", gradle_txt)
    if not m:
        return gradle_txt, 0
    depth = 1
    i = m.end()
    n = len(gradle_txt)
    while i < n and depth > 0:
        ch = gradle_txt[i]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                break
        i += 1
    if depth != 0:
        return gradle_txt, 0
    before = gradle_txt[:i]
    if before and not before.endswith("\n"):
        before += "\n"
    insert_block = "\n".join(new_deps) + "\n"
    return before + insert_block + gradle_txt[i:], len(new_deps)


def _resolve_module_gradle(project_dir: Path, module: str = "") -> tuple[str, Path]:
    """Locate target Gradle module build.gradle.kts (supports app, composeApp, shared, or explicit --module)."""
    candidates = [module.strip().lstrip(":").replace(":", "/")] if module.strip() else ["app", "composeApp", "shared"]
    for rel_mod in candidates:
        p = project_dir / rel_mod / "build.gradle.kts"
        if p.is_file():
            return rel_mod, p
    fallback = candidates[0] if candidates else "app"
    return fallback, project_dir / fallback / "build.gradle.kts"


def install_into_project(
    project_dir: Path,
    packs: list[str] | None = None,
    libs: list[str] | None = None,
    write_starters: bool = True,
    module: str = "",
) -> dict:
    cat = load_catalog()
    lib_map = {item["id"]: item for item in cat["libraries"]}
    preset_map = cat["presets"]

    chosen_lib_ids: list[str] = []
    chosen_templates: list[str] = []
    unknown: list[str] = []

    for pid in (packs or []):
        pid = pid.strip()
        if not pid:
            continue
        if pid not in preset_map:
            unknown.append(f"pack:{pid}")
            continue
        for lid in preset_map[pid]["libs"]:
            if lid not in chosen_lib_ids:
                chosen_lib_ids.append(lid)
        for tid in preset_map[pid].get("starter_templates", []):
            if tid not in chosen_templates:
                chosen_templates.append(tid)

    for lid in (libs or []):
        lid = lid.strip()
        if not lid:
            continue
        if lid not in lib_map:
            unknown.append(f"lib:{lid}")
            continue
        if lid not in chosen_lib_ids:
            chosen_lib_ids.append(lid)

    if unknown:
        return {"ok": False, "error": f"Unknown pack/lib ids: {', '.join(unknown)}", "valid_packs": sorted(preset_map), "valid_libs_count": len(lib_map)}
    if not chosen_lib_ids:
        return {"ok": False, "error": "Specify at least one pack or lib to install."}

    android_lib_ids = [lid for lid in chosen_lib_ids if lib_map[lid].get("ecosystem", "android") != "flutter"]
    flutter_lib_ids = [lid for lid in chosen_lib_ids if lib_map[lid].get("ecosystem", "android") == "flutter"]

    flutter_pub_pkgs = [lib_map[lid]["artifacts"][0]["name"] for lid in flutter_lib_ids]
    flutter_pub_cmd = f"flutter pub add {' '.join(flutter_pub_pkgs)}" if flutter_pub_pkgs else ""

    if not android_lib_ids and flutter_lib_ids:
        return {
            "ok": True,
            "project_dir": str(project_dir),
            "ecosystem": "flutter",
            "installed_packs": [],
            "installed_libraries": [],
            "flutter_libraries": flutter_lib_ids,
            "manual_step_required": True,
            "flutter_pub_add_cmd": flutter_pub_cmd,
            "note": "pubspec.yaml is not edited automatically; run flutter_pub_add_cmd inside your Flutter project.",
        }

    toml_path = project_dir / "gradle" / "libs.versions.toml"
    root_gradle_path = project_dir / "build.gradle.kts"
    mod_name, app_gradle_path = _resolve_module_gradle(project_dir, module)
    proguard_path = project_dir / mod_name / "proguard-rules.pro"
    settings_path = project_dir / "settings.gradle.kts"

    if not toml_path.is_file() or not app_gradle_path.is_file():
        return {"ok": False, "error": f"Target '{project_dir}' missing gradle/libs.versions.toml or {mod_name}/build.gradle.kts"}

    toml_txt = toml_path.read_text(encoding="utf-8")
    m_kver = re.search(r'(?m)^\s*kotlin\s*=\s*"([^"]+)"', toml_txt)
    project_kotlin_ver = m_kver.group(1) if m_kver else ""

    version_lines: list[str] = []
    library_lines: list[str] = []
    plugin_toml_lines: list[str] = []
    root_plugin_lines: list[str] = []
    mod_plugin_lines: list[str] = []
    dep_lines: list[str] = []
    proguard_rules: list[str] = []
    setup_notes: list[str] = []
    seen_plugin_ids: set[str] = set()
    needs_jitpack = False
    warnings_16kb: list[str] = []

    for lid in android_lib_ids:
        lib = lib_map[lid]
        if lib.get("maven_repo") == "jitpack":
            needs_jitpack = True
        if not lib.get("page_16kb_safe", True):
            warnings_16kb.append(f"{lid}: verify native .so 16KB alignment via aib_apk_audit before Play upload")
        req_plugins, extra_arts, lib_notes = _derive_plugin_requirements(lib, project_kotlin_ver)
        for note in lib_notes:
            if note not in setup_notes:
                setup_notes.append(note)
        for pl in req_plugins:
            pl_id = pl["id"]
            if pl_id in seen_plugin_ids:
                continue
            seen_plugin_ids.add(pl_id)
            pl_alias = pl["alias"]
            pl_acc = _gradle_accessor(pl_alias)
            if pl.get("version_ref"):
                plugin_toml_lines.append(f'{pl_alias} = {{ id = "{pl_id}", version.ref = "{pl["version_ref"]}" }}')
            elif pl.get("version"):
                pvkey = pl.get("version_key") or _camel_version_key(pl_alias)
                version_lines.append(f'{pvkey} = "{pl["version"]}"')
                plugin_toml_lines.append(f'{pl_alias} = {{ id = "{pl_id}", version.ref = "{pvkey}" }}')
            root_plugin_lines.append(f"    alias(libs.plugins.{pl_acc}) apply false")
            mod_plugin_lines.append(f"    alias(libs.plugins.{pl_acc})")
        for art in list(lib["artifacts"]) + extra_arts:
            alias = art["alias"]
            ver = art.get("version", "")
            cfg = art.get("config", "implementation")
            if ver:
                vkey = _camel_version_key(alias)
                version_lines.append(f'{vkey} = "{ver}"')
                library_lines.append(f'{alias} = {{ group = "{art["group"]}", name = "{art["name"]}", version.ref = "{vkey}" }}')
            else:
                library_lines.append(f'{alias} = {{ group = "{art["group"]}", name = "{art["name"]}" }}')
            dep_lines.append(f"    {cfg}(libs.{_gradle_accessor(alias)})")
        for r in lib.get("proguard_rules", []):
            if r not in proguard_rules:
                proguard_rules.append(r)

    # 1. Patch gradle/libs.versions.toml ([versions], [libraries], [plugins])
    toml_txt, added_vers = _insert_into_toml_section(toml_txt, "versions", version_lines)
    toml_txt, added_libs = _insert_into_toml_section(toml_txt, "libraries", library_lines)
    toml_txt, added_plugins_toml = _insert_into_toml_section(toml_txt, "plugins", plugin_toml_lines)
    toml_path.write_text(toml_txt, encoding="utf-8")

    # 1b. Patch root build.gradle.kts plugins block (apply false)
    if root_plugin_lines and root_gradle_path.is_file():
        rtxt = root_gradle_path.read_text(encoding="utf-8")
        rnew, r_added = _insert_gradle_plugins(rtxt, root_plugin_lines)
        if r_added > 0:
            root_gradle_path.write_text(rnew, encoding="utf-8")

    # 2. Patch module build.gradle.kts plugins & dependencies block (brace-balanced)
    gradle_txt = app_gradle_path.read_text(encoding="utf-8")
    added_mod_plugins = 0
    if mod_plugin_lines:
        gradle_txt, added_mod_plugins = _insert_gradle_plugins(gradle_txt, mod_plugin_lines)
        if added_mod_plugins > 0:
            app_gradle_path.write_text(gradle_txt, encoding="utf-8")
    new_deps = [d for d in dep_lines if d.strip() not in gradle_txt]
    added_deps_count = 0
    if new_deps:
        gradle_new, added_deps_count = _insert_gradle_dependencies(gradle_txt, new_deps)
        if added_deps_count > 0:
            app_gradle_path.write_text(gradle_new, encoding="utf-8")
        else:
            warnings_16kb.append(f"Could not locate top-level `dependencies {{ ... }}` block in {mod_name}/build.gradle.kts (KMP modules use `commonMain.dependencies`); add dependencies manually.")

    # 3. Patch settings.gradle.kts if JitPack is needed
    jitpack_added = False
    if needs_jitpack and settings_path.is_file():
        stxt = settings_path.read_text(encoding="utf-8")
        if "jitpack.io" not in stxt:
            stxt_new = re.sub(
                r"(dependencyResolutionManagement\s*\{[\s\S]*?repositories\s*\{[\s\S]*?mavenCentral\(\))",
                r'\1\n        maven { url = uri("https://jitpack.io") }',
                stxt,
                count=1,
            )
            if stxt_new != stxt:
                settings_path.write_text(stxt_new, encoding="utf-8")
                jitpack_added = True

    # 4. Patch app/proguard-rules.pro
    added_rules = 0
    if proguard_rules:
        ptxt = proguard_path.read_text(encoding="utf-8") if proguard_path.is_file() else ""
        missing = [r for r in proguard_rules if r not in ptxt]
        if missing:
            sep = "\n" if ptxt.endswith("\n") or not ptxt else "\n\n"
            ptxt = ptxt + f"{sep}# Added automatically by AIBridge OSS Catalog\n" + "\n".join(missing) + "\n"
            proguard_path.write_text(ptxt, encoding="utf-8")
            added_rules = len(missing)

    # 5. Write runnable starter Kotlin templates, procedural WAV micro-SFX & AGSL shaders if requested (non-destructive)
    generated_files: list[str] = []
    sfx_generated: list[str] = []
    if write_starters and chosen_templates:
        pkg = _detect_package_name(project_dir)
        java_root = project_dir / "app" / "src" / "main" / "java" / Path(*pkg.split(".")) if pkg else None
        for tid in chosen_templates:
            if tid == "micro_sfx_wav":
                sfx_res = aib_assets.generate_sfx_pack(project_dir / "app" / "src" / "main" / "res" / "raw", overwrite=False)
                for sf in sfx_res:
                    if not sf.get("skipped"):
                        sfx_generated.append(f"app/src/main/res/raw/{sf['file']}")
            elif tid == "agsl_shaders" and pkg:
                agsl_res = aib_assets.generate_into_project(project_dir, include_sfx=False, include_shaders=True, overwrite=False)
                if agsl_res.get("agsl_shader_file") and not agsl_res.get("agsl_shader_skipped"):
                    generated_files.append(agsl_res["agsl_shader_file"])
            elif java_root is not None:
                rel_p, code = _render_starter_template(tid, pkg)
                dst = java_root / rel_p
                if not dst.is_file():
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    dst.write_text(code, encoding="utf-8")
                    generated_files.append(dst.relative_to(project_dir).as_posix())

    return {
        "ok": True,
        "project_dir": str(project_dir),
        "module": mod_name,
        "installed_packs": packs or [],
        "installed_libraries": android_lib_ids,
        "flutter_pub_add_cmd": flutter_pub_cmd,
        "added_toml_versions": added_vers,
        "added_toml_libraries": added_libs,
        "added_toml_plugins": added_plugins_toml,
        "added_module_plugins": added_mod_plugins,
        "added_gradle_dependencies": added_deps_count,
        "added_proguard_rules": added_rules,
        "jitpack_repository_added": jitpack_added,
        "generated_starter_files": generated_files,
        "generated_sfx_files": sfx_generated,
        "setup_notes": setup_notes,
        "warnings_16kb": warnings_16kb,
    }


def _artifact_probe_url(repo: str, art: dict) -> str:
    ver = art.get("version", "")
    if not ver:
        return ""
    if repo == "pub.dev":
        return f"https://pub.dev/api/packages/{art['name']}"
    gpath = art["group"].replace(".", "/")
    name = art["name"]
    base = {
        "google": "https://dl.google.com/dl/android/maven2",
        "mavenCentral": "https://repo1.maven.org/maven2",
        "jitpack": "https://jitpack.io",
    }.get(repo, "https://repo1.maven.org/maven2")
    return f"{base}/{gpath}/{name}/{ver}/{name}-{ver}.pom"


def verify_catalog_urls(timeout: float = 8.0, workers: int = 12) -> dict:
    """HEAD-check primary Maven/pub.dev coordinates for all libraries in data/oss_catalog.json."""
    cat = load_catalog()
    tasks = []
    for lib in cat["libraries"]:
        repo = lib.get("maven_repo", "mavenCentral")
        a0 = lib["artifacts"][0]
        url = _artifact_probe_url(repo, a0)
        if url:
            tasks.append((lib["id"], repo, url))

    def _check(item):
        lid, repo, url = item
        last_err = ""
        for attempt in range(2):
            try:
                req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "aib-catalog/3.4.0"})
                with urllib.request.urlopen(req, timeout=timeout) as r:
                    return {"id": lid, "repo": repo, "url": url, "ok": 200 <= r.status < 400, "status": r.status}
            except urllib.error.HTTPError as e:
                return {"id": lid, "repo": repo, "url": url, "ok": False, "status": e.code, "error": str(e)}
            except Exception as e:
                last_err = str(e)
        return {"id": lid, "repo": repo, "url": url, "ok": False, "status": 0, "error": last_err}

    results: list[dict] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
        results = list(ex.map(_check, tasks))
    failed = [r for r in results if not r["ok"]]
    return {
        "ok": len(failed) == 0,
        "checked": len(results),
        "passed": len(results) - len(failed),
        "failed_count": len(failed),
        "failed": failed,
    }


def inspect_project(project_dir: Path) -> dict:
    cat = load_catalog()
    combined = ""
    for rel in ("gradle/libs.versions.toml", "app/build.gradle.kts", "app/build.gradle", "build.gradle.kts"):
        p = project_dir / rel
        if p.is_file():
            combined += "\n" + p.read_text(encoding="utf-8", errors="ignore")

    detected_libs = []
    for lib in cat["libraries"]:
        for art in lib["artifacts"]:
            if art["name"] in combined and art["group"] in combined:
                detected_libs.append(lib["id"])
                break

    legacy_alerts = []
    for mig in cat.get("legacy_migrations", []):
        if mig["pattern"] in combined:
            legacy_alerts.append(mig)

    high_impact_suggestions = []
    if "profileinstaller" not in detected_libs:
        high_impact_suggestions.append({"lib": "profileinstaller", "why": "Add Baseline ProfileInstaller for 25-40% faster cold start & jank-free animations."})
    if "immutable_collections" not in detected_libs:
        high_impact_suggestions.append({"lib": "immutable_collections", "why": "Use ImmutableList in Compose UiState to prevent unnecessary recompositions."})
    if "leakcanary" not in detected_libs:
        high_impact_suggestions.append({"lib": "leakcanary", "why": "Add debugImplementation LeakCanary to auto-catch Activity/ViewModel/audio leaks during dev."})

    return {
        "ok": True,
        "project_dir": str(project_dir),
        "detected_catalog_libraries": detected_libs,
        "legacy_migration_alerts": legacy_alerts,
        "high_impact_suggestions": high_impact_suggestions,
    }


def render_markdown_arsenal() -> str:
    cat = load_catalog()
    cat_map = {c["id"]: c for c in cat["categories"]}
    grouped: dict[str, list[dict]] = {c["id"]: [] for c in cat["categories"]}
    for lib in cat["libraries"]:
        grouped.setdefault(lib["category"], []).append(lib)

    lines = [
        f"# AIBridge 2026 Android 开源库全栈武库（{len(cat['libraries'])} 个精选库 · {len(cat['presets'])} 套一键预设包）",
        "",
        f"> 版本目录：`{cat['catalog_version']}` · 全部支持通过 `aib_oss_catalog` MCP 工具或 `python3 scripts/aib_catalog.py install` 一键无损注入任意 Android 工程（自动补全 `gradle/libs.versions.toml`、`app/build.gradle.kts`、R8 `proguard-rules.pro`、JitPack 按需配置及可运行 Kotlin 微交互/微音效模板）。",
        "",
        f"## 一、{len(cat['presets'])} 套一键组合预设包（开箱即用）",
        "",
        "```bash",
        "# 创建新工程时一键自带 UI 质感 + 动效 + 微交互触觉 + 专业音频包：",
        'python3 scripts/aib_scaffold.py --name MyApp --package com.indie.myapp --out ./MyApp --packs ui_delight,motion_fx,micro_ux,audio_pro --json --yes',
        "",
        "# 或无损注入到任意已有 Android 工程：",
        "python3 scripts/aib_catalog.py install --project ./MyApp --packs ui_delight,micro_ux,audio_pro --json --yes",
        "```",
        "",
        "| 预设包 ID | 名称 | 包含开源库与自动生成模板 |",
        "| :--- | :--- | :--- |",
    ]
    for pid, p in cat["presets"].items():
        lines.append(f"| `{pid}` | **{p['name_zh']}** | {p['description_zh']} |")

    lines.extend(["", f"## 二、{len(cat['categories'])} 大领域 {len(cat['libraries'])} 个 2026 精选开源库清单", ""])
    for cid, cinfo in cat_map.items():
        libs = grouped.get(cid, [])
        if not libs:
            continue
        lines.append(f"### {cinfo['name_zh']}（{cinfo['name_en']} · {len(libs)}）")
        lines.append("")
        lines.append("| ID | 开源库 | 2026 验证坐标 | 16KB 安全 | 生态 | 核心能力 |")
        lines.append("| :--- | :--- | :--- | :---: | :---: | :--- |")
        for lib in libs:
            a0 = lib["artifacts"][0]
            if lib.get("ecosystem") == "flutter":
                coord = f"`{a0['name']}: {a0['version']}` (pub.dev)"
                eco = "Flutter"
            else:
                coord = f"`{a0['group']}:{a0['name']}:{a0['version']}`" if a0["version"] else f"`{a0['group']}:{a0['name']}` (BOM)"
                eco = "KMP/CMP" if lib.get("kmp_ready") else "Android"
            safe = "✅" if lib.get("page_16kb_safe") else "⚠️ 验包"
            lines.append(f"| `{lib['id']}` | [{lib['name']}]({lib['github']}) | {coord} | {safe} | {eco} | {lib['summary_zh']} |")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description="AIBridge 2026 Android OSS Library Arsenal & Auto-Injector")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_list = sub.add_parser("list", help="List curated 2026 Android/KMP/Flutter OSS libraries")
    p_list.add_argument("--category", default="")
    p_list.add_argument("--ecosystem", default="", help="Filter by ecosystem (android or flutter)")
    p_list.add_argument("--kmp-only", action="store_true")
    p_list.add_argument("--safe-16kb-only", action="store_true")
    p_list.add_argument("--json", action="store_true")
    p_list.add_argument("-y", "--yes", "--non-interactive", action="store_true")

    p_search = sub.add_parser("search", help="Search curated libraries by Chinese/English keyword")
    p_search.add_argument("--query", required=True)
    p_search.add_argument("--category", default="")
    p_search.add_argument("--ecosystem", default="", help="Filter by ecosystem (android or flutter)")
    p_search.add_argument("--json", action="store_true")
    p_search.add_argument("-y", "--yes", "--non-interactive", action="store_true")

    p_rec = sub.add_parser("recommend", help="Recommend preset packs & libraries for an app brief")
    p_rec.add_argument("--prompt", required=True)
    p_rec.add_argument("--max-libs", type=int, default=12)
    p_rec.add_argument("--json", action="store_true")
    p_rec.add_argument("-y", "--yes", "--non-interactive", action="store_true")

    p_inst = sub.add_parser("install", help="Idempotently inject packs/libraries, required Gradle plugins & starter Kotlin helpers")
    p_inst.add_argument("--project", required=True)
    p_inst.add_argument("--module", default="", help="Target Gradle module (default: auto-detect app / composeApp / shared)")
    p_inst.add_argument("--packs", default="", help="Comma-separated preset pack IDs")
    p_inst.add_argument("--libs", default="", help="Comma-separated library IDs")
    p_inst.add_argument("--no-starters", action="store_true")
    p_inst.add_argument("--json", action="store_true")
    p_inst.add_argument("-y", "--yes", "--non-interactive", action="store_true")

    p_insp = sub.add_parser("inspect", help="Audit an existing Android project's dependencies & flag legacy libraries")
    p_insp.add_argument("--project", required=True)
    p_insp.add_argument("--json", action="store_true")
    p_insp.add_argument("-y", "--yes", "--non-interactive", action="store_true")

    p_exp = sub.add_parser("export-doc", help="Render docs/OSS_LIBRARY_ARSENAL.md from data/oss_catalog.json")
    p_exp.add_argument("--out", default=str(ROOT / "docs" / "OSS_LIBRARY_ARSENAL.md"))
    p_exp.add_argument("--json", action="store_true")
    p_exp.add_argument("-y", "--yes", "--non-interactive", action="store_true")

    p_ver = sub.add_parser("verify-urls", help="HEAD-check Maven Central / Google Maven / JitPack / pub.dev URLs for all catalog libraries")
    p_ver.add_argument("--timeout", type=float, default=8.0)
    p_ver.add_argument("--json", action="store_true")
    p_ver.add_argument("-y", "--yes", "--non-interactive", action="store_true")

    args = ap.parse_args()
    if args.cmd == "list":
        res = list_libraries(category=args.category, kmp_only=args.kmp_only, safe_16kb_only=args.safe_16kb_only, ecosystem=args.ecosystem)
    elif args.cmd == "search":
        res = list_libraries(category=args.category, query=args.query, ecosystem=args.ecosystem)
    elif args.cmd == "recommend":
        res = recommend_for_prompt(args.prompt, max_libs=args.max_libs)
    elif args.cmd == "install":
        packs = [x.strip() for x in args.packs.split(",") if x.strip()]
        libs = [x.strip() for x in args.libs.split(",") if x.strip()]
        res = install_into_project(
            Path(args.project).expanduser().resolve(),
            packs=packs,
            libs=libs,
            write_starters=not args.no_starters,
            module=args.module,
        )
    elif args.cmd == "inspect":
        res = inspect_project(Path(args.project).expanduser().resolve())
    elif args.cmd == "verify-urls":
        res = verify_catalog_urls(timeout=args.timeout)
    elif args.cmd == "export-doc":
        out_p = Path(args.out).expanduser().resolve()
        out_p.parent.mkdir(parents=True, exist_ok=True)
        md = render_markdown_arsenal()
        out_p.write_text(md, encoding="utf-8")
        res = {"ok": True, "out": str(out_p), "bytes": len(md.encode("utf-8"))}
    else:
        raise ValueError(args.cmd)

    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0 if res.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
