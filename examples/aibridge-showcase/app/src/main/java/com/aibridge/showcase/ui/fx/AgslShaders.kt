package com.aibridge.showcase.ui.fx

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
object AgslSources {
    const val AURORA_MESH = """
        uniform float2 iResolution;
        uniform float iTime;
        uniform half4 colorA;
        uniform half4 colorB;
        uniform half4 colorC;

        half4 main(float2 fragCoord) {
            float2 uv = fragCoord / max(iResolution, float2(1.0));
            float w1 = 0.5 + 0.5 * sin(uv.x * 3.1 + iTime + cos(uv.y * 2.4 - iTime));
            float w2 = 0.5 + 0.5 * cos(uv.y * 2.8 - iTime + sin(uv.x * 2.2 + iTime * 2.0));
            half4 base = mix(colorA, colorB, half(w1));
            half4 col = mix(base, colorC, half(w2 * 0.55));
            return half4(col.rgb * col.a, col.a);
        }
    """

    const val LIQUID_BORDER = """
        uniform float2 iResolution;
        uniform float iTime;
        uniform half4 glowA;
        uniform half4 glowB;

        half4 main(float2 fragCoord) {
            float2 p = (fragCoord / max(iResolution, float2(1.0))) - 0.5;
            float ang = atan(p.y, p.x);
            float sweep = 0.5 + 0.5 * sin(ang * 2.0 - iTime * 2.0);
            half4 col = mix(glowA, glowB, half(sweep));
            return half4(col.rgb * col.a, col.a);
        }
    """

    const val TACTILE_RIPPLE = """
        uniform float2 iResolution;
        uniform float2 iCenter;
        uniform float iProgress;
        uniform half4 ringColor;

        half4 main(float2 fragCoord) {
            float maxR = length(iResolution) * 0.65;
            float d = length(fragCoord - iCenter);
            float radius = maxR * iProgress;
            float ring = smoothstep(38.0, 0.0, abs(d - radius));
            float fade = clamp(1.0 - iProgress, 0.0, 1.0);
            half a = half(ring * fade * 0.48) * ringColor.a;
            return half4(ringColor.rgb * a, a);
        }
    """

    const val FROSTED_GRAIN = """
        uniform float iStrength;
        half4 main(float2 fragCoord) {
            float n = fract(sin(dot(fragCoord, float2(12.9898, 78.233))) * 43758.5453);
            half a = half(abs((n - 0.5) * iStrength));
            return half4(a, a, a, a);
        }
    """

    const val LIQUID_PROGRESS = """
        uniform float2 iResolution;
        uniform float iTime;
        uniform half4 startColor;
        uniform half4 endColor;

        half4 main(float2 fragCoord) {
            float2 uv = fragCoord / max(iResolution, float2(1.0));
            float shimmer = 0.5 + 0.5 * sin(uv.x * 8.0 - iTime * 4.0 + sin(uv.y * 4.0));
            half4 col = mix(startColor, endColor, half(uv.x));
            half4 outCol = mix(col, half4(1.0, 1.0, 1.0, col.a), half(shimmer * 0.18));
            return half4(outCol.rgb * outCol.a, outCol.a);
        }
    """
}

@Composable
fun rememberShaderTimeState(durationMillis: Int = 9000): State<Float> {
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
}

@RequiresApi(Build.VERSION_CODES.TIRAMISU)
@Composable
private fun rememberRuntimeShaderBrush(source: String): Pair<RuntimeShader, ShaderBrush> = remember(source) {
    val shader = RuntimeShader(source)
    shader to ShaderBrush(shader)
}

@Composable
fun Modifier.auroraMeshBackground(
    colorA: Color = Color(0xFFF5F8FF),
    colorB: Color = Color(0xFFE0F2FE),
    colorC: Color = Color(0xFFDCFCE7),
): Modifier {
    if (Build.VERSION.SDK_INT < Build.VERSION_CODES.TIRAMISU) {
        return this.drawWithCache {
            val brush = Brush.linearGradient(listOf(colorA, colorB, colorC))
            onDrawBehind { drawRect(brush) }
        }
    }
    val timeState = rememberShaderTimeState(16000)
    val (shader, brush) = rememberRuntimeShaderBrush(AgslSources.AURORA_MESH)
    return this.drawBehind {
        shader.setFloatUniform("iResolution", size.width, size.height)
        shader.setFloatUniform("iTime", timeState.value)
        shader.setFloatUniform("colorA", colorA.red, colorA.green, colorA.blue, colorA.alpha)
        shader.setFloatUniform("colorB", colorB.red, colorB.green, colorB.blue, colorB.alpha)
        shader.setFloatUniform("colorC", colorC.red, colorC.green, colorC.blue, colorC.alpha)
        drawRect(brush)
    }
}

