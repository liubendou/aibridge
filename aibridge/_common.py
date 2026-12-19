"""Shared runtime helpers (resource lookup, ADB discovery, input validation, paths).

Works identically when executed directly from a git checkout (`python3 host/aibridge_mcp.py`,
`python3 scripts/aib_doctor.py`), imported as `host.*` / `scripts.*`, or installed from a
PyPI wheel (`aibridge-mcp`, `aibridge`, `import aibridge`).
"""
from __future__ import annotations

import importlib
import os
import re
import shutil
import site
import socket
import sys
import sysconfig
import struct
import zlib
from pathlib import Path
from typing import Iterable

VERSION = "3.4.0"

_PKG_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z0-9_]+)+$")
_ACTIVITY_RE = re.compile(r"^[A-Za-z0-9_.$]+(/[A-Za-z0-9_.$]+)?$")
_SERIAL_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$")
_TOKEN_RE = re.compile(r"^[A-Za-z0-9_.-]{1,128}$")


def repo_root() -> Path:
    """Return the parent directory of the `aibridge` package (repo root in a checkout)."""
    return Path(__file__).resolve().parent.parent


def _candidate_data_roots() -> list[Path]:
    roots: list[Path] = []
    env_home = os.environ.get("AIBRIDGE_HOME", "").strip()
    if env_home:
        roots.append(Path(os.path.expanduser(env_home)))
    roots.append(repo_root())
    roots.append(repo_root() / "share" / "aibridge")
    roots.append(Path(__file__).resolve().parent / "share")
    for prefix in (sys.prefix, sys.base_prefix):
        if prefix:
            roots.append(Path(prefix) / "share" / "aibridge")
    data_scheme = sysconfig.get_path("data")
    if data_scheme:
        roots.append(Path(data_scheme) / "share" / "aibridge")
    try:
        user_base = site.getuserbase()
        if user_base:
            roots.append(Path(user_base) / "share" / "aibridge")
    except Exception:
        pass
    seen: set[str] = set()
    unique: list[Path] = []
    for r in roots:
        key = str(r)
        if key not in seen:
            seen.add(key)
            unique.append(r)
    return unique


def resolve_data_file(*parts: str) -> Path:
    """Locate a bundled data file across checkout, virtualenv, user-site, and AIBRIDGE_HOME."""
    candidates = [root.joinpath(*parts) for root in _candidate_data_roots()]
    for cand in candidates:
        if cand.is_file():
            return cand
    # Return the primary checkout path so callers produce an informative missing-file error
    return candidates[0]


def resolve_data_dir(*parts: str) -> Path:
    """Locate a bundled data directory across checkout and installed share prefixes."""
    candidates = [root.joinpath(*parts) for root in _candidate_data_roots()]
    for cand in candidates:
        if cand.is_dir():
            return cand
    return candidates[0]


def find_android_sdk() -> str:
    """Locate the Android SDK root across Linux, macOS, and Windows."""
    cands = [
        os.environ.get("ANDROID_HOME", ""),
        os.environ.get("ANDROID_SDK_ROOT", ""),
        os.path.expanduser("~/Android/Sdk"),
        os.path.expanduser("~/Library/Android/sdk"),
    ]
    local_app = os.environ.get("LOCALAPPDATA", "")
    if local_app:
        cands.append(os.path.join(local_app, "Android", "Sdk"))
    for c in cands:
        if c and os.path.isdir(c):
            return c
    return ""


def find_sdk_tool(name: str, sdk_subpaths: Iterable[str] = ()) -> str:
    """Find an executable on PATH or inside the Android SDK (handles Windows .exe/.bat)."""
    import glob

    hit = shutil.which(name)
    if hit:
        return hit
    sdk = find_android_sdk()
    if not sdk:
        return ""
    exts = ("", ".exe", ".bat", ".cmd") if os.name == "nt" else ("",)
    for rel in sdk_subpaths:
        for ext in exts:
            pattern = os.path.join(sdk, rel + ext)
            for match in sorted(glob.glob(pattern), reverse=True):
                if os.path.isfile(match) and os.access(match, os.X_OK):
                    return match
    return ""


def find_adb() -> str:
    """Return the path to `adb`, or `""` if not installed."""
    env_adb = os.environ.get("ADB", "").strip()
    if env_adb and os.path.isfile(env_adb) and os.access(env_adb, os.X_OK):
        return env_adb
    return find_sdk_tool("adb", ["platform-tools/adb"])


