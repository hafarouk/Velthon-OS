"""VELTHON Home — the desktop itself: a living sky that follows your weather and the time of day,
a big clock, date and weather, a search pill and the setup checklist (no verse, nothing religious).

Clock styles (Settings › Appearance › Desktop): "velthon" — the phone's lock-screen look: a short status row
(date, Wi-Fi, battery), a very large clock over a thin line in the theme colour, a greeting with the weather and the
next calendar event; "classic" — the earlier clock at the top left; "off". No place names or other private details."""
import datetime
import glob
import json
import os
import sys
import time

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk, GtkLayerShell, Pango, PangoCairo  # noqa: E402
import cairo  # noqa: E402

sys.path.insert(0, "/usr/lib/velthon")
from velthon import common as C  # noqa: E402

GLib.set_prgname("velthon-home")


class BigClock(Gtk.DrawingArea):
    """The VELTHON clock, after the owner's phone lock screen: very large, heavy, narrow digits set tight, standing on a
    thick gold line that starts under the first digit and runs on to the right. The line only touches the base of the
    digits, so every digit stays easy to read. Font: Roboto Condensed Bold (SIL Open Font License; a static Bold instance of the variable font), narrowed a little."""
    NARROW = 0.90        # horizontal scale of the digits: as wide as the phone's, with the gaps closed up
    TRACK = -0.10        # digits almost touching, like H's lock screen
    COLON = -0.065       # the colon sits close to the digits on both sides

    def __init__(self, px, ink, accent, shadow):
        super().__init__()
        self.px, self.ink, self.accent, self.shadow = px, ink, accent, shadow
        self.text = ""
        self.line = max(6, round(px / 40))          # line thickness
        self.connect("draw", self.on_draw)

    def layout(self, cr=None):
        lay = PangoCairo.create_layout(cr) if cr else self.create_pango_layout("")
        fd = Pango.FontDescription()
        fd.set_family("Roboto Condensed")    # set directly: as a string Pango reads "Condensed" as a width, not the name
        fd.set_weight(Pango.Weight.BOLD)
        fd.set_absolute_size(self.px / 0.73 * Pango.SCALE)     # digit height = px
        lay.set_font_description(fd)
        attrs = Pango.AttrList()
        attrs.insert(Pango.attr_letter_spacing_new(int(self.TRACK * self.px / 0.73 * Pango.SCALE)))
        i = self.text.encode().find(b":")
        if i >= 0:
            a = Pango.attr_letter_spacing_new(int(self.COLON * self.px / 0.73 * Pango.SCALE))
            a.start_index, a.end_index = max(0, i - 1), i + 1
            attrs.insert(a)
        lay.set_attributes(attrs)
        lay.set_text(self.text, -1)
        return lay

    def set_text(self, text):
        if text == self.text:
            return
        self.text = text
        ink, _log = self.layout().get_pixel_extents()
        self.set_size_request(round(ink.width * self.NARROW) + 4, ink.height + self.line + 2)
        self.queue_draw()

    def on_draw(self, w, cr):
        a = w.get_allocation()
        lay = self.layout(cr)
        ink, _log = lay.get_pixel_extents()
        cr.save()
        cr.scale(self.NARROW, 1)
        x, y = -ink.x + 1, -ink.y      # in the narrowed space: the first digit starts at the left edge
        if self.shadow:
            cr.set_source_rgba(0, 0, 0, 0.25)
            cr.move_to(x + 1, y + 3)
            PangoCairo.show_layout(cr, lay)
        cr.set_source_rgb(*self.ink)
        cr.move_to(x, y)
        PangoCairo.show_layout(cr, lay)
        cr.restore()
        # the line: exactly under the time, from the first digit to the last (like the phone lock screen),
        # overlapping the digits' base by a sliver
        top, h = ink.height - 2, self.line
        right = min(a.width, round(ink.width * self.NARROW) + 2)
        r = h / 2
        cr.set_source_rgb(*self.accent)
        cr.new_sub_path()
        cr.arc(r, top + r, r, 1.5708, 4.7124)
        cr.arc(right - r, top + r, r, 4.7124, 1.5708)
        cr.close_path()
        cr.fill()
        return False


