"""Shared pieces of VELTHON Desktop: settings, themes, apps, folders, gold icons, weather."""
import hashlib
import json
import os
import shutil
import subprocess
import threading
import time
import urllib.request

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk  # noqa: E402

HOME = os.path.expanduser("~")
CONF_DIR = os.path.join(HOME, ".config", "velthon")
CACHE = os.path.join(HOME, ".cache", "velthon")
SHARE = "/usr/share/velthon"
os.makedirs(CONF_DIR, exist_ok=True)
os.makedirs(os.path.join(CACHE, "icons"), exist_ok=True)

# ------------------------------------------------------------------ settings

DEFAULTS = {
    "theme": "gold-night",
    "gold_icons": True,
    "dock_size": 52,
    "dock_magnify": True,
    "dock_autohide": False,
    "dock_pins": ["firefox-esr", "thunar", "velthon-android", "foot", "mousepad", "celluloid", "velthon-settings"],
    "city": "",
}


def settings():
    try:
        with open(os.path.join(CONF_DIR, "settings.json")) as f:
            return {**DEFAULTS, **json.load(f)}
    except Exception:
        return dict(DEFAULTS)


def save(**changes):
    s = settings()
    s.update(changes)
    tmp = os.path.join(CONF_DIR, "settings.json.tmp")
    with open(tmp, "w") as f:
        json.dump(s, f, indent=2)
    os.replace(tmp, os.path.join(CONF_DIR, "settings.json"))
    return s


# ------------------------------------------------------------------ themes (same four as the phone)

THEMES = {
    "gold-night":  {"name": "Gold Night",      "bg": "#0B0B0B", "surface": "#141414", "card": "rgba(255,255,255,0.06)", "edge": "rgba(255,255,255,0.10)", "accent": "#F8C400", "ink": "#0B0B0B", "text": "#F4EFE2", "muted": "#A39E93", "glass": "rgba(14,14,14,0.62)", "dark": True},
    "ivory-light": {"name": "Ivory Light",     "bg": "#F6F1E6", "surface": "#FFFFFF", "card": "rgba(0,0,0,0.05)",       "edge": "rgba(0,0,0,0.10)",       "accent": "#C99A00", "ink": "#FFFFFF", "text": "#141414", "muted": "#6B665C", "glass": "rgba(250,246,238,0.72)", "dark": False},
    "graphite":    {"name": "Graphite Silver", "bg": "#15171A", "surface": "#1D2024", "card": "rgba(255,255,255,0.06)", "edge": "rgba(255,255,255,0.10)", "accent": "#C9CDD3", "ink": "#15171A", "text": "#EDEFF2", "muted": "#9AA0A8", "glass": "rgba(22,24,28,0.62)",   "dark": True},
    "royal-blue":  {"name": "Royal Blue",      "bg": "#0B1430", "surface": "#111C40", "card": "rgba(255,255,255,0.07)", "edge": "rgba(255,255,255,0.12)", "accent": "#F8C400", "ink": "#0B1430", "text": "#F1F3FA", "muted": "#9AA6C8", "glass": "rgba(12,20,50,0.62)",   "dark": True},
}


def theme():
    return THEMES.get(settings()["theme"], THEMES["gold-night"])


def apply_css(extra=""):
    t = theme()
    css = f"""
    * {{ font-family: Inter, sans-serif; }}
    .v-glass {{ background: {t['glass']}; border: 1px solid {t['edge']}; border-radius: 22px; }}
    .v-card {{ background: {t['card']}; border: 1px solid {t['edge']}; border-radius: 16px; }}
    .v-text {{ color: {t['text']}; }}
    .v-muted {{ color: {t['muted']}; }}
    .v-accent {{ color: {t['accent']}; }}
    .v-tile {{ background: {'#0B0B0B' if t['dark'] else '#FFFFFF'}; border: 1px solid alpha({t['accent']}, 0.55); border-radius: 16px; }}
    .v-gold {{ background: {t['accent']}; color: {t['ink']}; border-radius: 999px; }}
    .v-entry {{ background: {t['card']}; color: {t['text']}; caret-color: {t['accent']}; border: 1px solid {t['edge']};
                border-radius: 14px; padding: 10px 14px; font-size: 16px; box-shadow: none; }}
    .v-row {{ border-radius: 12px; padding: 8px 10px; }}
    .v-row:hover, .v-row:selected {{ background: alpha({t['accent']}, 0.18); }}
    button.v-flat {{ background: transparent; border: none; box-shadow: none; padding: 0; }}
    button.v-flat:hover {{ background: alpha({t['accent']}, 0.12); }}
    tooltip {{ background: {t['surface']}; color: {t['text']}; border-radius: 8px; border: 1px solid {t['edge']}; }}
    """ + extra
    p = Gtk.CssProvider()
    p.load_from_data(css.encode())
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), p, Gtk.STYLE_PROVIDER_PRIORITY_USER)
    return p


# ------------------------------------------------------------------ apps and folders

FOLDER_ORDER = ["VELTHON", "Internet", "Communication", "Android", "Media", "Photos", "Office", "Tools", "Games", "Learning", "System"]


