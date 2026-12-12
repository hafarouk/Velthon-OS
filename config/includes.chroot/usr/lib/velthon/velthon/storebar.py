"""VELTHON bar for the Microsoft Store and Google Play windows.

Those store pages run in the browser. Microsoft Store apps install only on Windows, so the page only offers
"Copy link". This small bar sits in the corner while a store window is open, reads which app's page is showing
(from the window title) and offers what VELTHON can do with it: find the same app in App Center (Linux, Android
and Windows programs) or add its website as an app. It closes by itself when the store window closes.

velthon-storebar microsoft|play"""
import os
import re
import subprocess
import sys

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import GLib, Gtk, GtkLayerShell  # noqa: E402

sys.path.insert(0, "/usr/lib/velthon")
from velthon import common as C  # noqa: E402

STORES = {
    # key: (name, icon, how a page title for one app ends, words that mean "not an app page")
    "microsoft": ("Microsoft Store", "Spaces", re.compile(r"\s+[-–|]\s+.*Microsoft Store\s*$", re.I),
                  {"microsoft store", "apps", "games", "home", "themes", "about", "search results"}),
    "play": ("Google Play", "Android", re.compile(r"\s+[-–|]\s+(Apps on )?Google Play\s*$", re.I),
             {"google play", "apps", "games", "kids", "books", "my apps", "search results"}),
}

# apps that also work as a website: "use it as an app" adds it to All Apps and the Dock
WEB = {
    "chatgpt": "https://chatgpt.com", "claude": "https://claude.ai", "copilot": "https://copilot.microsoft.com",
    "microsoft copilot": "https://copilot.microsoft.com", "gemini": "https://gemini.google.com",
    "google gemini": "https://gemini.google.com", "perplexity": "https://www.perplexity.ai",
    "spotify": "https://open.spotify.com", "spotify music": "https://open.spotify.com",
    "whatsapp": "https://web.whatsapp.com", "messenger": "https://www.messenger.com",
    "telegram": "https://web.telegram.org", "telegram desktop": "https://web.telegram.org",
    "discord": "https://discord.com/app", "slack": "https://app.slack.com", "zoom": "https://app.zoom.us/wc",
    "zoom workplace": "https://app.zoom.us/wc", "microsoft teams": "https://teams.microsoft.com",
    "teams": "https://teams.microsoft.com", "outlook": "https://outlook.live.com", "outlook for windows": "https://outlook.live.com",
    "microsoft outlook": "https://outlook.live.com", "word": "https://www.office.com/launch/word",
    "excel": "https://www.office.com/launch/excel", "powerpoint": "https://www.office.com/launch/powerpoint",
    "onenote": "https://www.onenote.com/notebooks", "microsoft 365 (office)": "https://www.office.com",
    "microsoft 365": "https://www.office.com", "microsoft to do": "https://to-do.live.com",
    "onedrive": "https://onedrive.live.com", "clipchamp": "https://app.clipchamp.com", "canva": "https://www.canva.com",
    "figma": "https://www.figma.com", "notion": "https://www.notion.so", "netflix": "https://www.netflix.com",
    "disney+": "https://www.disneyplus.com", "prime video": "https://www.primevideo.com",
    "amazon prime video": "https://www.primevideo.com", "youtube": "https://www.youtube.com",
    "youtube music": "https://music.youtube.com", "instagram": "https://www.instagram.com",
    "facebook": "https://www.facebook.com", "tiktok": "https://www.tiktok.com", "x": "https://x.com",
    "pinterest": "https://www.pinterest.com", "linkedin": "https://www.linkedin.com", "snapchat": "https://web.snapchat.com",
    "duolingo": "https://www.duolingo.com", "gmail": "https://mail.google.com", "google drive": "https://drive.google.com",
    "google classroom": "https://classroom.google.com", "google docs": "https://docs.google.com",
    "dropbox": "https://www.dropbox.com/home", "trello": "https://trello.com", "todoist": "https://app.todoist.com",
    "evernote": "https://www.evernote.com/client/web", "grammarly": "https://app.grammarly.com",
    "adobe express": "https://new.express.adobe.com", "photoshop express": "https://new.express.adobe.com",
}

CSS = """
.sb { background: alpha(@sb_bg, 0.96); border: 1px solid alpha(@sb_accent, 0.55); border-radius: 18px; padding: 14px 16px; }
.sb-title { color: @sb_text; font-size: 1.05em; }
.sb-note { color: alpha(@sb_text, 0.72); font-size: 0.9em; }
.sb button { border-radius: 12px; padding: 6px 14px; }
.sb button.flat, .sb button.flat label { color: @sb_text; padding: 2px 8px; }
"""


def name_from_title(store, title):
    _, _, tail, generic = STORES[store]
    title = (title or "").strip()
    if not tail.search(title):
        return ""
    name = tail.sub("", title).strip()
    # "ChatGPT - Free download and Install on Windows" → "ChatGPT"
    name = re.split(r"\s+[-–|]\s+", name)[0].strip()
    return "" if name.lower() in generic else name


