#!/usr/bin/env python3
"""
aib_assets.py - Zero-Dependency Procedural Micro-SFX (.wav) & AGSL RuntimeShader Generator (AIBridge v3.3)
Generates royalty-free, tactile UI micro-sound effects (48kHz 16-bit mono WAV, phase-accumulated
FM/chirp synthesis with click-free tail fades) into app/src/main/res/raw/ AND 5 production-ready
Android 13+ AGSL RuntimeShader Compose modifiers (premultiplied alpha, seamless 2π loops,
draw-phase state reads, cached ShaderBrush, and zero-overhead fallbacks on Android 8-12):
  1. auroraMeshBackground  - Organic flowing ambient aurora shader background
  2. liquidGlowBorder      - Rotating iridescent liquid light border around cards/buttons
  3. tactileRippleOverlay  - Smooth shockwave ripple radiating from touch point
  4. frostedGrainOverlay   - Subtle tactile film-grain micro-texture over glass cards
  5. liquidProgressFill    - Flowing holographic gradient progress fill shader

Usage:
  python3 scripts/aib_assets.py generate --project ./MyApp --json --yes
  python3 scripts/aib_assets.py preview-sfx --out /tmp/sfx_preview --json --yes
"""
from __future__ import annotations

import argparse
import json
import math
import re
import struct
import wave
from pathlib import Path

SR = 48000
TWO_PI = 2.0 * math.pi


def _write_wav_mono(path: Path, samples: list[float], sample_rate: int = SR, overwrite: bool = True) -> dict:
    if path.is_file() and not overwrite:
        return {
            "file": path.name,
            "path": str(path),
            "bytes": path.stat().st_size,
            "skipped": True,
        }
    path.parent.mkdir(parents=True, exist_ok=True)
    # Apply short 2ms cosine fade-out to prevent DC/end-of-buffer clicks
    fade_n = min(len(samples), int(sample_rate * 0.002))
    if fade_n > 0:
        samples = list(samples)
        for k in range(fade_n):
            samples[-1 - k] *= 0.5 * (1.0 - math.cos(math.pi * k / fade_n))
    peak = max((abs(x) for x in samples), default=1.0) or 1.0
    scale = 0.88 / peak if peak > 0.88 else 1.0
    pcm = bytearray(len(samples) * 2)
    sq_sum = 0.0
    for idx, s in enumerate(samples):
        v = max(-1.0, min(1.0, s * scale))
        sq_sum += v * v
        struct.pack_into("<h", pcm, idx * 2, int(round(v * 32767.0)))
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(bytes(pcm))
    rms = math.sqrt(sq_sum / max(len(samples), 1))
    return {
        "file": path.name,
        "path": str(path),
        "duration_ms": round(len(samples) * 1000.0 / sample_rate, 1),
        "bytes": path.stat().st_size,
        "rms": round(rms, 4),
    }


def _synth_sfx_tap() -> list[float]:
    """Crisp, woody 30ms micro-tap click (phase-integrated pitch drop)."""
    n = int(SR * 0.030)
    out = [0.0] * n
    ph = 0.0
    ph_low = 0.0
    for i in range(n):
        t = i / SR
        env = math.exp(-t * 175.0) * min(1.0, t / 0.0012)
        f = 1650.0 * math.exp(-t * 45.0) + 520.0
        ph += TWO_PI * f / SR
        ph_low += TWO_PI * 320.0 / SR
        s = (
            0.55 * math.sin(ph)
            + 0.30 * math.sin(ph * 2.15)
            + 0.15 * math.sin(ph_low) * math.exp(-t * 90.0)
        )
        out[i] = s * env * 0.65
    return out


def _synth_sfx_toggle() -> list[float]:
    """Snappy switch flick (48ms upward pitch glide, phase-integrated)."""
    n = int(SR * 0.048)
    out = [0.0] * n
    ph = 0.0
    for i in range(n):
        t = i / SR
        env = math.exp(-t * 85.0) * min(1.0, t / 0.0015)
        f = 680.0 + 720.0 * (1.0 - math.exp(-t * 95.0))
        ph += TWO_PI * f / SR
        out[i] = (0.72 * math.sin(ph) + 0.22 * math.sin(ph * 2.0)) * env * 0.60
    return out


def _synth_sfx_pop() -> list[float]:
    """Playful bubble pop (58ms pitch glide for likes, badges, FAB expand)."""
    n = int(SR * 0.058)
    out = [0.0] * n
    ph = 0.0
    for i in range(n):
        t = i / SR
        env = math.exp(-t * 68.0) * min(1.0, t / 0.002)
        f = 420.0 + 980.0 * min(1.0, t / 0.022)
        ph += TWO_PI * f / SR
        out[i] = (0.80 * math.sin(ph) + 0.20 * math.sin(ph * 1.5)) * env * 0.68
    return out


