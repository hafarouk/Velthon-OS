"""VELTHON on-screen keyboard (tablet mode).

Comes up by itself when you tap a text box in tablet mode, and from the Keyboard button. Keys are typed into
the app that has the focus through Wayland's virtual keyboard (wtype), so it works in every app, VELTHON's own
panels included. The keyboard sits above everything (Search, All Apps, Settings) and pushes apps up, so the box
you're typing in stays in view.

  python3 osk.py [show|hide|toggle]       (velthon-keyboard runs this)
© 2026 VELTHON.
"""
import os
import subprocess
import sys

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gdk, GLib, Gtk, GtkLayerShell  # noqa: E402

sys.path.insert(0, "/usr/lib/velthon")
from velthon import common as C  # noqa: E402

GLib.set_prgname("velthon-osk")

# each key: label, what it types (text) or does (#Name = a key, @page = switch page, ^shift, ~hide), width
LETTERS = [
    [("q",), ("w",), ("e",), ("r",), ("t",), ("y",), ("u",), ("i",), ("o",), ("p",), ("⌫", "#BackSpace", 1.5)],
    [("a",), ("s",), ("d",), ("f",), ("g",), ("h",), ("j",), ("k",), ("l",), ("'",), ("return", "#Return", 1.9)],
    [("⇧", "^", 1.4), ("z",), ("x",), ("c",), ("v",), ("b",), ("n",), ("m",), (",",), (".",), ("?",), ("⇧", "^", 1.4)],
    [("?123", "@sym", 1.6), ("@",), ("", " ", 6.2), ("◀", "#Left"), ("▶", "#Right"), ("⌄", "~", 1.4)],
]
SYMBOLS = [
    [("1",), ("2",), ("3",), ("4",), ("5",), ("6",), ("7",), ("8",), ("9",), ("0",), ("⌫", "#BackSpace", 1.5)],
    [("-",), ("/",), (":",), (";",), ("(",), (")",), ("$",), ("&",), ("@",), ("\"",), ("return", "#Return", 1.9)],
    [("tab", "#Tab", 1.4), ("+",), ("=",), ("*",), ("#",), ("%",), ("_",), ("!",), ("?",), (",",), (".",), ("€",)],
    [("ABC", "@abc", 1.6), ("<",), ("", " ", 6.2), (">",), ("~",), ("⌄", "~", 1.4)],
]


