#!/usr/bin/env python3
"""
aib_doctor.py - Zero-Pitfall Android Dev Environment Doctor + Auto-Fixer for AIBridge (v3.0)
Checks full JDK/javac availability (catching JRE-only mismatches like JDK 25 JRE + JDK 11 javac),
Android SDK/licenses/build-tools, disk space, Maven reachability, and connected Android devices.
With --auto-fix, installs portable Eclipse Temurin JDK 21 into ~/.aibridge/jdks/jdk-21 (zero sudo!).

Usage:
  python3 scripts/aib_doctor.py --json --yes
  python3 scripts/aib_doctor.py --auto-fix --json --yes
"""
from __future__ import annotations

import argparse
import glob
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
from pathlib import Path

try:
    from aibridge._common import (
        find_adb,
        find_android_sdk,
        load_script_module,
        resolve_data_file,
    )
except ImportError:
    _ROOT = str(Path(__file__).resolve().parent.parent)
    if _ROOT not in sys.path:
        sys.path.insert(0, _ROOT)
    from aibridge._common import (
        find_adb,
        find_android_sdk,
        load_script_module,
        resolve_data_file,
    )

ROOT = Path(__file__).resolve().parent.parent
PORTABLE_JDK_DIR = Path.home() / ".aibridge" / "jdks" / "jdk-21"


def _run(cmd: list[str], timeout: int = 8) -> tuple[int, str]:
    try:
        p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=timeout)
        return p.returncode, p.stdout.strip()
    except Exception as e:
        return -1, str(e)


def _probe_jdk_home(home: str) -> tuple[int, str, bool]:
    ext = ".exe" if os.name == "nt" else ""
    java_bin = os.path.join(home, "bin", f"java{ext}")
    javac_bin = os.path.join(home, "bin", f"javac{ext}")
    if not os.path.isfile(java_bin):
        return 0, "", False
    rc, out = _run([java_bin, "-version"])
    if rc != 0:
        return 0, out, False
    m = re.search(r'version "(\d+)(?:\.(\d+))?', out)
    major = int(m.group(1)) if m else 0
    if major == 1 and m and m.group(2):
        major = int(m.group(2))
    first_line = out.splitlines()[0] if out else ""
    return major, first_line, os.path.isfile(javac_bin)


def find_best_full_jdk() -> dict:
    """Find the best full JDK (with bin/javac, major >= 17) across portable dir, JAVA_HOME, PATH, and standard JVM dirs."""
    candidates: list[str] = []
    if PORTABLE_JDK_DIR.is_dir():
        candidates.append(str(PORTABLE_JDK_DIR))
    if os.environ.get("JAVA_HOME"):
        candidates.append(os.environ["JAVA_HOME"])
    java_on_path = shutil.which("java")
    if java_on_path:
        candidates.append(str(Path(os.path.realpath(java_on_path)).parent.parent))
    for pattern in ("/usr/lib/jvm/*", "/Library/Java/JavaVirtualMachines/*/Contents/Home", os.path.expanduser("~/Library/Java/JavaVirtualMachines/*/Contents/Home")):
        for p in sorted(glob.glob(pattern), reverse=True):
            if os.path.isdir(p):
                candidates.append(os.path.realpath(p))

    seen = set()
    best = None
    for cand in candidates:
        real = os.path.realpath(cand)
        if real in seen or not os.path.isdir(real):
            continue
        seen.add(real)
        major, raw, has_javac = _probe_jdk_home(real)
        if has_javac and major >= 17:
            score = (1 if major in (21, 17) else 0, major)
            if best is None or score > best["score"]:
                best = {"home": real, "major": major, "raw": raw, "score": score}
    return best or {}


def _semver_sort_key(filename: str) -> tuple[int, ...]:
    """Numeric version tuple so 21.0.10 sorts after 21.0.9 (not lexicographically before)."""
    return tuple(int(tok) for tok in re.findall(r"\d+", filename))


def _sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 256), b""):
            h.update(chunk)
    return h.hexdigest().lower()