def _synth_sfx_confirm() -> list[float]:
    """Clean two-note ascending marimba chime (C6 -> G6, 190ms)."""
    n = int(SR * 0.190)
    out = [0.0] * n
    notes = [(0.0, 1046.50, 0.11), (0.058, 1567.98, 0.13)]
    for start_s, freq, dur in notes:
        i0 = int(start_s * SR)
        m = int(dur * SR)
        for k in range(m):
            idx = i0 + k
            if idx >= n:
                break
            t = k / SR
            env = math.exp(-t * 24.0) * min(1.0, t / 0.0025)
            tone = (
                0.70 * math.sin(TWO_PI * freq * t)
                + 0.22 * math.sin(TWO_PI * freq * 2.0 * t) * math.exp(-t * 40.0)
                + 0.08 * math.sin(TWO_PI * freq * 3.0 * t) * math.exp(-t * 65.0)
            )
            out[idx] += tone * env * 0.62
    return out


def _synth_sfx_success() -> list[float]:
    """Uplifting major-9 sparkle triad (C6 -> E6 -> G6 -> D7, 380ms)."""
    n = int(SR * 0.380)
    out = [0.0] * n
    notes = [
        (0.000, 1046.50, 0.20),
        (0.055, 1318.51, 0.22),
        (0.110, 1567.98, 0.24),
        (0.165, 2349.32, 0.21),
    ]
    for start_s, freq, dur in notes:
        i0 = int(start_s * SR)
        m = int(dur * SR)
        for k in range(m):
            idx = i0 + k
            if idx >= n:
                break
            t = k / SR
            env = math.exp(-t * 14.0) * min(1.0, t / 0.003)
            tone = (
                0.68 * math.sin(TWO_PI * freq * t)
                + 0.22 * math.sin(TWO_PI * freq * 2.0 * t) * math.exp(-t * 26.0)
                + 0.10 * math.sin(TWO_PI * freq * 3.0 * t) * math.exp(-t * 45.0)
            )
            out[idx] += tone * env * 0.45
    return out


def _synth_sfx_error() -> list[float]:
    """Gentle muted low double-thud (165ms) for form validation rejection."""
    n = int(SR * 0.165)
    out = [0.0] * n
    hits = [(0.0, 210.0, 0.065), (0.072, 165.0, 0.085)]
    for start_s, freq, dur in hits:
        i0 = int(start_s * SR)
        m = int(dur * SR)
        ph = 0.0
        for k in range(m):
            idx = i0 + k
            if idx >= n:
                break
            t = k / SR
            env = math.exp(-t * 36.0) * min(1.0, t / 0.002)
            f = freq * (1.0 - 0.18 * (t / dur))
            ph += TWO_PI * f / SR
            tone = 0.78 * math.sin(ph) + 0.22 * math.sin(ph * 1.5)
            out[idx] += tone * env * 0.65
    return out


SFX_RECIPES = {
    "sfx_tap": _synth_sfx_tap,
    "sfx_toggle": _synth_sfx_toggle,
    "sfx_pop": _synth_sfx_pop,
    "sfx_confirm": _synth_sfx_confirm,
    "sfx_success": _synth_sfx_success,
    "sfx_error": _synth_sfx_error,
}


def generate_sfx_pack(raw_dir: Path, overwrite: bool = True) -> list[dict]:
    return [_write_wav_mono(raw_dir / f"{name}.wav", fn(), overwrite=overwrite) for name, fn in SFX_RECIPES.items()]


