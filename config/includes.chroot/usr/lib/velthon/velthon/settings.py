"""VELTHON Settings — one place for everything, in the VELTHON style."""
import os
import re
import subprocess
import threading
import sys

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, GLib, Gtk, Pango  # noqa: E402

sys.path.insert(0, "/usr/lib/velthon")
from velthon import common as C
from velthon.settings_more import More, velthon_version  # noqa: E402

GLib.set_prgname("velthon-settings")

PANELS = [
    # key, name, icon, sidebar section
    ("setup", "Set up VELTHON", "emblem-default", ""),
    ("wifi", "Wi‑Fi", "network-wireless", "Network"), ("bluetooth", "Bluetooth", "bluetooth", "Network"),
    ("modes", "Modes", "Spaces", "Personal"), ("launcher", "VIP & quiet hours", "AllApps", "Personal"),
    ("wellbeing", "Wellbeing", "Heart", "Personal"),
    ("weather", "Weather", "Weather", "Personal"), ("ai", "AI", "AI", "Personal"),
    ("appearance", "Appearance", "preferences-desktop-theme", "Personal"), ("dock", "Dock & taskbar", "user-desktop", "Personal"),
    ("notifications", "Notifications", "preferences-system-notifications", "Personal"), ("sound", "Sound", "audio-volume-high", "Personal"),
    ("display", "Display", "video-display", "Personal"), ("access", "Accessibility", "preferences-desktop-accessibility", "Personal"),
    ("mouse", "Mouse & touchpad", "input-mouse", "Devices"), ("keyboard", "Keyboard", "input-keyboard", "Devices"),
    ("printers", "Printers", "printer", "Devices"), ("battery", "Battery & power", "battery", "Devices"),
    ("users", "Users & password", "system-users", "People"), ("security", "Privacy & security", "Vault", "People"), ("accounts", "Accounts", "Mail", "People"),
    ("apps", "App Center", "Store", "Apps"), ("windows", "Windows apps", "Spaces", "Apps"), ("android", "Android apps", "android", "Apps"),
    ("defaults", "Default apps", "applications-system", "Apps"),
    ("datetime", "Date & time", "preferences-system-time", "System"), ("storage", "Storage", "drive-harddisk", "System"),
    ("updates", "Software updates", "software-update-available", "System"), ("thispc", "This PC", "cpu", "System"),
    ("about", "About", "computer", "System"),
]


def sh(*cmd, timeout=6):
    try:
        return subprocess.run(list(cmd), capture_output=True, text=True, timeout=timeout).stdout
    except Exception:
        return ""


