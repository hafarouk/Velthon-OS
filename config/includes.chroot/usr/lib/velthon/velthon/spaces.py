"""VELTHON Mission Control — every open window as a card. Click to switch, × to close, Esc to go back.
Opened with the Chromebook Overview key (or Search+W)."""
import os
import subprocess
import sys

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gdk, GLib, Gtk, GtkLayerShell, Pango  # noqa: E402

sys.path.insert(0, "/usr/lib/velthon")
from velthon import common as C  # noqa: E402

GLib.set_prgname("velthon-spaces")


def windows():
    try:
        out = subprocess.run(["wlrctl", "toplevel", "list"], capture_output=True, text=True, timeout=2).stdout
    except Exception:
        return []
    wins = []
    for line in out.splitlines():
        if ":" not in line:
            continue
        aid, title = (x.strip() for x in line.split(":", 1))
        if aid.startswith("velthon-") and aid not in ("velthon-settings", "velthon-notes", "velthon-calendar", "velthon-clock", "velthon-android"):
            continue
        wins.append((aid, title))
    return wins


def app_for(aid):
    for a in C.all_apps():
        if aid.lower() in (C.app_id(a).lower(), (a.get_string("StartupWMClass") or "").lower(), os.path.basename(a.get_executable() or "").lower()):
            return a
    return None


class Spaces(Gtk.Window):
    def __init__(self):
        super().__init__()
        vis = self.get_screen().get_rgba_visual()
        if vis:
            self.set_visual(vis)
        self.set_app_paintable(True)
        GtkLayerShell.init_for_window(self)
        GtkLayerShell.set_namespace(self, "velthon-spaces")
        GtkLayerShell.set_layer(self, GtkLayerShell.Layer.OVERLAY)
        GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.EXCLUSIVE)
        for e in (GtkLayerShell.Edge.TOP, GtkLayerShell.Edge.BOTTOM, GtkLayerShell.Edge.LEFT, GtkLayerShell.Edge.RIGHT):
            GtkLayerShell.set_anchor(self, e, True)
        GtkLayerShell.set_exclusive_zone(self, -1)
        t = C.theme()
        C.apply_css(f"""
        .sp-card {{ background: alpha({t['card']}, 0.96); border: 1px solid {t['edge']}; border-radius: 16px; padding: 14px; }}
        .sp-card:hover {{ border-color: {t['accent']}; }}
        .sp-title {{ color: {t['text']}; font-size: 13px; font-weight: 600; }}
        .sp-app {{ color: {t['muted']}; font-size: 11px; }}
        .sp-head {{ color: #FFFFFF; font-size: 20px; font-weight: 600; }}
        .sp-hint {{ color: rgba(255,255,255,0.6); font-size: 12px; }}
        """)
        self.connect("draw", self.paint)
        self.connect("key-press-event", lambda w, e: e.keyval == Gdk.KEY_Escape and Gtk.main_quit())
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        self.connect("button-press-event", lambda *_: Gtk.main_quit())
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18, halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER)
        head = Gtk.Label(label="Open windows")
        head.get_style_context().add_class("sp-head")
        box.pack_start(head, False, False, 0)
        flow = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, max_children_per_line=4, column_spacing=18, row_spacing=18,
                           homogeneous=True, halign=Gtk.Align.CENTER)
        wins = windows()
        for aid, title in wins:
            flow.add(self.card(aid, title))
        if not wins:
            l = Gtk.Label(label="No windows are open")
            l.get_style_context().add_class("sp-hint")
            box.pack_start(l, False, False, 20)
        box.pack_start(flow, False, False, 0)
        hint = Gtk.Label(label="Click a window to switch to it  ·  × closes it  ·  Esc goes back")
        hint.get_style_context().add_class("sp-hint")
        box.pack_start(hint, False, False, 0)
        self.add(box)
        self.show_all()

    def card(self, aid, title):
        a = app_for(aid)
        ev = Gtk.EventBox()
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        v.get_style_context().add_class("sp-card")
        v.set_size_request(230, 150)
        top = Gtk.Box()
        x = Gtk.Button(label="×")
        x.get_style_context().add_class("v-flat")
        x.connect("clicked", lambda *_: (subprocess.run(["wlrctl", "toplevel", "close", f"app_id:{aid}", f"title:{title}"]), ev.destroy()))
        top.pack_end(x, False, False, 0)
        v.pack_start(top, False, False, 0)
        v.pack_start(Gtk.Image.new_from_pixbuf(C.icon(a if a else aid, 56)), True, True, 0)
        tl = Gtk.Label(label=title or aid)
        tl.set_ellipsize(Pango.EllipsizeMode.END)
        tl.set_max_width_chars(26)
        tl.get_style_context().add_class("sp-title")
        v.pack_start(tl, False, False, 0)
        al = Gtk.Label(label=a.get_display_name() if a else aid)
        al.get_style_context().add_class("sp-app")
        v.pack_start(al, False, False, 0)
        ev.add(v)

        def go(_w, e):
            if e.button == 1:
                subprocess.run(["wlrctl", "toplevel", "focus", f"app_id:{aid}", f"title:{title}"])
                Gtk.main_quit()
            return True
        ev.connect("button-press-event", go)
        return ev

    def paint(self, w, cr):
        cr.set_source_rgba(0, 0, 0, 0.72)
        cr.set_operator(1)  # SOURCE
        cr.paint()
        cr.set_operator(2)  # OVER
        return False


def main():
    lock = C.single_instance("spaces")
    if not lock:
        return
    Spaces()
    Gtk.main()


if __name__ == "__main__":
    main()
