#!/usr/bin/env bash
set -euo pipefail

ADB="${ADB:-$(command -v adb || echo "$HOME/Android/Sdk/platform-tools/adb")}"

echo "=== [1] Checking ADB device connection ==="
"$ADB" devices -l

STATE=$("$ADB" get-state 2>/dev/null || true)
if [ "$STATE" != "device" ]; then
  echo "[!] 未检测到在线的小米6，请用 USB 线连上电脑并打开 USB 调试（或确认无线调试已 connect）后重跑本脚本。"
  exit 1
fi

echo ""
echo "=== [2] Device & Kernel Baseline ==="
"$ADB" shell '
echo "Model:       $(getprop ro.product.model) ($(getprop ro.product.device))"
echo "Android:     $(getprop ro.build.version.release) (SDK $(getprop ro.build.version.sdk))"
echo "Build:       $(getprop ro.build.display.id)"
echo "Kernel:      $(uname -a)"
echo "Cmdline:     $(su -c "cat /proc/cmdline" 2>/dev/null)"
echo "SELinux:     $(getenforce)"
echo "Root check:  $(su -c id 2>/dev/null || echo NO_SU)"
'

echo ""
echo "=== [3] Hardware Interfaces (CPU / USB DWC3 / ConfigFS / Display / Input) ==="
"$ADB" shell 'su -c "
echo \"-- CPUs --\"
cat /sys/devices/system/cpu/present
for c in /sys/devices/system/cpu/cpu[0-7]/cpufreq/cpuinfo_max_freq; do
  [ -f \"\$c\" ] && echo \"\$c: \$(cat \$c)\"
done
echo \"-- UDC & USB Gadget --\"
ls -la /sys/class/udc/ 2>/dev/null || true
ls -la /config/usb_gadget/g1/functions/ 2>/dev/null || ls -la /sys/kernel/config/usb_gadget/g1/functions/ 2>/dev/null || true
echo \"-- USB Speed --\"
cat /sys/class/udc/*/current_speed 2>/dev/null || true
echo \"-- Display / Framebuffer / DRM --\"
ls -la /dev/graphics/ /dev/dri/ /sys/class/graphics/fb0/ 2>/dev/null || true
echo \"-- Input Devices --\"
grep -E \"Name=|Handlers=\" /proc/bus/input/devices | head -n 20
echo \"-- Kernel Config (/proc/config.gz) --\"
ls -la /proc/config.gz 2>/dev/null || echo \"No /proc/config.gz\"
echo \"-- Kernel Module Support --\"
zcat /proc/config.gz 2>/dev/null | grep -E \"CONFIG_MODULES=|CONFIG_USB_CONFIGFS=|CONFIG_USB_FUNCTIONFS=|CONFIG_OVERLAY_FS=|CONFIG_FUSE_FS=|CONFIG_CGROUP_FREEZER=|CONFIG_KPROBES=|CONFIG_BPF|CONFIG_KSU|CONFIG_LOCALVERSION\" || true
"'

echo ""
echo "=== [4] Pulling /proc/config.gz & current boot partition info ==="
DUMP_DIR="${ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}/device_dump"
mkdir -p "$DUMP_DIR"
"$ADB" shell 'su -c "ls -la /dev/block/bootdevice/by-name/boot* /dev/block/by-name/boot* 2>/dev/null; getprop ro.boot.slot_suffix"' || true
"$ADB" shell 'su -c "cat /proc/config.gz"' > "$DUMP_DIR/config.gz" 2>/dev/null && \
  gzip -dc "$DUMP_DIR/config.gz" > "$DUMP_DIR/kernel.config" 2>/dev/null && \
  echo "Saved $DUMP_DIR/kernel.config ($(wc -l < "$DUMP_DIR/kernel.config") lines)" || \
  echo "[i] /proc/config.gz not exposed; will inspect boot image instead."

echo ""
echo "=== [5] Baseline ADB Latency Benchmark (before our kernel) ==="
python3 - <<'PY'
import os, shutil, subprocess, time

adb = os.environ.get("ADB") or shutil.which("adb") or os.path.expanduser("~/Android/Sdk/platform-tools/adb")

def bench(label, cmd, n=5):
    times = []
    for _ in range(n):
        t0 = time.perf_counter()
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        times.append((time.perf_counter() - t0) * 1000)
    avg = sum(times) / len(times)
    print(f"  {label:28s}: avg={avg:7.1f} ms  min={min(times):6.1f} ms  max={max(times):6.1f} ms")

bench("adb shell true", [adb, "shell", "true"], 10)
bench("adb shell input tap", [adb, "shell", "input", "tap", "10", "10"], 5)
bench("adb exec-out screencap", [adb, "exec-out", "screencap"], 3)
PY
