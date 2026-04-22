# Morse Receiver Android App

This is the phone receiver for the Morse sender running on your laptop.

What it does:
- asks for the laptop/server URL
- keeps a background foreground service running
- polls the laptop for new messages
- shows a real Android notification when a new message arrives

How to use:
1. Open this folder in Android Studio.
2. Wait for Gradle sync to finish.
3. Install the app on your Android phone.
4. On the phone, enter the laptop URL shown by the Python app, for example:
   - `http://192.168.1.50:8000/`
   - `http://100.x.x.x:8000/` if you use Tailscale
5. Tap `Save URL`.
6. Tap `Start Receiver`.
7. Allow notifications if Android asks.

Notes:
- This is a personal-use receiver, not a cloud service.
- The phone and laptop should point to the same relay URL.
- The Python app should be running on the laptop before the phone starts listening.
