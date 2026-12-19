#!/usr/bin/env python3
"""
aib_security_audit.py - 24-Point 2026 Android Production, Security, Perf & Media Auditor (AIBridge v3.3)
Catches the exact real-world AI Android development failure modes highlighted by Android Bench 2.0
and 2026 Android 15/16/17 + China/Play Store compliance:
  [Security & Store Rejection]
    1. Hardcoded API keys / secrets / private keys
    2. Signing keystores (*.jks / *.keystore) missing from .gitignore or in repo
    3. android:usesCleartextTraffic="true"
    4. android:debuggable="true" hardcoded in Manifest
    5. Unprotected android:exported="true" components
    6. Insecure SSL/TLS certificate bypass
    7. High-risk WebView JS/file URL bridges
    8. android:allowBackup="true" without dataExtractionRules
  [Android 14-17 Breaking Changes & Build Traps]
    9. startForeground() without android:foregroundServiceType (Android 14-16 crash)
   10. Missing enableEdgeToEdge() (Android 15-17 mandatory edge-to-edge overlap)
   11. Release build missing isMinifyEnabled = true (R8 shrinking/obfuscation)
   12. Deprecated world modes / hardcoded /sdcard/ Scoped Storage violation / AGP 9 kotlin-android conflict
   13. Kotlin concurrency bugs: GlobalScope, excessive '!!' NPE traps, swallowing CancellationException
   14. Compose background Flow drain: collectAsState() instead of collectAsStateWithLifecycle()
   15. Android 16/17 large-screen resizability breaks: screenOrientation lock / resizeableActivity="false"
   16. Navigation 2 + Navigation 3 mixed paradigm OR legacy kotlin-kapt with AGP 9.0+
   17. China privacy compliance redline: 3rd-party SDK init inside Application.onCreate() before consent
   18. Android 17 reflection ban: reflecting Field.modifiers / MessageQueue / ActivityThread internals
   19. R8 Release crash trap: Gson/@Serializable/WXEntryActivity without ProGuard keep rules
   20. Self-congratulatory Mock test trap: unit tests heavily mocking Android Context/Application
  [Perf, Media, Accessibility & Legacy Deps]
   21. Mutable var/collections inside *UiState data classes (Compose stability)
   22. Audio/media handle leaks (MediaPlayer/ExoPlayer/SoundPool/AudioRecord without .release())
   23. Interactive IconButton with Icon(contentDescription = null)
   24. Deprecated legacy Android dependencies (sourced from data/oss_catalog.json legacy_migrations)

Usage:
  python3 scripts/aib_security_audit.py /path/to/android_project --json --yes
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

try:
    from aibridge._common import resolve_data_file
except ImportError:
    _ROOT = str(Path(__file__).resolve().parent.parent)
    if _ROOT not in sys.path:
        sys.path.insert(0, _ROOT)
    from aibridge._common import resolve_data_file

ANDROID_NS = "{http://schemas.android.com/apk/res/android}"

SECRET_PATTERNS = [
    ("Google/Firebase API Key", re.compile(r"AIza[0-9A-Za-z\-_]{35}")),
    ("OpenAI / Anthropic Secret Key", re.compile(r"\bsk-(?:proj-|ant-)?[A-Za-z0-9_\-]{20,}")),
    ("GitHub Personal Access Token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}")),
    ("AWS Access Key ID", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("Private Key Material", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
]

CHINA_PRIVACY_SDKS = (
    "UMConfigure.init",
    "WXAPIFactory.createWXAPI",
    "CrashReport.initCrashReport",
    "JPushInterface.init",
    "MiPushClient.registerPush",
    "MobSDK.init",
    "SensorsDataAPI.startWithConfigOptions",
    "QbSdk.initX5Environment",
)

SEVERITY_PENALTY = {"CRITICAL": 25, "HIGH": 15, "MEDIUM": 8, "LOW": 3}


def _strip_c_comments(text: str) -> str:
    """Replace // and /* */ comments with spaces while preserving line numbers (keeps string literals intact)."""
    out: list[str] = []
    i = 0
    n = len(text)
    in_str: str | None = None
    while i < n:
        ch = text[i]
        if in_str:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 2
                continue
            if ch == in_str:
                in_str = None
            i += 1
        elif ch in ('"', "'"):
            in_str = ch
            out.append(ch)
            i += 1
        elif ch == "/" and i + 1 < n and text[i + 1] == "/":
            while i < n and text[i] != "\n":
                out.append(" ")
                i += 1
        elif ch == "/" and i + 1 < n and text[i + 1] == "*":
            out.append("  ")
            i += 2
            while i < n and not (text[i] == "*" and i + 1 < n and text[i + 1] == "/"):
                out.append("\n" if text[i] == "\n" else " ")
                i += 1
            if i < n:
                out.append("  ")
                i += 2
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def _strip_string_literals(text: str) -> str:
    """Blank out single-line quoted strings so '!!' inside strings is not counted as force-unwrap."""
    return re.sub(r'"(?:\\.|[^"\\\n])*"', '""', text)