def all_apps():
    out = []
    for a in Gio.AppInfo.get_all():
        if not isinstance(a, Gio.DesktopAppInfo) or not a.should_show():
            continue
        out.append(a)
    out.sort(key=lambda a: a.get_display_name().lower())
    return out


def app_id(a):
    return (a.get_id() or "").removesuffix(".desktop")


def folder_for(a):
    """One classification used everywhere: Launchpad, search and settings."""
    aid = app_id(a).lower()
    cats = (a.get_categories() or "").split(";")
    name = a.get_display_name().lower()
    if aid.startswith("velthon"):
        return "VELTHON"
    if aid.startswith("waydroid.") or a.get_string("X-Velthon-Android"):
        return "Android"
    rules = [
        ("Communication", ["Chat", "InstantMessaging", "Email", "Telephony", "Contact"], ["mail", "chat", "message", "whatsapp", "telegram", "signal"]),
        ("Internet", ["WebBrowser", "Network"], ["browser", "firefox", "chrom"]),
        ("Photos", ["Graphics", "Photography", "Viewer"], ["image", "photo", "paint"]),
        ("Media", ["AudioVideo", "Audio", "Video", "Music", "Player"], ["music", "video", "player"]),
        ("Office", ["Office", "WordProcessor", "Spreadsheet", "Presentation", "Calendar", "TextEditor"], ["writer", "calc", "document", "pdf", "text"]),
        ("Games", ["Game"], ["game"]),
        ("Learning", ["Education", "Science"], []),
        ("System", ["Settings", "System", "Monitor", "PackageManager", "HardwareSettings", "DesktopSettings"], ["settings", "manager", "monitor"]),
        ("Tools", ["Utility", "Development", "FileManager", "TerminalEmulator", "Calculator"], []),
    ]
    for folder, cs, words in rules:
        if any(c in cats for c in cs) or any(w in name for w in words):
            return folder
    return "Tools"


# ------------------------------------------------------------------ icons (gold VELTHON style)

def _tint_gold(pb, accent, size):
    """Turn a colour icon into a one-colour icon in the theme accent, keeping its shape and shading."""
    pb = pb.add_alpha(False, 0, 0, 0) if not pb.get_has_alpha() else pb
    w, h, stride = pb.get_width(), pb.get_height(), pb.get_rowstride()
    data = bytearray(pb.get_pixels())
    r0, g0, b0 = (int(accent[i:i + 2], 16) for i in (1, 3, 5))
    for y in range(h):
        row = y * stride
        for x in range(w):
            i = row + x * 4
            a = data[i + 3]
            if not a:
                continue
            lum = (data[i] * 299 + data[i + 1] * 587 + data[i + 2] * 114) / 255000.0
            k = 0.22 + 0.78 * lum ** 1.2
            data[i], data[i + 1], data[i + 2] = int(r0 * k), int(g0 * k), int(b0 * k)
    return GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(bytes(data)), GdkPixbuf.Colorspace.RGB, True, 8, w, h, stride)


def icon(a_or_name, size, gold=None):
    """Pixbuf for an app (or icon name) at `size`, gold-tinted when VELTHON gold icons are on."""
    s = settings()
    gold = s["gold_icons"] if gold is None else gold
    t = theme()
    theme_ = Gtk.IconTheme.get_default()
    if isinstance(a_or_name, str):
        gicon = Gio.ThemedIcon.new(a_or_name)
        key = a_or_name
    else:
        gicon = a_or_name.get_icon() or Gio.ThemedIcon.new("application-x-executable")
        key = gicon.to_string() or app_id(a_or_name)
    tag = hashlib.md5(f"{key}|{size}|{gold}|{t['accent']}".encode()).hexdigest()
    cached = os.path.join(CACHE, "icons", tag + ".png")
    if os.path.exists(cached):
        try:
            return GdkPixbuf.Pixbuf.new_from_file(cached)
        except Exception:
            pass
    pb = None
    try:
        info = theme_.lookup_by_gicon(gicon, size, Gtk.IconLookupFlags.FORCE_SIZE)
        if info:
            pb = info.load_icon()
    except Exception:
        pb = None
    if pb is None:
        try:
            pb = theme_.load_icon("application-x-executable", size, Gtk.IconLookupFlags.FORCE_SIZE)
        except Exception:
            return None
    if pb.get_width() != size:
        pb = pb.scale_simple(size, size, GdkPixbuf.InterpType.BILINEAR)
    if gold:
        pb = _tint_gold(pb, t["accent"], size)
    try:
        pb.savev(cached, "png", [], [])
    except Exception:
        pass
    return pb


# ------------------------------------------------------------------ running windows (labwc via wlrctl)

def running_ids():
    try:
        out = subprocess.run(["wlrctl", "toplevel", "list"], capture_output=True, text=True, timeout=2).stdout
    except Exception:
        return set()
    ids = set()
    for line in out.splitlines():
        if ":" in line:
            ids.add(line.split(":", 1)[0].strip().lower())
    return ids