@Composable
fun Modifier.liquidGlowBorder(
    cornerRadius: Dp = 24.dp,
    strokeWidth: Dp = 2.dp,
    glowA: Color = Color(0xFF0071E3),
    glowB: Color = Color(0xFF10B981),
): Modifier {
    if (Build.VERSION.SDK_INT < Build.VERSION_CODES.TIRAMISU) {
        return this.drawWithCache {
            val stroke = Stroke(width = strokeWidth.toPx())
            val radius = CornerRadius(cornerRadius.toPx())
            val brush = Brush.linearGradient(listOf(glowA, glowB))
            onDrawWithContent {
                drawContent()
                drawRoundRect(brush = brush, cornerRadius = radius, style = stroke)
            }
        }
    }
    val timeState = rememberShaderTimeState(4000)
    val (shader, brush) = rememberRuntimeShaderBrush(AgslSources.LIQUID_BORDER)
    return this.drawWithCache {
        val stroke = Stroke(width = strokeWidth.toPx())
        val radius = CornerRadius(cornerRadius.toPx())
        onDrawWithContent {
            drawContent()
            shader.setFloatUniform("iResolution", size.width, size.height)
            shader.setFloatUniform("iTime", timeState.value)
            shader.setFloatUniform("glowA", glowA.red, glowA.green, glowA.blue, glowA.alpha)
            shader.setFloatUniform("glowB", glowB.red, glowB.green, glowB.blue, glowB.alpha)
            drawRoundRect(brush = brush, cornerRadius = radius, style = stroke)
        }
    }
}

@Composable
fun Modifier.tactileRippleOverlay(
    center: Offset,
    progress: Float,
    ringColor: Color = Color(0xFF0071E3),
): Modifier {
    if (progress <= 0f || progress >= 1f) return this
    if (Build.VERSION.SDK_INT < Build.VERSION_CODES.TIRAMISU) {
        return this.drawWithCache {
            onDrawWithContent {
                drawContent()
                drawCircle(
                    color = ringColor.copy(alpha = (1f - progress) * 0.25f),
                    radius = size.maxDimension * 0.65f * progress,
                    center = center,
                )
            }
        }
    }
    val (shader, brush) = rememberRuntimeShaderBrush(AgslSources.TACTILE_RIPPLE)
    return this.drawWithCache {
        onDrawWithContent {
            drawContent()
            shader.setFloatUniform("iResolution", size.width, size.height)
            shader.setFloatUniform("iCenter", center.x, center.y)
            shader.setFloatUniform("iProgress", progress)
            shader.setFloatUniform("ringColor", ringColor.red, ringColor.green, ringColor.blue, ringColor.alpha)
            drawRect(brush)
        }
    }
}

@Composable
fun Modifier.frostedGrainOverlay(strength: Float = 0.06f): Modifier {
    if (Build.VERSION.SDK_INT < Build.VERSION_CODES.TIRAMISU) return this
    val (shader, brush) = rememberRuntimeShaderBrush(AgslSources.FROSTED_GRAIN)
    return this.drawWithCache {
        shader.setFloatUniform("iStrength", strength.coerceIn(0f, 0.2f))
        onDrawWithContent {
            drawContent()
            drawRect(brush)
        }
    }
}

@Composable
fun Modifier.liquidProgressFill(
    progress: Float,
    cornerRadius: Dp = 999.dp,
    startColor: Color = Color(0xFF0071E3),
    endColor: Color = Color(0xFF10B981),
): Modifier {
    val clamped = progress.coerceIn(0f, 1f)
    if (Build.VERSION.SDK_INT < Build.VERSION_CODES.TIRAMISU) {
        return this.drawWithCache {
            val brush = Brush.horizontalGradient(listOf(startColor, endColor))
            val radius = CornerRadius(cornerRadius.toPx())
            onDrawBehind {
                drawRoundRect(
                    brush = brush,
                    size = Size(size.width * clamped, size.height),
                    cornerRadius = radius,
                )
            }
        }
    }
    val timeState = rememberShaderTimeState(3000)
    val (shader, brush) = rememberRuntimeShaderBrush(AgslSources.LIQUID_PROGRESS)
    return this.drawBehind {
        shader.setFloatUniform("iResolution", size.width, size.height)
        shader.setFloatUniform("iTime", timeState.value)
        shader.setFloatUniform("startColor", startColor.red, startColor.green, startColor.blue, startColor.alpha)
        shader.setFloatUniform("endColor", endColor.red, endColor.green, endColor.blue, endColor.alpha)
        drawRoundRect(
            brush = brush,
            size = Size(size.width * clamped, size.height),
            cornerRadius = CornerRadius(cornerRadius.toPx()),
        )
    }
}
