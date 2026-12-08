package com.aibridge.showcase

import com.aibridge.showcase.feature.home.HomeViewModel
import org.junit.Assert.assertEquals
import org.junit.Test

class HomeViewModelTest {
    @Test
    fun incrementAndResetWork() {
        val vm = HomeViewModel()
        assertEquals(0, vm.uiState.value.count)
        vm.onIncrement()
        assertEquals(1, vm.uiState.value.count)
        vm.onReset()
        assertEquals(0, vm.uiState.value.count)
    }
}
