#!/system/bin/sh
# Boot auto-start service for AibFrameFeeder on isolated CPU 7
MODDIR=${0%/*}

while [ "$(getprop sys.boot_completed)" != "1" ]; do
    sleep 1
done
sleep 2

while true; do
    if [ -e /proc/aibridge_frame ]; then
        CLASSPATH="$MODDIR/aib_feeder.jar" taskset 80 /system/bin/app_process / AibFrameFeeder 270 480 /proc/aibridge_frame >/dev/null 2>&1
    fi
    sleep 2
done &
