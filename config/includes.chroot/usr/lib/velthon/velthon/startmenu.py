"""VELTHON Start — All Apps laid out like Windows 11's Start menu, with VELTHON's touch.

Chosen in Settings › Dock & taskbar › All Apps view ("Windows"), and always in Business mode. A panel rises above
the taskbar: search at the top, Pinned apps in a grid, All apps A–Z one click away, Recommended (apps you used
lately) underneath, and your name with the power button at the bottom. The VELTHON mark and the theme's gold
accent mark it as VELTHON. Esc, clicking outside or pressing Start again closes it.
"""
import os
import subprocess
import sys

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gdk, GLib, Gtk, GtkLayerShell, Pango  # noqa: E402

sys.path.insert(0, "/usr/lib/velthon")
from velthon import common as C  # noqa: E402

GLib.set_prgname("velthon-start")
COLS = 6
ICON = 34


def first_name():
    try:
        import pwd
        n = pwd.getpwuid(os.getuid()).pw_gecos.split(",")[0].strip()
        return n or os.environ.get("USER", "You")
    except Exception:
        return os.environ.get("USER", "You")


class Start(Gtk.Window):
    def __init__(self, sock):
        super().__init__()
        self.sock = sock
        self.set_app_paintable(True)
        vis = self.get_screen().get_rgba_visual()
        if vis:
            self.set_visual(vis)
        GtkLayerShell.init_for_window(self)
        GtkLayerShell.set_namespace(self, "velthon-start")
        GtkLayerShell.set_layer(self, GtkLayerShell.Layer.OVERLAY)
        GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.EXCLUSIVE)
        GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.BOTTOM, True)
        GtkLayerShell.set_margin(self, GtkLayerShell.Edge.BOTTOM, 12)
        t = C.theme()
        self.t = t
        panel_bg = C.with_alpha(t["surface"], 0.94)
        C.apply_css(f"""
        window, window.background {{ background: transparent; }}
        .st-panel {{ background: {panel_bg}; border: 1px solid {t['edge']}; border-radius: 12px;
                     box-shadow: 0 12px 32px rgba(0,0,0,0.35); }}
        .st-search {{ background: {C.with_alpha(t['text'], 0.06)}; border: 1px solid {t['edge']}; border-bottom: 2px solid {t['accent']};
                      border-radius: 18px; padding: 7px 16px; color: {t['text']}; font-size: 14px; }}
        .st-h {{ color: {t['text']}; font-size: 14px; font-weight: 600; }}
        .st-more {{ background: {C.with_alpha(t['text'], 0.06)}; border: 1px solid {t['edge']}; border-radius: 6px;
                    padding: 2px 10px; color: {t['text']}; font-size: 12px; box-shadow: none; }}
        .st-more:hover {{ background: {C.with_alpha(t['text'], 0.12)}; }}
        .st-app {{ background: transparent; border: none; box-shadow: none; border-radius: 6px; padding: 8px 4px; }}
        .st-app:hover {{ background: {C.with_alpha(t['text'], 0.08)}; }}
        .st-name {{ color: {t['text']}; font-size: 12px; }}
        .st-sub {{ color: {t['muted']}; font-size: 11px; }}
        .st-letter {{ color: {C.readable(t['accent'], t['surface'], 3.0, t)}; font-size: 13px; font-weight: 600; padding: 8px 0 2px 12px; }}
        .st-foot {{ background: {C.with_alpha(t['text'], 0.04)}; border-top: 1px solid {t['edge']};
                    border-radius: 0 0 12px 12px; padding: 10px 28px; }}
        .st-user {{ color: {t['text']}; font-size: 13px; }}
        .st-avatar {{ background: {t['accent']}; color: {t['ink'] if 'ink' in t else '#141414'}; border-radius: 16px;
                      min-width: 32px; min-height: 32px; font-size: 14px; }}
        .st-power {{ background: transparent; border: none; box-shadow: none; border-radius: 6px; padding: 6px 9px; color: {t['text']}; }}
        .st-power:hover {{ background: {C.with_alpha(t['text'], 0.10)}; }}
        """)
        sh = 768
        try:
            sh = Gdk.Display.get_default().get_monitor(0).get_geometry().height
        except Exception:
            pass
        panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        panel.get_style_context().add_class("st-panel")
        panel.set_size_request(640, min(720, int(sh * 0.86)))
        self.add(panel)
        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        body.set_margin_top(24)
        body.set_margin_start(30)
        body.set_margin_end(30)
        panel.pack_start(body, True, True, 0)
        self.search = Gtk.Entry(placeholder_text="Search for apps, settings and documents")
        self.search.get_style_context().add_class("st-search")
        self.search.connect("changed", lambda *_: self.render())
        self.search.connect("activate", self.open_first)
        body.pack_start(self.search, False, False, 0)
        self.stack = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        sc = Gtk.ScrolledWindow()
        sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sc.add(self.stack)
        body.pack_start(sc, True, True, 0)
        # bottom: you and the power button, with the VELTHON mark
        foot = Gtk.Box(spacing=10)
        foot.get_style_context().add_class("st-foot")
        av = Gtk.Label(label=first_name()[:1].upper())
        av.get_style_context().add_class("st-avatar")
        foot.pack_start(av, False, False, 0)
        un = Gtk.Label(label=first_name(), xalign=0)
        un.get_style_context().add_class("st-user")
        foot.pack_start(un, False, False, 0)
        look = Gtk.Button(label="Phone view")
        look.get_style_context().add_class("st-more")
        look.set_tooltip_text("Show All Apps like a phone, with folders (change back in its Style menu)")
        look.connect("clicked", lambda *_: (C.save(apps_view="phone", apps_view_own="phone"),
                                            subprocess.Popen(["sh", "-c", "sleep 0.4; velthon-launchpad"], start_new_session=True),
                                            self.close_now()))
        foot.pack_end(look, False, False, 6)
        pw = Gtk.Button(label="⏻")
        pw.get_style_context().add_class("st-power")
        pw.set_tooltip_text("Lock, sleep, restart or shut down")
        pw.connect("button-release-event", lambda _b, e: (setattr(self, "_menu", C.velthon_menu(e)), True)[1])
        foot.pack_end(pw, False, False, 0)
        try:
            mark = Gtk.Image.new_from_pixbuf(C.velthon_tile_pixbuf(26))
            mark.set_tooltip_text("VELTHON")
            foot.pack_end(mark, False, False, 6)
        except Exception:
            pass
        panel.pack_end(foot, False, False, 0)
        self.view = "home"
        self.apps = sorted(C.all_apps(), key=lambda a: a.get_display_name().lower())
        self.render()
        self.connect("key-press-event", self.on_key)
        self.connect("focus-out-event", lambda *_: GLib.timeout_add(150, self.maybe_close))
        self.connect("destroy", Gtk.main_quit)
        if sock is not None:
            C.on_message(sock, lambda _m: self.close_now())
        self.show_all()
        self.search.grab_focus()

    # ---------------------------------------------------------------- views
    def clear(self):
        for c in self.stack.get_children():
            self.stack.remove(c)

    def header(self, title, more=None, fn=None):
        row = Gtk.Box()
        h = Gtk.Label(label=title, xalign=0)
        h.get_style_context().add_class("st-h")
        row.pack_start(h, True, True, 0)
        if more:
            b = Gtk.Button(label=more)
            b.get_style_context().add_class("st-more")
            b.connect("clicked", lambda *_: fn())
            row.pack_end(b, False, False, 0)
        self.stack.pack_start(row, False, False, 4)

    def tile(self, a):
        b = Gtk.Button()
        b.get_style_context().add_class("st-app")
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        col.pack_start(Gtk.Image.new_from_pixbuf(C.icon(a, ICON)), False, False, 0)
        n = Gtk.Label(label=a.get_display_name())
        n.set_ellipsize(Pango.EllipsizeMode.END)
        n.set_max_width_chars(11)
        n.get_style_context().add_class("st-name")
        col.pack_start(n, False, False, 0)
        b.add(col)
        b.set_size_request(88, -1)
        b.connect("clicked", lambda *_: self.open(a))
        return b

    def line(self, a, sub=""):
        b = Gtk.Button()
        b.get_style_context().add_class("st-app")
        row = Gtk.Box(spacing=12)
        row.pack_start(Gtk.Image.new_from_pixbuf(C.icon(a, 28)), False, False, 0)
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        n = Gtk.Label(label=a.get_display_name(), xalign=0)
        n.get_style_context().add_class("st-name")
        v.pack_start(n, False, False, 0)
        if sub:
            s = Gtk.Label(label=sub, xalign=0)
            s.get_style_context().add_class("st-sub")
            v.pack_start(s, False, False, 0)
        row.pack_start(v, True, True, 0)
        b.add(row)
        b.connect("clicked", lambda *_: self.open(a))
        return b

    def grid(self, apps):
        g = Gtk.FlowBox()
        g.set_selection_mode(Gtk.SelectionMode.NONE)
        g.set_max_children_per_line(COLS)
        g.set_min_children_per_line(COLS)
        g.set_homogeneous(True)
        for a in apps:
            g.add(self.tile(a))
        return g

    def pinned(self):
        pins = C.settings().get("start_pins") or C.settings().get("dock_pins", [])
        out = []
        for p in pins:
            hit = next((a for a in self.apps if C.app_id(a).lower() in (p.lower(), p.lower().split(".")[-1])), None)
            if hit and hit not in out:
                out.append(hit)
        for a in self.apps:                       # fill the grid like Windows does
            if len(out) >= 18:
                break
            if a not in out and C.app_id(a).startswith("velthon-"):
                out.append(a)
        return out[:18]

    def render(self):
        self.clear()
        q = self.search.get_text().strip().lower()
        if q:
            hits = [a for a in self.apps if q in a.get_display_name().lower() or q in (a.get_description() or "").lower()]
            self.header("Best match" if hits else "No apps match")
            for a in hits[:12]:
                self.stack.pack_start(self.line(a, a.get_description() or ""), False, False, 0)
        elif self.view == "all":
            self.header("All apps", "‹ Back", lambda: self.show("home"))
            letter = None
            for a in self.apps:
                L = a.get_display_name()[:1].upper()
                L = L if L.isalpha() else "#"
                if L != letter:
                    letter = L
                    lab = Gtk.Label(label=L, xalign=0)
                    lab.get_style_context().add_class("st-letter")
                    self.stack.pack_start(lab, False, False, 0)
                self.stack.pack_start(self.line(a), False, False, 0)
        else:
            self.header("Pinned", "All apps ›", lambda: self.show("all"))
            self.stack.pack_start(self.grid(self.pinned()), False, False, 0)
            rec = [a for a in C.recent_apps(6) if a]
            self.header("Recommended")
            if rec:
                g = Gtk.Grid(column_spacing=8, row_spacing=4, column_homogeneous=True)
                for i, a in enumerate(rec):
                    g.attach(self.line(a, "Recently opened"), i % 2, i // 2, 1, 1)
                self.stack.pack_start(g, False, False, 0)
            else:
                s = Gtk.Label(label="Apps you open will show here.", xalign=0)
                s.get_style_context().add_class("st-sub")
                self.stack.pack_start(s, False, False, 0)
        self.stack.show_all()

    def show(self, v):
        self.view = v
        self.render()

    # ---------------------------------------------------------------- actions
    def open(self, a):
        C.launch(a)
        self.close_now()

    def open_first(self, *_):
        q = self.search.get_text().strip().lower()
        hits = [a for a in self.apps if q in a.get_display_name().lower()]
        if hits:
            self.open(hits[0])
        elif q:
            subprocess.Popen(["velthon-search", q])
            self.close_now()

    def on_key(self, _w, e):
        if e.keyval == Gdk.KEY_Escape:
            if self.search.get_text():
                self.search.set_text("")
            elif self.view != "home":
                self.show("home")
            else:
                self.close_now()
            return True
        return False

    def maybe_close(self):
        if not self.has_toplevel_focus() and not getattr(self, "_menu", None):
            self.close_now()
        return False

    def close_now(self):
        self.destroy()


def main():
    sock = C.single_instance("start")
    if sock is None:
        return
    Start(sock)
    Gtk.main()


if __name__ == "__main__":
    main()
