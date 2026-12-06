#!/usr/bin/env python3
"""
aibridge_sdk_example.py - Example AI Dev-Debug Loop using sagit-ai-kernel
Demonstrates how a host PC AI agent uses the 7 integrated kernel pillars
without touching ADB during the hot edit-test-debug cycle.
"""
import sys
import time
from aibridge_client import AIBridgeClient, AIB_TELEM_MASK_BINDER, AIB_TELEM_MASK_CRASH


def demo_status():
    cli = AIBridgeClient()
    try:
        info = cli.sysinfo()
        print("Kernel status:", info)
        cli.telem_subscribe(0, AIB_TELEM_MASK_BINDER | AIB_TELEM_MASK_CRASH)
        time.sleep(0.2)
        evs = cli.telem_poll()
        cli.telem_subscribe(0, 0)
        print(f"Live Binder/Crash events in 200ms: {len(evs)}")
        for e in evs[:5]:
            print(" ", e)
    finally:
        cli.close()


if __name__ == "__main__":
    demo_status()
