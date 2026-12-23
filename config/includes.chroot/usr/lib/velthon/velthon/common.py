"""Shared pieces of VELTHON Desktop: settings, themes, apps, folders, gold icons, weather."""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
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
    "icon_color": "theme",
    "wallpaper": "dusk",
    "text_scale": 1.0,
    "dock_glass": "milky",      # the launcher's milky glass band
    "dock_tile": "theme",
    "dock_ring": True,
    "icon_scale": 1.0,
    "intro": True,
    "dock_size": 42,
    "dock_style": "dock",
    "window_buttons": "velthon",
    "mode": "everyday",
    "taskbar_center": True,
    "dock_magnify": False,
    "dock_autohide": False,
    "dock_pins": ["firefox-esr", "thunar", "velthon-notes", "velthon-calendar", "velthon-store", "celluloid", "foot", "velthon-settings"],
    "city": "",
    "desktop_clock": "velthon",
    "icon_style": "glass",      # the VELTHON launcher's default: frosted glass tiles, white symbols
    "effects": "auto",
    "desktop_details": True,
    "weather": True,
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
    # each theme is a complete look: colours, icon set, wallpaper and Dock style
    "gold-night":  {"name": "VELTHON Gold",   "bg": "#0B0B0B", "surface": "#141414", "card": "rgba(255,255,255,0.06)", "edge": "rgba(255,255,255,0.10)", "accent": "#F8C400", "ink": "#0B0B0B", "text": "#F4EFE2", "muted": "#A39E93", "glass": "rgba(14,14,14,0.62)", "dark": True,
                    "icons": "velthon", "gtk_icons": "Papirus-Dark", "wallpaper": "dusk", "dock_tile": "theme", "about": "Gold line icons"},
    "ivory-light": {"name": "Ivory",          "bg": "#F6F1E6", "surface": "#FFFFFF", "card": "rgba(0,0,0,0.05)",       "edge": "rgba(0,0,0,0.10)",       "accent": "#B8860B", "ink": "#FFFFFF", "text": "#141414", "muted": "#6B665C", "glass": "rgba(250,246,238,0.78)", "dark": False,
                    "icons": "velthon", "gtk_icons": "Papirus-Light", "wallpaper": "ivory", "dock_tile": "theme", "about": "Bronze line icons"},
    "daylight":    {"name": "Daylight",       "bg": "#F4F5F7", "surface": "#FFFFFF", "card": "rgba(0,0,0,0.045)",      "edge": "rgba(0,0,0,0.09)",       "accent": "#2F6BFF", "ink": "#FFFFFF", "text": "#16181D", "muted": "#626875", "glass": "rgba(248,249,251,0.80)", "dark": False,
                    "icons": "full", "gtk_icons": "elementary-xfce", "wallpaper": "daylight", "dock_tile": "none", "about": "Colour icons (elementary)"},
    "midnight":    {"name": "Midnight",       "bg": "#111216", "surface": "#191B21", "card": "rgba(255,255,255,0.05)", "edge": "rgba(255,255,255,0.09)", "accent": "#7AA2FF", "ink": "#0E1016", "text": "#ECEEF3", "muted": "#9298A6", "glass": "rgba(20,21,27,0.70)",   "dark": True,
                    "icons": "full", "gtk_icons": "elementary-xfce-dark", "wallpaper": "midnight", "dock_tile": "none", "about": "Colour icons (elementary)"},
    "ocean":       {"name": "Ocean",          "bg": "#F1F6FA", "surface": "#FFFFFF", "card": "rgba(0,40,80,0.05)",     "edge": "rgba(0,40,80,0.10)",     "accent": "#0F7BD8", "ink": "#FFFFFF", "text": "#0F1B26", "muted": "#5A6B7A", "glass": "rgba(244,249,252,0.80)", "dark": False,
                    "icons": "full", "gtk_icons": "Numix-Circle", "wallpaper": "ocean", "dock_tile": "none", "about": "Round colour icons (Numix Circle)"},
    "graphite":    {"name": "Graphite",       "bg": "#15171A", "surface": "#1D2024", "card": "rgba(255,255,255,0.06)", "edge": "rgba(255,255,255,0.10)", "accent": "#C9CDD3", "ink": "#15171A", "text": "#EDEFF2", "muted": "#9AA0A8", "glass": "rgba(22,24,28,0.66)",   "dark": True,
                    "icons": "full", "gtk_icons": "Papirus-Dark", "wallpaper": "graphite", "dock_tile": "none", "about": "Flat colour icons (Papirus)"},
    "royal-blue":  {"name": "Royal",          "bg": "#0B1430", "surface": "#111C40", "card": "rgba(255,255,255,0.07)", "edge": "rgba(255,255,255,0.12)", "accent": "#F8C400", "ink": "#0B1430", "text": "#F1F3FA", "muted": "#9AA6C8", "glass": "rgba(12,20,50,0.66)",   "dark": True,
                    "icons": "velthon", "gtk_icons": "Papirus-Dark", "wallpaper": "royal", "dock_tile": "theme", "about": "Gold line icons"},
    # Settings › Accessibility › High contrast: white on black, yellow for what you can press, solid edges
    "high-contrast": {"name": "High contrast", "bg": "#000000", "surface": "#000000", "card": "rgba(255,255,255,0.12)", "edge": "#FFFFFF", "accent": "#FFD400", "ink": "#000000", "text": "#FFFFFF", "muted": "#E8E8E8", "glass": "rgba(0,0,0,0.94)", "dark": True,
                    "icons": "velthon", "gtk_icons": "Papirus-Dark", "wallpaper": "#000000", "dock_tile": "theme", "about": "For low vision"},
}


def gtk_icon_theme(t=None):
    """The icon set apps use (Files and the rest): VELTHON's own folders and places drawn in the same style as the Dock,
    on top of the system set (Papirus) for everything else."""
    t = t or theme()
    name = t.get("gtk_icons", "Papirus-Dark" if t["dark"] else "Papirus-Light")
    base = name if os.path.isdir(f"/usr/share/icons/{name}") else ("Papirus-Dark" if t["dark"] else "Papirus-Light")
    try:
        return ensure_icon_theme(t, base)
    except Exception:
        return base


# icon names apps ask for → the VELTHON symbol drawn for them
PLACE_ICONS = {
    "folder": "Files", "folder-open": "Files", "inode-directory": "Files", "folder-remote": "Cloud",
    "user-home": "Files", "user-desktop": "Spaces", "folder-documents": "Document", "folder-download": "Download",
    "folder-music": "Music", "folder-pictures": "Gallery", "folder-videos": "Video", "folder-publicshare": "Contacts",
    "folder-templates": "Notes", "user-trash": "Trash", "user-trash-full": "Trash", "folder-recent": "Recents",
    "document-open-recent": "Recents", "computer": "Display", "drive-harddisk": "Vault", "network-workgroup": "Browser",
    "folder-cloud": "Cloud", "user-bookmarks": "Heart",
}


def ensure_icon_theme(t, base):
    """~/.local/share/icons/VELTHON-icons: made once for the current look (icon style, colour, light or dark);
    after that it is only a small file check."""
    root = os.path.join(HOME, ".local", "share", "icons", "VELTHON-icons")
    sig = f"3|{icon_style()}|{icon_color()}|{t['dark']}|{icon_weight()}|{base}"
    try:
        if open(os.path.join(root, ".made")).read() == sig:
            return "VELTHON-icons"
    except OSError:
        pass
    import shutil as _sh
    _sh.rmtree(root, ignore_errors=True)
    sizes = (16, 22, 24, 32, 48, 64, 96, 128, 256)
    for px in sizes:
        d = os.path.join(root, f"{px}x{px}", "places")
        os.makedirs(d, exist_ok=True)
        for icon_name, sym in PLACE_ICONS.items():
            if sym not in VICONS:
                sym = "Files"
            vicon_pixbuf(sym, px, icon_color()).savev(os.path.join(d, icon_name + ".png"), "png", [], [])
    dirs = ",".join(f"{px}x{px}/places" for px in sizes)
    body = "".join(f"\n[{px}x{px}/places]\nSize={px}\nContext=Places\nType=Fixed\n" for px in sizes)
    with open(os.path.join(root, "index.theme"), "w") as f:
        f.write(f"[Icon Theme]\nName=VELTHON icons\nComment=VELTHON places on {base}\nInherits={base},hicolor\n"
                f"Directories={dirs}\n{body}")
    with open(os.path.join(root, ".made"), "w") as f:
        f.write(sig)
    return "VELTHON-icons"


# ------------------------------------------------------------------ Dock styles and window buttons
DOCK_STYLES = [
    ("dock", "VELTHON Dock", "Floating Dock at the bottom with the gold V in the middle, menu bar at the top"),
    ("taskbar", "VELTHON Taskbar", "Full-width bar like a Windows PC: VELTHON start button, search, apps, clock and tray"),
    ("shelf", "VELTHON Launcher bar", "The V Launcher's bar: a glass band that fades out at both ends, apps on tiles, then the VELTHON button; status on the right"),
    ("side", "VELTHON Side Dock", "Slim column on the left edge, menu bar at the top"),
]
WINDOW_BUTTONS = [
    ("velthon", "VELTHON round", "Three round colour buttons on the left of the title bar"),
    ("classic", "Classic", "Minimise, maximise and close on the right, like a Windows PC"),
]


def top_bar_wanted(s=None):
    """The menu bar at the top shows with the Dock and Side Dock styles; Taskbar and Shelf carry their own clock and tray."""
    s = s or settings()
    return s.get("dock_style", "dock") in ("dock", "side")


# ------------------------------------------------------------------ Modes: one choice sets up the whole laptop
MODES = {
    "everyday": {"name": "Everyday", "about": "The VELTHON look: gold Dock, menu bar, your apps",
                 "theme": "gold-night", "dock_style": "dock", "window_buttons": "velthon",
                 "pins": ["firefox-esr", "thunar", "velthon-notes", "velthon-calendar", "velthon-store", "celluloid", "foot", "velthon-settings"],
                 "web": [], "suggest": ["office-lite", "vlc"], "dnd": False},
    "student": {"name": "Student", "about": "Classes and homework: timetable from a photo, exam countdowns, a study plan, reminders and focus",
                "theme": "daylight", "dock_style": "shelf", "window_buttons": "velthon",
                "pins": ["firefox-esr", "velthon-study", "thunar", "velthon-notes", "velthon-calendar", "velthon-calculator", "velthon-clock",
                         "velthon-recorder", "velthon-web-google-classroom", "velthon-web-wikipedia", "velthon-store"],
                "web": [("Google Classroom", "https://classroom.google.com"), ("Wikipedia", "https://www.wikipedia.org")],
                "suggest": ["office", "office-lite"], "dnd": False},
    "work": {"name": "Business", "about": "Desk style: centred taskbar, menu above it, window buttons on the right; mail, documents and meetings",
             "theme": "graphite", "dock_style": "taskbar", "window_buttons": "classic",
             "pins": ["firefox-esr", "thunar", "evolution", "org.gnome.evolution", "velthon-calendar", "libreoffice-writer", "libreoffice-calc",
                      "velthon-web-outlook", "velthon-web-teams", "remmina", "velthon-notes", "foot", "velthon-settings"],
             "web": [("Outlook", "https://outlook.office.com"), ("Teams", "https://teams.microsoft.com")],
             "suggest": ["office", "mail", "remote"], "dnd": False},
    "web": {"name": "Web & media", "about": "Browsing, videos, music and chat, with big friendly icons",
            "theme": "ocean", "dock_style": "dock", "window_buttons": "velthon",
            "pins": ["firefox-esr", "velthon-web-youtube", "velthon-web-gmail", "velthon-web-whatsapp", "celluloid",
                     "audacious", "thunar", "velthon-store"],
            "web": [("YouTube", "https://www.youtube.com"), ("Gmail", "https://mail.google.com"), ("WhatsApp", "https://web.whatsapp.com")],
            "suggest": ["vlc", "chromium"], "dnd": False},
}


def apply_mode(key):
    """Switch the laptop to a mode: theme (colours, icons, wallpaper), Dock style, window buttons, pinned apps and web apps."""
    m = MODES.get(key, MODES["everyday"])
    for name, url in m.get("web", []):
        try:
            from velthon import installer
            installer.add_web_app(name, url)
        except Exception:
            pass
    apply_theme_pack(m["theme"])
    save(mode=key, mode_chosen=True, dock_style=m["dock_style"], window_buttons=m["window_buttons"], dock_pins=m["pins"],
         apps_view="windows" if key == "work" else settings().get("apps_view_own", "phone"), taskbar_center=True,
         dock_size=settings().get("dock_size", 42))        # the icon size you chose stays, whatever the mode's style


