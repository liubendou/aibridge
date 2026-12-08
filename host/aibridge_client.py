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
import argparse
import collections
import contextlib
import ctypes
import json
import os
import pickle
import socket
import struct
import subprocess
import sys
import time

MUX_SOCK_PATH = "/tmp/aibridge_mux.sock"
UNIVERSAL_TCP_PORT = 27183

AIBRIDGE_MAGIC = 0x41494252
AIBRIDGE_PROTO_VER = 5
AIB_ASYNC_SEQ = 0xFFFFFFFF

AIB_OP_PING             = 0x0001
AIB_OP_PONG             = 0x0002
AIB_OP_SYS_INFO         = 0x0003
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


OEM_TOUCH_HINTS = {
    "xiaomi": "小米/红米 (HyperOS/MIUI) 未解BL提示：请在「开发者选项」同时打开「USB 调试（安全设置）」，即可解锁免 Root 高速触控注入。",
    "redmi": "小米/红米 (HyperOS/MIUI) 未解BL提示：请在「开发者选项」同时打开「USB 调试（安全设置）」，即可解锁免 Root 高速触控注入。",
    "poco": "POCO (HyperOS/MIUI) 未解BL提示：请在「开发者选项」同时打开「USB 调试（安全设置）」。",
    "oppo": "OPPO/一加/真我 (ColorOS) 未解BL提示：请在「开发者选项」底部打开「禁止权限监控」，即可解锁免 Root 高速触控注入。",
    "oneplus": "一加/OPPO (ColorOS/OxygenOS) 未解BL提示：请在「开发者选项」打开「禁止权限监控」。",
    "realme": "真我 realme UI 未解BL提示：请在「开发者选项」打开「禁止权限监控」。",
    "vivo": "vivo/iQOO (OriginOS) 未解BL提示：请在「开发者选项」打开「USB 模拟点击」。",
    "iqoo": "iQOO/vivo (OriginOS) 未解BL提示：请在「开发者选项」打开「USB 模拟点击」。",
    "huawei": "华为 (HarmonyOS/EMUI) 未解BL提示：请在「开发者选项」打开「仅充电模式下允许 ADB 调试」。",
    "honor": "荣耀 (MagicOS) 未解BL提示：请在「开发者选项」打开「仅充电模式下允许 ADB 调试」。",
}


