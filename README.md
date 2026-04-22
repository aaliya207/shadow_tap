# Shadow Tap

> Tap Morse on a laptop now, then move the same idea into a compact, wearable hardware product later.

Shadow Tap is a personal communication prototype that starts as a laptop Morse tap messenger and grows into a small touch-based device in a makeup compact case.

## What It Does

- Morse input from a laptop touchpad or mouse
- Automatic message send after a pause
- Android receiver app with real notifications
- Optional sender location label shown with each message
- Local setup for testing, with a path toward hardware later

## Current Layout

- `morse_decoder.py` - laptop Morse sender and local relay server
- `android_receiver_app/` - Android receiver app project
- `android_receiver_app/app-debug.apk` - ready-to-install Android APK
- `morse_sender_config.json` - saved sender settings

## How It Works Today

```mermaid
flowchart LR
    A["Laptop touchpad"] --> B["Python Morse sender"]
    B --> C["Local relay server"]
    C --> D["Android receiver app"]
    D --> E["Notification on phone"]
```

1. You type Morse on the laptop.
2. The Python app decodes it into text.
3. After a short pause, it auto-sends the text.
4. The Android app polls the relay and shows a notification.

## Quick Start

### Laptop Sender

```powershell
python morse_decoder.py
```

### Android Receiver

- Install the APK from `android_receiver_app/app-debug.apk`
- Open the app
- Paste the laptop URL shown in the Python app
- Tap `Save URL`
- Tap `Start Receiver`

## Current Message Fields

Each message can include:

- `message`
- `location`
- `sent_at`

The location is a short label you choose, like:

- `home`
- `room`
- `Bangalore`
- `office`

## Hardware Direction

The long-term plan is to move this into a compact powder case with:

- a lid touch sensor
- a small microcontroller
- a battery
- a power switch
- a saved receiver target
- a phone app for setup and notifications

## Shopping List

See [SHOPPING_LIST.md](SHOPPING_LIST.md).

## GitHub Push

If this folder is a fresh local repo, the usual push flow is:

```powershell
git init
git add .
git commit -m "Initial Shadow Tap prototype"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/YOUR_REPO.git
git push -u origin main
```

If you already created the GitHub repo and just cloned it, you usually only need:

```powershell
git add .
git commit -m "Update Shadow Tap prototype"
git push
```

## Notes

- The Android app is a receiver, not the final compact hardware app.
- For personal use, a saved URL or private network address works fine.
- For a real product, we should eventually replace raw addresses with pairing and device IDs.

