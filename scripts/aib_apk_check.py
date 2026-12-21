#!/usr/bin/env python3
"""
aib_apk_check.py - Pure-Python APK / AAB Release & 16KB Memory Page Alignment Auditor (v3.5.0)
Checks Google Play API 35+ mandatory 16KB ELF64 PT_LOAD alignment + ZIP entry alignment for
arm64-v8a & x86_64 native .so libraries, inspects binary AXML AndroidManifest flags
(`testOnly`, `debuggable`, `sideloadable`), detects emulator ABI bloat (`x86_64` alongside
`arm64-v8a`), inspects DEX/size, and scans APK assets for leaked keystores or secrets —
with zero external readelf/objdump/aapt2 dependencies.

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

RES_XML_TYPE = 0x0003
RES_STRING_POOL_TYPE = 0x0001
RES_XML_RESOURCE_MAP_TYPE = 0x0180
RES_XML_START_ELEMENT_TYPE = 0x0102

ATTR_ID_DEBUGGABLE = 0x0101000F
ATTR_ID_TEST_ONLY = 0x01010272

TYPE_STRING = 0x03
TYPE_INT_BOOLEAN = 0x12

SECRET_PATTERNS = [
    ("Google/Firebase API Key (verify package/SHA-1 restrictions)", "MEDIUM", re.compile(rb"AIza[0-9A-Za-z\-_]{35}")),
    ("OpenAI / Anthropic Secret Key", "CRITICAL", re.compile(rb"sk-(?:proj-|ant-)?[A-Za-z0-9_\-]{24,}")),
    ("GitHub Token", "CRITICAL", re.compile(rb"gh[pousr]_[A-Za-z0-9]{30,}")),
    ("Private Key", "CRITICAL", re.compile(rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
]

_ASSET_ENTRY_RE = re.compile(r"^(?:[^/]+/)?(?:assets|res/raw)/")
_ABI_ENTRY_RE = re.compile(r"^(?:[^/]+/)?lib/([^/]+)/[^/]+\.so$")


def _read_utf8_len(buf: bytes, pos: int) -> tuple[int, int]:
    if pos >= len(buf):
        return 0, pos
    b = buf[pos]
    if b & 0x80:
        if pos + 1 >= len(buf):
            return 0, len(buf)
        return ((b & 0x7F) << 8) | buf[pos + 1], pos + 2
    return b, pos + 1


def _read_utf16_len(buf: bytes, pos: int) -> tuple[int, int]:
    if pos + 2 > len(buf):
        return 0, len(buf)
    v = struct.unpack_from("<H", buf, pos)[0]
    if v & 0x8000:
        if pos + 4 > len(buf):
            return 0, len(buf)
        v2 = struct.unpack_from("<H", buf, pos + 2)[0]
        return ((v & 0x7FFF) << 16) | v2, pos + 4
    return v, pos + 2


def _parse_string_pool(axml: bytes, chunk_pos: int, hdr_size: int, chunk_size: int) -> list[str]:
    if chunk_pos + 28 > len(axml) or hdr_size < 28:
        return []
    str_count, _style_count, flags, strings_start, _styles_start = struct.unpack_from("<IIIII", axml, chunk_pos + 8)
    is_utf8 = (flags & 0x100) != 0
    offsets_pos = chunk_pos + hdr_size
    data_base = chunk_pos + strings_start
    chunk_end = min(len(axml), chunk_pos + chunk_size)
    if offsets_pos + str_count * 4 > chunk_end or data_base > chunk_end:
        return []

    out: list[str] = []
    for i in range(str_count):
        rel_off = struct.unpack_from("<I", axml, offsets_pos + i * 4)[0]
        s_pos = data_base + rel_off
        if s_pos >= chunk_end:
            out.append("")
            continue
        if is_utf8:
            _char_len, s_pos = _read_utf8_len(axml, s_pos)
            byte_len, s_pos = _read_utf8_len(axml, s_pos)
            raw = axml[s_pos : min(chunk_end, s_pos + byte_len)]
            out.append(raw.decode("utf-8", errors="replace"))
        else:
            unit_len, s_pos = _read_utf16_len(axml, s_pos)
            byte_len = unit_len * 2
            raw = axml[s_pos : min(chunk_end, s_pos + byte_len)]
            out.append(raw.decode("utf-16le", errors="replace"))
    return out


def inspect_manifest_flags(axml: bytes) -> dict:
    """Parse binary AndroidManifest.xml (AXML) in pure Python for application testOnly/debuggable flags."""
    if len(axml) < 8:
        return {"parsed": False, "test_only": False, "debuggable": False}
    root_type, root_hdr_size, root_size = struct.unpack_from("<HHI", axml, 0)
    if root_type != RES_XML_TYPE or root_hdr_size < 8:
        return {"parsed": False, "test_only": False, "debuggable": False}

    strings: list[str] = []
    res_map: list[int] = []
    test_only = False
    debuggable = False
    limit = min(len(axml), root_size) if root_size >= root_hdr_size else len(axml)

    pos = root_hdr_size
    while pos + 8 <= limit:
        ctype, chdr_size, csize = struct.unpack_from("<HHI", axml, pos)
        if csize < 8 or chdr_size < 8 or pos + csize > limit:
            break
        if ctype == RES_STRING_POOL_TYPE:
            strings = _parse_string_pool(axml, pos, chdr_size, csize)
        elif ctype == RES_XML_RESOURCE_MAP_TYPE:
            map_start = pos + chdr_size
            count = (pos + csize - map_start) // 4
            if count > 0:
                res_map = list(struct.unpack_from(f"<{count}I", axml, map_start))
        elif ctype == RES_XML_START_ELEMENT_TYPE:
            body = pos + chdr_size
            if body + 20 <= pos + csize:
                _ns_idx, name_idx, attr_start, attr_size, attr_count = struct.unpack_from("<iiHHH", axml, body)
                elem_name = strings[name_idx] if 0 <= name_idx < len(strings) else ""
                if elem_name == "application" and attr_size >= 20:
                    attrs_base = body + attr_start
                    for i in range(attr_count):
                        aoff = attrs_base + i * attr_size
                        if aoff + 20 > pos + csize:
                            break
                        _a_ns, a_name, _a_raw, _a_sz, _a_res0, a_type, a_data = struct.unpack_from("<iiiHBBI", axml, aoff)
                        attr_res_id = res_map[a_name] if 0 <= a_name < len(res_map) else 0
                        attr_name = strings[a_name] if 0 <= a_name < len(strings) else ""

                        is_true = (
                            (a_type == TYPE_INT_BOOLEAN and a_data != 0)
                            or (a_type == TYPE_STRING and 0 <= a_data < len(strings) and strings[a_data].strip().lower() == "true")
                        )
                        if attr_res_id == ATTR_ID_TEST_ONLY or attr_name == "testOnly":
                            test_only = is_true
                        elif attr_res_id == ATTR_ID_DEBUGGABLE or attr_name == "debuggable":
                            debuggable = is_true
        pos += csize

    return {"parsed": True, "test_only": test_only, "debuggable": debuggable}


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
    abis: set[str] = set()
    x86_64_bytes = 0
    manifest_flags = {"parsed": False, "test_only": False, "debuggable": False}

    with open(artifact_path, "rb") as raw_fp, zipfile.ZipFile(raw_fp, "r") as zf:
        names = set(zf.namelist())
        if not is_aab and "AndroidManifest.xml" in names:
            with zf.open("AndroidManifest.xml", "r") as mf:
                axml_bytes = mf.read(4 * 1024 * 1024)
            manifest_flags = inspect_manifest_flags(axml_bytes)

        for info in zf.infolist():
            name = info.filename
            low = name.lower()
            if name.endswith(".dex"):
                dex_files.append(name)

            m_abi = _ABI_ENTRY_RE.match(name)
            if m_abi:
                abi = m_abi.group(1)
                abis.add(abi)
                if abi == "x86_64":
                    x86_64_bytes += info.file_size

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

    test_only = bool(manifest_flags.get("test_only", False))
    debuggable = bool(manifest_flags.get("debuggable", False))
    sorted_abis = sorted(abis)

    if test_only:
        findings.append({
            "id": "APK-05-TEST-ONLY",
            "severity": "MEDIUM",
            "entry": "AndroidManifest.xml",
            "title": "APK has android:testOnly=\"true\" — manual sideloading will fail on devices",
            "fix": "Remove android:testOnly=\"true\" or rebuild without AGP -Pandroid.injected.build.abi (use aib_run sideloadable=true or assembleRelease).",
        })

    if not is_aab and "arm64-v8a" in abis and "x86_64" in abis:
        bloat_mib = round(x86_64_bytes / (1024 * 1024), 2)
        findings.append({
            "id": "APK-06-EMULATOR-ABI-BLOAT",
            "severity": "INFO",
            "entry": "lib/x86_64/",
            "title": f"APK bundles unused x86_64 emulator native libraries alongside arm64-v8a ({bloat_mib} MiB bloat)",
            "fix": 'Add `ndk { abiFilters += listOf("arm64-v8a") }` inside android.defaultConfig in app/build.gradle.kts (or ship per-ABI splits / AAB).',
        })

    critical_or_high = [f for f in findings if f["severity"] in ("CRITICAL", "HIGH")]
    return {
        "ok": len(critical_or_high) == 0,
        "artifact": str(artifact_path),
        "format": "aab" if is_aab else "apk",
        "size_bytes": size_bytes,
        "size_mib": round(size_bytes / (1024 * 1024), 2),
        "dex_count": len(dex_files),
        "abis": sorted_abis,
        "test_only": test_only,
        "debuggable": debuggable,
        "sideloadable": not test_only,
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
        print(f"File: {res['artifact']} ({res['size_mib']} MiB | {res['dex_count']} DEX | {res['native_64bit_so_count']} 64-bit .so | ABIs={','.join(res['abis']) or 'none'})")
        print(f"16KB Page Alignment: {'OK' if res['all_16kb_aligned'] else 'FAILED'} | Sideloadable: {'YES' if res['sideloadable'] else 'NO (testOnly)'} | Debuggable: {res['debuggable']}")
        for f in res["findings"]:
            print(f"  [{f['severity']}] {f['id']} ({f['entry']}) - {f['title']}")
            print(f"      Fix: {f['fix']}")
    return 0 if res["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
