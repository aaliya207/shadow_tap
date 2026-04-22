package com.shadowtap.receiver

import android.content.Context

object ReceiverPrefs {
    private const val PREFS_NAME = "morse_receiver_prefs"
    private const val KEY_SERVER_URL = "server_url"

    fun loadServerUrl(context: Context): String {
        return context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
            .getString(KEY_SERVER_URL, "") ?: ""
    }

    fun saveServerUrl(context: Context, url: String) {
        context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
            .edit()
            .putString(KEY_SERVER_URL, url)
            .apply()
    }

    fun normalizeServerUrl(input: String): String {
        val value = input.trim()
        if (value.isBlank()) return ""

        var normalized = value
        if (!normalized.startsWith("http://") && !normalized.startsWith("https://")) {
            normalized = "http://$normalized"
        }
        if (!normalized.endsWith("/")) {
            normalized += "/"
        }
        return normalized
    }
}
