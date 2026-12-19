#!/usr/bin/env python3
"""
verify_superpowers.py - Live on-device verification of all sagit-ai-kernel superpowers
Runs out/target_probe on the Xiaomi Mi 6 and drives it purely over our custom kernel
USB interface (0xFF/0xA1/0x01) to prove:
  1. ptrace-less kernel memory read & variable mutation
  2. ptrace-less live read-only .text ARM64 code page hot-patch + I-cache coherency
  3. EL1 Time Freeze (2.0s real wall-clock freeze -> ~0ms perceived by target process)
  4. EL1 10x Time Dilation (0.6s real wall-clock -> ~6.0s perceived by target process)
"""
import re
import struct
import subprocess
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "host"))
from aibridge_client import AIBridgeClient

ADB = os.environ.get("ADB") or shutil.which("adb") or os.path.expanduser("~/Android/Sdk/platform-tools/adb")
PROBE_LOCAL = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "out/target_probe")
PROBE_REMOTE = "/data/local/tmp/target_probe"


def main():
    subprocess.run([ADB, "push", PROBE_LOCAL, PROBE_REMOTE], check=True, stdout=subprocess.DEVNULL)
    subprocess.run([ADB, "shell", "chmod", "+x", PROBE_REMOTE], check=True)

    proc = subprocess.Popen(
        [ADB, "shell", PROBE_REMOTE],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )

    lines = []
    ready = {}
    lock = threading.Lock()

    def reader():
        for line in proc.stdout:
            s = line.strip()
            if not s:
                continue
            with lock:
                lines.append((time.perf_counter(), s))
                if s.startswith("READY"):
                    m = re.search(r"pid=(\d+)\s+secret_addr=(0x[0-9a-f]+)\s+func_addr=(0x[0-9a-f]+)", s)
                    if m:
                        ready["pid"] = int(m.group(1))
                        ready["secret_addr"] = int(m.group(2), 16)
                        ready["func_addr"] = int(m.group(3), 16)

    th = threading.Thread(target=reader, daemon=True)
    th.start()

    for _ in range(50):
        with lock:
            if "pid" in ready:
                break
        time.sleep(0.05)
    assert "pid" in ready, "Probe failed to start"

    pid = ready["pid"]
    secret_addr = ready["secret_addr"]
    func_addr = ready["func_addr"]
    print(f"[PROBE] Running on Mi 6: pid={pid} secret_addr=0x{secret_addr:x} func_addr=0x{func_addr:x}")

    cli = AIBridgeClient()
    try:
        # 1. ptrace-less memory read & write
        t0 = time.perf_counter()
        raw = cli.mem_read(pid, secret_addr, 8)
        dt_rd = (time.perf_counter() - t0) * 1000.0
        val = struct.unpack("<Q", raw)[0]
        print(f"\n[TEST 1] ptrace-less Kernel Mem Read ({dt_rd:.3f} ms): 0x{val:016x} (expected 0x1122334455667788)")
        assert val == 0x1122334455667788

        new_val = 0xCAFEBABEDEADBEEF
        t0 = time.perf_counter()
        cli.mem_write(pid, secret_addr, struct.pack("<Q", new_val), exec_patch=False)
        dt_wr = (time.perf_counter() - t0) * 1000.0
        time.sleep(0.35)
        with lock:
            last = lines[-1][1]
        print(f"[TEST 1] ptrace-less Kernel Mem Write ({dt_wr:.3f} ms) -> Live output: {last}")
        assert "secret=0xcafebabedeadbeef" in last

        # 2. ptrace-less Live Read-Only .text Code Page Hot-Patch
        # ARM64 `mov w0, #999` = 0x52807ce0 (little-endian: e0 7c 80 52)
        orig_insn = cli.mem_read(pid, func_addr, 8)
        print(f"\n[TEST 2] Original .text @ 0x{func_addr:x}: {orig_insn.hex()}")
        patch_bytes = struct.pack("<I", 0x52807CE0)  # mov w0, #999
        t0 = time.perf_counter()
        cli.mem_write(pid, func_addr, patch_bytes, exec_patch=True)
        dt_patch = (time.perf_counter() - t0) * 1000.0
        time.sleep(0.35)
        with lock:
            last = lines[-1][1]
        print(f"[TEST 2] Live .text ARM64 Hot-Patch ({dt_patch:.3f} ms) -> Live output: {last}")
        assert "magic=999" in last

        # 3. EL1 Time Freeze (2.0s real wall time -> ~0ms perceived by target!)
        with lock:
            before_line = lines[-1][1]
        m_before = re.search(r"dt_ms=(\d+)", before_line)
        dt_before = int(m_before.group(1))
        print(f"\n[TEST 3] EL1 Time Freeze: Freezing pid={pid} at dt_ms={dt_before} for 2.0 real seconds...")
        t_frz = time.perf_counter()
        cli.time_freeze(pid)
        with lock:
            cnt_frozen = len(lines)
        time.sleep(2.0)
        with lock:
            cnt_after_2s = len(lines)
        cli.time_resume(pid)
        real_freeze_ms = (time.perf_counter() - t_frz) * 1000.0
        time.sleep(0.35)
        with lock:
            after_line = lines[-1][1]
        dt_after = int(re.search(r"dt_ms=(\d+)", after_line).group(1))
        perceived_delta = dt_after - dt_before
        print(
            f"[TEST 3] Real wall elapsed={real_freeze_ms:.0f} ms (ticks during freeze={cnt_after_2s - cnt_frozen}) | "
            f"Process perceived dt_ms: {dt_before} -> {dt_after} (delta={perceived_delta} ms, expected << 2000 ms!)"
        )
        assert (cnt_after_2s - cnt_frozen) <= 1, "Process kept running while frozen!"
        assert perceived_delta < 900, f"Time did not freeze! perceived_delta={perceived_delta}"

        # 4. EL1 10x Time Dilation
        with lock:
            s_before_line = lines[-1][1]
        s_before = int(re.search(r"dt_ms=(\d+)", s_before_line).group(1))
        print(f"\n[TEST 4] EL1 10x Time Dilation: Setting 10.0x speed for pid={pid}...")
        cli.time_scale(pid, 10.0)
        time.sleep(0.6)
        with lock:
            s_after_line = lines[-1][1]
        s_after = int(re.search(r"dt_ms=(\d+)", s_after_line).group(1))
        cli.time_reset(pid)
        print(
            f"[TEST 4] Real wall elapsed=600 ms | Process perceived dt_ms: {s_before} -> {s_after} "
            f"(delta={s_after - s_before} ms, ~{(s_after - s_before)/600.0:.1f}x speed!)"
        )
        assert (s_after - s_before) > 3000, "10x time dilation did not accelerate!"
        print("\n=== ALL 4 RADICAL KERNEL SUPERPOWERS VERIFIED LIVE ON XIAOMI MI 6! ===")
    finally:
        try:
            cli.time_reset(pid)
        except Exception:
            pass
        cli.close()
        proc.terminate()
        try:
            proc.wait(timeout=2)
        except Exception:
            proc.kill()


if __name__ == "__main__":
    main()
