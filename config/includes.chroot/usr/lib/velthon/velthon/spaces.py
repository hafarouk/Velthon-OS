"""VELTHON Overview — every open window as a card. Click to switch, × to close, Esc to go back.
Opened with the Chromebook Overview key (or Search+W)."""
import os
import subprocess
import sys
import time

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gdk, GLib, Gtk, GtkLayerShell, Pango  # noqa: E402

sys.path.insert(0, "/usr/lib/velthon")
from velthon import common as C  # noqa: E402

GLib.set_prgname("velthon-spaces")


HIDDEN = {"velthon-home", "velthon-desktop", "velthon-dock", "velthon-ticker", "velthon-storebar", "velthon-intro",
          "velthon-taskbar", "velthon-screensaver", "velthon-lock", "velthon-launchpad", "velthon-spaces", ""}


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
        # VELTHON's own desktop parts aren't apps you switch to; every app window (VELTHON's apps included) is listed
        if aid in HIDDEN or aid.startswith("velthon-edges"):
            continue
        wins.append((aid, title))
    return wins


def app_for(aid):
    for a in C.all_apps():
        if aid.lower() in (C.app_id(a).lower(), (a.get_string("StartupWMClass") or "").lower(), C._own_exe(a)):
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
        .sp-title {{ color: {t['text']}; font-size: 13px; font-weight: 400; }}
        .sp-app {{ color: {t['muted']}; font-size: 11px; }}
        .sp-head {{ color: #FFFFFF; font-size: 20px; font-weight: 400; }}
        .sp-hint {{ color: rgba(255,255,255,0.6); font-size: 12px; }}
        .sp-x {{ background: alpha({t['text']}, 0.10); border-radius: 999px; min-width: 40px; min-height: 40px; padding: 0;
                 color: {t['text']}; font-size: 20px; border: none; }}
        .sp-x:hover {{ background: rgba(229,72,77,0.55); }}
        .sp-all {{ background: alpha(#FFFFFF, 0.14); color: #FFFFFF; border-radius: 999px; padding: 10px 22px; border: none; font-size: 14px; }}
        """)
        self.tablet = bool(C.settings().get("tablet_active"))
        self.split = 1 if "--split" in sys.argv else 0      # split screen: 1 = choose the left app, 2 = the right one
        self.connect("draw", self.paint)
        self.connect("key-press-event", lambda w, e: e.keyval == Gdk.KEY_Escape and Gtk.main_quit())
        self.add_events(Gdk.EventMask.BUTTON_RELEASE_MASK)
        self.connect("button-release-event", lambda *_: Gtk.main_quit())     # a tap on the empty space goes back
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18, halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER)
        head = Gtk.Label(label="Split screen: tap the app for the left side" if self.split else
                         ("Open apps" if self.tablet else "Open windows"))
        self.head = head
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
        # many open apps: the cards scroll instead of running off the screen
        try:
            sh_ = Gdk.Display.get_default().get_monitor(0).get_workarea().height
        except Exception:
            sh_ = 700
        sc = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, vscrollbar_policy=Gtk.PolicyType.AUTOMATIC)
        sc.set_propagate_natural_height(True)
        sc.set_max_content_height(int(sh_ * 0.52))
        sc.add(flow)
        box.pack_start(sc, False, False, 0)
        if self.tablet and not self.split:
            row = Gtk.Box(spacing=12, halign=Gtk.Align.CENTER)
            hb = Gtk.Button(label="Home page")
            hb.get_style_context().add_class("sp-all")
            hb.connect("clicked", lambda *_: (
                [subprocess.run(["wlrctl", "toplevel", "minimize", f"app_id:{a}", f"title:{t}"]) for a, t in wins],
                Gtk.main_quit()))
            row.pack_start(hb, False, False, 0)
            box.pack_start(row, False, False, 0)
        if wins and not self.split:
            allb = Gtk.Button(label="Close all")
            allb.get_style_context().add_class("sp-all")
            allb.set_halign(Gtk.Align.CENTER)
            allb.connect("clicked", lambda *_: (
                [subprocess.run(["wlrctl", "toplevel", "close", f"app_id:{a}", f"title:{t}"]) for a, t in wins], Gtk.main_quit()))
            box.pack_start(allb, False, False, 0)
        hint = Gtk.Label(label=("Tap an app to go back to it  ·  swipe it up or tap × to close it  ·  tap outside to go back"
                                if self.tablet else "Click a window to switch to it  ·  × closes it  ·  Esc goes back"))
        hint.get_style_context().add_class("sp-hint")
        box.pack_start(hint, False, False, 0)
        self.add(box)
        self.show_all()

    def card(self, aid, title):
        a = app_for(aid)
        ev = Gtk.EventBox()
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        v.get_style_context().add_class("sp-card")
        v.set_size_request(250, 180) if self.tablet else v.set_size_request(230, 150)
        top = Gtk.Box()
        x = Gtk.Button(label="×")
        x.get_style_context().add_class("sp-x")

        def close(*_):
            subprocess.run(["wlrctl", "toplevel", "close", f"app_id:{aid}", f"title:{title}"])
            ev.get_parent().destroy() if isinstance(ev.get_parent(), Gtk.FlowBoxChild) else ev.destroy()
            return True
        x.connect("clicked", close)
        if self.tablet and not self.split:
            sp = Gtk.Button()                       # split screen with this app on the left
            _im = Gtk.Image.new_from_icon_name("view-dual-symbolic", Gtk.IconSize.BUTTON)
            _im.set_pixel_size(20)
            sp.add(_im)
            sp.set_tooltip_text("Split screen")
            sp.get_style_context().add_class("sp-x")
            sp.connect("clicked", lambda *_: self.pick(aid, title, start=True))
            top.pack_start(sp, False, False, 0)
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

        # a tap switches to the app; swiping the card up closes it (as on a tablet)
        drag = Gtk.GestureDrag.new(ev)
        st = {"dy": 0, "dx": 0}

        def upd(_g, dx, dy):
            st["dx"], st["dy"] = dx, dy
            v.set_opacity(max(0.25, 1 - max(0, -dy) / 220))
            return True

        def fin(_g, dx, dy):
            v.set_opacity(1)
            if dy < -90 and abs(dy) > abs(dx):
                close()
            elif abs(dx) < 12 and abs(dy) < 12:
                if self.split:
                    self.pick(aid, title)
                    return True
                subprocess.run(["wlrctl", "toplevel", "focus", f"app_id:{aid}", f"title:{title}"])
                Gtk.main_quit()
            return True
        drag.connect("drag-update", upd)
        drag.connect("drag-end", fin)
        ev._drag = drag
        ev.add_events(Gdk.EventMask.BUTTON_RELEASE_MASK)
        ev.connect("button-release-event", lambda *_: True)       # not a tap on the empty space
        return ev

    def pick(self, aid, title, start=False):
        """Split screen: the first app picked takes the left half, the second the right half (as on an iPad)."""
        side = "F8" if (start or self.split == 1) else "F9"
        m = [f"app_id:{aid}"] + ([f"title:{title}"] if title else [])
        self.hide()                       # the app, not this view, gets the window keys

        def act():
            subprocess.run(["wlrctl", "toplevel", "focus", *m], capture_output=True)
            time.sleep(0.12)
            subprocess.run(["wtype", "-M", "ctrl", "-M", "alt", "-M", "logo", "-k", side, "-m", "logo", "-m", "alt",
                            "-m", "ctrl"], capture_output=True)
            if side == "F8":
                self.split = 2
                self.head.set_text("Split screen: now tap the app for the right side")
                GLib.timeout_add(250, lambda: (self.show_all(), False)[1])
            else:
                Gtk.main_quit()
            return False
        GLib.timeout_add(120, act)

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