def _find_balanced(text: str, open_idx: int, open_ch: str = "(", close_ch: str = ")") -> int:
    depth = 0
    for i in range(open_idx, len(text)):
        c = text[i]
        if c == open_ch:
            depth += 1
        elif c == close_ch:
            depth -= 1
            if depth == 0:
                return i
    return -1


def _load_legacy_migrations() -> list[tuple[str, str, str]]:
    fallback = [
        ("accompanist-systemuicontroller", "Deprecated Accompanist SystemUiController", "Replace with native Activity.enableEdgeToEdge()."),
        ("com.google.android.exoplayer", "Deprecated legacy ExoPlayer 2.x", "Migrate to androidx.media3:media3-exoplayer via aib_oss_catalog."),
        ("accompanist-pager", "Deprecated Accompanist Pager", "Replace with built-in androidx.compose.foundation.pager.HorizontalPager."),
    ]
    try:
        cat_path = resolve_data_file("data", "oss_catalog.json")
        if cat_path.is_file():
            cat = json.loads(cat_path.read_text(encoding="utf-8"))
            migs = cat.get("legacy_migrations") or []
            parsed = []
            for m in migs:
                pat = m.get("pattern", "")
                if pat:
                    parsed.append((pat, m.get("deprecated") or m.get("label") or pat, m.get("replacement") or m.get("fix") or "Migrate to modern replacement."))
            if parsed:
                return parsed
    except Exception:
        pass
    return fallback


def _iter_files(root: Path, exts: set[str]):
    skip_dirs = {".git", ".gradle", "build", ".idea", "node_modules", ".cxx"}
    for cur, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in skip_dirs]
        for fn in files:
            p = Path(cur) / fn
            if p.suffix.lower() in exts or fn in exts:
                yield p