def send(*args):
    try:
        subprocess.Popen(["wtype", *args], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        pass


class Keyboard(Gtk.Window):
    def __init__(self):
        super().__init__()
        self.shift = 0          # 0 off, 1 next letter, 2 caps lock (double tap)
        self.page = "abc"
        vis = self.get_screen().get_rgba_visual()
        if vis:
            self.set_visual(vis)
        GtkLayerShell.init_for_window(self)
        GtkLayerShell.set_namespace(self, "velthon-osk")
        GtkLayerShell.set_layer(self, GtkLayerShell.Layer.OVERLAY)
        GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.NONE)    # the app keeps the focus
        for e in (GtkLayerShell.Edge.BOTTOM, GtkLayerShell.Edge.LEFT, GtkLayerShell.Edge.RIGHT):
            GtkLayerShell.set_anchor(self, e, True)
        try:
            geo = Gdk.Display.get_default().get_monitor(0).get_geometry()
            w, h = geo.width, geo.height
        except Exception:
            w, h = 1280, 800
        self.kh = int(max(220, min(380, h * (0.40 if w > h else 0.32))))
        self.set_size_request(-1, self.kh)
        # over the Dock and the navigation bar, as on a tablet (they don't jump up above the keyboard)
        GtkLayerShell.set_exclusive_zone(self, -1)
        t = C.theme()
        C.apply_css(f"""
        .osk {{ background: alpha({t['surface']}, 0.97); border-top: 1px solid alpha({t['edge']}, 0.9); padding: 8px 10px 10px 10px; }}
        .osk-key {{ background: alpha({t['text']}, 0.10); color: {t['text']}; border: none; box-shadow: none;
                    border-radius: 10px; font-size: 20px; padding: 0; min-height: 0; }}
        .osk-key:active {{ background: alpha({t['accent']}, 0.55); }}
        .osk-fn {{ background: alpha({t['text']}, 0.05); font-size: 15px; }}
        .osk-on {{ background: {t['accent']}; color: {t['ink']}; }}
        """)
        self.box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.box.get_style_context().add_class("osk")
        self.add(self.box)
        self.build()
        self.repeat = 0

    def build(self):
        for c in self.box.get_children():
            self.box.remove(c)
        rows = LETTERS if self.page == "abc" else SYMBOLS
        for row in rows:
            r = Gtk.Box(spacing=7, homogeneous=False)
            for key in row:
                label = key[0]
                action = key[1] if len(key) > 1 else label
                width = key[2] if len(key) > 2 else 1.0
                shown = label.upper() if (self.shift and len(label) == 1 and label.isalpha()) else label
                b = Gtk.Button(label=shown)
                ctx = b.get_style_context()
                ctx.add_class("osk-key")
                if len(label) > 1 or action[:1] in "#@^~":
                    ctx.add_class("osk-fn")
                if action == "^" and self.shift:
                    ctx.add_class("osk-on")
                b.set_size_request(int(width * 48), -1)       # wider keys get a larger share of the row
                b.set_hexpand(True)
                b.connect("pressed", self.press, action, label)
                b.connect("released", self.release)
                r.pack_start(b, True, True, 0)
            self.box.pack_start(r, True, True, 0)
        self.box.show_all()

    def press(self, _b, action, label):
        # every key press is noted: when an app briefly drops and takes back its text box focus (Chrome does as the
        # address bar shows suggestions, e.g. after a "."), the keyboard stays up instead of closing under the finger
        try:
            open(os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "velthon-osk-press"), "w").close()
        except OSError:
            pass
        self.stop_repeat()
        if action == "#BackSpace":
            send("-k", "BackSpace")
            self.repeat = GLib.timeout_add(450, self.start_repeat)
            return
        if action.startswith("#"):
            send("-k", action[1:])
        elif action.startswith("@"):
            self.page = action[1:]
            GLib.idle_add(lambda: (self.build(), False)[1])
        elif action == "^":
            self.shift = 2 if self.shift == 1 else (0 if self.shift == 2 else 1)
            GLib.idle_add(lambda: (self.build(), False)[1])
        elif action == "~":
            self.hide()
        else:
            text = action.upper() if (self.shift and action.isalpha()) else action
            if text == " ":
                send("-k", "space")
            elif text.startswith("-"):
                send("-k", "minus")
            else:
                send(text)
            if self.shift == 1:
                self.shift = 0
                GLib.idle_add(lambda: (self.build(), False)[1])

    def start_repeat(self):
        # held Backspace repeats, for at most 4 s, and only while the finger is still on the key
        self.repeat_n = 0

        def again():
            self.repeat_n += 1
            if self.repeat_n > 57 or not self.get_visible():
                self.repeat = 0
                return False
            send("-k", "BackSpace")
            return True
        self.repeat = GLib.timeout_add(70, again)
        return False

    def stop_repeat(self):
        if self.repeat:
            GLib.source_remove(self.repeat)
            self.repeat = 0

    def release(self, _b):
        self.stop_repeat()

    def on_message(self, msg):
        msg = (msg or "toggle").strip()
        if msg == "show" or (msg == "toggle" and not self.get_visible()):
            self.show_all()
        elif msg in ("hide", "toggle"):
            self.hide()
        self.state()

    def hide(self):
        self.stop_repeat()                      # a held key never keeps typing once the keyboard is gone
        super().hide()
        self.state()

    def state(self):
        """~/.cache/velthon/osk: "shown" or "hidden" (the self-test and the top-bar button read it)."""
        try:
            import os
            d = os.path.expanduser("~/.cache/velthon")
            os.makedirs(d, exist_ok=True)
            open(os.path.join(d, "osk"), "w").write("shown" if self.get_visible() else "hidden")
        except OSError:
            pass


def main():
    want = sys.argv[1] if len(sys.argv) > 1 else "show"
    sock = C.single_instance("osk", want)
    if sock is None:               # already running: it got the message
        return
    kb = Keyboard()
    C.on_message(sock, kb.on_message)
    if want != "hide":
        kb.show_all()
    kb.state()
    Gtk.main()


if __name__ == "__main__":
    main()