def _safe_extract_tar(tf: tarfile.TarFile, dest_dir: str) -> None:
    if hasattr(tarfile, "data_filter"):
        tf.extractall(dest_dir, filter="data")
        return
    base = os.path.realpath(dest_dir)
    for member in tf.getmembers():
        if member.issym() or member.islnk():
            target = member.linkname
            if os.path.isabs(target):
                raise RuntimeError(f"Blocked absolute symlink in archive: {member.name}")
            resolved_link = os.path.realpath(os.path.join(base, os.path.dirname(member.name), target))
            if not (resolved_link == base or resolved_link.startswith(base + os.sep)):
                raise RuntimeError(f"Blocked escaping symlink in archive: {member.name}")
        out_path = os.path.realpath(os.path.join(base, member.name))
        if not (out_path == base or out_path.startswith(base + os.sep)):
            raise RuntimeError(f"Blocked path traversal in archive: {member.name}")
    tf.extractall(dest_dir)


def _fetch_sha256_from_url(sha_url: str) -> str:
    req = urllib.request.Request(sha_url, headers={"User-Agent": "aib-doctor/3.3"})
    txt = urllib.request.urlopen(req, timeout=15).read().decode("utf-8", errors="ignore").strip()
    m = re.search(r"\b([0-9a-fA-F]{64})\b", txt)
    if not m:
        raise RuntimeError(f"No SHA-256 digest found at {sha_url}")
    return m.group(1).lower()


def auto_install_portable_jdk21() -> dict:
    """Download & unpack official Eclipse Temurin JDK 21 into ~/.aibridge/jdks/jdk-21 (zero sudo, SHA-256 verified, Linux/macOS)."""
    sys_name = platform.system().lower()
    arch_raw = platform.machine().lower()
    arch = "x64" if arch_raw in ("x86_64", "amd64") else ("aarch64" if arch_raw in ("arm64", "aarch64") else arch_raw)
    if sys_name not in ("linux", "darwin") or arch not in ("x64", "aarch64"):
        return {"ok": False, "error": f"Auto JDK download supports Linux/macOS x64/aarch64; got {sys_name}/{arch}"}
    adoptium_os = "mac" if sys_name == "darwin" else "linux"

    # Each entry is (tar_url, expected_sha256_or_sha_url)
    download_specs: list[tuple[str, str]] = []
    if adoptium_os == "linux":
        try:
            tuna_idx = f"https://mirrors.tuna.tsinghua.edu.cn/Adoptium/21/jdk/{arch}/linux/"
            req = urllib.request.Request(tuna_idx, headers={"User-Agent": "aib-doctor/3.3"})
            html = urllib.request.urlopen(req, timeout=8).read().decode("utf-8", errors="ignore")
            tars = sorted(set(re.findall(r'href="(OpenJDK21U-jdk_[^"]+\.tar\.gz)"', html)), key=_semver_sort_key)
            if tars:
                latest = tars[-1]
                download_specs.append((tuna_idx + latest, tuna_idx + latest + ".sha256.txt"))
        except Exception:
            pass
    try:
        api_url = f"https://api.adoptium.net/v3/assets/latest/21/hotspot?os={adoptium_os}&architecture={arch}&image_type=jdk&vendor=eclipse"
        req = urllib.request.Request(api_url, headers={"User-Agent": "aib-doctor/3.3"})
        assets = json.loads(urllib.request.urlopen(req, timeout=15).read().decode("utf-8"))
        for item in assets:
            pkg = (item.get("binary") or {}).get("package") or {}
            if pkg.get("link") and pkg.get("checksum"):
                download_specs.append((pkg["link"], pkg["checksum"].lower()))
                break
    except Exception:
        pass
    if not download_specs:
        return {"ok": False, "error": "Unable to fetch verified Adoptium/TUNA JDK 21 metadata."}

    PORTABLE_JDK_DIR.parent.mkdir(parents=True, exist_ok=True)
    last_err = ""
    for url, sha_spec in download_specs:
        try:
            expected_sha = _fetch_sha256_from_url(sha_spec) if sha_spec.startswith("http") else sha_spec
            with tempfile.TemporaryDirectory() as tmp:
                tgz = os.path.join(tmp, "jdk21.tar.gz")
                req = urllib.request.Request(url, headers={"User-Agent": "aib-doctor/3.3"})
                with urllib.request.urlopen(req, timeout=180) as resp, open(tgz, "wb") as out_f:
                    shutil.copyfileobj(resp, out_f, length=1024 * 256)
                actual_sha = _sha256_file(tgz)
                if actual_sha != expected_sha:
                    raise RuntimeError(f"SHA-256 mismatch (expected {expected_sha[:16]}..., got {actual_sha[:16]}...)")
                extract_dir = os.path.join(tmp, "extract")
                os.makedirs(extract_dir, exist_ok=True)
                with tarfile.open(tgz, "r:gz") as tf:
                    _safe_extract_tar(tf, extract_dir)
                roots = [os.path.join(extract_dir, d) for d in os.listdir(extract_dir) if os.path.isdir(os.path.join(extract_dir, d))]
                if not roots:
                    raise RuntimeError("Empty JDK archive")
                jdk_src = os.path.join(roots[0], "Contents", "Home") if os.path.isdir(os.path.join(roots[0], "Contents", "Home")) else roots[0]
                if PORTABLE_JDK_DIR.exists():
                    shutil.rmtree(PORTABLE_JDK_DIR)
                shutil.move(jdk_src, str(PORTABLE_JDK_DIR))
                major, raw, has_javac = _probe_jdk_home(str(PORTABLE_JDK_DIR))
                if not has_javac or major < 21:
                    raise RuntimeError(f"Installed JDK failed verification: major={major}, javac={has_javac}")
                return {"ok": True, "home": str(PORTABLE_JDK_DIR), "major": major, "raw": raw, "sha256": actual_sha, "source": url}
        except Exception as e:
            last_err = f"{url}: {e}"
    return {"ok": False, "error": last_err}