def apply_theme_pack(key):
    """Choosing a theme switches the whole look: colours, icons, wallpaper and Dock tiles."""
    t = THEMES.get(key, THEMES["gold-night"])
    # the theme's whole look comes back, Dock included: the Dock style and icon design go back to the theme's own
    # (they stayed as last changed, so going back to VELTHON Gold kept another theme's Dock)
    look = {k: DEFAULTS[k] for k in ("dock_style", "icon_style", "dock_ring", "dock_magnify") if k in DEFAULTS}
    look["icon_weight"] = "light"
    save(theme=key, gold_icons=(t.get("icons") == "velthon"), wallpaper=t.get("wallpaper", "dusk"),
         dock_tile=t.get("dock_tile", "theme"), dock_glass="theme", icon_color="theme", **look)


def theme(key=None):
    t = dict(THEMES.get(key or settings()["theme"], THEMES["gold-night"]))
    # text on the theme colour (buttons, selected items, today's date, badges): dark grey on gold, yellow and other
    # light colours, white only where it reads better (deep blue); never white on gold
    try:
        t["ink"] = "#141414" if contrast(t["accent"], "#141414") >= contrast(t["accent"], "#FFFFFF") else "#FFFFFF"
    except Exception:
        pass
    return t


def hardware():
    try:
        with open("/var/lib/velthon/hardware.json") as f:
            return json.load(f)
    except Exception:
        return {}


def reduced_effects():
    """Light mode for older PCs: no moving sky, no Dock magnifying or shadow, no start-up animation.
    Settings › Appearance › Effects: Automatic (light mode when the hardware check rates this PC "light"), Full, Reduced."""
    e = settings().get("effects", "auto")
    if e in ("full", "reduced"):
        return e == "reduced"
    return hardware().get("tier") == "light"


def dock_opacity():
    """How see-through the Dock and taskbar are (Settings › Dock & taskbar), 0.2 to 1.0; 50% by default."""
    try:
        return max(0.2, min(1.0, int(settings().get("dock_opacity", 50)) / 100))
    except Exception:
        return 0.5


def with_alpha(color, a):
    """The same colour with another opacity: "#RRGGBB" or "rgba(r,g,b,x)" -> "rgba(r,g,b,a)"."""
    c = color.strip()
    if c.startswith("#") and len(c) == 7:
        r, g, b = (int(c[i:i + 2], 16) for i in (1, 3, 5))
    else:
        m = re.match(r"rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)", c)
        if not m:
            return c
        r, g, b = (int(x) for x in m.groups())
    return f"rgba({r},{g},{b},{a})"


def rgb01(color):
    """"#RRGGBB" -> (r, g, b) from 0 to 1, for Cairo."""
    c = color.lstrip("#")
    return tuple(int(c[i:i + 2], 16) / 255 for i in (0, 2, 4))


ICON_COLORS = [("theme", "Theme"), ("#FFFFFF", "White"), ("#F8C400", "Gold"), ("#8FD0FF", "Sky blue"), ("#7FE0C0", "Mint"),
               ("#E8A0B4", "Rose"), ("#C4B5FD", "Lavender"), ("#FF8A7A", "Coral"), ("#C9CDD3", "Silver"), ("#F4EFE2", "Cream"),
               ("#5B8CFF", "Royal Blue")]


WALLPAPERS = [("sky", "Living sky"), ("dusk", "Dusk"), ("daylight", "Daylight"), ("ocean", "Ocean"), ("gold-silk", "Gold silk"), ("midnight", "Midnight"), ("royal", "Royal"),
              ("aurora", "Aurora"), ("dunes", "Dunes"), ("graphite", "Graphite"), ("ivory", "Ivory")]
SOLIDS = [("#0B0B0B", "Black"), ("#2B2D31", "Graphite"), ("#1B2747", "VELTHON Navy"), ("#14213D", "Navy"), ("#1F3B2D", "Forest"), ("#3B1F3A", "Plum"),
          ("#6B4E16", "Bronze"), ("#F4EFE2", "Ivory"), ("#C9CDD3", "Silver"),
          ("#232427", "Charcoal"), ("#3A4452", "Slate")]


LIGHT_WALLPAPERS = ("ivory", "dunes", "daylight", "ocean", "#F4EFE2", "#C9CDD3")


def wallpaper_file(name):
    if name.startswith("/"):            # your own picture (Settings › Appearance › Your own picture)
        return name
    return f"{SHARE}/wallpapers/{name}.jpg"


def icon_color():
    c = settings().get("icon_color", "theme")
    if c == "theme":
        # the launcher's Glass icons have white symbols unless you choose a colour
        # (on a light theme the glass tile is pale, so the symbol takes the theme's dark text colour instead)
        if icon_style() == "glass":
            return "#FFFFFF" if theme()["dark"] else theme()["text"]
        return theme()["accent"]
    if c == "#F4EFE2" and not theme()["dark"]:
        return "#3A362F"          # cream would vanish on light tiles
    if icon_style() not in ("glass", "colorglass", "velthon", "tiles"):
        t = theme()
        return readable(c, t["bg"], 2.6, t)     # line icons sit straight on the page: never white on white
    return c


# Dock looks: the glass bar behind the icons, and the tile behind each icon
DOCK_GLASS = [("milky", "Milky glass (launcher)", "rgba(230,224,214,0.46)"), ("theme", "Theme", None), ("dark", "Dark glass", "rgba(12,12,14,0.62)"), ("light", "Light glass", "rgba(255,255,255,0.55)"),
              ("gold", "Gold glass", "rgba(248,196,0,0.22)"), ("blue", "Blue glass", "rgba(40,80,190,0.38)"),
              ("rose", "Rose glass", "rgba(200,90,130,0.30)"), ("clear", "Clear", "rgba(0,0,0,0)")]
DOCK_TILES = [("theme", "Theme", None), ("black", "Black", "#0B0B0B"), ("white", "White", "#FFFFFF"), ("glass", "Glass", "rgba(255,255,255,0.10)"),
              ("accent", "Theme colour", "accent"), ("none", "No tiles", "rgba(0,0,0,0)")]


TEXT_SIZES = [(0.9, "Small"), (1.0, "Default"), (1.15, "Large"), (1.3, "Larger")]
ICON_SIZES = [(0.85, "Small"), (1.0, "Default"), (1.2, "Large"), (1.4, "Larger")]


NIGHT_MODES = [("off", "Off"), ("21", "9 PM – 7 AM"), ("22", "10 PM – 6 AM")]


def night_now():
    """The launcher's night mode: the desktop dims late at night."""
    n = settings().get("night_mode", "off")
    h = time.localtime().tm_hour
    return (n == "21" and (h >= 21 or h < 7)) or (n == "22" and (h >= 22 or h < 6))


def text_scale():
    try:
        return float(settings().get("text_scale", 1.0))
    except Exception:
        return 1.0


def icon_scale():
    try:
        return float(settings().get("icon_scale", 1.0))
    except Exception:
        return 1.0


def scale_fonts(css, k=None):
    """Every font size in VELTHON follows Settings › Appearance › Text size."""
    k = text_scale() if k is None else k
    if abs(k - 1.0) < 0.01:
        return css
    return re.sub(r"font-size:\s*(\d+(?:\.\d+)?)px", lambda m: f"font-size: {round(float(m.group(1)) * k)}px", css)


def tile_style(t=None):
    """Background and outline of app tiles (Dock and All Apps), from Settings › Dock."""
    t = t or theme()
    s = settings()
    if s.get("gold_icons", True) and s.get("icon_style", "glass") in ("tiles", "glass", "colorglass", "velthon"):
        return "rgba(0,0,0,0)", "1px solid transparent"     # these icon designs carry their own tile
    tile = dict((k, v) for k, _n, v in DOCK_TILES).get(s.get("dock_tile", "theme")) or ('#0B0B0B' if t['dark'] else '#FFFFFF')
    if tile == "accent":
        tile = t['accent']
    ring = f"1px solid alpha({t['accent']}, 0.55)" if s.get("dock_ring", True) and s.get("dock_tile") != "none" else "1px solid transparent"
    return tile, ring


def paint_fade_band(cr, w, y, h, t=None, op=None):
    """The V Launcher's band, shared by every Dock style: frosted glass across the screen, fully clear at both ends."""
    import cairo
    t = t or theme()
    op = dock_opacity() if op is None else op
    m = re.match(r"rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)", with_alpha(t["glass"], 1))
    r, g, b = (int(x) / 255 for x in m.groups()) if m else (0.5, 0.5, 0.5)
    fade = min(0.22, 260 / max(w, 1))
    grad = cairo.LinearGradient(0, 0, w, 0)
    for x, a in ((0, 0), (fade, op), (1 - fade, op), (1, 0)):
        grad.add_color_stop_rgba(x, r, g, b, a)
    cr.rectangle(0, y, w, h)
    cr.set_source(grad)
    cr.fill()
    hi = cairo.LinearGradient(0, 0, w, 0)
    k = 0.16 if t["dark"] else 0.5
    for x, a in ((0, 0), (fade, k), (1 - fade, k), (1, 0)):
        hi.add_color_stop_rgba(x, 1, 1, 1, a)
    cr.rectangle(0, y, w, 1)
    cr.set_source(hi)
    cr.fill()