def store_titles(store):
    """Titles of the open windows that belong to this store."""
    try:
        out = subprocess.run(["wlrctl", "toplevel", "list"], capture_output=True, text=True, timeout=2).stdout
    except Exception:
        return []
    word = "Microsoft Store" if store == "microsoft" else "Google Play"
    return [l.split(":", 1)[1].strip() for l in out.splitlines() if ":" in l and word.lower() in l.lower()]


class Bar(Gtk.Window):
    def __init__(self, store):
        super().__init__()
        self.store = store
        self.name = None
        self.missing = 0
        t = C.theme()
        C.apply_css(CSS.replace("@sb_bg", t["surface"]).replace("@sb_accent", t["accent"]).replace("@sb_text", t["text"]))
        GtkLayerShell.init_for_window(self)
        GtkLayerShell.set_namespace(self, "velthon-storebar")
        GtkLayerShell.set_layer(self, GtkLayerShell.Layer.TOP)
        GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.BOTTOM, True)
        GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.RIGHT, True)
        GtkLayerShell.set_margin(self, GtkLayerShell.Edge.BOTTOM, 24)
        GtkLayerShell.set_margin(self, GtkLayerShell.Edge.RIGHT, 24)
        self.set_app_paintable(True)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box.get_style_context().add_class("sb")
        box.set_size_request(340, -1)
        head = Gtk.Box(spacing=10)
        label, icon = STORES[store][0], STORES[store][1]
        head.pack_start(Gtk.Image.new_from_pixbuf(C.vicon_pixbuf(icon, 22, t["accent"])), False, False, 0)
        self.title = Gtk.Label(label=f"{label} on VELTHON", xalign=0)
        self.title.get_style_context().add_class("sb-title")
        head.pack_start(self.title, True, True, 0)
        x = Gtk.Button(label="✕")
        x.get_style_context().add_class("flat")
        x.set_tooltip_text("Hide this")
        x.connect("clicked", lambda *_: Gtk.main_quit())
        head.pack_end(x, False, False, 0)
        box.pack_start(head, False, False, 0)
        self.note = Gtk.Label(xalign=0)
        self.note.set_line_wrap(True)
        self.note.set_max_width_chars(40)
        self.note.get_style_context().add_class("sb-note")
        box.pack_start(self.note, False, False, 0)
        self.buttons = Gtk.Box(spacing=8)
        box.pack_start(self.buttons, False, False, 0)
        self.add(box)
        self.update()
        self.show_all()
        GLib.timeout_add(1500, self.update)

    def update(self):
        titles = store_titles(self.store)
        if not titles:
            self.missing += 1
            if self.missing > 8:           # the store window has closed (or never opened)
                Gtk.main_quit()
                return False
            return True
        self.missing = 0
        names = [n for n in (name_from_title(self.store, t) for t in titles) if n]
        name = names[0] if names else ""
        if name == self.name:
            return True
        self.name = name
        for b in self.buttons.get_children():
            self.buttons.remove(b)
        if not name:
            self.title.set_text(f"{STORES[self.store][0]} on VELTHON")
            self.note.set_text("Open an app's page and VELTHON shows how to get it here." if self.store == "microsoft" else
                               "Open an app's page: Install sends it to this laptop's Android (pick “VELTHON”), "
                               "or get it here from App Center.")
        else:
            self.title.set_text(name)
            self.note.set_text("Microsoft Store apps install only on Windows. Get the same app for VELTHON:"
                               if self.store == "microsoft" else "Get it on VELTHON:")
            get = Gtk.Button(label="Get on VELTHON")
            get.get_style_context().add_class("suggested-action")
            get.set_tooltip_text("Finds it in App Center: Linux, Android and Windows programs")
            get.connect("clicked", lambda *_: C.run("velthon-store", "search:" + name))
            self.buttons.pack_start(get, False, False, 0)
            url = WEB.get(name.lower()) or WEB.get(re.sub(r"[:(].*$", "", name).strip().lower())
            if url:
                web = Gtk.Button(label="Use the website as an app")
                web.connect("clicked", lambda *_, n=name, u=url: self.add_web(n, u))
                self.buttons.pack_start(web, False, False, 0)
        self.buttons.show_all()
        return True

    def add_web(self, name, url):
        r = subprocess.run(["velthon-install-app", "--webapp", name, url], capture_output=True, text=True)
        subprocess.Popen(["notify-send", "-a", "App Center", name,
                          f"{name} is in All Apps. Right-click it to keep it in the Dock." if r.returncode == 0
                          else f"{name} couldn't be added. Try again from App Center › Website as an app."])


def main():
    store = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] in STORES else "microsoft"
    if os.environ.get("VELTHON_TEST_TITLE"):          # self-test: print the name read from a title
        print(name_from_title(store, os.environ["VELTHON_TEST_TITLE"]))
        return
    lock = C.single_instance("storebar-" + store)
    if not lock:
        return
    Bar(store)
    Gtk.main()


if __name__ == "__main__":
    main()
