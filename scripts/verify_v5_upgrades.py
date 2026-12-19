#!/usr/bin/env python3
"""
verify_v5_upgrades.py - Live hardware verification for v5 upgrades on Xiaomi Mi 6:
  1. Auto-started boot frame feeder (/proc/aibridge_frame live without manual start)
  2. Multi-URB EP2 DMA Sink + Exact FS_STAT + 65536-byte boundary file push/pull
  3. USB Multiplexer Daemon (aibridge_muxd.py) serving 4 concurrent clients in parallel
  4. Binder Telemetry AIDL UTF-16 Interface Descriptor extraction
  5. Kernel 500Hz hrtimer Smooth Bezier Swipe & Dual-Finger Pinch + Async GESTURE_DONE Push
  6. CPU 7 4x4 Spatial Grid Template Capture, Matching & Zero-Polling Async REFLEX_HIT Push
"""
import hashlib
import os
import subprocess
import sys
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "host"))
from aibridge_client import (
    AIBridgeClient,
    AIB_TELEM_MASK_BINDER,
    AIB_REFLEX_MODE_GRID_TEMPLATE,
)


def main():
    cli = AIBridgeClient(use_mux=False)
    try:
        info = cli.sysinfo()
        print("  [1] v5 SysInfo:", info)
        assert info["features"] == "0x1ff", f"Expected features=0x1ff, got {info['features']}"

        # [2] Check auto-started boot frame feeder (zero manual launch after cold boot!)
        meta, raw = cli.frame_grab(0)
        print("  [2] Boot Auto-Started Frame Feeder:", meta)
        assert meta["changed"] and meta["byte_len"] == 259200 and len(raw) == 259200, \
            "Expected auto-started frame feeder to deliver 270x480 RGB565 frame!"

        # [3] Multi-URB 8x64KB DMA Sink + Exact 65536-byte (exact 64KB boundary!) FS_STAT/PULL
        mbps = cli.bulk_sink_bench(8)
        boundary_payload = os.urandom(65536)  # Exact 64KB multiple!
        tmp_src = os.path.join(ROOT, "out", "boundary_64k.bin")
        with open(tmp_src, "wb") as f:
            f.write(boundary_payload)
        remote_p = "/data/local/tmp/boundary_64k.bin"
        cli.fs_push(tmp_src, remote_p)
        st = cli.fs_stat(remote_p)
        pulled = cli.fs_pull(remote_p)
        sha_ok = hashlib.sha256(pulled).digest() == hashlib.sha256(boundary_payload).digest()
        print(f"  [3] FS_STAT={st} | Exact 65536B boundary pull len={len(pulled)} SHA256={sha_ok}")
        assert st["exists"] and st["size"] == 65536 and len(pulled) == 65536 and sha_ok

        # [4] Binder AIDL UTF-16 Interface Descriptor extraction
        cli.telem_subscribe(0, AIB_TELEM_MASK_BINDER)
        # Trigger UI touch so Binder transactions flow
        cli.touch(1, 540, 960)
        cli.touch(0, 540, 960)
        time.sleep(0.35)
        evs = cli.telem_poll()
        cli.telem_subscribe(0, 0)
        with_iface = [e for e in evs if e.get("iface")]
        print(f"  [4] Binder events={len(evs)}, decoded AIDL descriptors={len(with_iface)}")
        for e in with_iface[:6]:
            print(f"      {e['src_comm']}({e['src_pid']}) -> {e['dst_comm']}({e['dst_pid_or_sig']}) [{e['iface']}] code={e['code_or_tid']}")
        assert len(with_iface) > 0, "Expected decoded AIDL interface descriptors!"

        # [5] Kernel 500Hz hrtimer Bezier Swipe + Dual-Finger Pinch + Zero-Polling Async Push
        cli.gesture_swipe(540, 1400, 540, 600, duration_ms=120, cx=620, cy=1000)
        aev1 = cli.wait_async_event(timeout_ms=2000)
        print("  [5a] Async Push after Bezier Swipe:", aev1)
        assert aev1["event_type"] == "GESTURE_DONE"

        cli.gesture_pinch((440, 960), (240, 760), (640, 960), (840, 1160), duration_ms=120)
        aev2 = cli.wait_async_event(timeout_ms=2000)
        print("  [5b] Async Push after 2-Finger Pinch:", aev2)
        assert aev2["event_type"] == "GESTURE_DONE"

        # [6] CPU 7 4x4 Spatial Grid Template Capture + Matching + Async REFLEX_HIT Push
        tmpl = cli.reflex_capture_template(80, 160, 64, 64)
        print(f"  [6a] Captured 4x4 Spatial Grid Template: valid={tmpl['valid']} avg_rgb={tmpl['avg_rgb']} grid={tmpl['grid_hex'][:24]}...")
        assert tmpl["valid"]
        cli.reflex_arm(
            AIB_REFLEX_MODE_GRID_TEMPLATE,
            roi_x=80, roi_y=160, roi_w=64, roi_h=64,
            tol=12, tap_x=540, tap_y=960,
            one_shot=1, async_push=True, grid_tmpl=tmpl["grid_bytes"],
        )
        aev3 = cli.wait_async_event(timeout_ms=2000)
        rst = cli.reflex_status()
        print("  [6b] Async Push on 4x4 Grid Reflex Hit:", aev3)
        print("  [6c] Reflex Status:", rst)
        assert aev3["event_type"] == "REFLEX_HIT" and rst["triggered"]
    finally:
        cli.close()

    # [7] Multi-client concurrent USB sharing via aibridge_muxd.py!
    import socket as _sock
    if os.path.exists("/tmp/aibridge_mux.sock"):
        os.unlink("/tmp/aibridge_mux.sock")
    mux_proc = subprocess.Popen(
        [sys.executable, os.path.join(ROOT, "host", "aibridge_muxd.py")],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
    )
    try:
        for _ in range(40):
            try:
                ts = _sock.socket(_sock.AF_UNIX, _sock.SOCK_STREAM)
                ts.connect("/tmp/aibridge_mux.sock")
                ts.close()
                break
            except OSError:
                time.sleep(0.05)
        results = [None] * 4

        def worker(idx: int):
            c = AIBridgeClient(use_mux=True)
            try:
                si = c.sysinfo()
                st_i = c.fs_stat("/data/local/tmp/boundary_64k.bin")
                results[idx] = (si["worker_cpu"], st_i["size"])
            finally:
                c.close()

        threads = [threading.Thread(target=worker, args=(i,)) for i in range(4)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        print("  [7] 4 Concurrent Clients via aibridge_muxd:", results)
        assert all(r == (7, 65536) for r in results)
    finally:
        mux_proc.terminate()
        mux_proc.wait(timeout=3)

    print("\n========================================================================")
    print("  ALL v5 UPGRADES VERIFIED LIVE ON XIAOMI MI 6 HARDWARE !!")
    print("========================================================================")


if __name__ == "__main__":
    main()
