package com.aibridge.showcase.feature.home

import androidx.compose.animation.AnimatedContent
import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.tween
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.CenterAlignedTopAppBar
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilledTonalButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Slider
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import com.aibridge.showcase.R
import com.aibridge.showcase.core.audio.UiSoundEngine
import com.aibridge.showcase.core.audio.rememberUiSoundEngine
import com.aibridge.showcase.ui.fx.auroraMeshBackground
import com.aibridge.showcase.ui.fx.frostedGrainOverlay
import com.aibridge.showcase.ui.fx.liquidGlowBorder
import com.aibridge.showcase.ui.fx.liquidProgressFill
import com.aibridge.showcase.ui.fx.tactileRippleOverlay
import com.aibridge.showcase.ui.motion.HapticPreset
import com.aibridge.showcase.ui.motion.pressBounce
import com.aibridge.showcase.ui.motion.rememberHapticTrigger
import com.aibridge.showcase.ui.motion.shakeOnTrigger
import com.aibridge.showcase.ui.theme.ExpressiveShapeTokens
import kotlinx.coroutines.launch

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun HomeScreen(
    appName: String,
    viewModel: HomeViewModel = viewModel(),
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()
    val haptic = rememberHapticTrigger()
    val soundEngine = rememberUiSoundEngine()

    LaunchedEffect(soundEngine) {
        soundEngine.preload(R.raw.sfx_tap)
        soundEngine.preload(R.raw.sfx_toggle)
        soundEngine.preload(R.raw.sfx_pop)
        soundEngine.preload(R.raw.sfx_confirm)
        soundEngine.preload(R.raw.sfx_success)
        soundEngine.preload(R.raw.sfx_error)
    }
    LaunchedEffect(state.muted) {
        soundEngine.muted = state.muted
    }

    val tabs = listOf("Micro-UX", "Audio SFX", "AGSL FX", "Arsenal")

    Box(modifier = Modifier.fillMaxSize().auroraMeshBackground()) {
        Scaffold(
            modifier = Modifier.fillMaxSize(),
            containerColor = Color.Transparent,
            topBar = {
                CenterAlignedTopAppBar(
                    title = { Text(appName, fontWeight = FontWeight.Bold) },
                    colors = TopAppBarDefaults.topAppBarColors(
                        containerColor = Color.White.copy(alpha = 0.72f),
                    ),
                )
            },
            bottomBar = {
                NavigationBar(containerColor = Color.White.copy(alpha = 0.88f)) {
                    tabs.forEachIndexed { idx, label ->
                        NavigationBarItem(
                            selected = state.selectedTab == idx,
                            onClick = {
                                haptic(HapticPreset.Tick)
                                soundEngine.play(R.raw.sfx_tap, volume = 0.45f)
                                viewModel.onSelectTab(idx)
                            },
                            icon = { Text(text = "${idx + 1}", fontWeight = FontWeight.Bold) },
                            label = { Text(label) },
                        )
                    }
                }
            },
        ) { innerPadding ->
            Column(
                modifier = Modifier
                    .fillMaxSize()
                    .padding(innerPadding)
                    .padding(horizontal = 20.dp, vertical = 12.dp)
                    .verticalScroll(rememberScrollState()),
                verticalArrangement = Arrangement.spacedBy(16.dp),
            ) {
                Card(
                    shape = RoundedCornerShape(ExpressiveShapeTokens.RadiusCard),
                    colors = CardDefaults.cardColors(containerColor = Color.White.copy(alpha = 0.90f)),
                    modifier = Modifier
                        .fillMaxWidth()
                        .liquidGlowBorder(cornerRadius = ExpressiveShapeTokens.RadiusCard),
                ) {
                    Column(modifier = Modifier.padding(16.dp)) {
                        Text("AIBridge v3.3.0 Live Studio", style = MaterialTheme.typography.labelLarge, color = Color(0xFF0071E3))
                        Spacer(Modifier.height(4.dp))
                        Text(state.lastEvent, style = MaterialTheme.typography.bodyMedium)
                    }
                }

                AnimatedContent(targetState = state.selectedTab, label = "tabSwitch") { tab ->
                    when (tab) {
                        0 -> MicroUxSection(state, haptic, soundEngine, viewModel)
                        1 -> AudioSfxSection(state, haptic, soundEngine, viewModel)
                        2 -> AgslShaderSection(state, haptic, soundEngine, viewModel)
                        else -> ArsenalSummarySection(state)
                    }
                }
            }
        }
    }
}