def detect_jdk() -> dict:
    best = find_best_full_jdk()
    if best:
        major = best["major"]
        recommended_profile = "agp9_gradle9" if major >= 21 else "agp8_gradle8"
        return {
            "status": "ok",
            "version_major": major,
            "resolved_jdk_home": best["home"],
            "has_javac_in_home": True,
            "raw": best["raw"],
            "recommended_profile": recommended_profile,
            "note": f"Full JDK {major} (with javac) ready at {best['home']}.",
        }

    java = shutil.which("java")
    if not java:
        return {
            "status": "fail",
            "version_major": 0,
            "resolved_jdk_home": "",
            "has_javac_in_home": False,
            "raw": "java not found in PATH",
            "recommended_profile": "agp9_gradle9",
            "fix": "Run 'python3 scripts/aib_doctor.py --auto-fix --yes' to install zero-sudo Eclipse Temurin JDK 21 into ~/.aibridge/jdks/jdk-21.",
        }
    detected_home = str(Path(os.path.realpath(java)).parent.parent)
    major, raw, has_javac = _probe_jdk_home(detected_home)
    return {
        "status": "fail",
        "version_major": major,
        "resolved_jdk_home": "",
        "detected_home": detected_home,
        "has_javac_in_home": has_javac,
        "raw": raw,
        "recommended_profile": "agp9_gradle9",
        "note": f"Active runtime at {detected_home} is {'JRE-only (missing bin/javac)' if not has_javac else f'JDK {major} (< 17)'}.",
        "fix": "Run 'python3 scripts/aib_doctor.py --auto-fix --yes' to auto-install portable Eclipse Temurin JDK 21 (zero sudo).",
    }


