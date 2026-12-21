#!/usr/bin/env python3
"""
aib_scaffold.py - Zero-Pitfall Modern Android Project Scaffolder for AIBridge (v3.0)
Generates a 100/100 security-audited, Edge-to-Edge, Material 3 Jetpack Compose + UDF
single-module Android app with an environment-matched Golden Version Matrix:
  - Profile 'agp9_gradle9' (JDK 21/25+): Gradle 9.2.0 + AGP 9.0.1 (built-in Kotlin) + Compose BOM
  - Profile 'agp8_gradle8' (JDK 17):     Gradle 8.11.1 + AGP 8.7.3 + Kotlin 2.1.0 + Compose BOM

Usage:
  python3 scripts/aib_scaffold.py --name "QuickNote" --package com.indie.quicknote --out /path/to/QuickNote --json --yes
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

try:
    from aibridge._common import load_script_module, resolve_data_file, rgb24_to_png
except ImportError:
    _ROOT = str(Path(__file__).resolve().parent.parent)
    if _ROOT not in sys.path:
        sys.path.insert(0, _ROOT)
    from aibridge._common import load_script_module, resolve_data_file, rgb24_to_png

SCRIPT_DIR = Path(__file__).resolve().parent
ROOT = SCRIPT_DIR.parent
aib_doctor = load_script_module("aib_doctor", __package__, __file__)
aib_catalog = load_script_module("aib_catalog", __package__, __file__)

GOLDEN_PROFILES = {
    "agp9_gradle9": {
        "gradle": "9.2.0",
        "agp": "9.0.1",
        "kotlin": "2.2.10",
        "compose_bom": "2025.12.01",
        "core_ktx": "1.15.0",
        "lifecycle": "2.8.7",
        "activity_compose": "1.10.1",
        "compile_sdk": 35,
        "max_compile_sdk": 36,
        "min_sdk": 24,
        "target_sdk": 35,
        "builtin_kotlin": True,
    },
    "agp8_gradle8": {
        "gradle": "8.11.1",
        "agp": "8.7.3",
        "kotlin": "2.1.0",
        "compose_bom": "2025.02.00",
        "core_ktx": "1.15.0",
        "lifecycle": "2.8.7",
        "activity_compose": "1.10.0",
        "compile_sdk": 35,
        "max_compile_sdk": 35,
        "min_sdk": 24,
        "target_sdk": 35,
        "builtin_kotlin": False,
    },
}


def _escape_android_xml_string(value: str) -> str:
    return (
        value.replace("\\", "\\\\")
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', '\\"')
        .replace("'", "\\'")
        .replace("\n", "\\n")
        .replace("\r", "")
    )


def _escape_kotlin_string(value: str) -> str:
    return (
        value.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("$", "\\$")
        .replace("\n", "\\n")
        .replace("\r", "")
    )


def _find_local_gradle(preferred_ver: str) -> str:
    sys_gradle = shutil.which("gradle")
    if sys_gradle:
        return sys_gradle
    patterns = [
        os.path.expanduser(f"~/.gradle/wrapper/dists/gradle-{preferred_ver}-*/*/gradle-{preferred_ver}/bin/gradle"),
        os.path.expanduser("~/.gradle/wrapper/dists/gradle-9.*/*/gradle-9.*/bin/gradle"),
        os.path.expanduser("~/.gradle/wrapper/dists/gradle-8.*/*/gradle-8.*/bin/gradle"),
    ]
    for pat in patterns:
        hits = sorted(glob.glob(pat), reverse=True)
        for h in hits:
            if os.path.isfile(h):
                return h
    return ""


def _write(path: Path, content: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _write_launcher_icons(out_dir: Path) -> list[str]:
    """Generate Android 8+ adaptive vector icons and API 24-25 PNG mipmap fallbacks (zero external deps)."""
    res = out_dir / "app" / "src" / "main" / "res"
    _write(
        res / "drawable" / "ic_launcher_background.xml",
        """<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    xmlns:aapt="http://schemas.android.com/aapt"
    android:width="108dp"
    android:height="108dp"
    android:viewportWidth="108"
    android:viewportHeight="108">
    <path android:pathData="M0,0h108v108h-108z">
        <aapt:attr name="android:fillColor">
            <gradient
                android:startX="0"
                android:startY="0"
                android:endX="108"
                android:endY="108"
                android:type="linear">
                <item android:offset="0" android:color="#FF0071E3" />
                <item android:offset="1" android:color="#FF10B981" />
            </gradient>
        </aapt:attr>
    </path>
</vector>
""",
    )
    _write(
        res / "drawable" / "ic_launcher_foreground.xml",
        """<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="108dp"
    android:height="108dp"
    android:viewportWidth="108"
    android:viewportHeight="108">
    <path
        android:fillColor="#FFFFFFFF"
        android:pathData="M54,28 L76,74 L67,74 L62,63 L46,63 L41,74 L32,74 Z M54,44 L49,55 L59,55 Z" />
