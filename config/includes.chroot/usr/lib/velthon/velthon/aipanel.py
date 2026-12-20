"""My Desktop AI: the AI you picked (ChatGPT, Claude, Gemini, Mistral) in a panel on the right of the screen, about a
fifth of its width. Windows and the desktop use the rest of the screen; the panel stays until you close it, and comes
back at the next sign-in if it was open.

  velthon-desktop-ai               open (or close, if it is open)
  velthon-desktop-ai --ask "text"  open and ask
  velthon-desktop-ai --login       open on the service's sign-in page

The page keeps its own sign-in (cookies in ~/.local/share/velthon/desktop-ai), so you sign in once."""
import os
import threading
import subprocess
import sys
import urllib.parse

sys.path.insert(0, "/usr/lib/velthon")
import json as _json
try:
    _tier = _json.load(open("/var/lib/velthon/hardware.json")).get("tier", "standard")
except Exception:
    _tier = "standard"
# WebKit's GPU buffer sharing (DMA-BUF) stalls or blanks the screen on older Intel graphics (Bay Trail, Apollo Lake);
# light laptops also draw the page without the GPU compositor, which is lighter there
os.environ.setdefault("WEBKIT_DISABLE_DMABUF_RENDERER", "1")
if _tier == "light":
    os.environ.setdefault("WEBKIT_DISABLE_COMPOSITING_MODE", "1")
import gi  # noqa: E402

