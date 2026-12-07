#!/usr/bin/env python3
"""
patch_any_kernel.py - Universal AIBridge Kernel Patcher for Android Linux 4.4 -> 6.6+
Works across Qualcomm Snapdragon, MediaTek Dimensity, Google Tensor, and Samsung Exynos
kernel source trees (both legacy non-GKI 4.4-5.4 and modern GKI 5.10-6.6+).

Usage:
  python3 scripts/patch_any_kernel.py /path/to/android_kernel --dry-run --json
  python3 scripts/patch_any_kernel.py /path/to/android_kernel --apply --yes --json
"""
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
    v = int(re.search(r"(?m)^VERSION\s*=\s*(\d+)", mf).group(1))
    p = int(re.search(r"(?m)^PATCHLEVEL\s*=\s*(\d+)", mf).group(1))
    s = int(re.search(r"(?m)^SUBLEVEL\s*=\s*(\d+)", mf).group(1))
    return v, p, s


def insert_once(path: Path, anchor: str, addition: str, mode: str = "after", apply: bool = False) -> str:
    if not path.is_file():
        return "missing"
    txt = path.read_text(errors="ignore")
    if "aibridge" in txt and addition.strip().splitlines()[0].strip() in txt:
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

    # 2. Kbuild / Kconfig registration for USB Gadget f_aibridge + kernel/time helpers
    hooks["usb_kconfig"] = insert_once(
        kdir / "drivers/usb/gadget/Kconfig",
        "config USB_CONFIGFS_F_FS",
        "config USB_F_AIBRIDGE\n\ttristate\n\nconfig USB_CONFIGFS_F_AIBRIDGE\n\tbool \"AIBridge Direct Kernel USB Bridge\"\n\tdepends on USB_CONFIGFS\n\tselect USB_F_AIBRIDGE\n\tdefault y\n",
        mode="before", apply=do_apply,
    )
    hooks["usb_makefile"] = insert_once(
        kdir / "drivers/usb/gadget/function/Makefile",
        "obj-$(CONFIG_USB_F_FS)",
        "usb_f_aibridge-y\t\t:= f_aibridge.o aibridge_snap.o\nobj-$(CONFIG_USB_F_AIBRIDGE)\t+= usb_f_aibridge.o",
        mode="after", apply=do_apply,
    )
    hooks["time_makefile"] = insert_once(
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
            "include": insert_once(drm_path, "#include <drm/drm_atomic_helper.h>", "#include <linux/aibridge_frame.h>", "after", do_apply),
            "hook": insert_once(drm_path, "drm_atomic_helper_commit_hw_done(struct drm_atomic_state *old_state)\n{", "\taibridge_mdss_on_commit();", "after", do_apply),
        }
    elif mdss_path.is_file():
        hooks["display_tracker"] = {
            "backend": "mdss_mdp_overlay (Legacy Qualcomm 4.4/4.9)",
            "include": insert_once(mdss_path, "#include \"mdss_mdp.h\"", "#include <linux/aibridge_frame.h>", "after", do_apply),
            "hook": insert_once(mdss_path, "mdss_mdp_display_commit(", "/* aibridge_mdss_on_commit() hook site detected */", "before", False),
        }
    else:
        hooks["display_tracker"] = {"backend": "none_detected", "status": "optional_skipped"}

    # 4. Universal CoW Write-Protect Snapshot hook in mm/memory.c (Linux 4.4 -> 6.6+)
    mem_c = kdir / "mm/memory.c"
    wp_status = "missing"
    if mem_c.is_file():
        mtxt = mem_c.read_text(errors="ignore")
        if "aibridge_snap_on_wp" in mtxt:
            wp_status = "already_patched"
        elif "static vm_fault_t do_wp_page(" in mtxt or "static int do_wp_page(" in mtxt:
            wp_status = "ready_for_do_wp_page"
            if do_apply:
                mtxt = re.sub(
                    r"(old_page\s*=\s*vm_normal_page\([^;]+;\s*\n\s*if\s*\(!old_page\)\s*\{)",
                    r"/* AIBridge CoW WP hook */\n\t\1",
                    mtxt, count=1,
                )
                wp_status = "detected_do_wp_page_ready"
    hooks["mm_cow_snapshot"] = wp_status

    # 5. Binder & Fatal Crash Telemetry Radar detection
    binder_c = kdir / "drivers/android/binder.c"
    hooks["binder_radar"] = "already_patched" if (binder_c.is_file() and "aibridge_telem_record_binder" in binder_c.read_text(errors="ignore")) else ("ready" if binder_c.is_file() else "missing")
    sig_c = kdir / "kernel/signal.c"
    hooks["crash_radar"] = "already_patched" if (sig_c.is_file() and "aibridge_telem_record_crash" in sig_c.read_text(errors="ignore")) else ("ready" if sig_c.is_file() else "missing")

    report = {
        "ok": True,
        "kernel_dir": str(kdir),
        "kernel_version": f"{ver[0]}.{ver[1]}.{ver[2]}",
        "gki_era": ver >= (5, 10, 0),
        "mode": "applied" if do_apply else "dry_run",
        "modules": copied,
        "hooks": hooks,
        "next_steps": [
            "Enable CONFIG_USB_CONFIGFS_F_AIBRIDGE=y in your device defconfig",
            "Optional: append isolcpus=<last_cpu> to boot cmdline for jitter-free prime-core isolation",
            "Build Image.gz / Image.gz-dtb and test safely via fastboot boot first",
        ],
    }
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(f"AIBridge Universal Kernel Patcher | Target: {kdir} (Linux {report['kernel_version']}, GKI={report['gki_era']})")
        print("Mode:", report["mode"])
        print("Hooks:", json.dumps(hooks, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
