#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ADB="${ADB:-$(command -v adb || echo "$HOME/Android/Sdk/platform-tools/adb")}"
FASTBOOT="${FASTBOOT:-$(command -v fastboot || echo "$HOME/Android/Sdk/platform-tools/fastboot")}"
BOOT_IMG="$ROOT/out/boot_ai.img"
CLIENT="$ROOT/host/aibridge_client.py"

if [ ! -f "$BOOT_IMG" ]; then
  echo "[!] Missing $BOOT_IMG"
  exit 1
fi

echo "=== [1] Rebooting Mi 6 into bootloader (RAM-only boot test, flash untouched) ==="
"$ADB" reboot bootloader || true

echo "=== [2] Waiting for fastboot device ==="
for i in $(seq 1 30); do
  if "$FASTBOOT" devices | grep -q "fastboot"; then
    "$FASTBOOT" devices
    break
  fi
  sleep 1
done

echo "=== [3] fastboot boot $BOOT_IMG (RAM only, 0 flash writes) ==="
"$FASTBOOT" boot "$BOOT_IMG"

echo "=== [4] Waiting for Android + AIBridge kernel to boot ==="
for i in $(seq 1 60); do
  if "$ADB" get-state 2>/dev/null | grep -q "device"; then
    break
  fi
  sleep 1
done

sleep 3
echo "=== [5] Verifying live kernel & isolated CPU 7 ==="
"$ADB" shell 'uname -a; cat /sys/devices/system/cpu/isolated; ls -la /dev/input/'

echo ""
echo "=== [6] Running Pure-Kernel AIBridge Benchmark (vs ADB baseline 28.5ms / 65.8ms) ==="
python3 "$CLIENT" bench