gi.require_version("Gtk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk, GtkLayerShell  # noqa: E402

from velthon import ai  # noqa: E402
from velthon import common as C  # noqa: E402

DATA = os.path.expanduser("~/.local/share/velthon/desktop-ai")
CACHE = os.path.expanduser("~/.cache/velthon/desktop-ai")


def webkit():
    try:
        gi.require_version("WebKit2", "4.1")
        from gi.repository import WebKit2
        return WebKit2
    except (ValueError, ImportError):
        return None


def url_for(pid, question="", login=False):
    home, ask_url, login_url = ai.WEB[pid]
    if login:
        return login_url
    if question and ask_url:
        return ask_url.replace("{q}", urllib.parse.quote(question))
    return home


class Panel(Gtk.Window):
    def __init__(self, sock, first):
        super().__init__()
        t = C.theme()
        cfg = ai.load()
        self.pid = cfg.get("provider") if cfg.get("provider") in ai.WEB else "openai"
        self.name = ai.SHORT.get(self.pid, "AI")
        GtkLayerShell.init_for_window(self)
        GtkLayerShell.set_namespace(self, "velthon-desktop-ai")
        GtkLayerShell.set_layer(self, GtkLayerShell.Layer.TOP)
        for e in (GtkLayerShell.Edge.TOP, GtkLayerShell.Edge.BOTTOM, GtkLayerShell.Edge.RIGHT):
            GtkLayerShell.set_anchor(self, e, True)
        GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.ON_DEMAND)
        sw = 1366
        try:
            sw = Gdk.Display.get_default().get_monitor(0).get_geometry().width
        except Exception:
            pass
        w = max(340, int(sw * 0.22))                    # about a fifth of the screen; windows get the rest
        self.set_size_request(w, -1)
        GtkLayerShell.set_exclusive_zone(self, w)
        C.apply_css(f"""
        .dai {{ background: {t['bg']}; border-left: 3px solid {t['accent']}; }}
        .dai-head {{ padding: 6px 8px 6px 12px; border-bottom: 1px solid {t['edge']}; }}
        .dai-title {{ color: {t['text']}; font-weight: 400; }}
        .dai-sub {{ color: {t['muted']}; font-size: 11px; }}
        .dai-btn {{ background: transparent; border: none; box-shadow: none; color: {t['muted']}; border-radius: 6px;
                   padding: 2px 8px; min-height: 0; }}
        .dai-btn:hover {{ background: {C.with_alpha(t['text'], 0.08)}; color: {t['text']}; }}
        .dai-x:hover {{ background: #E81123; color: #FFFFFF; }}
        .dai-cover {{ background: {t['bg']}; }}
        .dai-wait {{ color: {t['muted']}; font-size: 13px; font-weight: 400; }}
        .dai-bar trough {{ background: {C.with_alpha(t['text'], 0.08)}; min-height: 3px; border: none; }}
        .dai-bar progress {{ background: {t['accent']}; min-height: 3px; border: none; }}
        """)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.get_style_context().add_class("dai")
        self.add(box)
        # tell the desktop how much room the panel takes (it moves its cards over) once the panel is on screen,
        # so nothing moves into an empty space first; gone when the panel closes
        def room(*_):
            try:
                open(C.AIPANEL_FILE, "w").write(f"{w} {os.getpid()}")
            except OSError:
                pass
            # windows beside it lay themselves out at the narrower width; then typing comes back to the panel
            C.refit_maximized(done=self.take_keys)
        self.connect("map", room)
        # any app opened while the panel is open sits beside it: a new full-size window is laid out again at the
        # narrower width (Chrome, Firefox, Office web apps and others otherwise draw as if the panel weren't there)
        self.win_counts = None
        GLib.timeout_add(1500, self.watch_windows)
        self.connect("destroy", lambda *_: self.forget_room())
        head = Gtk.Box(spacing=6)
        head.get_style_context().add_class("dai-head")
        try:
            head.pack_start(Gtk.Image.new_from_pixbuf(C.velthon_tile_pixbuf(22)), False, False, 0)
        except Exception:
            pass
        titles = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        tl = Gtk.Label(label="My Desktop AI", xalign=0)
        tl.get_style_context().add_class("dai-title")
        self.sub = Gtk.Label(label=self.name, xalign=0)
        self.sub.get_style_context().add_class("dai-sub")
        titles.pack_start(tl, False, False, 0)
        titles.pack_start(self.sub, False, False, 0)
        head.pack_start(titles, True, True, 4)
        for label, tip, fn, cls in (("↻", "Reload", self.reload, "dai-btn"),
                                    ("↗", "Open in the browser", self.in_browser, "dai-btn"),
                                    ("⚙", "Settings › AI", lambda: C.run("velthon-settings", "ai"), "dai-btn"),
                                    ("✕", "Close My Desktop AI", self.close_now, "dai-x")):
            b = Gtk.Button(label=label)
            b.get_style_context().add_class("dai-btn")
            b.get_style_context().add_class(cls)
            b.set_tooltip_text(tip)
            b.connect("clicked", lambda _b, fn=fn: fn())
            head.pack_start(b, False, False, 0)
        box.pack_start(head, False, False, 0)
        WK = webkit()
        if WK:
            os.makedirs(DATA, exist_ok=True)
            os.makedirs(CACHE, exist_ok=True)
            dm = WK.WebsiteDataManager(base_data_directory=DATA, base_cache_directory=CACHE)
            ctx = WK.WebContext.new_with_website_data_manager(dm)
            dm.get_cookie_manager().set_persistent_storage(os.path.join(DATA, "cookies.sqlite"),
                                                           WK.CookiePersistentStorage.SQLITE)
            self.web = WK.WebView.new_with_context(ctx)
            st = self.web.get_settings()
            st.set_enable_developer_extras(False)
            st.set_user_agent_with_application_details("VELTHON", "1")
            # links that leave the AI's site (search results, sources) open in your browser
            self.web.connect("decide-policy", self.on_policy)
            self.web.connect("create", lambda _w, nav: (self.open_out(nav.get_request().get_uri()), None)[1])
            # the page area is the panel's own colour, never black, and a cover with the VELTHON mark stays on it
            # until the AI's page has drawn (or 8 seconds at most)
            bg = Gdk.RGBA()
            bg.parse(t['bg'])
            try:
                self.web.set_background_color(bg)
            except Exception:
                pass
            over = Gtk.Overlay()
            over.add(self.web)
            self.cover = self.make_cover()
            over.add_overlay(self.cover)
            box.pack_start(over, True, True, 0)
            self.web.connect("notify::estimated-load-progress", self.on_progress)
            self.web.connect("load-changed", lambda _w, ev: ev == WK.LoadEvent.FINISHED and self.uncover())
            GLib.timeout_add_seconds(8, self.uncover)
            self.web.load_uri(url_for(self.pid, *first))
        else:
            self.web = None
            msg = Gtk.Label(label="Getting My Desktop AI ready…\nThis is needed once (about 60 MB).", justify=Gtk.Justification.CENTER)
            msg.get_style_context().add_class("dai-sub")
            box.pack_start(msg, True, True, 0)
            GLib.idle_add(self.install, first)
        C.save(desktop_ai_open=True)
        self.connect("destroy", Gtk.main_quit)
        C.on_message(sock, self.on_msg)
        self.show_all()

    def take_keys(self):
        """Typing goes to the panel again (a layer surface takes the keyboard when asked for it exclusively)."""
        GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.EXCLUSIVE)
        GLib.timeout_add(250, lambda: GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.ON_DEMAND) and False)
        return False

    def watch_windows(self):
        def work():
            try:
                out = subprocess.run(["wlrctl", "toplevel", "list"], capture_output=True, text=True, timeout=2).stdout
            except Exception:
                return
            counts = {}
            for line in out.splitlines():
                aid = line.partition(": ")[0]
                if aid and not aid.startswith("velthon"):
                    counts[aid] = counts.get(aid, 0) + 1
            if self.win_counts is not None:
                new = {a for a, n in counts.items() if n > self.win_counts.get(a, 0)}
                if new:                          # a new app beside the panel: typing stays in that app
                    C.refit_maximized(delay=0.6, apps=new)
            self.win_counts = counts
        threading.Thread(target=work, daemon=True).start()
        return True

    def make_cover(self):
        cover = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        cover.get_style_context().add_class("dai-cover")
        inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        inner.set_valign(Gtk.Align.CENTER)
        inner.set_halign(Gtk.Align.CENTER)
        try:
            inner.pack_start(Gtk.Image.new_from_pixbuf(C.velthon_tile_pixbuf(44)), False, False, 0)
        except Exception:
            pass
        lab = Gtk.Label(label=f"Opening {self.name}…")
        lab.get_style_context().add_class("dai-wait")
        inner.pack_start(lab, False, False, 0)
        self.bar = Gtk.ProgressBar()
        self.bar.get_style_context().add_class("dai-bar")
        self.bar.set_size_request(160, -1)
        self.bar.set_fraction(0.08)
        inner.pack_start(self.bar, False, False, 0)
        cover.pack_start(inner, True, True, 0)
        return cover

    def on_progress(self, web, _p):
        f = web.get_estimated_load_progress()
        if getattr(self, "bar", None):
            self.bar.set_fraction(max(0.08, f))
        if f >= 0.9:                      # drawn enough to show: no blank page between the cover and the AI
            GLib.timeout_add(150, self.uncover)

    def uncover(self):
        """Fade the cover away (about a fifth of a second)."""
        c = getattr(self, "cover", None)
        if c is None:
            return False
        self.cover = None

        def step(o=[1.0]):
            o[0] -= 0.2
            if o[0] <= 0:
                c.destroy()
                return False
            c.set_opacity(o[0])
            return True
        GLib.timeout_add(40, step)
        return False

    def on_policy(self, _w, decision, kind):
        try:
            from gi.repository import WebKit2
            if kind == WebKit2.PolicyDecisionType.NEW_WINDOW_ACTION:
                self.open_out(decision.get_navigation_action().get_request().get_uri())
                decision.ignore()
                return True
        except Exception:
            pass
        return False

    def open_out(self, uri):
        if uri and uri.startswith("http"):
            subprocess.Popen(["xdg-open", uri], start_new_session=True)

    def install(self, first):
        import threading

        def work():
            p = subprocess.run(["pkexec", "/usr/lib/velthon/velthon-admin", "install", "desktop-ai"])
            GLib.idle_add(done, p.returncode == 0)

        def done(ok):
            if ok:                # start again, now with the page inside the panel
                subprocess.Popen(["sh", "-c", 'sleep 0.5; exec velthon-desktop-ai "$@"', "x"]
                                 + (["--ask", first[0]] if first[0] else ["--login"] if first[1] else []),
                                 start_new_session=True)
                Gtk.main_quit()
            else:                 # no network or no permission: the AI's site in its own browser window instead
                ai.open_web(self.pid, first[0], login=first[1], window=True)
                self.close_now()
            return False
        threading.Thread(target=work, daemon=True).start()
        return False

    def on_msg(self, msg):
        if msg.startswith("ask:"):
            if self.web:
                self.web.load_uri(url_for(self.pid, msg[4:]))
            self.present()
        elif msg == "login":
            if self.web:
                self.web.load_uri(url_for(self.pid, login=True))
            self.present()
        elif msg == "show":
            self.present()
        else:                     # pressing My Desktop AI again closes it
            self.close_now()

    def reload(self):
        if self.web:
            self.web.reload()

    def in_browser(self):
        uri = self.web.get_uri() if self.web else url_for(self.pid)
        subprocess.Popen(["xdg-open", uri or url_for(self.pid)], start_new_session=True)

    @staticmethod
    def forget_room():
        try:
            os.remove(C.AIPANEL_FILE)
        except OSError:
            pass

    def close_now(self):
        C.save(desktop_ai_open=False)
        self.destroy()


def main():
    q = sys.argv[sys.argv.index("--ask") + 1] if "--ask" in sys.argv[:-1] else ""
    login = "--login" in sys.argv
    restore = "--restore" in sys.argv
    if restore and not C.settings().get("desktop_ai_open"):
        return
    msg = ("ask:" + q[:500]) if q else ("login" if login else ("show" if restore else "toggle"))
    sock = C.single_instance("desktop-ai", msg)
    if not sock:
        return
    Panel(sock, (q, login))
    import signal
    GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGTERM, lambda: (Panel.forget_room(), Gtk.main_quit(), False)[2])
    Gtk.main()


if __name__ == "__main__":
    main()
