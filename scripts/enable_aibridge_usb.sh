#!/usr/bin/env bash
set -euo pipefail
ADB="${ADB:-$(command -v adb || echo "$HOME/Android/Sdk/platform-tools/adb")}"

echo "=== Binding pure-kernel f_aibridge into active USB Composite Gadget (keeping ADB alive) ==="
"$ADB" shell 'su -c "
G=/config/usb_gadget/g1
UDC=\$(cat \$G/UDC)
[ -z \"\$UDC\" ] && UDC=\$(ls /sys/class/udc | head -n 1)

mkdir -p \$G/functions/aibridge.0
if [ ! -L \$G/configs/b.1/f9 ]; then
  echo \"\" > \$G/UDC
  ln -sf \$G/functions/aibridge.0 \$G/configs/b.1/f9
  echo \"\$UDC\" > \$G/UDC
fi

# Ensure isolated Kryo-280 big core CPU 7 is online for our dedicated kernel worker
echo 1 > /sys/devices/system/cpu/cpu7/online 2>/dev/null || true

ls -la \$G/configs/b.1/
dmesg | grep -i aibridge | tail -n 10
"'
