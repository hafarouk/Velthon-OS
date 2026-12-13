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


def recent_files(n=5):
    """[(path, "Today 14:05")] from the files apps opened lately (recently-used.xbel), newest first."""
    import datetime as _dt
    import xml.etree.ElementTree as ET
    from urllib.parse import unquote, urlparse
    out = []
    try:
        root = ET.parse(os.path.expanduser("~/.local/share/recently-used.xbel")).getroot()
        items = []
        for b in root.iter("bookmark"):
            u = urlparse(b.get("href", ""))
            if u.scheme != "file":
                continue
            p = unquote(u.path)
            if os.path.isfile(p):
                items.append((b.get("visited") or b.get("modified") or "", p))
        items.sort(reverse=True)
        today = _dt.date.today()
        for stamp, p in items[:n]:
            try:
                t = _dt.datetime.fromisoformat(stamp.replace("Z", "+00:00")).astimezone()
                when = ("Today " if t.date() == today else t.strftime("%b %-d ")) + t.strftime("%H:%M")
            except Exception:
                when = ""
            out.append((p, when))
    except Exception:
        pass
    return out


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
        panel_bg = C.with_alpha(t["surface"], 1)      # solid, like Windows 11: nothing behind shows through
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
        .st-side {{ background: {C.with_alpha(t['text'], 0.035)}; border-left: 1px solid {t['edge']}; }}
        .st-close {{ background: transparent; border: none; box-shadow: none; color: {t['muted']}; border-radius: 6px; padding: 2px 8px; }}
        .st-close:hover {{ background: #E81123; color: #FFFFFF; }}
        .st-day {{ color: {t['text']}; font-size: 11px; min-width: 26px; min-height: 22px; }}
        .st-day.today {{ background: {t['accent']}; color: #141414; border-radius: 11px; }}
        .st-day.other {{ color: alpha({t['muted']}, 0.5); }}
        .st-day.hol {{ color: {C.readable(t['accent'], t['surface'], 3.0, t)}; }}
        .st-when {{ color: {C.readable(t['accent'], t['surface'], 3.0, t)}; font-size: 11px; }}
        """)
        sh = 768
        try:
            sh = Gdk.Display.get_default().get_monitor(0).get_geometry().height
        except Exception:
            pass
        sw = 1366
        try:
            sw = Gdk.Display.get_default().get_monitor(0).get_geometry().width
        except Exception:
            pass
        # the side column (recent files, calendar, next events) is on every laptop; very small screens get it narrower
        side_w = 280 if sw >= 1150 else (240 if sw >= 900 else 0)
        main_w = 640 if sw >= 1150 else 560
        panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        panel.get_style_context().add_class("st-panel")
        panel.set_size_request(main_w + side_w, min(720, int(sh * 0.86)))
        self.add(panel)
        top = Gtk.Box()
        x = Gtk.Button(label="\u2715")
        x.get_style_context().add_class("st-close")
        x.set_tooltip_text("Close (Esc)")
        x.connect("clicked", lambda *_: self.close_now())
        top.pack_end(x, False, False, 6)
        top.set_margin_top(6)
        panel.pack_start(top, False, False, 0)
        cols = Gtk.Box()
        panel.pack_start(cols, True, True, 0)
        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        body.set_margin_top(4)
        body.set_margin_start(30)
        body.set_margin_end(30)
        cols.pack_start(body, True, True, 0)
        if side_w:
            side = self.side_column()
            side.set_size_request(side_w, -1)
            cols.pack_end(side, False, False, 0)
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
        look = Gtk.Button(label="Style ▾")
        look.get_style_context().add_class("st-more")
        look.set_tooltip_text("Choose how All Apps looks: Windows 11 Start or phone folders, and how folders are sorted")
        look.connect("button-release-event", lambda _b, e: (self.style_menu(e), True)[1])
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

    def app_menu(self, a, e):
        """Right-click an app: Open, Pin to Start, Add to Dock, VIP, Add to desktop (Start stays open)."""
        self._menu = C.app_menu(a, e, changed=lambda: GLib.idle_add(self.render))
        self._menu.connect("deactivate", lambda *_: GLib.timeout_add(300, lambda: setattr(self, "_menu", None) or False))
        return True

    def style_menu(self, e):
        m = Gtk.Menu()
        st = C.settings()

        def item(label, on, fn):
            mi = Gtk.MenuItem(label=("\u2713  " if on else "     ") + label)
            mi.connect("activate", lambda *_: fn())
            m.append(mi)

        def head(text):
            mi = Gtk.MenuItem(label=text)
            mi.set_sensitive(False)
            m.append(mi)
        head("Look")
        item("Windows 11 \u2014 Start menu", True, lambda: None)
        item("Phone \u2014 folders and pages", False, lambda: self.restyle(apps_view="phone", apps_view_own="phone"))
        m.append(Gtk.SeparatorMenuItem())
        head("Folders (phone look)")
        cur = st.get("folder_scheme", "mode")
        item("Follow my mode", cur == "mode", lambda: self.restyle(folder_scheme="mode", apps_view="phone", apps_view_own="phone"))
        for k, (n, _x) in C.FOLDER_SCHEMES.items():
            item(n, cur == k, lambda k=k: self.restyle(folder_scheme=k, apps_view="phone", apps_view_own="phone"))
        m.show_all()
        self.menu_open = True
        m.connect("deactivate", lambda *_: setattr(self, "menu_open", False))
        m.popup_at_pointer(e)
        self._menu = m

    def restyle(self, **kw):
        C.save(**kw)
        subprocess.Popen(["sh", "-c", "sleep 0.4; velthon-launchpad"], start_new_session=True)
        self.close_now()

    # ---------------------------------------------------------------- side: recent files, then the calendar
    def side_column(self):
        import calendar as _cal
        import datetime as _dt
        side = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        side.get_style_context().add_class("st-side")
        inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        inner.set_margin_start(18)
        inner.set_margin_end(16)
        inner.set_margin_top(4)
        side.pack_start(inner, True, True, 0)
        h = Gtk.Label(label="Recent", xalign=0)
        h.get_style_context().add_class("st-h")
        inner.pack_start(h, False, False, 2)
        files = recent_files(5)
        if not files:
            e = Gtk.Label(label="Files you open will show here.", xalign=0)
            e.get_style_context().add_class("st-sub")
            inner.pack_start(e, False, False, 0)
        for path, when in files:
            b = Gtk.Button()
            b.get_style_context().add_class("st-app")
            row = Gtk.Box(spacing=10)
            try:
                from gi.repository import Gio
                ic = Gio.content_type_get_icon(Gio.content_type_guess(path, None)[0])
                img = Gtk.Image.new_from_gicon(ic, Gtk.IconSize.LARGE_TOOLBAR)
            except Exception:
                img = Gtk.Image.new_from_icon_name("text-x-generic", Gtk.IconSize.LARGE_TOOLBAR)
            row.pack_start(img, False, False, 0)
            v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            n = Gtk.Label(label=os.path.basename(path), xalign=0)
            n.set_ellipsize(Pango.EllipsizeMode.MIDDLE)
            n.set_max_width_chars(24)
            n.get_style_context().add_class("st-name")
            v.pack_start(n, False, False, 0)
            w = Gtk.Label(label=when, xalign=0)
            w.get_style_context().add_class("st-sub")
            v.pack_start(w, False, False, 0)
            row.pack_start(v, True, True, 0)
            b.add(row)
            b.connect("clicked", lambda _b, p=path: (subprocess.Popen(["xdg-open", p]), self.close_now()))
            inner.pack_start(b, False, False, 0)
        # calendar: this month, then what's next
        today = _dt.date.today()
        ch = Gtk.Box()
        h2 = Gtk.Label(label=today.strftime("%B %Y"), xalign=0)
        h2.get_style_context().add_class("st-h")
        ch.pack_start(h2, True, True, 0)
        ob = Gtk.Button(label="Open")
        ob.get_style_context().add_class("st-more")
        ob.connect("clicked", lambda *_: (C.run("velthon-calendar"), self.close_now()))
        ch.pack_end(ob, False, False, 0)
        ch.set_margin_top(12)
        inner.pack_start(ch, False, False, 2)
        g = Gtk.Grid(column_homogeneous=True, row_spacing=2)
        for i, d in enumerate("MTWTFSS"):
            l = Gtk.Label(label=d)
            l.get_style_context().add_class("st-sub")
            g.attach(l, i, 0, 1, 1)
        for r, week in enumerate(_cal.Calendar(0).monthdatescalendar(today.year, today.month)):
            for c, d in enumerate(week):
                l = Gtk.Label(label=str(d.day))
                sc = l.get_style_context()
                sc.add_class("st-day")
                if d == today:
                    sc.add_class("today")
                elif d.month != today.month:
                    sc.add_class("other")
                else:
                    try:
                        hol = C.holidays_on(d)
                    except Exception:
                        hol = []
                    if hol:
                        sc.add_class("hol")
                        l.set_tooltip_text(", ".join(hol))
                g.attach(l, c, r + 1, 1, 1)
        inner.pack_start(g, False, False, 0)
        try:
            from velthon.today import _events
            evs = _events(3)
        except Exception:
            evs = []
        if not evs:
            e = Gtk.Label(label="Nothing planned", xalign=0)
            e.get_style_context().add_class("st-sub")
            inner.pack_start(e, False, False, 4)
        for when, what in evs:
            v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            a = Gtk.Label(label=when, xalign=0)
            a.get_style_context().add_class("st-when")
            b2 = Gtk.Label(label=what, xalign=0)
            b2.set_ellipsize(Pango.EllipsizeMode.END)
            b2.get_style_context().add_class("st-name")
            v.pack_start(a, False, False, 0)
            v.pack_start(b2, False, False, 0)
            v.set_margin_top(4)
            inner.pack_start(v, False, False, 0)
        return side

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
        b.connect("button-press-event", lambda _b, e, a=a: self.app_menu(a, e) if e.button == 3 else False)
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
        b.connect("button-press-event", lambda _b, e, a=a: self.app_menu(a, e) if e.button == 3 else False)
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
