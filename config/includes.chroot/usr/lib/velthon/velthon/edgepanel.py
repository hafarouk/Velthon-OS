"""VELTHON edge panel (tablet mode; the same as the VELTHON launcher's on phones): swipe the gold tab on the right
edge, or tap it, for your favourite apps and quick tools. Tap an app to open it; tap outside or swipe right to close.
© 2026 VELTHON.
"""
import subprocess
import sys

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gdk, GLib, Gtk, GtkLayerShell  # noqa: E402

sys.path.insert(0, "/usr/lib/velthon")
from velthon import common as C  # noqa: E402

GLib.set_prgname("velthon-edgepanel")

TOOLS = [("Screenshot", "camera-photo-symbolic", ["sh", "-c", "sleep 0.6; velthon-session screenshot"]),
         ("Calculator", "accessories-calculator-symbolic", ["velthon-calculator"]),
         ("Record", "media-record-symbolic", ["velthon-recorder"]),
         ("Notes", "accessories-text-editor-symbolic", ["velthon-notes"]),
         ("Keyboard", "input-keyboard-symbolic", ["velthon-keyboard", "show"]),
         ("Lock", "system-lock-screen-symbolic", ["velthon-session", "lock"])]


def favourites():
    apps = C.all_apps()
    out = []
    for p in C.settings().get("dock_pins", []):
        pl = p.lower()
        hit = next((a for a in apps if C.app_id(a).lower() == pl or C.app_id(a).lower().split(".")[-1] == pl), None)
        if hit and hit not in out:
            out.append(hit)
    return out[:8]


class Panel(Gtk.Window):
    def __init__(self):
        super().__init__()
        vis = self.get_screen().get_rgba_visual()
        if vis:
            self.set_visual(vis)
        self.set_app_paintable(True)
        GtkLayerShell.init_for_window(self)
        GtkLayerShell.set_namespace(self, "velthon-edgepanel")
        GtkLayerShell.set_layer(self, GtkLayerShell.Layer.OVERLAY)
        GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.ON_DEMAND)
        for e in (GtkLayerShell.Edge.TOP, GtkLayerShell.Edge.BOTTOM, GtkLayerShell.Edge.LEFT, GtkLayerShell.Edge.RIGHT):
            GtkLayerShell.set_anchor(self, e, True)
        GtkLayerShell.set_exclusive_zone(self, -1)
        t = C.theme()
        C.apply_css(f"""
        .ep-panel {{ background: alpha({t['surface']}, 0.95); border: 1px solid alpha({t['accent']}, 0.45);
                     border-radius: 26px; padding: 18px 14px; box-shadow: 0 14px 40px rgba(0,0,0,0.45); }}
        .ep-head {{ color: {t['accent']}; font-size: 11px; letter-spacing: 1px; }}
        .ep-btn {{ background: transparent; border: none; box-shadow: none; border-radius: 18px; padding: 6px; }}
        .ep-btn:hover, .ep-btn:active {{ background: alpha({t['accent']}, 0.18); }}
        .ep-name {{ color: {t['muted']}; font-size: 11px; }}
        .ep-tool {{ background: alpha({t['text']}, 0.08); border-radius: 16px; min-width: 52px; min-height: 52px; }}
        .ep-tool image {{ color: {t['text']}; }}
        """)
        self.connect("draw", self.paint)
        self.connect("key-press-event", lambda _w, e: e.keyval == Gdk.KEY_Escape and Gtk.main_quit())
        self.add_events(Gdk.EventMask.BUTTON_RELEASE_MASK)
        self.connect("button-release-event", lambda *_: Gtk.main_quit())
        ev = Gtk.EventBox(halign=Gtk.Align.END, valign=Gtk.Align.CENTER)
        ev.set_margin_end(14)
        ev.add_events(Gdk.EventMask.BUTTON_RELEASE_MASK)
        ev.connect("button-release-event", lambda *_: True)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        box.get_style_context().add_class("ep-panel")
        ev.add(box)
        h = Gtk.Label(label="APPS", xalign=0)
        h.get_style_context().add_class("ep-head")
        box.pack_start(h, False, False, 0)
        grid = Gtk.Grid(column_spacing=6, row_spacing=6)
        for i, a in enumerate(favourites()):
            b = Gtk.Button()
            b.get_style_context().add_class("ep-btn")
            v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            v.pack_start(Gtk.Image.new_from_pixbuf(C.icon(a, 48)), False, False, 0)
            n = Gtk.Label(label=a.get_display_name())
            n.set_max_width_chars(9)
            n.set_ellipsize(3)
            n.get_style_context().add_class("ep-name")
            v.pack_start(n, False, False, 0)
            b.add(v)
            b.connect("clicked", lambda _b, app=a: (C.launch(app), Gtk.main_quit()))
            grid.attach(b, i % 2, i // 2, 1, 1)
        box.pack_start(grid, False, False, 0)
        h2 = Gtk.Label(label="TOOLS", xalign=0)
        h2.get_style_context().add_class("ep-head")
        box.pack_start(h2, False, False, 6)
        tg = Gtk.Grid(column_spacing=10, row_spacing=10)
        for i, (name, icon, cmd) in enumerate(TOOLS):
            b = Gtk.Button()
            b.set_tooltip_text(name)
            b.get_style_context().add_class("ep-tool")
            img = Gtk.Image.new_from_icon_name(icon, Gtk.IconSize.LARGE_TOOLBAR)
            img.set_pixel_size(24)
            v2 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
            v2.pack_start(img, True, True, 0)
            b.add(v2)
            tl = Gtk.Label(label=name)
            tl.get_style_context().add_class("ep-name")
            b.connect("clicked", lambda _b, c=cmd: (subprocess.Popen(c, start_new_session=True,
                                                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL),
                                                    Gtk.main_quit()))
            cell = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            cell.pack_start(b, False, False, 0)
            cell.pack_start(tl, False, False, 0)
            tg.attach(cell, i % 3, i // 3, 1, 1)
        box.pack_start(tg, False, False, 0)
        drag = Gtk.GestureDrag.new(ev)
        drag.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        drag.connect("drag-end", lambda _g, dx, _dy: dx > 70 and Gtk.main_quit())
        self._drag = drag
        self.add(ev)
        self.show_all()

    def paint(self, _w, cr):
        cr.set_source_rgba(0, 0, 0, 0.25)
        cr.set_operator(1)
        cr.paint()
        cr.set_operator(2)
        return False


def main():
    sock = C.single_instance("edgepanel")
    if sock is None:
        return
    Panel()
    C.on_message(sock, lambda _m: Gtk.main_quit())
    Gtk.main()


if __name__ == "__main__":
    main()