class Home(Gtk.Window):
    def __init__(self):
        super().__init__()
        GtkLayerShell.init_for_window(self)
        GtkLayerShell.set_namespace(self, "velthon-home")
        GtkLayerShell.set_layer(self, GtkLayerShell.Layer.BACKGROUND)
        for e in (GtkLayerShell.Edge.TOP, GtkLayerShell.Edge.BOTTOM, GtkLayerShell.Edge.LEFT, GtkLayerShell.Edge.RIGHT):
            GtkLayerShell.set_anchor(self, e, True)
        GtkLayerShell.set_exclusive_zone(self, -1)
        self.weather = C.weather_cached()
        self.sky_name = None
        self.sky = None
        self.drift = 0.0
        t = C.theme()
        self.light = C.settings().get("wallpaper", "dusk") in C.LIGHT_WALLPAPERS
        C.apply_css(f"""
        .h-clock {{ font-family: "Sofia Sans Extra Condensed", Inter; font-size: 128px; color: #FFFFFF; text-shadow: 0 2px 18px rgba(0,0,0,0.45); }}
        .h-date {{ color: {t['accent']}; font-size: 15px; letter-spacing: 1px; font-weight: 700; text-shadow: 0 1px 6px rgba(0,0,0,0.7); }}
        .h-wx {{ color: rgba(255,255,255,0.95); font-size: 15px; text-shadow: 0 1px 6px rgba(0,0,0,0.6); }}
        .h-pill {{ background: rgba(0,0,0,0.36); border: 1px solid rgba(255,255,255,0.14); border-radius: 22px; padding: 9px 16px; color: rgba(255,255,255,0.8); font-size: 13px; }}
        .h-setup {{ background: alpha({t['accent']}, 0.92); border-radius: 18px; padding: 8px 16px; color: {t['ink']}; font-size: 13px; font-weight: 600; }}
        .h-greet {{ color: rgba(255,255,255,0.92); font-size: 16px; text-shadow: 0 1px 6px rgba(0,0,0,0.6); }}
        """ + ("""
        .h-clock { color: #15130F; text-shadow: none; }
        .h-greet, .h-wx { color: rgba(21,19,15,0.85); text-shadow: none; }
        .h-date { color: %s; text-shadow: none; }
        .h-pill { background: rgba(255,255,255,0.55); border-color: rgba(0,0,0,0.08); color: rgba(21,19,15,0.7); }
        """ % ("#8A6A00" if t["accent"].upper() == "#F8C400" else t["accent"]) if self.light else ""))
        ink = "#15130F" if self.light else "#F3F4F6"
        accent = ("#8A6A00" if t["accent"].upper() == "#F8C400" else t["accent"]) if self.light else \
            ("#E8B33A" if t["accent"].upper() == "#F8C400" else t["accent"])     # the phone's warm gold
        info = "#1F6FD1" if self.light else "#9CCBF5"                            # Wi-Fi and battery, light blue
        muted = "rgba(21,19,15,0.62)" if self.light else "rgba(243,244,246,0.66)"
        shade = "none" if self.light else "0 2px 14px rgba(0,0,0,0.45)"
        self.vc_colors = (C.rgb01(ink), C.rgb01(accent), not self.light)
        C.apply_css(f"""
        .vc-status {{ color: {ink}; font-size: 16px; text-shadow: {shade}; }}
        .vc-info {{ color: {info}; }}
        .vc-icon {{ font-family: FontAwesome, "Font Awesome 6 Free", "Font Awesome"; font-size: 15px; }}
        .vc-sep {{ color: {accent}; font-size: 18px; font-weight: 300; margin: 0 12px; }}
        .vc-greet {{ color: {muted}; font-size: 15px; text-shadow: {shade}; }}
        .vc-when {{ color: {accent}; font-size: 16px; font-weight: 600; }}
        .vc-what {{ color: {ink}; font-size: 16px; text-shadow: {shade}; }}
        .vc-bar {{ color: {muted}; margin: 0 12px; font-size: 18px; font-weight: 300; }}
        """)
        area = Gtk.DrawingArea()
        area.connect("draw", self.paint)
        self.area = area
        overlay = Gtk.Overlay()
        overlay.add(area)
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        col.set_halign(Gtk.Align.START)
        col.set_valign(Gtk.Align.START)
        col.set_margin_start(56)
        col.set_margin_top(54)
        self.greet = Gtk.Label(xalign=0)
        self.greet.get_style_context().add_class("h-greet")
        self.clock = Gtk.Label(xalign=0)
        self.clock.get_style_context().add_class("h-clock")
        self.date = Gtk.Label(xalign=0)
        self.date.get_style_context().add_class("h-date")
        self.wx = Gtk.Label(xalign=0)
        self.wx.get_style_context().add_class("h-wx")
        for w in (self.greet, self.clock, self.date, self.wx):
            col.pack_start(w, False, False, 0)
        pill = Gtk.Button()
        pill.get_style_context().add_class("v-flat")
        pl = Gtk.Label(label="⌕   Search apps, files, the web, or type a sum", xalign=0)
        pl.get_style_context().add_class("h-pill")
        pill.add(pl)
        pill.set_margin_top(18)
        pill.set_size_request(440, -1)
        pill.connect("clicked", lambda *_: C.run("velthon-search"))
        col.pack_start(pill, False, False, 0)
        self.setup = Gtk.Button()
        self.setup.get_style_context().add_class("v-flat")
        self.setup_label = Gtk.Label(xalign=0)
        self.setup_label.get_style_context().add_class("h-setup")
        self.setup.add(self.setup_label)
        self.setup.set_margin_top(10)
        self.setup.connect("clicked", self.on_setup)
        col.pack_start(self.setup, False, False, 0)
        self.style_name = C.settings().get("desktop_clock", "velthon")
        self.vc = self.build_velthon_clock()
        overlay.add_overlay(col)
        overlay.add_overlay(self.vc)
        self.add(overlay)
        self.show_all()
        self.apply_clock_style(pill)
        self.tick()
        GLib.timeout_add_seconds(15, self.tick)
        self.cache = None
        if not C.reduced_effects():          # light mode: the sky stays still (no redraws while idle)
            GLib.timeout_add(250, self.animate)
        C.refresh_weather(self.got_weather)
        GLib.timeout_add_seconds(1800, lambda: (C.refresh_weather(self.got_weather), True)[1])
        mon = Gio.File.new_for_path(os.path.join(C.CONF_DIR, "settings.json")).monitor_file(Gio.FileMonitorFlags.NONE, None)
        mon.connect("changed", lambda *_: os.execv(sys.executable, [sys.executable] + sys.argv))
        self._mon = mon

    # ------------------------------------------------------------------ VELTHON clock
    def clock_px(self):
        """Clock size from the screen height (laptop-sized), times Settings › Text size."""
        try:
            mon = Gdk.Display.get_default().get_monitor(0)
            h = mon.get_geometry().height
        except Exception:
            h = 768
        return int(max(150, min(420, h * 0.33)) * C.text_scale())     # digit height: a third of the screen

    def build_velthon_clock(self):
        try:
            hgt = Gdk.Display.get_default().get_monitor(0).get_geometry().height
        except Exception:
            hgt = 768
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        # the phone lock screen, centred: status row, the big clock on its line, then the next event and greeting
        box.set_halign(Gtk.Align.CENTER)
        box.set_valign(Gtk.Align.START)
        box.set_margin_top(int(hgt * 0.09))
        status = Gtk.Box(spacing=0)
        status.set_halign(Gtk.Align.CENTER)
        status.set_margin_bottom(int(hgt * 0.05))
        self.vc_date = Gtk.Label()
        self.vc_net_icon, self.vc_net = Gtk.Label(), Gtk.Label()
        self.vc_bat, self.vc_bat_icon = Gtk.Label(), Gtk.Label()
        self.vc_sep2 = Gtk.Label(label="|")
        for w, cls in ((self.vc_date, "vc-status"), (Gtk.Label(label="|"), "vc-sep"), (self.vc_net_icon, "vc-icon"),
                       (self.vc_net, "vc-status"), (self.vc_sep2, "vc-sep"), (self.vc_bat, "vc-status"), (self.vc_bat_icon, "vc-icon")):
            w.get_style_context().add_class(cls)
            if w in (self.vc_net_icon, self.vc_net, self.vc_bat, self.vc_bat_icon):
                w.get_style_context().add_class("vc-status")
                w.get_style_context().add_class("vc-info")
            if w is self.vc_net_icon:
                w.set_margin_end(8)
            if w is self.vc_bat_icon:
                w.set_margin_start(8)
            status.pack_start(w, False, False, 0)
        self.vc_bat_parts = (self.vc_sep2, self.vc_bat, self.vc_bat_icon)
        box.pack_start(status, False, False, 0)
        self.vc_clock = BigClock(self.clock_px(), *self.vc_colors)
        self.vc_clock.set_halign(Gtk.Align.CENTER)
        box.pack_start(self.vc_clock, False, False, 0)
        ev = Gtk.Box()
        ev.set_halign(Gtk.Align.CENTER)
        ev.set_margin_top(26)
        self.vc_when, self.vc_what = Gtk.Label(), Gtk.Label()
        self.vc_what.set_ellipsize(3)  # Pango.EllipsizeMode.END
        self.vc_what.set_max_width_chars(48)
        bar = Gtk.Label(label="|")
        for w, cls in ((self.vc_when, "vc-when"), (bar, "vc-bar"), (self.vc_what, "vc-what")):
            w.get_style_context().add_class(cls)
            ev.pack_start(w, False, False, 0)
        self.vc_event = ev
        box.pack_start(ev, False, False, 0)
        self.vc_greet = Gtk.Label(xalign=0.5)
        self.vc_greet.set_halign(Gtk.Align.CENTER)
        self.vc_greet.get_style_context().add_class("vc-greet")
        self.vc_greet.set_margin_top(10)
        box.pack_start(self.vc_greet, False, False, 0)
        self.vc_holder = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)  # the search pill and setup button move here
        self.vc_holder.set_halign(Gtk.Align.CENTER)
        self.vc_holder.set_margin_top(28)
        box.pack_start(self.vc_holder, False, False, 0)
        return box

    def apply_clock_style(self, pill):
        st = self.style_name
        details = C.settings().get("desktop_details", True)
        if st == "velthon":
            # one centred layout: the classic column keeps nothing but moves its search and setup buttons here
            for w in (self.greet, self.clock, self.date, self.wx):
                w.hide()
            for w in (pill, self.setup):
                w.get_parent().remove(w)
                self.vc_holder.pack_start(w, False, False, 0)
            pill.set_margin_top(0)
            for w in (pill, self.setup):
                w.set_halign(Gtk.Align.CENTER)
            self.vc_holder.show_all()
            for w in (self.vc_greet, self.vc_event):
                w.set_no_show_all(not details)
                w.set_visible(details)
        else:
            self.vc.hide()
            self.vc.set_no_show_all(True)
            if st == "off":
                for w in (self.clock, self.date):
                    w.hide()
        self.tick()

    @staticmethod
    def network():
        """("Wi-Fi" | "Ethernet" | "Offline", icon) — never the network's name."""
        up = []
        for d in glob.glob("/sys/class/net/*"):
            n = os.path.basename(d)
            if n == "lo" or n.startswith(("docker", "veth", "waydroid", "virbr", "br-")):
                continue
            try:
                if open(os.path.join(d, "operstate")).read().strip() == "up":
                    up.append(os.path.isdir(os.path.join(d, "wireless")))
            except OSError:
                pass
        if True in up:
            return "Wi-Fi", "\uf1eb"
        if up:
            return "Ethernet", "\uf0e8"
        return "Offline", "\uf05e"

    @staticmethod
    def battery():
        """(percent, charging) of the first battery, or None on a PC without one."""
        for d in sorted(glob.glob("/sys/class/power_supply/BAT*")):
            try:
                pct = int(open(os.path.join(d, "capacity")).read().strip())
                charging = open(os.path.join(d, "status")).read().strip() in ("Charging", "Full")
                return pct, charging
            except (OSError, ValueError):
                continue
        return None

    @staticmethod
    def next_event():
        """(when, what) of the next VELTHON Calendar event in the coming two weeks, or None."""
        try:
            evs = json.load(open(os.path.expanduser("~/.local/share/velthon/events.json")))
        except Exception:
            return None
        now = datetime.datetime.now()
        today = now.date()
        for i in range(15):
            d = today + datetime.timedelta(days=i)
            items = sorted(evs.get(d.isoformat(), []), key=lambda e: e[0] or "")
            for t, what in items:
                if i == 0 and t and t < now.strftime("%H:%M"):
                    continue
                day = "Today" if i == 0 else "Tomorrow" if i == 1 else d.strftime("%a, %b %-d")
                return (f"{day} {t}".strip(), what)
        return None

    def tick_velthon(self, name, part):
        w = self.weather
        wx = f"{w['temp']}°  {C.weather_label(w['code'])}" if w else ""
        self.vc_date.set_text(time.strftime("%a, %b %-d") + (f"  ·  {wx}" if wx else ""))
        net, icon = self.network()
        self.vc_net.set_text(net)
        self.vc_net_icon.set_text(icon)
        b = self.battery()
        for x in self.vc_bat_parts:
            x.set_visible(b is not None)
        if b:
            pct, charging = b
            self.vc_bat.set_text(f"{pct}%")
            self.vc_bat_icon.set_text("\uf1e6" if charging else ("\uf240" if pct > 85 else "\uf241" if pct > 60 else
                                                                 "\uf242" if pct > 35 else "\uf243" if pct > 12 else "\uf244"))
        self.vc_clock.set_text(time.strftime("%H:%M" if C.settings().get("clock24") else "%-I:%M"))
        self.vc_greet.set_text(f"{part}{', ' + name if name else ''}")
        if C.settings().get("desktop_details", True):
            ev = self.next_event()
            self.vc_event.set_visible(ev is not None)
            if ev:
                self.vc_when.set_text(ev[0])
                self.vc_what.set_text(ev[1])

    def got_weather(self, w):
        if w or not C.settings().get("weather", True):
            self.weather = w
        self.tick()
        return False

    def tick(self):
        now = time.localtime()
        h = now.tm_hour
        name = os.environ.get("USER", "")
        try:
            import pwd
            full = pwd.getpwuid(os.getuid()).pw_gecos.split(",")[0]
            name = full.split()[0] if full else name
        except Exception:
            pass
        part = "Good morning" if 5 <= h < 12 else "Good afternoon" if h < 17 else "Good evening" if h < 22 else "Good night"
        name = name if name and name.lower() not in ('velthon', 'user', 'live') else ""
        self.greet.set_text(f"{part}{', ' + name if name else ''}")
        if getattr(self, "style_name", "") == "velthon":
            self.tick_velthon(name, part)
        self.clock.set_text(time.strftime("%H:%M" if C.settings().get("clock24") else "%-I:%M"))
        self.date.set_text(time.strftime("%A · %B %-d").upper())
        w = self.weather
        self.wx.set_text(f"{w['temp']}°  {C.weather_label(w['code'])}" + (f"  ·  {w['city']}" if w.get("city") else "") if w else "")
        steps = C.setup_steps()
        left = [s for s in steps if not s[1]]
        self.setup.set_visible(bool(left))
        if left:
            self.setup_label.set_text(f"Finish setting up VELTHON · {len(left)} left  ›")
            self.next_step = left[0][2]
        wp = C.settings().get("wallpaper", "dusk")
        if wp.startswith("#"):
            sky, path = wp, None
        elif wp != "sky" and os.path.exists(C.wallpaper_file(wp)):
            sky, path = wp, C.wallpaper_file(wp)
        else:
            sky = C.sky_name(w)
            path = f"{C.SHARE}/sky/{sky}.jpg"
        if sky != self.sky_name:
            self.sky_name = sky
            try:
                self.sky = GdkPixbuf.Pixbuf.new_from_file(path) if path else None
                self.cache = None
            except Exception:
                self.sky = None
            self.area.queue_draw()
        return True

    def on_setup(self, *_):
        C.run("velthon-settings", "setup")

    def animate(self):
        # a very slow drift so the sky feels alive (cheap: redraw a few times a second)
        self.drift = (self.drift + 0.004) % 2.0
        if C.settings().get("wallpaper", "dusk") == "sky":
            self.area.queue_draw()
        return True

    def paint(self, w, cr):
        a = w.get_allocation()
        wp = self.sky_name or ""
        if wp.startswith("#"):
            cr.set_source_rgb(*[int(wp[i:i + 2], 16) / 255 for i in (1, 3, 5)])
        else:
            cr.set_source_rgb(0.04, 0.04, 0.05)
        cr.paint()
        moving = not (wp.startswith("#") or os.path.exists(C.wallpaper_file(wp)))   # only the living sky drifts
        if self.sky is not None:
            # scale the sky once per size, then only slide it (cheap on a small laptop)
            key = (self.sky_name, a.width, a.height)
            if self.cache is None or self.cache[0] != key:
                sw, sh = self.sky.get_width(), self.sky.get_height()
                scale = max(a.width / sw, a.height / sh) * (1.06 if moving else 1.0)
                pb = self.sky.scale_simple(int(sw * scale), int(sh * scale), GdkPixbuf.InterpType.BILINEAR)
                surf = cairo.ImageSurface(cairo.FORMAT_RGB24, pb.get_width(), pb.get_height())
                c2 = cairo.Context(surf)
                Gdk.cairo_set_source_pixbuf(c2, pb, 0, 0)
                c2.paint()
                self.cache = (key, surf)
            surf = self.cache[1]
            d = (self.drift if self.drift < 1 else 2 - self.drift) if moving else 0.5
            ox = (a.width - surf.get_width()) / 2 + (d - 0.5) * 22
            oy = (a.height - surf.get_height()) / 2 + (d - 0.5) * 8
            cr.set_source_surface(surf, round(ox), round(oy))
            cr.paint()
        g = cairo.LinearGradient(0, 0, 0, a.height)
        k = 0.25 if self.light else 1.0
        g.add_color_stop_rgba(0, 0, 0, 0, 0.40 * k)
        g.add_color_stop_rgba(0.45, 0, 0, 0, 0.0)
        g.add_color_stop_rgba(1, 0, 0, 0, 0.55 * k)
        cr.set_source(g)
        cr.paint()
        return False


def main():
    sock = C.single_instance("home")
    if sock is None:
        return
    Home()
    Gtk.main()


if __name__ == "__main__":
    main()