def detect_android_sdk() -> dict:
    sdk_dir = find_android_sdk()
    if not sdk_dir:
        return {
            "status": "fail",
            "sdk_dir": "",
            "fix": "Install Android SDK command-line tools to ~/Android/Sdk and export ANDROID_HOME=~/Android/Sdk.",
        }

    platforms = sorted(
        [int(m.group(1)) for p in glob.glob(os.path.join(sdk_dir, "platforms", "android-*"))
         if (m := re.search(r"android-(\d+)$", p))]
    )
    build_tools = sorted([os.path.basename(p) for p in glob.glob(os.path.join(sdk_dir, "build-tools", "*"))])
    adb_bin = os.path.join(sdk_dir, "platform-tools", "adb")
    has_adb = os.path.isfile(adb_bin) or bool(shutil.which("adb"))
    licenses_dir = os.path.join(sdk_dir, "licenses")
    has_licenses = os.path.isdir(licenses_dir) and bool(os.listdir(licenses_dir))
    sdkmanager = (
        shutil.which("sdkmanager")
        or next(iter(glob.glob(os.path.join(sdk_dir, "cmdline-tools", "*", "bin", "sdkmanager"))), "")
    )

    issues = []
    fixes = []
    if not platforms:
        issues.append("No Android SDK platform installed")
        fixes.append(f"{sdkmanager or 'sdkmanager'} 'platforms;android-35' 'build-tools;35.0.0'")
    if not has_adb:
        issues.append("platform-tools (adb) missing")
        fixes.append(f"{sdkmanager or 'sdkmanager'} 'platform-tools'")
    if not has_licenses:
        issues.append("Android SDK licenses not accepted")
        fixes.append(f"yes | {sdkmanager or 'sdkmanager'} --licenses")

    return {
        "status": "ok" if not issues else "warn",
        "sdk_dir": sdk_dir,
        "platforms": platforms,
        "highest_platform": max(platforms) if platforms else 0,
        "build_tools": build_tools,
        "has_adb": has_adb,
        "has_licenses": has_licenses,
        "sdkmanager": sdkmanager,
        "issues": issues,
        "fixes": fixes,
    }


def detect_disk_and_caches() -> dict:
    home_usage = shutil.disk_usage(os.path.expanduser("~"))
    free_gb = round(home_usage.free / (1024 ** 3), 2)
    dists = sorted([os.path.basename(p) for p in glob.glob(os.path.expanduser("~/.gradle/wrapper/dists/*"))])
    return {
        "status": "ok" if free_gb >= 5.0 else "warn",
        "home_free_gb": free_gb,
        "cached_gradle_dists": dists,
        "fix": "" if free_gb >= 5.0 else "Free at least 5 GB in $HOME so Gradle caches and Android builds do not fail mid-compile.",
    }


def detect_maven_network() -> dict:
    import time

    def _probe(url: str) -> tuple[bool, float]:
        t0 = time.perf_counter()
        try:
            req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "aib-doctor/3.0"})
            with urllib.request.urlopen(req, timeout=5) as r:
                return (200 <= r.status < 400), round((time.perf_counter() - t0) * 1000, 1)
        except Exception:
            return False, -1.0

    google_ok, google_ms = _probe("https://dl.google.com/dl/android/maven2/master-index.xml")
    central_ok, central_ms = _probe("https://repo1.maven.org/maven2/")
    aliyun_ok, aliyun_ms = _probe("https://maven.aliyun.com/repository/public/")
    mirror_needed = (not (google_ok and central_ok)) or (aliyun_ok and central_ms > 0 and aliyun_ms * 1.8 < central_ms)
    return {
        "status": "ok" if (google_ok or aliyun_ok) else "warn",
        "google_maven_ok": google_ok,
        "google_maven_ms": google_ms,
        "maven_central_ok": central_ok,
        "maven_central_ms": central_ms,
        "aliyun_mirror_ok": aliyun_ok,
        "aliyun_mirror_ms": aliyun_ms,
        "recommend_china_mirror": mirror_needed,
        "note": (
            f"Aliyun Maven mirror is faster ({aliyun_ms}ms vs Central {central_ms}ms): pass --china-mirror to aib_scaffold.py."
            if mirror_needed and aliyun_ok
            else ("Direct Google Maven & Maven Central reachable." if not mirror_needed else "Maven mirrors slow/unreachable; use --china-mirror.")
        ),
    }