</vector>
""",
    )
    adaptive_xml = """<?xml version="1.0" encoding="utf-8"?>
<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">
    <background android:drawable="@drawable/ic_launcher_background" />
    <foreground android:drawable="@drawable/ic_launcher_foreground" />
    <monochrome android:drawable="@drawable/ic_launcher_foreground" />
</adaptive-icon>
"""
    _write(res / "mipmap-anydpi-v26" / "ic_launcher.xml", adaptive_xml)
    _write(res / "mipmap-anydpi-v26" / "ic_launcher_round.xml", adaptive_xml)

    # 96x96 PNG fallback for API 24-25 launchers & Play Store icon inspection
    size = 96
    rgb = bytearray(size * size * 3)
    for y in range(size):
        fy = y / float(size - 1)
        row_off = y * size * 3
        for x in range(size):
            fx = x / float(size - 1)
            t = 0.5 * (fx + fy)
            r = int(0 + (16 - 0) * t)
            g = int(113 + (185 - 113) * t)
            b = int(227 + (129 - 227) * t)
            # Crisp centered 'A' monogram
            dx = abs(fx - 0.5)
            in_outer = 0.25 <= fy <= 0.72 and dx <= (fy - 0.23) * 0.45
            in_inner = 0.40 <= fy <= 0.53 and dx <= (fy - 0.37) * 0.36
            in_leg_gap = fy > 0.61 and dx <= (fy - 0.52) * 0.34
            if in_outer and not in_inner and not in_leg_gap:
                r, g, b = 255, 255, 255
            o = row_off + x * 3
            rgb[o], rgb[o + 1], rgb[o + 2] = r, g, b
    png = rgb24_to_png(bytes(rgb), size, size)
    xhdpi = res / "mipmap-xhdpi"
    xhdpi.mkdir(parents=True, exist_ok=True)
    (xhdpi / "ic_launcher.png").write_bytes(png)
    (xhdpi / "ic_launcher_round.png").write_bytes(png)
    return [
        "app/src/main/res/drawable/ic_launcher_background.xml",
        "app/src/main/res/drawable/ic_launcher_foreground.xml",
        "app/src/main/res/mipmap-anydpi-v26/ic_launcher.xml",
        "app/src/main/res/mipmap-anydpi-v26/ic_launcher_round.xml",
        "app/src/main/res/mipmap-xhdpi/ic_launcher.png",
        "app/src/main/res/mipmap-xhdpi/ic_launcher_round.png",
    ]


def scaffold_project(
    app_name: str,
    package_name: str,
    out_dir: Path,
    profile_name: str = "auto",
    china_mirror: bool = False,
    bootstrap_wrapper: bool = True,
    packs: list[str] | None = None,
    libs: list[str] | None = None,
    with_rust_jni: bool = False,
    force: bool = False,
) -> dict:
    if not re.match(r"^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)+$", package_name):
        raise ValueError(f"Invalid Android package_name: '{package_name}' (example: com.indie.myapp)")
    if out_dir.exists() and any(out_dir.iterdir()) and not force:
        raise FileExistsError(f"Output directory is not empty: {out_dir}. Pass force=True / --force to overwrite.")

    doc = aib_doctor.run_doctor(skip_network=True)
    if profile_name == "auto":
        rec = doc.get("recommended_scaffold_profile", "agp9_gradle9")
        profile_name = rec if rec in GOLDEN_PROFILES else "agp9_gradle9"
    if profile_name not in GOLDEN_PROFILES:
        raise ValueError(f"Unknown profile '{profile_name}'; valid: {sorted(GOLDEN_PROFILES)}")

    prof = dict(GOLDEN_PROFILES[profile_name])
    sdk_dir = doc["checks"]["android_sdk"].get("sdk_dir", "")
    # Bump compileSdk/targetSdk only up to the AGP profile's tested ceiling
    highest_plat = doc["checks"]["android_sdk"].get("highest_platform", 0)
    capped_plat = min(highest_plat, prof.get("max_compile_sdk", prof["compile_sdk"]))
    if capped_plat >= prof["compile_sdk"]:
        prof["compile_sdk"] = capped_plat
        prof["target_sdk"] = capped_plat

    out_dir.mkdir(parents=True, exist_ok=True)
    pkg_path = Path(*package_name.split("."))
    safe_root_name = re.sub(r"[^A-Za-z0-9_-]", "", app_name) or "AIBridgeApp"
    xml_app_name = _escape_android_xml_string(app_name)
    kt_app_name = _escape_kotlin_string(app_name)

    # 1. .gitignore (strict secret & keystore leak protection)
    extra_gitignore = (
        "\n# Rust JNI build artifacts\napp/src/main/jniLibs/\nrust/target/\n"
        if with_rust_jni
        else ""
    )
    _write(
        out_dir / ".gitignore",
        """# Gradle & Android build outputs
.gradle/
build/
app/build/
captures/
*.apk
*.aab
*.ap_
*.dex

