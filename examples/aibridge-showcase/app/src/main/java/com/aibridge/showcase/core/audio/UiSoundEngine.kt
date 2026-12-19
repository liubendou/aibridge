package com.aibridge.showcase.core.audio

import android.content.Context
import android.media.AudioAttributes
import android.media.SoundPool
import androidx.annotation.RawRes
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.remember
import androidx.compose.ui.platform.LocalContext

/**
 * Lifecycle-safe micro-SFX audio engine built on SoundPool (USAGE_ASSISTANCE_SONIFICATION).
 * Always pair with [rememberUiSoundEngine] or call [release] in onCleared/onDestroy.
 */
class UiSoundEngine(
    context: Context,
    maxStreams: Int = 4,
) {
    private val appContext: Context = context.applicationContext
    private val stateLock = Any()
    private val soundPool: SoundPool = SoundPool.Builder()
        .setMaxStreams(maxStreams)
        .setAudioAttributes(
            AudioAttributes.Builder()
                .setUsage(AudioAttributes.USAGE_ASSISTANCE_SONIFICATION)
                .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION)
                .build(),
        )
        .build()

    private val loadedIds = HashMap<Int, Int>()
    private val readyIds = HashSet<Int>()
    private val pendingPlay = HashMap<Int, Pair<Float, Float>>()

    @Volatile
    var muted: Boolean = false

    @Volatile
    private var released: Boolean = false

    init {
        soundPool.setOnLoadCompleteListener { pool, sampleId, status ->
            if (status != 0 || released) return@setOnLoadCompleteListener
            val pending = synchronized(stateLock) {
                if (released) return@setOnLoadCompleteListener
                readyIds.add(sampleId)
                pendingPlay.remove(sampleId)
            }
            if (pending != null && !muted) {
                pool.play(sampleId, pending.first, pending.first, 1, 0, pending.second)
            }
        }
    }

    fun preload(@RawRes resId: Int) {
        if (released) return
        synchronized(stateLock) {
            if (!released && !loadedIds.containsKey(resId)) {
                loadedIds[resId] = soundPool.load(appContext, resId, 1)
            }
        }
    }

    fun play(@RawRes resId: Int, volume: Float = 0.7f, rate: Float = 1.0f) {
        if (muted || released) return
        val clampedVol = volume.coerceIn(0f, 1f)
        val clampedRate = rate.coerceIn(0.5f, 2.0f)
        val readySampleId = synchronized(stateLock) {
            if (released) return
            val sid = loadedIds[resId]
            if (sid != null && readyIds.contains(sid)) {
                sid
            } else {
                val newId = sid ?: soundPool.load(appContext, resId, 1).also {
                    loadedIds[resId] = it
                }
                pendingPlay[newId] = clampedVol to clampedRate
                null
            }
        }
        if (readySampleId != null) {
            soundPool.play(readySampleId, clampedVol, clampedVol, 1, 0, clampedRate)
        }
    }

    fun release() {
        synchronized(stateLock) {
            if (released) return
            released = true
            loadedIds.clear()
            readyIds.clear()
            pendingPlay.clear()
        }
        soundPool.release()
    }
}

@Composable
fun rememberUiSoundEngine(): UiSoundEngine {
    val appContext = LocalContext.current.applicationContext
    val engine = remember(appContext) { UiSoundEngine(appContext) }
    DisposableEffect(engine) {
        onDispose { engine.release() }
    }
    return engine
}
