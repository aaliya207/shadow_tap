package com.shadowtap.receiver

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.os.Build
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat

object NotificationUtils {
    const val SERVICE_CHANNEL_ID = "morse_receiver_service"
    const val MESSAGE_CHANNEL_ID = "morse_receiver_messages"
    const val SERVICE_NOTIFICATION_ID = 1001
    const val MESSAGE_NOTIFICATION_ID = 1002

    fun ensureChannels(context: Context) {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.O) return

        val manager = context.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager

        val serviceChannel = NotificationChannel(
            SERVICE_CHANNEL_ID,
            "Morse Receiver Service",
            NotificationManager.IMPORTANCE_LOW,
        ).apply {
            description = "Keeps the receiver connected"
        }

        val messageChannel = NotificationChannel(
            MESSAGE_CHANNEL_ID,
            "Morse Messages",
            NotificationManager.IMPORTANCE_HIGH,
        ).apply {
            description = "Incoming Morse messages"
        }

        manager.createNotificationChannel(serviceChannel)
        manager.createNotificationChannel(messageChannel)
    }

    fun buildServiceNotification(context: Context, content: String): Notification {
        val intent = Intent(context, MainActivity::class.java)
        val pendingIntent = PendingIntent.getActivity(
            context,
            0,
            intent,
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT,
        )

        return NotificationCompat.Builder(context, SERVICE_CHANNEL_ID)
            .setSmallIcon(android.R.drawable.stat_notify_sync)
            .setContentTitle("Morse Receiver running")
            .setContentText(content)
            .setStyle(NotificationCompat.BigTextStyle().bigText(content))
            .setContentIntent(pendingIntent)
            .setOngoing(true)
            .setPriority(NotificationCompat.PRIORITY_LOW)
            .build()
    }

    fun showMessageNotification(context: Context, message: String, location: String, sentAt: String) {
        val intent = Intent(context, MainActivity::class.java)
        val pendingIntent = PendingIntent.getActivity(
            context,
            1,
            intent,
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT,
        )

        val subtitle = when {
            location.isNotBlank() && sentAt.isNotBlank() -> "From $location • Sent at $sentAt"
            location.isNotBlank() -> "From $location"
            sentAt.isNotBlank() -> "Sent at $sentAt"
            else -> ""
        }

        val notification = NotificationCompat.Builder(context, MESSAGE_CHANNEL_ID)
            .setSmallIcon(android.R.drawable.stat_notify_chat)
            .setContentTitle("Morse message")
            .setContentText(message)
            .setStyle(NotificationCompat.BigTextStyle().bigText(message))
            .setSubText(if (subtitle.isNotBlank()) subtitle else null)
            .setContentIntent(pendingIntent)
            .setAutoCancel(true)
            .setPriority(NotificationCompat.PRIORITY_HIGH)
            .build()

        NotificationManagerCompat.from(context).notify(MESSAGE_NOTIFICATION_ID, notification)
    }
}
