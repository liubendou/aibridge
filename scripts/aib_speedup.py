#!/usr/bin/env python3
"""
aib_speedup.py - Safe Gradle Build-Speed Analyzer & Optimizer for Android Projects (AIBridge v3.4)

Works on ANY existing or newly scaffolded Android/KMP Gradle project (zero root, zero SDK needed).
Detects common causes of slow local/AI inner-loop builds:
  - Missing org.gradle.parallel / org.gradle.caching / org.gradle.configuration-cache
  - Missing or undersized org.gradle.jvmargs (-Xmx / MaxMetaspaceSize)
  - Missing android.nonTransitiveRClass / kotlin.caching.enabled / disabled kotlin.incremental
  - Legacy android.enableJetifier=true (slows every dependency transform)
  - Legacy kotlin-kapt usage (recommend KSP migration for 20-40% faster Kotlin builds)
  - Dynamic ('+') or -SNAPSHOT dependency versions causing repeated network checks
  - Stale / bloated Gradle or Kotlin daemon pile-ups

With --apply, applies ONLY safe, reversible gradle.properties flags (never deletes kapt/Jetifier
or mutates build.gradle files automatically).

Usage:
  aibridge speedup /path/to/MyApp --json
  aibridge speedup /path/to/MyApp --apply --json
"""
from __future__ import annotations

import argparse
import contextlib
import json
import os
import re
import sys
from pathlib import Path

try:
    from aibridge._common import load_script_module
except ImportError:
    _ROOT = str(Path(__file__).resolve().parent.parent)
    if _ROOT not in sys.path:
        sys.path.insert(0, _ROOT)
    from aibridge._common import load_script_module


_IMPACT_PENALTY = {"high": 15, "medium": 10, "low": 5}
_SKIP_DIRS = frozenset({".git", ".gradle", "build", ".idea", "node_modules", ".cxx"})


def _host_ram_gb() -> float:
    try:
        if hasattr(os, "sysconf"):
            pages = os.sysconf("SC_PHYS_PAGES")
            page_sz = os.sysconf("SC_PAGE_SIZE")
            if pages > 0 and page_sz > 0:
                return round((pages * page_sz) / (1024 ** 3), 1)
    except Exception:
        pass
    return 0.0


def _recommended_jvmargs(ram_gb: float) -> tuple[str, int]:
    """Return (recommended jvmargs string, min acceptable Xmx MB)."""
    if ram_gb >= 16.0:
        return "-Xmx4g -XX:MaxMetaspaceSize=1g -Dfile.encoding=UTF-8", 2048
    if ram_gb >= 10.0:
        return "-Xmx3g -XX:MaxMetaspaceSize=768m -Dfile.encoding=UTF-8", 2048
    return "-Xmx2048m -XX:MaxMetaspaceSize=512m -Dfile.encoding=UTF-8", 2048


