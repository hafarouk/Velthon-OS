"""VELTHON bar for the Microsoft Store and Google Play windows.

Those store pages run in the browser. Microsoft Store apps install only on Windows, so the page only offers
"Copy link". This small bar sits in the corner while a store window is open, reads which app's page is showing
(from the window title) and offers the official way to have it here, one click: the maker's own Linux app (when
Flathub or the Snap Store has checked the publisher), its website as an app, or its Android app; "More choices"
searches App Center. It closes by itself when the store window closes.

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
            self.note.set_text("Finding the official one for this laptop…")
            gen = self.gen = getattr(self, "gen", 0) + 1
            import threading
            threading.Thread(target=self.find, args=(name, gen), daemon=True).start()
        self.buttons.show_all()
        return True

    def find(self, name, gen):
        """The best way to have this app here: the maker's own Linux app (store-verified publisher), its official
        website as an app, or its Android app from Google Play."""
        from velthon import official
        entry = official.lookup(name)
        linux = None
        try:
            from velthon import catalog
            res, _err = catalog.search(name, sources=["Flathub", "Snap"], limit=6)
            want = name.lower().split(" - ")[0].strip()
            for r in res:
                if official.is_official(r, entry) and (want in r["name"].lower() or r["name"].lower() in want):
                    linux = r
                    break
        except Exception:
            pass
        GLib.idle_add(self.show_ways, name, gen, entry, linux)

    def show_ways(self, name, gen, entry, linux):
        if gen != getattr(self, "gen", 0) or name != self.name:
            return False
        for b in self.buttons.get_children():
            self.buttons.remove(b)
        web = (entry[2] if entry else None) or WEB.get(name.lower()) or WEB.get(re.sub(r"[:(].*$", "", name).strip().lower())
        play = entry[3] if entry else ""
        lead = ("Microsoft Store apps need Windows. " if self.store == "microsoft" else "")
        if linux:
            self.note.set_text(lead + f"Get the official {name} for this laptop ({linux['source'].replace('Snap', 'Snap Store')}):")
            b = Gtk.Button(label=f"Get {name}")
            b.get_style_context().add_class("suggested-action")
            b.connect("clicked", lambda btn, r=linux: self.install(r, btn))
            self.buttons.pack_start(b, False, False, 0)
        elif web:
            self.note.set_text(lead + f"Use the official {name} in its own window, in All Apps and the Dock:")
        else:
            self.note.set_text(lead + "App Center finds the same app for this laptop (Linux, Android or Windows programs):")
        if web:
            w = Gtk.Button(label="Use the website as an app" if linux else f"Add {name}")
            if not linux:
                w.get_style_context().add_class("suggested-action")
            w.connect("clicked", lambda *_, n=name, u=web: self.add_web(n, u))
            self.buttons.pack_start(w, False, False, 0)
        if play and self.store == "microsoft":
            g = Gtk.Button(label="Android app")
            g.set_tooltip_text("The Android app from Google Play")
            g.connect("clicked", lambda *_: C.run("velthon-store", "search:" + name))
            self.buttons.pack_start(g, False, False, 0)
        more = Gtk.Button(label="More choices" if (linux or web) else "Get on VELTHON")
        if not (linux or web):
            more.get_style_context().add_class("suggested-action")
        more.connect("clicked", lambda *_: C.run("velthon-store", "search:" + name))
        self.buttons.pack_start(more, False, False, 0)
        self.buttons.show_all()
        return False

    def install(self, r, btn):
        btn.set_sensitive(False)
        btn.set_label("Installing…")
        self.note.set_text("Installing. You may be asked for your password once. This can take a few minutes.")
        import threading

        def work():
            from velthon import catalog
            try:
                ok, msg = catalog.install(r["source"], r["id"])
            except Exception as e:
                ok, msg = False, str(e)
            GLib.idle_add(done, ok, msg)

        def done(ok, msg):
            btn.set_label("Installed \u2713" if ok else "Try again")
            btn.set_sensitive(not ok)
            self.note.set_text(f"{r['name']} is in All Apps." if ok else
                               f"{r['name']} didn't install. " + C.friendly_error(msg, "store install"))
            return False
        threading.Thread(target=work, daemon=True).start()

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
