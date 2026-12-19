#!/usr/bin/env python3
"""
patch_any_kernel.py - Universal AIBridge Kernel Patcher for Android Linux 4.4 -> 6.6+
Works across Qualcomm Snapdragon, MediaTek Dimensity, Google Tensor, and Samsung Exynos
kernel source trees (both legacy non-GKI 4.4-5.4 and modern GKI 5.10-6.6+).

Usage:
  python3 scripts/patch_any_kernel.py /path/to/android_kernel --dry-run --json
  python3 scripts/patch_any_kernel.py /path/to/android_kernel --apply --yes --json
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC_POOL = ROOT / "kernel_patches" / "new_files"


def parse_kernel_version(kdir: Path) -> tuple[int, int, int]:
    mf = (kdir / "Makefile").read_text(errors="ignore")[:2048]
    mv = re.search(r"(?m)^VERSION\s*=\s*(\d+)", mf)
    mp = re.search(r"(?m)^PATCHLEVEL\s*=\s*(\d+)", mf)
    ms = re.search(r"(?m)^SUBLEVEL\s*=\s*(\d+)", mf)
    if not mv or not mp:
        raise ValueError(f"Could not parse VERSION/PATCHLEVEL from {kdir / 'Makefile'}")
    return int(mv.group(1)), int(mp.group(1)), (int(ms.group(1)) if ms else 0)


def insert_once(path: Path, anchor: str, addition: str, mode: str = "after", apply: bool = False) -> str:
    """Insert `addition` before or after the exact `anchor` string (use insert_line_once for Makefile lines)."""
    if not path.is_file():
        return "missing"
    txt = path.read_text(errors="ignore")
    first_sig = next((ln.strip() for ln in addition.splitlines() if ln.strip()), "")
    if "aibridge" in txt and first_sig and first_sig in txt:
        return "already_patched"
    if anchor not in txt:
        return "anchor_not_found"
    if mode == "after":
        new_txt = txt.replace(anchor, anchor + "\n" + addition, 1)
    else:
        new_txt = txt.replace(anchor, addition + "\n" + anchor, 1)
    if apply:
        path.write_text(new_txt)
        return "patched"
    return "ready"


def insert_line_once(path: Path, line_prefix_or_substring: str, addition: str, mode: str = "after", apply: bool = False) -> str:
    """Insert `addition` on a NEW line immediately before/after the FIRST full line matching `line_prefix_or_substring`."""
    if not path.is_file():
        return "missing"
    txt = path.read_text(errors="ignore")
    first_sig = next((ln.strip() for ln in addition.splitlines() if ln.strip()), "")
    if "aibridge" in txt and first_sig and first_sig in txt:
        return "already_patched"
    lines = txt.splitlines(keepends=True)
    for i, ln in enumerate(lines):
        if line_prefix_or_substring in ln:
            block = addition if addition.endswith("\n") else addition + "\n"
            if mode == "after":
                if not ln.endswith("\n"):
                    lines[i] = ln + "\n"
                lines.insert(i + 1, block)
            else:
                lines.insert(i, block)
            if apply:
                path.write_text("".join(lines))
                return "patched"
            return "ready"
    return "anchor_not_found"


def main() -> int:
    ap = argparse.ArgumentParser(description="Universal AIBridge kernel tree patcher (Linux 4.4 - 6.6+)")
    ap.add_argument("kernel_dir", help="Path to target Android kernel source tree")
    ap.add_argument("--apply", action="store_true", help="Apply files and hooks in-place")
    ap.add_argument("--dry-run", action="store_true", help="Inspect compatibility without modifying files")
    ap.add_argument("--json", action="store_true", help="Output structured JSON report")
    ap.add_argument("-y", "--yes", "--non-interactive", action="store_true", help="Non-interactive mode")
    args = ap.parse_args()

    kdir = Path(args.kernel_dir).expanduser().resolve()
    if not (kdir / "Makefile").is_file():
        print(json.dumps({"ok": False, "error": f"Not a Linux kernel tree: {kdir}"}) if args.json else f"Not a Linux kernel tree: {kdir}", file=sys.stderr)
        return 1

    ver = parse_kernel_version(kdir)
    do_apply = bool(args.apply and not args.dry_run)

    # 1. Copy standalone portable C/H modules into kernel tree
    copies = [
        ("aibridge.h", "include/uapi/linux/aibridge.h"),
        ("aibridge_compat.h", "include/linux/aibridge_compat.h"),
        ("aibridge_time.h", "include/linux/aibridge_time.h"),
        ("aibridge_telem.h", "include/linux/aibridge_telem.h"),
        ("aibridge_frame.h", "include/linux/aibridge_frame.h"),
        ("f_aibridge.c", "drivers/usb/gadget/function/f_aibridge.c"),
        ("aibridge_snap.c", "drivers/usb/gadget/function/aibridge_snap.c"),
        ("aibridge_time.c", "kernel/time/aibridge_time.c"),
        ("aibridge_telem.c", "kernel/time/aibridge_telem.c"),
        ("aibridge_frame.c", "kernel/time/aibridge_frame.c"),
    ]
    copied = []
    for src_name, rel_dst in copies:
        src_p = SRC_POOL / src_name
        dst_p = kdir / rel_dst
        if not src_p.is_file():
            copied.append({"file": rel_dst, "status": "source_missing"})
            continue
        if do_apply:
            dst_p.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src_p, dst_p)
            copied.append({"file": rel_dst, "status": "copied"})
        else:
            copied.append({"file": rel_dst, "status": "ready"})

    hooks = {}

    # 2. Kbuild / Kconfig registration (always insert on full-line boundaries, never split a Makefile line!)
    hooks["usb_kconfig"] = insert_line_once(
        kdir / "drivers/usb/gadget/Kconfig",
        "config USB_CONFIGFS_F_FS",
        "config USB_F_AIBRIDGE\n\tbool\n\nconfig USB_CONFIGFS_F_AIBRIDGE\n\tbool \"AIBridge Direct Kernel USB Bridge\"\n\tdepends on USB_CONFIGFS\n\tselect USB_F_AIBRIDGE\n\tdefault n\n",
        mode="before", apply=do_apply,
    )
    hooks["usb_makefile"] = insert_line_once(
        kdir / "drivers/usb/gadget/function/Makefile",
        "obj-$(CONFIG_USB_F_FS)",
        "usb_f_aibridge-y\t\t:= f_aibridge.o aibridge_snap.o\nobj-$(CONFIG_USB_F_AIBRIDGE)\t+= usb_f_aibridge.o",
        mode="after", apply=do_apply,
    )
    hooks["time_makefile"] = insert_line_once(
        kdir / "kernel/time/Makefile",
        "obj-y +=",
        "obj-$(CONFIG_USB_F_AIBRIDGE) += aibridge_time.o aibridge_telem.o aibridge_frame.o",
        mode="after", apply=do_apply,
    )

    # 3. Universal Display Commit Tracker: Modern DRM/KMS (5.4-6.6+ GKI) OR Legacy Qualcomm MDSS (4.4-4.9)
    drm_path = kdir / "drivers/gpu/drm/drm_atomic_helper.c"
    mdss_path = kdir / "drivers/video/fbdev/msm/mdss_mdp_overlay.c"
    if drm_path.is_file() and ver >= (5, 4, 0):
        hooks["display_tracker"] = {
            "backend": "drm_atomic_helper (Universal GKI: Snapdragon/Dimensity/Tensor/Exynos)",
            "include": insert_line_once(drm_path, "#include <drm/drm_atomic_helper.h>", "#include <linux/aibridge_frame.h>", "after", do_apply),
            "hook": insert_once(drm_path, "drm_atomic_helper_commit_hw_done(struct drm_atomic_state *old_state)\n{", "\taibridge_mdss_on_commit();", "after", do_apply),
        }
    elif mdss_path.is_file():
        hooks["display_tracker"] = {
            "backend": "mdss_mdp_overlay (Legacy Qualcomm 4.4/4.9)",
            "include": insert_line_once(mdss_path, "#include \"mdss_mdp.h\"", "#include <linux/aibridge_frame.h>", "after", do_apply),
            "hook": "manual_hook_required",
            "note": "Call aibridge_mdss_on_commit() at the end of mdss_mdp_display_commit() (see kernel_patches/sagit_ai_kernel_final.patch).",
        }
    else:
        hooks["display_tracker"] = {"backend": "none_detected", "status": "optional_skipped"}

    # 4. Optional deep-kernel hooks (require exact per-kernel-version review; reported honestly instead of silently stubbed)
    manual_hooks: list[str] = []
    mem_c = kdir / "mm/memory.c"
    if not mem_c.is_file():
        hooks["mm_cow_snapshot"] = "missing"
    elif "aibridge_snap_on_wp" in mem_c.read_text(errors="ignore"):
        hooks["mm_cow_snapshot"] = "already_patched"
    else:
        hooks["mm_cow_snapshot"] = "manual_hook_required"
        manual_hooks.append("mm/memory.c: call aibridge_snap_on_wp(mm, vma, address, old_page) inside do_wp_page() before CoW mutation.")

    binder_c = kdir / "drivers/android/binder.c"
    if not binder_c.is_file():
        hooks["binder_radar"] = "missing"
    elif "aibridge_telem_record_binder" in binder_c.read_text(errors="ignore"):
        hooks["binder_radar"] = "already_patched"
    else:
        hooks["binder_radar"] = "manual_hook_required"
        manual_hooks.append("drivers/android/binder.c: call aibridge_telem_record_binder() inside binder_transaction().")

    sig_c = kdir / "kernel/signal.c"
    if not sig_c.is_file():
        hooks["crash_radar"] = "missing"
    elif "aibridge_telem_record_crash" in sig_c.read_text(errors="ignore"):
        hooks["crash_radar"] = "already_patched"
    else:
        hooks["crash_radar"] = "manual_hook_required"
        manual_hooks.append("kernel/signal.c: call aibridge_telem_record_crash() on fatal signals.")

    hooks["time_dilation"] = "manual_hook_required"
    manual_hooks.append("kernel/time & vdso: wire aibridge_time hooks (see kernel_patches/sagit_ai_kernel_final.patch) to enable time freeze/scale.")

    good_copy = {"copied", "ready"}
    good_hook = {"patched", "ready", "already_patched"}
    required_ok = (
        all(item["status"] in good_copy for item in copied)
        and hooks["usb_kconfig"] in good_hook
        and hooks["usb_makefile"] in good_hook
        and hooks["time_makefile"] in good_hook
    )

    report = {
        "ok": required_ok,
        "kernel_dir": str(kdir),
        "kernel_version": f"{ver[0]}.{ver[1]}.{ver[2]}",
        "gki_era": ver >= (5, 10, 0),
        "mode": "applied" if do_apply else "dry_run",
        "modules": copied,
        "hooks": hooks,
        "manual_hooks_required": manual_hooks,
        "next_steps": [
            "Enable CONFIG_USB_CONFIGFS_F_AIBRIDGE=y in your device defconfig (Note: custom kernel builds are not GKI KMI-compliant).",
            "Optional: apply the listed manual_hooks_required using kernel_patches/sagit_ai_kernel_final.patch as a reference.",
            "Optional: set CONFIG_AIBRIDGE_SELINUX_BYPASS=y only if you also define `aib_selinux_bypass_task` in security/selinux.",
            "Build Image.gz / Image.gz-dtb and test safely via `fastboot boot` first.",
        ],
    }
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(f"AIBridge Universal Kernel Patcher | Target: {kdir} (Linux {report['kernel_version']}, GKI={report['gki_era']})")
        print("Mode:", report["mode"], "| OK:", required_ok)
        print("Hooks:", json.dumps(hooks, indent=2))
    return 0 if required_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
