package com.aibridge.showcase.ui.theme

import androidx.compose.animation.core.Spring
import androidx.compose.animation.core.SpringSpec
import androidx.compose.animation.core.spring
import androidx.compose.ui.unit.dp

/**
 * Material 3 Expressive-inspired physics motion & shape tokens for cohesive visual polish.
 */
object ExpressiveMotion {
    fun <T> spatialFast(): SpringSpec<T> = spring(
        dampingRatio = 0.8f,
        stiffness = 700f,
    )

    fun <T> spatialDefault(): SpringSpec<T> = spring(
        dampingRatio = 0.75f,
        stiffness = 380f,
    )

    fun <T> spatialBouncy(): SpringSpec<T> = spring(
        dampingRatio = Spring.DampingRatioMediumBouncy,
        stiffness = Spring.StiffnessMediumLow,
    )

    fun <T> effectsFast(): SpringSpec<T> = spring(
        dampingRatio = Spring.DampingRatioNoBouncy,
        stiffness = 1200f,
    )
}

object ExpressiveShapeTokens {
    val RadiusCard = 24.dp
    val RadiusSheet = 28.dp
    val RadiusButton = 18.dp
    val RadiusPill = 999.dp
}
