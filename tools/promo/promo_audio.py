#!/usr/bin/env python3
"""
promo_audio.py - Generate scene-synced Chinese neural voiceover (edge-tts),
Apple-style bright upbeat minimalist BGM + subtle UI transition SFX (pure numpy),
bilingual SRT subtitles, and exact millisecond timeline.json for AIBridge v3.3 9:16 promo video.
"""
import asyncio
import json
import math
import os
import re
import shutil
import subprocess
import sys
import wave
from pathlib import Path
import numpy as np
import edge_tts

SR = 48000
VOICE = "zh-CN-YunxiNeural"  # Crisp, natural, youthful Chinese tech-keynote male voice
RATE = "+10%"

SCENES = [
    {
        "id": "scene1_pain",
        "title": "痛点暴击",
        "zh": "用 AI 写安卓 App，写 Demo 只要 5 分钟；但配环境、调 Gradle、过上架，能把人折磨一整周。",
        "en": "AI builds an Android demo in 5 min — but JDK, Gradle & store rejections can ruin your week.",
        "pad_before": 0.25,
        "pad_after": 0.35,
    },
    {
        "id": "scene2_brand",
        "title": "品牌亮相",
        "zh": "这是开源的 AIBridge 3.3，自带 112 个 2026 精选开源库武库、微音效与 AGSL 动效套件，让零基础也能做出旗舰级安卓软件。",
        "en": "Meet open-source AIBridge 3.3: 112 curated 2026 OSS libraries, micro-SFX, AGSL shaders & 4 editions.",
        "pad_before": 0.20,
        "pad_after": 0.35,
    },
    {
        "id": "scene3_fast",
        "title": "零门槛一次出包",
        "zh": "开工自动免 sudo 补齐 JDK 21、清僵尸进程，再用 10 套预设包一键注入毛玻璃、粒子动效、微交互触觉、零版权微音效和 5 套 AGSL 着色器，一次编出实测 APK。",
        "en": "Auto-fixes JDK 21, injects 112 UI/Motion/Audio libs + 6 WAV micro-SFX + 5 AGSL shaders, and builds a real APK.",
        "pad_before": 0.20,
        "pad_after": 0.35,
    },
    {
        "id": "scene4_safe",
        "title": "24项防雷与帧率视觉验收",
        "zh": "内置 24 项安全、重组与音频防泄漏审计，纯本地校验 16KB 内存页对齐，还能直接测冷启动、掉帧率与像素级 SSIM 视觉 Diff。",
        "en": "24-point security, Compose & audio-leak audit, pure-Python 16KB ELF64 check, plus Jank % & pixel SSIM diff.",
        "pad_before": 0.20,
        "pad_after": 0.35,
    },
    {
        "id": "scene5_speed",
        "title": "四大版本全通吃",
        "zh": "写完直连自测：没手机也能用 Virtual 虚拟机一两秒快照回档，未解 BL 零售机免 Root 无线直连，Root 刷 17KB 模块，内核模式更低至 0.14 毫秒与 0.43 毫秒时光回滚。",
        "en": "4 editions: Virtual 1-2s VM snapshots, Locked-BL Wi-Fi Lite, 17KB Root, or 0.14ms Kernel + 0.43ms CoW rollback.",
        "pad_before": 0.20,
        "pad_after": 0.40,
    },
    {
        "id": "scene6_cta",
        "title": "一句话开用",
        "zh": "36 个 MCP 工具与 112 个开源库完全开源，复制一句话让 Claude Code、Cursor 或 Antigravity 自己装上，去 GitHub 搜 AIBridge 马上开干！",
        "en": "36 open-source MCP tools & 112 OSS libraries for Claude Code, Cursor & Antigravity. Search liubendou/aibridge on GitHub.",
        "pad_before": 0.20,
        "pad_after": 1.10,
    },
]


def _ffmpeg() -> str:
    env_bin = os.environ.get("FFMPEG_BIN")
    if env_bin and os.path.isfile(env_bin):
        return env_bin
    sys_bin = shutil.which("ffmpeg")
    if sys_bin:
        return sys_bin
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def decode_mp3_to_mono_f32(mp3_path: Path) -> np.ndarray:
    cmd = [_ffmpeg(), "-v", "error", "-i", str(mp3_path), "-f", "f32le", "-ac", "1", "-ar", str(SR), "pipe:1"]
    raw = subprocess.check_output(cmd)
    arr = np.frombuffer(raw, dtype=np.float32).copy()
    # Trim leading/trailing near-silence for snappy short-video rhythm
    nz = np.where(np.abs(arr) > 0.008)[0]
    if len(nz) > 0:
        s = max(0, int(nz[0]) - int(0.03 * SR))
        e = min(len(arr), int(nz[-1]) + int(0.06 * SR))
        arr = arr[s:e]
    return arr