def render_agsl_shaders_kt(package_name: str) -> str:
    return f"""package {package_name}.ui.fx

import android.graphics.RuntimeShader
import android.os.Build
import androidx.annotation.RequiresApi
import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.runtime.Composable
import androidx.compose.runtime.State
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.draw.drawWithCache
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ShaderBrush
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp

/**
 * 5 Android 13+ AGSL RuntimeShader effects with automatic Compose Brush fallbacks on API < 33.
 *
 * All shaders:
 *  - Return premultiplied alpha (required by Android AGSL / SkSL).
 *  - Use integer angular multipliers over iTime in [0, 2π) so loops wrap seamlessly with no snap.
 *  - Defer `State<Float>` reads into the draw phase and cache `ShaderBrush` (zero per-frame recomposition).
 */
object AgslSources {{
    const val AURORA_MESH = \"\"\"
        uniform float2 iResolution;
        uniform float iTime;
        uniform half4 colorA;
        uniform half4 colorB;
        uniform half4 colorC;

        half4 main(float2 fragCoord) {{
            float2 uv = fragCoord / max(iResolution, float2(1.0));
            float w1 = 0.5 + 0.5 * sin(uv.x * 3.1 + iTime + cos(uv.y * 2.4 - iTime));
            float w2 = 0.5 + 0.5 * cos(uv.y * 2.8 - iTime + sin(uv.x * 2.2 + iTime * 2.0));
            half4 base = mix(colorA, colorB, half(w1));
            half4 col = mix(base, colorC, half(w2 * 0.55));
            return half4(col.rgb * col.a, col.a);
        }}
    \"\"\"

    const val LIQUID_BORDER = \"\"\"
        uniform float2 iResolution;
        uniform float iTime;
        uniform half4 glowA;
        uniform half4 glowB;

        half4 main(float2 fragCoord) {{
            float2 p = (fragCoord / max(iResolution, float2(1.0))) - 0.5;
            float ang = atan(p.y, p.x);
            float sweep = 0.5 + 0.5 * sin(ang * 2.0 - iTime * 2.0);
            half4 col = mix(glowA, glowB, half(sweep));
            return half4(col.rgb * col.a, col.a);
        }}
    \"\"\"

    const val TACTILE_RIPPLE = \"\"\"
        uniform float2 iResolution;
        uniform float2 iCenter;
        uniform float iProgress;
        uniform half4 ringColor;

        half4 main(float2 fragCoord) {{
            float maxR = length(iResolution) * 0.65;
            float d = length(fragCoord - iCenter);
            float radius = maxR * iProgress;
            float ring = smoothstep(38.0, 0.0, abs(d - radius));
            float fade = clamp(1.0 - iProgress, 0.0, 1.0);
            half a = half(ring * fade * 0.48) * ringColor.a;
            return half4(ringColor.rgb * a, a);
        }}
    \"\"\"

    const val FROSTED_GRAIN = \"\"\"
        uniform float iStrength;
        half4 main(float2 fragCoord) {{
            float n = fract(sin(dot(fragCoord, float2(12.9898, 78.233))) * 43758.5453);
            half a = half(abs((n - 0.5) * iStrength));
            return half4(a, a, a, a);
        }}
    \"\"\"

    const val LIQUID_PROGRESS = \"\"\"
        uniform float2 iResolution;
        uniform float iTime;
        uniform half4 startColor;
        uniform half4 endColor;

        half4 main(float2 fragCoord) {{
            float2 uv = fragCoord / max(iResolution, float2(1.0));
            float shimmer = 0.5 + 0.5 * sin(uv.x * 8.0 - iTime * 4.0 + sin(uv.y * 4.0));
            half4 col = mix(startColor, endColor, half(uv.x));
            half4 outCol = mix(col, half4(1.0, 1.0, 1.0, col.a), half(shimmer * 0.18));
            return half4(outCol.rgb * outCol.a, outCol.a);
        }}
    \"\"\"
}}

@Composable
fun rememberShaderTimeState(durationMillis: Int = 9000): State<Float> {{
    val transition = rememberInfiniteTransition(label = "agslTime")
    return transition.animateFloat(
        initialValue = 0f,
        targetValue = 6.2831855f,
        animationSpec = infiniteRepeatable(
            animation = tween(durationMillis = durationMillis, easing = LinearEasing),
            repeatMode = RepeatMode.Restart,
        ),
        label = "agslPhase",
    )
}}

@RequiresApi(Build.VERSION_CODES.TIRAMISU)
@Composable
private fun rememberRuntimeShaderBrush(source: String): Pair<RuntimeShader, ShaderBrush> = remember(source) {{
    val shader = RuntimeShader(source)
    shader to ShaderBrush(shader)
}}

@Composable
fun Modifier.auroraMeshBackground(
    colorA: Color = Color(0xFFF5F8FF),
    colorB: Color = Color(0xFFE0F2FE),
    colorC: Color = Color(0xFFDCFCE7),
): Modifier {{
    if (Build.VERSION.SDK_INT < Build.VERSION_CODES.TIRAMISU) {{
        return this.drawWithCache {{
            val brush = Brush.linearGradient(listOf(colorA, colorB, colorC))
            onDrawBehind {{ drawRect(brush) }}
        }}
    }}
    val timeState = rememberShaderTimeState(16000)
    val (shader, brush) = rememberRuntimeShaderBrush(AgslSources.AURORA_MESH)
    return this.drawBehind {{
        shader.setFloatUniform("iResolution", size.width, size.height)
        shader.setFloatUniform("iTime", timeState.value)
        shader.setFloatUniform("colorA", colorA.red, colorA.green, colorA.blue, colorA.alpha)
        shader.setFloatUniform("colorB", colorB.red, colorB.green, colorB.blue, colorB.alpha)
        shader.setFloatUniform("colorC", colorC.red, colorC.green, colorC.blue, colorC.alpha)
        drawRect(brush)
    }}
}}

@Composable
fun Modifier.liquidGlowBorder(
    cornerRadius: Dp = 24.dp,
    strokeWidth: Dp = 2.dp,
    glowA: Color = Color(0xFF0071E3),
    glowB: Color = Color(0xFF10B981),
): Modifier {{
    if (Build.VERSION.SDK_INT < Build.VERSION_CODES.TIRAMISU) {{
        return this.drawWithCache {{
            val stroke = Stroke(width = strokeWidth.toPx())
            val radius = CornerRadius(cornerRadius.toPx())
            val brush = Brush.linearGradient(listOf(glowA, glowB))
            onDrawWithContent {{
                drawContent()
                drawRoundRect(brush = brush, cornerRadius = radius, style = stroke)
            }}
        }}
    }}
    val timeState = rememberShaderTimeState(4000)
    val (shader, brush) = rememberRuntimeShaderBrush(AgslSources.LIQUID_BORDER)
    return this.drawWithCache {{
        val stroke = Stroke(width = strokeWidth.toPx())
        val radius = CornerRadius(cornerRadius.toPx())
        onDrawWithContent {{
            drawContent()
            shader.setFloatUniform("iResolution", size.width, size.height)
            shader.setFloatUniform("iTime", timeState.value)
            shader.setFloatUniform("glowA", glowA.red, glowA.green, glowA.blue, glowA.alpha)
            shader.setFloatUniform("glowB", glowB.red, glowB.green, glowB.blue, glowB.alpha)
            drawRoundRect(brush = brush, cornerRadius = radius, style = stroke)
        }}
    }}
}}

@Composable
fun Modifier.tactileRippleOverlay(
    center: Offset,
    progress: Float,
    ringColor: Color = Color(0xFF0071E3),
): Modifier {{
    if (progress <= 0f || progress >= 1f) return this
    if (Build.VERSION.SDK_INT < Build.VERSION_CODES.TIRAMISU) {{
        return this.drawWithCache {{
            onDrawWithContent {{
                drawContent()
                drawCircle(
                    color = ringColor.copy(alpha = (1f - progress) * 0.25f),
                    radius = size.maxDimension * 0.65f * progress,
                    center = center,
                )
            }}
        }}
    }}
    val (shader, brush) = rememberRuntimeShaderBrush(AgslSources.TACTILE_RIPPLE)
    return this.drawWithCache {{
        onDrawWithContent {{
            drawContent()
            shader.setFloatUniform("iResolution", size.width, size.height)
            shader.setFloatUniform("iCenter", center.x, center.y)
            shader.setFloatUniform("iProgress", progress)
            shader.setFloatUniform("ringColor", ringColor.red, ringColor.green, ringColor.blue, ringColor.alpha)
            drawRect(brush)
        }}
    }}
}}

@Composable
fun Modifier.frostedGrainOverlay(strength: Float = 0.06f): Modifier {{
    if (Build.VERSION.SDK_INT < Build.VERSION_CODES.TIRAMISU) return this
    val (shader, brush) = rememberRuntimeShaderBrush(AgslSources.FROSTED_GRAIN)
    return this.drawWithCache {{
        shader.setFloatUniform("iStrength", strength.coerceIn(0f, 0.2f))
        onDrawWithContent {{
            drawContent()
            drawRect(brush)
        }}
    }}
}}

@Composable
fun Modifier.liquidProgressFill(
    progress: Float,
    cornerRadius: Dp = 999.dp,
    startColor: Color = Color(0xFF0071E3),
    endColor: Color = Color(0xFF10B981),
): Modifier {{
    val clamped = progress.coerceIn(0f, 1f)
    if (Build.VERSION.SDK_INT < Build.VERSION_CODES.TIRAMISU) {{
        return this.drawWithCache {{
            val brush = Brush.horizontalGradient(listOf(startColor, endColor))
            val radius = CornerRadius(cornerRadius.toPx())
            onDrawBehind {{
                drawRoundRect(
                    brush = brush,
                    size = Size(size.width * clamped, size.height),
                    cornerRadius = radius,
                )
            }}
        }}
    }}
    val timeState = rememberShaderTimeState(3000)
    val (shader, brush) = rememberRuntimeShaderBrush(AgslSources.LIQUID_PROGRESS)
    return this.drawBehind {{
        shader.setFloatUniform("iResolution", size.width, size.height)
        shader.setFloatUniform("iTime", timeState.value)
        shader.setFloatUniform("startColor", startColor.red, startColor.green, startColor.blue, startColor.alpha)
        shader.setFloatUniform("endColor", endColor.red, endColor.green, endColor.blue, endColor.alpha)
        drawRoundRect(
            brush = brush,
            size = Size(size.width * clamped, size.height),
            cornerRadius = CornerRadius(cornerRadius.toPx()),
        )
    }}
}}
"""


