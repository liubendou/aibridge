package com.aibridge.showcase.ui.motion

import android.os.Build
import android.view.HapticFeedbackConstants
import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.Spring
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.spring
import androidx.compose.foundation.gestures.awaitFirstDown
import androidx.compose.foundation.gestures.waitForUpOrCancellation
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.platform.LocalView

enum class HapticPreset {
    Tap,
    Confirm,
    Reject,
    Tick,
}

@Composable
fun rememberHapticTrigger(): (HapticPreset) -> Unit {
    val view = LocalView.current
    val composeHaptic = LocalHapticFeedback.current
    return remember(view, composeHaptic) {
        { preset ->
            when (preset) {
                HapticPreset.Tap -> view.performHapticFeedback(HapticFeedbackConstants.KEYBOARD_TAP)
                HapticPreset.Tick -> view.performHapticFeedback(HapticFeedbackConstants.CLOCK_TICK)
                HapticPreset.Confirm -> {
                    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
                        view.performHapticFeedback(HapticFeedbackConstants.CONFIRM)
                    } else {
                        composeHaptic.performHapticFeedback(HapticFeedbackType.LongPress)
                    }
                }
                HapticPreset.Reject -> {
                    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
                        view.performHapticFeedback(HapticFeedbackConstants.REJECT)
                    } else {
                        composeHaptic.performHapticFeedback(HapticFeedbackType.LongPress)
                    }
                }
            }
        }
    }
}

/**
 * Tactile spring press-scale micro-interaction (0.96f bounce + subtle haptic tap).
 */
@Composable
fun Modifier.pressBounce(
    pressedScale: Float = 0.96f,
    enableHaptic: Boolean = true,
): Modifier {
    var pressed by remember { mutableStateOf(false) }
    val view = LocalView.current
    val scale by animateFloatAsState(
        targetValue = if (pressed) pressedScale else 1f,
        animationSpec = spring(
            dampingRatio = Spring.DampingRatioMediumBouncy,
            stiffness = Spring.StiffnessMedium,
        ),
        label = "pressBounceScale",
    )
    return this
        .graphicsLayer {
            scaleX = scale
            scaleY = scale
        }
        .pointerInput(enableHaptic) {
            while (true) {
                awaitPointerEventScope {
                    awaitFirstDown(requireUnconsumed = false)
                    pressed = true
                    if (enableHaptic) {
                        view.performHapticFeedback(HapticFeedbackConstants.KEYBOARD_TAP)
                    }
                    waitForUpOrCancellation()
                    pressed = false
                }
            }
        }
}

/**
 * Subtle horizontal spring shake triggered whenever [triggerKey] increments (e.g., invalid input).
 */
@Composable
fun Modifier.shakeOnTrigger(triggerKey: Int): Modifier {
    val offsetX = remember { Animatable(0f) }
    LaunchedEffect(triggerKey) {
        if (triggerKey > 0) {
            for (target in floatArrayOf(-14f, 14f, -10f, 10f, -5f, 0f)) {
                offsetX.animateTo(
                    targetValue = target,
                    animationSpec = spring(stiffness = Spring.StiffnessHigh),
                )
            }
        }
    }
    return this.graphicsLayer { translationX = offsetX.value }
}
