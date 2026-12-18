"""The VELTHON menu (the V at the top left of the menu bar).

A small themed list under the V. A click anywhere outside it, Esc, or choosing an item closes it."""
import os
import subprocess
import sys

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gdk, Gtk, GtkLayerShell  # noqa: E402

sys.path.insert(0, "/usr/lib/velthon")
from velthon import common as C  # noqa: E402


def live():
    try:
        return "boot=live" in open("/proc/cmdline").read()
    except OSError:
        return False


ITEMS = [
    ("Display", "About this laptop", ["velthon-settings", "about"]),
    ("Settings", "Settings", ["velthon-settings"]),
    ("AllApps", "All Apps", ["velthon-launchpad"]),
    ("AI", "Ask AI", ["velthon-ai"]),          # named after the AI picked in Settings › AI (see ai_label)
    None,
    ("Quiet", "Focus for 25 minutes", ["velthon-focus", "25"]),
    ("Copy", "Clipboard history  (Win+V)", ["velthon-clip", "pick"]),
    ("Gallery", "Screenshot  (Win+Shift+S)", ["velthon-shot"]),
    ("Phone", "Send to phone (QR)", ["velthon-qr"]),
    None,
    ("Lock", "Lock screen", ["velthon-session", "lock"]),
    ("Quiet", "Sleep", ["velthon-session", "do-power", "suspend"]),
    ("Restart", "Restart…", ["velthon-session", "power"]),
    ("Power", "Shut down…", ["velthon-session", "power"]),
    ("LogOut", "Log out", ["labwc", "--exit"]),
]


def ai_label():
    try:
        from velthon import ai
        return "My Desktop AI"
    except Exception:
        return "Ask AI"


class Menu(Gtk.Window):
    def __init__(self):
        super().__init__()
        GtkLayerShell.init_for_window(self)
        GtkLayerShell.set_namespace(self, "velthon-menu")
        GtkLayerShell.set_layer(self, GtkLayerShell.Layer.OVERLAY)
        GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.EXCLUSIVE)
        for e in (GtkLayerShell.Edge.TOP, GtkLayerShell.Edge.BOTTOM, GtkLayerShell.Edge.LEFT, GtkLayerShell.Edge.RIGHT):
            GtkLayerShell.set_anchor(self, e, True)
        GtkLayerShell.set_exclusive_zone(self, -1)
        vis = self.get_screen().get_rgba_visual()
        if vis:
            self.set_visual(vis)
        self.set_app_paintable(True)
        t = C.theme()
        C.apply_css(f"""
        window, .vm-catch {{ background: transparent; }}
        .vm-box {{ background: {C.with_alpha(t['surface'], 0.97)}; border: 1px solid {t['edge']}; border-radius: 14px;
                   padding: 6px; box-shadow: 0 10px 28px rgba(0,0,0,0.35); }}
        .vm-item {{ background: transparent; border: none; box-shadow: none; border-radius: 9px; padding: 6px 10px; }}
        .vm-item:hover, .vm-item:focus {{ background: alpha({t['accent']}, 0.22); }}
        .vm-item label {{ color: {t['text']}; font-size: 14px; }}
        .vm-sep {{ background: {t['edge']}; min-height: 1px; margin: 4px 8px; }}
        """)
        catch = Gtk.EventBox()
        catch.get_style_context().add_class("vm-catch")
        catch.connect("button-press-event", self.outside)
        self.add(catch)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        box.get_style_context().add_class("vm-box")
        box.set_halign(Gtk.Align.START)
        box.set_valign(Gtk.Align.START)
        box.set_margin_start(8)
        box.set_margin_top(34)          # just under the menu bar
        box.set_size_request(230, -1)
        inner = Gtk.EventBox()          # clicks on the menu itself never count as "outside"
        inner.connect("button-press-event", lambda *_: True)
        inner.set_halign(Gtk.Align.START)
        inner.set_valign(Gtk.Align.START)
        inner.add(box)
        catch.add(inner)
        first = None
        items = list(ITEMS)
        if live():
            items.insert(4, ("Install", "Install VELTHON…", ["velthon-install"]))
            items = [i for i in items if not (i and i[1] == "Log out")]
        for it in items:
            if it is None:
                sep = Gtk.Box()
                sep.get_style_context().add_class("vm-sep")
                box.pack_start(sep, False, False, 0)
                continue
            icon, label, cmd = it
            if cmd == ["velthon-ai"]:
                label = ai_label()
            b = Gtk.Button()
            b.get_style_context().add_class("vm-item")
            row = Gtk.Box(spacing=10)
            row.pack_start(Gtk.Image.new_from_pixbuf(C.vicon_pixbuf(icon, 16, t["accent"], style="line")), False, False, 0)
            row.pack_start(Gtk.Label(label=label, xalign=0), True, True, 0)
            b.add(row)
            b.connect("clicked", lambda _b, c=cmd: self.choose(c))
            box.pack_start(b, False, False, 0)
            first = first or b
        self.connect("key-press-event", self.on_key)
        self.show_all()
        if first:
            first.grab_focus()

    def outside(self, _w, _e):
        Gtk.main_quit()
        return True

    def on_key(self, _w, e):
        if e.keyval == Gdk.KEY_Escape:
            Gtk.main_quit()
            return True
        return False

    def choose(self, cmd):
        self.hide()
        while Gtk.events_pending():
            Gtk.main_iteration()
        subprocess.Popen(cmd, start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        Gtk.main_quit()


def main():
    sock = C.single_instance("vmenu")
    if sock is None:          # already open: clicking the V again closes it
        return
    Menu()
    C.on_message(sock, lambda _m: Gtk.main_quit())
    Gtk.main()


if __name__ == "__main__":
    main()