def contrast(a, b):
    """WCAG contrast ratio of two colours ("#RRGGBB" or "rgba(...)"), 1 to 21."""
    def lum(c):
        c = with_alpha(c, 1)
        m = re.match(r"rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)", c)
        if not m:
            return 0.5
        out = []
        for v in (int(x) / 255 for x in m.groups()):
            out.append(v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4)
        return 0.2126 * out[0] + 0.7152 * out[1] + 0.0722 * out[2]
    la, lb = lum(a), lum(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def readable(fg, bg, need=3.0, t=None):
    """fg if it reads well on bg; otherwise the theme's text colour, or black or white, whichever reads best.
    Used wherever a colour you pick (message bar, icons, labels) could land on a background of the same lightness."""
    t = t or theme()
    if contrast(fg, bg) >= need:
        return fg
    return max((t["text"], "#141414", "#FFFFFF"), key=lambda c: contrast(c, bg))


def _sync_gtk_look(t):
    """Every VELTHON window uses the light or dark GTK look of the theme in use, even if it was open when the theme
    changed: a light page never gets the dark look's white text (or the other way round)."""
    try:
        gs = Gtk.Settings.get_default()
        gs.set_property("gtk-application-prefer-dark-theme", bool(t["dark"]))
        gs.set_property("gtk-theme-name", "Adwaita-dark" if t["dark"] else "Adwaita")
    except Exception:
        pass


_TS = []


def has_touchscreen():
    """A touchscreen is built in (a direct-touch input device with multi-touch positions)."""
    if not _TS:
        found = False
        try:
            for block in open("/proc/bus/input/devices").read().split("\n\n"):
                m = re.search(r"B: PROP=([0-9a-f]+)", block)
                if m and int(m.group(1), 16) & 0x2 and "B: ABS=" in block:
                    found = True
                    break
        except OSError:
            pass
        _TS.append(found)
    return _TS[0]


def touch_right_click(widget, signal="button-press-event"):
    """Press and hold with a finger = right-click (as on a Windows tablet): the widget gets the same button-3 event
    a mouse right-click gives, so its own menu opens."""
    try:
        g = Gtk.GestureLongPress.new(widget)
        # the screen turns taps into clicks (labwc mouse emulation), so a finger held down arrives as a held click:
        # on PCs with a touchscreen, holding the click also counts
        g.set_touch_only(not has_touchscreen() or bool(settings().get("tablet_active")))
        g.set_propagation_phase(Gtk.PropagationPhase.BUBBLE)

        # the menu opens when the finger lifts (opened while the finger is still down, the lift closed it again)
        pending = {}

        def pressed(_g, x, y):
            pending["at"] = (x, y)

        def ended(_g, _seq):
            at = pending.pop("at", None)
            if at is not None:
                GLib.timeout_add(60, lambda: (fire(*at), False)[1])

        def cancelled(_g, _seq):
            pending.pop("at", None)

        def fire(x, y):
            ev = Gdk.Event.new(Gdk.EventType.BUTTON_RELEASE if "release" in signal else Gdk.EventType.BUTTON_PRESS)
            ev.button.button = 3
            ev.button.x, ev.button.y = x, y
            ev.button.time = Gtk.get_current_event_time()
            win = widget.get_window()
            if win is not None:
                ev.button.window = win
                ok, ox, oy = win.get_origin()[0:3] if len(win.get_origin()) == 3 else (True, 0, 0)
                ev.button.x_root, ev.button.y_root = ox + x, oy + y
            try:
                ev.set_device(Gdk.Display.get_default().get_default_seat().get_pointer())
            except Exception:
                pass
            widget.emit(signal, ev)
        g.connect("pressed", pressed)
        g.connect("end", ended)
        g.connect("cancel", cancelled)
        widget._velthon_long_press = g          # kept alive with the widget
    except Exception:
        pass


_PROVIDERS = []


def reset_css():
    """Take away every style this app added, so a new theme, text size or icon size can be applied in place
    (the window stays open, maximized and where it was)."""
    scr = Gdk.Screen.get_default()
    for p in _PROVIDERS:
        try:
            Gtk.StyleContext.remove_provider_for_screen(scr, p)
        except Exception:
            pass
    _PROVIDERS.clear()


def _is_dark(t):
    """The theme's own background is dark (its text is light)."""
    try:
        r, g, b = rgb01(t["bg"])[:3]
        return (0.2126 * r + 0.7152 * g + 0.0722 * b) < 0.45
    except Exception:
        return True


def ink_on_accent(css, t):
    """Once for all: any style rule that paints a box in the theme colour (gold) gets readable text on it, for the
    box and every label inside it: dark grey on gold, white only on deep colours. Rules written later can't
    forget it (a selected 'VELTHON round' button had near-white text on gold)."""
    acc = t["accent"].lower()
    ink = t["ink"]
    extra = []
    for m in re.finditer(r"([^{}]+)\{([^{}]*)\}", css):
        sel, body = m.group(1).strip(), m.group(2)
        b = body.lower().replace(" ", "")
        painted = re.search(r"background(-color)?:" + re.escape(acc.replace(" ", "")) + r"(;|$|!)", b) or \
            re.search(r"background(-color)?:alpha\(" + re.escape(acc) + r",0?\.(5|6|7|8|9)", b)
        if not painted or sel.startswith("@") or "progress" in sel or "highlight" in sel or "switch" in sel \
                or "trough" in sel or "slider" in sel:
            continue
        parts = [x.strip() for x in sel.split(",") if x.strip()]
        extra.append(", ".join(parts + [f"{x} label" for x in parts]) + f" {{ color: {ink}; }}")
    return css + "\n" + "\n".join(extra) if extra else css


def apply_css(extra=""):
    t = theme()
    tile, ring = tile_style(t)
    _sync_gtk_look(t)
    css = f"""
    * {{ font-family: Inter, sans-serif; }}
    /* text always set from the theme, never left to the GTK look: no white on white or black on black */
    window, .background, dialog, popover, assistant {{ color: {t['text']}; }}
    list, listview, treeview, treeview.view, iconview, viewport, notebook > stack, scrolledwindow > viewport {{ color: {t['text']}; }}
    list, treeview.view, iconview {{ background-color: transparent; }}
    treeview.view:selected, list row:selected, iconview:selected {{ background-color: alpha({t['accent']}, 0.25); color: {t['text']}; }}
    label, checkbutton label, radiobutton label, expander title label {{ color: inherit; }}
    label:disabled {{ color: {t['muted']}; }}
    button {{ color: {t['text']}; }}
    combobox button, combobox cellview {{ color: {t['text']}; }}
    combobox button {{ background: {t['card']}; border: 1px solid {t['edge']}; box-shadow: none; }}
    headerbar, headerbar label, .titlebar label {{ color: {t['text']}; }}
    popover {{ background-color: {t['surface']}; border: 1px solid {t['edge']}; }}
    spinbutton, spinbutton entry {{ background-color: {t['surface']}; color: {t['text']}; }}
    switch {{ background: alpha({t['muted']}, 0.35); border: none; }}
    switch slider {{ background: #FFFFFF; }}
    switch:checked {{ background: {t['accent']}; }}
    progressbar trough {{ background: alpha({t['muted']}, 0.25); }}
    progressbar progress {{ background: {t['accent']}; }}
    link, *:link {{ color: {t['accent']}; }}
    /* what you type in a text box: gold on a dark box, dark grey on a gold box (dark themes) */
    entry, entry text {{ color: {t['accent'] if _is_dark(t) else t['text']}; caret-color: {t['accent']}; }}
    entry text placeholder {{ color: {t['muted']}; }}
    selection {{ background-color: alpha({t['accent']}, 0.30); color: {t['text']}; }}
    .v-glass {{ background: {t['glass']}; border: 1px solid {t['edge']}; border-radius: 22px; }}
    .v-card {{ background: {t['card']}; border: 1px solid {t['edge']}; border-radius: 16px; }}
    .v-text {{ color: {t['text']}; }}
    .v-muted {{ color: {t['muted']}; }}
    .v-accent {{ color: {t['accent']}; }}
    .v-tile {{ background: {tile}; border: {ring}; border-radius: 30%; }}
    .v-gold {{ background: {t['accent']}; color: {t['ink']}; border-radius: 999px; }}
    .v-entry {{ background: {t['card']}; color: {t['text']}; caret-color: {t['accent']}; border: 1px solid {t['edge']};
                border-radius: 14px; padding: 10px 14px; font-size: 16px; box-shadow: none; }}
    .v-row {{ border-radius: 12px; padding: 8px 10px; }}
    .v-row:hover, .v-row:selected {{ background: alpha({t['accent']}, 0.18); }}
    button.v-flat {{ background: transparent; border: none; box-shadow: none; padding: 0; }}
    button.v-flat:hover {{ background: alpha({t['accent']}, 0.12); }}
    tooltip {{ background: {t['surface']}; color: {t['text']}; border-radius: 8px; border: 1px solid {t['edge']}; }}
    tooltip label {{ color: {t['text']}; }}
    entry {{ background-color: {t['surface']}; color: {t['text']}; caret-color: {t['accent']}; border: 1px solid {t['edge']}; }}
    entry text placeholder {{ color: {t['muted']}; }}
    textview, textview text {{ background-color: {t['surface']}; color: {t['text']}; }}
    button.suggested-action {{ background: {t['accent']}; color: {t['ink']}; border: none; }}
    button.suggested-action:disabled, button.suggested-action:disabled label {{ background: alpha({t['accent']}, 0.35); color: alpha({t['ink']}, 0.75); }}
    button.suggested-action label {{ color: {t['ink']}; }}
    button.destructive-action {{ background: #C8373D; color: #FFFFFF; border: none; }}
    window.popup, window.popup.background, combobox window {{ background-color: {t['surface']}; }}
    menu, .menu, .context-menu, combobox window menu, window.popup menu {{ background-color: {t['surface']}; color: {t['text']};
        border: 1px solid {t['edge']}; padding: 4px; }}
    menuitem, menuitem label, combobox window menu menuitem label {{ color: {t['text']}; }}
    menuitem:hover, menuitem:hover label {{ background-color: alpha({t['accent']}, 0.22); color: {t['text']}; }}
    menuitem:disabled label {{ color: {t['muted']}; }}
    menu arrow, .menu arrow, menu > arrow {{ background-color: {t['surface']}; color: {t['text']}; border: none; min-height: 16px; }}
    """ + extra
    css = scale_fonts(css)
    css = ink_on_accent(css, t)
    p = Gtk.CssProvider()
    p.load_from_data(css.encode())
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), p, Gtk.STYLE_PROVIDER_PRIORITY_USER)
    _PROVIDERS.append(p)
    return p


# ------------------------------------------------------------------ apps and folders

FOLDER_ORDER = ["VELTHON", "Internet", "Communication", "Android", "Media", "Photos", "Office", "Tools", "Games", "Learning", "System"]


def all_apps(include_hidden=False):
    out = []
    hidden = set() if include_hidden else set(settings().get("hidden_apps", []))
    try:                       # a child account: apps an administrator hid from this person never show
        from velthon import family
        hidden |= family.hidden_apps()
    except Exception:
        pass
    for a in Gio.AppInfo.get_all():
        if not isinstance(a, Gio.DesktopAppInfo) or not a.should_show():
            continue
        if app_id(a) in hidden:
            continue
        out.append(a)
    out.sort(key=lambda a: a.get_display_name().lower())
    return out


def app_id(a):
    return (a.get_id() or "").removesuffix(".desktop")


# ------------------------------------------------------------------ the launcher's VIP, recent apps, quiet hours

def vip_ids():
    return list(settings().get("vip", []))


def is_vip(a):
    return app_id(a) in vip_ids()


def toggle_vip(a):
    v = vip_ids()
    aid = app_id(a)
    save(vip=[x for x in v if x != aid] if aid in v else v + [aid])


def vip_apps():
    by = {app_id(a): a for a in all_apps()}
    return [by[i] for i in vip_ids() if i in by]


def hide_app(a, hidden=True):
    h = [x for x in settings().get("hidden_apps", []) if x != app_id(a)]
    save(hidden_apps=h + [app_id(a)] if hidden else h)


def work_apps():
    """The launcher's Work apps: office, mail, meetings and remote desktop, plus anything you moved to "Work"."""
    out = []
    for a in all_apps():
        cats = (a.get_categories() or "").split(";")
        name = (a.get_display_name() or "").lower() + " " + app_id(a).lower()
        if (folder_for(a) in ("Work", "Office") or {"Office", "Email", "RemoteAccess", "Spreadsheet", "WordProcessor"} & set(cats)
                or any(w in name for w in ("teams", "outlook", "zoom", "slack", "webex", "remmina", "libreoffice"))):
            out.append(a)
    return out


RECENT_FILE = os.path.join(CONF_DIR, "recent.json")   # its own file: Home restarts when settings.json changes


def note_recent(a):
    try:
        r = json.load(open(RECENT_FILE))
    except Exception:
        r = []
    aid = app_id(a)
    r = [aid] + [x for x in r if x != aid]
    try:
        os.makedirs(CONF_DIR, exist_ok=True)
        json.dump(r[:12], open(RECENT_FILE, "w"))
    except OSError:
        pass


def recent_apps(n=8):
    try:
        r = json.load(open(RECENT_FILE))
    except Exception:
        return []
    by = {app_id(a): a for a in all_apps()}
    return [by[i] for i in r if i in by][:n]


QUIET_HOURS = [("off", "Off"), ("21", "9 PM – 7 AM"), ("22", "10 PM – 6 AM"), ("sun", "Sundays")]


def quiet_now():
    """The launcher's quiet hours: only your VIP apps in the Dock, notifications kept quiet."""
    q = settings().get("quiet_hours", "off")
    t = time.localtime()
    if q == "21":
        return t.tm_hour >= 21 or t.tm_hour < 7
    if q == "22":
        return t.tm_hour >= 22 or t.tm_hour < 6
    if q == "sun":
        return t.tm_wday == 6
    return False


def folder_for(a):
    """One classification used everywhere: All Apps, search and settings.
    Your own choices come first (an app you moved, a folder you renamed), then the automatic sorting."""
    s = settings()
    mine = s.get("folder_assign", {}).get(app_id(a))
    if mine:
        return mine
    auto = auto_folder(a)
    return s.get("folder_renames", {}).get(auto, auto)


# All Apps folder sets: each mode has its own (Student: Classes & homework, Study…; Business: Documents, Mail &
# meetings…), and Settings › Dock & taskbar › Folders lets you pick any of them.
FOLDER_SCHEMES = {
    "type": ("By kind of app", {}),
    "student": ("Student", {"Office": "Classes & homework", "Learning": "Study", "Internet": "Research & web",
                            "Communication": "Friends & chat", "Media": "Music & videos", "Photos": "Photos & art",
                            "Games": "Free time", "Tools": "Tools", "System": "Settings & system"}),
    "business": ("Business", {"Office": "Documents", "Communication": "Mail & meetings", "Internet": "Web",
                              "Learning": "Training", "Media": "Media", "Photos": "Design", "Games": "Personal",
                              "Tools": "Tools", "System": "System"}),
    "media": ("Web & media", {"Media": "Watch & listen", "Photos": "Photos", "Internet": "Web", "Communication": "Chat",
                              "Games": "Games", "Office": "Documents", "Learning": "Learn", "Tools": "Tools",
                              "System": "System"}),
    "simple": ("Simple (fewer folders)", {"Office": "Work & study", "Learning": "Work & study", "Internet": "Internet & chat",
                                          "Communication": "Internet & chat", "Media": "Fun", "Photos": "Fun",
                                          "Games": "Fun", "Tools": "Tools", "System": "Tools"}),
}
MODE_FOLDERS = {"everyday": "type", "student": "student", "work": "business", "web": "media"}


def folder_scheme():
    s = settings()
    k = s.get("folder_scheme", "mode")
    return MODE_FOLDERS.get(s.get("mode", "everyday"), "type") if k == "mode" else k


def auto_folder(a):
    """The automatic folder for an app, named by the folder set in use (by mode, or the one you chose)."""
    base = _base_folder(a)
    return FOLDER_SCHEMES.get(folder_scheme(), FOLDER_SCHEMES["type"])[1].get(base, base)


def _base_folder(a):
    """The automatic folder for an app, from its categories and name."""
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


# ------------------------------------------------------------------ folders you arrange yourself (All Apps)

FOLDER_COLORS = [("theme", "Theme"), ("#F8C400", "Gold"), ("#2F6BFF", "Blue"), ("#14A37F", "Green"), ("#E5484D", "Red"),
                 ("#8E5CF7", "Purple"), ("#F08C2E", "Orange"), ("#E36E9A", "Rose"), ("#7A828E", "Grey")]


def folder_order(names):
    """Folders in your order (All Apps › folder menu › Move), then the usual order, then any others A–Z."""
    mine = [n for n in settings().get("folder_order", []) if n in names]
    rest = [n for n in FOLDER_ORDER if n in names and n not in mine]
    return mine + rest + sorted(n for n in names if n not in mine and n not in rest)