def audit_project(project_dir: Path) -> dict:
    findings: list[dict] = []

    def add(rule_id: str, severity: str, title: str, file_rel: str, line: int, why: str, fix: str):
        findings.append({
            "id": rule_id,
            "severity": severity,
            "title": title,
            "file": file_rel,
            "line": line,
            "why": why,
            "fix": fix,
        })

    # 1. Hardcoded secrets in source/config files
    for p in _iter_files(project_dir, {".kt", ".java", ".xml", ".kts", ".gradle", ".properties", ".json"}):
        if p.name == "google-services.json":
            continue
        rel = str(p.relative_to(project_dir))
        try:
            lines = p.read_text(encoding="utf-8", errors="ignore").splitlines()
        except Exception:
            continue
        for idx, ln in enumerate(lines, 1):
            for label, pat in SECRET_PATTERNS:
                if pat.search(ln):
                    add(
                        "SEC-01-SECRET", "CRITICAL", f"Hardcoded {label}", rel, idx,
                        "API keys committed into source or APK assets can be extracted in seconds via jadx/apktool.",
                        "Move secrets to local.properties (gitignored) or a backend proxy; never commit real keys.",
                    )

    # 2. Keystore files tracked or missing from .gitignore
    gitignore = project_dir / ".gitignore"
    gi_txt = gitignore.read_text(encoding="utf-8", errors="ignore") if gitignore.is_file() else ""
    if not any(tok in gi_txt for tok in ("*.jks", "*.keystore")):
        add(
            "SEC-02-KEYSTORE-IGNORE", "HIGH", "Signing keystores (*.jks / *.keystore) not ignored in .gitignore",
            ".gitignore" if gitignore.is_file() else "(missing .gitignore)", 0,
            "Accidentally pushing your release keystore to Git permanently compromises app signing identity.",
            "Add '*.jks', '*.keystore', and 'keystore.properties' to .gitignore.",
        )
    for ks in _iter_files(project_dir, {".jks", ".keystore"}):
        add(
            "SEC-02-KEYSTORE-FILE", "CRITICAL", f"Signing keystore inside project tree: {ks.name}",
            str(ks.relative_to(project_dir)), 0,
            "Storing signing keystores directly inside the repository risks accidental leaks.",
            "Store release keystores outside the Git repo and reference via environment variables or local.properties.",
        )

    # 3-6, 8-9 & 15. AndroidManifest.xml checks
    manifests = list(_iter_files(project_dir, {"AndroidManifest.xml"}))
    has_fgs_type_declared = False
    for mf in manifests:
        rel = str(mf.relative_to(project_dir))
        try:
            raw_mf = mf.read_text(encoding="utf-8", errors="ignore")
            tree = ET.fromstring(raw_mf)
        except Exception:
            continue

        app = tree.find("application")
        if app is not None:
            if app.attrib.get(f"{ANDROID_NS}usesCleartextTraffic") == "true":
                add(
                    "SEC-03-CLEARTEXT", "HIGH", "usesCleartextTraffic=true allows unencrypted HTTP", rel, 0,
                    "Plaintext HTTP exposes user data/tokens to Wi-Fi MITM attacks and is blocked by default since Android 9.",
                    "Remove android:usesCleartextTraffic=\"true\" and use HTTPS (or restrict cleartext to debug network_security_config).",
                )
            if app.attrib.get(f"{ANDROID_NS}debuggable") == "true":
                add(
                    "SEC-04-DEBUGGABLE", "CRITICAL", "android:debuggable=\"true\" hardcoded in Manifest", rel, 0,
                    "Hardcoding debuggable=true lets anyone attach debuggers/dump app data in release builds and is rejected by Play.",
                    "Remove android:debuggable from AndroidManifest.xml; Gradle sets it automatically per buildType.",
                )
            allow_backup = app.attrib.get(f"{ANDROID_NS}allowBackup")
            has_rules = bool(app.attrib.get(f"{ANDROID_NS}dataExtractionRules") or app.attrib.get(f"{ANDROID_NS}fullBackupContent"))
            if allow_backup == "true" and not has_rules:
                add(
                    "SEC-08-BACKUP", "MEDIUM", "android:allowBackup=true without dataExtractionRules", rel, 0,
                    "Unrestricted backups can copy sensitive SharedPreferences/Room DBs via cloud/device transfer.",
                    "Set android:allowBackup=\"false\" or define android:dataExtractionRules + android:fullBackupContent.",
                )
            if app.attrib.get(f"{ANDROID_NS}resizeableActivity") == "false":
                add(
                    "UI-15-RESIZEABLE", "MEDIUM", "android:resizeableActivity=\"false\" conflicts with Android 16/17 large-screen mandate", rel, 0,
                    "Android 16/17 ignores non-resizable locks on >=600dp tablets/foldables, causing broken layouts.",
                    "Remove resizeableActivity=\"false\" and use Material 3 Adaptive / WindowSizeClass layouts.",
                )

            for tag in ("activity", "service", "receiver", "provider"):
                for comp in app.findall(tag):
                    comp_name = comp.attrib.get(f"{ANDROID_NS}name", tag)
                    exported = comp.attrib.get(f"{ANDROID_NS}exported")
                    perm = comp.attrib.get(f"{ANDROID_NS}permission")
                    if tag == "service" and comp.attrib.get(f"{ANDROID_NS}foregroundServiceType"):
                        has_fgs_type_declared = True
                    if tag == "activity":
                        orient = comp.attrib.get(f"{ANDROID_NS}screenOrientation", "")
                        if orient in ("portrait", "landscape", "sensorPortrait", "sensorLandscape", "locked"):
                            add(
                                "UI-15-ORIENTATION-LOCK", "MEDIUM",
                                f"Fixed android:screenOrientation=\"{orient}\" on {comp_name} ignored on Android 16/17 large screens",
                                rel, 0,
                                "Android 16/17 enforces adaptive resizability on >=600dp devices and ignores fixed portrait/landscape locks.",
                                "Remove fixed screenOrientation and design responsive Compose layouts with WindowSizeClass.",
                            )
                    is_launcher = tag == "activity" and any(
                        any(act.attrib.get(f"{ANDROID_NS}name") == "android.intent.action.MAIN" for act in flt.findall("action"))
                        and any(cat.attrib.get(f"{ANDROID_NS}name") == "android.intent.category.LAUNCHER" for cat in flt.findall("category"))
                        for flt in comp.findall("intent-filter")
                    )
                    if exported == "true" and not perm and not is_launcher:
                        add(
                            "SEC-05-EXPORTED", "HIGH", f"Exported {tag} without permission guard: {comp_name}", rel, 0,
                            "Any installed app on the device can invoke this component directly.",
                            f"Set android:exported=\"false\" on {comp_name} unless external apps truly need it (then add android:permission).",
                        )

    # Source-level security, concurrency, lifecycle, Android 14-17, China privacy & test checks
    code_files = list(_iter_files(project_dir, {".kt", ".java"}))
    has_activity = False
    has_edge_to_edge = False
    has_nav2 = False
    has_nav3 = False
    uses_gson_or_wx = False
    start_fg_sites: list[tuple[str, int]] = []

    for cf in code_files:
        rel = str(cf.relative_to(project_dir))
        is_test = "/test/" in rel.replace("\\", "/") or "/androidTest/" in rel.replace("\\", "/")
        txt = _strip_c_comments(cf.read_text(encoding="utf-8", errors="ignore"))
        lines = txt.splitlines()

        if is_test:
            # Check #20: Self-congratulatory Mock tests mocking Android Context/Application
            if re.search(r"mock(?:k)?\s*<\s*(?:Context|Application|SharedPreferences)\s*>|mock\(\s*(?:Context|Application)::class", txt):
                add(
                    "TEST-20-FAKE-MOCKS", "LOW", f"Unit test heavily mocks Android Framework Context/Application: {rel}", rel, 0,
                    "Mocking Context/SharedPreferences only verifies mocked assumptions and misses real lifecycle/Room bugs.",
                    "Keep business logic in pure Kotlin ViewModel/UseCase classes tested with real fakes, and verify UI on real hardware via AIBridge.",
                )
            continue

        if re.search(r":\s*(?:ComponentActivity|AppCompatActivity|Activity)\b|extends\s+(?:ComponentActivity|AppCompatActivity|Activity)\b", txt):
            has_activity = True
        if "enableEdgeToEdge(" in txt or "WindowCompat.setDecorFitsSystemWindows" in txt:
            has_edge_to_edge = True
        if "NavHost(" in txt or "rememberNavController(" in txt:
            has_nav2 = True
        if "NavDisplay(" in txt or "entryProvider" in txt:
            has_nav3 = True
        if any(k in txt for k in ("Gson(", "WXEntryActivity", "fromJson(")):
            uses_gson_or_wx = True

        # Check #13a: Excessive '!!' non-null assertions in Kotlin (ignoring comments & strings)
        if cf.suffix == ".kt":
            bang_count = len(re.findall(r"(?<!\!)!!(?!\!)", _strip_string_literals(txt)))
            if bang_count >= 4:
                add(
                    "LIFECYCLE-13-FORCE-UNWRAP", "MEDIUM",
                    f"Excessive Kotlin '!!' non-null assertions ({bang_count} occurrences)", rel, 0,
                    "AI-generated '!!' assertions act as hidden NullPointerException crash bombs on edge states.",
                    "Replace '!!' with safe calls ('?.'), Elvis defaults ('?:'), or requireNotNull() with clear messages.",
                )

        # Check #17: China privacy compliance redline (3rd-party SDK init in Application.onCreate)
        is_app_class = bool(re.search(r":\s*Application\s*\(|extends\s+Application\b", txt))

        for idx, ln in enumerate(lines, 1):
            if "ALLOW_ALL_HOSTNAME_VERIFIER" in ln:
                add(
                    "SEC-06-SSL-BYPASS", "CRITICAL", "Insecure SSL/TLS certificate bypass detected", rel, idx,
                    "Bypassing TLS certificate verification exposes all traffic to MITM and causes Google Play rejection.",
                    "Remove custom SSL bypasses and trust standard system CAs or network_security_config.",
                )
            elif "onReceivedSslError" in ln:
                ssl_win = "\n".join(lines[idx - 1 : min(len(lines), idx + 12)])
                if "proceed()" in ssl_win:
                    add(
                        "SEC-06-SSL-BYPASS", "CRITICAL", "Insecure SSL/TLS certificate bypass (handler.proceed())", rel, idx,
                        "Bypassing TLS certificate verification exposes all traffic to MITM and causes Google Play rejection.",
                        "Remove handler.proceed() in onReceivedSslError and trust standard system CAs or network_security_config.",
                    )
            elif "checkServerTrusted" in ln:
                tm_win = "\n".join(lines[idx - 1 : min(len(lines), idx + 4)])
                if re.search(r"checkServerTrusted\s*\([^)]*\)\s*\{\s*\}", tm_win, re.DOTALL):
                    add(
                        "SEC-06-SSL-BYPASS", "CRITICAL", "Empty TrustManager.checkServerTrusted() disables TLS verification", rel, idx,
                        "An empty checkServerTrusted() accepts any forged certificate and is rejected by Google Play.",
                        "Remove the empty X509TrustManager and rely on system CAs or network_security_config.",
                    )
            if any(k in ln for k in ("setAllowFileAccessFromFileURLs(true)", "setAllowUniversalAccessFromFileURLs(true)", "addJavascriptInterface(")):
                add(
                    "SEC-07-WEBVIEW", "HIGH", "High-risk WebView JavaScript/File bridge configuration", rel, idx,
                    "Exposing JS interfaces or universal file URLs inside WebView allows remote code/data theft if untrusted URLs load.",
                    "Keep file/universal URL access false; restrict addJavascriptInterface strictly to trusted HTTPS origins.",
                )
            if "startForeground(" in ln:
                start_fg_sites.append((rel, idx))
            if any(k in ln for k in ("MODE_WORLD_READABLE", "MODE_WORLD_WRITEABLE")):
                add(
                    "SEC-12-WORLD-MODE", "HIGH", "Deprecated world-readable/writable storage mode", rel, idx,
                    "Throws SecurityException on Android 7+ and exposes private files to other apps.",
                    "Use Context.MODE_PRIVATE and FileProvider for intentional file sharing.",
                )
            if re.search(r'"/sdcard/|"/storage/emulated/0/', ln):
                add(
                    "PITFALL-12-SCOPED-STORAGE", "MEDIUM", "Hardcoded /sdcard/ path violates Android 10-16 Scoped Storage", rel, idx,
                    "Direct /sdcard paths fail on Android 11+ without special MANAGE_EXTERNAL_STORAGE approval.",
                    "Use context.filesDir / cacheDir, MediaStore, or Storage Access Framework (ActivityResultContracts.OpenDocument).",
                )
            # Check #13b: GlobalScope leak
            if re.search(r"\bGlobalScope\.(?:launch|async)\b", ln):
                add(
                    "LIFECYCLE-13-GLOBALSCOPE", "HIGH", "GlobalScope coroutine breaks structured concurrency & leaks memory", rel, idx,
                    "Coroutines launched on GlobalScope survive Activity/ViewModel destruction and cause silent crashes/leaks.",
                    "Use viewModelScope, lifecycleScope, or an injected application CoroutineScope.",
                )
            # Check #13c: Swallowing CancellationException inside suspend/coroutine code
            if re.search(r"catch\s*\(\s*\w+\s*:\s*(?:Exception|Throwable)\s*\)", ln):
                window = "\n".join(lines[max(0, idx - 12) : min(len(lines), idx + 8)])
                if ("suspend " in txt or "launch" in window or "withContext" in window) and "CancellationException" not in window:
                    add(
                        "LIFECYCLE-13-SWALLOW-CANCEL", "MEDIUM",
                        "Broad catch(Exception/Throwable) inside coroutine may swallow CancellationException", rel, idx,
                        "Catching CancellationException breaks Kotlin structured concurrency and causes zombie background coroutines.",
                        "Rethrow CancellationException first (if (e is CancellationException) throw e) or catch specific exceptions.",
                    )
            # Check #14: Background Flow collection in Compose
            if ".collectAsState(" in ln and "collectAsStateWithLifecycle" not in ln:
                add(
                    "LIFECYCLE-14-COLLECT-STATE", "MEDIUM",
                    "Use collectAsStateWithLifecycle() instead of collectAsState() in Compose", rel, idx,
                    "collectAsState() keeps upstream Flows active while the app is in the background, draining battery and leaking resources.",
                    "Add androidx.lifecycle:lifecycle-runtime-compose and switch to collectAsStateWithLifecycle().",
                )
            # Check #17: China privacy SDK init inside Application.onCreate()
            if is_app_class and any(sdk_call in ln for sdk_call in CHINA_PRIVACY_SDKS):
                add(
                    "CN-PRIVACY-17-SDK-INIT", "HIGH",
                    "3rd-party SDK initialized inside Application class (China privacy compliance redline)", rel, idx,
                    "Initializing analytics/push/social SDKs before explicit user privacy consent violates CN compliance audits and causes store takedown.",
                    "Defer SDK initialization until after the user accepts the Privacy Policy dialog (check consent flag first).",
                )
            # Check #18: Android 17 reflection ban on internal static final fields / MessageQueue
            if any(k in ln for k in ('getDeclaredField("modifiers")', 'getDeclaredField("mMessages")', 'Class.forName("android.app.ActivityThread")')):
                add(
                    "ANDROID17-18-REFLECTION", "HIGH",
                    "Internal Android reflection hook blocked on Android 17+", rel, idx,
                    "Android 17 prohibits mutating static final fields via reflection and changes internal MessageQueue structures, throwing IllegalAccessException.",
                    "Replace reflection workarounds with public Jetpack / AndroidX APIs.",
                )

    if start_fg_sites and not has_fgs_type_declared:
        rel, ln = start_fg_sites[0]
        add(
            "PITFALL-09-FGS-TYPE", "HIGH", "startForeground() called without android:foregroundServiceType in Manifest", rel, ln,
            "Android 14-16 immediately throws MissingForegroundServiceTypeException and crashes the app.",
            "Declare android:foregroundServiceType=\"...\" on the <service> tag and request the matching FOREGROUND_SERVICE_* permission.",
        )

    if has_activity and not has_edge_to_edge:
        add(
            "PITFALL-10-EDGE-TO-EDGE", "MEDIUM", "Missing enableEdgeToEdge() for Android 15-17 mandatory Edge-to-Edge",
            "(Activity files)", 0,
            "Android 15-17 enforces edge-to-edge by default; unadapted apps suffer clipped top bars and buttons hidden under the nav bar.",
            "Call enableEdgeToEdge() before setContent{} in ComponentActivity and apply Scaffold/WindowInsets padding.",
        )

    if has_nav2 and has_nav3:
        add(
            "UI-16-NAV-MIX", "HIGH", "Mixed Navigation 2 (NavHost) and Navigation 3 (NavDisplay) paradigms detected",
            "(Navigation files)", 0,
            "Mixing Nav2 NavController with Nav3 SnapshotStateList backstacks causes broken back navigation and build conflicts.",
            "Standardize on Navigation 3 (NavDisplay + entryProvider + NavKey) or keep a single navigation library.",
        )

    # Gradle / AGP 9 / KAPT / R8 checks
    gradle_files = list(_iter_files(project_dir, {".kts", ".gradle"}))
    uses_agp9 = False
    has_legacy_kotlin_android = False
    has_kapt = False
    has_minify_enabled = False
    toml_path = project_dir / "gradle" / "libs.versions.toml"
    toml_txt = toml_path.read_text(encoding="utf-8", errors="ignore") if toml_path.is_file() else ""
    kotlin_android_aliases: set[str] = set()
    if toml_txt:
        if re.search(r'agp\s*=\s*"9\.', toml_txt):
            uses_agp9 = True
        for ma in re.finditer(r'(?m)^\s*([A-Za-z0-9_.-]+)\s*=\s*\{[^}]*org\.jetbrains\.kotlin\.android', toml_txt):
            kotlin_android_aliases.add(ma.group(1).replace("-", "."))

    for gf in gradle_files:
        txt = _strip_c_comments(gf.read_text(encoding="utf-8", errors="ignore"))
        if re.search(r'agp\s*=\s*"9\.|com\.android\.application["\']?\s*\)\s*version\s*["\']9\.', txt):
            uses_agp9 = True
        for gln in txt.splitlines():
            if "apply false" in gln:
                continue
            if "org.jetbrains.kotlin.android" in gln:
                has_legacy_kotlin_android = True
            for al in kotlin_android_aliases:
                if f"libs.plugins.{al}" in gln:
                    has_legacy_kotlin_android = True
        if "kotlin-kapt" in txt or "org.jetbrains.kotlin.kapt" in txt:
            has_kapt = True
        if re.search(r"isMinifyEnabled\s*=\s*true|minifyEnabled\s+true", txt):
            has_minify_enabled = True

    if uses_agp9 and has_legacy_kotlin_android:
        add(
            "PITFALL-12-AGP9-KOTLIN", "HIGH", "AGP 9.0+ built-in Kotlin conflicts with legacy org.jetbrains.kotlin.android plugin",
            "app/build.gradle.kts", 0,
            "AGP 9.0+ enables built-in Kotlin by default; applying org.jetbrains.kotlin.android causes build failure.",
            "Remove org.jetbrains.kotlin.android from module plugins{} and keep only com.android.application + org.jetbrains.kotlin.plugin.compose.",
        )

    if uses_agp9 and has_kapt:
        add(
            "UI-16-AGP9-KAPT", "MEDIUM", "Legacy kotlin-kapt detected alongside AGP 9.0+",
            "app/build.gradle.kts", 0,
            "kapt adds heavy stub-generation overhead and friction with AGP 9 built-in Kotlin pipelines.",
            "Migrate annotation processors (Room/Hilt/Moshi) from kapt to KSP (com.google.devtools.ksp).",
        )

    if gradle_files and not has_minify_enabled:
        add(
            "PITFALL-11-R8-MINIFY", "MEDIUM", "Release build does not enable R8 shrinking/obfuscation (isMinifyEnabled = true)",
            "app/build.gradle.kts", 0,
            "Shipping without R8 bloats APK size 2-4x and leaves class/method names completely unobfuscated.",
            "Enable isMinifyEnabled = true and isShrinkResources = true in buildTypes.release with tested proguard-rules.pro.",
        )

    # Check #19: R8 release stripping risk when Gson / WXEntryActivity is used without keep rules
    if uses_gson_or_wx and has_minify_enabled:
        pg_files = list(_iter_files(project_dir, {".pro"}))
        pg_lines = [
            ln.strip()
            for pf in pg_files
            for ln in pf.read_text(encoding="utf-8", errors="ignore").splitlines()
            if ln.strip() and not ln.strip().startswith("#")
        ]
        if not any(ln.startswith("-keep") for ln in pg_lines):
            add(
                "R8-19-MISSING-KEEP", "HIGH",
                "Gson / WXEntryActivity detected with R8 enabled but no -keep rules in proguard-rules.pro",
                "app/proguard-rules.pro", 0,
                "Debug runs fine, but R8 strips reflected model fields and WeChat callback classes in Release builds causing instant crashes.",
                "Add explicit -keep rules for Gson data classes and WXEntryActivity (or switch to kotlinx.serialization).",
            )

    # Checks #21-#23: Compose stability, Audio/Media resource leaks & Interactive accessibility
    for p in _iter_files(project_dir, {".kt"}):
        rel = str(p.relative_to(project_dir))
        if "/test/" in rel.replace("\\", "/") or "/androidTest/" in rel.replace("\\", "/"):
            continue
        txt = _strip_c_comments(p.read_text(encoding="utf-8", errors="ignore"))

        # Check #21: Mutable collections or vars inside ALL *UiState data classes (balanced parens for default values like emptyList())
        for m_state in re.finditer(r"\bdata\s+class\s+\w*UiState\s*\(", txt):
            close_idx = _find_balanced(txt, m_state.end() - 1, "(", ")")
            if close_idx == -1:
                continue
            body = txt[m_state.end() : close_idx]
            if re.search(r"\bvar\s+\w+|\b(?:MutableList|ArrayList|MutableMap|HashMap|MutableSet)\b", body):
                line_no = txt[:m_state.start()].count("\n") + 1
                add(
                    "PERF-21-MUTABLE-UI-STATE", "MEDIUM",
                    "Mutable property or collection inside UiState data class breaks Compose stability",
                    rel, line_no,
                    "Compose treats var fields and MutableList/HashMap as unstable, forcing redundant recompositions and frame drops.",
                    "Use immutable 'val' fields and ImmutableList/ImmutableMap from org.jetbrains.kotlinx:kotlinx-collections-immutable (install via aib_oss_catalog).",
                )

        # Check #22: Audio / MediaPlayer / ExoPlayer / SoundPool / AudioRecord allocated without release()
        m_media = re.search(r"\b(MediaPlayer(?:\.create)?\s*\(|ExoPlayer\.Builder\s*\(|SoundPool(?:\.Builder)?\s*\(|AudioRecord\s*\()", txt)
        if m_media and ".release(" not in txt:
            line_no = txt[:m_media.start()].count("\n") + 1
            add(
                "AUDIO-22-MEDIA-LEAK", "HIGH",
                f"Audio/media handle ({m_media.group(1).rstrip('(').strip()}) created without .release() cleanup",
                rel, line_no,
                "Leaking native audio/media decoders exhausts AudioTrack handles, drains battery, and causes audio focus glitches.",
                "Release the instance inside DisposableEffect(Unit) { onDispose { release() } } or ViewModel.onCleared() (or use AIBridge's UiSoundEngine).",
            )

        # Check #23: IconButton with contentDescription = null (balanced parens so onClick = { fn() } is matched)
        for m_ib in re.finditer(r"\bIconButton\s*\(", txt):
            close_p = _find_balanced(txt, m_ib.end() - 1, "(", ")")
            if close_p == -1:
                continue
            after = txt[close_p + 1 : close_p + 320]
            if re.match(r"\s*\{[^}]{0,260}\bIcon\s*\([^)]*contentDescription\s*=\s*null", after, re.DOTALL):
                line_no = txt[:m_ib.start()].count("\n") + 1
                add(
                    "UX-23-ACCESSIBILITY-ICON", "LOW",
                    "Interactive IconButton uses Icon with contentDescription = null",
                    rel, line_no,
                    "Interactive buttons without contentDescription fail TalkBack screen readers and Google Play Accessibility Scanner checks.",
                    "Provide a concise localized string for contentDescription on interactive IconButtons.",
                )

    # Check #24: Deprecated legacy Android dependencies (reused from data/oss_catalog.json)
    dep_blob = ""
    for rel_dep in ("gradle/libs.versions.toml", "app/build.gradle.kts", "app/build.gradle"):
        dp = project_dir / rel_dep
        if dp.is_file():
            dep_blob += "\n" + dp.read_text(encoding="utf-8", errors="ignore")
    for pat, label, fix_msg in _load_legacy_migrations():
        if pat in dep_blob:
            add(
                "LEGACY-24-DEPRECATED-DEP", "MEDIUM",
                f"Deprecated dependency ({label}) detected in Gradle dependencies",
                "gradle/libs.versions.toml", 0,
                "Legacy dependencies break under Android 15-17 or Google Play 16KB page-alignment requirements.",
                fix_msg,
            )

    is_android_project = bool(manifests or code_files or gradle_files or toml_txt)
    if not is_android_project:
        add(
            "PROJ-00-NOT-ANDROID", "MEDIUM",
            "Directory does not appear to contain an Android project (no Manifest, Gradle, or Kotlin/Java files)",
            ".", 0,
            "Running the auditor on an empty or non-Android folder would otherwise report an artificially clean 100/100 score.",
            "Pass the Android project root containing settings.gradle.kts and app/build.gradle.kts.",
        )

    score = max(0, 100 - sum(SEVERITY_PENALTY.get(f["severity"], 5) for f in findings))
    summary = {sev: sum(1 for f in findings if f["severity"] == sev) for sev in ("CRITICAL", "HIGH", "MEDIUM", "LOW")}
    return {
        "ok": summary["CRITICAL"] == 0 and summary["HIGH"] == 0,
        "project_dir": str(project_dir),
        "score": score,
        "summary": summary,
        "finding_count": len(findings),
        "findings": findings,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="AIBridge 24-Point 2026 Android Security, Perf & Media Static Auditor")
    ap.add_argument("project_dir", help="Path to Android project root")
    ap.add_argument("--json", action="store_true", help="Emit JSON output")
    ap.add_argument("-y", "--yes", "--non-interactive", action="store_true", help="Non-interactive mode")
    args = ap.parse_args()

    pdir = Path(args.project_dir).expanduser().resolve()
    if not pdir.is_dir():
        msg = {"ok": False, "error": f"Project directory not found: {pdir}"}
        print(json.dumps(msg) if args.json else msg["error"], file=sys.stderr)
        return 1

    res = audit_project(pdir)
    if args.json:
        print(json.dumps(res, indent=2, ensure_ascii=False))
    else:
        print(f"=== AIBridge 24-Point Android Production, Security & Perf Audit: {res['score']} / 100 ===")
        print("Counts:", res["summary"])
        for f in res["findings"]:
            loc = f"{f['file']}:{f['line']}" if f["line"] else f["file"]
            print(f"  [{f['severity']}] {f['id']} ({loc}) - {f['title']}")
            print(f"      Fix: {f['fix']}")
    return 0 if res["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
