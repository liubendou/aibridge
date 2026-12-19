#!/usr/bin/env python3
"""
aib_vm.py - AIBridge Virtual Edition Manager (Android AVD + Docker Redroid + Full-VM Snapshots)
Gives zero-phone developers and CI pipelines full AIBridge automation on virtual Android 8-16 devices:
  - Auto-detects /dev/kvm hardware acceleration, Android SDK emulator/avdmanager, and Docker.
  - Creates, boots (GUI or headless -no-window), snapshots/restores (1-2s full VM rollback!),
    and stops official Android AVDs.
  - Launches, connects, and destroys Docker Redroid containers (e.g. redroid/redroid:16.0.0-latest).

Usage:
  python3 scripts/aib_vm.py status --json --yes
  python3 scripts/aib_vm.py avd-start --name Pixel_API35 --headless --json --yes
  python3 scripts/aib_vm.py snapshot-save --serial emulator-5554 --tag clean_login --json --yes
  python3 scripts/aib_vm.py snapshot-load --serial emulator-5554 --tag clean_login --json --yes
  python3 scripts/aib_vm.py redroid-start --port 5555 --json --yes
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

try:
    from aibridge._common import (
        find_adb,
        find_android_sdk,
        find_sdk_tool,
        validate_identifier,
        validate_serial,
    )
except ImportError:
    _ROOT = str(Path(__file__).resolve().parent.parent)
    if _ROOT not in sys.path:
        sys.path.insert(0, _ROOT)
    from aibridge._common import (
        find_adb,
        find_android_sdk,
        find_sdk_tool,
        validate_identifier,
        validate_serial,
    )


def _find_sdk_dir() -> str:
    return find_android_sdk()


def _find_tool(name: str, sdk_subpaths: list[str]) -> str:
    return find_sdk_tool(name, sdk_subpaths)


def default_avd_abi() -> str:
    """Pick host-native AVD ABI so Apple Silicon Macs use arm64-v8a instead of slow x86_64 emulation."""
    return "arm64-v8a" if platform.machine().lower() in ("arm64", "aarch64") else "x86_64"


def _adb_bin() -> str:
    return find_adb() or "adb"


def _emulator_bin() -> str:
    return _find_tool("emulator", ["emulator/emulator"])


def _avdmanager_bin() -> str:
    return _find_tool("avdmanager", ["cmdline-tools/*/bin/avdmanager", "tools/bin/avdmanager"])


def _sdkmanager_bin() -> str:
    return _find_tool("sdkmanager", ["cmdline-tools/*/bin/sdkmanager", "tools/bin/sdkmanager"])


def _run(cmd: list[str], timeout: int = 30, env: dict | None = None) -> tuple[int, str]:
    try:
        p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=timeout, env=env)
        return p.returncode, p.stdout.strip()
    except Exception as e:
        return -1, str(e)


def _java_env() -> dict:
    env = dict(os.environ)
    portable = Path.home() / ".aibridge" / "jdks" / "jdk-21"
    if (portable / "bin" / "java").is_file():
        env["JAVA_HOME"] = str(portable)
        env["PATH"] = str(portable / "bin") + os.pathsep + env.get("PATH", "")
    sdk = _find_sdk_dir()
    if sdk:
        env.setdefault("ANDROID_HOME", sdk)
        env.setdefault("ANDROID_SDK_ROOT", sdk)
    return env


def list_avds() -> list[str]:
    emu = _emulator_bin()
    if not emu:
        return []
    rc, out = _run([emu, "-list-avds"], timeout=10, env=_java_env())
    if rc != 0:
        return []
    return [ln.strip() for ln in out.splitlines() if ln.strip() and not ln.startswith("INFO")]


def list_running_vms() -> list[dict]:
    adb = _adb_bin()
    rc, out = _run([adb, "devices", "-l"], timeout=6)
    vms = []
    if rc != 0:
        return vms
    for ln in out.splitlines()[1:]:
        ln = ln.strip()
        if not ln:
            continue
        parts = ln.split()
        if len(parts) < 2:
            continue
        serial, state = parts[0], parts[1]
        info = " ".join(parts[2:])
        is_avd = serial.startswith("emulator-")
        is_tcp_vm = bool(re.match(r"^(?:127\.0\.0\.1|localhost):\d+$", serial))
        kind = "avd" if is_avd else ("container_or_tcp_vm" if is_tcp_vm else "physical_or_remote")
        if is_avd or is_tcp_vm or "sdk_gphone" in info or "redroid" in info.lower():
            vms.append({"serial": serial, "state": state, "kind": kind, "info": info})
    return vms


def vm_status() -> dict:
    sdk = _find_sdk_dir()
    emu = _emulator_bin()
    avdm = _avdmanager_bin()
    sdkm = _sdkmanager_bin()
    docker = shutil.which("docker") or ""
    kvm_exists = os.path.exists("/dev/kvm")
    kvm_rw = os.access("/dev/kvm", os.R_OK | os.W_OK) if kvm_exists else False

    sys_imgs = []
    if sdk:
        for p in sorted(glob.glob(os.path.join(sdk, "system-images", "android-*", "*", "*"))):
            if os.path.isdir(p):
                sys_imgs.append(os.path.relpath(p, os.path.join(sdk, "system-images")))

    avds = list_avds()
    running = list_running_vms()
    abi = default_avd_abi()
    setup_hints = []
    if not emu:
        setup_hints.append(f"{sdkm or 'sdkmanager'} 'emulator' 'system-images;android-35;google_apis;{abi}'")
    elif not sys_imgs and not avds:
        setup_hints.append(f"{sdkm or 'sdkmanager'} 'system-images;android-35;google_apis;{abi}'")
    if kvm_exists and not kvm_rw:
        setup_hints.append("sudo usermod -aG kvm $USER  # enable KVM hardware acceleration for fast AVD")
    if not docker:
        setup_hints.append("Optional (CI/cloud fleet): install Docker to run 'aib_vm.py redroid-start'")

    return {
        "ok": True,
        "kvm_available": kvm_exists,
        "kvm_accessible": kvm_rw,
        "sdk_dir": sdk,
        "emulator_bin": emu,
        "avdmanager_bin": avdm,
        "docker_bin": docker,
        "installed_system_images": sys_imgs,
        "avds": avds,
        "running_vms": running,
        "setup_hints": setup_hints,
    }


def avd_create(name: str, api_level: int = 35, tag: str = "google_apis", abi: str = "", device: str = "pixel_7") -> dict:
    name = validate_identifier(name, "AVD name")
    tag = validate_identifier(tag, "image_tag")
    abi = validate_identifier(abi or default_avd_abi(), "abi")
    device = validate_identifier(device, "device")
    avdm = _avdmanager_bin()
    if not avdm:
        return {"ok": False, "error": "avdmanager not found in Android SDK cmdline-tools."}
    pkg = f"system-images;android-{api_level};{tag};{abi}"
    env = _java_env()
    p = subprocess.run(
        [avdm, "create", "avd", "-n", name, "-k", pkg, "-d", device, "--force"],
        input="no\n", text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env, timeout=60,
    )
    return {
        "ok": p.returncode == 0,
        "avd_name": name,
        "system_image": pkg,
        "output": p.stdout.strip()[-400:],
        "hint": "" if p.returncode == 0 else f"Install missing image first: {_sdkmanager_bin() or 'sdkmanager'} '{pkg}'",
    }


def avd_start(name: str, headless: bool = True, memory_mb: int = 3072, cores: int = 4, gpu: str = "auto", wait_boot_sec: int = 90) -> dict:
    emu = _emulator_bin()
    if not emu:
        return {"ok": False, "error": "Android SDK emulator binary not installed. Run: sdkmanager 'emulator'"}
    if name not in list_avds():
        return {"ok": False, "error": f"AVD '{name}' not found. Available: {list_avds()}"}

    before = {v["serial"] for v in list_running_vms() if v["kind"] == "avd"}
    cmd = [emu, "-avd", name, "-memory", str(memory_mb), "-cores", str(cores), "-no-boot-anim", "-no-audio"]
    if headless:
        cmd += ["-no-window", "-gpu", "swiftshader_indirect" if gpu == "auto" else gpu]
    else:
        cmd += ["-gpu", gpu]

    log_fd, log_path = tempfile.mkstemp(prefix=f"aib_emu_{name}_", suffix=".log")
    log_f = os.fdopen(log_fd, "w+")
    proc = subprocess.Popen(cmd, stdout=log_f, stderr=subprocess.STDOUT, env=_java_env(), start_new_session=True)
    serial = ""
    booted = False
    t0 = time.perf_counter()
    adb = _adb_bin()

    while time.perf_counter() - t0 < wait_boot_sec:
        if proc.poll() is not None:
            log_f.close()
            try:
                err_tail = Path(log_path).read_text(encoding="utf-8", errors="ignore").strip()[-500:]
            except OSError:
                err_tail = ""
            return {"ok": False, "error": f"Emulator exited early with code {proc.returncode}", "log_tail": err_tail, "log_path": log_path}
        for v in list_running_vms():
            if v["kind"] == "avd" and v["serial"] not in before and v["state"] == "device":
                serial = v["serial"]
                break
        if serial:
            rc, out = _run([adb, "-s", serial, "shell", "getprop", "sys.boot_completed"], timeout=5)
            if rc == 0 and out.strip() == "1":
                booted = True
                break
        time.sleep(1.5)

    log_f.close()
    return {
        "ok": booted,
        "avd_name": name,
        "pid": proc.pid,
        "serial": serial,
        "headless": headless,
        "boot_sec": round(time.perf_counter() - t0, 1),
        "log_path": log_path,
    }


def avd_stop(serial: str) -> dict:
    serial = validate_serial(serial)
    adb = _adb_bin()
    rc, out = _run([adb, "-s", serial, "emu", "kill"], timeout=15)
    return {"ok": rc == 0, "serial": serial, "output": out}


def snapshot_action(action: str, serial: str, tag: str = "aibridge_snap") -> dict:
    serial = validate_serial(serial)
    tag = validate_identifier(tag, "snapshot_tag")
    adb = _adb_bin()
    if not serial.startswith("emulator-"):
        return {"ok": False, "error": f"AVD snapshots require an emulator-* serial (got '{serial}')."}
    if action == "list":
        rc, out = _run([adb, "-s", serial, "emu", "avd", "snapshot", "list"], timeout=15)
        return {"ok": rc == 0, "serial": serial, "output": out}
    if action in ("save", "load", "delete"):
        t0 = time.perf_counter()
        rc, out = _run([adb, "-s", serial, "emu", "avd", "snapshot", action, tag], timeout=45)
        return {
            "ok": rc == 0 and "KO:" not in out,
            "action": action,
            "serial": serial,
            "tag": tag,
            "elapsed_ms": round((time.perf_counter() - t0) * 1000, 1),
            "output": out,
        }
    return {"ok": False, "error": f"Unknown snapshot action: {action}"}


def redroid_start(
    container_name: str = "aibridge-redroid",
    image: str = "redroid/redroid:16.0.0-latest",
    port: int = 5555,
    width: int = 720,
    height: int = 1280,
    dpi: int = 320,
    replace: bool | None = None,
) -> dict:
    container_name = validate_identifier(container_name, "container_name")
    if not (1 <= int(port) <= 65535):
        raise ValueError(f"Invalid TCP port: {port}")
    if platform.system().lower() != "linux":
        return {
            "ok": False,
            "error": f"Redroid requires a Linux host with binder_linux kernel support (not supported on {platform.system()}). Use Android AVD (`avd_create` / `avd_start`) instead.",
        }
    docker = shutil.which("docker")
    if not docker:
        return {"ok": False, "error": "Docker is not installed. Install Docker or use Android AVD mode."}
    warnings: list[str] = []
    if platform.system().lower() == "linux" and not (os.path.exists("/dev/binderfs") or os.path.exists("/dev/binder")):
        warnings.append("Neither /dev/binderfs nor /dev/binder detected; Redroid requires binder_linux kernel support on Linux.")
    allow_replace = container_name.startswith("aibridge-") if replace is None else bool(replace)
    if allow_replace:
        _run([docker, "rm", "-f", container_name], timeout=15)
    cmd = [
        docker, "run", "-d", "--name", container_name, "--privileged",
        "-p", f"127.0.0.1:{port}:5555",
        image,
        f"androidboot.redroid_width={width}",
        f"androidboot.redroid_height={height}",
        f"androidboot.redroid_dpi={dpi}",
        "androidboot.redroid_gpu_mode=guest",
    ]
    rc, out = _run(cmd, timeout=120)
    if rc != 0:
        return {"ok": False, "error": out}
    serial = f"127.0.0.1:{port}"
    adb = _adb_bin()
    connected = False
    for _ in range(25):
        c_rc, c_out = _run([adb, "connect", serial], timeout=5)
        if c_rc == 0 and ("connected" in c_out.lower()):
            b_rc, b_out = _run([adb, "-s", serial, "shell", "getprop", "sys.boot_completed"], timeout=5)
            if b_rc == 0 and b_out.strip() == "1":
                connected = True
                break
        time.sleep(1.5)
    return {
        "ok": connected,
        "container": container_name,
        "image": image,
        "serial": serial,
        "container_id": out[:12],
        "warnings": warnings,
    }


def redroid_stop(container_name: str = "aibridge-redroid", port: int = 5555) -> dict:
    docker = shutil.which("docker")
    if not docker:
        return {"ok": False, "error": "Docker is not installed."}
    _run([_adb_bin(), "disconnect", f"127.0.0.1:{port}"], timeout=5)
    rc, out = _run([docker, "rm", "-f", container_name], timeout=15)
    return {"ok": rc == 0, "container": container_name, "output": out}


def dispatch(action: str, params: dict) -> dict:
    if action == "status":
        return vm_status()
    if action == "avd_list":
        return {"ok": True, "avds": list_avds(), "running_vms": list_running_vms()}
    if action == "avd_create":
        img_tag = params.get("image_tag") or params.get("tag") or "google_apis"
        return avd_create(
            name=str(params["name"]),
            api_level=int(params.get("api_level", 35)),
            tag=str(img_tag),
            abi=str(params.get("abi") or ""),
            device=str(params.get("device", "pixel_7")),
        )
    if action == "avd_start":
        return avd_start(
            name=str(params["name"]),
            headless=bool(params.get("headless", True)),
            memory_mb=int(params.get("memory_mb", 3072)),
            cores=int(params.get("cores", 4)),
            gpu=str(params.get("gpu", "auto")),
            wait_boot_sec=int(params.get("wait_boot_sec", 90)),
        )
    if action == "avd_stop":
        return avd_stop(str(params.get("serial") or "emulator-5554"))
    if action in ("snapshot_save", "snapshot_load", "snapshot_list", "snapshot_delete"):
        snap_tag = params.get("snapshot_tag") or params.get("tag") or "aibridge_snap"
        return snapshot_action(action.replace("snapshot_", ""), str(params.get("serial") or "emulator-5554"), str(snap_tag))
    if action == "redroid_start":
        return redroid_start(
            container_name=str(params.get("container_name", "aibridge-redroid")),
            image=str(params.get("image", "redroid/redroid:16.0.0-latest")),
            port=int(params.get("port", 5555)),
            width=int(params.get("width", 720)),
            height=int(params.get("height", 1280)),
            dpi=int(params.get("dpi", 320)),
            replace=params.get("replace"),
        )
    if action == "redroid_stop":
        return redroid_stop(
            container_name=str(params.get("container_name", "aibridge-redroid")),
            port=int(params.get("port", 5555)),
        )
    raise ValueError(f"Unknown aib_vm action: {action}")


def main() -> int:
    ap = argparse.ArgumentParser(description="AIBridge Virtual Edition Manager (AVD + Redroid + Full-VM Snapshots)")
    ap.add_argument("action", choices=[
        "status", "avd-list", "avd-create", "avd-start", "avd-stop",
        "snapshot-save", "snapshot-load", "snapshot-list", "snapshot-delete",
        "redroid-start", "redroid-stop",
    ])
    ap.add_argument("--name", default="AIBridge_API35", help="AVD name")
    ap.add_argument("--api-level", type=int, default=35)
    ap.add_argument("--abi", default="", help="AVD system image ABI (default: auto-detected from host CPU)")
    ap.add_argument("--image-tag", default=None, help="Android system image tag for avd-create (default: google_apis)")
    ap.add_argument("--snapshot-tag", default=None, help="Snapshot name for snapshot-* (default: aibridge_snap)")
    ap.add_argument("--serial", default="emulator-5554")
    ap.add_argument("--tag", default=None, help="Deprecated alias for --snapshot-tag (snapshot-*) or --image-tag (avd-create)")
    ap.add_argument("--headless", action="store_true", default=True)
    ap.add_argument("--gui", action="store_true", help="Launch AVD with visible window")
    ap.add_argument("--port", type=int, default=5555)
    ap.add_argument("--image", default="redroid/redroid:16.0.0-latest")
    ap.add_argument("--container-name", default="aibridge-redroid")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("-y", "--yes", "--non-interactive", action="store_true")
    args = ap.parse_args()

    act = args.action.replace("-", "_")
    params = {
        "name": args.name,
        "api_level": args.api_level,
        "abi": args.abi,
        "serial": args.serial,
        "image_tag": args.image_tag,
        "snapshot_tag": args.snapshot_tag,
        "tag": args.tag,
        "headless": not args.gui,
        "port": args.port,
        "image": args.image,
        "container_name": args.container_name,
    }
    res = dispatch(act, params)
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0 if res.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