@Composable
private fun MicroUxSection(
    state: ShowcaseUiState,
    haptic: (HapticPreset) -> Unit,
    soundEngine: UiSoundEngine,
    viewModel: HomeViewModel,
) {
    Column(verticalArrangement = Arrangement.spacedBy(14.dp)) {
        Card(
            shape = RoundedCornerShape(ExpressiveShapeTokens.RadiusCard),
            colors = CardDefaults.cardColors(containerColor = Color.White.copy(alpha = 0.92f)),
            modifier = Modifier
                .fillMaxWidth()
                .shakeOnTrigger(state.shakeCounter),
        ) {
            Column(
                modifier = Modifier.fillMaxWidth().padding(24.dp),
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.spacedBy(10.dp),
            ) {
                Text("${state.count}", style = MaterialTheme.typography.displayMedium, fontWeight = FontWeight.Black)
                Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    Button(
                        modifier = Modifier.pressBounce(),
                        onClick = {
                            haptic(HapticPreset.Confirm)
                            soundEngine.play(R.raw.sfx_confirm)
                            viewModel.onIncrement()
                        },
                    ) { Text("Bounce +1") }
                    OutlinedButton(
                        modifier = Modifier.pressBounce(enableHaptic = false),
                        onClick = {
                            haptic(HapticPreset.Reject)
                            soundEngine.play(R.raw.sfx_error)
                            viewModel.onTriggerShake()
                        },
                    ) { Text("Error Shake") }
                    FilledTonalButton(
                        modifier = Modifier.pressBounce(enableHaptic = false),
                        onClick = {
                            haptic(HapticPreset.Tick)
                            soundEngine.play(R.raw.sfx_toggle)
                            viewModel.onReset()
                        },
                    ) { Text("Reset") }
                }
            }
        }
    }
}