def is_running(a, ids):
    aid = app_id(a).lower()
    wm = (a.get_string("StartupWMClass") or "").lower()
    exe = os.path.basename((a.get_executable() or "")).lower()
    return bool({aid, wm, exe, aid.split(".")[-1]} & ids)


def launch(a):
    """Focus the app if it is already open, otherwise start it."""
    ids = running_ids()
    if is_running(a, ids):
        for key in (app_id(a), a.get_string("StartupWMClass"), os.path.basename(a.get_executable() or "")):
            if key and subprocess.run(["wlrctl", "toplevel", "focus", f"app_id:{key}"], capture_output=True).returncode == 0:
                return
    try:
        a.launch([], Gdk.Display.get_default().get_app_launch_context())
    except Exception:
        subprocess.Popen(["gtk-launch", app_id(a)], start_new_session=True)


def close_app(a):
    for key in (app_id(a), a.get_string("StartupWMClass"), os.path.basename(a.get_executable() or "")):
        if key:
            subprocess.run(["wlrctl", "toplevel", "close", f"app_id:{key}"], capture_output=True)


def run(*cmd):
    subprocess.Popen(list(cmd), start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


# ------------------------------------------------------------------ weather (Open-Meteo, no key) and the living sky

WEATHER_FILE = os.path.join(CACHE, "weather.json")


def weather_label(code):
    return {0: "Clear", 1: "Mostly clear", 2: "Partly cloudy", 3: "Cloudy", 45: "Fog", 48: "Fog", 51: "Drizzle", 53: "Drizzle", 55: "Drizzle",
            61: "Rain", 63: "Rain", 65: "Heavy rain", 71: "Snow", 73: "Snow", 75: "Heavy snow", 80: "Showers", 81: "Showers", 82: "Heavy showers",
            95: "Thunderstorm", 96: "Thunderstorm", 99: "Thunderstorm"}.get(code, "")


def sky_name(w):
    hour = time.localtime().tm_hour
    night = not (w or {}).get("is_day", 6 <= hour < 18)
    code = (w or {}).get("code", 1)
    if code >= 95:
        return "storm"
    if code in (71, 73, 75, 77, 85, 86):
        return "snow"
    if 51 <= code <= 67 or 80 <= code <= 82:
        return "rain"
    if code in (45, 48):
        return "fog"
    if night:
        return "night_cloudy" if code >= 3 else "night"
    return "cloudy" if code >= 3 else "partly" if code >= 1 else "sunny"


def weather_cached():
    try:
        with open(WEATHER_FILE) as f:
            return json.load(f)
    except Exception:
        return None


def _get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "VELTHON-OS"})
    with urllib.request.urlopen(req, timeout=10) as r:
        return json.loads(r.read().decode())


def refresh_weather(done=None):
    """Fetch in a thread; call done(weather) on the GTK thread."""
    def work():
        w = None
        try:
            g = _get("https://get.geojs.io/v1/ip/geo.json")
            lat, lon, city = g["latitude"], g["longitude"], g.get("city", "")
            j = _get(f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&current=temperature_2m,weather_code,is_day&timezone=auto")
            c = j["current"]
            w = {"temp": round(c["temperature_2m"]), "code": c["weather_code"], "is_day": c["is_day"] == 1, "city": city, "at": time.time()}
            with open(WEATHER_FILE, "w") as f:
                json.dump(w, f)
        except Exception:
            w = weather_cached()
        if done:
            GLib.idle_add(done, w)
    threading.Thread(target=work, daemon=True).start()


# ------------------------------------------------------------------ setup checklist (shared by Home and Settings)

def setup_steps():
    """(title, done, command) — the same idea as the phone's setup checklist."""
    import glob
    android = os.path.exists("/var/lib/waydroid/images/system.img") or bool(glob.glob("/var/lib/waydroid/images/*.img"))
    wifi = False
    try:
        wifi = "connected" in subprocess.run(["nmcli", "-t", "-f", "STATE", "general"], capture_output=True, text=True, timeout=3).stdout
    except Exception:
        pass
    installed = not os.path.exists("/run/live/medium")
    return [
        ("Connect to Wi‑Fi", wifi, ["velthon-settings", "wifi"]),
        ("Install VELTHON on this laptop", installed, ["velthon-install"]),
        ("Turn on Android apps", android, ["velthon-android"]),
        ("Choose your theme", os.path.exists(os.path.join(CONF_DIR, "theme-chosen")), ["velthon-settings", "appearance"]),
    ]


def single_instance(name):
    """Return True if we are the only copy; otherwise ask the running copy to toggle and return False."""
    import socket
    path = f"\0velthon-{name}-{os.getuid()}"
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        s.bind(path)
        s.listen(4)
        return s
    except OSError:
        try:
            c = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            c.connect(path)
            c.sendall(b"toggle")
            c.close()
        except OSError:
            pass
        return None


def on_message(sock, callback):
    def ready(_fd, _cond):
        conn, _ = sock.accept()
        msg = conn.recv(64).decode(errors="ignore")
        conn.close()
        callback(msg)
        return True
    GLib.io_add_watch(sock.fileno(), GLib.IO_IN, ready)


def which(cmd):
    return shutil.which(cmd) is not None
