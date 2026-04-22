import queue
import json
import socket
import threading
import time
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import tkinter as tk
from tkinter import font

from morse_code_map import MORSE_CODE
from pynput import mouse


CONFIG_PATH = Path(__file__).with_name("morse_sender_config.json")


RECEIVER_PAGE = """<!doctype html>
<html>
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Morse Receiver</title>
  <style>
    body { margin: 0; font-family: Arial, sans-serif; background: #0f1220; color: #e8eefc; }
    .wrap { max-width: 720px; margin: 0 auto; padding: 24px; }
    .card { background: #171b2e; border: 1px solid #2d3556; border-radius: 18px; padding: 20px; box-shadow: 0 12px 40px rgba(0,0,0,.28); }
    .title { font-size: 28px; font-weight: 800; color: #00ff88; margin: 0 0 8px; }
    .sub { color: #9aa7c7; margin: 0 0 18px; line-height: 1.45; }
    .msg { font-size: 24px; font-weight: 700; min-height: 64px; padding: 16px; border-radius: 14px; background: #0f1220; border: 1px dashed #3d476e; }
    .location { margin-top: 12px; color: #d8fff0; font-size: 16px; font-weight: 700; min-height: 24px; }
    .meta { margin-top: 12px; color: #93a2c7; font-size: 13px; display: flex; gap: 12px; flex-wrap: wrap; }
    .pill { background: #243055; border-radius: 999px; padding: 6px 10px; }
    button { border: 0; border-radius: 12px; padding: 12px 16px; font-weight: 700; margin-right: 8px; margin-top: 12px; }
    .primary { background: #00ff88; color: #08110d; }
    .secondary { background: #26304c; color: #e8eefc; }
  </style>
</head>
<body>
  <div class="wrap">
    <div class="card">
      <h1 class="title">Morse Receiver</h1>
      <p class="sub">Open this page on your phone. When the laptop sends a message, it will appear here immediately.</p>
      <div id="msg" class="msg">Waiting for message...</div>
      <div id="location" class="location"></div>
      <div class="meta">
        <div class="pill" id="status">Status: idle</div>
        <div class="pill" id="updated">Updated: --</div>
      </div>
      <button class="primary" id="notifyBtn">Enable notifications</button>
      <button class="secondary" id="testBtn">Test popup</button>
    </div>
  </div>
  <script>
    let lastSeq = -1;
    let notifyEnabled = false;

    async function poll() {
      try {
        const res = await fetch('/api/latest', { cache: 'no-store' });
        const data = await res.json();
        if (data.seq !== lastSeq) {
          lastSeq = data.seq;
          document.getElementById('msg').textContent = data.message || 'Waiting for message...';
          document.getElementById('location').textContent = data.location ? ('Location: ' + data.location) : '';
          document.getElementById('status').textContent = data.message ? 'Status: message received' : 'Status: idle';
          document.getElementById('updated').textContent = 'Updated: ' + (data.sent_at || '--');
          if (data.message) {
            if (notifyEnabled && 'Notification' in window && Notification.permission === 'granted') {
              new Notification('Morse message', { body: data.message });
            } else {
              alert(data.message);
            }
          }
        }
      } catch (err) {
        document.getElementById('status').textContent = 'Status: offline';
      }
    }

    document.getElementById('notifyBtn').addEventListener('click', async () => {
      if (!('Notification' in window)) {
        alert('Notifications are not supported in this browser.');
        return;
      }
      const perm = await Notification.requestPermission();
      notifyEnabled = perm === 'granted';
      alert(notifyEnabled ? 'Notifications enabled' : 'Notifications not enabled');
    });

    document.getElementById('testBtn').addEventListener('click', () => {
      alert('Receiver is ready');
    });

    poll();
    setInterval(poll, 700);
  </script>
</body>
</html>
"""


def get_local_ip():
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.connect(("8.8.8.8", 80))
        ip = sock.getsockname()[0]
        sock.close()
        return ip
    except OSError:
        return "127.0.0.1"