def folder_color(name):
    """The colour you picked for a folder, or (by default) its own colour so every folder looks different."""
    s = settings()
    c = s.get("folder_colors", {}).get(name)
    if c:
        return c
    if not s.get("folder_colors_auto", True) or name in ("VIP",):
        return "theme"
    pal = [code for code, _n in FOLDER_COLORS if code not in ("theme", "#7A828E")]
    import zlib
    return pal[zlib.crc32(name.encode()) % len(pal)]


def move_app_to_folder(a, folder):
    """Put an app in a folder (a new name makes a new folder). Back in its own folder = no override."""
    s = settings()
    assign = dict(s.get("folder_assign", {}))
    auto = auto_folder(a)
    if folder == s.get("folder_renames", {}).get(auto, auto):
        assign.pop(app_id(a), None)
    else:
        assign[app_id(a)] = folder
    save(folder_assign=assign)


def rename_folder(old, new):
    new = new.strip()
    if not new or new == old:
        return
    s = settings()
    assign = {k: (new if v == old else v) for k, v in s.get("folder_assign", {}).items()}
    renames = {k: (new if v == old else v) for k, v in s.get("folder_renames", {}).items()}
    if old in FOLDER_ORDER and old not in renames.values():
        renames[old] = new                    # an automatic folder: new apps of that kind go into it too
    colors = dict(s.get("folder_colors", {}))
    if old in colors:
        colors[new] = colors.pop(old)
    order = [new if n == old else n for n in s.get("folder_order", [])]
    save(folder_assign=assign, folder_renames=renames, folder_colors=colors, folder_order=order)


def remove_folder(name):
    """A folder you made: its apps go back to their own folders. An automatic folder: back to its usual name."""
    s = settings()
    assign = {k: v for k, v in s.get("folder_assign", {}).items() if v != name}
    renames = {k: v for k, v in s.get("folder_renames", {}).items() if v != name}
    colors = {k: v for k, v in s.get("folder_colors", {}).items() if k != name}
    order = [n for n in s.get("folder_order", []) if n != name]
    save(folder_assign=assign, folder_renames=renames, folder_colors=colors, folder_order=order)


def reset_folders():
    save(folder_assign={}, folder_renames={}, folder_colors={}, folder_order=[])


# ------------------------------------------------------------------ icons (gold VELTHON style)

# The phone launcher's VELTHON line icons (24x24 grid), so the laptop and the phone look alike.
VICONS = {'Phone': ('M6 3h3l1.5 5-2 1.5a12 12 0 0 0 6 6l1.5-2 5 1.5v3a2 2 0 0 1-2 2A17 17 0 0 1 4 5a2 2 0 0 1 2-2z', 'M15 4a5 5 0 0 1 5 5'), 'Messages': ('M4 5h16v11H9l-5 4z', 'M8 10h8'), 'Camera': ('M3 8h4l2-3h6l2 3h4v11H3z', 'M12 10a3 3 0 1 1 0 6a3 3 0 1 1 0-6'), 'Gallery': ('M4 4h16v16H4zM4 16l5-5 4 4 3-3 4 4', 'M15.5 8.5h.01'), 'Browser': ('M12 3a9 9 0 1 1 0 18a9 9 0 1 1 0-18M3 12h18', 'M12 3c3 3 3 15 0 18'), 'Store': ('M4 8h16l-1 12H5zM9 8a3 3 0 0 1 6 0', 'M9 12l3 4 3-4'), 'Mail': ('M3 6h18v12H3z', 'M3 6l9 7 9-7'), 'Calendar': ('M4 6h16v14H4zM4 10h16M8 3v4M16 3v4', 'M9 14h2v2H9z'), 'Clock': ('M12 3a9 9 0 1 1 0 18a9 9 0 1 1 0-18', 'M12 7v5l3 2'), 'Weather': ('M7 18a4 4 0 0 1 0-8 5 5 0 0 1 9.6-1.5A4 4 0 0 1 17 18z', 'M17 4v1M21 8h-1M20 5l-.7.7'), 'Music': ('M9 18V5l11-2v13', 'M6 21a3 3 0 1 1 0-6a3 3 0 1 1 0 6M17 19a3 3 0 1 1 0-6a3 3 0 1 1 0 6'), 'Files': ('M4 5h6l2 2h8v12H4z', 'M4 10h16'), 'Notes': ('M5 3h10l4 4v14H5z', 'M8 11h8M8 15h5'), 'Settings': ('M4 7h10M18 7h2M4 17h2M10 17h10', 'M16 5v4M8 15v4'), 'Wifi': ('M2 9a15 15 0 0 1 20 0M5 12.5a10 10 0 0 1 14 0', 'M8.5 16a5 5 0 0 1 7 0M12 19.5h.01'), 'Bluetooth': ('M7 7l10 10-5 4V3l5 4L7 17', 'M19 12h.01'), 'Flashlight': ('M7 3h10l-2 6v12H9V9z', 'M7 3l2 6h6'), 'Quiet': ('M20 14A8 8 0 0 1 10 4a8 8 0 1 0 10 10z', 'M15 4h3l-3 4h3'), 'Battery': ('M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z', 'M12 8l-2 4h4l-2 4'), 'Display': ('M7 3h10v18H7z', 'M10 18h4'), 'Location': ('M12 21s-7-6.5-7-12a7 7 0 0 1 14 0c0 5.5-7 12-7 12z', 'M12 7a2 2 0 1 1 0 4a2 2 0 1 1 0-4'), 'Spaces': ('M4 4h7v7H4zM13 13h7v7h-7zM4 13h7v7H4z', 'M13 4h7v7h-7z'), 'Search': ('M11 4a7 7 0 1 1 0 14a7 7 0 1 1 0-14', 'M16 16l4 4'), 'Play': ('M7 4l12 8-12 8z', 'M4 4v16'), 'Mute': ('M9 4a3 3 0 0 1 6 0v7a3 3 0 0 1-6 0z', 'M5 11a7 7 0 0 0 14 0M12 18v3'), 'Speaker': ('M4 9h4l5-4v14l-5-4H4z', 'M16 9a4 4 0 0 1 0 6M18.5 6.5a8 8 0 0 1 0 11'), 'Hold': ('M9 6v12', 'M15 6v12'), 'Add': ('M12 5v14', 'M5 12h14'), 'Keypad': ('M6 5h.01M12 5h.01M18 5h.01M6 11h.01M12 11h.01M18 11h.01M6 17h.01M18 17h.01', 'M12 17h.01'), 'Record': ('M12 4a8 8 0 1 1 0 16a8 8 0 1 1 0-16', 'M12 9.5a2.5 2.5 0 1 1 0 5a2.5 2.5 0 1 1 0-5'), 'Back': ('M15 5l-7 7 7 7', 'M15 5l-7 7'), 'Send': ('M4 12l16-8-6 16-2-7z', 'M12 13l8-9'), 'Delete': ('M9 5h11v14H9l-6-7z', 'M12 9l5 6M17 9l-5 6'), 'Contacts': ('M12 4a4 4 0 1 1 0 8a4 4 0 1 1 0-8M4 21a8 8 0 0 1 16 0', 'M9 21h6'), 'Recents': ('M12 3a9 9 0 1 1-9 9', 'M12 7v5l3 2M3 4v5h5'), 'Calc': ('M6 3h12v18H6z', 'M9 7h6M9 12h.01M12 12h.01M15 12h.01M9 16h.01M12 16h.01M15 16h.01'), 'Vault': ('M4 5h16v15H4zM12 9a3 3 0 1 1 0 6a3 3 0 1 1 0-6', 'M12 8V7M12 17v-1'), 'Copy': ('M8 8h12v12H8z', 'M4 16V4h12'), 'Edit': ('M4 20l4-1 11-11-3-3L5 16z', 'M14 7l3 3'), 'Terminal': ('M3 5h18v14H3z', 'M7 10l3 2-3 2M12 15h5'), 'Android': ('M6 11a6 6 0 0 1 12 0v8H6z', 'M9.5 8.5h.01M14.5 8.5h.01M8 4l1.5 2.2M16 4l-1.5 2.2'), 'Download': ('M4 15v5h16v-5', 'M12 4v11M7.5 10.5L12 15l4.5-4.5'), 'Trash': ('M5 7h14l-1.2 14H6.2zM9 7V4h6v3', 'M10 11v6M14 11v6'), 'Install': ('M4 15h16v5H4z', 'M12 3v9M8 8l4 4 4-4'), 'Document': ('M6 3h9l4 4v14H6z', 'M9 12h7M9 16h5'), 'Access': ('M12 3a9 9 0 1 1 0 18a9 9 0 1 1 0-18', 'M12 7.2h.01M8 10l4 1 4-1M12 11v3l-2.2 4M12 14l2.2 4'), 'Help': ('M12 3a9 9 0 1 1 0 18a9 9 0 1 1 0-18', 'M9.5 9.5a2.5 2.5 0 1 1 3.4 2.3c-.6.3-.9.8-.9 1.5v.7M12 16.8h.01'), 'AllApps': ('M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4z', 'M14 14h6v6h-6z')}

# VELTHON's own drawings for websites added as apps, so each web app has its own icon instead of the same globe.
VICONS.update({
    'Heart': ('M12 20s-7.5-4.6-7.5-10.2A4.3 4.3 0 0 1 12 7a4.3 4.3 0 0 1 7.5 2.8C19.5 15.4 12 20 12 20z', 'M7.5 12h2.5l1.2-2.2 1.8 4 1.2-1.8h2.3'),
    'AI': ('M12 3l1.8 4.7L18.5 9.5l-4.7 1.8L12 16l-1.8-4.7L5.5 9.5l4.7-1.8z', 'M18.5 15l.8 2 2 .8-2 .8-.8 2-.8-2-2-.8 2-.8z'),
    'Note': ('M5 4h14v12l-4 4H5z', 'M15 20v-4h4M8 9h8M8 13h5'),
    'Video': ('M3 6h18v12H3z', 'M10 9.5v5l4.5-2.5z'),
    'Chat': ('M12 3a9 9 0 1 1-4.5 16.8L3 21l1.3-4.3A9 9 0 0 1 12 3z', 'M9 9.5c.6 2.4 2.6 4.4 5 5'),
    'Team': ('M9 4a3 3 0 1 1 0 6a3 3 0 1 1 0-6M3 20a6 6 0 0 1 12 0', 'M16 5a2.5 2.5 0 1 1 0 5M17 14a5 5 0 0 1 4 5'),
    'School': ('M2 9l10-5 10 5-10 5z', 'M6 11v5c3 2.5 9 2.5 12 0v-5M22 9v6'),
    'Book': ('M3 5c3-1 6-1 9 1v14c-3-2-6-2-9-1zM21 5c-3-1-6-1-9 1v14c3-2 6-2 9-1z', 'M6 9h3M15 9h3'),
    'Cloud': ('M7 18a4 4 0 0 1 0-8 5 5 0 0 1 9.6-1.5A4 4 0 0 1 17 18z', 'M12 11v5M9.5 13.5L12 11l2.5 2.5'),
    'News': ('M4 5h13v14H6a2 2 0 0 1-2-2zM17 9h3v8a2 2 0 0 1-2 2', 'M7 9h7M7 12h7M7 15h4'),
    'Shop': ('M3 4h2l2.2 11h11L20 7H6', 'M9 20h.01M17 20h.01'),
    'Power': ('M7.1 6.6a8 8 0 1 0 9.8 0', 'M12 3v9'),
    'Restart': ('M19.5 12a7.5 7.5 0 1 1-2.2-5.3', 'M19.5 4v4.5H15'),
    'Lock': ('M5.5 11h13v10h-13z', 'M8.5 11V8a3.5 3.5 0 0 1 7 0v3M12 15v2'),
    'LogOut': ('M10 4H5v16h5', 'M14 8l4 4-4 4M18 12H9'),
    'Firmware': ('M7 7h10v10H7z', 'M10 3v4M14 3v4M10 17v4M14 17v4M3 10h4M3 14h4M17 10h4M17 14h4'),
    'Blank': ('M0 0', 'M0 0'),
})
WEB_ICONS = [(("google-play", "google play"), "Android"), (("microsoft-store", "microsoft store"), "Spaces"),
             (("youtube", "video", "netflix", "vimeo", "tv"), "Video"), (("gmail", "outlook", "mail", "proton"), "Mail"),
             (("whatsapp", "telegram", "messenger", "signal", "chat", "discord", "slack"), "Chat"),
             (("teams", "zoom", "meet", "webex"), "Team"), (("classroom", "school", "canvas", "moodle", "brightspace", "d2l", "khan"), "School"),
             (("wikipedia", "wiki", "dictionary", "books"), "Book"), (("drive", "dropbox", "onedrive", "icloud"), "Cloud"),
             (("docs", "word", "excel", "powerpoint", "office", "sheets", "slides"), "Document"), (("calendar",), "Calendar"), (("maps",), "Location"),
             (("photos",), "Gallery"), (("music", "spotify", "soundcloud"), "Music"), (("news", "cbc", "bbc", "cnn"), "News"),
             (("amazon", "shop", "store", "ebay", "walmart"), "Shop"), (("weather",), "Weather")]