def detect_gradle_daemons(clean: bool = False) -> dict:
    """Detect Gradle/Kotlin daemon pile-up and optionally send SIGTERM to running daemons."""
    daemons = []
    cleaned = 0
    if os.name == "nt":
        return {"status": "ok", "daemon_count": 0, "total_rss_mb": 0.0, "cleaned_count": 0, "daemons": [], "note": "Gradle daemon inspection skipped on Windows."}
    my_pid = os.getpid()
    try:
        rc, out = _run(["ps", "-eo", "pid=,rss=,args="], timeout=5)
        if rc == 0:
            for ln in out.splitlines():
                parts = ln.strip().split(None, 2)
                if len(parts) < 3 or not (parts[0].isdigit() and parts[1].isdigit()):
                    continue
                pid = int(parts[0])
                if pid == my_pid:
                    continue
                cmdline = parts[2]
                is_java = "java" in os.path.basename(cmdline.split()[0]).lower()
                if not is_java:
                    continue
                if "org.gradle.launcher.daemon.bootstrap.GradleDaemon" in cmdline or "org.jetbrains.kotlin.daemon.KotlinCompileDaemon" in cmdline:
                    rss_mb = round(int(parts[1]) / 1024.0, 1)
                    kind = "KotlinCompileDaemon" if "KotlinCompileDaemon" in cmdline else "GradleDaemon"
                    daemons.append({"pid": pid, "rss_mb": rss_mb, "kind": kind})
    except Exception:
        pass

    remaining = daemons
    if clean and daemons:
        import signal as _sig
        import time as _time
        for d in daemons:
            try:
                os.kill(d["pid"], _sig.SIGTERM)
                cleaned += 1
            except OSError:
                pass
        _time.sleep(0.3)
        remaining = []
        for d in daemons:
            try:
                os.kill(d["pid"], 0)
                remaining.append(d)
            except OSError:
                pass
    daemons = remaining

    total_mb = round(sum(d["rss_mb"] for d in daemons), 1)
    pileup = len(daemons) > 2 or total_mb > 4096.0
    return {
        "status": "warn" if pileup else "ok",
        "daemon_count": len(daemons),
        "total_rss_mb": total_mb,
        "cleaned_count": cleaned,
        "daemons": daemons,
        "note": (
            f"Gradle Daemon Pile-up detected: {len(daemons)} JVM daemons consuming {total_mb} MiB RAM!"
            if pileup
            else f"{len(daemons)} active Gradle/Kotlin daemon(s) ({total_mb} MiB RAM)."
        ),
        "fix": "Run 'python3 scripts/aib_doctor.py --clean-daemons --yes' to stop stale Gradle/Kotlin daemons and reclaim RAM." if pileup else "",
    }


