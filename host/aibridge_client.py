#!/usr/bin/env python3
"""
aibridge_client.py (v2 Integrated) - Host PC <-> Xiaomi Mi 6 Pure-Kernel USB SDK
Zero external pip dependencies (uses ctypes + system libusb-1.0.so.0).

Integrated Kernel Primitives:
  1. Sub-ms In-IRQ PING & Direct Touch/Key Injection (~0.14ms / ~0.30ms)
  2. Isolated Kryo-280 CPU 7 Kernel Worker
  3. ptrace-less Cross-Process Memory R/W & Live Read-Only .text Hot-Patch
  4. EL1 Per-Process Time Freeze (0ms perceived) & Continuous Time Dilation (10x+)
  5. EL1 Millisecond Process Memory+Register Snapshot & Time-Travel Rollback
  6. Real-Time Kernel Telemetry Radar (Binder Transactions + Fatal Crash PC/FaultAddr)
  7. Zero-ADB Direct Kernel File Push/Pull & EP2 64KB Wire-Speed Bulk DMA Streaming
"""
from __future__ import annotations

import argparse
import base64
import collections
import contextlib
import ctypes
import ctypes.util
import json
import os
import platform
import socket
import struct
import subprocess
import sys
import time
from pathlib import Path

try:
    from aibridge._common import (
        OEM_TOUCH_HINTS,
        adb_base,
        default_mux_sock_path,
        get_oem_install_hint,
        get_oem_touch_hint,
        resolve_data_file,
        validate_serial,
    )
except ImportError:
    _ROOT = str(Path(__file__).resolve().parent.parent)
    if _ROOT not in sys.path:
        sys.path.insert(0, _ROOT)
    from aibridge._common import (
        OEM_TOUCH_HINTS,
        adb_base,
        default_mux_sock_path,
        get_oem_install_hint,
        get_oem_touch_hint,
        resolve_data_file,
        validate_serial,
    )

MUX_SOCK_PATH = default_mux_sock_path()
MAX_MUX_MSG_BYTES = 128 * 1024 * 1024  # 128 MiB cap for local mux frames
UNIVERSAL_TCP_PORT = 27183
UNIVERSAL_ABSTRACT_SOCK = "aibridge_agent"
MAX_TCP_PUSH_BYTES = 60 * 1024 * 1024  # agent caps single frame at 64 MiB

LIBUSB_ERROR_TIMEOUT = -7


class AgentCommandError(RuntimeError):
    """Structured non-transport error returned by the device agent or kernel driver."""

    def __init__(self, err_code: int, orig_op: int):
        self.err_code = err_code
        self.orig_op = orig_op
        super().__init__(f"Device error {err_code} for opcode 0x{orig_op:04x}")


def mux_encode_value(obj):
    if isinstance(obj, (bytes, bytearray, memoryview)):
        return {"__aib_b64__": base64.b64encode(bytes(obj)).decode("ascii")}
    if isinstance(obj, tuple):
        return {"__aib_tuple__": [mux_encode_value(x) for x in obj]}
    if isinstance(obj, list):
        return [mux_encode_value(x) for x in obj]
    if isinstance(obj, dict):
        return {str(k): mux_encode_value(v) for k, v in obj.items()}
    return obj


def mux_decode_value(obj):
    if isinstance(obj, list):
        return [mux_decode_value(x) for x in obj]
    if isinstance(obj, dict):
        if len(obj) == 1 and "__aib_b64__" in obj:
            return base64.b64decode(obj["__aib_b64__"])
        if len(obj) == 1 and "__aib_tuple__" in obj:
            return tuple(mux_decode_value(x) for x in obj["__aib_tuple__"])
        return {k: mux_decode_value(v) for k, v in obj.items()}
    return obj

AIBRIDGE_MAGIC = 0x41494252
AIBRIDGE_PROTO_VER = 5
AIB_ASYNC_SEQ = 0xFFFFFFFF

AIB_OP_PING             = 0x0001
AIB_OP_PONG             = 0x0002
AIB_OP_SYS_INFO         = 0x0003
AIB_OP_AUTH             = 0x0004
AIB_OP_ASYNC_EVENT      = 0x00F0
AIB_OP_ERR              = 0x00FF
AIB_OP_INPUT_TOUCH      = 0x0101
AIB_OP_INPUT_KEY        = 0x0102
AIB_OP_INPUT_GESTURE    = 0x0103
AIB_OP_DISPLAY_SET_SIZE = 0x0104
AIB_OP_TIME_FREEZE      = 0x0201
AIB_OP_TIME_RESUME      = 0x0202
AIB_OP_TIME_SCALE       = 0x0203
AIB_OP_TIME_RESET       = 0x0204
AIB_OP_SNAP_CREATE      = 0x0301
AIB_OP_SNAP_RESTORE     = 0x0302
AIB_OP_SNAP_DROP        = 0x0303
AIB_OP_MEM_READ         = 0x0401
AIB_OP_MEM_WRITE        = 0x0402
AIB_OP_MEM_PATCH_EXEC   = 0x0403
AIB_OP_FS_OPEN          = 0x0501
AIB_OP_FS_CLOSE         = 0x0502
AIB_OP_FS_STAT          = 0x0503
AIB_OP_BULK_PUSH_ARM    = 0x0510
AIB_OP_BULK_PULL_ARM    = 0x0511
AIB_OP_BULK_SINK_BENCH  = 0x0512
AIB_OP_FS_TCP_PUSH      = 0x0520
AIB_OP_FS_TCP_PULL      = 0x0521
AIB_OP_TELEM_SUBSCRIBE = 0x0601
AIB_OP_TELEM_POLL      = 0x0602
AIB_OP_FRAME_GRAB      = 0x0701
AIB_OP_REFLEX_ARM      = 0x0702
AIB_OP_REFLEX_STATUS   = 0x0703
AIB_OP_REFLEX_CAP_TMPL = 0x0704

AIB_SNAP_FLAG_WITH_REGS       = 1
AIB_SNAP_FLAG_EAGER_COPY      = 2
AIB_TELEM_MASK_BINDER         = 1
AIB_TELEM_MASK_CRASH          = 2
AIB_TELEM_MASK_ASYNC          = 4
AIB_TELEM_TYPE_BINDER         = 1
AIB_TELEM_TYPE_CRASH          = 2
AIB_REFLEX_MODE_OFF           = 0
AIB_REFLEX_MODE_COLOR_MATCH   = 1
AIB_REFLEX_MODE_ANY_CHANGE    = 2
AIB_REFLEX_MODE_GRID_TEMPLATE = 3
AIB_GESTURE_BEZIER_SWIPE      = 1
AIB_GESTURE_PINCH_ZOOM        = 2