def get_oem_touch_hint(manufacturer: str) -> str:
    low = (manufacturer or "").strip().lower()
    for key, hint in OEM_TOUCH_HINTS.items():
        if key in low:
            return hint
    return ""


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
        self.backend = "unknown"
        self.edition = "Unknown"
        self.manufacturer = ""
        self.model = ""
        self.android_release = ""
        self.oem_hint = ""
        self._input_fallback_adb = False
        self.serial = serial or os.environ.get("ANDROID_SERIAL", "")
        self.wireless = wireless.strip()
        self.async_queue = collections.deque(maxlen=256)
        self.lib = None
        self.ctx = None
        self.handle = None
        self.intf_num = -1
        self.ctrl_in = self.ctrl_out = self.data_in = self.data_out = 0
        self.seq = 1
        self.rx_buf = None

        if self.wireless:
            subprocess.run(["adb", "connect", self.wireless], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10, check=False)
            if not self.serial:
                self.serial = self.wireless

        if use_mux and backend == "auto" and not self.wireless and os.path.exists(MUX_SOCK_PATH):
            try:
                s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                s.connect(MUX_SOCK_PATH)
                self.mux_sock = s
                self.backend = "mux"
                self.edition = "Kernel"
                print(f"[AIBridge] Connected via Multiplexer {MUX_SOCK_PATH} (Edition: Kernel)")
                return
            except OSError:
                pass

        if backend in ("auto", "kernel") and not self.wireless:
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
            self._connect_universal_tcp(force_unrooted=(backend == "lite"))
            return
        raise RuntimeError(f"Unsupported backend: {backend}")

    def _init_libusb(self):
        self.lib = ctypes.CDLL("libusb-1.0.so.0")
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
        base = ["adb"]
        if self.serial:
            base += ["-s", self.serial]
        return base + list(args)

    def _tcp_recv_exact(self, n: int) -> bytes:
        buf = bytearray()
        while len(buf) < n:
            chunk = self.tcp_sock.recv(n - len(buf))
            if not chunk:
                raise RuntimeError("Universal agent TCP connection closed")
            buf.extend(chunk)
        return bytes(buf)

    def _try_connect_tcp(self, port: int = UNIVERSAL_TCP_PORT) -> bool:
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.settimeout(1.0)
            s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            s.connect(("127.0.0.1", port))
            self.tcp_sock = s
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

    def _connect_universal_tcp(self, port: int = UNIVERSAL_TCP_PORT, force_unrooted: bool = False):
        subprocess.run(self._adb_cmd("forward", f"tcp:{port}", f"tcp:{port}"),
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
        if not self._try_connect_tcp(port):
            jar_local = os.path.join(
                os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                "device", "prebuilt", "aibridge_agent.jar",
            )
            if not os.path.isfile(jar_local):
                raise RuntimeError(f"Universal agent jar not found: {jar_local}")
            subprocess.run(self._adb_cmd("push", jar_local, "/data/local/tmp/aibridge_agent.jar"),
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
            # Try root launch unless Lite (unrooted) mode was explicitly requested
            has_su = False if force_unrooted else (
                subprocess.run(
                    self._adb_cmd("shell", "su -c id"),
                    stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, check=False
                ).stdout.find("uid=0") >= 0
            )
            launch = (
                f"su -c 'nohup sh -c \"CLASSPATH=/data/local/tmp/aibridge_agent.jar "
                f"/system/bin/app_process / AibUniversalAgent 270 {port} /proc/aibridge_frame "
                f">/dev/null 2>&1\" </dev/null >/dev/null 2>&1 &'"
                if has_su else
                f"nohup sh -c 'CLASSPATH=/data/local/tmp/aibridge_agent.jar "
                f"/system/bin/app_process / AibUniversalAgent 270 {port} /proc/aibridge_frame "
                f">/dev/null 2>&1' </dev/null >/dev/null 2>&1 &"
            )
            subprocess.Popen(self._adb_cmd("shell", launch),
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            for _ in range(30):
                time.sleep(0.15)
                if self._try_connect_tcp(port):
                    break
            else:
                raise RuntimeError("Failed to start AibUniversalAgent on device")

        _, _, _, body = self.ctrl_rpc(AIB_OP_SYS_INFO)
        _, _, _, feat, _ = struct.unpack(SYSINFO_FMT, body)
        self.backend = "universal_root" if (feat & 0xF0) == 0xF0 else "universal_shell"
        self._probe_device_props()
        print(f"[AIBridge] Connected Universal Android Agent (Edition: {self.edition} | {self.backend}) on 127.0.0.1:{port}")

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
        raw = pickle.dumps({"cmd": cmd, "args": args, "kwargs": kwargs}, protocol=pickle.HIGHEST_PROTOCOL)
        self.mux_sock.sendall(struct.pack("<I", len(raw)) + raw)
        hdr = bytearray()
        while len(hdr) < 4:
            c = self.mux_sock.recv(4 - len(hdr))
            if not c:
                raise RuntimeError("Mux connection closed")
            hdr.extend(c)
        (n,) = struct.unpack("<I", hdr)
        body = bytearray()
        while len(body) < n:
            c = self.mux_sock.recv(n - len(body))
            if not c:
                raise RuntimeError("Mux connection closed")
            body.extend(c)
        resp = pickle.loads(body)
        if not resp["ok"]:
            raise RuntimeError(resp["err"])
        return resp["res"]

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()
        return False

    def close(self):
        if self.mux_sock:
            self.mux_sock.close()
            self.mux_sock = None
            return
        if self.tcp_sock:
            self.tcp_sock.close()
            self.tcp_sock = None
            return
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
                raise RuntimeError(f"bad magic: 0x{magic:08x}")
            body = self._tcp_recv_exact(plen) if plen > 0 else b""
            return r_op, r_seq, ts_ns, body

        rx_len = ctypes.c_int(0)
        rc = self.lib.libusb_bulk_transfer(
            self.handle, self.ctrl_in, self.rx_buf, 4096, ctypes.byref(rx_len), timeout_ms
        )
        if rc != 0:
            raise RuntimeError(f"ctrl bulk IN failed: {rc}")
        raw = self.rx_buf.raw[: rx_len.value]
        magic, ver, r_op, r_seq, plen, ts_ns = struct.unpack_from(HDR_FMT, raw, 0)
        if magic != AIBRIDGE_MAGIC:
            raise RuntimeError(f"bad magic: 0x{magic:08x}")
        body = raw[HDR_SIZE : HDR_SIZE + plen]
        return r_op, r_seq, ts_ns, body

    def _recv_ctrl(self, timeout_ms: int = 5000):
        while True:
            r_op, r_seq, ts_ns, body = self._recv_ctrl_raw(timeout_ms)
            if r_op == AIB_OP_ASYNC_EVENT or r_seq == AIB_ASYNC_SEQ:
                if len(body) >= struct.calcsize(ASYNC_EV_FMT):
                    self.async_queue.append(self._parse_async(ts_ns, body))
                continue
            if r_op == AIB_OP_ERR and len(body) >= 8:
                err_code, orig_op = struct.unpack_from(ERR_FMT, body, 0)
                raise RuntimeError(f"Kernel error {err_code} for opcode 0x{orig_op:04x}")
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
            return self._recv_ctrl(timeout_ms)
        tx_len = ctypes.c_int(0)
        rc = self.lib.libusb_bulk_transfer(
            self.handle, self.ctrl_out, pkt, len(pkt), ctypes.byref(tx_len), timeout_ms
        )
        if rc != 0:
            raise RuntimeError(f"ctrl bulk OUT failed: {rc}")
        return self._recv_ctrl(timeout_ms)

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

    def touch(self, action: int, x: int, y: int, slot: int = 0, pressure: int = 128):
        if self._input_fallback_adb and self.tcp_sock:
            if action == 1:
                subprocess.run(self._adb_cmd("shell", "input", "tap", str(x), str(y)),
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5, check=False)
            return None
        try:
            return self.ctrl_rpc(AIB_OP_INPUT_TOUCH, struct.pack(TOUCH_FMT, slot, action, pressure, x, y, slot + 1))
        except RuntimeError:
            if self.tcp_sock and self.edition in ("Lite", "Virtual"):
                self._input_fallback_adb = True
                if action == 1:
                    subprocess.run(self._adb_cmd("shell", "input", "tap", str(x), str(y)),
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5, check=False)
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
            subprocess.run(
                self._adb_cmd("shell", "input", "swipe", str(x0), str(y0), str(x1), str(y1), str(duration_ms)),
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10, check=False,
            )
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
        except RuntimeError:
            if self.tcp_sock and self.edition in ("Lite", "Virtual"):
                self._input_fallback_adb = True
                subprocess.run(
                    self._adb_cmd("shell", "input", "swipe", str(x0), str(y0), str(x1), str(y1), str(duration_ms)),
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10, check=False,
                )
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
                raise RuntimeError(f"EP2 bulk OUT failed rc={rc}")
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
            _, _, _, body = self.ctrl_rpc(
                AIB_OP_FS_TCP_PUSH, struct.pack("<I256s", mode, path_b) + data, timeout_ms=15000
            )
            done, _ = struct.unpack(BULK_DONE_FMT, body)
            dt = time.perf_counter() - t0
            return done, dt * 1000.0, (done / 1048576.0) / max(dt, 1e-6)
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
                    raise RuntimeError(f"EP2 push failed rc={rc}")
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
                    raise RuntimeError(f"EP2 pull failed rc={rc}")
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
                buf = bytearray()
                rx_len = ctypes.c_int(0)
                while len(buf) < blen:
                    want = min(65536, blen - len(buf))
                    rc = self.lib.libusb_bulk_transfer(
                        self.handle, self.data_in, self.rx_buf, want, ctypes.byref(rx_len), 3000
                    )
                    if rc != 0:
                        raise RuntimeError(f"EP2 frame bulk IN failed rc={rc}")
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