def _detect_package(project_dir: Path) -> str:
    for rel in ("app/build.gradle.kts", "app/build.gradle"):
        gf = project_dir / rel
        if gf.is_file():
            txt = gf.read_text(encoding="utf-8", errors="ignore")
            m = re.search(r'namespace\s*=?\s*["\']([^"\']+)["\']', txt)
            if m:
                return m.group(1)
            m = re.search(r'applicationId\s*=?\s*["\']([^"\']+)["\']', txt)
            if m:
                return m.group(1)
    return ""


def _resolve_kotlin_src_root(project_dir: Path) -> Path:
    kt_root = project_dir / "app" / "src" / "main" / "kotlin"
    if kt_root.is_dir():
        return kt_root
    return project_dir / "app" / "src" / "main" / "java"


def generate_into_project(
    project_dir: Path,
    include_sfx: bool = True,
    include_shaders: bool = True,
    overwrite: bool = True,
) -> dict:
    if not project_dir.is_dir():
        return {"ok": False, "error": f"Project directory not found: {project_dir}"}

    # Validate package BEFORE writing any files so failures never leave partial assets
    pkg = ""
    if include_shaders:
        pkg = _detect_package(project_dir)
        if not pkg:
            return {"ok": False, "error": "Could not detect Android namespace in app/build.gradle(.kts)"}

    sfx_files = []
    if include_sfx:
        raw_dir = project_dir / "app" / "src" / "main" / "res" / "raw"
        sfx_files = generate_sfx_pack(raw_dir, overwrite=overwrite)

    shader_file = ""
    shader_skipped = False
    if include_shaders:
        src_root = _resolve_kotlin_src_root(project_dir)
        dst = src_root / Path(*pkg.split(".")) / "ui" / "fx" / "AgslShaders.kt"
        if dst.is_file() and not overwrite:
            shader_skipped = True
        else:
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_text(render_agsl_shaders_kt(pkg), encoding="utf-8")
        shader_file = dst.relative_to(project_dir).as_posix()

    return {
        "ok": True,
        "project_dir": str(project_dir),
        "sfx_count": len(sfx_files),
        "sfx_files": sfx_files,
        "agsl_shader_file": shader_file,
        "agsl_shader_skipped": shader_skipped,
        "agsl_effects": [
            "auroraMeshBackground",
            "liquidGlowBorder",
            "tactileRippleOverlay",
            "frostedGrainOverlay",
            "liquidProgressFill",
        ] if shader_file else [],
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="AIBridge Zero-Copyright Micro-SFX & AGSL Shader Asset Generator")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_gen = sub.add_parser("generate", help="Generate royalty-free WAV micro-SFX & AGSL RuntimeShaders into an Android project")
    p_gen.add_argument("--project", required=True)
    p_gen.add_argument("--no-sfx", action="store_true")
    p_gen.add_argument("--no-shaders", action="store_true")
    p_gen.add_argument("--no-overwrite", action="store_true", help="Do not overwrite existing generated WAV/Kotlin files")
    p_gen.add_argument("--json", action="store_true")
    p_gen.add_argument("-y", "--yes", "--non-interactive", action="store_true")

    p_prev = sub.add_parser("preview-sfx", help="Synthesize all 6 micro-SFX WAV files into an arbitrary directory")
    p_prev.add_argument("--out", required=True)
    p_prev.add_argument("--json", action="store_true")
    p_prev.add_argument("-y", "--yes", "--non-interactive", action="store_true")

    args = ap.parse_args()
    if args.cmd == "generate":
        res = generate_into_project(
            Path(args.project).expanduser().resolve(),
            include_sfx=not args.no_sfx,
            include_shaders=not args.no_shaders,
            overwrite=not args.no_overwrite,
        )
    else:
        out_dir = Path(args.out).expanduser().resolve()
        sfx = generate_sfx_pack(out_dir)
        res = {"ok": True, "out_dir": str(out_dir), "sfx_count": len(sfx), "sfx_files": sfx}

    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0 if res.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
