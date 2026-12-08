package com.aibridge.showcase.feature.home

import androidx.lifecycle.ViewModel
import kotlinx.collections.immutable.ImmutableList
import kotlinx.collections.immutable.persistentListOf
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update

data class ShowcaseUiState(
    val selectedTab: Int = 0,
    val count: Int = 0,
    val shakeCounter: Int = 0,
    val shaderProgress: Float = 0.76f,
    val muted: Boolean = false,
    val lastEvent: String = "Tap any card to feel spring micro-motion, haptics & micro-SFX",
    val editionBadges: ImmutableList<String> = persistentListOf(
        "Virtual · 0 Phone + 1-2s VM Snapshots",
        "Lite · Locked-BL USB / Wi-Fi + OEM Fallback",
        "Root · 17 KB Magisk/KSU Module",
        "Kernel · 0.14 ms RTT + 0.43 ms CoW Rollback",
    ),
)

class HomeViewModel : ViewModel() {
    private val _uiState = MutableStateFlow(ShowcaseUiState())
    val uiState: StateFlow<ShowcaseUiState> = _uiState.asStateFlow()

    fun onSelectTab(index: Int) {
        _uiState.update { it.copy(selectedTab = index.coerceIn(0, 3)) }
    }

    fun onIncrement() {
        _uiState.update { it.copy(count = it.count + 1, lastEvent = "Spring bounce + Confirm haptic + SFX") }
    }

    fun onReset() {
        _uiState.update { it.copy(count = 0, lastEvent = "Counter reset cleanly") }
    }

    fun onTriggerShake() {
        _uiState.update { it.copy(shakeCounter = it.shakeCounter + 1, lastEvent = "Micro-shake + Reject haptic triggered") }
    }

    fun onProgressChange(value: Float) {
        _uiState.update { it.copy(shaderProgress = value.coerceIn(0.05f, 1f)) }
    }

    fun onToggleMute(muted: Boolean) {
        _uiState.update { it.copy(muted = muted, lastEvent = if (muted) "Micro-SFX muted" else "Micro-SFX enabled") }
    }

    fun onLogEvent(msg: String) {
        _uiState.update { it.copy(lastEvent = msg) }
    }
}