def detect_native_jni_toolchains(sdk_dir: str = "") -> dict:
    """Detect optional Rust + Android NDK JNI cross-compilation toolchain (non-failing info check)."""
    ndk_candidates: list[str] = []
    for env_key in ("ANDROID_NDK_HOME", "ANDROID_NDK_ROOT", "NDK_HOME"):
        val = os.environ.get(env_key, "").strip()
        if val and os.path.isdir(val):
            ndk_candidates.append(val)
    if sdk_dir:
        ndk_root = os.path.join(sdk_dir, "ndk")
        if os.path.isdir(ndk_root):
            for entry in sorted(os.listdir(ndk_root), key=_semver_sort_key, reverse=True):
                cand = os.path.join(ndk_root, entry)
                if os.path.isdir(cand):
                    ndk_candidates.append(cand)
        legacy_ndk = os.path.join(sdk_dir, "ndk-bundle")
        if os.path.isdir(legacy_ndk):
            ndk_candidates.append(legacy_ndk)

    ndk_dir = ""
    ndk_version = ""
    for cand in ndk_candidates:
        if os.path.isdir(os.path.join(cand, "toolchains", "llvm", "prebuilt")):
            ndk_dir = cand
            ndk_version = os.path.basename(cand.rstrip(os.sep))
            break

    rustc = shutil.which("rustc") or ""
    cargo = shutil.which("cargo") or ""
    rustup = shutil.which("rustup") or ""
    rust_targets: list[str] = []
    if rustup:
        rc, out = _run([rustup, "target", "list", "--installed"], timeout=6)
        if rc == 0:
            rust_targets = [ln.strip() for ln in out.splitlines() if ln.strip()]
    has_aarch64_android = "aarch64-linux-android" in rust_targets

    missing: list[str] = []
    recommended_cmds: list[str] = []
    if not ndk_dir:
        missing.append("Android NDK")
        recommended_cmds.append('sdkmanager "ndk;29.0.14206865"')
    if not rustc or not cargo:
        missing.append("Rust toolchain (rustc/cargo)")
        recommended_cmds.append("curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh")
    if rustup and not has_aarch64_android:
        missing.append("aarch64-linux-android Rust target")
        recommended_cmds.append("rustup target add aarch64-linux-android")
    elif not rustup and not has_aarch64_android:
        missing.append("aarch64-linux-android Rust target")

    ready = bool(ndk_dir and rustc and cargo and has_aarch64_android)
    note = (
        f"Rust/NDK JNI ready (NDK={ndk_version}, aarch64-linux-android installed)."
        if ready
        else f"Optional Rust/NDK JNI missing: {', '.join(missing)}."
    )
    return {
        "status": "ok" if ready else "info",
        "ready": ready,
        "ndk_dir": ndk_dir,
        "ndk_version": ndk_version,
        "rustc": rustc,
        "cargo": cargo,
        "rust_targets": rust_targets,
        "has_aarch64_android": has_aarch64_android,
        "note": note,
        "recommended_cmds": recommended_cmds,
    }


def detect_devices_and_aibridge() -> dict:
    jar_path = resolve_data_file("device", "prebuilt", "aibridge_agent.jar")
    adb = find_adb()
    devices = []
    if adb:
        rc, out = _run([adb, "devices", "-l"], timeout=5)
        if rc == 0:
            for ln in out.splitlines()[1:]:
                ln = ln.strip()
                if not ln:
                    continue
                parts = ln.split()
                if len(parts) >= 2:
                    devices.append({"serial": parts[0], "state": parts[1], "info": " ".join(parts[2:])})
    ready_cnt = len([d for d in devices if d["state"] == "device"])
    return {
        "status": "ok" if jar_path.is_file() else "warn",
        "aibridge_agent_jar_ready": jar_path.is_file(),
        "connected_devices": devices,
        "device_count": ready_cnt,
        "note": (
            f"{ready_cnt} Android device(s) ready for AIBridge."
            if ready_cnt
            else "No USB Android phone attached right now (offline Gradle build & security audit still work; plug in any Android 8-16 phone with USB Debugging for live QA)."
        ),
    }