# Local machine & signing secrets (NEVER commit!)
local.properties
keystore.properties
*.jks
*.keystore
*.p12
*.pem
google-services.json

# IDE
.idea/
*.iml
.DS_Store
""" + extra_gitignore,
    )

    # 2. local.properties (auto-configured sdk.dir)
    if sdk_dir:
        prop_sdk = sdk_dir.replace("\\", "\\\\").replace(":", "\\:") if os.name == "nt" else sdk_dir
        _write(out_dir / "local.properties", f"sdk.dir={prop_sdk}\n")

    # 3. gradle.properties (fast incremental/cached builds + bounded JVM heap to avoid Daemon RAM pile-up)
    _write(
        out_dir / "gradle.properties",
        """org.gradle.jvmargs=-Xmx2048m -XX:MaxMetaspaceSize=512m -Dfile.encoding=UTF-8
org.gradle.parallel=true
org.gradle.caching=true
org.gradle.configuration-cache=true
org.gradle.configuration-cache.problems=warn
android.useAndroidX=true
android.nonTransitiveRClass=true
kotlin.caching.enabled=true
""",
    )

    # 4. settings.gradle.kts (with optional Aliyun China mirrors)
    mirror_repos = (
        """        maven { url = uri("https://maven.aliyun.com/repository/google") }
        maven { url = uri("https://maven.aliyun.com/repository/public") }
        maven { url = uri("https://maven.aliyun.com/repository/gradle-plugin") }
"""
        if china_mirror
        else ""
    )
    _write(
        out_dir / "settings.gradle.kts",
        f"""pluginManagement {{
    repositories {{
{mirror_repos}        google {{
            content {{
                includeGroupByRegex("com\\\\.android.*")
                includeGroupByRegex("com\\\\.google.*")
                includeGroupByRegex("androidx.*")
            }}
        }}
        mavenCentral()
        gradlePluginPortal()
    }}
}}
dependencyResolutionManagement {{
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {{
{mirror_repos}        google()
        mavenCentral()
    }}
}}

rootProject.name = "{safe_root_name}"
include(":app")
""",
    )

    # 5. gradle/libs.versions.toml (Golden Version Catalog)
    kotlin_android_plugin_toml = (
        "" if prof["builtin_kotlin"] else 'kotlin-android = { id = "org.jetbrains.kotlin.android", version.ref = "kotlin" }\n'
    )
    _write(
        out_dir / "gradle" / "libs.versions.toml",
        f"""[versions]
agp = "{prof['agp']}"
kotlin = "{prof['kotlin']}"
composeBom = "{prof['compose_bom']}"
coreKtx = "{prof['core_ktx']}"
lifecycleRuntimeKtx = "{prof['lifecycle']}"
activityCompose = "{prof['activity_compose']}"
junit = "4.13.2"

[libraries]
androidx-core-ktx = {{ group = "androidx.core", name = "core-ktx", version.ref = "coreKtx" }}
androidx-lifecycle-runtime-ktx = {{ group = "androidx.lifecycle", name = "lifecycle-runtime-ktx", version.ref = "lifecycleRuntimeKtx" }}
androidx-lifecycle-runtime-compose = {{ group = "androidx.lifecycle", name = "lifecycle-runtime-compose", version.ref = "lifecycleRuntimeKtx" }}
androidx-lifecycle-viewmodel-compose = {{ group = "androidx.lifecycle", name = "lifecycle-viewmodel-compose", version.ref = "lifecycleRuntimeKtx" }}
androidx-activity-compose = {{ group = "androidx.activity", name = "activity-compose", version.ref = "activityCompose" }}
androidx-compose-bom = {{ group = "androidx.compose", name = "compose-bom", version.ref = "composeBom" }}
androidx-ui = {{ group = "androidx.compose.ui", name = "ui" }}
androidx-ui-graphics = {{ group = "androidx.compose.ui", name = "ui-graphics" }}
androidx-ui-tooling = {{ group = "androidx.compose.ui", name = "ui-tooling" }}
androidx-ui-tooling-preview = {{ group = "androidx.compose.ui", name = "ui-tooling-preview" }}
androidx-material3 = {{ group = "androidx.compose.material3", name = "material3" }}
junit = {{ group = "junit", name = "junit", version.ref = "junit" }}

[plugins]
android-application = {{ id = "com.android.application", version.ref = "agp" }}
{kotlin_android_plugin_toml}kotlin-compose = {{ id = "org.jetbrains.kotlin.plugin.compose", version.ref = "kotlin" }}
""",
    )

    # 6. Root build.gradle.kts
    root_kotlin_alias = "" if prof["builtin_kotlin"] else "    alias(libs.plugins.kotlin.android) apply false\n"
    _write(
        out_dir / "build.gradle.kts",
        f"""plugins {{
    alias(libs.plugins.android.application) apply false
{root_kotlin_alias}    alias(libs.plugins.kotlin.compose) apply false
}}
""",
    )

    # 7. app/build.gradle.kts (AGP 9 built-in Kotlin safe + R8 release minify enabled)
    app_kotlin_alias = "" if prof["builtin_kotlin"] else "    alias(libs.plugins.kotlin.android)\n"
    kotlin_opts_block = "" if prof["builtin_kotlin"] else """