def web_vicon(key):
    """A web app's VELTHON icon from its name; otherwise its first letter in a VELTHON tile (never the same globe for all)."""
    k = key.lower()
    for words, name in WEB_ICONS:
        if any(w in k for w in words):
            return name
    letter = next((ch for ch in k if ch.isalnum()), "w").upper()
    return "Letter:" + letter


APP_ICONS = {
    "folder": "Files", "inode-directory": "Files", "user-desktop-folder": "Files",
    "thunar": "Files", "foot": "Terminal",
    "mousepad": "Edit", "ristretto": "Gallery", "celluloid": "Play", "evince": "Document", "galculator": "Calc",
    "velthon-settings": "Settings", "velthon-android": "Android", "velthon-install": "Install", "velthon-launchpad": "AllApps",
    "velthon-search": "Search", "velthon-ai": "AI", "velthon-notes": "Notes", "velthon-calendar": "Calendar", "velthon-clock": "Clock", "velthon-study": "School",
    "velthon-calculator": "Calc", "velthon-recorder": "Record", "velthon-help": "Help", "help-browser": "Help", "preferences-desktop-accessibility": "Access", "audio-speakers": "Speaker",
    "guvcview": "Camera", "audacious": "Music", "lxtask": "Spaces", "xsane": "Copy", "simple-scan": "Copy",
    "abiword": "Notes", "gnumeric": "Calc", "org.xfce.screenshooter": "Gallery", "gnome-disks": "Files",
    "accessories-text-editor": "Notes", "input-mouse": "Spaces", "velthon-store": "Store", "system-software-install": "Store", "wine": "Spaces", "mail-unread": "Mail", "system-users": "Contacts", "preferences-system-notifications": "Quiet",
    "software-update-available": "Download", "printer": "Copy", "applications-system": "Settings", "drive-harddisk-system": "Files", "x-office-calendar": "Calendar", "preferences-system-time": "Clock", "calamares": "Install", "blueman-manager": "Bluetooth", "pavucontrol": "Speaker",
    "nm-connection-editor": "Wifi", "xarchiver": "Vault", "wdisplays": "Display", "user-trash": "Trash", "folder-download": "Download",
    "system-search": "Search", "android": "Android", "web-browser": "Browser", "accessories-calculator": "Calc",
    "network-wireless": "Wifi", "bluetooth": "Bluetooth", "video-display": "Display", "audio-volume-high": "Speaker",
    "preferences-desktop-theme": "Gallery", "user-desktop": "AllApps", "input-keyboard": "Keypad", "battery": "Battery",
    "computer": "Display", "emblem-default": "Recents", "preferences-system": "Settings", "display-brightness": "Weather",
    "weather-clear-night": "Quiet", "preferences-desktop-display": "Display", "audio-card": "Speaker", "zoom-in": "Search",
    "zoom-fit-best": "Spaces", "view-fullscreen": "Display", "list-add": "Add", "package-x-generic": "Store",
    "view-refresh": "Recents", "preferences-desktop-locale": "Keypad", "battery-good": "Battery", "battery-low": "Battery",
    "start-here": "AllApps", "cpu": "Spaces", "media-flash": "Vault", "drive-harddisk": "Files", "applications-graphics": "Gallery",
    "weather-few-clouds": "Weather", "text-x-generic": "Document", "media-playback-start": "Play",
}
CAT_ICONS = [("WebBrowser", "Browser"), ("FileManager", "Files"), ("TerminalEmulator", "Terminal"), ("TextEditor", "Edit"),
             ("Calculator", "Calc"), ("Email", "Mail"), ("Calendar", "Calendar"), ("Music", "Music"), ("Audio", "Music"),
             ("Video", "Play"), ("AudioVideo", "Play"), ("Photography", "Camera"), ("Graphics", "Gallery"), ("Viewer", "Gallery"),
             ("Office", "Document"), ("Chat", "Messages"), ("InstantMessaging", "Messages"), ("Telephony", "Phone"),
             ("Settings", "Settings"), ("System", "Settings"), ("Game", "Spaces"), ("Education", "Notes"), ("Utility", "Spaces")]


def vicon_for(a_or_name):
    if isinstance(a_or_name, str):
        return APP_ICONS.get(a_or_name) or (a_or_name if a_or_name in VICONS else None)
    aid = app_id(a_or_name).lower()
    if aid.startswith("velthon-web-"):
        return web_vicon((a_or_name.get_display_name() or "") + " " + aid[len("velthon-web-"):])
    for key in (aid, aid.split(".")[-1]):
        if key in APP_ICONS:
            return APP_ICONS[key]
    if aid.startswith("waydroid."):
        return None                     # Android apps keep their own icon, tinted
    # Apps with their own well-known icon (Firefox, Chrome, LibreOffice, VLC, Steam…) keep it, so they don't all
    # look alike: the VELTHON drawings are only for VELTHON's own apps and the system tools listed above.
    return None


# VELTHON Tiles: VELTHON's second icon design (Settings › Appearance › Icon design). Each icon is a rounded tile with
# a soft top-to-bottom gradient in a colour chosen for what the app does, and the VELTHON line drawing in white on it.
TILE_COLORS = {
    "Browser": "#2F6BFF", "Files": "#E9A23B", "Terminal": "#2B2E35", "Edit": "#F08C2E", "Notes": "#F2B705", "Calc": "#5B6470",
    "Mail": "#2F86F6", "Calendar": "#E5484D", "Clock": "#1F2430", "Music": "#E3466B", "Play": "#D93D5C", "Camera": "#3E4A59",
    "Gallery": "#8E5CF7", "Document": "#1F8F5F", "Messages": "#14A37F", "Phone": "#1FAE54", "Settings": "#6B7280",
    "Store": "#0E9DE0", "Android": "#3DA35D", "Install": "#C8A100", "Search": "#3A63D8", "Spaces": "#7A5AF8",
    "Vault": "#2D3748", "Weather": "#3BA0F0", "Copy": "#4C5A6B", "Battery": "#22A15B", "Keypad": "#4B5563",
    "AllApps": "#C8A100", "Recents": "#64748B", "Display": "#0EA5A5", "Trash": "#6B7280", "Download": "#0EA5A5",
    "Contacts": "#F08C2E", "Wifi": "#2F6BFF", "Bluetooth": "#2F6BFF", "Record": "#E5484D", "Help": "#0F9F8F", "Access": "#2F6BFF", "Speaker": "#7A5AF8",
}


def icon_style():
    return settings().get("icon_style", "glass")


def _tile_color(name):
    if name in TILE_COLORS:
        return TILE_COLORS[name]
    palette = ("#2F6BFF", "#14A37F", "#E5484D", "#8E5CF7", "#F08C2E", "#0EA5A5", "#E3466B", "#C8A100")
    return palette[int(hashlib.md5(name.encode()).hexdigest(), 16) % len(palette)]


ICON_WEIGHTS = [("thin", "Thin", 0.62), ("light", "Light", 0.8), ("regular", "Regular", 1.0), ("bold", "Bold", 1.25)]


def icon_weight():
    """How thick the lines of VELTHON's icons are (Settings › Appearance › Icon lines); Light by default."""
    k = settings().get("icon_weight", "light")
    return next((w for key, _n, w in ICON_WEIGHTS if key == k), 0.8)


def vicon_pixbuf(name, size, color, style=None):
    if name.startswith("Letter:"):
        # a website's first letter, drawn in the VELTHON line style
        ch = name[7:8] or "W"
        if (style or icon_style()) in ("glass", "colorglass", "velthon"):
            stl = style or icon_style()
            bg = "#141417" if stl == "velthon" else "#FFFFFF" if stl == "glass" else _tile_color(ch)
            op = "0.18" if stl == "glass" else "1"
            fg = color if stl in ("glass", "velthon") else "#FFFFFF"
            svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 48 48">'
                   f'<rect x="2" y="2" width="44" height="44" rx="13" fill="{bg}" fill-opacity="{op}"/>'
                   f'<rect x="2.6" y="2.6" width="42.8" height="42.8" rx="12.4" fill="none" stroke="{fg}" stroke-opacity="0.55" stroke-width="1.1"/>'
                   f'<text x="24" y="32" text-anchor="middle" font-family="Noto Sans" font-weight="400" font-size="22" fill="{fg}">{ch}</text></svg>')
        elif (style or icon_style()) == "tiles":
            base = _tile_color(ch)
            svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 48 48">'
                   f'<rect x="2" y="2" width="44" height="44" rx="13" fill="{base}"/>'
                   f'<text x="24" y="32.5" text-anchor="middle" font-family="Inter" font-weight="400" font-size="24" fill="#FFFFFF">{ch}</text></svg>')
        else:
            svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 24 24" fill="none">'
                   f'<rect x="3" y="3" width="18" height="18" rx="5.5" stroke="{color}" stroke-width="1.6"/>'
                   f'<text x="12" y="16.3" text-anchor="middle" font-family="Inter" font-weight="400" font-size="10.5" fill="{color}">{ch}</text></svg>')
        loader = GdkPixbuf.PixbufLoader.new_with_type("svg")
        loader.write(svg.encode())
        loader.close()
        return loader.get_pixbuf()
    line, accent = VICONS[name]
    k = icon_weight()
    st = style or icon_style()
    if st in ("glass", "colorglass", "velthon"):
        # the VELTHON launcher's icons: "glass" a frosted tile, lighter at the top, with the symbol in white (or the
        # colour you pick); "velthon" the dark tile with a thin gold rim and a gold symbol (VELTHON line icons);
        # "colorglass" a tile in the app's colour with a glassy highlight and a white symbol
        if st == "glass":
            top, bot, rim, sym = "#FFFFFF", "#FFFFFF", "#FFFFFF", color
        elif st == "velthon":
            top, bot, rim, sym = "#2A2A2F", "#0B0B0D", color, color
        else:
            base = _tile_color(name)
            r, g, b = (int(base[i:i + 2], 16) for i in (1, 3, 5))
            top = "#%02X%02X%02X" % tuple(min(255, int(c + (255 - c) * 0.28)) for c in (r, g, b))
            bot, rim, sym = base, "#FFFFFF", "#FFFFFF"
        op_top, op_bot = ("0.30", "0.10") if st == "glass" else ("1", "1")
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 48 48">'
               f'<defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{top}" stop-opacity="{op_top}"/>'
               f'<stop offset="1" stop-color="{bot}" stop-opacity="{op_bot}"/></linearGradient>'
               f'<linearGradient id="h" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#FFFFFF" stop-opacity="0.22"/>'
               f'<stop offset="0.5" stop-color="#FFFFFF" stop-opacity="0"/></linearGradient></defs>'
               f'<rect x="2" y="2" width="44" height="44" rx="13" fill="url(#g)"/>'
               f'<rect x="2" y="2" width="44" height="44" rx="13" fill="url(#h)"/>'
               f'<rect x="2.6" y="2.6" width="42.8" height="42.8" rx="12.4" fill="none" stroke="{rim}" stroke-opacity="0.55" stroke-width="1.1"/>'
               f'<g transform="translate(10 10) scale(1.1667)" fill="none" stroke="{sym}" stroke-linecap="round" stroke-linejoin="round">'
               f'<path d="{line}" stroke-width="{1.6 * k:.2f}"/><path d="{accent}" stroke-width="{1.8 * k:.2f}"/></g></svg>')
        loader = GdkPixbuf.PixbufLoader.new_with_type("svg")
        loader.write(svg.encode())
        loader.close()
        return loader.get_pixbuf()
    if st == "tiles":
        base = _tile_color(name)
        r, g, b = (int(base[i:i + 2], 16) for i in (1, 3, 5))
        top = "#%02X%02X%02X" % tuple(min(255, int(c + (255 - c) * 0.18)) for c in (r, g, b))
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 48 48">'
               f'<defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{top}"/>'
               f'<stop offset="1" stop-color="{base}"/></linearGradient></defs>'
               f'<rect x="2" y="2" width="44" height="44" rx="13" fill="url(#g)"/>'
               f'<rect x="2.5" y="2.5" width="43" height="43" rx="12.5" fill="none" stroke="#FFFFFF" stroke-opacity="0.16"/>'
               f'<g transform="translate(10 10) scale(1.1667)" fill="none" stroke="#FFFFFF" stroke-linecap="round" stroke-linejoin="round">'
               f'<path d="{line}" stroke-width="{1.7 * k:.2f}"/><path d="{accent}" stroke-width="{1.9 * k:.2f}"/></g></svg>')
        loader = GdkPixbuf.PixbufLoader.new_with_type("svg")
        loader.write(svg.encode())
        loader.close()
        return loader.get_pixbuf()
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" '
           f'stroke-linecap="round" stroke-linejoin="round"><path d="{line}" stroke="{color}" stroke-width="{1.6 * k:.2f}"/>'
           f'<path d="{accent}" stroke="{color}" stroke-width="{1.8 * k:.2f}"/></svg>')
    loader = GdkPixbuf.PixbufLoader.new_with_type("svg")
    loader.write(svg.encode())
    loader.close()
    return loader.get_pixbuf()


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