def run_doctor(skip_network: bool = False, auto_fix: bool = False, clean_daemons: bool = False) -> dict:
    auto_fix_actions = []
    jdk = detect_jdk()
    if auto_fix and jdk["status"] != "ok":
        res = auto_install_portable_jdk21()
        auto_fix_actions.append({"action": "install_portable_jdk21", **res})
        jdk = detect_jdk()

    sdk = detect_android_sdk()
    if auto_fix and sdk.get("sdkmanager") and not sdk.get("has_licenses"):
        env = dict(os.environ)
        if jdk.get("resolved_jdk_home"):
            env["JAVA_HOME"] = jdk["resolved_jdk_home"]
        try:
            lp = subprocess.run(
                [sdk["sdkmanager"], "--licenses"],
                input="y\n" * 40, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env, timeout=30,
            )
            sdk = detect_android_sdk()
            lic_ok = lp.returncode == 0 and bool(sdk.get("has_licenses"))
            auto_fix_actions.append({"action": "accept_sdk_licenses", "ok": lic_ok, "exit_code": lp.returncode})
        except Exception as e:
            auto_fix_actions.append({"action": "accept_sdk_licenses", "ok": False, "error": str(e)})

    disk = detect_disk_and_caches()
    daemons = detect_gradle_daemons(clean=bool(clean_daemons))
    if auto_fix and daemons["status"] == "warn" and not clean_daemons:
        daemons = detect_gradle_daemons(clean=True)
        auto_fix_actions.append({"action": "clean_stale_gradle_daemons", "cleaned": daemons["cleaned_count"]})
    net = {"status": "skipped", "recommend_china_mirror": False} if skip_network else detect_maven_network()
    dev = detect_devices_and_aibridge()
    vm = {"status": "warn"}
    try:
        aib_vm = load_script_module("aib_vm", __package__, __file__)
        vs = aib_vm.vm_status()
        has_vm_backend = bool(vs["emulator_bin"] or vs["docker_bin"])
        vm = {
            "status": "ok" if has_vm_backend else "info",
            "kvm_available": vs["kvm_available"],
            "kvm_accessible": vs["kvm_accessible"],
            "emulator_installed": bool(vs["emulator_bin"]),
            "docker_installed": bool(vs["docker_bin"]),
            "avds": vs["avds"],
            "running_vms": vs["running_vms"],
            "note": (
                f"Virtual Edition {'ready' if has_vm_backend else 'not configured'} "
                f"(KVM={'yes' if vs['kvm_accessible'] else 'no'}, Emulator={'yes' if vs['emulator_bin'] else 'no'}, "
                f"AVDs={len(vs['avds'])}, Docker={'yes' if vs['docker_bin'] else 'no'})."
            ),
        }
    except Exception as e:
        vm = {"status": "warn", "note": str(e)}

    native_jni = detect_native_jni_toolchains(sdk.get("sdk_dir", ""))

    checks = {
        "jdk": jdk,
        "android_sdk": sdk,
        "native_jni": native_jni,
        "disk": disk,
        "gradle_daemons": daemons,
        "virtual_edition": vm,
        "network": net,
        "devices": dev,
    }
    statuses = [c["status"] for c in checks.values()]
    overall = "fail" if "fail" in statuses else ("warn" if "warn" in statuses else "ok")
    fixes = []
    for c in checks.values():
        if c.get("fix"):
            fixes.append(c["fix"])
        for f in c.get("fixes", []):
            if f:
                fixes.append(f)

    return {
        "ok": overall != "fail",
        "overall": overall,
        "resolved_jdk_home": jdk.get("resolved_jdk_home", ""),
        "recommended_scaffold_profile": jdk.get("recommended_profile", "agp9_gradle9"),
        "recommend_china_mirror": bool(net.get("recommend_china_mirror", False)),
        "auto_fix_actions": auto_fix_actions,
        "checks": checks,
        "fixes": fixes,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="AIBridge Android Zero-Pitfall Environment Doctor")
    ap.add_argument("--auto-fix", action="store_true", help="Automatically install zero-sudo Temurin JDK 21, accept SDK licenses & clean daemon pile-ups")
    ap.add_argument("--clean-daemons", action="store_true", help="Terminate running GradleDaemon / KotlinCompileDaemon processes to reclaim RAM")
    ap.add_argument("--skip-network", action="store_true", help="Skip Maven network probe")
    ap.add_argument("--json", action="store_true", help="Emit JSON output")
    ap.add_argument("-y", "--yes", "--non-interactive", action="store_true", help="Non-interactive mode")
    args = ap.parse_args()

    report = run_doctor(skip_network=args.skip_network, auto_fix=args.auto_fix, clean_daemons=args.clean_daemons)
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print(f"=== AIBridge Android Environment Doctor [{report['overall'].upper()}] ===")
        print(f"Resolved Full JDK            : {report['resolved_jdk_home'] or '(missing - pass --auto-fix)'}")
        print(f"Recommended Scaffold Profile : {report['recommended_scaffold_profile']}")
        for k, v in report["checks"].items():
            print(f"  [{v['status'].upper():4s}] {k}: {v.get('note') or v.get('raw') or v.get('sdk_dir') or ''}")
        if report["fixes"]:
            print("\nSuggested Fixes:")
            for f in report["fixes"]:
                print(f"  - {f}")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