kotlin {
    compilerOptions {
        jvmTarget.set(org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17)
    }
}
"""
    ndk_block = (
        '        ndk {\n            abiFilters += listOf("arm64-v8a")\n        }\n'
        if with_rust_jni
        else ""
    )
    _write(
        out_dir / "app" / "build.gradle.kts",
        f"""import java.io.FileInputStream
import java.util.Properties

plugins {{
    alias(libs.plugins.android.application)
{app_kotlin_alias}    alias(libs.plugins.kotlin.compose)
}}

val keystoreProps = Properties().apply {{
    val propsFile = rootProject.file("keystore.properties")
    if (propsFile.isFile) {{
        FileInputStream(propsFile).use {{ load(it) }}
    }}
}}
val releaseStorePath = keystoreProps.getProperty("storeFile") ?: System.getenv("AIB_KEYSTORE_FILE") ?: ""

android {{
    namespace = "{package_name}"
    compileSdk = {prof['compile_sdk']}

    defaultConfig {{
        applicationId = "{package_name}"
        minSdk = {prof['min_sdk']}
        targetSdk = {prof['target_sdk']}
        versionCode = 1
        versionName = "1.0.0"
        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
{ndk_block}    }}

    signingConfigs {{
        if (releaseStorePath.isNotBlank() && rootProject.file(releaseStorePath).isFile) {{
            create("release") {{
                storeFile = rootProject.file(releaseStorePath)
                storePassword = keystoreProps.getProperty("storePassword") ?: System.getenv("AIB_KEYSTORE_PASSWORD") ?: ""
                keyAlias = keystoreProps.getProperty("keyAlias") ?: System.getenv("AIB_KEY_ALIAS") ?: ""
                keyPassword = keystoreProps.getProperty("keyPassword") ?: System.getenv("AIB_KEY_PASSWORD") ?: ""
            }}
        }}
    }}

    buildTypes {{
        release {{
            isMinifyEnabled = true
            isShrinkResources = true
            signingConfigs.findByName("release")?.let {{ signingConfig = it }}
            proguardFiles(
                getDefaultProguardFile("proguard-android-optimize.txt"),
                "proguard-rules.pro"
            )
        }}
    }}

    compileOptions {{
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }}
    buildFeatures {{
        compose = true
    }}
}}
{kotlin_opts_block}

dependencies {{
    implementation(libs.androidx.core.ktx)
    implementation(libs.androidx.lifecycle.runtime.ktx)
    implementation(libs.androidx.lifecycle.runtime.compose)
    implementation(libs.androidx.lifecycle.viewmodel.compose)
    implementation(libs.androidx.activity.compose)
    implementation(platform(libs.androidx.compose.bom))
    implementation(libs.androidx.ui)
    implementation(libs.androidx.ui.graphics)
    implementation(libs.androidx.ui.tooling.preview)
    implementation(libs.androidx.material3)
    debugImplementation(libs.androidx.ui.tooling)
    testImplementation(libs.junit)
}}
""",
    )

    # 8. app/proguard-rules.pro & keystore.properties.example (release signing template)
    _write(
        out_dir / "keystore.properties.example",
        """# Copy to keystore.properties (gitignored) or set AIB_KEYSTORE_* env vars for release builds.
# Never commit your real keystore file or passwords!
storeFile=/absolute/path/to/release-upload.jks
storePassword=CHANGE_ME
keyAlias=upload
keyPassword=CHANGE_ME
""",
    )
    proguard_extra = (
        f"\n# Keep Rust JNI bridge methods\n-keep class {package_name}.bridge.NativeBridge {{ *; }}\n"
        if with_rust_jni
        else ""
    )
    _write(
        out_dir / "app" / "proguard-rules.pro",
        f"""# Keep source file & line numbers for readable crash stack traces
-keepattributes SourceFile,LineNumberTable
-renamesourcefileattribute SourceFile
{proguard_extra}""",
    )

    # 9. AndroidManifest.xml (Android 16/17 adaptive-safe: no portrait lock, predictive back, allowBackup=false)
    _write(
        out_dir / "app" / "src" / "main" / "AndroidManifest.xml",
        f"""<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android">

    <application
        android:allowBackup="false"
        android:enableOnBackInvokedCallback="true"
        android:icon="@mipmap/ic_launcher"
        android:label="@string/app_name"
        android:roundIcon="@mipmap/ic_launcher_round"
        android:supportsRtl="true"
        android:theme="@style/Theme.App">
        <activity
            android:name=".MainActivity"
            android:exported="true">
            <intent-filter>
                <action android:name="android.intent.action.MAIN" />
                <category android:name="android.intent.category.LAUNCHER" />
            </intent-filter>
        </activity>
    </application>