def validate_serial(serial: str) -> str:
    s = (serial or "").strip()
    if not s:
        return ""
    if not _SERIAL_RE.match(s):
        raise ValueError(f"Invalid ADB device serial: {serial!r}")
    return s


def validate_package_name(pkg: str) -> str:
    s = (pkg or "").strip()
    if not _PKG_RE.match(s):
        raise ValueError(f"Invalid Android package_name: {pkg!r} (expected e.g. com.example.app)")
    return s


def validate_activity(activity: str) -> str:
    s = (activity or "").strip()
    if not s:
        return ""
    if not _ACTIVITY_RE.match(s):
        raise ValueError(f"Invalid Android activity/component: {activity!r}")
    return s


def validate_identifier(value: str, label: str = "value") -> str:
    s = (value or "").strip()
    if not _TOKEN_RE.match(s) or s in (".", "..") or s.startswith("-"):
        raise ValueError(f"Invalid {label}: {value!r} (allowed: letters, digits, '_', '.', '-'; no leading '-')")
    return s


def adb_base(serial: str = "") -> list[str]:
    """Build `['adb', '-s', serial]` using the resolved adb binary, or raise FileNotFoundError."""
    adb = find_adb()
    if not adb:
        raise FileNotFoundError(
            "adb not found in PATH, $ADB, or Android SDK (platform-tools). "
            "Install Android platform-tools or set ANDROID_HOME / ADB."
        )
    cmd = [adb]
    clean_serial = validate_serial(serial)
    if clean_serial:
        cmd += ["-s", clean_serial]
    return cmd


def default_mux_sock_path() -> str:
    """Return a private, user-owned path for the Unix-domain USB multiplexer socket."""
    override = os.environ.get("AIBRIDGE_MUX_SOCK", "").strip()
    if override:
        return os.path.expanduser(override)
    xdg = os.environ.get("XDG_RUNTIME_DIR", "").strip()
    if xdg and os.path.isdir(xdg):
        try:
            st = os.stat(xdg)
            if hasattr(os, "getuid") and st.st_uid == os.getuid() and (st.st_mode & 0o077) == 0:
                return os.path.join(xdg, "aibridge_mux.sock")
        except OSError:
            pass
    run_dir = Path.home() / ".aibridge" / "run"
    run_dir.mkdir(parents=True, exist_ok=True)
    if os.name == "posix":
        try:
            os.chmod(run_dir, 0o700)
        except OSError:
            pass
    return str(run_dir / "aibridge_mux.sock")


