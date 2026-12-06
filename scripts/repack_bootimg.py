#!/usr/bin/env python3
"""
Unpack & repack Android boot image v0 (Xiaomi Mi 6 sagit) without external mkbootimg.
Preserves exact ramdisk, load addresses, os_version, and page_size from boot_orig.img,
replacing only the kernel (Image.gz-dtb) and optionally appending kernel cmdline args.
"""
import argparse
import hashlib
import math
import os
import struct
import sys

BOOT_MAGIC = b"ANDROID!"


def align(val: int, page_size: int) -> int:
    return ((val + page_size - 1) // page_size) * page_size


def parse_bootimg(path: str):
    with open(path, "rb") as f:
        data = f.read()
    if data[:8] != BOOT_MAGIC:
        raise ValueError(f"Not an ANDROID! boot image: {path}")

    (
        kernel_size,
        kernel_addr,
        ramdisk_size,
        ramdisk_addr,
        second_size,
        second_addr,
        tags_addr,
        page_size,
        header_version,
        os_version,
    ) = struct.unpack("<10I", data[8:48])

    name = data[48:64].split(b"\x00")[0].decode("ascii", errors="ignore")
    cmdline = data[64:576].split(b"\x00")[0].decode("ascii", errors="ignore")
    extra_cmdline = data[608:1632].split(b"\x00")[0].decode("ascii", errors="ignore")

    k_off = page_size
    r_off = k_off + align(kernel_size, page_size)
    s_off = r_off + align(ramdisk_size, page_size)

    return {
        "kernel_size": kernel_size,
        "kernel_addr": kernel_addr,
        "ramdisk_size": ramdisk_size,
        "ramdisk_addr": ramdisk_addr,
        "second_size": second_size,
        "second_addr": second_addr,
        "tags_addr": tags_addr,
        "page_size": page_size,
        "header_version": header_version,
        "os_version": os_version,
        "name": name,
        "cmdline": cmdline,
        "extra_cmdline": extra_cmdline,
        "kernel": data[k_off : k_off + kernel_size],
        "ramdisk": data[r_off : r_off + ramdisk_size],
        "second": data[s_off : s_off + second_size],
    }


def repack_bootimg(orig_path: str, new_kernel_path: str, out_path: str, append_cmdline: str):
    info = parse_bootimg(orig_path)
    with open(new_kernel_path, "rb") as f:
        kernel = f.read()

    ramdisk = info["ramdisk"]
    second = info["second"]
    page_size = info["page_size"]

    full_cmdline = info["cmdline"]
    if info["extra_cmdline"]:
        full_cmdline = (full_cmdline + " " + info["extra_cmdline"]).strip()
    if append_cmdline:
        for tok in append_cmdline.split():
            if tok not in full_cmdline.split():
                full_cmdline = (full_cmdline + " " + tok).strip()

    cmdline_bytes = full_cmdline.encode("ascii")
    if len(cmdline_bytes) > 511 + 1023:
        raise ValueError("cmdline exceeds Android bootimg v0 max length")
    cmd_main = cmdline_bytes[:511]
    cmd_extra = cmdline_bytes[511:]

    # SHA-1 ID matching AOSP mkbootimg
    sha = hashlib.sha1()
    sha.update(kernel)
    sha.update(struct.pack("<I", len(kernel)))
    sha.update(ramdisk)
    sha.update(struct.pack("<I", len(ramdisk)))
    sha.update(second)
    sha.update(struct.pack("<I", len(second)))
    boot_id = sha.digest().ljust(32, b"\x00")

    hdr = bytearray(page_size)
    hdr[0:8] = BOOT_MAGIC
    struct.pack_into(
        "<10I",
        hdr,
        8,
        len(kernel),
        info["kernel_addr"],
        len(ramdisk),
        info["ramdisk_addr"],
        len(second),
        info["second_addr"],
        info["tags_addr"],
        page_size,
        info["header_version"],
        info["os_version"],
    )
    name_b = info["name"].encode("ascii")[:15]
    hdr[48 : 48 + len(name_b)] = name_b
    hdr[64 : 64 + len(cmd_main)] = cmd_main
    hdr[576:608] = boot_id
    hdr[608 : 608 + len(cmd_extra)] = cmd_extra

    def pad(b: bytes) -> bytes:
        rem = len(b) % page_size
        return b if rem == 0 else b + b"\x00" * (page_size - rem)

    out_bytes = bytes(hdr) + pad(kernel) + pad(ramdisk) + pad(second)
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "wb") as f:
        f.write(out_bytes)

    print(f"[OK] Packed {out_path} ({len(out_bytes) / 1048576:.2f} MiB)")
    print(f"     Kernel:  {len(kernel)} bytes (orig {info['kernel_size']})")
    print(f"     Ramdisk: {len(ramdisk)} bytes (preserved verbatim)")
    print(f"     Cmdline: {full_cmdline}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--orig", required=True)
    ap.add_argument("--kernel", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--append-cmdline", default="")
    args = ap.parse_args()
    repack_bootimg(args.orig, args.kernel, args.out, args.append_cmdline)


if __name__ == "__main__":
    main()