</manifest>
""",
    )

    # 10. Minimal XML resources (strings + clean NoActionBar theme)
    _write(
        out_dir / "app" / "src" / "main" / "res" / "values" / "strings.xml",
        f"""<resources>
    <string name="app_name">{xml_app_name}</string>
</resources>
""",
    )
    _write(
        out_dir / "app" / "src" / "main" / "res" / "values" / "themes.xml",
        """<resources>
    <style name="Theme.App" parent="android:Theme.Material.Light.NoActionBar" />
</resources>
""",
    )
    icon_files = _write_launcher_icons(out_dir)

    # 11. Kotlin UDF + Material 3 + Edge-to-Edge Starter Code
    java_root = out_dir / "app" / "src" / "main" / "java" / pkg_path
    _write(
        java_root / "MainActivity.kt",
        f"""package {package_name}

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import {package_name}.feature.home.HomeScreen
import {package_name}.ui.theme.AppTheme

class MainActivity : ComponentActivity() {{
    override fun onCreate(savedInstanceState: Bundle?) {{
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent {{
            AppTheme {{
                HomeScreen(appName = "{kt_app_name}")
            }}
        }}
    }}
}}
""",
    )

    _write(
        java_root / "ui" / "theme" / "Theme.kt",
        f"""package {package_name}.ui.theme

import android.os.Build
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.dynamicDarkColorScheme
import androidx.compose.material3.dynamicLightColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.platform.LocalContext

@Composable
fun AppTheme(
    darkTheme: Boolean = isSystemInDarkTheme(),
    dynamicColor: Boolean = true,
    content: @Composable () -> Unit,
) {{
    val colorScheme = when {{
        dynamicColor && Build.VERSION.SDK_INT >= Build.VERSION_CODES.S -> {{
            val context = LocalContext.current
            if (darkTheme) dynamicDarkColorScheme(context) else dynamicLightColorScheme(context)
        }}
        darkTheme -> darkColorScheme()
        else -> lightColorScheme()
    }}
    MaterialTheme(colorScheme = colorScheme, content = content)
}}
""",
    )

    _write(
        java_root / "feature" / "home" / "HomeViewModel.kt",
        f"""package {package_name}.feature.home

import androidx.lifecycle.ViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update

data class HomeUiState(
    val count: Int = 0,
    val statusText: String = "Ready (Indie-4 UDF + Material 3 + Edge-to-Edge)",
)

class HomeViewModel : ViewModel() {{
    private val _uiState = MutableStateFlow(HomeUiState())
    val uiState: StateFlow<HomeUiState> = _uiState.asStateFlow()

    fun onIncrement() {{
        _uiState.update {{ it.copy(count = it.count + 1, statusText = "Counter updated cleanly via StateFlow") }}
    }}

    fun onReset() {{
        _uiState.update {{ it.copy(count = 0, statusText = "Reset cleanly") }}
    }}
}}
""",
    )

    has_micro_ux = "micro_ux" in (packs or [])
    micro_imports = (
        f"import {package_name}.ui.motion.HapticPreset\n"
        f"import {package_name}.ui.motion.pressBounce\n"
        f"import {package_name}.ui.motion.rememberHapticTrigger\n"
        if has_micro_ux
        else ""
    )
    haptic_init = "    val haptic = rememberHapticTrigger()\n" if has_micro_ux else ""
    inc_btn = (
        """                Button(
                    modifier = Modifier.pressBounce(),
                    onClick = {
                        haptic(HapticPreset.Confirm)
                        viewModel.onIncrement()
                    },
                ) {
                    Text("Tap +1")
                }"""
        if has_micro_ux
        else """                Button(onClick = viewModel::onIncrement) {
                    Text("Tap +1")
                }"""
    )
    rst_btn = (
        """                OutlinedButton(
                    modifier = Modifier.pressBounce(enableHaptic = false),
                    onClick = {
                        haptic(HapticPreset.Tick)
                        viewModel.onReset()
                    },
                ) {
                    Text("Reset")
                }"""
        if has_micro_ux
        else """                OutlinedButton(onClick = viewModel::onReset) {
                    Text("Reset")
                }"""
    )
    _write(
        java_root / "feature" / "home" / "HomeScreen.kt",
        f"""package {package_name}.feature.home

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CenterAlignedTopAppBar
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
{micro_imports}
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun HomeScreen(
    appName: String,
    viewModel: HomeViewModel = viewModel(),
) {{
    val state by viewModel.uiState.collectAsStateWithLifecycle()
{haptic_init}    Scaffold(
        modifier = Modifier.fillMaxSize(),
        topBar = {{ CenterAlignedTopAppBar(title = {{ Text(appName) }}) }},
    ) {{ innerPadding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
                .padding(24.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp, Alignment.CenterVertically),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {{
            Card {{
                Column(
                    modifier = Modifier.padding(24.dp),
                    horizontalAlignment = Alignment.CenterHorizontally,
                    verticalArrangement = Arrangement.spacedBy(8.dp),
                ) {{
                    Text(
                        text = "${{state.count}}",
                        style = MaterialTheme.typography.displayMedium,
                    )
                    Text(
                        text = state.statusText,
                        style = MaterialTheme.typography.bodyMedium,
                    )
                }}
            }}
            Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {{
{inc_btn}
{rst_btn}
            }}
        }}
    }}
}}
""",
    )

    # 12. Privacy-first delayed SDK init gate (prevents China/Play pre-consent SDK compliance violations)
    _write(
        java_root / "core" / "privacy" / "PrivacyConsentGate.kt",
        f"""package {package_name}.core.privacy