class Settings(More, Gtk.Window):
    def style(self):
        t = C.theme()
        C.apply_css(f"""
        .st-side {{ background: {t['surface']}; }}
        .st-main {{ background: {t['bg']}; }}
        .st-h1 {{ color: {t['text']}; font-size: 20px; font-weight: 400; }}
        .st-h2 {{ color: {t['accent']}; font-size: 11px; letter-spacing: 1px; }}
        .st-row {{ background: {t['card']}; border: 1px solid {t['edge']}; border-radius: 10px; padding: 7px 12px; }}
        .st-txt {{ color: {t['text']}; font-size: 13px; }}
        .st-sub {{ color: {t['muted']}; font-size: 11px; }}
        .st-btn {{ background: {t['accent']}; color: {t['ink']}; border-radius: 12px; border: none; padding: 3px 12px; font-weight: 400; box-shadow: none; }}
        .st-btn2 {{ background: {t['card']}; color: {t['text']}; border-radius: 12px; border: 1px solid {t['edge']}; padding: 3px 12px; box-shadow: none; }}
        .st-swatch {{ border-radius: 16px; border: 2px solid transparent; padding: 8px; }}
        .st-swatch.on {{ border-color: {t['accent']}; }}
        list {{ background: transparent; }}
        .st-side row {{ border-radius: 8px; padding: 3px 8px; margin: 1px 8px; font-size: 13px; }}
        .st-side row:selected {{ background: alpha({t['accent']}, 0.22); }}
        .st-simple {{ background: alpha({t['accent']}, 0.14); border: 1px solid alpha({t['accent']}, 0.5); border-radius: 10px; padding: 8px 10px; }}
        .st-side label {{ color: {t['text']}; }}
        .st-side .st-group {{ color: {t['muted']}; font-size: 10px; letter-spacing: 1px; margin: 12px 18px 3px 18px; }}
        scale highlight {{ background: {t['accent']}; }}
        switch:checked {{ background: {t['accent']}; }}
        """)
        if C.settings().get("tablet_active"):
            # tablet mode: laid out like a tablet's settings: a wide list on the left in rounded groups, big rows a
            # finger hits easily, a large title, bigger switches and slider handles
            C.apply_css(f"""
            .st-side row {{ padding: 11px 14px; margin: 2px 12px; border-radius: 12px; font-size: 15px; }}
            .st-side .st-group {{ font-size: 11px; margin: 18px 24px 6px 24px; }}
            .st-side entry {{ min-height: 40px; border-radius: 20px; }}
            .st-h1 {{ font-size: 30px; margin-bottom: 6px; }}
            .st-h2 {{ font-size: 12px; margin-top: 10px; }}
            .st-row {{ border-radius: 16px; padding: 14px 18px; }}
            .st-txt {{ font-size: 15px; }}
            .st-sub {{ font-size: 12px; }}
            .st-btn, .st-btn2 {{ border-radius: 20px; padding: 9px 20px; min-height: 24px; }}
            switch {{ min-width: 56px; min-height: 30px; border-radius: 16px; }}
            switch slider {{ min-width: 26px; min-height: 26px; border-radius: 13px; }}
            scale slider {{ min-width: 26px; min-height: 26px; }}
            scale trough {{ min-height: 8px; border-radius: 4px; }}
            combobox button {{ min-height: 40px; border-radius: 12px; }}
            """)

    def __init__(self, start, preload=False):
        super().__init__(title="Settings")
        # always fits the screen: small laptops (1280x800, 1366x768) and larger text sizes included
        try:
            geo = Gdk.Display.get_default().get_monitor(0).get_workarea()
            sw, sh_ = geo.width, geo.height
        except Exception:
            sw, sh_ = 1366, 768
        self.set_default_size(min(860, sw - 60), min(560, sh_ - 120))
        self.set_size_request(min(640, sw - 40), min(420, sh_ - 120))
        self.set_icon_name("preferences-system")
        # opens the way you left it: maximized stays maximized
        if C.settings().get("settings_maximized", True):     # opens full size unless you made it smaller
            self.maximize()
        self.connect("window-state-event", lambda _w, e: (e.changed_mask & Gdk.WindowState.MAXIMIZED) and C.save(
            settings_maximized=bool(e.new_window_state & Gdk.WindowState.MAXIMIZED)) and False)
        self.style()
        paned = Gtk.Box()
        self.add(paned)
        side = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        side.get_style_context().add_class("st-side")
        side.set_size_request(300 if C.settings().get("tablet_active") else 220, -1)
        search = Gtk.SearchEntry()
        search.set_placeholder_text("Search")
        search.set_margin_top(12)
        search.set_margin_start(10)
        search.set_margin_end(10)
        search.set_margin_bottom(8)
        side.pack_start(search, False, False, 0)
        # Simple view, first thing in Settings: everything bigger, only the everyday settings and desktop cards
        simple = Gtk.Box(spacing=10)
        simple.get_style_context().add_class("st-simple")
        sl = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        st_ = Gtk.Label(label="Simple view", xalign=0)
        st_.get_style_context().add_class("st-txt")
        ss_ = Gtk.Label(label="Bigger, with only the everyday settings", xalign=0, wrap=True)
        ss_.get_style_context().add_class("st-sub")
        sl.pack_start(st_, False, False, 0)
        sl.pack_start(ss_, False, False, 0)
        simple.pack_start(sl, True, True, 0)
        self.simple_sw = Gtk.Switch(active=bool(C.settings().get("simple_view")), valign=Gtk.Align.CENTER)
        self.simple_sw.connect("notify::active", lambda w, _p: self.set_simple(w.get_active()))
        simple.pack_end(self.simple_sw, False, False, 0)
        simple.set_margin_start(10); simple.set_margin_end(10); simple.set_margin_top(10)
        side.pack_start(simple, False, False, 0)
        side.reorder_child(simple, 0)                    # first in Settings, above the search
        try:
            from velthon import tablet as _tab
            if _tab.capable() or _tab.touchscreen():
                tb = Gtk.Box(spacing=10)
                tb.get_style_context().add_class("st-simple")
                tv = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
                tl = Gtk.Label(label="Tablet mode", xalign=0)
                tl.get_style_context().add_class("st-txt")
                tv.pack_start(tl, False, False, 0)
                # what VELTHON sees right now, so you can tell why it switched (or didn't)
                ks = Gtk.Label(xalign=0)
                ks.get_style_context().add_class("st-sub")
                ks.set_line_wrap(True)
                ks.set_max_width_chars(30)

                def kb_line():
                    try:
                        k = _tab.keyboards()
                        ks.set_text(("Automatic · keyboard attached: " + k[0].split(" (")[0]) if k else
                                    "Automatic · no keyboard attached")
                    except Exception:
                        ks.set_text("")
                    return True
                kb_line()
                GLib.timeout_add_seconds(2, kb_line)
                tv.pack_start(ks, False, False, 0)
                tb.pack_start(tv, True, True, 0)
                tsw = Gtk.Switch(active=bool(C.settings().get("tablet_active")), valign=Gtk.Align.CENTER)

                def tab_toggle(w, _p):
                    _tab.override("tablet" if w.get_active() else "pc")
                    subprocess.Popen(["python3", "/usr/lib/velthon/velthon/tablet.py", "--apply"])
                    GLib.timeout_add(2500, lambda: self.relook() and False)
                tsw._hid = tsw.connect("notify::active", tab_toggle)

                def follow_mode():          # the switch shows the real mode, also when it changed by itself
                    on = bool(C.settings().get("tablet_active"))
                    if tsw.get_active() != on:
                        tsw.handler_block(tsw._hid)
                        tsw.set_active(on)
                        tsw.handler_unblock(tsw._hid)
                    return True
                GLib.timeout_add_seconds(1, follow_mode)
                tb.pack_end(tsw, False, False, 0)
                tb.set_margin_start(10); tb.set_margin_end(10); tb.set_margin_top(6)
                side.pack_start(tb, False, False, 0)
                side.reorder_child(tb, 1)
        except Exception:
            pass
        self.nav = Gtk.ListBox()
        # "Set up VELTHON" leaves the list once every step is done
        self.setup_done = all(st[1] for st in C.setup_steps())
        self.panels = [p for p in PANELS if not (p[0] == "setup" and self.setup_done)]
        for key, name, icon, group in self.panels:
            r = Gtk.ListBoxRow()
            r.group = group
            h = Gtk.Box(spacing=10)
            r.img, r.icon_name = Gtk.Image.new_from_pixbuf(C.icon(icon, 16)), icon
            h.pack_start(r.img, False, False, 0)
            h.pack_start(Gtk.Label(label=name, xalign=0), True, True, 0)
            r.add(h)
            r.key, r.name = key, name
            self.nav.add(r)
        self.nav.connect("row-selected", lambda _l, r: r and self.show_panel(r.key))

        def header(row, before):
            if row.group and (before is None or before.group != row.group):
                l = Gtk.Label(label=row.group.upper(), xalign=0)
                l.get_style_context().add_class("st-group")
                row.set_header(l)
            else:
                row.set_header(None)
        self.nav.set_header_func(header)
        self.search = search
        search.connect("search-changed", lambda e: self.nav.invalidate_filter())
        self.nav.set_filter_func(self.nav_filter)
        nav_sc = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
        nav_sc.add(self.nav)
        side.pack_start(nav_sc, True, True, 0)
        foot = Gtk.Label(label="© 2026 VELTHON")
        foot.get_style_context().add_class("st-sub")
        foot.set_margin_bottom(10)
        foot.set_margin_top(8)
        side.pack_end(foot, False, False, 0)
        side.pack_end(Gtk.Separator(), False, False, 0)     # the list scrolls above the line, never under the ©
        paned.pack_start(side, False, False, 0)
        scroller = Gtk.ScrolledWindow()
        scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroller.get_style_context().add_class("st-main")
        self.body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.body.set_margin_top(24)
        self.body.set_margin_start(30)
        self.body.set_margin_end(30)
        self.body.set_margin_bottom(30)
        ev = Gtk.EventBox()
        ev.get_style_context().add_class("st-main")
        ev.add(self.body)
        scroller.add(ev)
        paned.pack_start(scroller, True, True, 0)
        self.connect("destroy", Gtk.main_quit)
        # the page is built before the window appears, so it opens complete (no empty dark window for a moment)
        keys = [p[0] for p in self.panels]
        self.nav.select_row(self.nav.get_row_at_index(keys.index(start) if start in keys else 0))
        self.get_child().show_all()
        if not preload:
            self.show_all()

    SIMPLE = {"setup", "wifi", "bluetooth", "display", "sound", "appearance", "battery", "users", "weather",
              "datetime", "printers", "updates", "about"}

    def nav_filter(self, r):
        if C.settings().get("simple_view") and r.key not in self.SIMPLE:
            return False
        return self.search.get_text().lower() in r.name.lower()

    def set_simple(self, on):
        """Simple view: text 130%, icons 150%, a bigger Dock without the magnifying effect, the desktop's main cards
        only (Ask AI, weather, up next) and the everyday settings only. Off brings back exactly what was there."""
        s = C.settings()
        if bool(s.get("simple_view")) == on:
            return
        if on:
            prev = {k: s.get(k) for k in ("text_scale", "icon_scale", "dock_size", "dock_magnify", "today_cards")}
            C.save(simple_view=True, simple_prev=prev, text_scale=max(1.3, float(s.get("text_scale", 1.0))),
                   icon_scale=max(1.5, float(s.get("icon_scale", 1.0))), dock_size=max(60, int(s.get("dock_size", 42))),
                   dock_magnify=False, today_cards=["ask", "weather", "upnext"])
        else:
            prev = s.get("simple_prev") or {}
            C.save(simple_view=False, **{k: v for k, v in prev.items() if v is not None})
            if prev.get("today_cards") is None:
                C.save(today_cards=None)
        if getattr(self, "simple_sw", None) is not None and self.simple_sw.get_active() != on:
            self.simple_sw.set_active(on)
        import shutil
        shutil.rmtree(os.path.join(C.CACHE, "icons"), ignore_errors=True)
        subprocess.Popen(["velthon-session", "apply-theme"])
        self.nav.invalidate_filter()
        page = getattr(self, "current", None)
        if on and page not in self.SIMPLE:
            page = "appearance"
        self.relook(page)

    def relook(self, page=None):
        """A new theme, text size or icon size, applied in place: the window is not closed and reopened, so it
        stays maximized and where it was, with no dark flash."""
        C.reset_css()
        self.style()
        for r in self.nav.get_children():
            if getattr(r, "img", None) is not None:
                r.img.set_from_pixbuf(C.icon(r.icon_name, 16))
        self.show_panel(page or getattr(self, "current", None) or "appearance")
        return False

    # ---------------------------------------------------------- building blocks
    def clear(self, title):
        for c in self.body.get_children():
            self.body.remove(c)
        h = Gtk.Label(label=title, xalign=0)
        h.get_style_context().add_class("st-h1")
        self.body.pack_start(h, False, False, 6)

    def h2(self, text):
        l = Gtk.Label(label=text.upper(), xalign=0)
        l.get_style_context().add_class("st-h2")
        l.set_margin_top(12)
        self.body.pack_start(l, False, False, 0)

    def row(self, title, sub=None, widget=None, icon=None):
        b = Gtk.Box(spacing=12)
        b.get_style_context().add_class("st-row")
        if icon:
            b.pack_start(Gtk.Image.new_from_pixbuf(C.icon(icon, 18)), False, False, 0)
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        t = Gtk.Label(label=title, xalign=0)
        t.set_ellipsize(Pango.EllipsizeMode.END)
        t.get_style_context().add_class("st-txt")
        v.pack_start(t, False, False, 0)
        if sub:
            s = Gtk.Label(label=sub, xalign=0)
            s.set_line_wrap(True)
            s.set_max_width_chars(58)      # wraps instead of widening the window past the screen
            s.get_style_context().add_class("st-sub")
            v.pack_start(s, False, False, 0)
        b.pack_start(v, True, True, 0)
        if widget is not None:
            widget.set_valign(Gtk.Align.CENTER)
            b.pack_end(widget, False, False, 0)
        self.body.pack_start(b, False, False, 0)
        return b

    def button(self, label, fn, primary=True):
        b = Gtk.Button(label=label)
        b.get_style_context().add_class("st-btn" if primary else "st-btn2")
        b.connect("clicked", lambda *_: fn())
        return b

    def switch(self, on, fn):
        s = Gtk.Switch(active=on)
        s.connect("notify::active", lambda w, _p: fn(w.get_active()))
        return s

    def slider(self, lo, hi, val, fn):
        s = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, lo, hi, 1)
        s.set_value(val)
        s.set_draw_value(False)
        s.set_size_request(260, -1)
        s.connect("value-changed", lambda w: fn(int(w.get_value())))
        return s

    def show_panel(self, key):
        if key == "setup" and getattr(self, "setup_done", False):
            key = self.panels[0][0]                     # set-up finished: Settings opens on its first page
        self.current = key
        getattr(self, "p_" + key)()
        self.body.show_all()

    # ---------------------------------------------------------- panels
    def p_setup(self):
        self.clear("Set up VELTHON")
        steps = C.setup_steps()
        left = sum(1 for s in steps if not s[1])
        self.row(f"{left} steps left" if left else "All set", "Tap each step. It ticks itself when done.")
        for title, done, cmd in steps:
            self.row(("✓  " if done else "○  ") + title, None, None if done else self.button("Open", lambda c=cmd: C.run(*c)))

    def p_access(self):
        self.clear("Accessibility")
        s = C.settings()
        self.h2("Seeing")
        self.row("High contrast", "White on black with yellow for what you can press, in VELTHON and its apps",
                 self.switch(s.get("theme") == "high-contrast", self.high_contrast), "preferences-desktop-theme")
        self.row("Simple view", "Everything bigger, fewer settings and desktop cards (also at the top of Settings)",
                 self.switch(bool(C.settings().get("simple_view")), self.set_simple), "zoom-in")
        self.row("Magnifier", "Super + =  zooms in, Super + −  zooms out, Super + 0  turns the magnifier on or off",
                 self.button("Turn on", lambda: C.run("wtype", "-M", "logo", "0", "-m", "logo"), False), "zoom-in")
        self.h2("Hearing and speech")
        self.row("Screen reader", "Orca reads out what is on the screen and what you type. Super + Alt + S also turns it on or off.",
                 self.switch(os.path.exists(os.path.join(C.CONF_DIR, "screen-reader")), self.screen_reader), "audio-speakers")
        self.h2("Typing and pointing")
        self.row("Keyboard and its shortcuts", "Keyboard", self.button("Open", lambda: self.show_panel("keyboard"), False), "input-keyboard")
        self.row("All keyboard shortcuts", "Help and tips", self.button("Open", lambda: C.run("velthon-help", "keyboard"), False), "help-browser")

    def high_contrast(self, on):
        s = C.settings()
        if on:
            C.save(theme_before_contrast=s.get("theme", "gold-night"))
            C.apply_theme_pack("high-contrast")
        else:
            C.apply_theme_pack(s.get("theme_before_contrast") or "gold-night")
        C.run("velthon-session", "apply-theme")

    def screen_reader(self, on):
        f = os.path.join(C.CONF_DIR, "screen-reader")
        if on:
            open(f, "w").close()
            C.run("orca", "--replace")
        else:
            if os.path.exists(f):
                os.remove(f)
            sh("pkill", "-x", "orca")

    def p_wifi(self):
        self.clear("Wi‑Fi")
        on = "enabled" in sh("nmcli", "radio", "wifi")
        self.row("Wi‑Fi", None, self.switch(on, lambda v: (sh("nmcli", "radio", "wifi", "on" if v else "off"), GLib.timeout_add(1500, lambda: self.show_panel("wifi")))), "network-wireless")
        if not on:
            return
        self.h2("Networks")
        out = sh("nmcli", "-t", "-f", "IN-USE,SSID,SIGNAL,SECURITY", "dev", "wifi", "list", "--rescan", "auto", timeout=12)
        seen = set()
        for line in out.splitlines():
            parts = re.split(r"(?<!\\):", line)
            if len(parts) < 4 or not parts[1] or parts[1] in seen:
                continue
            seen.add(parts[1])
            ssid, sig, sec = parts[1].replace("\\:", ":"), parts[2], parts[3]
            using = parts[0] == "*"
            sub = ("Connected · " if using else "") + f"Signal {sig}%" + (" · 🔒" if sec and sec != "--" else "")
            self.row(ssid, sub, None if using else self.button("Join", lambda s=ssid, k=sec: self.join(s, k), False), "network-wireless")
        self.row("Other network options", "Hidden networks, VPN, saved networks", self.button("Open", lambda: C.run("nm-connection-editor"), False))

    def join(self, ssid, sec):
        """A proper centred dialog: network name, password with Show, and the result shown in the dialog itself."""
        secured = bool(sec and sec != "--")
        d = Gtk.Dialog(title="Join Wi‑Fi", transient_for=self, modal=True, use_header_bar=False)
        d.set_default_size(420, -1)
        d.set_resizable(False)
        d.set_position(Gtk.WindowPosition.CENTER_ON_PARENT)
        cancel = d.add_button("Cancel", Gtk.ResponseType.CANCEL)
        go = d.add_button("Join", Gtk.ResponseType.OK)
        go.get_style_context().add_class("st-btn")
        cancel.get_style_context().add_class("st-btn2")
        d.set_default_response(Gtk.ResponseType.OK)
        box = d.get_content_area()
        box.set_spacing(10)
        box.set_border_width(20)
        head = Gtk.Box(spacing=12)
        head.pack_start(Gtk.Image.new_from_pixbuf(C.icon("network-wireless", 28)), False, False, 0)
        hv = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        h1 = Gtk.Label(label=ssid, xalign=0)
        h1.set_ellipsize(Pango.EllipsizeMode.END)
        h1.get_style_context().add_class("st-h1")
        hv.pack_start(h1, False, False, 0)
        h2 = Gtk.Label(label="Enter the network password" if secured else "Open network — no password", xalign=0)
        h2.get_style_context().add_class("st-sub")
        hv.pack_start(h2, False, False, 0)
        head.pack_start(hv, True, True, 0)
        box.pack_start(head, False, False, 0)
        e = Gtk.Entry(visibility=False, placeholder_text="Password")
        e.set_activates_default(True)
        show = Gtk.CheckButton(label="Show password")
        show.connect("toggled", lambda c: e.set_visibility(c.get_active()))
        if secured:
            box.pack_start(e, False, False, 0)
            box.pack_start(show, False, False, 0)
        msg = Gtk.Label(xalign=0)
        msg.set_line_wrap(True)
        msg.get_style_context().add_class("st-sub")
        box.pack_start(msg, False, False, 0)
        spin = Gtk.Spinner()
        box.pack_start(spin, False, False, 0)
        d.show_all()
        spin.hide()

        def attempt(*_):
            pw = e.get_text()
            if secured and len(pw) < 8:
                msg.set_text("Wi‑Fi passwords have at least 8 characters.")
                return
            go.set_sensitive(False)
            msg.set_text("Connecting…")
            spin.show()
            spin.start()

            def work():
                # a failed try leaves a half-made profile behind; remove it so the next try starts clean
                cmd = ["nmcli", "--wait", "25", "dev", "wifi", "connect", ssid] + (["password", pw] if secured else [])
                p = subprocess.run(cmd, capture_output=True, text=True)
                ok = p.returncode == 0
                if not ok:
                    subprocess.run(["nmcli", "connection", "delete", "id", ssid], capture_output=True)
                GLib.idle_add(done, ok, (p.stderr or p.stdout).strip())
            threading.Thread(target=work, daemon=True).start()

        def done(ok, out):
            spin.stop()
            spin.hide()
            go.set_sensitive(True)
            if ok:
                d.destroy()
                C.run("notify-send", "Wi‑Fi", f"Connected to {ssid}")
                self.show_panel("wifi")
            else:
                low = out.lower()
                msg.set_text("Wrong password — try again." if ("secrets" in low or "password" in low or "802-11" in low)
                             else "Couldn't connect. Move closer to the router and try again.")
                e.grab_focus()
            return False

        d.connect("response", lambda _d, r: attempt() if r == Gtk.ResponseType.OK else d.destroy())

    def p_bluetooth(self):
        self.clear("Bluetooth")
        on = "Powered: yes" in sh("bluetoothctl", "show")
        self.row("Bluetooth", None, self.switch(on, lambda v: sh("bluetoothctl", "power", "on" if v else "off")), "bluetooth")
        self.h2("Devices")
        for line in sh("bluetoothctl", "devices", "Paired").splitlines():
            parts = line.split(" ", 2)
            if len(parts) == 3:
                self.row(parts[2], parts[1], self.button("Connect", lambda m=parts[1]: sh("bluetoothctl", "connect", m, timeout=15), False), "bluetooth")
        self.row("Pair a new device", "Headphones, mouse, keyboard, phone", self.button("Pair…", lambda: C.run("blueman-manager")))

    def p_display(self):
        self.clear("Display")
        try:
            cur, mx = int(sh("brightnessctl", "g")), int(sh("brightnessctl", "m"))
            val = round(cur * 100 / mx)
        except Exception:
            val = 70
        self.row("Brightness", None, self.slider(5, 100, val, lambda v: sh("brightnessctl", "-q", "s", f"{v}%")), "display-brightness")
        night = os.path.exists(os.path.join(C.CONF_DIR, "night-light"))
        self.row("Night light", "Warmer colours from sunset to sunrise where you are", self.switch(night, self.night), "weather-clear-night")
        self.device_mode_row()
        self.scale_row()          # text and icon size live in Appearance only
        self.row("Resolution and screen layout", "Advanced: resolution, refresh rate and where each screen sits",
                 self.button("Open…", lambda: C.run("wdisplays"), False), "preferences-desktop-display")

    def device_mode_row(self):
        """PC or tablet layout, on PCs that turn into tablets (Surface Pro, convertibles)."""
        try:
            from velthon import tablet
            if not tablet.capable() and not tablet.pen() and not tablet.touchscreen():
                return
        except Exception:
            return
        combo = Gtk.ComboBoxText()
        for code, name in (("auto", "Automatic (follows the keyboard)"), ("pc", "PC"), ("tablet", "Tablet")):
            combo.append(code, name)
        combo.set_active_id(C.settings().get("device_mode", "auto"))

        def changed(c):
            C.save(device_mode=c.get_active_id())
            subprocess.Popen(["python3", "/usr/lib/velthon/velthon/tablet.py", "--apply"])
        combo.connect("changed", changed)
        penname = tablet.pen()
        if penname:
            pc = Gtk.ComboBoxText()
            for code, name in (("notes", "Pen notes (write and draw)"), ("shot", "Screenshot to draw on"),
                               ("ai", "My Desktop AI"), ("off", "Nothing")):
                pc.append(code, name)
            pc.set_active_id(C.settings().get("pen_button", "notes"))
            pc.connect("changed", lambda c: C.save(pen_button=c.get_active_id()))
            self.row("Pen", f"Pen found ({penname}). Its top button: click as chosen here, double-click for a "
                     "screenshot to draw on, hold for My Desktop AI. Writing with the pen works in every app; "
                     "Pen notes turns handwriting into pages you can keep.", pc, "input-tablet")
        now = "tablet" if C.settings().get("tablet_active") else "PC"
        if not (tablet.capable() or tablet.touchscreen()):
            return
        self.row("Device mode", f"Tablet: bigger for touch, apps full screen, on-screen keyboard and the screen turns "
                 f"with the device. Now in {now} mode.", combo, "input-tablet")
        nav = Gtk.Switch(active=bool(C.settings().get("tablet_nav_buttons")), valign=Gtk.Align.CENTER)

        def nav_set(w, _p):
            C.save(tablet_nav_buttons=w.get_active())
            if C.settings().get("tablet_active"):      # the bottom of the screen changes at once
                subprocess.run(["pkill", "-f", "velthon/edges.py"])
                subprocess.Popen(["python3", "/usr/lib/velthon/velthon/edges.py"], start_new_session=True)
        nav.connect("notify::active", nav_set)
        gb = Gtk.Button(label="Show")
        gb.get_style_context().add_class("st-btn2")
        gb.set_valign(Gtk.Align.CENTER)
        gb.connect("clicked", lambda *_: subprocess.Popen(["python3", "/usr/lib/velthon/velthon/guide.py"],
                                                          start_new_session=True))
        self.row("Swipe guide", "How to use VELTHON as a tablet: the four swipes, shown with a moving finger.",
                 gb, "input-tablet")
        self.row("Navigation buttons", "In tablet mode: Back, Home and Open apps buttons along the bottom, instead of "
                 "swiping (swipe up for Open apps, swipe in from a side for Back, tap the bottom bar for Home).",
                 nav, "input-tablet")

    def scale_row(self):
        """The size of everything on the screen, on a slider (100-250%). Auto: VELTHON measures the screen and picks
        the size Windows would (150% on a Surface Pro 3)."""
        want = C.settings().get("display_scale", "auto")
        try:
            sys.path.insert(0, "/usr/lib/velthon")
            from velthon import display
            outs = display.outputs()
            auto = display.measured(outs[0]) if outs else 1.0
        except Exception:
            auto = 1.0
        cur = auto if want in (None, "auto") else float(want)
        box = Gtk.Box(spacing=10)
        sc = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 1.0, 2.5, 0.25)
        sc.set_value(cur)
        sc.set_draw_value(False)
        sc.set_size_request(260, -1)
        sc.add_mark(auto, Gtk.PositionType.BOTTOM, None)          # the measured size, as a tick
        pct = Gtk.Label(label=f"{round(cur * 100)}%" + (" (auto)" if want in (None, "auto") else ""))
        pct.set_width_chars(11)
        autob = Gtk.Button(label="Auto")
        autob.get_style_context().add_class("st-btn" if want in (None, "auto") else "st-btn2")
        st = {"timer": 0}

        def go(val):
            st["timer"] = 0
            C.save(display_scale=val)
            subprocess.Popen(["python3", "/usr/lib/velthon/velthon/display.py", "--apply"])
            return False

        def moved(scale):
            v = round(scale.get_value() / 0.25) * 0.25
            pct.set_text(f"{round(v * 100)}%")
            if st["timer"]:
                GLib.source_remove(st["timer"])
            st["timer"] = GLib.timeout_add(900, go, round(v, 2))
        sc.connect("value-changed", moved)
        autob.connect("clicked", lambda _b: (go("auto"), sc.set_value(auto), pct.set_text(f"{round(auto * 100)}% (auto)")))
        box.pack_start(sc, False, False, 0)
        box.pack_start(pct, False, False, 0)
        box.pack_start(autob, False, False, 0)
        self.row("Screen size", "Makes everything on the screen bigger or smaller. Auto picks the right size for this "
                 "screen; the tick marks it.", box, "zoom-in")

    def night(self, v):
        f = os.path.join(C.CONF_DIR, "night-light")
        if v:
            open(f, "w").close()
            C.run("velthon-session", "night-light")
        else:
            if os.path.exists(f):
                os.remove(f)
            sh("pkill", "-x", "wlsunset")

    def p_sound(self):
        self.clear("Sound")
        m = re.search(r"([\d.]+)", sh("wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"))
        vol = int(float(m.group(1)) * 100) if m else 50
        self.row("Volume", None, self.slider(0, 100, vol, lambda v: sh("wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", f"{v}%")), "audio-volume-high")
        self.row("Speakers, headphones and microphone", "Choose devices and levels", self.button("Open", lambda: C.run("pavucontrol"), False), "audio-card")
        self.row("Test the speakers", None, self.button("Play a sound", lambda: subprocess.Popen(
            ["sh", "-c", "pw-play /usr/share/sounds/freedesktop/stereo/complete.oga || speaker-test -t sine -l 1"]), False), "Speaker")
        self.row("Start-up and shut-down sounds", "A short VELTHON tune that plays only while the logo moves at start-up (when the logo animation is on), and one at shut-down",
                 self.switch(C.settings().get("chimes", True), lambda on: C.save(chimes=on)), "audio-volume-high")
        hwa = C.hardware().get("audio", {})
        if hwa.get("max98357a"):
            on = os.path.exists("/etc/velthon/cros-speakers-on")
            self.row("Laptop speakers", "This Chromebook's speaker amplifier has no built-in limit, so VELTHON plays it "
                     "through a level cap (about a third of full power, whatever the volume) to keep the speakers safe. "
                     "Headphones, Bluetooth and HDMI always work. Restart after changing.",
                     self.switch(on, lambda v: self.admin("speakers", "on" if v else "off", done=lambda c, o: self.toast(
                         ("Restart the laptop to " + ("use" if v else "switch off") + " the speakers.") if c == 0 else
                         "Couldn't change the speakers."))), "Speaker")
        self.h2("No sound?")
        self.row("Fix sound", "Turns on the Chromebook's speaker and headphone switches, and checks the audio driver",
                 self.button("Fix sound", self.fix_sound), "Speaker")
        cur = open("/etc/modprobe.d/velthon-audio.conf").read() if os.path.exists("/etc/modprobe.d/velthon-audio.conf") else ""
        drv = "SST" if "=2" in cur else "SOF" if "=3" in cur else "Automatic"
        box = Gtk.Box(spacing=4)
        for key, name in (("auto", "Automatic"), ("sof", "SOF"), ("sst", "SST")):
            b = Gtk.Button(label=name)
            b.get_style_context().add_class("st-btn" if name == drv else "st-btn2")
            b.connect("clicked", lambda _b, k=key: self.admin("audiodriver", k, done=lambda c, o: (
                self.toast("Audio driver changed. Restart the laptop to use it." if c == 0 else "Couldn't change the audio driver."), self.p_sound(), self.body.show_all())))
            box.pack_start(b, False, False, 0)
        self.row("Intel audio driver", "If Fix sound finds no sound card, try the other driver and restart (installed VELTHON only)", box, "audio-card")

    def fix_sound(self):
        hwa = C.hardware().get("audio", {})
        if hwa.get("max98357a") and not os.path.exists("/etc/velthon/cros-speakers-on"):
            # this Chromebook's speakers are kept off until they play through VELTHON's level cap: turn that on
            self.toast("Turning on the laptop speakers (with VELTHON's safe volume limit)… keep this open.")
            self.admin("speakers", "on", done=lambda c, o: (self.toast(
                "Speakers are ready. Restart the laptop now to hear them." if c == 0 else
                "Couldn't turn on the speakers."), self.p_sound(), self.body.show_all()))
            return
        out = sh("env", "VELTHON_WAIT=2", "/usr/lib/velthon/velthon-sound-fix").strip()
        if out.startswith("ok"):
            sh("sh", "-c", "pw-play /usr/share/sounds/freedesktop/stereo/complete.oga")
            self.toast("Speakers switched on. You should hear a sound now.")
        elif out == "none":
            self.toast("No sound card was found. Choose the other Intel audio driver below and restart.")
        else:
            self.toast("Sound card found and unmuted. If it's still silent, pick the speakers in “Speakers, headphones and microphone”.")

    def p_appearance(self):
        self.clear("Appearance")
        self.h2("Theme")
        row = Gtk.FlowBox(max_children_per_line=4, min_children_per_line=2, selection_mode=Gtk.SelectionMode.NONE,
                          column_spacing=12, row_spacing=12, homogeneous=True)
        cur = C.settings()["theme"]
        for key, t in C.THEMES.items():
            b = Gtk.Button()
            b.get_style_context().add_class("v-flat")
            v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            v.get_style_context().add_class("st-swatch")
            if key == cur:
                v.get_style_context().add_class("on")
            sw = Gtk.DrawingArea()
            sw.set_size_request(168, 100)
            sw.connect("draw", lambda w, cr, t=t: self.draw_swatch(cr, w, t))
            v.pack_start(sw, False, False, 0)
            lab = Gtk.Label(label=t["name"], xalign=0)
            lab.get_style_context().add_class("st-txt")
            v.pack_start(lab, False, False, 0)
            sub = Gtk.Label(label=t.get("about", ""), xalign=0)
            sub.get_style_context().add_class("st-sub")
            v.pack_start(sub, False, False, 0)
            b.add(v)
            b.connect("clicked", lambda _b, k=key: self.set_theme(k))
            row.add(b)
        self.body.pack_start(row, False, False, 0)
        s = C.settings()
        self.row("VELTHON line icons", "Use VELTHON's own line icons instead of the theme's colour icons",
                 self.switch(s["gold_icons"], lambda v: (C.save(gold_icons=v), self.refresh_icons())), "applications-graphics")
        design = Gtk.ComboBoxText()
        for code, name in (("glass", "Glass (the launcher's)"), ("colorglass", "Colour glass"), ("velthon", "VELTHON line icons"),
                           ("line", "Line only"), ("tiles", "VELTHON Tiles")):
            design.append(code, name)
        design.set_active_id(s.get("icon_style", "glass"))
        design.connect("changed", lambda c: (C.save(icon_style=c.get_active_id(), gold_icons=True), self.refresh_icons()))
        self.row("Icon design", "As on the VELTHON launcher. Glass: frosted tiles, white symbols (pick another symbol colour "
                 "below). Colour glass: glassy tiles in each app's colour. VELTHON line icons: dark tiles, gold symbols. "
                 "Apps with their own logo keep it, on the same tile.", design, "preferences-desktop-icons")
        weight = Gtk.ComboBoxText()
        for code, name, _w in C.ICON_WEIGHTS:
            weight.append(code, name)
        weight.set_active_id(s.get("icon_weight", "light"))
        weight.connect("changed", lambda c: (C.save(icon_weight=c.get_active_id()), self.refresh_icons()))
        self.row("Icon lines", "How thick the lines of the symbols are: Thin and Light look finer, Bold is easiest to see.",
                 weight, "Edit")
        self.h2("Symbol colour")
        row = Gtk.Box(spacing=10)
        cur = s.get("icon_color", "theme")
        for code, name in C.ICON_COLORS:
            b = Gtk.Button()
            b.get_style_context().add_class("v-flat")
            v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            v.get_style_context().add_class("st-swatch")
            if code == cur:
                v.get_style_context().add_class("on")
            col = C.theme()["accent"] if code == "theme" else code
            v.pack_start(Gtk.Image.new_from_pixbuf(C.vicon_pixbuf("AllApps", 34, col)), False, False, 0)
            lab = Gtk.Label(label=name)
            lab.get_style_context().add_class("st-sub")
            v.pack_start(lab, False, False, 0)
            b.add(v)
            b.connect("clicked", lambda _b, c=code: (C.save(icon_color=c), self.refresh_icons()))
            row.pack_start(b, False, False, 0)
        self.body.pack_start(row, False, False, 0)
        self.h2("Wallpaper")
        cur = s.get("wallpaper", "dusk")
        from gi.repository import GdkPixbuf
        flow = Gtk.FlowBox(max_children_per_line=5, min_children_per_line=3, selection_mode=Gtk.SelectionMode.NONE,
                           column_spacing=10, row_spacing=10, homogeneous=True)
        for code, name in C.WALLPAPERS:
            f = f"{C.SHARE}/sky/{C.sky_name(None)}.jpg" if code == "sky" else C.wallpaper_file(code)
            try:
                pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(f, 128, -1, True)
                if code == "sky":          # portrait sky photo: crop to a 16:9 thumbnail
                    pb = pb.new_subpixbuf(0, max(0, pb.get_height() // 2 - 36), 128, min(72, pb.get_height()))
                pb = pb.scale_simple(128, 72, GdkPixbuf.InterpType.BILINEAR)
            except Exception:
                pb = None
            flow.add(self.wall_tile(Gtk.Image.new_from_pixbuf(pb) if pb else Gtk.Label(label=name), name, code, cur))
        for code, name in C.SOLIDS:
            da = Gtk.DrawingArea()
            da.set_size_request(128, 72)
            da.connect("draw", lambda w, cr, c=code: (cr.set_source_rgb(*[int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)]), cr.paint()))
            flow.add(self.wall_tile(da, name, code, cur))
        own = Gtk.Button(label="Your own picture…")
        own.get_style_context().add_class("st-btn2")
        own.connect("clicked", lambda *_: self.own_wallpaper())
        da = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        da.set_size_request(128, 72)
        da.pack_start(own, True, False, 0)
        flow.add(da)
        self.body.pack_start(flow, False, False, 0)
        self.row("Night mode", "The desktop dims late at night, as on the VELTHON launcher.",
                 self.combo("night_mode", C.NIGHT_MODES, "off"), "Quiet")
        self.h2("Size")
        self.size_rows()
        self.h2("Desktop")
        clock = Gtk.ComboBoxText()
        for code, name in (("velthon", "VELTHON (large, centred)"), ("classic", "Classic (top left)"), ("off", "Off")):
            clock.append(code, name)
        clock.set_active_id(s.get("desktop_clock", "velthon"))
        clock.connect("changed", lambda c: C.save(desktop_clock=c.get_active_id()))
        self.row("Clock on the desktop", "The large clock with a line in the theme colour, like the VELTHON phone", clock,
                 "preferences-system-time")
        self.row("Status and next event", "Date, Wi-Fi and battery above the clock; greeting, weather and your next "
                 "calendar event under it. No place names.",
                 self.switch(s.get("desktop_details", True), lambda v: C.save(desktop_details=v)), "x-office-calendar")
        self.row("Clock look", "Glass: the launcher's home clock, frosted digits that fade out. Line: the lock screen's "
                 "clock with the gold line.", self.combo("desktop_clock_look", [("glass", "Glass (launcher home)"),
                                                                                ("line", "Line (like the lock screen)")], "glass"),
                 "preferences-system-time")
        self.row("Today page", "Cards beside the clock: weather, up next, an important note, indicators and Ask AI.",
                 self.switch(s.get("desktop_today", True), lambda v: C.save(desktop_today=v)), "Calendar")
        self.row("Today cards", "Add a month calendar, to-do list, timer, world clock or battery card, hide the ones you "
                 "don't use and change their order.", self.button("Choose…", lambda: __import__("velthon.today", fromlist=["x"]).edit_cards(self)), "Calendar")
        self.row("Message bar", "Your own words gliding across the top bar, fading in and out at its ends. It shows "
                 "with the Dock and Side Dock styles (not in tablet mode).",
                 self.switch(s.get("ticker_on", True), lambda v: C.save(ticker_on=v)), "Messages")
        msg = Gtk.Entry(text=s.get("ticker_text", "") or "", placeholder_text="Write your message (up to 70 words)")
        msg.set_width_chars(28)

        def save_msg(e, *_):
            words = e.get_text().split()
            C.save(ticker_text=" ".join(words[:70]))
            return False
        msg.connect("activate", save_msg)
        msg.connect("focus-out-event", save_msg)
        self.row("Your message", "What the message bar says. Press Enter to keep it; empty shows the motivation lines.",
                 msg, "Messages")
        self.row("Motivation in the message bar", "When you haven't written your own message, the bar shows short "
                 "motivation lines for your mode (Student, Business…) — the same ones the screensaver shows.",
                 self.switch(s.get("ticker_quotes", True), lambda v: C.save(ticker_quotes=v)), "Messages")
        self.row("Pointer", "VELTHON: a black pointer with a white outline and the VELTHON mark, easy to see on light "
                 "and dark backgrounds. Changes after you sign out and in.",
                 self.combo("cursor", [("velthon", "VELTHON"), ("standard", "Standard")], "velthon",
                            after=lambda: subprocess.Popen(["velthon-session", "apply-theme"])), "Display")
        self.row("Screensaver", "Motivation lines for your mode over a slowly moving sky, before the screen locks. "
                 "Any key or click ends it.",
                 self.combo("screensaver", [("0", "Off"), ("3", "After 3 minutes"), ("5", "After 5 minutes"),
                                            ("8", "After 8 minutes")], "5",
                            after=lambda: subprocess.Popen(["velthon-session", "idle"], start_new_session=True)), "Display")
        self.row("Message colour", None, self.combo("ticker_color", [("accent", "Theme colour"), ("white", "White"),
                 ("gold", "Gold"), ("sky", "Sky blue"), ("mint", "Mint"), ("rose", "Rose"), ("lilac", "Lilac")], "accent"), "Messages")
        self.row("Trash on the desktop", "Drop files on it from any window; it shows when it needs emptying.",
                 self.switch(s.get("desktop_trash", True), lambda v: C.save(desktop_trash=v)), "Trash")
        self.row("Line on the lock screen", "Under the clock, underlined: a line for your mode (Study, Work, Everyday, Web & media).",
                 self.switch(s.get("lock_quote", True), lambda v: C.save(lock_quote=v)), "Lock")
        self.row("Message speed", None, self.combo("ticker_speed", [("slow", "Slow"), ("normal", "Normal"), ("fast", "Fast")],
                 "normal"), "Messages")
        fx = Gtk.ComboBoxText()
        light = C.hardware().get("tier") == "light"
        for code, name in (("auto", "Automatic (" + ("light mode on this PC" if light else "full on this PC") + ")"),
                           ("full", "Full"), ("reduced", "Reduced (faster on older PCs)")):
            fx.append(code, name)
        fx.set_active_id(s.get("effects", "auto"))
        fx.connect("changed", lambda c: C.save(effects=c.get_active_id()))
        self.row("Effects", "Reduced keeps the sky still, turns off Dock magnifying and shadows and skips the start-up "
                 "animation", fx, "preferences-desktop-effects")
        self.row("VELTHON intro", "Play the VELTHON logo animation when the laptop starts",
                 self.switch(s.get("intro", True), lambda v: C.save(intro=v)), "start-here")
        self.row("Watch the intro now", None, self.button("Play", lambda: C.run("velthon-intro", "--force"), False), "media-playback-start")

    def choice_row(self, key, options, colour):
        """A row of rounded colour samples; the chosen one gets the gold ring."""
        cur = C.settings().get(key, "theme")
        row = Gtk.Box(spacing=10)
        for code, name, val in options:
            b = Gtk.Button()
            b.get_style_context().add_class("v-flat")
            v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            v.get_style_context().add_class("st-swatch")
            if code == cur:
                v.get_style_context().add_class("on")
            da = Gtk.DrawingArea()
            da.set_size_request(54, 34)
            da.connect("draw", self.draw_sample, colour(val))
            v.pack_start(da, False, False, 0)
            lab = Gtk.Label(label=name)
            lab.get_style_context().add_class("st-sub")
            v.pack_start(lab, False, False, 0)
            b.add(v)
            b.connect("clicked", lambda _b, c=code: (C.save(**{key: c}), self.p_dock(), self.body.show_all()))
            row.pack_start(b, False, False, 0)
        self.body.pack_start(row, False, False, 0)

    def draw_sample(self, w, cr, col):
        import math
        a = w.get_allocation()
        # checker so see-through colours read as glass
        for i in range(0, a.width, 8):
            for j in range(0, a.height, 8):
                g = 0.30 if (i // 8 + j // 8) % 2 else 0.22
                cr.set_source_rgb(g, g, g)
                cr.rectangle(i, j, 8, 8)
                cr.fill()
        rgba = Gdk.RGBA()
        rgba.parse(col if col else "rgba(0,0,0,0)")
        r = 10
        cr.new_sub_path()
        cr.arc(a.width - r, r, r, -math.pi / 2, 0)
        cr.arc(a.width - r, a.height - r, r, 0, math.pi / 2)
        cr.arc(r, a.height - r, r, math.pi / 2, math.pi)
        cr.arc(r, r, r, math.pi, 3 * math.pi / 2)
        cr.close_path()
        cr.set_source_rgba(rgba.red, rgba.green, rgba.blue, rgba.alpha)
        cr.fill()
        return False

    def size_rows(self):
        """Text and icon size on a slider: any size between the limits, not a few fixed steps. The value shows as you
        drag; VELTHON applies it once you let go (the whole desktop and the apps are redrawn at the new size)."""
        s = C.settings()
        for key, title, sub, lo, hi, icon in (
                ("text_scale", "Text size", "Text in menus, windows, the menu bar and VELTHON apps", 0.8, 2.0, "preferences-desktop-locale"),
                ("icon_scale", "Icon and folder size", "Icons and folders in All Apps, Search, Settings and apps (the Dock has its own size)", 0.7, 2.0, "zoom-in")):
            cur = min(hi, max(lo, float(s.get(key, 1.0))))
            box = Gtk.Box(spacing=10)
            small = Gtk.Label(label="A" if key == "text_scale" else "")
            sc = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, lo, hi, 0.05)
            sc.set_value(cur)
            sc.set_draw_value(False)
            sc.set_size_request(260, -1)
            sc.add_mark(1.0, Gtk.PositionType.BOTTOM, None)          # the default, as a tick
            pct = Gtk.Label(label=f"{round(cur * 100)}%")
            pct.set_width_chars(5)
            reset = Gtk.Button(label="Default")
            reset.get_style_context().add_class("st-btn2")
            state = {"timer": 0}

            def moved(scale, lab=pct, st=state, k=key):
                v = round(scale.get_value() / 0.05) * 0.05
                lab.set_text(f"{round(v * 100)}%")
                if st["timer"]:
                    GLib.source_remove(st["timer"])
                # applied when the slider rests (dragging, arrow keys or scroll), not on every step
                st["timer"] = GLib.timeout_add(900, lambda: (st.update(timer=0), self.set_size(k, round(v, 2)), False)[2])
            sc.connect("value-changed", moved)
            reset.connect("clicked", lambda _b, scale=sc: scale.set_value(1.0))
            if small.get_text():
                box.pack_start(small, False, False, 0)
            box.pack_start(sc, False, False, 0)
            if key == "text_scale":
                big = Gtk.Label()
                big.set_markup('<span size="x-large">A</span>')
                box.pack_start(big, False, False, 0)
            box.pack_start(pct, False, False, 0)
            box.pack_start(reset, False, False, 0)
            self.row(title, sub, box, icon)
        self.row("Folders in All Apps", "Right-click a folder to rename it, give it a colour or move it; right-click an app to "
                 "move it to another folder or a new one. Apps are sorted into folders by themselves.",
                 self.button("Reset folders", lambda: C.reset_folders(), False), "folder")

    def set_size(self, key, val):
        C.save(**{key: val})
        import shutil
        shutil.rmtree(os.path.join(C.CACHE, "icons"), ignore_errors=True)
        subprocess.Popen(["velthon-session", "apply-theme"])
        self.relook()

    def own_wallpaper(self):
        import shutil
        d = Gtk.FileChooserDialog(title="Choose a picture", transient_for=self, action=Gtk.FileChooserAction.OPEN)
        d.add_buttons("Cancel", Gtk.ResponseType.CANCEL, "Use", Gtk.ResponseType.OK)
        f = Gtk.FileFilter()
        f.set_name("Pictures")
        for pat in ("*.jpg", "*.jpeg", "*.png", "*.webp", "*.JPG", "*.PNG"):
            f.add_pattern(pat)
        d.add_filter(f)
        d.set_current_folder(os.path.expanduser("~/Pictures"))
        ok = d.run() == Gtk.ResponseType.OK
        path = d.get_filename()
        d.destroy()
        if not ok or not path:
            return
        dest_dir = os.path.expanduser("~/.local/share/velthon")
        os.makedirs(dest_dir, exist_ok=True)
        dest = os.path.join(dest_dir, "my-wallpaper" + os.path.splitext(path)[1].lower())
        shutil.copyfile(path, dest)          # kept even if the original is moved or deleted
        C.save(wallpaper=dest)
        self.p_appearance()

    def wall_tile(self, pic, name, code, cur):
        b = Gtk.Button()
        b.get_style_context().add_class("v-flat")
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        v.get_style_context().add_class("st-swatch")
        if code == cur:
            v.get_style_context().add_class("on")
        v.pack_start(pic, False, False, 0)
        lab = Gtk.Label(label=name)
        lab.get_style_context().add_class("st-sub")
        v.pack_start(lab, False, False, 0)
        b.add(v)
        b.connect("clicked", lambda *_: (C.save(wallpaper=code), self.p_appearance()))
        return b

    def refresh_icons(self, page="appearance"):
        import shutil
        shutil.rmtree(os.path.join(C.CACHE, "icons"), ignore_errors=True)
        os.makedirs(os.path.join(C.CACHE, "icons"), exist_ok=True)
        self.relook(page)

    _swatch_cache = {}

    def swatch_parts(self, t):
        """Wallpaper thumbnail and four sample icons in the theme's own icon set."""
        key = t["name"]
        if key in self._swatch_cache:
            return self._swatch_cache[key]
        from gi.repository import GdkPixbuf
        wall = None
        try:
            wall = GdkPixbuf.Pixbuf.new_from_file_at_scale(C.wallpaper_file(t.get("wallpaper", "dusk")), 168, 100, False)
        except Exception:
            pass
        icons = []
        if t.get("icons") == "velthon":
            for n in ("Browser", "Files", "Notes", "Settings"):
                try:
                    icons.append(C.vicon_pixbuf(n, 14, t["accent"]))
                except Exception:
                    pass
        else:
            it = Gtk.IconTheme()
            it.set_custom_theme(C.gtk_icon_theme(t))
            for n in ("firefox-esr", "system-file-manager", "accessories-text-editor", "preferences-system"):
                try:
                    icons.append(it.load_icon(n, 18, Gtk.IconLookupFlags.FORCE_SIZE))
                except Exception:
                    pass
        self._swatch_cache[key] = (wall, icons)
        return wall, icons

    def draw_swatch(self, cr, w, t):
        import math
        a = w.get_allocation()
        W, H = a.width, a.height
        r = 10
        cr.new_sub_path()
        cr.arc(W - r, r, r, -math.pi / 2, 0)
        cr.arc(W - r, H - r, r, 0, math.pi / 2)
        cr.arc(r, H - r, r, math.pi / 2, math.pi)
        cr.arc(r, r, r, math.pi, 3 * math.pi / 2)
        cr.close_path()
        cr.clip()
        wall, icons = self.swatch_parts(t)
        rgba = Gdk.RGBA()
        if wall:   # cover the whole card at whatever width the grid gives it (it used to stop at 168 px)
            k = max(W / wall.get_width(), H / wall.get_height())
            if abs(k - 1) > 0.01:
                from gi.repository import GdkPixbuf
                wall = wall.scale_simple(max(1, round(wall.get_width() * k)), max(1, round(wall.get_height() * k)),
                                         GdkPixbuf.InterpType.BILINEAR)
            Gdk.cairo_set_source_pixbuf(cr, wall, (W - wall.get_width()) / 2, (H - wall.get_height()) / 2)
            cr.paint()
        else:
            rgba.parse(t["bg"])
            cr.set_source_rgb(rgba.red, rgba.green, rgba.blue)
            cr.paint()
        # menu bar
        rgba.parse(t["glass"])
        cr.set_source_rgba(rgba.red, rgba.green, rgba.blue, max(0.6, rgba.alpha))
        cr.rectangle(0, 0, W, 9)
        cr.fill()
        # a small window in the theme's colours
        rgba.parse(t["surface"])
        cr.set_source_rgba(rgba.red, rgba.green, rgba.blue, 0.96)
        cr.rectangle(W * 0.18, 18, W * 0.64, H * 0.42)
        cr.fill()
        rgba.parse(t["accent"])
        cr.set_source_rgb(rgba.red, rgba.green, rgba.blue)
        cr.rectangle(W * 0.18 + 8, 26, W * 0.22, 5)
        cr.fill()
        # Dock with the theme's icons
        n = max(1, len(icons))
        size = 18
        dw = n * (size + 6) + 10
        x0, y0 = (W - dw) / 2, H - size - 12
        rgba.parse(t["glass"])
        cr.set_source_rgba(rgba.red, rgba.green, rgba.blue, max(0.55, rgba.alpha))
        cr.rectangle(x0, y0 - 3, dw, size + 8)
        cr.fill()
        for i, pb in enumerate(icons):
            k = C.pb_scale(pb)
            x = x0 + 8 + i * (size + 6) + (size - pb.get_width() / k) / 2
            y = y0 + 1 + (size - pb.get_height() / k) / 2
            C.paint_pixbuf(cr, pb, x, y)
        return False

    def set_theme(self, key):
        C.apply_theme_pack(key)
        import shutil
        shutil.rmtree(os.path.join(C.CACHE, "icons"), ignore_errors=True)
        open(os.path.join(C.CONF_DIR, "theme-chosen"), "w").close()
        C.run("velthon-session", "apply-theme")
        self.relook("appearance")

    def p_dock(self):
        self.clear("Dock & taskbar")
        s = C.settings()
        self.h2("Style")
        flow = Gtk.FlowBox(max_children_per_line=4, min_children_per_line=2, selection_mode=Gtk.SelectionMode.NONE,
                           column_spacing=12, row_spacing=12, homogeneous=True)
        for key, name, about in C.DOCK_STYLES:
            flow.add(self.style_card(key, name, about, s.get("dock_style", "dock") == key,
                                     lambda k=key: (C.save(dock_style=k), subprocess.Popen(["velthon-session", "apply-theme"]),
                                                    GLib.timeout_add(1500, lambda: (self.show_panel("dock"), False)[1]))))
        self.body.pack_start(flow, False, False, 0)
        self.h2("Window buttons")
        box = Gtk.Box(spacing=6)
        for key, name, about in C.WINDOW_BUTTONS:
            b = Gtk.Button(label=name)
            b.get_style_context().add_class("st-btn" if s.get("window_buttons", "velthon") == key else "st-btn2")
            b.connect("clicked", lambda _b, k=key: (C.save(window_buttons=k), subprocess.Popen(["velthon-session", "apply-theme"]),
                                                    GLib.timeout_add(1200, lambda: (self.show_panel("dock"), False)[1])))
            box.pack_start(b, False, False, 0)
        self.row("Title-bar buttons", "VELTHON: close, minimise and maximise icons on the left. Classic: on the right, like Windows", box, "Display")
        if s.get("dock_style", "dock") == "taskbar":
            self.row("Centre the taskbar apps", "Off: apps sit next to Search on the left",
                     self.switch(s.get("taskbar_center", True), lambda v: C.save(taskbar_center=v)), "Spaces")
        view = Gtk.ComboBoxText()
        view.append("phone", "Simple style (folders and pages)")
        view.append("windows", "Desk style (menu above the taskbar)")
        view.set_active_id(s.get("apps_view", "phone"))
        view.connect("changed", lambda c: C.save(apps_view=c.get_active_id(), apps_view_own=c.get_active_id()))
        self.row("All Apps style", "Both have Recent, the calendar and what's next on the side", view, "AllApps")
        self.row("Dock icon size", "Bigger or smaller icons in the Dock or taskbar.",
                 self.slider(28, 72, int(s.get("dock_size", 42)), lambda v: C.save(dock_size=v)), "zoom-in")
        self.row("Opacity", "How solid the Dock or taskbar looks. 50% lets the wallpaper show through.",
                 self.slider(20, 100, int(s.get("dock_opacity", 50)), lambda v: C.save(dock_opacity=int(v))), "Display")
        if s.get("dock_style", "dock") != "dock":
            return
        self.h2("Dock")
        t = C.theme()
        self.h2("Glass")
        self.choice_row("dock_glass", C.DOCK_GLASS, lambda v: t['glass'] if v is None else v)
        self.h2("Icon tiles")
        self.choice_row("dock_tile", C.DOCK_TILES, lambda v: ('#0B0B0B' if t['dark'] else '#FFFFFF') if v is None else t['accent'] if v == "accent" else v)
        self.row("Gold outline around icons", None, self.switch(s.get("dock_ring", True), lambda v: C.save(dock_ring=v)), "Add")
        self.h2("Symbol colour")
        row = Gtk.Box(spacing=10)
        cur = s.get("icon_color", "theme")
        for code, name in C.ICON_COLORS:
            b = Gtk.Button()
            b.get_style_context().add_class("v-flat")
            v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            v.get_style_context().add_class("st-swatch")
            if code == cur:
                v.get_style_context().add_class("on")
            v.pack_start(Gtk.Image.new_from_pixbuf(C.vicon_pixbuf("AllApps", 26, t["accent"] if code == "theme" else code)), False, False, 0)
            lab = Gtk.Label(label=name)
            lab.get_style_context().add_class("st-sub")
            v.pack_start(lab, False, False, 0)
            b.add(v)
            b.connect("clicked", lambda _b, c=code: (C.save(icon_color=c), self.refresh_icons("dock")))
            row.pack_start(b, False, False, 0)
        self.body.pack_start(row, False, False, 0)
        self.h2("Behaviour")
        self.row("Grow icons under the pointer", None, self.switch(s["dock_magnify"], lambda v: C.save(dock_magnify=v)), "zoom-fit-best")
        self.row("Hide the Dock automatically", "More room for apps on this small screen", self.switch(s["dock_autohide"], lambda v: C.save(dock_autohide=v)), "view-fullscreen")
        self.row("Add or remove apps", "Right-click an app in All Apps or the Dock", None, "list-add")

    def p_android(self):
        self.clear("Android apps")
        ready = bool(sh("sh", "-c", "ls /var/lib/waydroid/images/*.img 2>/dev/null"))
        if not ready:
            self.row("Android apps are off", "Turn them on once (needs internet, about 1 GB). Then double-click any APK to install it.",
                     self.button("Turn on", lambda: C.run("velthon-android")), "android")
            return
        self.row("Android apps are on", "Android apps appear in All Apps in the Android folder.", None, "android")
        self.row("Install an APK", "Or just double-click an .apk file", self.button("Choose APK…", self.pick_apk), "package-x-generic")
        self.row("Android settings", "Accounts, storage, app permissions", self.button("Open", lambda: C.run("waydroid", "app", "launch", "com.android.settings"), False), "preferences-system")
        self.row("Restart Android", None, self.button("Restart", lambda: C.run("velthon-android", "restart"), False), "view-refresh")

    def pick_apk(self):
        d = Gtk.FileChooserDialog(title="Choose an APK", transient_for=self, action=Gtk.FileChooserAction.OPEN)
        d.add_buttons("Cancel", Gtk.ResponseType.CANCEL, "Install", Gtk.ResponseType.OK)
        f = Gtk.FileFilter()
        f.set_name("Android apps")
        f.add_pattern("*.apk")
        d.add_filter(f)
        if d.run() == Gtk.ResponseType.OK:
            C.run("velthon-apk", d.get_filename())
        d.destroy()

    def p_keyboard(self):
        self.clear("Keyboard")
        env = os.path.join(C.HOME, ".config", "labwc", "environment")
        try:
            txt = open(env).read()
        except Exception:
            txt = ""
        ar = "ara" in txt
        self.row("English + العربية", "Switch languages with Alt+Shift", self.switch(ar, self.arabic), "preferences-desktop-locale")
        self.h2("Chromebook keys")
        for k, v in [("← → ⟳", "Back, Forward, Reload"), ("Full-screen key", "Full screen"), ("Overview key", "All open windows (Overview)"),
                     ("☀ keys", "Screen brightness"), ("🔇 🔉 🔊", "Sound"), ("Search key", "VELTHON key (Search: Search+Space)"),
                     ("Search + top row", "F1–F10"), ("Search + Backspace", "Delete"), ("Alt + Up / Down", "Page Up / Page Down")]:
            self.row(k, v)

    def arabic(self, on):
        env = os.path.join(C.HOME, ".config", "labwc", "environment")
        try:
            lines = [l for l in open(env).read().splitlines() if not l.startswith(("XKB_DEFAULT_LAYOUT", "XKB_DEFAULT_OPTIONS"))]
        except Exception:
            lines = []
        if on:
            lines += ["XKB_DEFAULT_LAYOUT=us,ara", "XKB_DEFAULT_OPTIONS=grp:alt_shift_toggle"]
        open(env, "w").write("\n".join(lines) + "\n")
        sh("labwc", "--reconfigure")

    def p_battery(self):
        self.clear("Battery & power")
        self.row("When I press the power key", "Holding the key down for a few seconds always forces the laptop off.",
                 self.combo("power_key", (("menu", "Show the power menu"), ("sleep", "Sleep"), ("off", "Shut down")), "menu"), "Power")
        self.row("Sleep when not in use", "The screen turns off after 10 minutes; the laptop sleeps after this.",
                 self.combo("sleep_idle", (("0", "Never"), ("15", "After 15 minutes"), ("30", "After 30 minutes"),
                                           ("60", "After 1 hour")), "30",
                            after=lambda: subprocess.Popen(["velthon-session", "idle"], start_new_session=True)), "Quiet")
        self.row("Power menu", "Sleep, restart, shut down later, or restart to the firmware setup. Also: power key, "
                 "Ctrl+Alt+Delete or Super+X.", self.button("Open", lambda: C.run("velthon-session", "power")), "Restart")
        base = "/sys/class/power_supply"
        bat = next((os.path.join(base, d) for d in os.listdir(base) if d.startswith("BAT")), None) if os.path.isdir(base) else None
        if not bat:
            self.row("No battery found", "Plugged in")
            return
        rd = lambda n: open(os.path.join(bat, n)).read().strip() if os.path.exists(os.path.join(bat, n)) else ""
        self.row(f"{rd('capacity')}%", rd("status"), None, "battery")
        try:
            full, design = int(rd("energy_full") or rd("charge_full")), int(rd("energy_full_design") or rd("charge_full_design"))
            self.row("Battery health", f"{round(full * 100 / design)}% of its original capacity", None, "battery-good")
        except Exception:
            pass
        self.row("Saving power", "VELTHON lowers the screen and pauses background work on battery automatically.", None, "battery-low")
        # only laptops whose firmware lets the system stop charging early show this (issue #25)
        if os.path.exists(os.path.join(bat, "charge_control_end_threshold")):
            cur = rd("charge_control_end_threshold") or "100"
            lim = Gtk.ComboBoxText()
            for v, name in (("100", "Full (100%)"), ("90", "90%"), ("85", "85%"), ("80", "80% (best for battery life)"), ("60", "60%")):
                lim.append(v, name)
            if not lim.set_active_id(cur):
                lim.append(cur, cur + "%"); lim.set_active_id(cur)

            def changed(c):
                v = c.get_active_id()
                if v and v != cur:
                    self.admin("charge-limit", "off" if v == "100" else v)
            lim.connect("changed", changed)
            self.row("Stop charging at", "Keeping the battery below full when you are mostly plugged in makes it last more years. "
                     "Stays after a restart.", lim, "battery-good")

    def draw_hero(self, w, cr):
        """The real VELTHON logo on a soft light band — never inverted, never boxed."""
        import math
        from gi.repository import GdkPixbuf
        a = w.get_allocation()
        W, H, r = a.width, a.height, 14
        cr.new_sub_path()
        cr.arc(W - r, r, r, -math.pi / 2, 0)
        cr.arc(W - r, H - r, r, 0, math.pi / 2)
        cr.arc(r, H - r, r, math.pi / 2, math.pi)
        cr.arc(r, r, r, math.pi, 3 * math.pi / 2)
        cr.close_path()
        import cairo
        g = cairo.LinearGradient(0, 0, W, H)
        g.add_color_stop_rgb(0, 0.988, 0.976, 0.949)
        g.add_color_stop_rgb(1, 0.949, 0.929, 0.886)
        cr.set_source(g)
        cr.fill()
        # the logo is drawn from its vector file with every screen pixel (2× on the Surface's screen), never enlarged
        k = max(C.ui_scale(), getattr(w.get_window(), "get_scale_factor", lambda: 1)() if w.get_window() else 1)
        if getattr(self, "_logo_k", 0) != k:
            self._logo = GdkPixbuf.Pixbuf.new_from_file_at_size(f"{C.SHARE}/brand/velthon-logo.svg", 118 * k, 118 * k)
            self._logo_k = k
        cr.save()
        cr.translate(28, (H - self._logo.get_height() / k) / 2)
        cr.scale(1 / k, 1 / k)
        Gdk.cairo_set_source_pixbuf(cr, self._logo, 0, 0)
        cr.get_source().set_filter(1)      # cairo FILTER_GOOD
        cr.paint()
        cr.restore()
        cr.select_font_face("Inter", 0, 0)        # no bold type anywhere
        cr.set_source_rgb(0.08, 0.08, 0.08)
        cr.set_font_size(22 * C.text_scale())
        cr.move_to(176, H / 2 - 6)
        cr.show_text("VELTHON OS")
        cr.select_font_face("Noto Sans", 0, 0)
        cr.set_source_rgb(0.42, 0.40, 0.36)
        # version and copyright on their own lines, each shrunk to fit if the window is narrow (never cut off)
        for i, line in enumerate((velthon_version().replace("VELTHON OS ", "Version "), "© 2026 VELTHON")):
            size = 13 * C.text_scale()
            cr.set_font_size(size)
            while cr.text_extents(line).x_advance > W - 176 - 20 and size > 8:
                size -= 0.5
                cr.set_font_size(size)
            cr.move_to(176, H / 2 + 18 + i * 20)
            cr.show_text(line)
        return False

    def p_about(self):
        self.clear("About")
        hero = Gtk.DrawingArea()
        hero.set_size_request(-1, 150)
        hero.connect("draw", self.draw_hero)
        self.body.pack_start(hero, False, False, 0)
        rd = lambda p: open(p).read().strip() if os.path.exists(p) else ""
        model = " ".join(x for x in (rd("/sys/class/dmi/id/sys_vendor"), rd("/sys/class/dmi/id/product_name")) if x)
        cpu = next((l.split(":", 1)[1].strip() for l in open("/proc/cpuinfo") if l.startswith("model name")), "")
        mem = int(open("/proc/meminfo").readline().split()[1]) // 1024
        st = os.statvfs("/")
        ver = ""
        for l in open("/etc/os-release"):
            if l.startswith("VERSION="):
                ver = l.split("=", 1)[1].strip().strip('"')
        self.row("VELTHON OS", f"Version {ver}", None, "start-here")
        self.row("This computer", model or "Unknown", self.button("Details", lambda: self.show_panel("thispc"), False), "computer")
        self.row("Processor", cpu, None, "cpu")
        self.row("Memory", f"{mem / 1024:.1f} GB", None, "media-flash")
        self.row("Storage", f"{st.f_bavail * st.f_frsize / 1e9:.1f} GB free of {st.f_blocks * st.f_frsize / 1e9:.1f} GB", None, "drive-harddisk")
        self.h2("Legal")
        self.row("© 2026 VELTHON. All rights reserved.", "The VELTHON name, the V mark, the VELTHON interface, icons, intro, "
                 "wallpapers and VELTHON apps are owned by VELTHON.  velthon.tech", None, "Vault")
        self.row("Open-source software", "VELTHON OS is built on Debian GNU/Linux and other open-source software. "
                 "Each part keeps its own licence (GPL, LGPL, MIT, MPL and others); VELTHON's rights apply only to VELTHON's own work.",
                 self.button("Licences", self.licences, False), "Document")
        self.row("Terms of use", "Read the VELTHON OS terms and notices", self.button("Open", lambda: C.run("xdg-open", "/usr/share/velthon/legal/NOTICE.txt"), False), "Document")

    def licences(self):
        win = Gtk.Window(title="Open-source licences")
        win.set_default_size(620, 560)
        win.set_transient_for(self)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box.set_border_width(16)
        box.get_style_context().add_class("st-main")
        win.add(box)
        lic = {}
        try:   # written when the image is built: package, version, licences
            for line in open("/usr/share/velthon/legal/licences.tsv"):
                p, v, l = (line.rstrip("\n").split("\t") + ["", ""])[:3]
                lic[p] = (v, l)
        except OSError:
            pass
        pk = sorted(d for d in os.listdir("/usr/share/doc") if os.path.exists(f"/usr/share/doc/{d}/copyright"))
        head = Gtk.Label(label=f"{len(pk)} packages from Debian and other open-source projects, each under its own licence. "
                               "Select one to read it.", xalign=0)
        head.set_line_wrap(True)
        head.get_style_context().add_class("st-sub")
        box.pack_start(head, False, False, 0)
        credits = Gtk.Label(xalign=0)
        credits.set_line_wrap(True)
        credits.set_text("Icons: VELTHON line icons are VELTHON's own. App icons come from the Papirus (GPL-3.0), "
                         "elementary (GPL-3.0), Numix Circle (GPL-3.0) and Adwaita (LGPL-3.0 / CC-BY-SA-3.0) icon themes, "
                         "each by its own authors. Fonts: Inter, Sofia Sans and Roboto Condensed (SIL Open Font License 1.1), Noto (OFL 1.1), "
                         "DejaVu, Font Awesome 4 (OFL 1.1). App logos belong to their owners.")
        credits.get_style_context().add_class("st-sub")
        box.pack_start(credits, False, False, 0)
        ent = Gtk.SearchEntry(placeholder_text="Search packages")
        box.pack_start(ent, False, False, 0)
        lb = Gtk.ListBox()
        for d in pk:
            r = Gtk.ListBoxRow()
            r.pkg = d
            v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            l = Gtk.Label(label=d, xalign=0)
            l.get_style_context().add_class("st-txt")
            v.pack_start(l, False, False, 0)
            if d in lic:
                sub = Gtk.Label(label=f"{lic[d][1]}  ·  {lic[d][0]}", xalign=0)
                sub.set_ellipsize(Pango.EllipsizeMode.END)
                sub.get_style_context().add_class("st-sub")
                v.pack_start(sub, False, False, 0)
            r.add(v)
            lb.add(r)
        lb.set_filter_func(lambda r: ent.get_text().lower() in (r.pkg + " " + lic.get(r.pkg, ("", ""))[1]).lower())
        ent.connect("search-changed", lambda *_: lb.invalidate_filter())
        lb.connect("row-activated", lambda _l, r: C.run("mousepad", f"/usr/share/doc/{r.pkg}/copyright"))
        sc = Gtk.ScrolledWindow()
        sc.add(lb)
        box.pack_start(sc, True, True, 0)
        win.show_all()
        return win


def main():
    preload = "--preload" in sys.argv          # started hidden at sign-in, so Settings opens at once when asked
    args = [a for a in sys.argv[1:] if a != "--preload"]
    start = args[0] if args else "setup"
    sock = C.single_instance("settings", "page:" + start)
    if not sock:                    # already running: it shows the page and comes to the front
        return
    if preload:
        start = "updates"
    w = Settings("about" if start in ("legal", "licences") else start, preload=preload)

    def on_msg(m):
        page = m[5:] if m.startswith("page:") else "setup"
        if getattr(w, "_quit_timer", None):
            GLib.source_remove(w._quit_timer)
            w._quit_timer = None
        try:
            w.show_panel("about" if page in ("legal", "licences") else page)
        except Exception:
            pass
        w.show()
        w.present()
    C.on_message(sock, on_msg)

    def hide(*_):                   # closing keeps it ready in memory, so it opens again at once
        w.hide()
        if not C.low_memory():      # kept ready; on a laptop short of memory it lets go after 10 minutes
            return True
        w._quit_timer = GLib.timeout_add_seconds(600, lambda: (Gtk.main_quit(), False)[1])
        return True
    w.connect("delete-event", hide)
    if start == "legal":       # About, scrolled to the copyright and licences
        GLib.timeout_add(600, lambda: [sw.get_vadjustment().set_value(sw.get_vadjustment().get_upper()) for sw in [w.body.get_parent().get_parent()] if isinstance(sw, Gtk.ScrolledWindow)] and False)
    if start == "licences":
        GLib.timeout_add(600, lambda: w.licences() and False)
    if os.environ.get("VELTHON_TEST_COMBO"):      # the laptop test: open the first drop-down list to photograph it
        def open_combo():
            def find(wd):
                if isinstance(wd, Gtk.ComboBox):
                    return wd
                for c in (wd.get_children() if isinstance(wd, Gtk.Container) else []):
                    f = find(c)
                    if f:
                        return f
            cb = find(w.body)
            if cb:
                cb.popup()
            return False
        GLib.timeout_add(1500, open_combo)
    Gtk.main()


if __name__ == "__main__":
    main()