def _build():
    """VELTHON's installed version: part of each cached icon's name, so an update that changes icons redraws them."""
    global _BUILD
    try:
        return _BUILD
    except NameError:
        try:
            _BUILD = open("/usr/share/velthon/version").read().strip()
        except OSError:
            _BUILD = ""
        return _BUILD


_UI_SCALE = []


def ui_scale():
    """Screen pixels per layout pixel (2 on a 150-200% screen): icons are drawn with that many pixels so they stay
    sharp instead of being blown up and blurry."""
    if not _UI_SCALE:
        try:
            _UI_SCALE.append(max(1, int(Gdk.Display.get_default().get_monitor(0).get_scale_factor())))
        except Exception:
            _UI_SCALE.append(1)
    return _UI_SCALE[0]


def pb_scale(pb):
    try:
        return max(1, int(pb.get_option("velthon-scale") or 1))
    except Exception:
        return 1


def hidpi(pb, k=None):
    """Mark a pixbuf as drawn with k screen pixels per layout pixel (Gtk.Image then shows it sharp, at 1/k)."""
    k = k or ui_scale()
    if pb is not None and k > 1:
        try:
            pb.set_option("velthon-scale", str(k))
        except Exception:
            pass
    return pb


def paint_pixbuf(cr, pb, x, y):
    """Draw a pixbuf at (x, y) in layout pixels, sharp on high-density screens."""
    k = pb_scale(pb)
    cr.save()
    cr.translate(x, y)
    if k > 1:
        cr.scale(1 / k, 1 / k)
    Gdk.cairo_set_source_pixbuf(cr, pb, 0, 0)
    cr.paint()
    cr.restore()


def _image_from_pixbuf(pb):
    k = pb_scale(pb) if pb is not None else 1
    if k > 1:
        return Gtk.Image.new_from_surface(Gdk.cairo_surface_create_from_pixbuf(pb, k, None))
    return _ORIG_NEW_FROM_PIXBUF(pb)


def _set_from_pixbuf(img, pb):
    k = pb_scale(pb) if pb is not None else 1
    if k > 1:
        return img.set_from_surface(Gdk.cairo_surface_create_from_pixbuf(pb, k, None))
    return _ORIG_SET_FROM_PIXBUF(img, pb)


def _fit_on_screen(win):
    """A window bigger than the screen (large text or a small screen) is maximized instead, so its top and its
    buttons are never off the screen and its content scrolls inside."""
    try:
        try:
            gi.require_version("GtkLayerShell", "0.1")
            from gi.repository import GtkLayerShell
            if GtkLayerShell.is_layer_window(win):
                return False
        except Exception:
            pass
        if win.get_transient_for() is not None or win.get_type_hint() not in (Gdk.WindowTypeHint.NORMAL,):
            return False
        mon = Gdk.Display.get_default().get_monitor_at_window(win.get_window()) if win.get_window() else \
            Gdk.Display.get_default().get_monitor(0)
        wa = mon.get_workarea()
        mw, nw = win.get_preferred_width()
        mh, nh = win.get_preferred_height()
        a = win.get_allocation()
        if max(mh, a.height) > wa.height - 8 or max(mw, a.width) > wa.width - 8:
            win.maximize()
    except Exception:
        pass
    return False


_ORIG_SHOW_ALL = Gtk.Window.show_all


def _show_all(win):
    _ORIG_SHOW_ALL(win)
    GLib.idle_add(_fit_on_screen, win)


Gtk.Window.show_all = _show_all


# Tablet mode: the on-screen keyboard comes up by itself when a text box gets the focus (Search, Settings, the
# launcher…) and goes away when no text box has it, as on an Android tablet.
_OSK = {"t": 0}


def _osk(show):
    _OSK["t"] = 0
    try:
        with open(os.path.expanduser("~/.cache/velthon/osk-calls.log"), "a") as f:
            f.write(f"{time.strftime('%H:%M:%S')} {os.path.basename(sys.argv[0])} {'show' if show else 'hide'}\n")
    except Exception:
        pass
    try:
        subprocess.Popen(["velthon-keyboard", "show" if show else "hide"], stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError:
        pass
    return False


def _osk_focus(*args):
    widget = args[0] if args else None
    if not settings().get("tablet_active") or not isinstance(widget, Gtk.Entry) or not widget.get_editable():
        return True
    if _OSK["t"]:
        GLib.source_remove(_OSK["t"])
        _OSK["t"] = 0
    if widget.has_focus():
        _osk(True)
    else:
        # a moment later, and only if the focus moved inside this same window to something that isn't a text box
        # (another window taking the focus decides for itself)
        def later():
            top = widget.get_toplevel()
            if top is not None and top.is_active() and not isinstance(top.get_focus(), Gtk.Entry):
                _osk(False)
            _OSK["t"] = 0
            return False
        _OSK["t"] = GLib.timeout_add(350, later)
    return True


def _osk_window_focus(*args):
    """A window's focus moved (to a text box, or away from one)."""
    try:
        win, widget = args[0], (args[1] if len(args) > 1 else None)
        if settings().get("tablet_active"):
            if isinstance(widget, Gtk.Entry) and widget.get_editable():
                if _OSK["t"]:
                    GLib.source_remove(_OSK["t"])
                    _OSK["t"] = 0
                _osk(True)
            # (hiding is left to the text box losing the focus: another app's window moving its own focus, such
            #  as the home screen, must never take the keyboard away from the box you're typing in)
    except Exception:
        pass
    return True


def _osk_hooks():
    from gi.repository import GObject
    for typ, sig, cb in ((Gtk.Entry, "focus-in-event", _osk_focus), (Gtk.Entry, "focus-out-event", _osk_focus),
                         (Gtk.Entry, "button-release-event", _osk_focus),     # a tap on a box already focused
                         (Gtk.Window, "set-focus", _osk_window_focus)):
        try:
            GObject.add_emission_hook(typ, sig, cb)
        except Exception:
            pass


def _osk_shown_window(*args):
    """A window opening with a text box already focused (Search, All Apps): the keyboard comes up with it."""
    try:
        w = args[0]
        if settings().get("tablet_active") and isinstance(w, Gtk.Window):
            f = w.get_focus()
            if isinstance(f, Gtk.Entry) and f.get_editable():
                GLib.timeout_add(200, lambda: _osk(True))
    except Exception:
        pass
    return True


_osk_hooks()


def _osk_entry_init(orig):
    """Every text box made in a VELTHON app tells the on-screen keyboard when it gets or loses the finger's focus."""
    def init(self, *a, **k):
        orig(self, *a, **k)
        try:
            self.connect("focus-in-event", _osk_focus)
            self.connect("focus-out-event", _osk_focus)
            self.connect("button-release-event", _osk_focus)

            def mapped(w):
                if w.is_focus() and settings().get("tablet_active") and w.get_editable():
                    GLib.timeout_add(250, lambda: _osk(True))
            self.connect("map", mapped)

            def unmapped(w):            # the window with the box closed (Search done): the keyboard goes too
                if w.is_focus() and settings().get("tablet_active"):
                    _osk(False)
            self.connect("unmap", unmapped)
        except Exception:
            pass
    return init


Gtk.Entry.__init__ = _osk_entry_init(Gtk.Entry.__init__)
try:
    from gi.repository import GObject as _GO
    _GO.add_emission_hook(Gtk.Window, "map-event", _osk_shown_window)
except Exception:
    pass

_ORIG_NEW_FROM_PIXBUF = Gtk.Image.new_from_pixbuf
_ORIG_SET_FROM_PIXBUF = Gtk.Image.set_from_pixbuf
Gtk.Image.new_from_pixbuf = staticmethod(_image_from_pixbuf)
Gtk.Image.set_from_pixbuf = _set_from_pixbuf


def icon(a_or_name, size, gold=None):
    """Pixbuf for an app (or icon name) at `size` layout pixels, drawn at the screen's pixel density."""
    k = ui_scale()
    return hidpi(_icon(a_or_name, size * k, gold), k)


def _icon(a_or_name, size, gold=None):
    """Pixbuf for an app (or icon name) at `size`, gold-tinted when VELTHON gold icons are on."""
    s = settings()
    size = max(8, round(size * icon_scale()))     # Settings › Appearance › Icon size
    gold = s["gold_icons"] if gold is None else gold
    t = theme()
    theme_ = Gtk.IconTheme.get_default()
    if isinstance(a_or_name, str):
        gicon = Gio.ThemedIcon.new(a_or_name)
        key = a_or_name
    else:
        gicon = a_or_name.get_icon() or Gio.ThemedIcon.new("application-x-executable")
        key = (gicon.to_string() or "") + "|" + app_id(a_or_name)    # web apps share one icon name: keep them apart
    color = icon_color()
    tag = hashlib.md5(f"{key}|{size}|{gold}|{color}|{icon_style()}|{icon_weight()}|{_build()}".encode()).hexdigest()
    cached = os.path.join(CACHE, "icons", tag + ".png")
    if os.path.exists(cached):
        try:
            return GdkPixbuf.Pixbuf.new_from_file(cached)
        except Exception:
            pass
    if gold:
        vname = vicon_for(a_or_name)
        if vname:
            try:
                return vicon_pixbuf(vname, size, color)
            except Exception:
                pass
    pb = None
    try:
        info = theme_.lookup_by_gicon(gicon, size, Gtk.IconLookupFlags.FORCE_SIZE)
        if info:
            pb = info.load_icon()
    except Exception:
        pb = None
    if pb is None and isinstance(a_or_name, str) and a_or_name in VICONS:
        # VELTHON's own symbols (Modes, VIP, Wellbeing, AI…) when the theme's icon set has no such icon:
        # drawn as line icons in the theme colour instead of a blank "program" icon
        try:
            return vicon_pixbuf(a_or_name, size, t["accent"], style="line")
        except Exception:
            pass
    if pb is None:
        try:
            pb = theme_.load_icon("application-x-executable", size, Gtk.IconLookupFlags.FORCE_SIZE)
        except Exception:
            return None
    if pb.get_width() != size:
        pb = pb.scale_simple(size, size, GdkPixbuf.InterpType.BILINEAR)
    # Other projects' icons (app logos) are shown as their makers drew them, never recoloured (issue #27).
    # With the launcher's tile designs they sit, a little smaller, on the same tile as every other app.
    if gold and not isinstance(a_or_name, str) and icon_style() in ("glass", "velthon", "colorglass"):
        try:
            st = icon_style()
            fill, op = ("#FFFFFF", "0.20") if st == "glass" else ("#141417", "1") if st == "velthon" else ("#FFFFFF", "0.92")
            rim = "#FFFFFF" if st != "velthon" else t["accent"]
            svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 48 48">'
                   f'<rect x="2" y="2" width="44" height="44" rx="13" fill="{fill}" fill-opacity="{op}"/>'
                   f'<rect x="2.6" y="2.6" width="42.8" height="42.8" rx="12.4" fill="none" stroke="{rim}" stroke-opacity="0.5" stroke-width="1.1"/></svg>')
            loader = GdkPixbuf.PixbufLoader.new_with_type("svg")
            loader.write(svg.encode())
            loader.close()
            tile = loader.get_pixbuf().copy()
            inner = max(8, round(size * 0.64))
            small = pb.scale_simple(inner, inner, GdkPixbuf.InterpType.BILINEAR)
            off = (size - inner) // 2
            small.composite(tile, off, off, inner, inner, off, off, 1, 1, GdkPixbuf.InterpType.BILINEAR, 255)
            pb = tile
        except Exception:
            pass
    try:
        pb.savev(cached, "png", [], [])
    except Exception:
        pass
    return pb


