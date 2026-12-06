#!/usr/bin/env python3
"""
fastboot_ram_boot.py - Clean synchronous libusb-1.0 Fastboot RAM booter
Avoids Android SDK fastboot async URB / reap_urb protocol bugs on Linux + AMD xHCI.
Does ONLY `download` + `boot` (pure RAM boot, zero flash writes).
"""
import ctypes
import sys
import time

FASTBOOT_VID = 0x18D1
FASTBOOT_PID = 0xD00D


class DevDesc(ctypes.Structure):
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


class EpDesc(ctypes.Structure):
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


class IntfDesc(ctypes.Structure):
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
        ("endpoint", ctypes.POINTER(EpDesc)),
        ("extra", ctypes.c_void_p),
        ("extra_length", ctypes.c_int),
    ]


class Intf(ctypes.Structure):
    _fields_ = [("altsetting", ctypes.POINTER(IntfDesc)), ("num_altsetting", ctypes.c_int)]


class CfgDesc(ctypes.Structure):
    _fields_ = [
        ("bLength", ctypes.c_uint8),
        ("bDescriptorType", ctypes.c_uint8),
        ("wTotalLength", ctypes.c_uint16),
        ("bNumInterfaces", ctypes.c_uint8),
        ("bConfigurationValue", ctypes.c_uint8),
        ("iConfiguration", ctypes.c_uint8),
        ("bmAttributes", ctypes.c_uint8),
        ("MaxPower", ctypes.c_uint8),
        ("interface", ctypes.POINTER(Intf)),
        ("extra", ctypes.c_void_p),
        ("extra_length", ctypes.c_int),
    ]


def main():
    if len(sys.argv) < 2:
        print(f"Usage: {sys.argv[0]} <boot.img> [chunk_kb]")
        sys.exit(1)
    img_path = sys.argv[1]
    chunk_sz = int(sys.argv[2]) * 1024 if len(sys.argv) > 2 else 4096

    with open(img_path, "rb") as f:
        data = f.read()

    lib = ctypes.CDLL("libusb-1.0.so.0")
    lib.libusb_init.argtypes = [ctypes.POINTER(ctypes.c_void_p)]
    lib.libusb_get_device_list.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))]
    lib.libusb_get_device_list.restype = ctypes.c_ssize_t
    lib.libusb_get_device_descriptor.argtypes = [ctypes.c_void_p, ctypes.POINTER(DevDesc)]
    lib.libusb_get_active_config_descriptor.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.POINTER(CfgDesc))]
    lib.libusb_free_config_descriptor.argtypes = [ctypes.POINTER(CfgDesc)]
    lib.libusb_free_device_list.argtypes = [ctypes.POINTER(ctypes.c_void_p), ctypes.c_int]
    lib.libusb_open.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]
    lib.libusb_claim_interface.argtypes = [ctypes.c_void_p, ctypes.c_int]
    lib.libusb_release_interface.argtypes = [ctypes.c_void_p, ctypes.c_int]
    lib.libusb_close.argtypes = [ctypes.c_void_p]
    lib.libusb_exit.argtypes = [ctypes.c_void_p]
    lib.libusb_bulk_transfer.argtypes = [
        ctypes.c_void_p, ctypes.c_uint8, ctypes.c_char_p, ctypes.c_int,
        ctypes.POINTER(ctypes.c_int), ctypes.c_uint,
    ]

    ctx = ctypes.c_void_p()
    assert lib.libusb_init(ctypes.byref(ctx)) == 0
    devs = ctypes.POINTER(ctypes.c_void_p)()
    cnt = lib.libusb_get_device_list(ctx, ctypes.byref(devs))
    handle = ctypes.c_void_p()
    ep_in = ep_out = intf_num = None
    for i in range(cnt):
        dd = DevDesc()
        if lib.libusb_get_device_descriptor(devs[i], ctypes.byref(dd)) != 0:
            continue
        if dd.idVendor == FASTBOOT_VID and dd.idProduct == FASTBOOT_PID:
            cfgp = ctypes.POINTER(CfgDesc)()
            assert lib.libusb_get_active_config_descriptor(devs[i], ctypes.byref(cfgp)) == 0
            cfg = cfgp.contents
            for j in range(cfg.bNumInterfaces):
                alt = cfg.interface[j].altsetting[0]
                if alt.bInterfaceClass == 0xFF and alt.bInterfaceSubClass == 0x42 and alt.bInterfaceProtocol == 0x03:
                    intf_num = alt.bInterfaceNumber
                    for e in range(alt.bNumEndpoints):
                        a = alt.endpoint[e].bEndpointAddress
                        if a & 0x80:
                            ep_in = a
                        else:
                            ep_out = a
            lib.libusb_free_config_descriptor(cfgp)
            assert lib.libusb_open(devs[i], ctypes.byref(handle)) == 0
            assert lib.libusb_claim_interface(handle, intf_num) == 0
            break
    lib.libusb_free_device_list(devs, 1)
    if not handle:
        raise RuntimeError("Fastboot device (18d1:d00d) not found")

    rx = ctypes.create_string_buffer(256)

    def send_raw(b: bytes, timeout=5000):
        n = ctypes.c_int(0)
        rc = lib.libusb_bulk_transfer(handle, ep_out, b, len(b), ctypes.byref(n), timeout)
        if rc != 0 or n.value != len(b):
            raise RuntimeError(f"bulk OUT failed rc={rc} sent={n.value}/{len(b)}")

    def recv_resp(timeout=10000) -> str:
        while True:
            n = ctypes.c_int(0)
            rc = lib.libusb_bulk_transfer(handle, ep_in, rx, 256, ctypes.byref(n), timeout)
            if rc != 0:
                raise RuntimeError(f"bulk IN failed rc={rc}")
            s = rx.raw[: n.value].decode(errors="ignore")
            if s.startswith("INFO"):
                print("  [INFO]", s[4:])
                continue
            return s

    send_raw(b"getvar:product")
    print("[1] getvar:product ->", recv_resp())

    cmd = f"download:{len(data):08x}".encode()
    send_raw(cmd)
    r = recv_resp()
    print(f"[2] {cmd.decode()} -> {r}")
    if not r.startswith("DATA"):
        raise RuntimeError(f"Unexpected download response: {r}")

    t0 = time.perf_counter()
    off = 0
    total = len(data)
    while off < total:
        end = min(off + chunk_sz, total)
        send_raw(data[off:end], timeout=5000)
        off = end
    r = recv_resp(15000)
    dt = time.perf_counter() - t0
    print(f"[3] Sent {total} bytes in {dt:.2f}s ({total/1048576/dt:.1f} MiB/s) -> {r}")
    if not r.startswith("OKAY"):
        raise RuntimeError(f"Download not OKAY: {r}")

    send_raw(b"boot")
    r = recv_resp(15000)
    print(f"[4] boot -> {r}")
    lib.libusb_release_interface(handle, intf_num)
    lib.libusb_close(handle)
    lib.libusb_exit(ctx)


if __name__ == "__main__":
    main()
