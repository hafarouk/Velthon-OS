"""VELTHON Home — the desktop itself: a living sky that follows your weather and the time of day,
a big clock, date and weather, a search pill and the setup checklist (no verse, nothing religious)."""
import os
import sys
import time

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk, GtkLayerShell  # noqa: E402
import cairo  # noqa: E402

sys.path.insert(0, "/usr/lib/velthon")
from velthon import common as C  # noqa: E402

GLib.set_prgname("velthon-home")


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
        overlay.add_overlay(col)
        self.add(overlay)
        self.show_all()
        self.tick()
        GLib.timeout_add_seconds(15, self.tick)
        self.cache = None
        GLib.timeout_add(250, self.animate)
        C.refresh_weather(self.got_weather)
        GLib.timeout_add_seconds(1800, lambda: (C.refresh_weather(self.got_weather), True)[1])
        mon = Gio.File.new_for_path(os.path.join(C.CONF_DIR, "settings.json")).monitor_file(Gio.FileMonitorFlags.NONE, None)
        mon.connect("changed", lambda *_: os.execv(sys.executable, [sys.executable] + sys.argv))
        self._mon = mon

    def got_weather(self, w):
        if w:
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
        self.greet.set_text(f"{part}{', ' + name if name and name.lower() not in ('velthon', 'user', 'live') else ''}")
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