/**
 * Compliance gate: never initialize analytics/push/social SDKs inside Application.onCreate()
 * before the user explicitly accepts the privacy policy. Trigger [onUserConsentGranted] only
 * after user confirmation.
 */
object PrivacyConsentGate {{
    @Volatile
    private var initialized: Boolean = false

    fun onUserConsentGranted(initBlock: () -> Unit) {{
        if (initialized) return
        synchronized(this) {{
            if (!initialized) {{
                initBlock()
                initialized = true
            }}
        }}
    }}
}}
""",
    )

    # 13. Starter unit test
    test_root = out_dir / "app" / "src" / "test" / "java" / pkg_path
    _write(
        test_root / "HomeViewModelTest.kt",
        f"""package {package_name}

import {package_name}.feature.home.HomeViewModel
import org.junit.Assert.assertEquals
import org.junit.Test

class HomeViewModelTest {{
    @Test
    fun incrementAndResetWork() {{
        val vm = HomeViewModel()
        assertEquals(0, vm.uiState.value.count)
        vm.onIncrement()
        assertEquals(1, vm.uiState.value.count)
        vm.onReset()
        assertEquals(0, vm.uiState.value.count)
    }}
}}
""",
    )

    # 13. Copy APP_SPEC.md template if available
    tpl = resolve_data_file("templates", "APP_SPEC_TEMPLATE.md")
    if tpl.is_file():
        _write(out_dir / "APP_SPEC.md", tpl.read_text(encoding="utf-8").replace("<AppName>", app_name))

    # 14. Gradle Wrapper bootstrap (auto-uses local cached Gradle if available)
    wrapper_props = out_dir / "gradle" / "wrapper" / "gradle-wrapper.properties"
    _write(
        wrapper_props,
        f"""distributionBase=GRADLE_USER_HOME
distributionPath=wrapper/dists
distributionUrl=https\\://services.gradle.org/distributions/gradle-{prof['gradle']}-bin.zip
networkTimeout=10000
validateDistributionUrl=true
zipStoreBase=GRADLE_USER_HOME
zipStorePath=wrapper/dists
""",
    )

    wrapper_bootstrapped = False
    wrapper_note = "gradle-wrapper.properties generated"
    if bootstrap_wrapper:
        gradle_bin = _find_local_gradle(prof["gradle"])
        if gradle_bin:
            # Run wrapper in an empty temp dir so Gradle generates gradlew + jar in ~2s
            # without triggering full Android plugin resolution during scaffolding.
            with tempfile.TemporaryDirectory() as wtmp:
                (Path(wtmp) / "settings.gradle.kts").write_text('rootProject.name = "wrapper"\n', encoding="utf-8")
                wenv = dict(os.environ)
                jdk_home = doc.get("resolved_jdk_home", "")
                if jdk_home:
                    wenv["JAVA_HOME"] = jdk_home
                    wenv["PATH"] = os.path.join(jdk_home, "bin") + os.pathsep + wenv.get("PATH", "")
                p = subprocess.run(
                    [gradle_bin, "wrapper", "--gradle-version", prof["gradle"], "--distribution-type", "bin", "--offline", "--no-daemon", "--console=plain"],
                    cwd=wtmp,
                    env=wenv,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    timeout=60,
                )
                if p.returncode == 0 and (Path(wtmp) / "gradlew").is_file():
                    for rel_f in ("gradlew", "gradlew.bat", "gradle/wrapper/gradle-wrapper.jar", "gradle/wrapper/gradle-wrapper.properties"):
                        src_f = Path(wtmp) / rel_f
                        if src_f.is_file():
                            dst_f = out_dir / rel_f
                            dst_f.parent.mkdir(parents=True, exist_ok=True)
                            shutil.copy2(src_f, dst_f)
                    os.chmod(out_dir / "gradlew", 0o755)
                    wrapper_bootstrapped = True
                    wrapper_note = f"Bootstrapped cleanly in isolated temp dir via {gradle_bin}"
                else:
                    wrapper_note = f"Wrapper command exited {p.returncode}: {p.stdout[-200:]}"
        else:
            wrapper_note = (
                "No local gradle binary found; gradlew/gradle-wrapper.jar were not generated. "
                "Install Gradle once (`brew install gradle` / `sdk install gradle` / Android Studio) and run `gradle wrapper` inside the project."
            )

    # 15. Optional 16KB-aligned Rust JNI native engine scaffold
    rust_jni_files: list[str] = []
    if with_rust_jni:
        jni_pkg = package_name.replace("_", "_1").replace(".", "_")
        lib_base = re.sub(r"[^a-z0-9_]", "_", package_name.split(".")[-1].lower()) or "native_core"
        if lib_base[0].isdigit():
            lib_base = f"app_{lib_base}"
        lib_so_name = f"{lib_base}_jni"

        _write(
            out_dir / "rust" / ".cargo" / "config.toml",
            """[target.aarch64-linux-android]
