#!/system/bin/sh
# Universal AIBridge Boot Auto-Start Service (Qualcomm / MediaTek / Tensor / Exynos)
# Automatically pins to the highest prime CPU core on 4/6/8/9/10-core SoCs.
MODDIR=${0%/*}

while [ "$(getprop sys.boot_completed)" != "1" ]; do
    sleep 1
done
sleep 2

CPUS=$(nproc 2>/dev/null || echo 8)
PRIME_IDX=$((CPUS - 1))
PRIME_MASK=$(printf "%x" $((1 << PRIME_IDX)))
JAR="$MODDIR/aibridge_agent.jar"
[ ! -f "$JAR" ] && JAR="$MODDIR/aib_feeder.jar"

while true; do
    if [ -f "$JAR" ]; then
        CLASSPATH="$JAR" taskset "$PRIME_MASK" /system/bin/app_process / AibUniversalAgent 270 abstract:aibridge_agent /proc/aibridge_frame >/dev/null 2>&1
    fi
    sleep 2
done &