# ------------------------------------------------------------------ running windows (labwc via wlrctl)
def refit_maximized(delay=0.45, apps=None, done=None):
    """When My Desktop AI opens or closes, full-size windows get narrower or wider. Chrome resizes its frame but can
    keep drawing the page at the old width (the right part cut off under the panel), so each full-size window is
    set to normal size and back to full size once, which makes every app lay the page out again."""
    def work():
        time.sleep(delay)
        try:
            out = subprocess.run(["wlrctl", "toplevel", "list", "state:maximized"], capture_output=True, text=True,
                                 timeout=3).stdout
        except Exception:
            return
        wins = []
        for line in out.splitlines():
            aid, _s, title = line.partition(": ")
            if not aid or aid.startswith("velthon") or (apps is not None and aid not in apps):
                continue
            wins.append([f"app_id:{aid}", f"title:{title}"] if title else [f"app_id:{aid}"])
        if not wins:
            return
        try:
            act = subprocess.run(["wlrctl", "toplevel", "list", "state:active"], capture_output=True, text=True,
                                 timeout=3).stdout.splitlines()
        except Exception:
            act = []
        key = ["wtype", "-M", "ctrl", "-M", "alt", "-M", "logo", "-k", "F12", "-m", "logo", "-m", "alt", "-m", "ctrl"]
        for m in wins:
            # labwc's own Toggle-maximize, twice (wlrctl can set full size but not take it off)
            if subprocess.run(["wlrctl", "toplevel", "focus", *m], capture_output=True, timeout=3).returncode != 0:
                continue
            time.sleep(0.05)
            subprocess.run(key, capture_output=True, timeout=3)
            time.sleep(0.12)
            subprocess.run(key, capture_output=True, timeout=3)
            time.sleep(0.05)
        if act:                              # the window you were in stays the one you're in
            aid, _s, title = act[0].partition(": ")
            subprocess.run(["wlrctl", "toplevel", "focus", f"app_id:{aid}"] + ([f"title:{title}"] if title else []),
                           capture_output=True, timeout=3)
        if done:
            GLib.idle_add(done)
    threading.Thread(target=work, daemon=True).start()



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


def _own_exe(a):
    """The program's name, only when this entry simply starts that program. A web app or shortcut that opens the
    browser with an address (firefox-esr --new-window https://…) must not count as open whenever the browser is,
    or every web app showed up in the Dock as open next to one Firefox window."""
    if app_id(a).lower().startswith("velthon-web-"):
        return ""
    args = [t for t in (a.get_commandline() or "").split()[1:] if not (t.startswith("%") and len(t) == 2)]
    return "" if args else os.path.basename((a.get_executable() or "")).lower()


def is_running(a, ids):
    aid = app_id(a).lower()
    wm = (a.get_string("StartupWMClass") or "").lower()
    keys = {aid, aid.split(".")[-1], wm, _own_exe(a)} - {""}
    if aid.startswith("velthon-web-"):
        keys = {wm} - {""}             # a web app is open only when its own window (its class) is
    return bool(keys & ids)


def launch(a):
    """Focus the app if it is already open, otherwise start it."""
    note_recent(a)
    bar = {"velthon-web-microsoft-store": "microsoft", "velthon-web-google-play": "play"}.get(app_id(a).lower())
    if bar:          # the store's page runs in the browser: VELTHON's bar shows what can be installed here
        subprocess.Popen(["velthon-storebar", bar], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    ids = running_ids()
    if is_running(a, ids):
        for key in (app_id(a), a.get_string("StartupWMClass"), _own_exe(a)):
            if key and subprocess.run(["wlrctl", "toplevel", "focus", f"app_id:{key}"], capture_output=True).returncode == 0:
                return
    try:
        a.launch([], Gdk.Display.get_default().get_app_launch_context())
    except Exception:
        subprocess.Popen(["gtk-launch", app_id(a)], start_new_session=True)


def close_app(a):
    for key in (app_id(a), a.get_string("StartupWMClass"), _own_exe(a)):
        if key:
            subprocess.run(["wlrctl", "toplevel", "close", f"app_id:{key}"], capture_output=True)


def low_memory():
    """True on laptops with less than about 3.5 GB of memory: helpers there are not kept waiting in memory."""
    try:
        for line in open("/proc/meminfo"):
            if line.startswith("MemTotal:"):
                return int(line.split()[1]) < 7_000_000
    except (OSError, ValueError):
        pass
    return False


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
    if not settings().get("weather", True):
        return None
    try:
        with open(WEATHER_FILE) as f:
            return json.load(f)
    except Exception:
        return None


def _get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "VELTHON-OS"})
    with urllib.request.urlopen(req, timeout=10) as r:
        return json.loads(r.read().decode())


