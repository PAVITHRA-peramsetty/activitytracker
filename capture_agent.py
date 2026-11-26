# ActivityTracker - capture agent (the desktop part).
# Every few seconds it: reads the active window title, checks if you are active
# or idle, takes a screenshot, and sends it to the local backend (port 8001).
#
# TEST ON YOUR OWN SCREEN ONLY. Stop it with Ctrl+C.
# Settings are read from capture_config.json in this folder (created on first run).

import base64
import ctypes
import io
import json
import os
import time
import urllib.request
from ctypes import wintypes

from PIL import ImageGrab

HERE = os.path.dirname(os.path.abspath(__file__))
CONFIG = os.path.join(HERE, "capture_config.json")

DEFAULTS = {
    "recruiter": "Me",
    "team": "default",
    "interval_seconds": 20,     # how often to capture
    "idle_after_seconds": 60,   # no input for this long = idle
    "backend": "http://127.0.0.1:8001/api/capture",
    "send_image": True,         # False = send only the window title, no picture
    "image_width": 1024,        # screenshots are shrunk to this width
}


def load_config():
    if not os.path.isfile(CONFIG):
        with open(CONFIG, "w") as f:
            json.dump(DEFAULTS, f, indent=2)
        print("Created capture_config.json - edit your name in it if you like.")
    with open(CONFIG) as f:
        cfg = json.load(f)
    for k, v in DEFAULTS.items():
        cfg.setdefault(k, v)
    return cfg


# ---- Windows helpers (no extra installs) --------------------------------
def active_window_title():
    try:
        user32 = ctypes.windll.user32
        hwnd = user32.GetForegroundWindow()
        length = user32.GetWindowTextLengthW(hwnd)
        buf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buf, length + 1)
        return buf.value
    except Exception:
        return ""


class LASTINPUTINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]


def idle_seconds():
    try:
        info = LASTINPUTINFO()
        info.cbSize = ctypes.sizeof(info)
        ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info))
        millis = ctypes.windll.kernel32.GetTickCount() - info.dwTime
        return millis / 1000.0
    except Exception:
        return 0.0


def grab_jpeg_b64(width):
    img = ImageGrab.grab()
    if img.width > width:
        h = int(img.height * width / img.width)
        img = img.resize((width, h))
    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="JPEG", quality=55)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def send(cfg, title, active, img_b64):
    payload = {
        "recruiter": cfg["recruiter"], "team": cfg["team"],
        "window_title": title, "url": "", "active": active,
    }
    if img_b64:
        payload["image_b64"] = img_b64
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(cfg["backend"], data=data,
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode("utf-8"))


def main():
    cfg = load_config()
    print("=" * 60)
    print("  ActivityTracker - capture agent")
    print("  Recruiter : %s   Team: %s" % (cfg["recruiter"], cfg["team"]))
    print("  Every %ss. Image sending: %s" % (cfg["interval_seconds"], cfg["send_image"]))
    print("  Backend   : %s" % cfg["backend"])
    print("  TEST ON YOUR OWN SCREEN ONLY.  Ctrl+C to stop.")
    print("=" * 60)
    while True:
        try:
            title = active_window_title()
            active = idle_seconds() < cfg["idle_after_seconds"]
            img = grab_jpeg_b64(cfg["image_width"]) if cfg["send_image"] else ""
            res = send(cfg, title, active, img)
            ins = res.get("insight", {})
            print("  %s | %-6s | %s -> %s (%s/5)" % (
                time.strftime("%H:%M:%S"),
                "active" if active else "idle",
                (title[:40] or "(no title)"),
                ins.get("activity", "?"), ins.get("score", "?")))
        except Exception as e:
            print("  send failed (is the backend running?):", e)
        time.sleep(cfg["interval_seconds"])


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nStopped.")