@Composable
private fun AudioSfxSection(
    state: ShowcaseUiState,
    haptic: (HapticPreset) -> Unit,
    soundEngine: UiSoundEngine,
    viewModel: HomeViewModel,
) {
    val pads = listOf(
        Triple("Tap Click", R.raw.sfx_tap, HapticPreset.Tap),
        Triple("Switch Toggle", R.raw.sfx_toggle, HapticPreset.Tick),
        Triple("Bubble Pop", R.raw.sfx_pop, HapticPreset.Tap),
        Triple("Confirm Chime", R.raw.sfx_confirm, HapticPreset.Confirm),
        Triple("Success Triad", R.raw.sfx_success, HapticPreset.Confirm),
        Triple("Error Thud", R.raw.sfx_error, HapticPreset.Reject),
    )
    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Card(
            shape = RoundedCornerShape(ExpressiveShapeTokens.RadiusCard),
            colors = CardDefaults.cardColors(containerColor = Color.White.copy(alpha = 0.92f)),
            modifier = Modifier.fillMaxWidth(),
        ) {
            Row(
                modifier = Modifier.fillMaxWidth().padding(horizontal = 20.dp, vertical = 14.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.SpaceBetween,
            ) {
                Text("Mute Micro-SFX Engine", fontWeight = FontWeight.SemiBold)
                Switch(checked = state.muted, onCheckedChange = viewModel::onToggleMute)
            }
        }
        pads.chunked(2).forEach { pair ->
            Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                pair.forEach { (label, rawId, preset) ->
                    Card(
                        shape = RoundedCornerShape(20.dp),
                        colors = CardDefaults.cardColors(containerColor = Color.White.copy(alpha = 0.94f)),
                        modifier = Modifier
                            .weight(1f)
                            .pressBounce(enableHaptic = false)
                            .clickable {
                                haptic(preset)
                                soundEngine.play(rawId)
                                viewModel.onLogEvent("Played royalty-free WAV: $label")
                            },
                    ) {
                        Box(modifier = Modifier.fillMaxWidth().padding(vertical = 20.dp), contentAlignment = Alignment.Center) {
                            Text(label, fontWeight = FontWeight.Bold)
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun AgslShaderSection(
    state: ShowcaseUiState,
    haptic: (HapticPreset) -> Unit,
    soundEngine: UiSoundEngine,
    viewModel: HomeViewModel,
) {
    val scope = rememberCoroutineScope()
    var rippleCenter by remember { mutableStateOf(Offset.Zero) }
    val rippleProgress = remember { Animatable(0f) }

    Column(verticalArrangement = Arrangement.spacedBy(14.dp)) {
        Box(
            modifier = Modifier
                .fillMaxWidth()
                .height(150.dp)
                .clip(RoundedCornerShape(ExpressiveShapeTokens.RadiusCard))
                .background(Color.White.copy(alpha = 0.85f))
                .frostedGrainOverlay(0.05f)
                .liquidGlowBorder(cornerRadius = ExpressiveShapeTokens.RadiusCard, strokeWidth = 2.5.dp)
                .tactileRippleOverlay(center = rippleCenter, progress = rippleProgress.value)
                .pointerInput(Unit) {
                    detectTapGestures { offset ->
                        rippleCenter = offset
                        haptic(HapticPreset.Tap)
                        soundEngine.play(R.raw.sfx_pop)
                        viewModel.onLogEvent("AGSL tactileRippleOverlay fired at (${offset.x.toInt()}, ${offset.y.toInt()})")
                        scope.launch {
                            rippleProgress.snapTo(0f)
                            rippleProgress.animateTo(1f, tween(650))
                        }
                    }
                },
            contentAlignment = Alignment.Center,
        ) {
            Text("Tap Anywhere for AGSL Ripple + Grain + Liquid Border", fontWeight = FontWeight.Bold)
        }

        Card(
            shape = RoundedCornerShape(ExpressiveShapeTokens.RadiusCard),
            colors = CardDefaults.cardColors(containerColor = Color.White.copy(alpha = 0.92f)),
            modifier = Modifier.fillMaxWidth(),
        ) {
            Column(modifier = Modifier.padding(20.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                Text("AGSL Liquid Progress: ${(state.shaderProgress * 100).toInt()}%", fontWeight = FontWeight.Bold)
                Box(
                    modifier = Modifier
                        .fillMaxWidth()
                        .height(22.dp)
                        .clip(RoundedCornerShape(ExpressiveShapeTokens.RadiusPill))
                        .background(Color(0xFFE2E8F0))
                        .liquidProgressFill(progress = state.shaderProgress),
                )
                Slider(
                    value = state.shaderProgress,
                    onValueChange = viewModel::onProgressChange,
                    valueRange = 0.05f..1f,
                )
            }
        }
    }
}

@Composable
private fun ArsenalSummarySection(state: ShowcaseUiState) {
    Card(
        shape = RoundedCornerShape(ExpressiveShapeTokens.RadiusCard),
        colors = CardDefaults.cardColors(containerColor = Color.White.copy(alpha = 0.92f)),
        modifier = Modifier.fillMaxWidth(),
    ) {
        Column(modifier = Modifier.padding(20.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            Text("AIBridge v3.3.0 · 36 MCP Tools · 112 OSS Libs", fontWeight = FontWeight.Black, style = MaterialTheme.typography.titleMedium)
            Text("Audited 100/100 (24-Point Security/Perf/Audio + 16KB ELF64)", color = Color(0xFF047857), fontWeight = FontWeight.SemiBold)
            state.editionBadges.forEach { badge ->
                Text("• $badge", style = MaterialTheme.typography.bodyMedium)
            }
        }
    }
}