async def synth_all_voices(work_dir: Path) -> list[Path]:
    paths = []
    for i, sc in enumerate(SCENES):
        out_mp3 = work_dir / f"vo_{i+1}_{sc['id']}.mp3"
        comm = edge_tts.Communicate(sc["zh"], VOICE, rate=RATE)
        await comm.save(str(out_mp3))
        paths.append(out_mp3)
    return paths


def synth_apple_bgm(total_samples: int, scene_starts_sec: list[float]) -> np.ndarray:
    """Synthesize a clean, bright, Apple-Keynote-inspired upbeat electronic marimba/pad stereo track."""
    t = np.arange(total_samples, dtype=np.float64) / SR
    left = np.zeros(total_samples, dtype=np.float64)
    right = np.zeros(total_samples, dtype=np.float64)

    bpm = 116.0
    beat = 60.0 / bpm
    step = beat / 2.0  # 8th-note grid

    # Bright major-9 uplifting progression: Cmaj9 -> G6 -> Am9 -> Fmaj9 (Apple product reel vibe)
    chords = [
        [261.63, 329.63, 392.00, 493.88, 587.33],  # Cmaj9
        [196.00, 293.66, 329.63, 392.00, 493.88],  # G6
        [220.00, 261.63, 329.63, 392.00, 493.88],  # Am9
        [174.61, 261.63, 329.63, 349.23, 440.00],  # Fmaj9
    ]
    arp_pattern = [0, 2, 3, 4, 2, 3, 1, 4]

    total_steps = int((total_samples / SR) / step) + 1
    for s_idx in range(total_steps):
        bar = (s_idx // 8) % len(chords)
        chord = chords[bar]
        t0 = s_idx * step
        i0 = int(t0 * SR)
        if i0 >= total_samples:
            break

        # 1. Warm airy pad at start of each bar
        if s_idx % 8 == 0:
            dur = min(8 * step, (total_samples - i0) / SR)
            n = int(dur * SR)
            lt = np.arange(n, dtype=np.float64) / SR
            env = np.minimum(lt / 0.12, 1.0) * np.exp(-lt * 0.45)
            pad = np.zeros(n, dtype=np.float64)
            for idx_n, f in enumerate(chord[:4]):
                pad += np.sin(2 * math.pi * f * lt) * (0.28 if idx_n == 0 else 0.16)
                pad += np.sin(2 * math.pi * (f * 1.002) * lt) * 0.06
            left[i0 : i0 + n] += pad * env * 0.14
            right[i0 : i0 + n] += pad * env * 0.14

        # 2. Crisp glass-marimba pluck arpeggio (alternating stereo width)
        note_f = chord[arp_pattern[s_idx % 8]] * (2.0 if (s_idx % 4 == 3) else 1.0)
        p_dur = min(0.38, (total_samples - i0) / SR)
        pn = int(p_dur * SR)
        pt = np.arange(pn, dtype=np.float64) / SR
        p_env = np.minimum(pt / 0.004, 1.0) * np.exp(-pt * 9.5)
        pluck = (np.sin(2 * math.pi * note_f * pt) + 0.22 * np.sin(4 * math.pi * note_f * pt)) * p_env * 0.15
        pan = 0.65 if (s_idx % 2 == 0) else 0.35
        left[i0 : i0 + pn] += pluck * (1.0 - pan * 0.45)
        right[i0 : i0 + pn] += pluck * (0.55 + pan * 0.45)

        # 3. Subtle clean four-on-the-floor soft pulse + light hi-hat tick
        if s_idx % 2 == 0:
            k_dur = min(0.14, (total_samples - i0) / SR)
            kn = int(k_dur * SR)
            kt = np.arange(kn, dtype=np.float64) / SR
            k_freq = 48.0 + 75.0 * np.exp(-kt * 32.0)
            k_sig = np.sin(2 * math.pi * np.cumsum(k_freq) / SR) * np.exp(-kt * 24.0) * 0.22
            left[i0 : i0 + kn] += k_sig
            right[i0 : i0 + kn] += k_sig
        else:
            h_dur = min(0.03, (total_samples - i0) / SR)
            hn = int(h_dur * SR)
            ht = np.arange(hn, dtype=np.float64) / SR
            rng = np.random.default_rng(1000 + s_idx)
            noise = rng.standard_normal(hn)
            # Simple high-pass via 1st diff
            hp = np.diff(noise, prepend=0.0) * np.exp(-ht * 120.0) * 0.035
            left[i0 : i0 + hn] += hp
            right[i0 : i0 + hn] += hp

    # 4. Crisp Apple-style glass chime/pop on each scene transition (after Scene 1)
    for idx, st_sec in enumerate(scene_starts_sec[1:], start=1):
        i0 = int(st_sec * SR)
        if i0 >= total_samples:
            continue
        dur = min(0.28, (total_samples - i0) / SR)
        n = int(dur * SR)
        ct = np.arange(n, dtype=np.float64) / SR
        f0 = 880.0 if idx < 5 else 1046.5
        chime = (
            np.sin(2 * math.pi * f0 * ct) * np.exp(-ct * 16.0)
            + 0.45 * np.sin(2 * math.pi * (f0 * 1.5) * ct) * np.exp(-ct * 22.0)
        ) * 0.16
        left[i0 : i0 + n] += chime
        right[i0 : i0 + n] += chime

    # Gentle fade-in (0.4s) & fade-out (1.2s)
    fi = min(int(0.4 * SR), total_samples)
    fo = min(int(1.2 * SR), total_samples)
    left[:fi] *= np.linspace(0.0, 1.0, fi)
    right[:fi] *= np.linspace(0.0, 1.0, fi)
    left[-fo:] *= np.linspace(1.0, 0.0, fo)
    right[-fo:] *= np.linspace(1.0, 0.0, fo)
    return np.stack([left, right], axis=1)


def fmt_srt_ts(sec: float) -> str:
    ms = int(round(sec * 1000))
    h, rem = divmod(ms, 3600000)
    m, rem = divmod(rem, 60000)
    s, ms_rem = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms_rem:03d}"


