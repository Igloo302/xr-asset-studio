package com.pico.contest.objectionxr.debug

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.content.pm.ApplicationInfo
import android.os.Handler
import android.os.Looper
import androidx.core.content.ContextCompat
import com.pico.contest.objectionxr.diorama.artifacts.reloadLivePreviewBundle

/**
 * Debug-only dynamic broadcast bus for studio hot-push reload events.
 * Release / non-debuggable builds never register a receiver.
 */
object LivePreviewReloadBus {
    const val ACTION_LIVE_RELOAD: String = "com.pico.contest.objectionxr.debug.LIVE_RELOAD"
    const val EXTRA_BUNDLE_ID: String = "bundleId"
    const val EXTRA_NONCE: String = "nonce"

    data class ReloadEvent(
        val bundleId: String,
        val nonce: String,
        val artifactId: String?,
    )

    private val mainHandler = Handler(Looper.getMainLooper())
    private var receiver: BroadcastReceiver? = null
    private val listeners = LinkedHashSet<(ReloadEvent) -> Unit>()

    @Synchronized
    fun ensureRegistered(context: Context) {
        if (!isDebuggable(context)) return
        if (receiver != null) return
        val appCtx = context.applicationContext
        val nextReceiver = object : BroadcastReceiver() {
            override fun onReceive(ctx: Context, intent: Intent) {
                if (intent.action != ACTION_LIVE_RELOAD) return
                val bundleId = intent.getStringExtra(EXTRA_BUNDLE_ID)?.trim().orEmpty()
                if (bundleId.isEmpty()) return
                val nonce = intent.getStringExtra(EXTRA_NONCE)?.trim().orEmpty()
                val artifactId = reloadLivePreviewBundle(ctx, bundleId, nonce)
                val event = ReloadEvent(bundleId = bundleId, nonce = nonce, artifactId = artifactId)
                mainHandler.post {
                    synchronized(this@LivePreviewReloadBus) {
                        listeners.forEach { listener -> listener(event) }
                    }
                }
            }
        }
        val filter = IntentFilter(ACTION_LIVE_RELOAD)
        ContextCompat.registerReceiver(
            appCtx,
            nextReceiver,
            filter,
            ContextCompat.RECEIVER_EXPORTED,
        )
        receiver = nextReceiver
    }

    @Synchronized
    fun subscribe(listener: (ReloadEvent) -> Unit): () -> Unit {
        listeners.add(listener)
        return {
            synchronized(this@LivePreviewReloadBus) {
                listeners.remove(listener)
            }
        }
    }

    private fun isDebuggable(context: Context): Boolean =
        (context.applicationInfo.flags and ApplicationInfo.FLAG_DEBUGGABLE) != 0
}