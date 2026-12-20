"""VELTHON Home — the desktop itself: a living sky that follows your weather and the time of day,
a big clock, date and weather, a search pill and the setup checklist (no verse, nothing religious).

Clock styles (Settings › Appearance › Desktop): "velthon" — the phone's lock-screen look: a short status row
(date, Wi-Fi, battery), a very large clock over a thin line in the theme colour, a greeting with the weather and the
next calendar event; "classic" — the earlier clock at the top left; "off". No place names or other private details."""
import datetime
import glob
import json
import os
import subprocess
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
from velthon import clockface  # noqa: E402
from velthon import weatherfx  # noqa: E402
from velthon import desktop_items  # noqa: E402
from velthon import today  # noqa: E402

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
        .h-date {{ color: {t['accent']}; font-size: 15px; letter-spacing: 1px; font-weight: 400; text-shadow: 0 1px 6px rgba(0,0,0,0.7); }}
        .h-wx {{ color: rgba(255,255,255,0.95); font-size: 15px; text-shadow: 0 1px 6px rgba(0,0,0,0.6); }}
        .h-pill {{ background: rgba(0,0,0,0.36); border: 1px solid rgba(255,255,255,0.14); border-radius: 22px; padding: 9px 16px; color: rgba(255,255,255,0.8); font-size: 13px; }}
        .h-setup {{ background: alpha({t['accent']}, 0.92); border-radius: 18px; padding: 8px 16px; color: {t['ink']}; font-size: 13px; font-weight: 400; }}
        .h-greet {{ color: rgba(255,255,255,0.92); font-size: 16px; text-shadow: 0 1px 6px rgba(0,0,0,0.6); }}
        """ + ("""
        .h-clock { color: #15130F; text-shadow: none; }
        .h-greet, .h-wx { color: rgba(21,19,15,0.85); text-shadow: none; }
        .h-date { color: %s; text-shadow: none; }
        .h-pill { background: rgba(255,255,255,0.55); border-color: rgba(0,0,0,0.08); color: rgba(21,19,15,0.7); }
        """ % ("#8A6A00" if t["accent"].upper() == "#F8C400" else t["accent"]) if self.light else ""))
        ink = "#15130F" if self.light else "#F3F4F6"
        accent = ("#8A6A00" if t["accent"].upper() == "#F8C400" else t["accent"]) if self.light else \
            ("#F2B640" if t["accent"].upper() == "#F8C400" else t["accent"])     # the launcher's gold line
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
        .vc-hi {{ color: {ink}; font-size: 20px; font-weight: 400; text-shadow: {shade}; }}
        .vc-when {{ color: {accent}; font-size: 16px; font-weight: 400; }}
        .vc-ampm {{ color: {accent}; font-size: 30px; font-weight: 300; text-shadow: {shade}; }}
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
        # folders and files on the desktop (right side); right-click the desktop for New folder
        try:
            sh = Gdk.Display.get_default().get_monitor(0).get_geometry().height
        except Exception:
            sh = 768
        self.items = desktop_items.DesktopItems(sh)
        overlay.add_overlay(self.items)
        # the Today page: weather, up next, an important note, indicators and Ask AI (Settings › Appearance)
        self.today = None
        if C.settings().get("desktop_today", True) and self.style_name == "velthon":
            try:
                self.today = today.Today(sh)
            except Exception:             # the Today page must never take the desktop down with it
                import traceback
                sys.stderr.write("velthon-home: Today page failed:\n" + traceback.format_exc())
                self.today = None
        if self.today is not None:
            overlay.add_overlay(self.today)
            self.items.set_margin_end(today.WIDTH + 36 + 24)      # desktop folders sit just left of the cards
            self.today.connect("size-allocate", lambda w, r: GLib.idle_add(self.items.set_margin_end, r.width + 36 + 24 + getattr(self, "panel_w", 0)))
            self.vc_event.set_no_show_all(True)
            self.vc_event.hide()
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        self.connect("button-press-event", self.on_desktop_click)
        C.touch_right_click(self)
        self.drag_dest_set(Gtk.DestDefaults.ALL, [Gtk.TargetEntry.new("text/uri-list", 0, 0)], Gdk.DragAction.MOVE | Gdk.DragAction.COPY)
        self.connect("drag-data-received", lambda w, ctx, x, y, data, info, t: self.items.receive(data.get_uris() or []))
        self.add(overlay)
        self.show_all()
        self.apply_clock_style(pill)
        self.items.on_refresh = self.refresh_all          # right-click the desktop › Refresh
        GLib.timeout_add_seconds(300, lambda: (self.refresh_all(quiet=True), True)[1])   # and quietly every 5 minutes
        self.panel_w = 0
        self.today_end = self.today.get_margin_end() if self.today is not None else 0
        self.watch_panel()
        light = C.hardware().get("tier") == "light"
        GLib.timeout_add(1500 if light else 700, self.watch_panel)
        GLib.timeout_add(3000 if light else 1000, self.fit_desktop)
        self.tick()
        GLib.timeout_add_seconds(15, self.tick)
        self.cache = None
        # only the living sky drifts; any other wallpaper, or light mode, never redraws while idle
        # (this used to read the settings file four times a second on every PC)
        if not C.reduced_effects() and C.settings().get("wallpaper", "dusk") == "sky":
            GLib.timeout_add(250, self.animate)
        # an update installed but not running yet: one notice with a Restart now button (also in Settings › Software updates)
        pend = C.restart_pending()
        if pend:
            subprocess.Popen(["sh", "-c", f'sleep 8; a=$(notify-send -a "VELTHON Update" -i system-reboot -t 0 -A restart="Restart now" '
                              f'-A later="Later" "VELTHON {pend} is installed" "Restart to finish. Save your open work first."); '
                              '[ "$a" = restart ] && velthon-session do-power reboot'], start_new_session=True)
        # a hardware setup that needs one restart (Chromebook sound driver): say so once per start
        try:
            import json as _json
            hwj = _json.load(open("/var/lib/velthon/hardware.json"))
            flag = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "velthon-restart-noted")
            if hwj.get("restart_for") == "sound" and not os.path.exists(flag):
                open(flag, "w").close()
                C.run("notify-send", "-a", "VELTHON", "Restart to finish setting up sound",
                      "VELTHON set up this laptop's sound chip. It works after one restart.")
        except Exception:
            pass
        # Chrome installed while you work: it becomes the default browser right away (Settings › Default apps keeps
        # any other choice you made)
        try:
            Gio.AppInfoMonitor.get().connect("changed", lambda *_: GLib.timeout_add_seconds(3, lambda: (C.chrome_default(), False)[1]))
        except Exception:
            pass
        # live weather on the desktop (rain, snow, storm, wind, fog, hot sun): only runs while there is weather to show
        self.fx = weatherfx.Fx() if weatherfx.enabled() else None
        self._fx_timer = None
        # "Brief" (the default): the weather plays for a few seconds when the laptop starts, when you sign in and
        # when you unlock, then the desktop goes still so it never distracts. "Always" keeps it moving.
        self.fx_until = time.time() + weatherfx.BRIEF_SECONDS
        if self.fx:
            self.fx.set_weather(C.weather_cached())
            self.fx_schedule()
            try:
                rt = Gio.File.new_for_path(os.environ.get("XDG_RUNTIME_DIR", "/tmp"))
                self._lockmon = rt.monitor_directory(Gio.FileMonitorFlags.NONE, None)
                self._lockmon.connect("changed", self.on_runtime_change)
            except Exception:
                pass
        C.refresh_weather(self.got_weather)
        GLib.timeout_add_seconds(300, lambda: (C.refresh_weather(self.got_weather), True)[1])     # fresh every 5 minutes
        GLib.timeout_add_seconds(weatherfx.REPEAT_SECONDS, self.fx_again)
        GLib.timeout_add_seconds(60, self.memory_watch)      # one small file read a minute: no cost
        mon = Gio.File.new_for_path(os.path.join(C.CONF_DIR, "settings.json")).monitor_file(Gio.FileMonitorFlags.NONE, None)
        self._restart_at = None
        self._settings_text = self._read_settings()

        def changed(*_):
            # restart once, a moment after the last change, and only if something really changed
            # (dragging a slider in Settings used to restart the whole desktop dozens of times)
            if self._restart_at:
                GLib.source_remove(self._restart_at)
            self._restart_at = GLib.timeout_add(900, self._maybe_restart)
        mon.connect("changed", changed)
        self._mon = mon

    def _read_settings(self):
        try:
            return open(os.path.join(C.CONF_DIR, "settings.json")).read()
        except OSError:
            return ""

    def _maybe_restart(self):
        self._restart_at = None
        if self._read_settings() != self._settings_text:
            os.execv(sys.executable, [sys.executable] + sys.argv)
        return False

    # ------------------------------------------------------------------ VELTHON clock
    def clock_px(self):
        """Clock size from the screen height (laptop-sized), times Settings › Text size."""
        try:
            mon = Gdk.Display.get_default().get_monitor(0)
            h = mon.get_geometry().height
        except Exception:
            h = 768
        return int(max(110, min(260, h * 0.20)) * C.text_scale())     # digit height: a fifth of the screen (smaller, as asked)

    def build_velthon_clock(self):
        try:
            hgt = Gdk.Display.get_default().get_monitor(0).get_geometry().height
        except Exception:
            hgt = 768
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.vc_box = box
        box.set_halign(Gtk.Align.FILL)
        box.set_valign(Gtk.Align.START)
        box.set_margin_top(int(hgt * 0.13))
        box.set_margin_start(80)
        box.set_margin_end(80)
        # the launcher's home clock (frosted digits that fade out) by default; the lock screen's clock with the gold
        # line as an option (Settings › Appearance › Desktop clock look)
        self.vc_clock = clockface.Clock(self.clock_px(), *self.vc_colors, look=C.settings().get("desktop_clock_look", "glass"))
        self.vc_clock.set_halign(Gtk.Align.START)
        # AM / PM beside the digits when the clock is 12-hour (Settings › Date & time)
        crow = Gtk.Box(spacing=14)
        crow.set_halign(Gtk.Align.START)
        crow.pack_start(self.vc_clock, False, False, 0)
        self.vc_ampm = Gtk.Label()
        self.vc_ampm.get_style_context().add_class("vc-ampm")
        self.vc_ampm.set_no_show_all(True)
        self.vc_ampm.set_valign(Gtk.Align.START)
        self.vc_ampm.set_margin_top(int(self.clock_px() * 0.16))
        crow.pack_start(self.vc_ampm, False, False, 0)
        box.pack_start(crow, False, False, 0)
        # under the line, from the left: status row, next event, greeting (small text)
        status = Gtk.Box(spacing=0)
        status.set_halign(Gtk.Align.START)
        status.set_margin_top(22)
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
        # the gold line is exactly as wide as the date, weather, Wi-Fi and battery line under it
        status.connect("size-allocate", lambda w, r: GLib.idle_add(self.vc_clock.set_line_width, r.width))
        ev = Gtk.Box()
        ev.set_halign(Gtk.Align.START)
        ev.set_margin_top(10)
        self.vc_when, self.vc_what = Gtk.Label(), Gtk.Label()
        self.vc_what.set_ellipsize(3)  # Pango.EllipsizeMode.END
        self.vc_what.set_max_width_chars(48)
        bar = Gtk.Label(label="|")
        for w, cls in ((self.vc_when, "vc-when"), (bar, "vc-bar"), (self.vc_what, "vc-what")):
            w.get_style_context().add_class(cls)
            ev.pack_start(w, False, False, 0)
        self.vc_event = ev
        box.pack_start(ev, False, False, 0)
        self.vc_greet = Gtk.Label(xalign=0)
        self.vc_greet.set_halign(Gtk.Align.START)
        self.vc_greet.get_style_context().add_class("vc-greet")
        box.pack_start(self.vc_greet, False, False, 0)
        box.reorder_child(self.vc_greet, 0)          # "Hi, Hany · Good afternoon" above the clock
        self.vc_greet.set_margin_bottom(6)
        self.vc_greet.get_style_context().add_class("vc-hi")
        self.vc_holder = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)  # the search pill and setup button move here
        self.vc_holder.set_halign(Gtk.Align.START)
        self.vc_holder.set_margin_top(28)
        box.pack_start(self.vc_holder, False, False, 0)
        if C.settings().get("desktop_today", True):
            self.quick = today.Quick()
            box.pack_start(self.quick, False, False, 0)     # Recent, VIP, Quick settings, Personal and Work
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
                w.set_halign(Gtk.Align.START)
            self.vc_holder.show_all()
            for w in (self.vc_greet, self.vc_event):
                on = details and not (w is self.vc_event and getattr(self, "today", None))
                w.set_no_show_all(not on)
                w.set_visible(on)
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
            for t, what, *_ in items:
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
        h24 = C.settings().get("clock24")
        self.vc_clock.set_text(time.strftime("%H:%M" if h24 else "%-I:%M"), "" if h24 else time.strftime("%p").upper())
        self.vc_ampm.hide()                       # drawn by the clock itself, right beside the digits
        self.vc_greet.set_text(f"Hi, {name}  \u00b7  {part}" if name else part)
        if C.settings().get("desktop_details", True) and not getattr(self, "today", None):   # the Today page lists them
            ev = self.next_event()
            self.vc_event.set_visible(ev is not None)
            if ev:
                self.vc_when.set_text(ev[0])
                self.vc_what.set_text(ev[1])

    def memory_watch(self):
        """Memory low (under 8% free for two checks in a row): say which app uses the most, with Close."""
        try:
            m = {}
            for line in open("/proc/meminfo"):
                k, v = line.split(":", 1)
                m[k] = int(v.split()[0])
            low = m["MemAvailable"] < m["MemTotal"] * 0.08
        except Exception:
            return True
        self._mem_low = (getattr(self, "_mem_low", 0) + 1) if low else 0
        now = GLib.get_monotonic_time()
        if self._mem_low >= 2 and now - getattr(self, "_mem_told", -10**12) > 15 * 60 * 10**6:
            self._mem_told = now
            try:
                out = subprocess.run(["ps", "-u", str(os.getuid()), "-o", "rss=,comm=", "--sort=-rss"],
                                     capture_output=True, text=True, timeout=3).stdout.split("\n")[0].split(None, 1)
                mb, name = int(out[0]) // 1024, out[1].strip()
            except Exception:
                return True
            if name in ("python3", "labwc", "Xwayland", "pipewire", "wireplumber", "swaync", "waybar"):
                return True                      # VELTHON itself: never offered for closing
            subprocess.Popen(["sh", "-c", 'a=$(notify-send -a VELTHON -i dialog-warning -A close="Close $0" -A keep="Keep it" '
                              '"Memory is almost full" "$0 is using $1 MB. Closing it makes the laptop fast again."); '
                              '[ "$a" = close ] && pkill -x "$0"', name, str(mb)], start_new_session=True)
        return True

    def fx_schedule(self):
        """Start or stop the weather animation to match the weather; slow kinds (fog, sun) move at fewer frames."""
        want = self.fx_showing()
        if self._fx_timer:
            GLib.source_remove(self._fx_timer)
            self._fx_timer = None
        if want:
            f = weatherfx.fps()
            if self.fx.kind in ("fog", "hot"):
                f = min(f, 8)
            self._fx_timer = GLib.timeout_add(int(1000 / f), self.fx_tick)
        self.area.queue_draw()

    def on_runtime_change(self, _m, f, _o, ev):
        if f.get_basename() == "velthon-locked" and ev == Gio.FileMonitorEvent.DELETED:
            self.fx_schedule()          # unlocked: carry on with the same rhythm (a few seconds every 30 minutes)
            self.refresh_all()          # and bring the weather and events up to date (the laptop may have slept)

    def fx_showing(self):
        return self.fx is not None and self.fx.moving() and (weatherfx.always() or time.time() < self.fx_until)

    def fx_tick(self):
        if not self.get_mapped():
            return True
        if not self.fx_showing():
            self._fx_timer = None
            self.area.queue_draw()          # one last frame without the weather, then nothing moves
            return False
        self.fx.step()
        self.area.queue_draw()
        return True

    def refresh_all(self, quiet=False):
        """Everything on the desktop again: weather, events, cards, desktop files, the clock line."""
        if not quiet:
            C.refresh_weather(self.got_weather)     # (the 5-minute timer fetches the weather on its own)
        today = getattr(self, "today", None)
        if today is not None:
            for w in [today] + list(getattr(today, "extra", [])):
                try:
                    w.refresh(None) if w is today else w.refresh()
                except Exception:
                    pass
        if getattr(self, "quick", None) is not None:
            self.quick.refresh()
        try:
            self.items.refresh()
        except Exception:
            pass
        self.tick()
        return False

    def fx_again(self):
        """Every 30 minutes: the weather plays again for a few seconds, if it is still raining, snowing…"""
        if self.fx is not None and self.fx.moving():
            self.fx_until = time.time() + weatherfx.BRIEF_SECONDS
            self.fx_schedule()
        return True

    def got_weather(self, w):
        if self.fx and w:
            before = self.fx.kind
            self.fx.set_weather(w)
            if self.fx.kind != before and self.fx.kind:      # the weather changed: show the new one now
                self.fx_until = time.time() + weatherfx.BRIEF_SECONDS
            self.fx_schedule()
        if w or not C.settings().get("weather", True):
            self.weather = w
        if getattr(self, "today", None):
            self.today.refresh(w)
        self.tick()
        return False

    def fit_desktop(self):
        """Keep the clock and the desktop folders apart: when folders (or My Desktop AI) take the room, the clock
        gets smaller (down to 60%), and it grows back when the room returns. Checked once a second; nothing moves
        unless it would overlap."""
        try:
            clock, items = self.vc_clock, self.items
            if not clock.get_mapped() or not items.get_mapped() or not items.flow.get_children():
                want = self.clock_px()
            else:
                cx = clock.translate_coordinates(self, 0, 0)[0]
                fx = items.flow.translate_coordinates(self, 0, 0)[0]
                cy, ch = clock.translate_coordinates(self, 0, 0)[1], clock.get_allocated_height()
                fy = items.flow.translate_coordinates(self, 0, 0)[1]
                fh = items.flow.get_allocated_height()
                full = self.clock_px()
                if fy > cy + ch or fy + fh < cy:          # folders are not beside the clock: full size
                    want = full
                else:
                    room = fx - 32 - cx                     # width the clock may use, with a gap before the folders
                    k = clock.text_w / max(1, clock.px)     # clock width per pixel of digit height
                    want = max(int(full * 0.6), min(full, int(room / max(0.1, k))))
            if abs(want - self.vc_clock.px) >= 4 or want == self.clock_px() != self.vc_clock.px:
                self.vc_clock.set_px(want)
        except Exception:
            pass
        return True

    def watch_panel(self):
        """My Desktop AI takes the right side of the screen: the Today cards and desktop folders make room for it."""
        try:
            w, pid = (open(C.AIPANEL_FILE).read().split() + ["0", "0"])[:2]
            w = int(w) if os.path.exists(f"/proc/{int(pid)}") else 0      # a panel that crashed leaves no gap
        except (OSError, ValueError):
            w = 0
        if w != self.panel_w:
            self.panel_w = w
            if w == 0:                      # closed: windows get their full width back and lay out again
                C.refit_maximized()             # (on opening, the panel does this itself and keeps the typing)
            if self.today is not None:
                self.today.set_margin_end(self.today_end + w)
                self.items.set_margin_end(self.today.get_allocated_width() + 60 + w)
            else:
                self.items.set_margin_end(w)
        return True

    def tick(self):
        if getattr(self, "fx", None):        # a one-minute try from Settings starts and ends here
            was = self.fx.kind
            self.fx.set_weather(C.weather_cached())
            if self.fx.kind != was:
                if weatherfx.preview():
                    self.fx_until = time.time() + 60
                self.fx_schedule()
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
        self.clock.set_text(time.strftime("%H:%M" if C.settings().get("clock24") else "%-I:%M %p"))
        self.date.set_text(time.strftime("%A · %B %-d").upper())
        w = self.weather
        self.wx.set_text(f"{w['temp']}°  {C.weather_label(w['code'])}" + (f"  ·  {w['city']}" if w.get("city") else "") if w else "")
        night = C.night_now()
        if night != getattr(self, "_night", None):
            self._night = night
            self.area.queue_draw()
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

    def on_desktop_click(self, _w, e):
        if e.button == 3:
            desktop_items.desktop_menu(self.items, e)
            return True
        return False

    def on_setup(self, *_):
        C.run("velthon-settings", "setup")

    def animate(self):
        # a very slow drift so the sky feels alive (cheap: redraw a few times a second)
        self.drift = (self.drift + 0.004) % 2.0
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
        if getattr(self, "fx", None) and self.fx_showing():
            self.fx.draw(cr, a.width, a.height, self.light)
        if C.night_now():                     # the launcher's night mode: the whole desktop dims late at night
            cr.set_source_rgba(0, 0, 0, 0.62)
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
