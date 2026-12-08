#!/usr/bin/env python3
"""
aib_security_audit.py - 12-Point Android Zero-Pitfall & Security Static Auditor for AIBridge (v3.0)
Scans any Android project for hardcoded secrets, keystore leaks, cleartext traffic, exported
components, SSL bypass, WebView injection, Android 14-16 foregroundServiceType crashes,
Android 15-16 Edge-to-Edge omissions, R8/ProGuard misconfiguration, and AGP 9 Kotlin conflicts.

Usage:
  python3 scripts/aib_security_audit.py /path/to/android_project --json --yes
"""
import argparse
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ANDROID_NS = "{http://schemas.android.com/apk/res/android}"

SECRET_PATTERNS = [
    ("Google/Firebase API Key", re.compile(r"AIza[0-9A-Za-z\-_]{35}")),
    ("OpenAI / Anthropic Secret Key", re.compile(r"\bsk-(?:proj-|ant-)?[A-Za-z0-9_\-]{20,}")),
    ("GitHub Personal Access Token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}")),
    ("AWS Access Key ID", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("Private Key Material", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
]

SEVERITY_PENALTY = {"CRITICAL": 25, "HIGH": 15, "MEDIUM": 8, "LOW": 3}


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

    # 3-6 & 8-9. AndroidManifest.xml checks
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

            for tag in ("activity", "service", "receiver", "provider"):
                for comp in app.findall(tag):
                    comp_name = comp.attrib.get(f"{ANDROID_NS}name", tag)
                    exported = comp.attrib.get(f"{ANDROID_NS}exported")
                    perm = comp.attrib.get(f"{ANDROID_NS}permission")
                    if tag == "service" and comp.attrib.get(f"{ANDROID_NS}foregroundServiceType"):
                        has_fgs_type_declared = True
                    is_launcher = any(
                        act.attrib.get(f"{ANDROID_NS}name") == "android.intent.action.MAIN"
                        for flt in comp.findall("intent-filter")
                        for act in flt.findall("action")
                    )
                    if exported == "true" and not perm and not is_launcher:
                        add(
                            "SEC-05-EXPORTED", "HIGH", f"Exported {tag} without permission guard: {comp_name}", rel, 0,
                            "Any installed app on the device can invoke this component directly.",
                            f"Set android:exported=\"false\" on {comp_name} unless external apps truly need it (then add android:permission).",
                        )

    # Source-level security & Android 14-16 crash pitfalls
    code_files = list(_iter_files(project_dir, {".kt", ".java"}))
    has_activity = False
    has_edge_to_edge = False
    start_fg_sites: list[tuple[str, int]] = []

    for cf in code_files:
        rel = str(cf.relative_to(project_dir))
        txt = cf.read_text(encoding="utf-8", errors="ignore")
        lines = txt.splitlines()

        if re.search(r":\s*(?:ComponentActivity|AppCompatActivity|Activity)\b|extends\s+(?:ComponentActivity|AppCompatActivity|Activity)\b", txt):
            has_activity = True
        if "enableEdgeToEdge(" in txt or "WindowCompat.setDecorFitsSystemWindows" in txt:
            has_edge_to_edge = True

        for idx, ln in enumerate(lines, 1):
            if "onReceivedSslError" in ln or "ALLOW_ALL_HOSTNAME_VERIFIER" in ln:
                if "proceed()" in txt or "ALLOW_ALL_HOSTNAME_VERIFIER" in ln:
                    add(
                        "SEC-06-SSL-BYPASS", "CRITICAL", "Insecure SSL/TLS certificate bypass detected", rel, idx,
                        "Bypassing TLS certificate verification exposes all traffic to MITM and causes Google Play rejection.",
                        "Remove custom SSL bypasses / handler.proceed() and trust standard system CAs or network_security_config.",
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

    if start_fg_sites and not has_fgs_type_declared:
        rel, ln = start_fg_sites[0]
        add(
            "PITFALL-09-FGS-TYPE", "HIGH", "startForeground() called without android:foregroundServiceType in Manifest", rel, ln,
            "Android 14-16 immediately throws MissingForegroundServiceTypeException and crashes the app.",
            "Declare android:foregroundServiceType=\"...\" on the <service> tag and request the matching FOREGROUND_SERVICE_* permission.",
        )

    if has_activity and not has_edge_to_edge:
        add(
            "PITFALL-10-EDGE-TO-EDGE", "MEDIUM", "Missing enableEdgeToEdge() for Android 15-16 mandatory Edge-to-Edge",
            "(Activity files)", 0,
            "Android 15/16 enforces edge-to-edge by default; unadapted apps suffer clipped top bars and buttons hidden under the nav bar.",
            "Call enableEdgeToEdge() before setContent{} in ComponentActivity and apply Scaffold/WindowInsets padding.",
        )

    # Gradle / AGP 9 / R8 checks
    gradle_files = list(_iter_files(project_dir, {".kts", ".gradle"}))
    uses_agp9 = False
    has_legacy_kotlin_android = False
    has_minify_enabled = False
    for gf in gradle_files:
        rel = str(gf.relative_to(project_dir))
        txt = gf.read_text(encoding="utf-8", errors="ignore")
        if re.search(r'agp\s*=\s*"9\.|com\.android\.application["\']?\s*\)\s*version\s*["\']9\.', txt):
            uses_agp9 = True
        if "org.jetbrains.kotlin.android" in txt and "apply false" not in txt:
            has_legacy_kotlin_android = True
        if re.search(r"isMinifyEnabled\s*=\s*true|minifyEnabled\s+true", txt):
            has_minify_enabled = True

    if (project_dir / "gradle" / "libs.versions.toml").is_file():
        toml_txt = (project_dir / "gradle" / "libs.versions.toml").read_text(encoding="utf-8", errors="ignore")
        if re.search(r'agp\s*=\s*"9\.', toml_txt):
            uses_agp9 = True

    if uses_agp9 and has_legacy_kotlin_android:
        add(
            "PITFALL-12-AGP9-KOTLIN", "HIGH", "AGP 9.0+ built-in Kotlin conflicts with legacy org.jetbrains.kotlin.android plugin",
            "app/build.gradle.kts", 0,
            "AGP 9.0+ enables built-in Kotlin by default; applying org.jetbrains.kotlin.android causes build failure.",
            "Remove org.jetbrains.kotlin.android from module plugins{} and keep only com.android.application + org.jetbrains.kotlin.plugin.compose.",
        )

    if gradle_files and not has_minify_enabled:
        add(
            "PITFALL-11-R8-MINIFY", "MEDIUM", "Release build does not enable R8 shrinking/obfuscation (isMinifyEnabled = true)",
            "app/build.gradle.kts", 0,
            "Shipping without R8 bloats APK size 2-4x and leaves class/method names completely unobfuscated.",
            "Enable isMinifyEnabled = true and isShrinkResources = true in buildTypes.release with tested proguard-rules.pro.",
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
    ap = argparse.ArgumentParser(description="AIBridge 12-Point Android Security & Pitfall Static Auditor")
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
        print(f"=== AIBridge Android Security & Pitfall Audit: {res['score']} / 100 ===")
        print("Counts:", res["summary"])
        for f in res["findings"]:
            loc = f"{f['file']}:{f['line']}" if f["line"] else f["file"]
            print(f"  [{f['severity']}] {f['id']} ({loc}) - {f['title']}")
            print(f"      Fix: {f['fix']}")
    return 0 if res["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