HDR_FMT         = "<IHHIIQ"
HDR_SIZE        = struct.calcsize(HDR_FMT)  # 24 bytes
SYSINFO_FMT     = "<IIIIQ"
ERR_FMT         = "<iI"
ASYNC_EV_FMT    = "<IiQQ40s"
TOUCH_FMT       = "<BBHiii"
KEY_FMT         = "<HH"
GESTURE_FMT     = "<BBHHHiiiiiiii"
TIME_FMT        = "<iIII"
MEM_FMT         = "<iIQII"
SNAP_REQ_FMT    = "<iIII"
SNAP_REP_FMT    = "<IIIIQ"
TELEM_SUB_FMT   = "<iI"
TELEM_EV_FMT    = "<QIiiIQQ12s12s40s"
TELEM_EV_SZ     = struct.calcsize(TELEM_EV_FMT)  # 104 bytes
FS_OPEN_FMT     = "<II256s"
FS_STAT_REQ_FMT = "<256s"
FS_STAT_REP_FMT = "<QQII"
BULK_ARM_FMT    = "<QQ"
BULK_DONE_FMT   = "<QQ"
FRAME_REQ_FMT   = "<Q"
FRAME_REP_FMT   = "<HHIIIQQQ"
REFLEX_ARM_FMT  = "<IHHHHBBBBiiI32s"
REFLEX_TMPL_REQ = "<HHHH"
REFLEX_TMPL_REP = "<32sBBBB"
REFLEX_ST_FMT   = "<IIIBBBBQQQ"

AIB_INTF_CLASS    = 0xFF
AIB_INTF_SUBCLASS = 0xA1
AIB_INTF_PROTO    = 0x01


class LibusbDeviceDescriptor(ctypes.Structure):
    _fields_ = [
        ("bLength", ctypes.c_uint8),
        ("bDescriptorType", ctypes.c_uint8),
        ("bcdUSB", ctypes.c_uint16),
        ("bDeviceClass", ctypes.c_uint8),
        ("bDeviceSubClass", ctypes.c_uint8),
        ("bDeviceProtocol", ctypes.c_uint8),
        ("bMaxPacketSize0", ctypes.c_uint8),
        ("idVendor", ctypes.c_uint16),
        ("idProduct", ctypes.c_uint16),
        ("bcdDevice", ctypes.c_uint16),
        ("iManufacturer", ctypes.c_uint8),
        ("iProduct", ctypes.c_uint8),
        ("iSerialNumber", ctypes.c_uint8),
        ("bNumConfigurations", ctypes.c_uint8),
    ]


class LibusbEndpointDescriptor(ctypes.Structure):
    _fields_ = [
        ("bLength", ctypes.c_uint8),
        ("bDescriptorType", ctypes.c_uint8),
        ("bEndpointAddress", ctypes.c_uint8),
        ("bmAttributes", ctypes.c_uint8),
        ("wMaxPacketSize", ctypes.c_uint16),
        ("bInterval", ctypes.c_uint8),
        ("bRefresh", ctypes.c_uint8),
        ("bSynchAddress", ctypes.c_uint8),
        ("extra", ctypes.c_void_p),
        ("extra_length", ctypes.c_int),
    ]


class LibusbInterfaceDescriptor(ctypes.Structure):
    _fields_ = [
        ("bLength", ctypes.c_uint8),
        ("bDescriptorType", ctypes.c_uint8),
        ("bInterfaceNumber", ctypes.c_uint8),
        ("bAlternateSetting", ctypes.c_uint8),
        ("bNumEndpoints", ctypes.c_uint8),
        ("bInterfaceClass", ctypes.c_uint8),
        ("bInterfaceSubClass", ctypes.c_uint8),
        ("bInterfaceProtocol", ctypes.c_uint8),
        ("iInterface", ctypes.c_uint8),
        ("endpoint", ctypes.POINTER(LibusbEndpointDescriptor)),
        ("extra", ctypes.c_void_p),
        ("extra_length", ctypes.c_int),
    ]


class LibusbInterface(ctypes.Structure):
    _fields_ = [
        ("altsetting", ctypes.POINTER(LibusbInterfaceDescriptor)),
        ("num_altsetting", ctypes.c_int),
    ]


class LibusbConfigDescriptor(ctypes.Structure):
    _fields_ = [
        ("bLength", ctypes.c_uint8),
        ("bDescriptorType", ctypes.c_uint8),
        ("wTotalLength", ctypes.c_uint16),
        ("bNumInterfaces", ctypes.c_uint8),
        ("bConfigurationValue", ctypes.c_uint8),
        ("iConfiguration", ctypes.c_uint8),
        ("bmAttributes", ctypes.c_uint8),
        ("MaxPower", ctypes.c_uint8),
        ("interface", ctypes.POINTER(LibusbInterface)),
        ("extra", ctypes.c_void_p),
        ("extra_length", ctypes.c_int),
    ]


def classify_edition(backend: str, serial: str = "", manufacturer: str = "", model: str = "", is_qemu: bool = False) -> str:
    """Map active transport + device properties onto the 4 AIBridge editions: Kernel | Root | Virtual | Lite."""
    if backend in ("mux", "kernel_usb"):
        return "Kernel"
    if backend == "universal_root":
        return "Root"
    s = (serial or "").lower()
    m = f"{manufacturer} {model}".lower()
    if (
        is_qemu
        or s.startswith("emulator-")
        or s.startswith("127.0.0.1:")
        or s.startswith("localhost:")
        or any(k in m for k in ("sdk_gphone", "emulator", "redroid", "cuttlefish", "genymotion", "goldfish", "ranchu", "vbox"))
    ):
        return "Virtual"
    return "Lite"