def _parse_xmx_mb(jvmargs: str) -> int:
    m = re.search(r"-Xmx(\d+)\s*([kmgKMG])?", jvmargs or "")
    if not m:
        return 0
    val = int(m.group(1))
    unit = (m.group(2) or "m").lower()
    if unit == "g":
        return val * 1024
    if unit == "k":
        return max(1, val // 1024)
    return val


def _parse_properties(path: Path) -> dict[str, str]:
    props: dict[str, str] = {}
    if not path.is_file():
        return props
    for raw in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw.strip()
        if not line or line.startswith(("#", "!")):
            continue
        m = re.match(r"^([A-Za-z0-9_.-]+)\s*[:=]\s*(.*)$", line)
        if m:
            props[m.group(1).strip()] = m.group(2).strip()
    return props


def _iter_gradle_files(project_dir: Path):
    for cur, dirs, files in os.walk(project_dir):
        dirs[:] = [d for d in dirs if d not in _SKIP_DIRS]
        for fn in files:
            if fn in ("build.gradle", "build.gradle.kts", "settings.gradle", "settings.gradle.kts", "libs.versions.toml"):
                yield Path(cur) / fn


def analyze_project(project_dir: Path) -> dict:
    pdir = Path(project_dir).expanduser().resolve()
    if not pdir.is_dir():
        return {"ok": False, "error": f"Project directory does not exist: {pdir}"}

    has_gradle = any(
        (pdir / name).is_file()
        for name in ("settings.gradle.kts", "settings.gradle", "build.gradle.kts", "build.gradle")
    )
    if not has_gradle:
        return {"ok": False, "error": f"Not a Gradle project (no settings.gradle(.kts) or build.gradle(.kts) in {pdir})"}

    gp_path = pdir / "gradle.properties"
    props = _parse_properties(gp_path)
    ram_gb = _host_ram_gb()
    rec_jvm, min_xmx = _recommended_jvmargs(ram_gb)

    checks: list[dict] = []

    def add_prop_check(cid: str, key: str, expected: str, title: str, impact: str, fix: str, only_if_explicit_false: bool = False):
        cur = props.get(key, "")
        ok = (cur.lower() != "false") if only_if_explicit_false else (cur.lower() == expected.lower())
        checks.append({
            "id": cid,
            "category": "gradle_properties",
            "status": "ok" if ok else "opportunity",
            "impact": impact,
            "title": title,
            "current": cur or "(unset)",
            "recommended": expected,
            "auto_fixable": not ok,
            "prop_key": key,
            "prop_value": expected,
            "fix": "" if ok else fix,
        })

    add_prop_check(
        "GRADLE-PARALLEL", "org.gradle.parallel", "true",
        "Enable parallel multi-module execution", "medium",
        "Add `org.gradle.parallel=true` to gradle.properties.",
    )
    add_prop_check(
        "GRADLE-CACHE", "org.gradle.caching", "true",
        "Enable local Gradle build cache", "high",
        "Add `org.gradle.caching=true` to gradle.properties so unchanged task outputs are reused.",
    )
    add_prop_check(
        "GRADLE-CONFIG-CACHE", "org.gradle.configuration-cache", "true",
        "Enable Gradle configuration cache (cuts repeat config phase from seconds to ms)", "high",
        "Add `org.gradle.configuration-cache=true` (and `org.gradle.configuration-cache.problems=warn` for gradual migration).",
    )
    if props.get("org.gradle.configuration-cache", "").lower() != "true" and not props.get("org.gradle.configuration-cache.problems"):
        checks.append({
            "id": "GRADLE-CONFIG-CACHE-WARN",
            "category": "gradle_properties",
            "status": "opportunity",
            "impact": "low",
            "title": "Set configuration-cache.problems=warn during migration",
            "current": "(unset)",
            "recommended": "warn",
            "auto_fixable": True,
            "prop_key": "org.gradle.configuration-cache.problems",
            "prop_value": "warn",
            "fix": "Add `org.gradle.configuration-cache.problems=warn` so a single legacy plugin does not hard-fail builds while enabling configuration cache.",
        })
    add_prop_check(
        "AGP-NON-TRANSITIVE-R", "android.nonTransitiveRClass", "true",
        "Enable non-transitive R classes", "medium",
        "Add `android.nonTransitiveRClass=true` to avoid recompiling modules when upstream resources change.",
    )
    add_prop_check(
        "KOTLIN-CACHING", "kotlin.caching.enabled", "true",
        "Enable Kotlin compiler build cache", "medium",
        "Add `kotlin.caching.enabled=true` to gradle.properties.",
    )
    add_prop_check(
        "KOTLIN-INCREMENTAL", "kotlin.incremental", "true",
        "Keep Kotlin incremental compilation enabled", "high",
        "Remove `kotlin.incremental=false` (or set `kotlin.incremental=true`).",
        only_if_explicit_false=True,
    )

    cur_jvm = props.get("org.gradle.jvmargs", "")
    cur_xmx = _parse_xmx_mb(cur_jvm)
    jvm_ok = cur_xmx >= min_xmx
    checks.append({
        "id": "GRADLE-JVMARGS",
        "category": "gradle_properties",
        "status": "ok" if jvm_ok else "opportunity",
        "impact": "medium",
        "title": "Configure explicit Gradle JVM heap & Metaspace",
        "current": cur_jvm or "(unset; defaults to 512m)",
        "recommended": rec_jvm,
        "auto_fixable": not jvm_ok,
        "prop_key": "org.gradle.jvmargs",
        "prop_value": rec_jvm,
        "fix": "" if jvm_ok else f"Set `org.gradle.jvmargs={rec_jvm}` (detected host RAM: {ram_gb or 'unknown'} GB).",
    })

    jetifier_on = props.get("android.enableJetifier", "").lower() == "true"
    checks.append({
        "id": "AGP-JETIFIER",
        "category": "legacy",
        "status": "warn" if jetifier_on else "ok",
        "impact": "medium",
        "title": "Avoid legacy android.enableJetifier=true",
        "current": "true" if jetifier_on else (props.get("android.enableJetifier") or "false (default)"),
        "recommended": "false",
        "auto_fixable": False,
        "fix": "Run `./gradlew checkJetifier` and set `android.enableJetifier=false` once no old Support-Library jars remain." if jetifier_on else "",
    })

    kapt_hits: list[str] = []
    dyn_hits: list[str] = []
    for gf in _iter_gradle_files(pdir):
        rel = gf.relative_to(pdir).as_posix()
        txt = gf.read_text(encoding="utf-8", errors="ignore")
        if re.search(r'(?m)^\s*kapt\s*\(|kotlin-kapt|org\.jetbrains\.kotlin\.kapt|kotlin\s*\(\s*["\']kapt["\']\s*\)', txt):
            kapt_hits.append(rel)
        if re.search(
            r'["\'][A-Za-z0-9_.-]+:[A-Za-z0-9_.-]+:[^"\']*(?:\+|-SNAPSHOT)["\']'
            r'|^\s*[A-Za-z0-9_.-]+\s*=\s*["\'](?:\d+\.)*\+["\']'
            r'|^\s*[A-Za-z0-9_.-]+\s*=\s*["\'][^"\']+-SNAPSHOT["\']',
            txt,
            flags=re.MULTILINE,
        ):
            dyn_hits.append(rel)

    checks.append({
        "id": "KOTLIN-KAPT",
        "category": "plugins",
        "status": "warn" if kapt_hits else "ok",
        "impact": "high",
        "title": "Replace legacy kotlin-kapt with KSP",
        "current": f"Found in: {', '.join(kapt_hits[:5])}" if kapt_hits else "none",
        "recommended": "com.google.devtools.ksp",
        "auto_fixable": False,
        "fix": "Migrate annotation processors (Room, Moshi, Hilt/Glide) from kapt to KSP; typically speeds up Kotlin compilation by 20-40% and removes stub generation." if kapt_hits else "",
    })
    checks.append({
        "id": "DYNAMIC-VERSIONS",
        "category": "dependencies",
        "status": "warn" if dyn_hits else "ok",
        "impact": "low",
        "title": "Pin dynamic ('+') or -SNAPSHOT dependency versions",
        "current": f"Found in: {', '.join(dyn_hits[:5])}" if dyn_hits else "none",
        "recommended": "Pinned versions in gradle/libs.versions.toml",
        "auto_fixable": False,
        "fix": "Replace '+' or '-SNAPSHOT' versions with fixed versions so Gradle avoids extra remote metadata checks and produces reproducible builds." if dyn_hits else "",
    })

    daemon_info: dict = {}
    with contextlib.suppress(Exception):
        aib_doctor = load_script_module("aib_doctor", __package__, __file__)
        daemon_info = aib_doctor.detect_gradle_daemons(clean=False)
    if daemon_info:
        d_warn = daemon_info.get("status") == "warn"
        checks.append({
            "id": "GRADLE-DAEMONS",
            "category": "runtime",
            "status": "warn" if d_warn else "ok",
            "impact": "medium",
            "title": "Check for stale Gradle/Kotlin daemon pile-up",
            "current": f"{daemon_info.get('daemon_count', 0)} daemon(s), {daemon_info.get('total_rss_mb', 0.0)} MiB RSS",
            "recommended": "<= 2 daemons, <= 4096 MiB RSS",
            "auto_fixable": False,
            "fix": "Run `aibridge doctor --clean-daemons` to stop stale Gradle/Kotlin daemons and reclaim RAM." if d_warn else "",
        })

    penalty = sum(_IMPACT_PENALTY.get(c["impact"], 5) for c in checks if c["status"] != "ok")
    score = max(0, 100 - penalty)
    auto_fixable = [c for c in checks if c["auto_fixable"]]
    manual_items = [c for c in checks if c["status"] != "ok" and not c["auto_fixable"]]

    return {
        "ok": True,
        "project_dir": str(pdir),
        "gradle_properties_exists": gp_path.is_file(),
        "host_ram_gb": ram_gb,
        "score": score,
        "opportunity_count": sum(1 for c in checks if c["status"] != "ok"),
        "auto_fixable_count": len(auto_fixable),
        "manual_count": len(manual_items),
        "checks": checks,
        "manual_items": manual_items,
        "inner_loop_tip": "Use `aibridge run` (or MCP `aib_run`) to build only the connected device's ABI, install with `--fastdeploy`, launch via deep link, and return screenshot + logcat in one step.",
    }


def apply_safe_fixes(project_dir: Path) -> dict:
    pdir = Path(project_dir).expanduser().resolve()
    before = analyze_project(pdir)
    if not before.get("ok"):
        return before

    to_apply = [(c["prop_key"], c["prop_value"]) for c in before["checks"] if c["auto_fixable"] and c.get("prop_key")]
    if not to_apply:
        return {
            "ok": True,
            "project_dir": str(pdir),
            "before_score": before["score"],
            "after_score": before["score"],
            "applied_changes": [],
            "remaining_manual_items": before["manual_items"],
            "note": "All safe gradle.properties build-speed optimizations are already enabled.",
        }

    gp_path = pdir / "gradle.properties"
    lines = gp_path.read_text(encoding="utf-8", errors="ignore").splitlines() if gp_path.is_file() else []
    applied: list[str] = []
    appends: list[str] = []

    for key, val in to_apply:
        pat = re.compile(rf"^(\s*){re.escape(key)}\s*[:=].*$")
        replaced = False
        for i, ln in enumerate(lines):
            if pat.match(ln):
                lines[i] = f"{key}={val}"
                replaced = True
                applied.append(f"updated {key}={val}")
                break
        if not replaced:
            appends.append(f"{key}={val}")
            applied.append(f"added {key}={val}")

    if appends:
        if lines and lines[-1].strip():
            lines.append("")
        lines.append("# Added by AIBridge build-speed optimizer (`aibridge speedup --apply`)")
        lines.extend(appends)

    gp_path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    after = analyze_project(pdir)
    return {
        "ok": True,
        "project_dir": str(pdir),
        "before_score": before["score"],
        "after_score": after["score"],
        "applied_changes": applied,
        "remaining_manual_items": after["manual_items"],
        "note": f"Updated {gp_path.name} ({len(applied)} safe flag(s)). Score: {before['score']} -> {after['score']}/100.",
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Analyze and safely optimize Android Gradle build speed")
    ap.add_argument("project_dir", nargs="?", default=".", help="Path to Android/Gradle project (default: current directory)")
    ap.add_argument("--apply", action="store_true", help="Apply safe, reversible gradle.properties optimizations")
    ap.add_argument("--json", action="store_true", help="Emit JSON output")
    ap.add_argument("-y", "--yes", "--non-interactive", action="store_true", help="Non-interactive mode")
    args = ap.parse_args()

    res = apply_safe_fixes(Path(args.project_dir)) if args.apply else analyze_project(Path(args.project_dir))
    if args.json:
        print(json.dumps(res, indent=2, ensure_ascii=False))
    else:
        if not res.get("ok"):
            print(f"[ERROR] {res.get('error')}", file=sys.stderr)
            return 1
        if args.apply:
            print(f"[OK] {res['note']}")
            for ch in res["applied_changes"]:
                print(f"  + {ch}")
            if res["remaining_manual_items"]:
                print("\nManual items (not edited automatically):")
                for m in res["remaining_manual_items"]:
                    print(f"  - [{m['impact'].upper()}] {m['title']}: {m['fix']}")
        else:
            print(f"=== AIBridge Gradle Speedup Report [{res['score']}/100] ===")
            for c in res["checks"]:
                tag = "OK  " if c["status"] == "ok" else ("FIX " if c["auto_fixable"] else "WARN")
                print(f"  [{tag}] {c['id']}: {c['title']} ({c['current']})")
                if c["fix"]:
                    print(f"         -> {c['fix']}")
            if res["auto_fixable_count"]:
                print(f"\nRun `aibridge speedup {res['project_dir']} --apply` to apply {res['auto_fixable_count']} safe gradle.properties fix(es).")
    return 0 if res.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