# Mandatory 16KB ELF64 page alignment for Android 15+/Google Play API 35+
# Linker/CC/AR are auto-configured by scripts/build-rust-android.sh from ANDROID_NDK_HOME/ANDROID_HOME.
rustflags = ["-C", "link-arg=-Wl,-z,max-page-size=16384"]
""",
        )
        _write(
            out_dir / "rust" / "Cargo.toml",
            f"""[package]
name = "{lib_so_name}"
version = "0.1.0"
edition = "2021"

[lib]
name = "{lib_so_name}"
crate-type = ["cdylib"]

[target.'cfg(target_os = "android")'.dependencies]
jni = "0.21"
""",
        )
        _write(
            out_dir / "rust" / "src" / "lib.rs",
            f"""#[cfg(target_os = "android")]
mod android_jni {{
    use jni::objects::JClass;
    use jni::sys::jstring;
    use jni::JNIEnv;

    #[no_mangle]
    pub extern "system" fn Java_{jni_pkg}_bridge_NativeBridge_nativeVersion(
        env: JNIEnv,
        _class: JClass,
    ) -> jstring {{
        env.new_string("0.1.0")
            .map(|s| s.into_raw())
            .unwrap_or(std::ptr::null_mut())
    }}
}}

pub fn engine_version() -> &'static str {{
    "0.1.0"
}}

#[cfg(test)]
mod tests {{
    use super::*;

    #[test]
    fn returns_version() {{
        assert_eq!(engine_version(), "0.1.0");
    }}
}}
""",
        )
        _write(
            java_root / "bridge" / "NativeBridge.kt",
            f"""package {package_name}.bridge

object NativeBridge {{
    val loaded: Boolean = runCatching {{
        System.loadLibrary("{lib_so_name}")
        true
    }}.getOrDefault(false)

    @JvmStatic
    external fun nativeVersion(): String

    fun versionOrFallback(): String = if (loaded) {{
        runCatching {{ nativeVersion() }}.getOrDefault("error")
    }} else {{
        "unavailable"
    }}
}}
""",
        )
        build_sh = out_dir / "scripts" / "build-rust-android.sh"
        _write(
            build_sh,
            f"""#!/usr/bin/env bash
set -euo pipefail

JSON_MODE=0
for arg in "$@"; do
  case "$arg" in
    --json) JSON_MODE=1 ;;
    -y|--yes|--non-interactive) ;;
  esac
done

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
SDK_DIR="${{ANDROID_HOME:-${{ANDROID_SDK_ROOT:-$HOME/Android/Sdk}}}}"
NDK_DIR="${{ANDROID_NDK_HOME:-${{NDK_HOME:-}}}}"

if [[ -z "$NDK_DIR" && -d "$SDK_DIR/ndk" ]]; then
  NDK_DIR="$(ls -1d "$SDK_DIR/ndk"/* 2>/dev/null | sort -V | tail -n 1 || true)"
fi

if [[ -z "$NDK_DIR" || ! -d "$NDK_DIR/toolchains/llvm/prebuilt" ]]; then
  MSG="Android NDK not found. Install via sdkmanager \\"ndk;29.0.14206865\\" or set ANDROID_NDK_HOME."
  if [[ "$JSON_MODE" == "1" ]]; then
    printf '{{"ok":false,"error":"%s"}}\\n' "$MSG"
  else
    echo "[ERROR] $MSG" >&2
  fi
  exit 1
fi

HOST_TAG="$(ls -1 "$NDK_DIR/toolchains/llvm/prebuilt" | head -n 1)"
NDK_BIN="$NDK_DIR/toolchains/llvm/prebuilt/$HOST_TAG/bin"
export CARGO_TARGET_AARCH64_LINUX_ANDROID_LINKER="$NDK_BIN/aarch64-linux-android24-clang"
export CC_aarch64_linux_android="$NDK_BIN/aarch64-linux-android24-clang"
export CXX_aarch64_linux_android="$NDK_BIN/aarch64-linux-android24-clang++"
export AR_aarch64_linux_android="$NDK_BIN/llvm-ar"
export CARGO_TARGET_AARCH64_LINUX_ANDROID_RUSTFLAGS="-C link-arg=-Wl,-z,max-page-size=16384"

cd "$ROOT_DIR/rust"
cargo build --release --target aarch64-linux-android