class AIBridgeClient:
    def __init__(self, use_mux: bool = True, backend: str = "auto", serial: str = "", wireless: str = ""):
        """
        4 Editions auto-selected via backend="auto":
          - Kernel  (Tier 1): EL1 USB Gadget (0xFF/0xA1/0x01) / mux
          - Root    (Tier 2): Universal Magisk/KernelSU/APatch root agent
          - Virtual (Tier 3V): Android AVD / Redroid / Cuttlefish / Genymotion VM
          - Lite    (Tier 3L): Locked-BL Unrooted stock Android 8-16 retail phone (USB or Wi-Fi wireless)
        """
        self.mux_sock = None
        self.tcp_sock = None
        self._forwarded_local_port = 0
        self.backend = "unknown"
        self.edition = "Unknown"
        self.manufacturer = ""
        self.model = ""
        self.android_release = ""
        self.oem_hint = ""
        self._input_fallback_adb = False
        self.serial = validate_serial(serial or os.environ.get("ANDROID_SERIAL", ""))
        self.wireless = validate_serial(wireless)
        self.async_queue = collections.deque(maxlen=256)
        self.lib = None
        self.ctx = None
        self.handle = None
        self.intf_num = -1
        self.ctrl_in = self.ctrl_out = self.data_in = self.data_out = 0
        self.seq = 1
        self.rx_buf = None

        if self.wireless:
            cp = subprocess.run(
                adb_base() + ["connect", self.wireless],
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=10, check=False,
            )
            c_out = (cp.stdout or "").strip()
            if cp.returncode != 0 or any(k in c_out.lower() for k in ("failed to connect", "cannot connect", "connection refused", "unable to connect")):
                raise ConnectionError(
                    f"Wireless ADB connect to {self.wireless} failed: {c_out}. "
                    "On Android 11-16, pair once first with `aibridge pair <pair_ip:port> <6digit_code> --connect <connect_ip:port>`."
                )
            if not self.serial:
                self.serial = self.wireless

        mux_path = default_mux_sock_path()
        if (
            use_mux
            and backend == "auto"
            and not self.wireless
            and not self.serial
            and hasattr(socket, "AF_UNIX")
            and os.path.exists(mux_path)
        ):
            try:
                s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                s.settimeout(10.0)
                s.connect(mux_path)
                self.mux_sock = s
                self.backend = "mux"
                try:
                    self.edition = str(self._mux_call("get_edition"))
                except Exception:
                    self.edition = "Kernel"
                print(f"[AIBridge] Connected via Multiplexer {mux_path} (Edition: {self.edition})")
                return
            except OSError:
                self.mux_sock = None

        if backend in ("auto", "kernel") and not self.wireless and not (backend == "auto" and self.serial):
            try:
                self._init_libusb()
                self._connect_kernel_usb()
                self.backend = "kernel_usb"
                self.edition = "Kernel"
                return
            except Exception:
                self._cleanup_libusb()
                if backend == "kernel":
                    raise

        if backend in ("auto", "universal", "root", "lite", "virtual"):
            force_unrooted = backend in ("lite", "virtual") or os.environ.get("AIBRIDGE_NO_ROOT") == "1"
            self._connect_universal_tcp(force_unrooted=force_unrooted)
            return
        raise RuntimeError(f"Unsupported backend: {backend}")

    def get_edition(self) -> str:
        return self.edition

    def _init_libusb(self):
        sys_name = platform.system().lower()
        candidates = []
        if sys_name == "linux":
            candidates.append("libusb-1.0.so.0")
        elif sys_name == "darwin":
            candidates.extend(["libusb-1.0.dylib", "/opt/homebrew/lib/libusb-1.0.dylib", "/usr/local/lib/libusb-1.0.dylib"])
        elif sys_name == "windows":
            candidates.append("libusb-1.0.dll")
        found = ctypes.util.find_library("usb-1.0")
        if found and found not in candidates:
            candidates.append(found)
        last_err = None
        for lib_name in candidates:
            try:
                self.lib = ctypes.CDLL(lib_name)
                break
            except OSError as e:
                last_err = e
        if self.lib is None:
            raise OSError(f"Could not load libusb-1.0 ({last_err})")
        self.lib.libusb_init.argtypes = [ctypes.POINTER(ctypes.c_void_p)]
        self.lib.libusb_get_device_list.argtypes = [
            ctypes.c_void_p,
            ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p)),
        ]
        self.lib.libusb_get_device_list.restype = ctypes.c_ssize_t
        self.lib.libusb_get_device_descriptor.argtypes = [
            ctypes.c_void_p,
            ctypes.POINTER(LibusbDeviceDescriptor),
        ]
        self.lib.libusb_get_active_config_descriptor.argtypes = [
            ctypes.c_void_p,
            ctypes.POINTER(ctypes.POINTER(LibusbConfigDescriptor)),
        ]
        self.lib.libusb_free_config_descriptor.argtypes = [
            ctypes.POINTER(LibusbConfigDescriptor)
        ]
        self.lib.libusb_open.argtypes = [
            ctypes.c_void_p,
            ctypes.POINTER(ctypes.c_void_p),
        ]
        self.lib.libusb_claim_interface.argtypes = [ctypes.c_void_p, ctypes.c_int]
        self.lib.libusb_release_interface.argtypes = [ctypes.c_void_p, ctypes.c_int]
        self.lib.libusb_close.argtypes = [ctypes.c_void_p]
        self.lib.libusb_exit.argtypes = [ctypes.c_void_p]
        self.lib.libusb_free_device_list.argtypes = [
            ctypes.POINTER(ctypes.c_void_p),
            ctypes.c_int,
        ]
        self.lib.libusb_bulk_transfer.argtypes = [
            ctypes.c_void_p,
            ctypes.c_uint8,
            ctypes.c_char_p,
            ctypes.c_int,
            ctypes.POINTER(ctypes.c_int),
            ctypes.c_uint,
        ]

        self.ctx = ctypes.c_void_p()
        assert self.lib.libusb_init(ctypes.byref(self.ctx)) == 0
        self.handle = ctypes.c_void_p()
        self.intf_num = -1
        self.rx_buf = ctypes.create_string_buffer(65536)

    def _cleanup_libusb(self):
        if self.lib and self.handle:
            if self.intf_num >= 0:
                self.lib.libusb_release_interface(self.handle, self.intf_num)
            self.lib.libusb_close(self.handle)
            self.handle = None
        if self.lib and self.ctx:
            self.lib.libusb_exit(self.ctx)
            self.ctx = None

    def _adb_cmd(self, *args):
        return adb_base(self.serial) + list(args)

    def _tcp_recv_exact(self, n: int) -> bytes:
        buf = bytearray()
        while len(buf) < n:
            chunk = self.tcp_sock.recv(n - len(buf))
            if not chunk:
                raise ConnectionError("Universal agent connection closed")
            buf.extend(chunk)
        return bytes(buf)

    def _try_connect_tcp(self, port: int = UNIVERSAL_TCP_PORT) -> bool:
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.settimeout(1.0)
            s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            s.connect(("127.0.0.1", port))
            self.tcp_sock = s
            tok = os.environ.get("AIBRIDGE_TOKEN", "").strip()
            if tok:
                self.ctrl_rpc(AIB_OP_AUTH, tok.encode("utf-8"), timeout_ms=1000)
            self.ctrl_rpc(AIB_OP_PING, b"hi", timeout_ms=1000)
            s.settimeout(5.0)
            return True
        except Exception:
            if self.tcp_sock:
                try:
                    self.tcp_sock.close()
                except Exception:
                    pass
                self.tcp_sock = None
            return False

    def _probe_device_props(self):
        try:
            out = subprocess.check_output(
                self._adb_cmd(
                    "shell",
                    "echo M=$(getprop ro.product.manufacturer); echo D=$(getprop ro.product.model); "
                    "echo R=$(getprop ro.build.version.release); echo Q=$(getprop ro.kernel.qemu)",
                ),
                text=True, stderr=subprocess.DEVNULL, timeout=4,
            )
            props = {}
            for ln in out.splitlines():
                if "=" in ln:
                    k, v = ln.split("=", 1)
                    props[k.strip()] = v.strip()
            self.manufacturer = props.get("M", "")
            self.model = props.get("D", "")
            self.android_release = props.get("R", "")
            is_qemu = props.get("Q", "") == "1"
            self.edition = classify_edition(self.backend, self.serial, self.manufacturer, self.model, is_qemu)
            if self.edition == "Lite":
                self.oem_hint = get_oem_touch_hint(self.manufacturer)
        except Exception:
            self.edition = classify_edition(self.backend, self.serial)

    def _setup_universal_forward(self, remote_spec: str, preferred_port: int = 0) -> int:
        if preferred_port > 0:
            subprocess.run(
                self._adb_cmd("forward", f"tcp:{preferred_port}", remote_spec),
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10, check=False,
            )
            return preferred_port
        p = subprocess.run(
            self._adb_cmd("forward", "tcp:0", remote_spec),
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=10, check=False,
        )
        if p.returncode == 0 and p.stdout.strip().isdigit():
            local_port = int(p.stdout.strip())
            self._forwarded_local_port = local_port
            return local_port
        err = (p.stderr or p.stdout).strip()
        hint = ""
        low = err.lower()
        if "unauthorized" in low:
            hint = " Unlock your phone screen and tap 'Allow USB debugging'."
        elif "no devices" in low or "not found" in low:
            hint = " Plug in a phone with USB Debugging, start an AVD (`aibridge vm status`), or run `aibridge pair` for Wi-Fi debugging."
        elif "offline" in low:
            hint = " Re-plug the USB cable or toggle USB Debugging off/on (or run `adb reconnect offline`)."
        elif "more than one" in low:
            hint = " Multiple devices connected; pass `--serial <id>` (see `aibridge devices`)."
        raise ConnectionError(f"adb forward failed for {remote_spec}: {err}.{hint}")

    def _connect_universal_tcp(self, port: int = 0, force_unrooted: bool = False):
        use_legacy_tcp = os.environ.get("AIBRIDGE_LEGACY_TCP", "") == "1"
        remote_spec = f"tcp:{port or UNIVERSAL_TCP_PORT}" if use_legacy_tcp else f"localabstract:{UNIVERSAL_ABSTRACT_SOCK}"
        local_port = self._setup_universal_forward(remote_spec, preferred_port=(port or UNIVERSAL_TCP_PORT) if use_legacy_tcp else 0)
        if not self._try_connect_tcp(local_port):
            jar_local = str(resolve_data_file("device", "prebuilt", "aibridge_agent.jar"))
            if not os.path.isfile(jar_local):
                raise FileNotFoundError(
                    f"Universal agent jar not found: {jar_local}. "
                    "Set AIBRIDGE_HOME or run python3 scripts/build_agent_jar.py."
                )
            remote_jar = "/data/local/tmp/aibridge_agent.jar"
            remote_log = "/data/local/tmp/aibridge_agent.log"
            # Remove prior read-only copy before push, then chmod 0444 (required by Android 14+ Safer DCL)
            subprocess.run(self._adb_cmd("shell", "rm", "-f", remote_jar), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5, check=False)
            subprocess.run(
                self._adb_cmd("push", jar_local, remote_jar),
                stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, timeout=20, check=True,
            )
            subprocess.run(self._adb_cmd("shell", "chmod", "0444", remote_jar), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5, check=False)
            # Probe `su` quickly without triggering errors/delays on stock unrooted phones
            has_su = False
            if not force_unrooted:
                try:
                    su_res = subprocess.run(
                        self._adb_cmd("shell", "sh -c 'command -v su >/dev/null 2>&1 && su -c id'"),
                        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, timeout=4, check=False,
                    )
                    has_su = "uid=0" in su_res.stdout
                except subprocess.TimeoutExpired:
                    has_su = False
            bind_arg = f"tcp:{port or UNIVERSAL_TCP_PORT}" if use_legacy_tcp else f"abstract:{UNIVERSAL_ABSTRACT_SOCK}"
            launch = (
                f"su -c 'nohup sh -c \"CLASSPATH={remote_jar} "
                f"/system/bin/app_process / AibUniversalAgent 270 {bind_arg} /proc/aibridge_frame "
                f">{remote_log} 2>&1\" </dev/null >/dev/null 2>&1 &'"
                if has_su else
                f"nohup sh -c 'CLASSPATH={remote_jar} "
                f"/system/bin/app_process / AibUniversalAgent 270 {bind_arg} /proc/aibridge_frame "
                f">{remote_log} 2>&1' </dev/null >/dev/null 2>&1 &"
            )
            try:
                subprocess.run(
                    self._adb_cmd("shell", launch),
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=3, check=False,
                )
            except subprocess.TimeoutExpired:
                pass
            for _ in range(30):
                time.sleep(0.15)
                if self._try_connect_tcp(local_port):
                    break
            else:
                log_tail = ""
                with contextlib.suppress(Exception):
                    lp = subprocess.run(self._adb_cmd("shell", "tail", "-n", "20", remote_log), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, timeout=4)
                    log_tail = lp.stdout.strip()
                self._remove_forward()
                detail = f" Device log: {log_tail}" if log_tail else ""
                raise ConnectionError(
                    "Failed to start AibUniversalAgent on device (note: standard MCP `--profile studio` tools work via pure ADB without this agent)."
                    + detail
                )

        _, _, _, body = self.ctrl_rpc(AIB_OP_SYS_INFO)
        _, _, _, feat, _ = struct.unpack(SYSINFO_FMT, body)
        self.backend = "universal_root" if (feat & 0xF0) == 0xF0 else "universal_shell"
        self._probe_device_props()
        print(f"[AIBridge] Connected Universal Android Agent (Edition: {self.edition} | {self.backend}) on 127.0.0.1:{local_port}")

    def _remove_forward(self):
        if self._forwarded_local_port:
            p = self._forwarded_local_port
            self._forwarded_local_port = 0
            with contextlib.suppress(Exception):
                subprocess.run(
                    self._adb_cmd("forward", "--remove", f"tcp:{p}"),
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5, check=False,
                )

    def _connect_kernel_usb(self):
        dev_list = ctypes.POINTER(ctypes.c_void_p)()
        cnt = self.lib.libusb_get_device_list(self.ctx, ctypes.byref(dev_list))
        assert cnt >= 0
        try:
            for i in range(cnt):
                dev = dev_list[i]
                dd = LibusbDeviceDescriptor()
                if self.lib.libusb_get_device_descriptor(dev, ctypes.byref(dd)) != 0:
                    continue
                cfg_p = ctypes.POINTER(LibusbConfigDescriptor)()
                if self.lib.libusb_get_active_config_descriptor(dev, ctypes.byref(cfg_p)) != 0:
                    continue
                try:
                    cfg = cfg_p.contents
                    for idx in range(cfg.bNumInterfaces):
                        intf = cfg.interface[idx]
                        for a in range(intf.num_altsetting):
                            alt = intf.altsetting[a]
                            if (
                                alt.bInterfaceClass == AIB_INTF_CLASS
                                and alt.bInterfaceSubClass == AIB_INTF_SUBCLASS
                                and alt.bInterfaceProtocol == AIB_INTF_PROTO
                            ):
                                in_eps = [alt.endpoint[e].bEndpointAddress for e in range(alt.bNumEndpoints) if alt.endpoint[e].bEndpointAddress & 0x80]
                                out_eps = [alt.endpoint[e].bEndpointAddress for e in range(alt.bNumEndpoints) if not (alt.endpoint[e].bEndpointAddress & 0x80)]
                                assert self.lib.libusb_open(dev, ctypes.byref(self.handle)) == 0
                                self.intf_num = alt.bInterfaceNumber
                                assert self.lib.libusb_claim_interface(self.handle, self.intf_num) == 0
                                self.ctrl_in, self.ctrl_out = in_eps[0], out_eps[0]
                                if len(in_eps) > 1 and len(out_eps) > 1:
                                    self.data_in, self.data_out = in_eps[1], out_eps[1]
                                print(
                                    f"[AIBridge v3] Connected VID={dd.idVendor:04x} PID={dd.idProduct:04x} "
                                    f"intf={self.intf_num} CTRL(0x{self.ctrl_in:02x}/0x{self.ctrl_out:02x}) "
                                    f"DATA(0x{self.data_in:02x}/0x{self.data_out:02x})"
                                )
                                # Drain any stale reply from prior interrupted sessions
                                _dn = ctypes.c_int(0)
                                while self.lib.libusb_bulk_transfer(
                                    self.handle, self.ctrl_in, self.rx_buf, 4096, ctypes.byref(_dn), 5
                                ) == 0:
                                    pass
                                return
                finally:
                    self.lib.libusb_free_config_descriptor(cfg_p)
        finally:
            self.lib.libusb_free_device_list(dev_list, 1)
        raise RuntimeError("AIBridge USB interface (0xFF/0xA1/0x01) not found")

    def _mux_call(self, cmd: str, *args, **kwargs):
        payload = mux_encode_value({"cmd": cmd, "args": list(args), "kwargs": kwargs})
        raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        if len(raw) > MAX_MUX_MSG_BYTES:
            raise ValueError(f"Mux message too large: {len(raw)} bytes")
        self.mux_sock.sendall(struct.pack("<I", len(raw)) + raw)
        hdr = bytearray()
        while len(hdr) < 4:
            c = self.mux_sock.recv(4 - len(hdr))
            if not c:
                raise ConnectionError("Mux connection closed")
            hdr.extend(c)
        (n,) = struct.unpack("<I", hdr)
        if n > MAX_MUX_MSG_BYTES:
            raise ConnectionError(f"Mux response exceeds limit: {n} bytes")
        body = bytearray()
        while len(body) < n:
            c = self.mux_sock.recv(n - len(body))
            if not c:
                raise ConnectionError("Mux connection closed")
            body.extend(c)
        resp = mux_decode_value(json.loads(body.decode("utf-8")))
        if not resp.get("ok"):
            if resp.get("err_type") == "TimeoutError":
                raise TimeoutError(resp.get("err", "Mux operation timed out"))
            raise RuntimeError(resp.get("err", "Mux error"))
        return resp["res"]

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()
        return False

    def close(self):
        if self.mux_sock:
            with contextlib.suppress(OSError):
                self.mux_sock.close()
            self.mux_sock = None
            return
        if self.tcp_sock:
            with contextlib.suppress(OSError):
                self.tcp_sock.close()
            self.tcp_sock = None
            self._remove_forward()
            return
        self._remove_forward()
        self._cleanup_libusb()

    @staticmethod
    def _parse_async(ts_ns: int, body: bytes) -> dict:
        etype, pid, v0, v1, det = struct.unpack_from(ASYNC_EV_FMT, body, 0)
        names = {1: "REFLEX_HIT", 2: "CRASH", 3: "GESTURE_DONE"}
        return {
            "ts_ns": ts_ns,
            "event_type": names.get(etype, f"TYPE_{etype}"),
            "pid": pid,
            "val0": v0,
            "val1": v1,
            "detail": det.split(b"\x00")[0].decode(errors="ignore"),
        }

    def _recv_ctrl_raw(self, timeout_ms: int = 5000):
        if self.tcp_sock:
            self.tcp_sock.settimeout(max(0.05, timeout_ms / 1000.0))
            hdr_b = self._tcp_recv_exact(HDR_SIZE)
            magic, ver, r_op, r_seq, plen, ts_ns = struct.unpack_from(HDR_FMT, hdr_b, 0)
            if magic != AIBRIDGE_MAGIC:
                raise ConnectionError(f"bad magic: 0x{magic:08x}")
            if plen > 64 * 1024 * 1024:
                raise ConnectionError(f"frame payload too large: {plen}")
            body = self._tcp_recv_exact(plen) if plen > 0 else b""
            return r_op, r_seq, ts_ns, body

        rx_len = ctypes.c_int(0)
        rc = self.lib.libusb_bulk_transfer(
            self.handle, self.ctrl_in, self.rx_buf, 4096, ctypes.byref(rx_len), timeout_ms
        )
        if rc == LIBUSB_ERROR_TIMEOUT:
            raise TimeoutError("ctrl bulk IN timed out")
        if rc != 0:
            raise ConnectionError(f"ctrl bulk IN failed: {rc}")
        if rx_len.value < HDR_SIZE:
            raise ConnectionError(f"truncated ctrl packet: {rx_len.value} < {HDR_SIZE}")
        raw = self.rx_buf.raw[: rx_len.value]
        magic, ver, r_op, r_seq, plen, ts_ns = struct.unpack_from(HDR_FMT, raw, 0)
        if magic != AIBRIDGE_MAGIC:
            raise ConnectionError(f"bad magic: 0x{magic:08x}")
        if HDR_SIZE + plen > rx_len.value:
            raise ConnectionError(f"truncated ctrl payload: {rx_len.value} < {HDR_SIZE + plen}")
        body = raw[HDR_SIZE : HDR_SIZE + plen]
        return r_op, r_seq, ts_ns, body

    def _recv_ctrl(self, timeout_ms: int = 5000, expected_seq: int | None = None):
        deadline = time.perf_counter() + timeout_ms / 1000.0
        while True:
            rem_ms = max(10, int((deadline - time.perf_counter()) * 1000))
            r_op, r_seq, ts_ns, body = self._recv_ctrl_raw(rem_ms)
            if r_op == AIB_OP_ASYNC_EVENT or r_seq == AIB_ASYNC_SEQ:
                if len(body) >= struct.calcsize(ASYNC_EV_FMT):
                    self.async_queue.append(self._parse_async(ts_ns, body))
                continue
            if expected_seq is not None and r_seq != expected_seq:
                if time.perf_counter() >= deadline:
                    raise TimeoutError(f"Timed out waiting for seq={expected_seq} (last saw {r_seq})")
                continue
            if r_op == AIB_OP_ERR and len(body) >= 8:
                err_code, orig_op = struct.unpack_from(ERR_FMT, body, 0)
                raise AgentCommandError(err_code, orig_op)
            return r_op, r_seq, ts_ns, body

    def wait_async_event(self, timeout_ms: int = 3000) -> dict:
        if self.mux_sock:
            return self._mux_call("wait_async_event", timeout_ms)
        if self.async_queue:
            return self.async_queue.popleft()
        deadline = time.perf_counter() + timeout_ms / 1000.0
        while time.perf_counter() < deadline:
            rem_ms = max(10, int((deadline - time.perf_counter()) * 1000))
            r_op, r_seq, ts_ns, body = self._recv_ctrl_raw(rem_ms)
            if r_op == AIB_OP_ASYNC_EVENT or r_seq == AIB_ASYNC_SEQ:
                return self._parse_async(ts_ns, body)
        raise TimeoutError("No async push event within timeout")

    def ctrl_rpc(self, opcode: int, payload: bytes = b"", timeout_ms: int = 5000):
        if self.mux_sock:
            return self._mux_call("ctrl_rpc", opcode, payload, timeout_ms)
        seq = self.seq
        self.seq += 1
        pkt = (
            struct.pack(
                HDR_FMT,
                AIBRIDGE_MAGIC,
                AIBRIDGE_PROTO_VER,
                opcode,
                seq,
                len(payload),
                time.monotonic_ns(),
            )
            + payload
        )
        if self.tcp_sock:
            self.tcp_sock.sendall(pkt)
            return self._recv_ctrl(timeout_ms, expected_seq=seq)
        tx_len = ctypes.c_int(0)
        rc = self.lib.libusb_bulk_transfer(
            self.handle, self.ctrl_out, pkt, len(pkt), ctypes.byref(tx_len), timeout_ms
        )
        if rc == LIBUSB_ERROR_TIMEOUT:
            raise TimeoutError("ctrl bulk OUT timed out")
        if rc != 0:
            raise ConnectionError(f"ctrl bulk OUT failed: {rc}")
        return self._recv_ctrl(timeout_ms, expected_seq=seq)

    def sysinfo(self):
        _, _, _, body = self.ctrl_rpc(AIB_OP_SYS_INFO)
        wcpu, online, tslots, feat, uptime = struct.unpack(SYSINFO_FMT, body)
        info = {
            "edition": self.edition if self.edition != "Unknown" else classify_edition(self.backend, self.serial),
            "backend": self.backend,
            "worker_cpu": wcpu,
            "online_cpus": online,
            "time_active_slots": tslots,
            "features": hex(feat),
            "uptime_s": round(uptime / 1e9, 3),
        }
        if self.model or self.manufacturer:
            info["device"] = f"{self.manufacturer} {self.model}".strip()
        if self.android_release:
            info["android_release"] = self.android_release
        if self.oem_hint:
            info["oem_hint"] = self.oem_hint
        if self._input_fallback_adb:
            info["input_fallback_adb"] = True
        return info

    def display_set_size(self, width: int, height: int, rotation: int = 0):
        return self.ctrl_rpc(
            AIB_OP_DISPLAY_SET_SIZE,
            struct.pack("<IIII", width, height, rotation, 0),
        )

    def bench_ping(self, count: int = 500):
        for _ in range(10):
            self.ctrl_rpc(AIB_OP_PING, b"warm")
        rtts = []
        for _ in range(count):
            t0 = time.perf_counter()
            self.ctrl_rpc(AIB_OP_PING, b"ping")
            rtts.append((time.perf_counter() - t0) * 1000.0)
        rtts.sort()
        avg = sum(rtts) / len(rtts)
        print(
            f"  [Kernel IRQ PING x{count:3d}] avg={avg:.3f} ms | min={rtts[0]:.3f} ms | "
            f"p50={rtts[len(rtts)//2]:.3f} ms | p99={rtts[int(len(rtts)*0.99)]:.3f} ms"
        )
        return avg

    def _adb_input_fallback(self, *input_args: str, timeout: int = 8) -> None:
        p = subprocess.run(
            self._adb_cmd("shell", "input", *input_args),
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=timeout, check=False,
        )
        out = (p.stdout or "").strip()
        if p.returncode != 0 or "SecurityException" in out or "INJECT_EVENTS" in out:
            hint = self.oem_hint or get_oem_touch_hint(self.manufacturer)
            raise PermissionError(f"Touch injection blocked on device: {out or 'exit ' + str(p.returncode)}. {hint}".strip())

    def touch(self, action: int, x: int, y: int, slot: int = 0, pressure: int = 128):
        if self._input_fallback_adb and self.tcp_sock:
            if action == 1:
                self._adb_input_fallback("tap", str(x), str(y), timeout=5)
            return None
        try:
            return self.ctrl_rpc(AIB_OP_INPUT_TOUCH, struct.pack(TOUCH_FMT, slot, action, pressure, x, y, slot + 1))
        except AgentCommandError as e:
            if e.err_code in (-1, -13) and self.tcp_sock and self.edition in ("Lite", "Virtual"):
                self._input_fallback_adb = True
                if action == 1:
                    self._adb_input_fallback("tap", str(x), str(y), timeout=5)
                return None
            raise

    def bench_touch(self, count: int = 200):
        rtts = []
        for _ in range(count):
            t0 = time.perf_counter()
            self.touch(1, 10, 10)
            self.touch(0, 10, 10)
            rtts.append((time.perf_counter() - t0) * 1000.0)
        rtts.sort()
        avg = sum(rtts) / len(rtts)
        print(
            f"  [Kernel IRQ TAP  x{count:3d}] avg={avg:.3f} ms | min={rtts[0]:.3f} ms | "
            f"p50={rtts[len(rtts)//2]:.3f} ms | p99={rtts[int(len(rtts)*0.99)]:.3f} ms"
        )
        return avg

    def mem_read(self, pid: int, addr: int, length: int) -> bytes:
        _, _, _, body = self.ctrl_rpc(AIB_OP_MEM_READ, struct.pack(MEM_FMT, pid, length, addr, 0, 0))
        return body

    def mem_write(self, pid: int, addr: int, data: bytes, exec_patch: bool = False) -> int:
        req = struct.pack(MEM_FMT, pid, len(data), addr, 1 if exec_patch else 0, 0) + data
        op = AIB_OP_MEM_PATCH_EXEC if exec_patch else AIB_OP_MEM_WRITE
        _, _, _, body = self.ctrl_rpc(op, req)
        return struct.unpack("<I", body)[0]

    def time_freeze(self, pid: int, uid: int = 0):
        return self.ctrl_rpc(AIB_OP_TIME_FREEZE, struct.pack(TIME_FMT, pid, uid, 1000, 1000))

    def time_resume(self, pid: int, uid: int = 0):
        return self.ctrl_rpc(AIB_OP_TIME_RESUME, struct.pack(TIME_FMT, pid, uid, 1000, 1000))

    def time_scale(self, pid: int, scale: float, uid: int = 0):
        return self.ctrl_rpc(AIB_OP_TIME_SCALE, struct.pack(TIME_FMT, pid, uid, int(scale * 1000), 1000))

    def time_reset(self, pid: int, uid: int = 0):
        return self.ctrl_rpc(AIB_OP_TIME_RESET, struct.pack(TIME_FMT, pid, uid, 1000, 1000))

    def gesture_swipe(
        self, x0: int, y0: int, x1: int, y1: int,
        duration_ms: int = 250, cx: int = -1, cy: int = -1,
        hold_end_ms: int = 0, interval_us: int = 2000,
    ):
        if self._input_fallback_adb and self.tcp_sock:
            self._adb_input_fallback("swipe", str(x0), str(y0), str(x1), str(y1), str(duration_ms), timeout=10)
            return None
        if cx < 0:
            cx = (x0 + x1) // 2
        if cy < 0:
            cy = (y0 + y1) // 2
        pkt = struct.pack(
            GESTURE_FMT, AIB_GESTURE_BEZIER_SWIPE, 0,
            duration_ms, interval_us, hold_end_ms,
            x0, y0, cx, cy, x1, y1, 0, 0,
        )
        try:
            return self.ctrl_rpc(AIB_OP_INPUT_GESTURE, pkt)
        except AgentCommandError as e:
            if e.err_code in (-1, -13) and self.tcp_sock and self.edition in ("Lite", "Virtual"):
                self._input_fallback_adb = True
                self._adb_input_fallback("swipe", str(x0), str(y0), str(x1), str(y1), str(duration_ms), timeout=10)
                return None
            raise

    def gesture_pinch(
        self,
        f0_start: tuple, f0_end: tuple,
        f1_start: tuple, f1_end: tuple,
        duration_ms: int = 300, interval_us: int = 2000,
    ):
        pkt = struct.pack(
            GESTURE_FMT, AIB_GESTURE_PINCH_ZOOM, 0,
            duration_ms, interval_us, 0,
            f0_start[0], f0_start[1], f1_start[0], f1_start[1],
            f0_end[0], f0_end[1], f1_end[0], f1_end[1],
        )
        return self.ctrl_rpc(AIB_OP_INPUT_GESTURE, pkt)

    def snap_create(self, pid: int, snap_id: int = 0, eager: bool = False):
        fl = AIB_SNAP_FLAG_EAGER_COPY if eager else 0
        _, _, _, body = self.ctrl_rpc(AIB_OP_SNAP_CREATE, struct.pack(SNAP_REQ_FMT, pid, snap_id, fl, 0))
        sid, pgs, ths, dirty, ns = struct.unpack(SNAP_REP_FMT, body)
        return {"snap_id": sid, "pages": pgs, "threads": ths, "dirty_pages": dirty, "kernel_ms": ns / 1e6}

    def snap_restore(self, pid: int, snap_id: int = 0, with_regs: bool = False):
        fl = AIB_SNAP_FLAG_WITH_REGS if with_regs else 0
        _, _, _, body = self.ctrl_rpc(AIB_OP_SNAP_RESTORE, struct.pack(SNAP_REQ_FMT, pid, snap_id, fl, 0))
        sid, pgs, ths, dirty, ns = struct.unpack(SNAP_REP_FMT, body)
        return {"snap_id": sid, "pages": pgs, "threads": ths, "dirty_pages": dirty, "kernel_ms": ns / 1e6}

    def snap_drop(self, snap_id: int = 0):
        return self.ctrl_rpc(AIB_OP_SNAP_DROP, struct.pack(SNAP_REQ_FMT, 0, snap_id, 0, 0))

    def telem_subscribe(self, filter_pid: int = 0, mask: int = AIB_TELEM_MASK_BINDER | AIB_TELEM_MASK_CRASH):
        return self.ctrl_rpc(AIB_OP_TELEM_SUBSCRIBE, struct.pack(TELEM_SUB_FMT, filter_pid, mask))

    def telem_poll(self):
        _, _, _, body = self.ctrl_rpc(AIB_OP_TELEM_POLL)
        events = []
        for off in range(0, len(body) - TELEM_EV_SZ + 1, TELEM_EV_SZ):
            ts, typ, sp, dp, code, v0, v1, sc, dc, ifc = struct.unpack_from(TELEM_EV_FMT, body, off)
            events.append({
                "ts_ns": ts,
                "type": "BINDER" if typ == AIB_TELEM_TYPE_BINDER else "CRASH",
                "src_pid": sp,
                "dst_pid_or_sig": dp,
                "code_or_tid": code,
                "val0": v0,
                "val1": v1,
                "src_comm": sc.split(b"\x00")[0].decode(errors="ignore"),
                "dst_comm": dc.split(b"\x00")[0].decode(errors="ignore"),
                "iface": ifc.split(b"\x00")[0].decode(errors="ignore"),
            })
        return events

    def bulk_sink_bench(self, total_mb: int = 8):
        if self.mux_sock:
            return self._mux_call("bulk_sink_bench", total_mb)
        if self.tcp_sock or not self.data_out:
            raise NotImplementedError("EP2 bulk DMA sink benchmark is only supported in Kernel USB edition")
        total = total_mb * 1024 * 1024
        self.ctrl_rpc(AIB_OP_BULK_SINK_BENCH, struct.pack(BULK_ARM_FMT, total, 0))
        chunk = bytes(65536)
        sent = 0
        tx_len = ctypes.c_int(0)
        t0 = time.perf_counter()
        while sent < total:
            sz = min(65536, total - sent)
            rc = self.lib.libusb_bulk_transfer(
                self.handle, self.data_out, chunk, sz, ctypes.byref(tx_len), 5000
            )
            if rc != 0:
                raise ConnectionError(f"EP2 bulk OUT failed rc={rc}")
            if tx_len.value <= 0:
                raise ConnectionError("EP2 bulk OUT stalled (0 bytes transferred)")
            sent += tx_len.value
        _, _, _, body = self._recv_ctrl(5000)
        done, k_ns = struct.unpack(BULK_DONE_FMT, body)
        dt = time.perf_counter() - t0
        mbps = (done / 1048576.0) / dt
        print(f"  [EP2 64KB DMA Sink {total_mb} MiB] {mbps:.2f} MiB/s (wall={dt*1000:.1f} ms, kernel={k_ns/1e6:.1f} ms)")
        return mbps

    def fs_stat(self, remote_path: str) -> dict:
        path_b = remote_path.encode()[:255].ljust(256, b"\x00")
        _, _, _, body = self.ctrl_rpc(AIB_OP_FS_STAT, struct.pack(FS_STAT_REQ_FMT, path_b))
        sz, mt, mode, ex = struct.unpack(FS_STAT_REP_FMT, body)
        return {"exists": bool(ex), "size": sz, "mode": oct(mode), "mtime_ns": mt}

    def fs_push(self, local_path: str, remote_path: str, mode: int = 0o755):
        if self.mux_sock:
            return self._mux_call("fs_push", local_path, remote_path, mode)
        with open(local_path, "rb") as f:
            data = f.read()
        path_b = remote_path.encode()[:255].ljust(256, b"\x00")
        t0 = time.perf_counter()
        if self.tcp_sock:
            if len(data) > MAX_TCP_PUSH_BYTES:
                raise ValueError(
                    f"File too large for single-frame universal agent push ({len(data)} > {MAX_TCP_PUSH_BYTES} bytes); "
                    "use `adb push` or Kernel USB DMA."
                )
            _, _, _, body = self.ctrl_rpc(
                AIB_OP_FS_TCP_PUSH, struct.pack("<I256s", mode, path_b) + data, timeout_ms=30000
            )
            done, _ = struct.unpack(BULK_DONE_FMT, body)
            dt = time.perf_counter() - t0
            return done, dt * 1000.0, (done / 1048576.0) / max(dt, 1e-6)
        if not self.data_out:
            raise ConnectionError("Kernel USB interface lacks EP2 bulk OUT endpoint")
        self.ctrl_rpc(AIB_OP_FS_OPEN, struct.pack(FS_OPEN_FMT, 1, mode, path_b))
        try:
            self.ctrl_rpc(AIB_OP_BULK_PUSH_ARM, struct.pack(BULK_ARM_FMT, len(data), 0))
            off = 0
            tx_len = ctypes.c_int(0)
            while off < len(data):
                chunk = data[off : off + 65536]
                rc = self.lib.libusb_bulk_transfer(
                    self.handle, self.data_out, chunk, len(chunk), ctypes.byref(tx_len), 5000
                )
                if rc != 0:
                    raise ConnectionError(f"EP2 push failed rc={rc}")
                if tx_len.value <= 0:
                    raise ConnectionError("EP2 push stalled (0 bytes transferred)")
                off += tx_len.value
            _, _, _, body = self._recv_ctrl(5000)
            done, k_ns = struct.unpack(BULK_DONE_FMT, body)
        finally:
            self.ctrl_rpc(AIB_OP_FS_CLOSE)
        dt = time.perf_counter() - t0
        return done, dt * 1000.0, (done / 1048576.0) / max(dt, 1e-6)

    def fs_pull(self, remote_path: str, max_bytes: int = 0) -> bytes:
        if self.mux_sock:
            return self._mux_call("fs_pull", remote_path, max_bytes)
        if self.tcp_sock:
            path_b = remote_path.encode()[:255].ljust(256, b"\x00")
            _, _, _, body = self.ctrl_rpc(AIB_OP_FS_TCP_PULL, path_b, timeout_ms=15000)
            return body[:max_bytes] if max_bytes > 0 else body
        st = self.fs_stat(remote_path)
        if not st["exists"]:
            raise FileNotFoundError(remote_path)
        exact_bytes = st["size"] if max_bytes <= 0 else min(st["size"], max_bytes)
        if exact_bytes == 0:
            return b""
        if not self.data_in:
            raise ConnectionError("Kernel USB interface lacks EP2 bulk IN endpoint")
        path_b = remote_path.encode()[:255].ljust(256, b"\x00")
        self.ctrl_rpc(AIB_OP_FS_OPEN, struct.pack(FS_OPEN_FMT, 0, 0, path_b))
        out = bytearray()
        try:
            self.ctrl_rpc(AIB_OP_BULK_PULL_ARM, struct.pack(BULK_ARM_FMT, exact_bytes, 0))
            rx_len = ctypes.c_int(0)
            while len(out) < exact_bytes:
                want = min(65536, exact_bytes - len(out))
                rc = self.lib.libusb_bulk_transfer(
                    self.handle, self.data_in, self.rx_buf, want, ctypes.byref(rx_len), 5000
                )
                if rc != 0:
                    raise ConnectionError(f"EP2 pull failed rc={rc}")
                out.extend(self.rx_buf.raw[: rx_len.value])
                if rx_len.value == 0:
                    break
            self._recv_ctrl(5000)
        finally:
            self.ctrl_rpc(AIB_OP_FS_CLOSE)
        return bytes(out)

    def frame_grab(self, last_seq: int = 0):
        if self.mux_sock:
            return self._mux_call("frame_grab", last_seq)
        t0 = time.perf_counter()
        _, _, _, body = self.ctrl_rpc(AIB_OP_FRAME_GRAB, struct.pack(FRAME_REQ_FMT, last_seq))
        hdr_sz = struct.calcsize(FRAME_REP_FMT)
        w, h, fmt, blen, changed, fseq, mseq, ts_ns = struct.unpack_from(FRAME_REP_FMT, body, 0)
        pixels = b""
        if changed and blen > 0:
            if self.tcp_sock:
                pixels = body[hdr_sz : hdr_sz + blen]
            else:
                if not self.data_in:
                    raise ConnectionError("Kernel USB interface lacks EP2 bulk IN endpoint")
                buf = bytearray()
                rx_len = ctypes.c_int(0)
                while len(buf) < blen:
                    want = min(65536, blen - len(buf))
                    rc = self.lib.libusb_bulk_transfer(
                        self.handle, self.data_in, self.rx_buf, want, ctypes.byref(rx_len), 3000
                    )
                    if rc != 0:
                        raise ConnectionError(f"EP2 frame bulk IN failed rc={rc}")
                    buf.extend(self.rx_buf.raw[: rx_len.value])
                    if rx_len.value == 0:
                        break
                pixels = bytes(buf)
        dt_ms = (time.perf_counter() - t0) * 1000.0
        meta = {
            "width": w,
            "height": h,
            "format": fmt,
            "byte_len": blen,
            "changed": bool(changed),
            "frame_seq": fseq,
            "mdss_commit_seq": mseq,
            "capture_ts_ns": ts_ns,
            "grab_ms": round(dt_ms, 3),
        }
        return meta, pixels

    def reflex_capture_template(self, roi_x: int, roi_y: int, roi_w: int, roi_h: int) -> dict:
        _, _, _, body = self.ctrl_rpc(
            AIB_OP_REFLEX_CAP_TMPL,
            struct.pack(REFLEX_TMPL_REQ, roi_x, roi_y, roi_w, roi_h),
        )
        grid, ar, ag, ab, valid = struct.unpack(REFLEX_TMPL_REP, body)
        return {
            "valid": bool(valid),
            "avg_rgb": (ar, ag, ab),
            "grid_hex": grid.hex(),
            "grid_bytes": grid,
        }

    def reflex_arm(
        self,
        mode: int,
        roi_x: int = 0,
        roi_y: int = 0,
        roi_w: int = 32,
        roi_h: int = 32,
        r: int = 0,
        g: int = 0,
        b: int = 0,
        tol: int = 20,
        tap_x: int = -1,
        tap_y: int = -1,
        one_shot: int = 1,
        async_push: bool = False,
        grid_tmpl: bytes = b"",
    ):
        flags = (1 if one_shot else 0) | (2 if async_push else 0)
        tmpl_b = (grid_tmpl or b"")[:32].ljust(32, b"\x00")
        pkt = struct.pack(
            REFLEX_ARM_FMT,
            mode, roi_x, roi_y, roi_w, roi_h,
            r, g, b, tol, tap_x, tap_y, flags, tmpl_b,
        )
        return self.ctrl_rpc(AIB_OP_REFLEX_ARM, pkt)

    def reflex_status(self):
        _, _, _, body = self.ctrl_rpc(AIB_OP_REFLEX_STATUS)
        armed, trig, scanned, lr, lg, lb, mad, tts, mseq, fseq = struct.unpack(REFLEX_ST_FMT, body)
        return {
            "armed": bool(armed),
            "triggered": bool(trig),
            "frames_scanned": scanned,
            "last_rgb": (lr, lg, lb),
            "last_mad": mad,
            "trigger_ts_ns": tts,
            "mdss_commit_seq": mseq,
            "frame_seq": fseq,
        }


