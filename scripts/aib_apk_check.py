#!/usr/bin/env python3
"""
aib_apk_check.py - Pure-Python APK / AAB Release & 16KB Memory Page Alignment Auditor (v3.2)
Checks Google Play API 35+ mandatory 16KB ELF64 PT_LOAD alignment + ZIP entry alignment for
arm64-v8a & x86_64 native .so libraries, inspects DEX/size, and scans APK assets for leaked
keystores or secrets — with zero external readelf/objdump dependencies.

Usage:
  python3 scripts/aib_apk_check.py /path/to/app-release.apk --json --yes
"""
from __future__ import annotations

import argparse
import json
import os
import re
import struct
import sys
import zipfile
from pathlib import Path

PAGE_16K = 16384
ELF_MAGIC = b"\x7fELF"
PT_LOAD = 1

SECRET_PATTERNS = [
    ("Google/Firebase API Key (verify package/SHA-1 restrictions)", "MEDIUM", re.compile(rb"AIza[0-9A-Za-z\-_]{35}")),
    ("OpenAI / Anthropic Secret Key", "CRITICAL", re.compile(rb"sk-(?:proj-|ant-)?[A-Za-z0-9_\-]{24,}")),
    ("GitHub Token", "CRITICAL", re.compile(rb"gh[pousr]_[A-Za-z0-9]{30,}")),
    ("Private Key", "CRITICAL", re.compile(rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
]

_ASSET_ENTRY_RE = re.compile(r"^(?:[^/]+/)?(?:assets|res/raw)/")


def parse_elf64_load_alignments(data: bytes) -> dict:
    """Parse ELF64 program headers in pure Python and verify PT_LOAD 16KB alignment."""
    if len(data) < 64 or data[:4] != ELF_MAGIC:
        return {"valid_elf": False}
    ei_class = data[4]  # 1 = 32-bit, 2 = 64-bit
    ei_data = data[5]   # 1 = little-endian, 2 = big-endian
    if ei_class != 2:
        return {"valid_elf": True, "bits": 32, "alignments": [], "aligned_16k": True}

    endian = "<" if ei_data == 1 else ">"
    e_phoff = struct.unpack_from(f"{endian}Q", data, 32)[0]
    e_phentsize, e_phnum = struct.unpack_from(f"{endian}HH", data, 54)

    aligns = []
    congruent = True
    for i in range(e_phnum):
        off = e_phoff + i * e_phentsize
        if off + 56 > len(data):
            break
        p_type = struct.unpack_from(f"{endian}I", data, off)[0]
        if p_type == PT_LOAD:
            p_offset, p_vaddr = struct.unpack_from(f"{endian}QQ", data, off + 8)
            p_align = struct.unpack_from(f"{endian}Q", data, off + 48)[0]
            aligns.append(p_align)
            if (p_offset % PAGE_16K) != (p_vaddr % PAGE_16K):
                congruent = False

    min_align = min(aligns) if aligns else 0
    valid_aligns = bool(aligns) and all(a >= PAGE_16K and (a % PAGE_16K == 0) and (a & (a - 1) == 0) for a in aligns)
    return {
        "valid_elf": True,
        "bits": 64,
        "load_segments": len(aligns),
        "min_p_align": min_align,
        "offset_vaddr_16k_congruent": congruent,
        "aligned_16k": valid_aligns and congruent,
    }


def compute_zip_data_offset(fp, info: zipfile.ZipInfo) -> int:
    """Return exact byte offset of the payload data inside the ZIP archive."""
    fp.seek(info.header_offset)
    hdr = fp.read(30)
    if len(hdr) < 30 or hdr[:4] != b"PK\x03\x04":
        return -1
    fname_len, extra_len = struct.unpack_from("<HH", hdr, 26)
    return info.header_offset + 30 + fname_len + extra_len


def audit_apk(artifact_path: Path) -> dict:
    if not artifact_path.is_file():
        raise FileNotFoundError(f"APK/AAB not found: {artifact_path}")

    size_bytes = artifact_path.stat().st_size
    is_aab = artifact_path.suffix.lower() == ".aab"
    findings: list[dict] = []
    so_reports: list[dict] = []
    dex_files: list[str] = []
    leaked_assets: list[str] = []

    with open(artifact_path, "rb") as raw_fp, zipfile.ZipFile(raw_fp, "r") as zf:
        for info in zf.infolist():
            name = info.filename
            low = name.lower()
            if name.endswith(".dex"):
                dex_files.append(name)

            # Check for accidentally packaged keystores or private keys
            if low.endswith((".jks", ".keystore", ".p12", ".pem")):
                leaked_assets.append(name)
                findings.append({
                    "id": "APK-01-KEYSTORE-BUNDLED",
                    "severity": "CRITICAL",
                    "entry": name,
                    "title": f"Signing/private key material bundled inside package: {name}",
                    "fix": "Remove key files from src/main/assets and res/raw immediately and rotate keys.",
                })

            # Scan small text/config assets (including dynamic feature modules in AABs) for leaked API keys
            if _ASSET_ENTRY_RE.match(name) and info.file_size <= 512 * 1024:
                with zf.open(info, "r") as ef:
                    blob = ef.read(512 * 1024)
                for label, sev, pat in SECRET_PATTERNS:
                    if pat.search(blob):
                        findings.append({
                            "id": "APK-02-ASSET-SECRET",
                            "severity": sev,
                            "entry": name,
                            "title": f"Hardcoded {label} packaged inside {name}",
                            "fix": "Never ship raw secret keys inside APK assets; proxy requests through a backend (for Firebase API keys, enforce Android package + SHA-1 restrictions).",
                        })

            # Check 64-bit native .so ELF 16KB page alignment (stream only ELF header + program headers, not 100+ MB .so)
            if name.endswith(".so") and ("arm64-v8a/" in name or "x86_64/" in name):
                with zf.open(info, "r") as sf:
                    so_head = sf.read(65536)
                    if len(so_head) >= 64 and so_head[:4] == ELF_MAGIC and so_head[4] == 2:
                        endian = "<" if so_head[5] == 1 else ">"
                        e_phoff = struct.unpack_from(f"{endian}Q", so_head, 32)[0]
                        e_phentsize, e_phnum = struct.unpack_from(f"{endian}HH", so_head, 54)
                        need = int(e_phoff + e_phentsize * e_phnum)
                        if len(so_head) < need <= 8 * 1024 * 1024:
                            so_head += sf.read(need - len(so_head))
                elf = parse_elf64_load_alignments(so_head)
                data_off = compute_zip_data_offset(raw_fp, info)
                stored_uncompressed = info.compress_type == zipfile.ZIP_STORED
                zip_16k_ok = (not stored_uncompressed) or is_aab or (data_off >= 0 and data_off % PAGE_16K == 0)

                entry_rep = {
                    "entry": name,
                    "size_bytes": info.file_size,
                    "compressed": not stored_uncompressed,
                    "elf_min_p_align": elf.get("min_p_align", 0),
                    "elf_16k_ok": elf.get("aligned_16k", False),
                    "zip_data_offset": data_off,
                    "zip_16k_ok": zip_16k_ok,
                }
                so_reports.append(entry_rep)

                if elf.get("valid_elf") and elf.get("bits") == 64 and not elf.get("aligned_16k"):
                    findings.append({
                        "id": "APK-03-ELF-16KB",
                        "severity": "HIGH",
                        "entry": name,
                        "title": f"64-bit native library not 16KB ELF aligned (p_align={elf.get('min_p_align')}): {name}",
                        "fix": "Upgrade NDK to r28+ or pass '-Wl,-z,max-page-size=16384' and update outdated 3rd-party SDKs (Play Store API 35+ requirement).",
                    })
                if not zip_16k_ok:
                    findings.append({
                        "id": "APK-04-ZIP-16KB",
                        "severity": "HIGH",
                        "entry": name,
                        "title": f"Uncompressed .so ZIP offset not 16KB aligned (offset={data_off}): {name}",
                        "fix": "Use AGP 8.5.1+ / 9.0+ with zipalign -P 16 -f 4 so uncompressed .so files align on 16KB boundaries.",
                    })

    critical_or_high = [f for f in findings if f["severity"] in ("CRITICAL", "HIGH")]
    return {
        "ok": len(critical_or_high) == 0,
        "artifact": str(artifact_path),
        "format": "aab" if is_aab else "apk",
        "size_bytes": size_bytes,
        "size_mib": round(size_bytes / (1024 * 1024), 2),
        "dex_count": len(dex_files),
        "native_64bit_so_count": len(so_reports),
        "all_16kb_aligned": all(s["elf_16k_ok"] and s["zip_16k_ok"] for s in so_reports),
        "native_64bit_libs": so_reports,
        "finding_count": len(findings),
        "findings": findings,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="AIBridge APK/AAB 16KB Page-Alignment & Release Binary Auditor")
    ap.add_argument("artifact", help="Path to .apk or .aab file")
    ap.add_argument("--json", action="store_true", help="Emit JSON output")
    ap.add_argument("-y", "--yes", "--non-interactive", action="store_true", help="Non-interactive mode")
    args = ap.parse_args()

    res = audit_apk(Path(args.artifact).expanduser().resolve())
    if args.json:
        print(json.dumps(res, indent=2, ensure_ascii=False))
    else:
        print(f"=== AIBridge APK/AAB Binary Audit: {'PASS' if res['ok'] else 'FAIL'} ===")
        print(f"File: {res['artifact']} ({res['size_mib']} MiB | {res['dex_count']} DEX | {res['native_64bit_so_count']} 64-bit .so)")
        print(f"16KB Page Alignment: {'OK' if res['all_16kb_aligned'] else 'FAILED'}")
        for f in res["findings"]:
            print(f"  [{f['severity']}] {f['id']} ({f['entry']}) - {f['title']}")
            print(f"      Fix: {f['fix']}")
    return 0 if res["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