class RelayState:
    def __init__(self):
        self.lock = threading.Lock()
        self.message = ""
        self.location = ""
        self.seq = 0
        self.sent_at = ""

    def publish(self, message, location=""):
        with self.lock:
            self.seq += 1
            self.message = message
            self.location = location
            self.sent_at = time.strftime("%H:%M:%S")

    def snapshot(self):
        with self.lock:
            return {
                "seq": self.seq,
                "message": self.message,
                "location": self.location,
                "sent_at": self.sent_at,
            }


def make_relay_handler(state):
    class RelayHandler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/":
                body = RECEIVER_PAGE.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return

            if self.path == "/api/latest":
                payload = json.dumps(state.snapshot()).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
                return

            self.send_response(404)
            self.end_headers()

        def log_message(self, format, *args):
            return

    return RelayHandler


class RelayServer:
    def __init__(self, host="0.0.0.0", port=8000):
        self.state = RelayState()
        handler = make_relay_handler(self.state)
        self.server = ThreadingHTTPServer((host, port), handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    def start(self):
        self.thread.start()

    def publish(self, message, location=""):
        self.state.publish(message, location=location)

    def address(self):
        host, port = self.server.server_address
        if host in ("0.0.0.0", ""):
            host = get_local_ip()
        return f"http://{host}:{port}/"


class MorseTapMessenger:
    def __init__(self, root):
        self.root = root
        self.root.title("Morse Tap Messenger")
        self.root.geometry("720x560")
        self.root.configure(bg="#1a1a2e")

        # Keep the interaction simple for touchpads.
        self.DOUBLE_TAP_WINDOW = 0.34
        self.EVENT_DEBOUNCE = 0.04
        self.LETTER_GAP = 1.0
        self.WORD_GAP = 2.5
        self.AUTO_SEND_GAP = 5.0

        self.state_lock = threading.Lock()
        self.event_queue = queue.Queue()
        self.last_event_time = 0.0
        self.last_button_pressed = None

        self.current_pattern = ""
        self.decoded_message = ""
        self.last_tap_time = None
        self.tap_count = 0

        self.upgrade_active = False
        self.upgrade_timeout_id = None
        self.last_symbol_time = None
        self.last_auto_sent_message = ""
        self.saved_phone_url = self.load_phone_url()
        self.saved_location_label = self.load_location_label()
        self.relay = RelayServer()
        self.relay.start()

        self.setup_ui()
        self.process_event_queue()
        self.start_monitoring()
        self.start_mouse_listener()

    def setup_ui(self):
        title_font = font.Font(family="Arial", size=24, weight="bold")
        title = tk.Label(
            self.root,
            text="Morse Tap Messenger",
            font=title_font,
            bg="#1a1a2e",
            fg="#00ff88",
        )
        title.pack(pady=18)

        instructions = tk.Label(
            self.root,
            text=(
                "TOUCHPAD MORSE MODE\n"
                "Single tap = DOT (.)\n"
                "Second tap within window = DASH (-)\n"
                "Pause 1s = decode letter | Pause 2.5s = add space"
            ),
            font=("Arial", 12, "bold"),
            bg="#1a1a2e",
            fg="#cccccc",
            justify="center",
        )
        instructions.pack(pady=10)

        self.phone_url_label = tk.Label(
            self.root,
            text="Open on phone:",
            font=("Arial", 11, "bold"),
            bg="#1a1a2e",
            fg="#93a2c7",
        )
        self.phone_url_label.pack(pady=4)

        phone_url_frame = tk.Frame(self.root, bg="#1a1a2e")
        phone_url_frame.pack(pady=2)

        self.phone_url_var = tk.StringVar(value=self.saved_phone_url or self.relay.address())
        self.phone_url_entry = tk.Entry(
            phone_url_frame,
            textvariable=self.phone_url_var,
            width=42,
            font=("Arial", 11),
            bg="#0f1220",
            fg="#e8eefc",
            insertbackground="#e8eefc",
            relief="flat",
        )
        self.phone_url_entry.pack(side="left", padx=(0, 8))

        apply_url_btn = tk.Button(
            phone_url_frame,
            text="Apply",
            command=self.apply_phone_url,
            font=("Arial", 10, "bold"),
            bg="#26304c",
            fg="#e8eefc",
            relief="flat",
            padx=12,
            pady=6,
        )
        apply_url_btn.pack(side="left")

        tk.Label(
            self.root,
            text="Use your phone's Tailscale URL here when you are off the same Wi-Fi.",
            font=("Arial", 10),
            bg="#1a1a2e",
            fg="#666666",
        ).pack(pady=2)

        location_frame = tk.Frame(self.root, bg="#1a1a2e")
        location_frame.pack(pady=(10, 2))

        tk.Label(
            location_frame,
            text="Sender location label:",
            font=("Arial", 11, "bold"),
            bg="#1a1a2e",
            fg="#93a2c7",
        ).pack(side="left", padx=(0, 8))

        self.location_var = tk.StringVar(value=self.saved_location_label)
        self.location_entry = tk.Entry(
            location_frame,
            textvariable=self.location_var,
            width=36,
            font=("Arial", 11),
            bg="#0f1220",
            fg="#e8eefc",
            insertbackground="#e8eefc",
            relief="flat",
        )
        self.location_entry.pack(side="left", padx=(0, 8))

        save_location_btn = tk.Button(
            location_frame,
            text="Save",
            command=self.save_location_label,
            font=("Arial", 10, "bold"),
            bg="#26304c",
            fg="#e8eefc",
            relief="flat",
            padx=12,
            pady=6,
        )
        save_location_btn.pack(side="left")

        tk.Label(
            self.root,
            text="This can be a city, room, home name, or anything short that you want to appear with the message.",
            font=("Arial", 10),
            bg="#1a1a2e",
            fg="#666666",
        ).pack(pady=2)

        window_frame = tk.Frame(self.root, bg="#1a1a2e")
        window_frame.pack(pady=4)

        tk.Label(
            window_frame,
            text="Tap window:",
            font=("Arial", 11, "bold"),
            bg="#1a1a2e",
            fg="#888888",
        ).pack(side="left", padx=(0, 8))

        self.window_value_label = tk.Label(
            window_frame,
            text=f"{self.DOUBLE_TAP_WINDOW:.2f}s",
            font=("Arial", 11, "bold"),
            bg="#1a1a2e",
            fg="#00ff88",
        )
        self.window_value_label.pack(side="left")

        self.window_slider = tk.Scale(
            self.root,
            from_=0.18,
            to=0.50,
            resolution=0.01,
            orient="horizontal",
            length=360,
            showvalue=False,
            bg="#1a1a2e",
            fg="#cccccc",
            highlightthickness=0,
            troughcolor="#16213e",
            activebackground="#00ff88",
            command=self.on_window_change,
        )
        self.window_slider.set(self.DOUBLE_TAP_WINDOW)
        self.window_slider.pack(pady=4)

        self.status_frame = tk.Frame(
            self.root,
            bg="#16213e",
            height=120,
            highlightbackground="#00ff88",
            highlightthickness=3,
        )
        self.status_frame.pack(pady=18, padx=40, fill="x")
        self.status_frame.pack_propagate(False)

        self.status_label = tk.Label(
            self.status_frame,
            text="READY - TAP TOUCHPAD",
            font=("Arial", 20, "bold"),
            bg="#16213e",
            fg="#00ff88",
        )
        self.status_label.pack(expand=True)

        self.counter_label = tk.Label(
            self.root,
            text="Taps: 0",
            font=("Arial", 11),
            bg="#1a1a2e",
            fg="#888888",
        )
        self.counter_label.pack(pady=4)

        self.pattern_label = tk.Label(
            self.root,
            text="",
            font=("Courier", 18, "bold"),
            bg="#1a1a2e",
            fg="#ffaa00",
            width=20,
        )
        self.pattern_label.pack(pady=6)

        self.message_label = tk.Label(
            self.root,
            text="",
            font=("Arial", 20, "bold"),
            bg="#1a1a2e",
            fg="#00ff88",
            wraplength=650,
            justify="left",
        )
        self.message_label.pack(pady=8)

        clear_btn = tk.Button(
            self.root,
            text="Clear Message",
            command=self.clear_message,
            font=("Arial", 12, "bold"),
            bg="#e94560",
            fg="white",
            cursor="hand2",
            relief="flat",
            padx=25,
            pady=10,
        )
        clear_btn.pack(pady=14)

        send_btn = tk.Button(
            self.root,
            text="Send to Phone",
            command=self.send_to_phone,
            font=("Arial", 12, "bold"),
            bg="#00ff88",
            fg="#08110d",
            cursor="hand2",
            relief="flat",
            padx=25,
            pady=10,
        )
        send_btn.pack(pady=4)

    def start_mouse_listener(self):
        def on_click(x, y, button, pressed):
            if button != mouse.Button.left:
                return
            self.event_queue.put((pressed, time.perf_counter()))

        listener = mouse.Listener(on_click=on_click)
        listener.daemon = True
        listener.start()

    def load_phone_url(self):
        if not CONFIG_PATH.exists():
            return ""

        try:
            data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return ""

        value = str(data.get("phone_url", "")).strip()
        return value

    def load_location_label(self):
        if not CONFIG_PATH.exists():
            return ""

        try:
            data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return ""

        value = str(data.get("location_label", "")).strip()
        return value

    def save_settings(self, phone_url=None, location_label=None):
        data = {}
        if CONFIG_PATH.exists():
            try:
                data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                data = {}

        if phone_url is not None:
            data["phone_url"] = phone_url
        if location_label is not None:
            data["location_label"] = location_label

        try:
            CONFIG_PATH.write_text(
                json.dumps(data, indent=2),
                encoding="utf-8",
            )
        except OSError:
            pass

    def normalize_phone_url(self, url):
        value = url.strip()
        if not value:
            return ""
        if not value.startswith(("http://", "https://")):
            value = f"http://{value}"
        if not value.endswith("/"):
            value += "/"
        return value

    def apply_phone_url(self):
        url = self.normalize_phone_url(self.phone_url_var.get())
        if not url:
            self.status_label.config(text="Enter a phone URL")
            return

        self.phone_url_var.set(url)
        self.save_settings(phone_url=url)
        self.status_label.config(text="Phone URL saved")

    def save_location_label(self):
        label = self.location_var.get().strip()
        self.saved_location_label = label
        self.save_settings(location_label=label)
        self.status_label.config(text="Location label saved")

    def process_event_queue(self):
        while True:
            try:
                pressed, event_time = self.event_queue.get_nowait()
            except queue.Empty:
                break

            with self.state_lock:
                if (
                    self.last_button_pressed == pressed
                    and event_time - self.last_event_time < self.EVENT_DEBOUNCE
                ):
                    continue
                self.last_button_pressed = pressed
                self.last_event_time = event_time

            if pressed:
                self.on_press(event_time)

        self.root.after(10, self.process_event_queue)

    def on_press(self, event_time):
        with self.state_lock:
            if self.upgrade_active and self.last_symbol_time is not None:
                if event_time - self.last_symbol_time <= self.DOUBLE_TAP_WINDOW:
                    self.upgrade_active = False
                    if self.upgrade_timeout_id is not None:
                        try:
                            self.root.after_cancel(self.upgrade_timeout_id)
                        except tk.TclError:
                            pass
                        self.upgrade_timeout_id = None
                    self._upgrade_last_dot_to_dash_locked(event_time)
                    return

            self._append_dot_locked(event_time)
            self.upgrade_active = True
            self.last_symbol_time = event_time
            if self.upgrade_timeout_id is not None:
                try:
                    self.root.after_cancel(self.upgrade_timeout_id)
                except tk.TclError:
                    pass
            self.upgrade_timeout_id = self.root.after(
                int(self.DOUBLE_TAP_WINDOW * 1000), self.close_upgrade_window
            )

        self.root.after(0, lambda: self.status_frame.configure(bg="#ffaa00"))
        self.root.after(
            0,
            lambda: self.status_label.configure(
                bg="#ffaa00", fg="#000000", text="TAPPING..."
            ),
        )

    def _append_dot_locked(self, event_time):
        self.current_pattern += "."
        self.tap_count += 1
        self.last_tap_time = event_time
        pattern_text = self.current_pattern
        tap_count = self.tap_count

        self.root.after(
            0,
            lambda: self.counter_label.config(text=f"Taps: {tap_count} | Added: DOT"),
        )
        self.root.after(0, lambda: self.pattern_label.config(text=pattern_text))
        self.root.after(0, lambda: self.status_frame.configure(bg="#16213e"))
        self.root.after(
            0,
            lambda: self.status_label.configure(
                bg="#16213e", fg="#00ff88", text="Added: DOT (.)"
            ),
        )

    def _upgrade_last_dot_to_dash_locked(self, event_time):
        if not self.current_pattern.endswith("."):
            return

        self.current_pattern = self.current_pattern[:-1] + "-"
        self.last_tap_time = event_time
        pattern_text = self.current_pattern

        self.root.after(
            0,
            lambda: self.counter_label.config(text=f"Taps: {self.tap_count} | Upgraded: DASH"),
        )
        self.root.after(0, lambda: self.pattern_label.config(text=pattern_text))
        self.root.after(0, lambda: self.status_frame.configure(bg="#16213e"))
        self.root.after(
            0,
            lambda: self.status_label.configure(
                bg="#16213e", fg="#00ff88", text="Upgraded to DASH (-)"
            ),
        )

    def close_upgrade_window(self):
        with self.state_lock:
            self.upgrade_active = False
            self.upgrade_timeout_id = None

    def on_window_change(self, value):
        window = float(value)
        with self.state_lock:
            self.DOUBLE_TAP_WINDOW = window
        self.window_value_label.config(text=f"{window:.2f}s")

    def start_monitoring(self):
        self.check_gaps()
        self.root.after(100, self.start_monitoring)

    def check_gaps(self):
        with self.state_lock:
            last_tap_time = self.last_tap_time
            current_pattern = self.current_pattern
            decoded_message = self.decoded_message

        if last_tap_time is None:
            return

        time_since_tap = time.perf_counter() - last_tap_time

        if current_pattern and time_since_tap >= self.LETTER_GAP:
            letter = MORSE_CODE.get(current_pattern, "?")
            with self.state_lock:
                self.decoded_message += letter
                self.current_pattern = ""
                self.last_tap_time = time.perf_counter()
                decoded_message = self.decoded_message

            self.message_label.config(text=decoded_message)
            self.pattern_label.config(text="")
            self.status_label.config(text=f"Decoded: {letter}")

        elif not current_pattern and decoded_message and time_since_tap >= self.WORD_GAP:
            if not decoded_message.endswith(" "):
                with self.state_lock:
                    self.decoded_message += " "
                    self.last_tap_time = time.perf_counter()
                    decoded_message = self.decoded_message

                self.message_label.config(text=decoded_message)
                self.status_label.config(text="SPACE ADDED")

        with self.state_lock:
            should_auto_send = (
                not self.current_pattern
                and self.decoded_message.strip()
                and self.decoded_message.strip() != self.last_auto_sent_message
                and self.last_tap_time is not None
                and (time.perf_counter() - self.last_tap_time) >= self.AUTO_SEND_GAP
            )

        if should_auto_send:
            self.auto_send_to_phone()

    def clear_message(self):
        with self.state_lock:
            self.decoded_message = ""
            self.current_pattern = ""
            self.tap_count = 0
            self.last_tap_time = None
            self.last_event_time = 0.0
            self.last_button_pressed = None
            self.upgrade_active = False
            self.last_symbol_time = None
            self.last_auto_sent_message = ""
            if self.upgrade_timeout_id is not None:
                try:
                    self.root.after_cancel(self.upgrade_timeout_id)
                except tk.TclError:
                    pass
                self.upgrade_timeout_id = None

        self.message_label.config(text="")
        self.pattern_label.config(text="")
        self.counter_label.config(text="Taps: 0")
        self.status_label.config(text="READY - TAP TOUCHPAD")

    def send_to_phone(self):
        self.auto_send_to_phone(force_manual=True)

    def auto_send_to_phone(self, force_manual=False):
        message = self.decoded_message.strip()
        if not message:
            if force_manual:
                self.status_label.config(text="Nothing to send")
            return

        with self.state_lock:
            if not force_manual and message == self.last_auto_sent_message:
                return
            self.last_auto_sent_message = message

        location = self.location_var.get().strip()
        self.relay.publish(message, location=location)
        if force_manual:
            self.status_label.config(text="Sent to phone")
            self.counter_label.config(text=f"Sent: {message}")
        else:
            self.status_label.config(text="Auto-sent to phone")
            self.counter_label.config(text=f"Auto-sent: {message}")


def main():
    root = tk.Tk()
    MorseTapMessenger(root)
    root.mainloop()


if __name__ == "__main__":
    main()