def main() -> int:
    ap = argparse.ArgumentParser(description="AIBridge Universal Android AI Control CLI")
    ap.add_argument("cmd", choices=["bench", "sysinfo", "telem", "push", "stat"], default="bench", nargs="?")
    ap.add_argument("--src", default="")
    ap.add_argument("--dst", default="")
    ap.add_argument("--backend", choices=["auto", "kernel", "root", "lite", "virtual", "universal"], default="auto")
    ap.add_argument("--serial", default="")
    ap.add_argument("--wireless", default="", help="Android 11-16 Wireless Debugging host:port (e.g. 192.168.1.50:37891)")
    ap.add_argument("--json", action="store_true", help="Emit machine-readable JSON output")
    ap.add_argument("-y", "--yes", "--non-interactive", action="store_true", help="Run non-interactively")
    args = ap.parse_args()

    out_sink = sys.stderr if args.json else sys.stdout
    with contextlib.redirect_stdout(out_sink):
        cli = AIBridgeClient(backend=args.backend, serial=args.serial, wireless=args.wireless)
    try:
        if args.cmd == "sysinfo":
            res = cli.sysinfo()
            print(json.dumps(res) if args.json else res)
        elif args.cmd == "bench":
            with contextlib.redirect_stdout(out_sink):
                si = cli.sysinfo()
                ping_ms = cli.bench_ping(200 if cli.tcp_sock else 500)
                tap_ms = cli.bench_touch(50 if cli.tcp_sock else 200)
                mbps = 0.0 if cli.tcp_sock else cli.bulk_sink_bench(8)
            if args.json:
                print(json.dumps({"sysinfo": si, "ping_avg_ms": round(ping_ms, 3), "tap_avg_ms": round(tap_ms, 3), "dma_sink_mib_s": round(mbps, 2)}))
        elif args.cmd == "telem":
            cli.telem_subscribe(0, AIB_TELEM_MASK_BINDER | AIB_TELEM_MASK_CRASH)
            time.sleep(0.5)
            evs = cli.telem_poll()
            cli.telem_subscribe(0, 0)
            if args.json:
                print(json.dumps({"count": len(evs), "events": evs[:30]}))
            else:
                print(f"Captured {len(evs)} kernel Binder/Crash events in 500ms:")
                for e in evs[:15]:
                    print(" ", e)
        elif args.cmd == "push":
            done, ms, mbps = cli.fs_push(args.src, args.dst)
            if args.json:
                print(json.dumps({"bytes": done, "ms": round(ms, 2), "mib_per_s": round(mbps, 2)}))
            else:
                print(f"Zero-ADB kernel pushed {done} bytes in {ms:.2f} ms ({mbps:.2f} MiB/s)")
        elif args.cmd == "stat":
            st = cli.fs_stat(args.dst or args.src)
            print(json.dumps(st) if args.json else st)
        return 0
    finally:
        cli.close()


if __name__ == "__main__":
    raise SystemExit(main())
