package com.shadowtap.receiver

import android.Manifest
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import android.os.Bundle
import android.widget.ImageView
import android.widget.Button
import android.widget.EditText
import android.widget.TextView
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.ContextCompat

class MainActivity : AppCompatActivity() {

    private lateinit var urlInput: EditText
    private lateinit var statusText: TextView
    private lateinit var savedText: TextView
    private lateinit var qrImage: ImageView
    private lateinit var qrHint: TextView
    private lateinit var startButton: Button

    private var pendingStartAfterPermission = false

    private val notificationPermissionLauncher =
        registerForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
            if (granted && pendingStartAfterPermission) {
                pendingStartAfterPermission = false
                startReceiverService()
            } else if (pendingStartAfterPermission) {
                pendingStartAfterPermission = false
                statusText.text = "Notification permission is needed for alerts."
            }
        }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)

        urlInput = findViewById(R.id.input_server_url)
        statusText = findViewById(R.id.text_status)
        savedText = findViewById(R.id.text_saved_url)
        qrImage = findViewById(R.id.image_qr)
        qrHint = findViewById(R.id.text_qr_hint)
        startButton = findViewById(R.id.button_start)

        val saveButton: Button = findViewById(R.id.button_save)
        val stopButton: Button = findViewById(R.id.button_stop)

        val savedUrl = ReceiverPrefs.loadServerUrl(this)
        val initialUrl = if (savedUrl.isNotBlank()) savedUrl else "http://192.168.1.50:8000/"
        urlInput.setText(initialUrl)
        savedText.text = "Saved URL: ${if (savedUrl.isNotBlank()) savedUrl else "not saved yet"}"
        updateQrPreview(if (savedUrl.isNotBlank()) savedUrl else initialUrl)

        saveButton.setOnClickListener {
            saveCurrentUrl()
        }

        startButton.setOnClickListener {
            val url = saveCurrentUrl()
            if (url.isBlank()) {
                statusText.text = "Please enter a valid URL first."
                return@setOnClickListener
            }
            if (needsNotificationPermission() && !hasNotificationPermission()) {
                pendingStartAfterPermission = true
                notificationPermissionLauncher.launch(Manifest.permission.POST_NOTIFICATIONS)
                return@setOnClickListener
            }
            startReceiverService()
        }

        stopButton.setOnClickListener {
            stopService(Intent(this, MessagePollService::class.java))
            statusText.text = "Receiver stopped."
        }

        if (needsNotificationPermission() && !hasNotificationPermission()) {
            notificationPermissionLauncher.launch(Manifest.permission.POST_NOTIFICATIONS)
        }
    }

    private fun saveCurrentUrl(): String {
        val normalized = ReceiverPrefs.normalizeServerUrl(urlInput.text.toString())
        if (normalized.isBlank()) {
            statusText.text = "Enter a URL like http://192.168.1.50:8000/"
            return ""
        }

        ReceiverPrefs.saveServerUrl(this, normalized)
        urlInput.setText(normalized)
        savedText.text = "Saved URL: $normalized"
        statusText.text = "URL saved."
        updateQrPreview(normalized)
        return normalized
    }

    private fun startReceiverService() {
        val intent = Intent(this, MessagePollService::class.java)
        ContextCompat.startForegroundService(this, intent)
        statusText.text = "Receiver running and waiting for messages."
    }

    private fun needsNotificationPermission(): Boolean = Build.VERSION.SDK_INT >= 33

    private fun hasNotificationPermission(): Boolean {
        return if (Build.VERSION.SDK_INT >= 33) {
            ContextCompat.checkSelfPermission(
                this,
                Manifest.permission.POST_NOTIFICATIONS,
            ) == PackageManager.PERMISSION_GRANTED
        } else {
            true
        }
    }

    private fun updateQrPreview(url: String) {
        runCatching {
            qrImage.setImageBitmap(QrCodeUtils.createQrBitmap(url))
            qrHint.text = "Scan this QR code to copy the receiver URL quickly."
        }.onFailure {
            qrImage.setImageDrawable(null)
            qrHint.text = "QR preview could not be generated."
        }
    }
}