OUT_DIR="$ROOT_DIR/app/src/main/jniLibs/arm64-v8a"
mkdir -p "$OUT_DIR"
SO_OUT="$OUT_DIR/lib{lib_so_name}.so"
cp "target/aarch64-linux-android/release/lib{lib_so_name}.so" "$SO_OUT"

if [[ "$JSON_MODE" == "1" ]]; then
  SIZE_BYTES="$(wc -c < "$SO_OUT" | tr -d ' ')"
  printf '{{"ok":true,"so_path":"%s","size_bytes":%s,"ndk_dir":"%s"}}\\n' "$SO_OUT" "$SIZE_BYTES" "$NDK_DIR"
else
  echo "[OK] Built 16KB-aligned JNI library: $SO_OUT"
fi
""",
        )
        os.chmod(build_sh, 0o755)
        rust_jni_files = [
            "rust/.cargo/config.toml",
            "rust/Cargo.toml",
            "rust/src/lib.rs",
            f"app/src/main/java/{pkg_path.as_posix()}/bridge/NativeBridge.kt",
            "scripts/build-rust-android.sh",
        ]

    # 16. Optional 2026 OSS Library Arsenal packs / libs injection
    catalog_result = None
    if packs or libs:
        catalog_result = aib_catalog.install_into_project(
            project_dir=out_dir,
            packs=packs or [],
            libs=libs or [],
            write_starters=True,
        )
        if not catalog_result.get("ok"):
            raise ValueError(catalog_result.get("error", "Failed to inject requested OSS packs/libs"))

    return {
        "ok": True,
        "app_name": app_name,
        "package_name": package_name,
        "out_dir": str(out_dir),
        "profile": profile_name,
        "versions": prof,
        "sdk_dir": sdk_dir,
        "china_mirror": china_mirror,
        "with_rust_jni": with_rust_jni,
        "rust_jni_files": rust_jni_files,
        "wrapper_bootstrapped": wrapper_bootstrapped,
        "wrapper_note": wrapper_note,
        "icon_files": icon_files,
        "oss_catalog_injection": catalog_result,
        "next_steps": (
            []
            if wrapper_bootstrapped or not bootstrap_wrapper
            else [f"cd {out_dir} && gradle wrapper --gradle-version {prof['gradle']}"]
        ) + (["./scripts/build-rust-android.sh --yes --json"] if with_rust_jni else []) + [f"aibridge audit {out_dir} --json"],
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="AIBridge Zero-Pitfall Modern Android Project Scaffolder")
    ap.add_argument("--name", required=True, help="Human-readable app name (e.g. QuickNote)")
    ap.add_argument("--package", required=True, dest="package_name", help="Android applicationId (e.g. com.indie.quicknote)")
    ap.add_argument("--out", required=True, help="Output directory path")
    ap.add_argument("--profile", choices=["auto", "agp9_gradle9", "agp8_gradle8"], default="auto", help="Golden version profile")
    ap.add_argument("--china-mirror", action="store_true", help="Pre-configure Aliyun Maven mirrors in settings.gradle.kts")
    ap.add_argument("--packs", default="", help="Comma-separated OSS preset packs (e.g. ui_delight,motion_fx,micro_ux,audio_pro)")
    ap.add_argument("--libs", default="", help="Comma-separated individual OSS library IDs from data/oss_catalog.json")
    ap.add_argument("--with-rust-jni", action="store_true", help="Include a 16KB ELF64-aligned Rust cdylib JNI bridge template")
    ap.add_argument("--no-wrapper-bootstrap", action="store_true", help="Skip invoking local gradle wrapper bootstrap")
    ap.add_argument("--force", action="store_true", help="Overwrite files if --out already exists and is non-empty")
    ap.add_argument("--json", action="store_true", help="Emit JSON output")
    ap.add_argument("-y", "--yes", "--non-interactive", action="store_true", help="Non-interactive mode")
    args = ap.parse_args()

    packs = [x.strip() for x in args.packs.split(",") if x.strip()]
    libs = [x.strip() for x in args.libs.split(",") if x.strip()]
    res = scaffold_project(
        app_name=args.name,
        package_name=args.package_name,
        out_dir=Path(args.out).expanduser().resolve(),
        profile_name=args.profile,
        china_mirror=args.china_mirror,
        bootstrap_wrapper=not args.no_wrapper_bootstrap,
        packs=packs or None,
        libs=libs or None,
        with_rust_jni=args.with_rust_jni,
        force=args.force,
    )
    if args.json:
        print(json.dumps(res, indent=2, ensure_ascii=False))
    else:
        print(f"[OK] Scaffolded '{res['app_name']}' ({res['package_name']}) at {res['out_dir']}")
        print(f"     Profile: {res['profile']} (Gradle {res['versions']['gradle']}, AGP {res['versions']['agp']}, Compose BOM {res['versions']['compose_bom']})")
        print(f"     Wrapper: {res['wrapper_note']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
