"""VELTHON swipe guide: shown the first time tablet mode starts (and from Settings › Display › Swipe guide).
Four pictures of a tablet with the swipe drawn on it, each with one line of what it does.
© 2026 VELTHON.
"""
import math
import sys

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gdk, GLib, Gtk, GtkLayerShell  # noqa: E402

sys.path.insert(0, "/usr/lib/velthon")
from velthon import common as C  # noqa: E402

GLib.set_prgname("velthon-guide")

STEPS = [
    ("top", "Control Center", "Swipe down from the top edge: Wi-Fi, Bluetooth, brightness, sound and your notifications."),
    ("bottom", "Open apps", "Swipe up from the bottom edge: every app you have open. Tap one to go to it, swipe it up to close it."),
    ("side", "Back", "Swipe in from the left or right edge: back to the app you were in, or to the home page."),
    ("home", "Home page", "Tap the bar at the bottom of the screen: your VELTHON home page."),
]


class Guide(Gtk.Window):
    def __init__(self):
        super().__init__()
        vis = self.get_screen().get_rgba_visual()
        if vis:
            self.set_visual(vis)
        self.set_app_paintable(True)
        GtkLayerShell.init_for_window(self)
        GtkLayerShell.set_namespace(self, "velthon-guide")
        GtkLayerShell.set_layer(self, GtkLayerShell.Layer.OVERLAY)
        GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.ON_DEMAND)
        for e in (GtkLayerShell.Edge.TOP, GtkLayerShell.Edge.BOTTOM, GtkLayerShell.Edge.LEFT, GtkLayerShell.Edge.RIGHT):
            GtkLayerShell.set_anchor(self, e, True)
        GtkLayerShell.set_exclusive_zone(self, -1)
        t = self.t = C.theme()
        C.apply_css(f"""
        .gd-panel {{ background: alpha({t['surface']}, 0.97); border: 1px solid alpha({t['edge']}, 0.9); border-radius: 28px;
                     padding: 28px 30px; }}
        .gd-title {{ color: {t['text']}; font-size: 26px; }}
        .gd-sub {{ color: {t['muted']}; font-size: 14px; }}
        .gd-card {{ background: alpha({t['text']}, 0.05); border-radius: 20px; padding: 16px; }}
        .gd-name {{ color: {t['accent']}; font-size: 16px; }}
        .gd-text {{ color: {t['text']}; font-size: 13px; }}
        .gd-ok {{ background: {t['accent']}; color: {t['ink']}; border: none; border-radius: 999px; padding: 12px 40px; font-size: 15px; }}
        """)
        self.connect("draw", self.scrim)
        self.connect("key-press-event", lambda _w, e: e.keyval in (Gdk.KEY_Escape, Gdk.KEY_Return) and self.done())
        panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18, halign=Gtk.Align.CENTER,
                        valign=Gtk.Align.CENTER)
        panel.get_style_context().add_class("gd-panel")
        h = Gtk.Label(label="Using VELTHON as a tablet", xalign=0)
        h.get_style_context().add_class("gd-title")
        panel.pack_start(h, False, False, 0)
        sub = Gtk.Label(label="Four moves are all you need. Swipes start right at the edge of the screen.", xalign=0)
        sub.get_style_context().add_class("gd-sub")
        panel.pack_start(sub, False, False, 0)
        grid = Gtk.Grid(column_spacing=16, row_spacing=16, column_homogeneous=True)
        for i, (kind, name, text) in enumerate(STEPS):
            card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
            card.get_style_context().add_class("gd-card")
            da = Gtk.DrawingArea()
            da.set_size_request(220, 140)
            da.connect("draw", self.picture, kind)
            card.pack_start(da, False, False, 0)
            n = Gtk.Label(label=name, xalign=0)
            n.get_style_context().add_class("gd-name")
            card.pack_start(n, False, False, 0)
            tl = Gtk.Label(label=text, xalign=0)
            tl.get_style_context().add_class("gd-text")
            tl.set_line_wrap(True)
            tl.set_max_width_chars(30)
            card.pack_start(tl, False, False, 0)
            grid.attach(card, i % 2, i // 2, 1, 1)
        panel.pack_start(grid, False, False, 0)
        ok = Gtk.Button(label="Got it")
        ok.get_style_context().add_class("gd-ok")
        ok.set_halign(Gtk.Align.CENTER)
        ok.connect("clicked", lambda *_: self.done())
        panel.pack_start(ok, False, False, 4)
        self.add(panel)
        self.phase = 0.0
        self.areas = []
        GLib.timeout_add(33, self.tick)
        self.show_all()

    def tick(self):
        self.phase = (self.phase + 0.022) % 1.0          # the finger moves along each swipe, again and again
        self.queue_draw()
        return True

    def scrim(self, _w, cr):
        cr.set_source_rgba(0, 0, 0, 0.55)
        cr.set_operator(1)
        cr.paint()
        cr.set_operator(2)
        return False

    def picture(self, w, cr, kind):
        a = w.get_allocation()
        W, H = a.width, a.height
        tx, ac = C.rgb01(self.t["text"])[:3], C.rgb01(self.t["accent"])[:3]
        # the tablet
        x, y, ww, hh, r = 20, 12, W - 40, H - 24, 14
        cr.new_sub_path()
        for cx, cy, a0 in ((x + ww - r, y + r, -math.pi / 2), (x + ww - r, y + hh - r, 0),
                           (x + r, y + hh - r, math.pi / 2), (x + r, y + r, math.pi)):
            cr.arc(cx, cy, r, a0, a0 + math.pi / 2)
        cr.close_path()
        cr.set_source_rgba(*tx, 0.85)
        cr.set_line_width(2)
        cr.stroke()
        # the home bar
        cr.set_source_rgba(*tx, 0.5 if kind != "home" else 0.95)
        cr.rectangle(x + ww / 2 - 22, y + hh - 9, 44, 3)
        cr.fill()
        p = self.phase
        ease = 1 - (1 - min(1, p * 1.4)) ** 3
        if kind == "top":
            pts = [(x + ww / 2, y + 2), (x + ww / 2, y + hh * 0.62)]
        elif kind == "bottom":
            pts = [(x + ww / 2, y + hh - 2), (x + ww / 2, y + hh * 0.35)]
        elif kind == "side":
            pts = [(x + 2, y + hh / 2), (x + ww * 0.42, y + hh / 2)]
        else:
            pts = None
        if pts:
            (x0, y0), (x1, y1) = pts
            fx, fy = x0 + (x1 - x0) * ease, y0 + (y1 - y0) * ease
            cr.set_source_rgba(*ac, 0.9)
            cr.set_line_width(4)
            cr.set_line_cap(1)
            cr.move_to(x0, y0)
            cr.line_to(fx, fy)
            cr.stroke()
            cr.arc(fx, fy, 9, 0, 2 * math.pi)
            cr.set_source_rgba(*ac, 1 - max(0, p - 0.75) * 4)
            cr.fill()
        else:                                            # a tap on the home bar
            rad = 6 + 14 * p
            cr.arc(x + ww / 2, y + hh - 8, rad, 0, 2 * math.pi)
            cr.set_source_rgba(*ac, 1 - p)
            cr.set_line_width(3)
            cr.stroke()
        return False

    def done(self):
        C.save(tablet_guide_seen=True)
        Gtk.main_quit()
        return True


def main():
    sock = C.single_instance("guide")
    if sock is None:
        return
    Guide()
    C.on_message(sock, lambda _m: None)
    Gtk.main()


if __name__ == "__main__":
    main()
