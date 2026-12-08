#!/usr/bin/env python3
"""
promo_render.py - Render frame-exact 1080x1920 30fps Apple-style vertical promo video
by driving /usr/bin/chromium directly over Chrome DevTools Protocol (CDP WebSocket via aiohttp)
and piping frames into bundled static ffmpeg, plus rendering the 1242x1660 3:4 cover thumbnail
and extracting 6 QA keyframes from the final encoded MP4.
"""
import asyncio
import base64
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
import aiohttp

FPS = 30
SCRIPT_DIR = Path(__file__).resolve().parent


def _resolve_ffmpeg() -> str:
    env_bin = os.environ.get("FFMPEG_BIN")
    if env_bin and os.path.isfile(env_bin):
        return env_bin
    sys_bin = shutil.which("ffmpeg")
    if sys_bin:
        return sys_bin
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


class CDPClient:
    def __init__(self, ws):
        self.ws = ws
        self._id = 0

    async def send(self, method: str, params: dict | None = None) -> dict:
        self._id += 1
        req_id = self._id
        await self.ws.send_json({"id": req_id, "method": method, "params": params or {}})
        while True:
            msg = await self.ws.receive_json()
            if msg.get("id") == req_id:
                if "error" in msg:
                    raise RuntimeError(f"CDP {method} error: {msg['error']}")
                return msg.get("result", {})


async def wait_for_cdp_ws(port: int, session: aiohttp.ClientSession) -> str:
    for _ in range(50):
        try:
            async with session.get(f"http://127.0.0.1:{port}/json/list", timeout=aiohttp.ClientTimeout(total=2)) as r:
                pages = await r.json()
                for p in pages:
                    if p.get("type") == "page" and p.get("webSocketDebuggerUrl"):
                        return p["webSocketDebuggerUrl"]
        except Exception:
            pass
        await asyncio.sleep(0.15)
    raise RuntimeError("Chromium CDP endpoint did not start in time")


async def render_all(work: Path, out_mp4: Path, out_cover: Path) -> dict:
    qa_dir = work / "qa_frames"
    qa_dir.mkdir(parents=True, exist_ok=True)
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    out_cover.parent.mkdir(parents=True, exist_ok=True)

    meta = json.loads((work / "timeline.json").read_text(encoding="utf-8"))
    wav_path = work / "master_audio.wav"
    total_sec = float(meta["total_sec"])
    total_frames = int(math.ceil(total_sec * FPS))

    ffmpeg = _resolve_ffmpeg()
    stage_url = (SCRIPT_DIR / "promo_stage.html").as_uri()
    cover_url = (SCRIPT_DIR / "promo_cover.html").as_uri()

    port = 19222
    t0 = time.perf_counter()

    with tempfile.TemporaryDirectory() as user_dir:
        chrome = subprocess.Popen(
            [
                "/usr/bin/chromium",
                "--headless=new",
                "--no-sandbox",
                "--disable-gpu-sandbox",
                "--disable-dev-shm-usage",
                "--hide-scrollbars",
                "--mute-audio",
                f"--remote-debugging-port={port}",
                f"--user-data-dir={user_dir}",
                "about:blank",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            async with aiohttp.ClientSession() as session:
                ws_url = await wait_for_cdp_ws(port, session)
                async with session.ws_connect(ws_url, max_msg_size=64 * 1024 * 1024) as ws:
                    cdp = CDPClient(ws)
                    await cdp.send("Page.enable")
                    await cdp.send("Runtime.enable")

                    # 1. Render crisp 3:4 cover thumbnail (1242x1660)
                    await cdp.send("Emulation.setDeviceMetricsOverride", {
                        "width": 1242, "height": 1660, "deviceScaleFactor": 1, "mobile": False,
                    })
                    await cdp.send("Page.navigate", {"url": cover_url})
                    await asyncio.sleep(0.8)
                    shot_cov = await cdp.send("Page.captureScreenshot", {"format": "png"})
                    out_cover.write_bytes(base64.b64decode(shot_cov["data"]))
                    print(f"[OK] Rendered 3:4 cover -> {out_cover}", flush=True)

                    # 2. Switch viewport to 1080x1920 and navigate to animated stage
                    await cdp.send("Emulation.setDeviceMetricsOverride", {
                        "width": 1080, "height": 1920, "deviceScaleFactor": 1, "mobile": False,
                    })
                    await cdp.send("Page.navigate", {"url": stage_url})
                    await asyncio.sleep(0.9)
                    await cdp.send("Runtime.evaluate", {
                        "expression": f"window.__META__ = {json.dumps(meta, ensure_ascii=False)}; true;",
                        "returnByValue": True,
                    })

                    ff_cmd = [
                        ffmpeg, "-y", "-v", "error",
                        "-f", "image2pipe", "-vcodec", "mjpeg", "-framerate", str(FPS), "-i", "pipe:0",
                        "-i", str(wav_path),
                        "-map", "0:v:0", "-map", "1:a:0",
                        "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p",
                        "-profile:v", "high", "-level", "4.2",
                        "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                        "-shortest", "-movflags", "+faststart",
                        str(out_mp4),
                    ]
                    ff = subprocess.Popen(ff_cmd, stdin=subprocess.PIPE)
                    assert ff.stdin is not None

                    for frame_idx in range(total_frames):
                        t_sec = frame_idx / float(FPS)
                        await cdp.send("Runtime.evaluate", {
                            "expression": f"window.renderAt({t_sec:.4f}, window.__META__); true;",
                            "returnByValue": True,
                        })
                        shot = await cdp.send("Page.captureScreenshot", {"format": "jpeg", "quality": 95})
                        ff.stdin.write(base64.b64decode(shot["data"]))
                        if (frame_idx + 1) % 300 == 0 or frame_idx + 1 == total_frames:
                            elapsed = time.perf_counter() - t0
                            print(f"  Rendered {frame_idx + 1}/{total_frames} frames ({elapsed:.1f}s)", flush=True)

                    ff.stdin.close()
                    rc = ff.wait()
                    if rc != 0:
                        raise RuntimeError(f"ffmpeg failed with exit code {rc}")
        finally:
            chrome.terminate()
            try:
                chrome.wait(timeout=5)
            except Exception:
                chrome.kill()

    # 3. Extract 6 QA keyframes directly from final encoded MP4
    qa_offsets = [0.68, 0.58, 0.78, 0.65, 0.68, 0.58]
    qa_files = []
    for idx, (sc, frac) in enumerate(zip(meta["scenes"], qa_offsets), 1):
        ts = sc["start_sec"] + sc["duration_sec"] * frac
        dst = qa_dir / f"qa_scene{idx}_{sc['id']}.png"
        subprocess.run(
            [ffmpeg, "-y", "-v", "error", "-ss", f"{ts:.3f}", "-i", str(out_mp4), "-frames:v", "1", str(dst)],
            check=True,
        )
        qa_files.append(str(dst))

    size_mb = round(out_mp4.stat().st_size / (1024 * 1024), 2)
    return {
        "ok": True,
        "mp4": str(out_mp4),
        "size_mb": size_mb,
        "duration_sec": meta["total_sec"],
        "fps": FPS,
        "frames": total_frames,
        "cover": str(out_cover),
        "qa_frames": qa_files,
        "render_elapsed_sec": round(time.perf_counter() - t0, 1),
    }


def main() -> int:
    res = asyncio.run(render_all(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), Path(sys.argv[3]).resolve()))
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
