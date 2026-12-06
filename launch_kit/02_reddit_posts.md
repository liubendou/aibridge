# Reddit 垂直板块防删实测帖（零软文味 + 硬跑分 + 坦诚局限）

## 适配板块
- 首选：`r/ClaudeAI`、`r/AI_Agents`、`r/LocalLLaMA`、`r/cursor`

## 标题（直接复制）
`I got tired of 625ms ADB screenshots slowing down Claude Code on Android, so I moved the MCP bridge into the Linux kernel — 0.14ms RTT & 0.43ms CoW process rollback (benchmarks + code)`

## 正文（直接复制）
```markdown
Whenever I used Claude Code or Cursor to build and test Android apps on a physical phone, the bottleneck wasn't even the LLM anymore—it was `adbd`. Every `adb exec-out screencap` cost ~625ms + ~1,200 vision tokens even when the screen was static, every `adb shell input tap` forked a shell (~66ms), and if the agent tapped the wrong button and corrupted app state, it wasted 10+ seconds force-stopping and re-navigating from scratch.

Since I had an unlocked Xiaomi Mi 6 (`sagit`, Snapdragon 835, LineageOS 22.2 / Android 15) sitting on my desk, I wanted to see what happens if you bypass userspace `adbd` completely and build an AI-native USB gadget + state engine directly inside the Android Linux kernel, then expose it as a 21-tool stdio MCP server.

### How it works (no daemon required for core ops)
- **EL1 USB Gadget (`f_aibridge.c`)**: Auto-attaches a vendor USB interface (`0xFF/0xA1/0x01`, EP1 CTRL + 8x64KB EP2 DMA) alongside MTP/ADB, with heavy work pinned to physically isolated big core `CPU 7` (`isolcpus=7`).
- **PTE Write-Protect CoW Rollback (`aibridge_snap.c`)**: Hooks `do_wp_page()` in `mm/memory.c` to write-protect private VMAs with zero upfront page copies, backing up only mutated pages so an agent can roll back a process in <1ms.
- **Per-App Time Control + Binder AIDL Radar**: Scales/freezes monotonic clocks in `vdso.c` + `posix-timers.c`, and extracts UTF-16 AIDL interface tokens (`android.gui.ISurfaceComposer`, etc.) straight from `binder.c`.
- **8ms Frame Grab + CPU 7 Local Reflex**: Uses Android 15 `VirtualDisplayConfig` hardware UBWC decode + `4x4` spatial grid matching in kernel with unsolicited `EP1 IN` push events (`0` polling).

### Live Hardware Benchmarks (Xiaomi Mi 6, USB 2.0 High-Speed)

| Workload | Standard `adb` | `mobile-mcp` (ADB layer) | `sagit-ai-kernel` |
| :--- | :---: | :---: | :---: |
| Control Ping RTT | 28.5 ms | ~30–45 ms | **0.14 ms** (min 0.101 ms) |
| Touch Tap + Smooth Swipe | 65.8 ms | ~65–90 ms | **0.31 ms** + 500Hz `hrtimer` Bezier |
| Screen Capture | 625.4 ms | ~150–600 ms | **8.07 ms** (`0.21 ms / 0B` if idle) |
| App State Rollback | Restart (~10s) | Unsupported | **0.43 ms** (82.6 MiB Launcher3 snap in 68.5ms) |
| FBE `/data` Bulk DMA | `adbd` | `adbd` | **35.24 MiB/s** (`init` keyring) |

### Honest limitations right now
1. **Unlocked bootloader required**: Unlike `mobile-next/mobile-mcp` or `firerpa/lamda` (which you should 100% use for iOS or locked retail phones), this requires flashing a custom `boot.img`. Out of the box it ships for `sagit` (`4.4.302` with SukiSU-Ultra + SUSFS v2.3.0 intact), plus standalone C modules + `.patch` for porting.
2. **USB 2.0 physical ceiling on Mi 6**: Mi 6's Type-C port is wired as USB 2.0 HS, so bulk DMA tops out at ~35.2 MiB/s. On a Snapdragon 865/8 Gen 2 USB 3.1 phone, the exact same 8-URB ring should push 300+ MiB/s.
3. **No USB auth handshake yet**: Only plug a flashed test phone into your own dev workstation, not public charging kiosks.

Repo + reproducible benchmark scripts + `SKILL.md`:
https://github.com/liubendou/sagit-ai-kernel

If anyone here has an unlocked GKI 5.10 / 5.15 / 6.1 test phone (Pixel / Poco / OnePlus) and wants to test porting the standalone `f_aibridge` + CoW snapshot modules over USB 3.x, I'd love feedback on edge cases!
```