def main() -> int:
    work = Path(sys.argv[1]).resolve()
    work.mkdir(parents=True, exist_ok=True)

    mp3s = asyncio.run(synth_all_voices(work))
    clips = [decode_mp3_to_mono_f32(p) for p in mp3s]

    timeline = []
    cursor = 0.0
    for sc, clip in zip(SCENES, clips):
        dur_vo = len(clip) / SR
        start = cursor
        vo_start = start + sc["pad_before"]
        vo_end = vo_start + dur_vo
        end = vo_end + sc["pad_after"]
        timeline.append({
            "id": sc["id"],
            "title": sc["title"],
            "zh": sc["zh"],
            "en": sc["en"],
            "start_sec": round(start, 3),
            "vo_start_sec": round(vo_start, 3),
            "vo_end_sec": round(vo_end, 3),
            "end_sec": round(end, 3),
            "duration_sec": round(end - start, 3),
        })
        cursor = end

    total_sec = cursor
    total_samples = int(math.ceil(total_sec * SR))
    vo_track = np.zeros(total_samples, dtype=np.float64)
    for item, clip in zip(timeline, clips):
        i0 = int(round(item["vo_start_sec"] * SR))
        n = min(len(clip), total_samples - i0)
        vo_track[i0 : i0 + n] += clip[:n].astype(np.float64)

    # Normalize voiceover peak to -1.5 dBFS (~0.84)
    vo_peak = float(np.max(np.abs(vo_track))) or 1.0
    vo_track = vo_track * (0.84 / vo_peak)

    # Smooth speech envelope for gentle BGM ducking (0.35 under speech, 0.72 during pauses)
    win = int(0.18 * SR)
    abs_vo = np.abs(vo_track)
    kernel = np.ones(win, dtype=np.float64) / win
    env = np.convolve(abs_vo, kernel, mode="same")
    speech_mask = np.clip(env / 0.04, 0.0, 1.0)
    duck_gain = 0.72 - 0.38 * speech_mask

    bgm = synth_apple_bgm(total_samples, [x["start_sec"] for x in timeline])
    mix_l = vo_track + bgm[:, 0] * duck_gain
    mix_r = vo_track + bgm[:, 1] * duck_gain
    stereo = np.stack([mix_l, mix_r], axis=1)
    # Soft limiter to prevent any clipping
    peak = float(np.max(np.abs(stereo))) or 1.0
    if peak > 0.96:
        stereo = stereo * (0.96 / peak)

    pcm16 = np.clip(stereo * 32767.0, -32768, 32767).astype(np.int16)
    wav_path = work / "master_audio.wav"
    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm16.tobytes())

    # Write timeline.json
    meta = {"total_sec": round(total_sec, 3), "voice": VOICE, "rate": RATE, "scenes": timeline}
    (work / "timeline.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")

    # Write bilingual SRT
    srt_lines = []
    for idx, item in enumerate(timeline, 1):
        srt_lines.append(str(idx))
        srt_lines.append(f"{fmt_srt_ts(item['vo_start_sec'])} --> {fmt_srt_ts(item['vo_end_sec'])}")
        srt_lines.append(item["zh"])
        srt_lines.append(item["en"])
        srt_lines.append("")
    (work / "AIBridge_v3.3_双语字幕.srt").write_text("\n".join(srt_lines), encoding="utf-8")

    print(json.dumps({"ok": True, "total_sec": meta["total_sec"], "wav": str(wav_path), "scenes": [(x["id"], x["start_sec"], x["end_sec"]) for x in timeline]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
