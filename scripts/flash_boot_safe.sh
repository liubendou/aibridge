#!/usr/bin/env bash
set -euo pipefail

ROOT="/home/lbd/.gemini/antigravity/scratch/sagit-ai-kernel"
ORIG_BOOT="$ROOT/device_dump/boot_orig.img"
ORIG_SHA256="4f21ac8e5f1e9b75a33d8d3d4c36d1ce61533788f2a2134aacb64cc23df6bbc8"
DEFAULT_IMG="$ROOT/out/boot_ai_final.img"
BOOT_DEV="/dev/block/sde40"

usage() {
  cat <<EOF
Usage: $(basename "$0") [--ram-boot | --flash | --restore-orig] [boot_img_path]

Modes:
  --ram-boot      (Default) Zero-flash RAM boot via scripts/fastboot_ram_boot.py
  --flash         Verify stock backup + flash custom boot.img to $BOOT_DEV with readback SHA-256 check
  --restore-orig  Restore untouched stock 4.4.302-LK+ boot_orig.img back to $BOOT_DEV with readback check
EOF
}

check_magic() {
  local img="$1"
  local magic
  magic=$(head -c 8 "$img" | tr -d '\0')
  if [ "$magic" != "ANDROID!" ]; then
    echo "[ERROR] Invalid Android boot image magic in $img (got '$magic')" >&2
    exit 1
  fi
}

verify_orig_backup() {
  if [ ! -f "$ORIG_BOOT" ]; then
    echo "[ERROR] Missing stock backup: $ORIG_BOOT" >&2
    exit 1
  fi
  local cur_sha
  cur_sha=$(sha256sum "$ORIG_BOOT" | awk '{print $1}')
  if [ "$cur_sha" != "$ORIG_SHA256" ]; then
    echo "[ERROR] Stock backup SHA-256 mismatch! Expected $ORIG_SHA256, got $cur_sha" >&2
    exit 1
  fi
  echo "[OK] Untouched stock boot backup verified: $ORIG_BOOT (SHA-256 ok)"
}

flash_via_root_dd() {
  local img="$1"
  local sz expected_sha actual_sha
  sz=$(stat -c%s "$img")
  if [ "$sz" -gt 67108864 ]; then
    echo "[ERROR] Image $img ($sz bytes) exceeds 64 MiB partition $BOOT_DEV" >&2
    exit 1
  fi
  expected_sha=$(sha256sum "$img" | awk '{print $1}')
  echo "=== [1] Checking ADB + Root access ==="
  adb shell "su -c 'id'" | grep -q "uid=0" || { echo "[ERROR] Root su not available via ADB!" >&2; exit 1; }
  echo "=== [2] Pushing $(basename "$img") ($sz bytes) to /data/local/tmp/flash_target.img ==="
  adb push "$img" /data/local/tmp/flash_target.img
  echo "=== [3] Writing to $BOOT_DEV (conv=fsync) ==="
  adb shell "su -c 'dd if=/data/local/tmp/flash_target.img of=$BOOT_DEV bs=4096 conv=fsync && sync'"
  echo "=== [4] Readback SHA-256 verification on $BOOT_DEV ($sz bytes) ==="
  actual_sha=$(adb shell "su -c 'head -c $sz $BOOT_DEV | sha256sum'" | awk '{print $1}' | tr -d '\r')
  adb shell "rm -f /data/local/tmp/flash_target.img" || true
  if [ "$actual_sha" != "$expected_sha" ]; then
    echo "[CRITICAL] Readback SHA-256 MISMATCH! expected=$expected_sha actual=$actual_sha" >&2
    exit 1
  fi
  echo "[OK] $BOOT_DEV verified byte-for-byte! SHA-256=$actual_sha"
}

MODE="${1:---ram-boot}"
IMG="${2:-$DEFAULT_IMG}"

case "$MODE" in
  --ram-boot)
    check_magic "$IMG"
    echo "=== Hands-free reboot to fastboot & RAM-boot $(basename "$IMG") (0 flash writes) ==="
    if adb get-state >/dev/null 2>&1; then
      adb reboot bootloader
      sleep 4
    fi
    python3 "$ROOT/scripts/fastboot_ram_boot.py" "$IMG"
    ;;
  --flash)
    verify_orig_backup
    check_magic "$IMG"
    flash_via_root_dd "$IMG"
    echo "[DONE] Custom kernel persisted to $BOOT_DEV. Rebooting to verify..."
    adb reboot
    ;;
  --restore-orig)
    verify_orig_backup
    check_magic "$ORIG_BOOT"
    if adb get-state >/dev/null 2>&1; then
      flash_via_root_dd "$ORIG_BOOT"
      adb reboot
    else
      echo "[INFO] ADB not online; attempting fastboot flash boot..."
      fastboot flash boot "$ORIG_BOOT"
      fastboot reboot
    fi
    echo "[DONE] Original stock 4.4.302-LK+ boot restored."
    ;;
  -h|--help)
    usage
    ;;
  *)
    echo "[ERROR] Unknown mode: $MODE" >&2
    usage
    exit 1
    ;;
esac