def pick_free_local_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def rgb24_to_png(rgb: bytes, w: int, h: int) -> bytes:
    """Encode packed 8-bit RGB bytes into a valid PNG image using only stdlib struct + zlib."""
    if w <= 0 or h <= 0 or len(rgb) < w * h * 3:
        raise ValueError(f"Invalid RGB24 buffer ({len(rgb)} bytes for {w}x{h})")

    def _chunk(ctype: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(ctype + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + ctype + data + struct.pack(">I", crc)

    stride = w * 3
    raw_rows = bytearray((stride + 1) * h)
    mv = memoryview(rgb)
    for y in range(h):
        dst = y * (stride + 1)
        raw_rows[dst] = 0  # filter type None
        src = y * stride
        raw_rows[dst + 1 : dst + 1 + stride] = mv[src : src + stride]
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", zlib.compress(bytes(raw_rows), 6)) + _chunk(b"IEND", b"")


def rgb565_to_png(raw: bytes, w: int, h: int) -> bytes:
    """Convert little-endian RGB565 frame bytes directly to an 8-bit RGB PNG."""
    if w <= 0 or h <= 0 or len(raw) < w * h * 2:
        raise ValueError(f"Invalid RGB565 buffer ({len(raw)} bytes for {w}x{h})")
    rgb = bytearray(w * h * 3)
    o = 0
    for (p,) in struct.iter_unpack("<H", raw[: w * h * 2]):
        rgb[o] = ((p >> 11) & 0x1F) * 255 // 31
        rgb[o + 1] = ((p >> 5) & 0x3F) * 255 // 63
        rgb[o + 2] = (p & 0x1F) * 255 // 31
        o += 3
    return rgb24_to_png(bytes(rgb), w, h)


OEM_TOUCH_HINTS: dict[str, str] = {
    "xiaomi": "Xiaomi/Redmi (HyperOS/MIUI): enable Developer options -> 'USB debugging (Security settings)' / 「USB 调试（安全设置）」.",
    "redmi": "Xiaomi/Redmi (HyperOS/MIUI): enable Developer options -> 'USB debugging (Security settings)' / 「USB 调试（安全设置）」.",
    "poco": "POCO (HyperOS/MIUI): enable Developer options -> 'USB debugging (Security settings)' / 「USB 调试（安全设置）」.",
    "oppo": "OPPO/OnePlus/realme (ColorOS): enable Developer options -> 'Disable permission monitoring' / 「禁止权限监控」.",
    "oneplus": "OnePlus/OPPO (ColorOS/OxygenOS): enable Developer options -> 'Disable permission monitoring' / 「禁止权限监控」.",
    "realme": "realme UI: enable Developer options -> 'Disable permission monitoring' / 「禁止权限监控」.",
    "vivo": "vivo/iQOO (OriginOS): enable Developer options -> 'USB simulated clicking' / 「USB 模拟点击」.",
    "iqoo": "iQOO/vivo (OriginOS): enable Developer options -> 'USB simulated clicking' / 「USB 模拟点击」.",
    "huawei": "Huawei (HarmonyOS/EMUI): enable Developer options -> 'Allow ADB debugging in charge-only mode' / 「仅充电模式下允许 ADB 调试」.",
    "honor": "Honor (MagicOS): enable Developer options -> 'Allow ADB debugging in charge-only mode' / 「仅充电模式下允许 ADB 调试」.",
    "meizu": "Meizu (Flyme): enable Developer options -> 'USB debugging' and confirm simulated input prompt if shown.",
    "nubia": "Nubia/RedMagic: enable Developer options -> 'USB debugging (Security settings)' / 「允许通过 USB 模拟点击」 if present.",
    "samsung": "Samsung (One UI): enable 'USB debugging'; if blocked on work profiles, check Knox / Auto Blocker ('Block commands by USB cable').",
    "motorola": "Motorola: enable 'USB debugging' and set USB preference to 'File Transfer' if ADB drops in charge-only mode.",
    "nothing": "Nothing OS: enable 'USB debugging' (standard AOSP permissions; no extra toggle usually required).",
}

OEM_INSTALL_HINTS: dict[str, str] = {
    "xiaomi": "Xiaomi/Redmi (HyperOS/MIUI): enable Developer options -> 'Install via USB' / 「USB 安装」(requires SIM/Xiaomi account on stock CN ROM).",
    "redmi": "Xiaomi/Redmi (HyperOS/MIUI): enable Developer options -> 'Install via USB' / 「USB 安装」.",
    "poco": "POCO (HyperOS/MIUI): enable Developer options -> 'Install via USB' / 「USB 安装」.",
    "oppo": "OPPO/OnePlus/realme: keep screen unlocked to tap 'Allow' on USB install prompt, or disable 'Verify apps over USB'.",
    "oneplus": "OnePlus: disable 'Verify apps over USB' or approve the install prompt on screen.",
    "realme": "realme: approve the on-screen USB install prompt and disable 'Verify apps over USB'.",
    "vivo": "vivo/iQOO: enable 'USB installation' / 「USB 安装」 and approve the on-screen prompt.",
    "iqoo": "iQOO/vivo: enable 'USB installation' / 「USB 安装」 and approve the on-screen prompt.",
    "huawei": "Huawei/Honor: disable 'Verify apps over USB' / 「监控 ADB 安装应用」 in Developer options.",
    "honor": "Honor: disable 'Verify apps over USB' / 「监控 ADB 安装应用」 in Developer options.",
    "samsung": "Samsung: check Settings -> Security & privacy -> Auto Blocker (disable 'Block app updates/commands by USB cable').",
}


def get_oem_touch_hint(manufacturer: str) -> str:
    low = (manufacturer or "").strip().lower()
    for key, hint in OEM_TOUCH_HINTS.items():
        if key in low:
            return hint
    return ""


def get_oem_install_hint(manufacturer: str) -> str:
    low = (manufacturer or "").strip().lower()
    for key, hint in OEM_INSTALL_HINTS.items():
        if key in low:
            return hint
    return "Keep the phone unlocked and approve the on-screen USB install confirmation (or disable 'Verify apps over USB')."


def load_script_module(mod_name: str, caller_package: str | None = None, caller_file: str | None = None):
    """Import one of the `scripts/aib_*.py` modules whether packaged or run from a checkout."""
    if caller_package and caller_package.startswith("aibridge."):
        return importlib.import_module(f"aibridge.scripts.{mod_name}")
    if caller_file:
        root = Path(caller_file).resolve().parent.parent
        sdir = str(root / "scripts")
        if os.path.isdir(sdir) and sdir not in sys.path:
            sys.path.insert(0, sdir)
    return importlib.import_module(mod_name)