def wifi_location():
    """Where this laptop is, from the Wi-Fi networks it can hear (BeaconDB, the open successor of Mozilla's location
    service; only network IDs and signal strengths are sent, never names or passwords). Kept for 6 hours.
    {"latitude", "longitude", "city", "country_code"} or None."""
    import time as _t
    cache = os.path.join(os.path.expanduser("~"), ".cache", "velthon", "location.json")
    try:
        c = json.load(open(cache))
        if _t.time() - c.get("at", 0) < 6 * 3600:
            return c
    except Exception:
        pass
    try:
        out = subprocess.run(["nmcli", "-t", "-f", "BSSID,SIGNAL", "dev", "wifi", "list", "--rescan", "auto"],
                             capture_output=True, text=True, timeout=15).stdout
    except Exception:
        return None
    aps = []
    for line in out.splitlines():
        line = line.replace("\\:", "-")
        bssid, _sep, sig = line.rpartition(":")
        if re.match(r"^([0-9A-Fa-f]{2}-){5}[0-9A-Fa-f]{2}$", bssid) and sig.isdigit():
            aps.append({"macAddress": bssid.replace("-", ":").lower(), "signalStrength": int(sig) // 2 - 100})
    if len(aps) < 2:
        return None
    try:
        import urllib.request
        req = urllib.request.Request("https://api.beacondb.net/v1/geolocate",
                                     data=json.dumps({"considerIp": False, "wifiAccessPoints": aps[:20]}).encode(),
                                     headers={"Content-Type": "application/json", "User-Agent": "VELTHON-OS"})
        with urllib.request.urlopen(req, timeout=12) as r:
            j = json.loads(r.read().decode())
        lat, lon = j["location"]["lat"], j["location"]["lng"]
        if j.get("accuracy", 0) > 20000:
            return None
        g = {"latitude": lat, "longitude": lon, "city": "", "country_code": "", "at": _t.time()}
        try:
            rv = _get(f"https://api.bigdatacloud.net/data/reverse-geocode-client?latitude={lat}&longitude={lon}&localityLanguage=en")
            g["city"] = rv.get("city") or rv.get("locality") or ""
            g["country_code"] = rv.get("countryCode", "")
        except Exception:
            pass
        os.makedirs(os.path.dirname(cache), exist_ok=True)
        json.dump(g, open(cache, "w"))
        return g
    except Exception:
        return None


def restart_pending():
    """The installed VELTHON version when it is newer than the one this start is running (an update is waiting for a
    restart), else None."""
    try:
        inst = open("/usr/share/velthon/version").read().strip()
    except OSError:
        return None
    if not inst:
        return None
    try:
        # the version this start began with (written at boot): different from the installed one → restart needed
        booted = open("/run/velthon-booted-version").read().strip()
        return inst if booted and inst != booted else None
    except OSError:
        pass
    try:
        # no note from boot: compare with the boot time itself (btime is wall-clock, so sleep doesn't confuse it;
        # /proc/uptime leaves sleep out, which made old updates look new on a laptop that sleeps)
        btime = next(int(l.split()[1]) for l in open("/proc/stat") if l.startswith("btime"))
        if os.path.getmtime("/usr/share/velthon/version") > btime + 30:
            return inst
    except (OSError, ValueError, StopIteration):
        pass
    return None


def boot_id():
    try:
        return open("/proc/sys/kernel/random/boot_id").read().strip()
    except OSError:
        return ""


def updates_status():
    """The Software updates line. "Restart to finish" belongs to the start it was written in: after a restart it
    becomes "You're up to date: VELTHON build N" (unless the update still waits, which restart_pending tells)."""
    s = settings()
    text = s.get("updates_status", "")
    import re
    m = re.search(r"build (\d+)", text)
    if m and ("ready" in text or "available" in text.lower()):
        # "VELTHON build N is ready" once this laptop already runs build N or later (installed another way)
        try:
            from velthon import whatsnew
            run = whatsnew.build(whatsnew.running()).split(".")[0]
            if run.isdigit() and int(run) >= int(m.group(1)):
                text = f"You're up to date: VELTHON build {run}."
                save(updates_status=text, updates_boot=boot_id())
                return text
        except Exception:
            pass
    if ("restart" in text.lower() or text.startswith("Updates installed")) and s.get("updates_boot") != boot_id() \
            and not restart_pending():
        try:
            from velthon import whatsnew
            b = whatsnew.build(whatsnew.running()).split(".")[0]
            text = f"You're up to date: VELTHON build {b}." if b else "You're up to date."
        except Exception:
            text = "You're up to date."
        save(updates_status=text, updates_boot=boot_id())
    return text


def chrome_default():
    """Google Chrome becomes the default browser by itself as soon as it is installed (from its website, the App
    Center or Flathub), and takes Firefox's place in the Dock — unless you chose another browser in Settings ›
    Default apps (that choice is kept)."""
    s = settings()
    if s.get("browser_chosen") and s.get("browser_chosen") != "auto":
        return False
    dirs = os.environ.get("XDG_DATA_DIRS", "/usr/local/share:/usr/share").split(":") + [
        os.path.expanduser("~/.local/share"), "/var/lib/flatpak/exports/share", os.path.expanduser("~/.local/share/flatpak/exports/share")]
    have = [d for d in ("google-chrome.desktop", "com.google.Chrome.desktop")
            if any(os.path.exists(os.path.join(p, "applications", d)) for p in dirs)]
    if not have:
        return False
    d = have[0]
    cur = subprocess.run(["xdg-settings", "get", "default-web-browser"], capture_output=True, text=True).stdout.strip()
    if cur != d:
        subprocess.run(["xdg-settings", "set", "default-web-browser", d], capture_output=True)
        for t in ("x-scheme-handler/http", "x-scheme-handler/https", "text/html", "application/xhtml+xml"):
            subprocess.run(["xdg-mime", "default", d, t], capture_output=True)
    pins = list(s.get("dock_pins", []))
    app = d[:-8]
    if app not in pins:
        pins = [app if p in ("firefox-esr", "firefox") else p for p in pins] if any(p in ("firefox-esr", "firefox") for p in pins) else [app] + pins
        save(dock_pins=pins, browser_chosen="auto")
    elif not s.get("browser_chosen"):
        save(browser_chosen="auto")
    return cur != d


def holiday_country():
    """The country whose public holidays the Calendar shows: chosen in Settings › Date & time, or found from where the
    laptop is (Wi-Fi location, then the language setting)."""
    c = settings().get("holiday_country", "auto")
    if c and c != "auto":
        return c
    try:
        loc = json.load(open(os.path.join(os.path.expanduser("~"), ".cache", "velthon", "location.json")))
        if loc.get("country_code"):
            return loc["country_code"].upper()
    except Exception:
        pass
    w = weather_cached() or {}
    if w.get("country_code"):
        return w["country_code"].upper()
    lang = os.environ.get("LANG", "")
    m = re.match(r"[a-z]{2}_([A-Z]{2})", lang)
    return m.group(1) if m else "US"


def holiday_countries():
    """[(code, name)] of every country with a public-holiday calendar."""
    try:
        from holidays import registry
        out = {}
        for mod, v in registry.COUNTRIES.items():
            out[v[1]] = mod.replace("_", " ").title()
        return sorted(out.items(), key=lambda x: x[1])
    except Exception:
        try:
            import holidays
            return sorted((c, c) for c in holidays.list_supported_countries() if len(c) == 2)
        except Exception:
            return []


_HOL = {}


def holidays_on(day):
    """Public holiday names on a date for the chosen country (offline, from the python3-holidays calendar)."""
    country = holiday_country()
    key = (country, day.year)
    if key not in _HOL:
        try:
            import holidays
            lang = (os.environ.get("LANG") or "en_US").split(".")[0]
            h = holidays.country_holidays(country, years=day.year)
            langs = list(getattr(h, "supported_languages", ()) or [])
            # names in your language where the calendar has them, otherwise English
            pick = next((l for l in (lang, lang[:2]) if l in langs), None) or \
                next((l for l in langs if l.startswith(lang[:2])), None) or \
                next((l for l in ("en_US", "en_GB", "en") if l in langs), None)
            _HOL[key] = holidays.country_holidays(country, years=day.year, language=pick) if pick else h
        except Exception:
            _HOL[key] = {}
    h = _HOL[key].get(day)
    return [x.strip() for x in h.split(";")] if h else []


def open_forecast():
    """The full forecast for where you are, on a public weather site (weather.com takes the exact spot)."""
    w = weather_cached() or {}
    if w.get("lat") is not None and w.get("lon") is not None:
        url = f"https://weather.com/weather/today/l/{float(w['lat']):.3f},{float(w['lon']):.3f}"
    else:
        import urllib.parse
        url = "https://weather.com/search?query=" + urllib.parse.quote(w.get("city") or "weather")
    subprocess.Popen(["xdg-open", url], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def find_places(q):
    """Towns and cities matching what was typed, for the list under the city box: [(label, lat, lon, cc)], biggest
    first, with the province or state so two places of the same name can be told apart."""
    import urllib.parse
    try:
        res = _get("https://geocoding-api.open-meteo.com/v1/search?count=8&language=en&format=json&name="
                   + urllib.parse.quote(q)).get("results") or []
    except Exception:
        return []
    out, seen = [], set()
    for g in res:
        parts = [g.get("name", "")]
        if g.get("admin1") and g.get("admin1") != g.get("name"):
            parts.append(g["admin1"])
        if g.get("country"):
            parts.append(g["country"])
        label = ", ".join(p for p in parts if p)
        if label in seen:
            continue
        seen.add(label)
        out.append((label, float(g["latitude"]), float(g["longitude"]), (g.get("country_code") or "").upper()))
    # places in your own country first (from where the weather last found you, else the time zone), so
    # "Gravenhurst" in Ontario comes before the one in England
    home = ""
    try:
        home = (weather_cached() or {}).get("country_code", "") or ""
    except Exception:
        pass
    if not home:
        try:
            tz = os.path.realpath("/etc/localtime").split("zoneinfo/")[-1]
            for line in open("/usr/share/zoneinfo/zone1970.tab"):
                f = line.split("\t")
                if len(f) > 2 and f[2].strip() == tz:
                    home = f[0].split(",")[0]
                    break
        except OSError:
            pass
    if home:
        out.sort(key=lambda p: p[3] != home.upper())
    return out


def refresh_weather(done=None):
    """Fetch in a thread; call done(weather) on the GTK thread.
    Finds where you are from the Wi-Fi networks around (BeaconDB, accurate to a street or two; the internet
    address is often a town 20 km away), else from the internet address (get.geojs.io); Open-Meteo gives the
    weather. Nothing is
    asked when weather is off in Settings › Appearance."""
    def work():
        w = None
        if not settings().get("weather", True):
            if done:
                GLib.idle_add(done, None)
            return
        try:
            s = settings()
            want = (s.get("weather_city") or "").strip()      # Settings › Weather: your city, or found from the internet address
            approx = False
            place = s.get("weather_place") or {}
            if want and place.get("label") == want and place.get("lat") is not None:
                # picked from the list: its exact position
                lat, lon, city = place["lat"], place["lon"], want.split(",")[0]
                g = {"country_code": place.get("cc", "")}
            elif want:
                p = find_places(want)
                if not p:
                    raise ValueError("place not found")
                lat, lon, city, g = p[0][1], p[0][2], p[0][0].split(",")[0], {"country_code": p[0][3]}
            else:
                g = wifi_location()
                approx = not g
                if not g:              # no Wi-Fi fix: the internet address, which can be a town or two away
                    g = _get("https://get.geojs.io/v1/ip/geo.json")
                lat, lon, city = g["latitude"], g["longitude"], g.get("city", "")
            unit = s.get("temp_unit", "auto")
            if unit == "auto":
                unit = "f" if (g.get("country_code") or g.get("country") or "") in ("US", "United States") else "c"
            j = _get(f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&current=temperature_2m,weather_code,is_day,wind_speed_10m,wind_direction_10m&wind_speed_unit=kmh"
                     f"&daily=weather_code,temperature_2m_max,temperature_2m_min&forecast_days=6&timezone=auto"
                     + ("&temperature_unit=fahrenheit" if unit == "f" else ""))
            c = j["current"]
            dly = j.get("daily", {})
            days = [{"date": dly["time"][i], "code": dly["weather_code"][i], "max": round(dly["temperature_2m_max"][i]),
                     "min": round(dly["temperature_2m_min"][i])} for i in range(len(dly.get("time", [])))]
            w = {"temp": round(c["temperature_2m"]), "code": c["weather_code"], "is_day": c["is_day"] == 1, "city": city,
                 "country_code": (g.get("country_code") or "").upper(),
                 "wind": round(c.get("wind_speed_10m") or 0), "wind_dir": c.get("wind_direction_10m") or 0,
                 "unit": unit, "days": days, "at": time.time(), "approx": approx, "lat": lat, "lon": lon}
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
        ("Choose a mode: Everyday, Student, Work or Web", settings().get("mode_chosen", False), ["velthon-settings", "modes"]),
        ("Choose your theme", os.path.exists(os.path.join(CONF_DIR, "theme-chosen")), ["velthon-settings", "appearance"]),
    ]


# My Desktop AI writes its width here while it is open (the desktop makes room for it)
AIPANEL_FILE = os.path.join(os.environ.get("XDG_RUNTIME_DIR") or "/tmp", "velthon-aipanel")


def single_instance(name, msg="toggle"):
    """Return True if we are the only copy; otherwise send the running copy msg (default "toggle") and return False."""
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
            c.sendall(msg.encode()[:500])
            c.close()
        except OSError:
            pass
        return None


def on_message(sock, callback):
    def ready(_fd, _cond):
        conn, _ = sock.accept()
        msg = conn.recv(512).decode(errors="ignore")
        conn.close()
        callback(msg)
        return True
    GLib.io_add_watch(sock.fileno(), GLib.IO_IN, ready)


def which(cmd):
    return shutil.which(cmd) is not None


def velthon_menu(ev):
    """Right-click on the VELTHON logo (Dock, taskbar): All Apps, Settings and the power actions."""
    from gi.repository import Gtk as _G
    m = _G.Menu()

    def add(label, *cmd):
        mi = _G.MenuItem(label=label)
        mi.connect("activate", lambda *_: run(*cmd))
        m.append(mi)
    add("All Apps", "velthon-launchpad")
    add("Settings", "velthon-settings")
    m.append(_G.SeparatorMenuItem())
    add("Lock", "velthon-session", "lock")
    try:          # more than one person on this laptop: go to the sign-in screen, this session stays open
        n = sum(1 for l in open("/etc/passwd") if 1000 <= int(l.split(":")[2]) < 60000
                and not l.rstrip().endswith(("nologin", "false")))
    except Exception:
        n = 1
    if n >= 2:
        add("Switch user", "dm-tool", "switch-to-greeter")
    add("Sleep", "velthon-session", "do-power", "suspend")
    add("Restart", "velthon-session", "do-power", "reboot")
    add("Shut down", "velthon-session", "do-power", "poweroff")
    add("More power options…", "velthon-session", "power")
    m.show_all()
    m.popup_at_pointer(ev)
    return m


def add_to_desktop(a):
    """A shortcut for the app in the Desktop folder (shown on the desktop), ready to open with a click."""
    import shutil as _sh
    src = a.get_filename() if hasattr(a, "get_filename") else None
    if not src:
        return False
    d = os.path.join(HOME, "Desktop")
    try:
        d = subprocess.run(["xdg-user-dir", "DESKTOP"], capture_output=True, text=True, timeout=2).stdout.strip() or d
    except Exception:
        pass
    os.makedirs(d, exist_ok=True)
    dst = os.path.join(d, os.path.basename(src))
    _sh.copyfile(src, dst)
    os.chmod(dst, 0o755)
    subprocess.run(["gio", "set", dst, "metadata::trusted", "true"], capture_output=True)
    return True


def app_menu(a, ev, changed=None, extra=None):
    """Right-click on an app anywhere (Start, All Apps, search): Open, Pin to Start, Dock, VIP, Desktop.
    The menu is kept on the module so it stays open (a menu nobody holds closes straight away)."""
    from gi.repository import Gtk as _G
    global _APP_MENU
    m = _G.Menu()
    s = settings()
    aid = app_id(a)
    pins = list(s.get("dock_pins", []))
    start = list(s.get("start_pins") or s.get("dock_pins", []))

    def add(label, fn):
        mi = _G.MenuItem(label=label)
        mi.connect("activate", lambda *_: (fn(), changed and changed()))
        m.append(mi)
    add("Open", lambda: launch(a))
    m.append(_G.SeparatorMenuItem())
    if aid in start:
        add("Unpin from Start", lambda: save(start_pins=[p for p in start if p != aid]))
    else:
        add("Pin to Start", lambda: save(start_pins=start + [aid]))
    if aid in pins:
        add("Remove from Dock", lambda: save(dock_pins=[p for p in pins if p != aid]))
    else:
        add("Add to Dock", lambda: save(dock_pins=pins + [aid]))
    add("Remove from VIP" if is_vip(a) else "Add to VIP  \u2605", lambda: toggle_vip(a))
    add("Add to desktop", lambda: add_to_desktop(a))
    for item in extra or []:
        m.append(item)
    m.show_all()
    m.popup_at_pointer(ev)
    _APP_MENU = m
    return m


_APP_MENU = None


def file_vicon(path):
    """The VELTHON symbol for a file, by its kind (never an app's logo)."""
    if os.path.isdir(path):
        return "Files"
    ext = os.path.splitext(path)[1].lower()
    return ("Gallery" if ext in (".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".heic") else
            "Music" if ext in (".mp3", ".ogg", ".flac", ".wav", ".m4a") else
            "Video" if ext in (".mp4", ".mkv", ".webm", ".avi", ".mov") else
            "Vault" if ext in (".zip", ".tar", ".gz", ".xz", ".7z", ".rar") else
            "Android" if ext == ".apk" else
            "Install" if ext in (".exe", ".msi", ".deb", ".appimage", ".rpm") else
            "Calc" if ext in (".xlsx", ".xls", ".ods", ".csv") else
            "Display" if ext in (".pptx", ".ppt", ".odp") else
            "Terminal" if ext in (".sh", ".py", ".log", ".json") else "Document")


def people():
    """The people who sign in on this laptop: [(user, full name)], first-made (the owner) first."""
    out = []
    try:
        for l in open("/etc/passwd"):
            f = l.rstrip("\n").split(":")
            if len(f) > 6 and 1000 <= int(f[2]) < 60000 and not f[6].endswith(("nologin", "false")):
                out.append((int(f[2]), f[0], (f[4].split(",")[0] or f[0])))
    except (OSError, ValueError):
        pass
    return [(u, n) for _i, u, n in sorted(out)]


def switch_user():
    """The sign-in screen, to open the other space (personal or work); this one stays open behind it."""
    run("dm-tool", "switch-to-greeter")


def friendly_error(out, what="That"):
    """A plain-language reason for a failed task; the technical output is kept in ~/.cache/velthon/errors.log."""
    text = (out or "").strip()
    try:
        os.makedirs(os.path.join(HOME, ".cache", "velthon"), exist_ok=True)
        with open(os.path.join(HOME, ".cache", "velthon", "errors.log"), "a") as f:
            import time as _t
            f.write(f"--- {_t.strftime('%Y-%m-%d %H:%M')} {what}\n{text[-4000:]}\n")
    except OSError:
        pass
    low = text.lower()
    if any(k in low for k in ("not authorized", "dismissed", "authentication failure")):
        return "The password wasn't accepted, so nothing was changed."
    if any(k in low for k in ("no space left", "errno 28", "not enough free space", "disk full")):
        return "There isn't enough free space. Free some in Settings › Storage › Free up space."
    if any(k in low for k in ("could not resolve", "temporary failure", "failed to fetch", "connection", "timed out",
                              "network is unreachable", "urlopen", "name or service not known", "403", "404")):
        return "It couldn't reach the internet or the download server. Check the Wi-Fi and try again."
    if "could not get lock" in low or "dpkg was interrupted" in low or "lock-frontend" in low:
        return "Another install or update is running. Try again in a few minutes."
    if "unmet dependencies" in low or "broken packages" in low or "held broken" in low:
        return "Something it needs couldn't be added. Install the latest VELTHON update, then try again."
    if "not a valid" in low or "corrupt" in low or "invalid" in low:
        return "The file looks damaged or isn't the right kind of file."
    return "Something went wrong. Try again; the details were saved for VELTHON support."



def velthon_tile_pixbuf(size):
    k = ui_scale()
    return hidpi(_velthon_tile_pixbuf(size * k), k)


def _velthon_tile_pixbuf(size):
    """The VELTHON button (Dock, taskbar, shelf): the official VELTHON mark, always in its own colours (black and
    gold, never inverted or recoloured), on a light tile so it reads on any dark or light bar. The tile is a different
    colour from the app tiles, so the VELTHON button stands apart."""
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 48 48">'
           '<defs><linearGradient id="p" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#FFFFFF"/>'
           '<stop offset="1" stop-color="#F3EEE2"/></linearGradient></defs>'
           '<rect x="2" y="2" width="44" height="44" rx="13" fill="url(#p)"/>'
           '<rect x="2.5" y="2.5" width="43" height="43" rx="12.5" fill="none" stroke="#F8C400" stroke-opacity="0.85" stroke-width="1.2"/></svg>')
    try:
        loader = GdkPixbuf.PixbufLoader.new_with_type("svg")
        loader.write(svg.encode())
        loader.close()
        tile = loader.get_pixbuf().copy()
    except Exception:
        tile = None
    mark_px = int(size * 0.64)
    try:
        m = GdkPixbuf.Pixbuf.new_from_file_at_size(os.path.join(SHARE, "brand", "velthon-mark.svg"), mark_px, mark_px)
    except Exception:
        return tile
    if tile is None:
        return m
    x, y = (size - m.get_width()) // 2, (size - m.get_height()) // 2
    m.composite(tile, x, y, m.get_width(), m.get_height(), x, y, 1, 1, GdkPixbuf.InterpType.HYPER, 255)
    return tile
