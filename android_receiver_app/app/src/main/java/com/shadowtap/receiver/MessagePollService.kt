package com.shadowtap.receiver

import android.app.Service
import android.content.Intent
import android.os.IBinder
import androidx.core.app.NotificationManagerCompat
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.isActive
import org.json.JSONObject
import java.io.BufferedReader
import java.io.InputStreamReader
import java.net.HttpURLConnection
import java.net.URL

data class LatestMessage(
    val seq: Int,
    val message: String,
    val location: String,
    val sentAt: String,
)

class MessagePollService : Service() {

    private val serviceScope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
    private var pollJob: Job? = null
    private var lastSeq = -1

    override fun onCreate() {
        super.onCreate()
        NotificationUtils.ensureChannels(this)
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        val serverUrl = ReceiverPrefs.normalizeServerUrl(ReceiverPrefs.loadServerUrl(this))
        if (serverUrl.isBlank()) {
            startForeground(
                NotificationUtils.SERVICE_NOTIFICATION_ID,
                NotificationUtils.buildServiceNotification(
                    this,
                    "Save the laptop URL in the app first.",
                ),
            )
            stopSelf()
            return START_NOT_STICKY
        }

        startForeground(
            NotificationUtils.SERVICE_NOTIFICATION_ID,
            NotificationUtils.buildServiceNotification(
                this,
                "Listening at $serverUrl",
            ),
        )

        pollJob?.cancel()
        pollJob = serviceScope.launch {
            pollLoop(serverUrl)
        }

        return START_STICKY
    }

    private suspend fun pollLoop(serverUrl: String) {
        while (currentCoroutineContext().isActive) {
            try {
                val latest = fetchLatest(serverUrl)
                if (latest.seq > lastSeq && latest.message.isNotBlank()) {
                    lastSeq = latest.seq
                    NotificationUtils.showMessageNotification(
                        this@MessagePollService,
                        latest.message,
                        latest.location,
                        latest.sentAt,
                    )
                }
            } catch (_: Exception) {
                NotificationManagerCompat.from(this@MessagePollService).notify(
                    NotificationUtils.SERVICE_NOTIFICATION_ID,
                    NotificationUtils.buildServiceNotification(
                        this@MessagePollService,
                        "Waiting for laptop connection...",
                    ),
                )
            }

            delay(700)
        }
    }

    private fun fetchLatest(serverUrl: String): LatestMessage {
        val connection = URL(serverUrl + "api/latest").openConnection() as HttpURLConnection
        connection.requestMethod = "GET"
        connection.connectTimeout = 4000
        connection.readTimeout = 4000
        connection.setRequestProperty("Cache-Control", "no-store")

        val body = connection.inputStream.use { input ->
            BufferedReader(InputStreamReader(input)).readText()
        }

        connection.disconnect()

        val json = JSONObject(body)
        return LatestMessage(
            seq = json.optInt("seq", -1),
            message = json.optString("message", ""),
            location = json.optString("location", ""),
            sentAt = json.optString("sent_at", ""),
        )
    }

    override fun onDestroy() {
        pollJob?.cancel()
        serviceScope.cancel()
        stopForeground(STOP_FOREGROUND_REMOVE)
        super.onDestroy()
    }

    override fun onBind(intent: Intent?): IBinder? = null
}
