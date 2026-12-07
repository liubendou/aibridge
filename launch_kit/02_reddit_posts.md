# Reddit 垂直板块防删实测帖（零软文味 + 硬跑分 + 坦诚局限）

## 适配板块
- 首选：`r/ClaudeAI`、`r/AI_Agents`、`r/LocalLLaMA`、`r/cursor`、`r/androiddev`

## 标题（直接复制）
`I built AIBridge: a 22-tool Android MCP server for Claude Code & Cursor that works on unrooted phones, Magisk/KernelSU, AND scales down to 0.14ms Linux 4.4-6.6+ kernel mode (benchmarks + code)`

## 正文（直接复制）
```markdown
Whenever I used Claude Code or Cursor to build and test Android apps on physical phones, `adbd` became the real bottleneck: `adb exec-out screencap` took ~625ms + ~1,200 vision tokens even on a static screen, `adb shell input tap` forked a shell (~66ms), and when an agent corrupted app state it wasted 10+ seconds restarting from scratch.

I originally solved this by building a Linux kernel USB gadget bridge on my Xiaomi Mi 6 (`0.14ms` RTT, `8.07ms` frame grab, `0.43ms` CoW rollback). The biggest feedback I knew people would have immediately: *"Cool, but I don't own a Xiaomi Mi 6 and I don't want to compile a kernel just to try it."*

So I rebranded it to **AIBridge v2.0** and rebuilt the architecture into **3 automatic tiers** sharing the exact same **22-tool zero-dependency Python MCP server** (`AIBridgeClient(backend="auto")`):

### 3-Tier Universal Architecture (Android 8–16)
1. **Tier 3 — Unrooted Retail Phones (Zero Install)**: Any Android 8–16 phone with USB Debugging. On first connection, the host auto-pushes a 16 KB architecture-independent DEX agent (`device/prebuilt/aibridge_agent.jar`, compiled `-source 8 -target 8` for ARM64/ARM32/x86_64) bound to `127.0.0.1:27183`, giving persistent binary TCP control, direct `InputManager` taps/Bezier swipes/pinch, auto-scaled frame grabs with `since_seq` zero-byte idle dedup, and on-device `4x4` grid visual reflex.
2. **Tier 2 — Rooted Phones (~99% coverage, Zero Kernel Compile)**: Flash a 17 KB `aibridge-universal-module.zip` in Magisk / KernelSU / SukiSU / APatch. Runs on Snapdragon, Dimensity, Tensor, and Exynos without touching the kernel, unlocking direct `/proc/<pid>/mem` R/W, memory snapshots, and full-filesystem TCP streaming.
3. **Tier 1 — EL1 Kernel Mode (Linux `4.4 → 6.6+`, Non-GKI & GKI)**: `aibridge_compat.h` + `scripts/patch_any_kernel.py` remove hardcoded resolution (`0..32767` normalized touch + `aib_display_set_size`) and CPU count (`for_each_online_cpu` dynamic prime core), supporting both legacy Qualcomm MDSS and modern GKI `drm_atomic_helper.c`.

### Measured Tier 1 Hardware Benchmarks (Xiaomi Mi 6, Android 15, USB 2.0 HS)

| Workload | Standard `adb` | `mobile-mcp` (ADB layer) | `AIBridge` (Tier 1 Kernel) |
| :--- | :---: | :---: | :---: |
| Control Ping RTT | 28.5 ms | ~30–45 ms | **0.14 ms** (min 0.101 ms) |
| Touch Tap + Smooth Swipe | 65.8 ms | ~65–90 ms | **0.31 ms** + 500Hz `hrtimer` Bezier |
| Screen Capture | 625.4 ms | ~150–600 ms | **8.07 ms** (`0.21 ms / 0B` if idle) |
| App State Rollback | Restart (~10s) | Unsupported | **0.43 ms** (82.6 MiB Launcher3 snap in 68.5ms) |
| FBE `/data` Bulk DMA | `adbd` | `adbd` | **35.24 MiB/s** (`init` keyring) |

### Honest tradeoffs right now
1. **No iOS support**: If you need iOS + Accessibility XML trees, use `mobile-next/mobile-mcp`.
2. **Tier 1-only features**: Hardware PTE CoW rollback (`do_wp_page`), `vdso` time freeze, and kernel Binder UTF-16 AIDL decoding still require Tier 1 kernel mode; Tier 2 provides `/proc/mem` snapshots while Tier 3 focuses on fast persistent input/vision/reflex.
3. **Dev-device security scope**: Only use Tier 1/2 on your own development phones (`AibUniversalAgent` binds strictly to `127.0.0.1:27183`, never Wi-Fi).

Repo + Universal Magisk/KSU Module + GKI Patcher + `SKILL.md`:
https://github.com/liubendou/aibridge

Would love feedback from folks testing Tier 2/3 across Pixel (Tensor), Samsung (Exynos/Snapdragon), OnePlus, or MediaTek devices—or porting Tier 1 onto USB 3.x GKI 6.1/6.6 kernels!
```
