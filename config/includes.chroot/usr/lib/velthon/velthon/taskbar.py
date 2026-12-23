"""VELTHON bars — the other Dock styles (Settings › Dock › Style):

taskbar  VELTHON Taskbar: a full-width bar like a Windows PC, with the VELTHON button (start) on the left, a search box,
         pinned and open apps with a line under open ones, and on the right Wi-Fi, sound, battery, the clock and
         notifications. There is no top menu bar in this style.
shelf    VELTHON Shelf, the V Launcher's bar: a full-width glass band that fades to nothing at both ends, each app
         centred on its own rounded tile, then a line and the VELTHON button on its own light tile; a status pill
         (clock, Wi-Fi, battery) on the right. Its height follows the icon size. No top menu bar.
side     VELTHON Side Dock: a slim column on the left edge of the screen, the menu bar stays at the top.
"""
import glob
import os
import subprocess
import sys
import time

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk, GtkLayerShell  # noqa: E402

sys.path.insert(0, "/usr/lib/velthon")
from velthon import common as C  # noqa: E402
from velthon import hint  # noqa: E402


def network():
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
    return ("", "Wi-Fi") if True in up else (("", "Ethernet") if up else ("", "Offline"))


def battery():
    for d in sorted(glob.glob("/sys/class/power_supply/BAT*")):
        try:
            pct = int(open(os.path.join(d, "capacity")).read().strip())
            chg = open(os.path.join(d, "status")).read().strip() in ("Charging", "Full")
            icon = "" if chg else ["", "", "", "", ""][min(4, pct // 21)]
            return pct, icon
        except (OSError, ValueError):
            continue
    return None


class Bar(Gtk.Window):
    def __init__(self, style):
        super().__init__()
        self.style_name = style
        self.s = C.settings()
        self.vertical = style == "side"
        self.icon_px = self.px()
        self.items = {}
        self.set_app_paintable(True)
        vis = self.get_screen().get_rgba_visual()
        if vis:
            self.set_visual(vis)
        GtkLayerShell.init_for_window(self)
        GtkLayerShell.set_namespace(self, "velthon-dock")
        GtkLayerShell.set_layer(self, GtkLayerShell.Layer.TOP)
        E = GtkLayerShell.Edge
        if self.vertical:
            for e in (E.LEFT, E.TOP, E.BOTTOM):
                GtkLayerShell.set_anchor(self, e, True)
            GtkLayerShell.set_margin(self, E.TOP, 10)
            GtkLayerShell.set_margin(self, E.BOTTOM, 10)
            GtkLayerShell.set_margin(self, E.LEFT, 8)
        else:
            for e in (E.LEFT, E.RIGHT, E.BOTTOM):
                GtkLayerShell.set_anchor(self, e, True)
        self.connect("draw", self.clear_bg)
        self.connect("destroy", Gtk.main_quit)
        self.build()
        self.show_all()
        GLib.timeout_add_seconds(2, self.poll)
        GLib.timeout_add_seconds(5, self.tick)
        mon = Gio.File.new_for_path(os.path.join(C.CONF_DIR, "settings.json")).monitor_file(Gio.FileMonitorFlags.NONE, None)
        mon.connect("changed", lambda *_: self.reload_soon())
        self._mon = mon
        Gio.AppInfoMonitor.get().connect("changed", lambda *_: GLib.timeout_add(800, self.reload))

    def clear_bg(self, _w, cr):
        import cairo
        cr.set_operator(cairo.OPERATOR_CLEAR)
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)
        if self.style_name == "shelf":
            self.paint_band(cr)
        return False

    def paint_band(self, cr):
        """The V Launcher's band: frosted glass across the screen, fully clear at the left and right edges."""
        C.paint_fade_band(cr, self.get_allocated_width(), 0, self.get_allocated_height())

    def css(self):
        t = C.theme()
        op = C.dock_opacity()        # see-through level from Settings › Dock & taskbar (50% by default)
        solid = C.with_alpha(t["surface"] if not t["dark"] else t["bg"], op)
        glass = C.with_alpha(t["glass"], op)
        bar_bg = {"taskbar": solid, "shelf": "transparent", "side": glass}[self.style_name]
        border = "border-top: 1px solid %s;" % t["edge"] if self.style_name == "taskbar" else \
            ("border: none;" if self.style_name == "shelf" else "border: 1px solid %s;" % t["edge"])
        own_tiles = C.tile_style(t)[0] == "rgba(0,0,0,0)"      # the icon design already draws a tile
        tile_bg = "transparent" if own_tiles else C.with_alpha("#FFFFFF", 0.14 if t["dark"] else 0.88)
        tile_edge = "transparent" if own_tiles else ("rgba(255,255,255,0.10)" if t["dark"] else "rgba(0,0,0,0.09)")
        radius = "0" if self.style_name == "taskbar" else ("0" if self.style_name == "shelf" else "18px")
        hover = C.with_alpha(t["text"], 0.08)
        return f"""
        window, window.background, .background {{ background-color: transparent; background-image: none; }}
        .vb-bar {{ background: {bar_bg}; {border} border-radius: {radius}; padding: {"8px 6px" if self.vertical else ("0 18px" if self.style_name == "shelf" else "3px 8px")}; }}
        .vb-btn {{ background: transparent; border: none; box-shadow: none; border-radius: 8px; padding: 4px; min-width: 0; min-height: 0; }}
        .vb-btn:hover {{ background: {hover}; }}
        .vb-btn.open {{ background: {C.with_alpha(t["text"], 0.05)}; }}
        .vb-ind {{ background: transparent; border-radius: 2px; }}
        .vb-ind.open {{ background: {C.with_alpha(t["muted"], 0.9)}; }}
        .vb-ind.focus {{ background: {t["accent"]}; }}
        .vb-start {{ background: transparent; border-radius: 10px; }}
        .vb-search {{ background: {C.with_alpha(t["text"], 0.07)}; border: 1px solid {t["edge"]}; border-radius: 16px;
                      padding: 4px 14px; color: {t["muted"]}; font-size: 13px; }}
        .vb-tray {{ color: {t["text"]}; font-size: 13px; }}
        .vb-icon {{ font-family: FontAwesome, "Font Awesome 6 Free", "Font Awesome"; font-size: 13px; color: {t["text"]}; }}
        .vb-time {{ color: {t["text"]}; font-size: 12px; font-weight: 400; }}
        .vb-date {{ color: {t["muted"]}; font-size: 11px; }}
        .vb-pill {{ background: {C.with_alpha(t["glass"], 0.85)}; border: 1px solid {t["edge"]}; border-radius: 18px; padding: 4px 12px; }}
        .vb-sep {{ background: {t["edge"]}; min-width: 1px; min-height: 1px; margin: 6px 4px; }}
        .vb-tile {{ background: {tile_bg}; border: 1px solid {tile_edge}; border-radius: 28%; }}
        .vb-tbtn {{ background: transparent; border: none; box-shadow: none; padding: 0; min-width: 0; min-height: 0; border-radius: 28%; }}
        .vb-tbtn:hover .vb-tile {{ background: {C.with_alpha(t["text"], 0.16)}; }}
        .vb-vline {{ background: {C.with_alpha(t["accent"], 0.75)}; min-width: 2px; border-radius: 1px; }}
        """

    # ------------------------------------------------------------------ content
    def pinned(self):
        apps = C.all_apps()
        out = []
        for p in self.s.get("dock_pins", []):
            pl = p.lower()
            hit = next((a for a in apps if C.app_id(a).lower() == pl), None) or \
                next((a for a in apps if C.app_id(a).lower().split(".")[-1] == pl), None)
            if hit and hit not in out:
                out.append(hit)
        return out

    def start_button(self):
        if self.style_name == "shelf":
            b = self.shelf_button(C.velthon_tile_pixbuf(self.tile_px()), "VELTHON — all apps · right-click for Shut down")
            for c in b.get_children()[0].get_children():
                if "vb-tile" in c.get_style_context().list_classes():
                    c.get_style_context().remove_class("vb-tile")      # the VELTHON button brings its own light tile
            b.connect("clicked", lambda *_: C.run("velthon-launchpad"))
            b.connect("button-press-event", lambda _b, e: (setattr(self, "_menu", C.velthon_menu(e)), True)[1] if e.button == 3 else False)
            return b
        b = Gtk.Button()
        b.get_style_context().add_class("vb-btn")
        hint.attach(b, "Start — all apps · right-click for Shut down")
        box = Gtk.Box()
        box.get_style_context().add_class("vb-start")
        px = self.icon_px - 2
        box.set_size_request(px + 6, px + 6)
        try:
            pb = C.velthon_tile_pixbuf(px + 2)      # the same design as the other icons
            im = Gtk.Image.new_from_pixbuf(pb)
        except Exception:
            im = Gtk.Label(label="V")
        im.set_hexpand(True)
        box.add(im)
        b.add(box)
        b.connect("clicked", lambda *_: C.run("velthon-launchpad"))
        b.connect("button-press-event", lambda _b, e: (setattr(self, "_menu", C.velthon_menu(e)), True)[1] if e.button == 3 else False)
        return b

    def tile_px(self):
        """Shelf: tile size from the icon size; the icon sits in its middle with even room all round."""
        return int(round(self.icon_px * 1.42))

    def shelf_button(self, pixbuf, name):
        tp = self.tile_px()
        b = Gtk.Button()
        b.get_style_context().add_class("vb-tbtn")
        hint.attach(b, name)
        dot_h, gap = 4, 3
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=gap)
        top = Gtk.Box()
        top.set_size_request(-1, dot_h)          # same room above as the dot below: the tile stays centred
        tile = Gtk.Box()
        tile.get_style_context().add_class("vb-tile")
        tile.set_size_request(tp, tp)
        img = Gtk.Image.new_from_pixbuf(pixbuf)
        img.set_halign(Gtk.Align.CENTER)
        img.set_valign(Gtk.Align.CENTER)
        img.set_hexpand(True)
        img.set_vexpand(True)
        tile.add(img)
        ind = Gtk.Box()
        ind.get_style_context().add_class("vb-ind")
        ind.set_size_request(5, dot_h)
        ind.set_halign(Gtk.Align.CENTER)
        col.pack_start(top, False, False, 0)
        col.pack_start(tile, False, False, 0)
        col.pack_start(ind, False, False, 0)
        b.add(col)
        b.ind = ind
        return b

    def app_button(self, a):
        if self.style_name == "shelf":
            own = C.tile_style()[0] == "rgba(0,0,0,0)"
            b = self.shelf_button(C.icon(a, self.tile_px() if own else self.icon_px), a.get_display_name())
            b.connect("clicked", lambda *_: C.launch(a))
            b.connect("button-release-event", lambda w, ev: self.menu(a, ev) if ev.button == 3 else False)
            return b
        b = Gtk.Button()
        b.get_style_context().add_class("vb-btn")
        hint.attach(b, a.get_display_name())
        col = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL if self.vertical else Gtk.Orientation.VERTICAL, spacing=2)
        img = Gtk.Image.new_from_pixbuf(C.icon(a, self.icon_px))
        ind = Gtk.Box()
        ind.get_style_context().add_class("vb-ind")
        if self.vertical:
            ind.set_size_request(3, 14)
            ind.set_valign(Gtk.Align.CENTER)
            col.pack_start(ind, False, False, 0)
            col.pack_start(img, False, False, 0)
        else:
            ind.set_size_request(14 if self.style_name == "taskbar" else 5, 3)
            ind.set_halign(Gtk.Align.CENTER)
            col.pack_start(img, False, False, 0)
            col.pack_start(ind, False, False, 0)
        b.add(col)
        b.connect("clicked", lambda *_: C.launch(a))
        b.connect("button-release-event", lambda w, ev: self.menu(a, ev) if ev.button == 3 else False)
        b.ind = ind
        return b

    def weather_chip(self):
        """Like the weather on the left of Windows 11's taskbar: temperature and sky, opens Weather."""
        b = Gtk.Button()
        b.get_style_context().add_class("vb-btn")
        self.wx_l = Gtk.Label(label="")
        self.wx_l.get_style_context().add_class("vb-tray")
        b.add(self.wx_l)
        b.connect("clicked", lambda *_: C.run("velthon-settings", "weather"))

        def upd(w=None):
            w = w or C.weather_cached()
            if w:
                self.wx_l.set_text(f"{w['temp']}\u00b0  {C.weather_label(w['code'])}")
            return True
        upd()
        GLib.timeout_add_seconds(600, upd)
        return b

    def tray(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL if self.vertical else Gtk.Orientation.HORIZONTAL, spacing=10)
        self.net_l = Gtk.Label()
        self.vol_l = Gtk.Label(label="")
        self.bat_l = Gtk.Label()
        for w in (self.net_l, self.vol_l, self.bat_l):
            w.get_style_context().add_class("vb-icon")
        net = Gtk.Button()
        net.get_style_context().add_class("vb-btn")
        net.add(self.net_l)
        self.net_name = ""
        hint.attach(net, lambda: self.net_name)
        net.connect("clicked", lambda *_: C.run("velthon-settings", "wifi"))
        vol = Gtk.Button()
        vol.get_style_context().add_class("vb-btn")
        vol.add(self.vol_l)
        vol.connect("clicked", lambda *_: C.run("velthon-settings", "sound"))
        batb = Gtk.Button()
        batb.get_style_context().add_class("vb-btn")
        bb = Gtk.Box(spacing=4)
        self.bat_pct = Gtk.Label()
        self.bat_pct.get_style_context().add_class("vb-tray")
        bb.pack_start(self.bat_l, False, False, 0)
        bb.pack_start(self.bat_pct, False, False, 0)
        batb.add(bb)
        batb.connect("clicked", lambda *_: C.run("velthon-settings", "battery"))
        clock = Gtk.Button()
        clock.get_style_context().add_class("vb-btn")
        cv = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.time_l, self.date_l = Gtk.Label(), Gtk.Label()
        self.time_l.get_style_context().add_class("vb-time")
        self.date_l.get_style_context().add_class("vb-date")
        cv.pack_start(self.time_l, False, False, 0)
        if self.style_name == "taskbar":
            cv.pack_start(self.date_l, False, False, 0)
        clock.add(cv)
        clock.connect("clicked", lambda *_: C.run("velthon-calendar"))
        bell = Gtk.Button()
        bell.get_style_context().add_class("vb-btn")
        bl = Gtk.Label(label="")
        bl.get_style_context().add_class("vb-icon")
        bell.add(bl)
        hint.attach(bell, "Control Center and notifications")
        bell.connect("clicked", lambda *_: subprocess.Popen(["swaync-client", "-t", "-sw"]))
        for w in (net, vol, batb, clock, bell):
            box.pack_start(w, False, False, 0)
        if self.style_name == "shelf":
            pill = Gtk.Box()
            pill.get_style_context().add_class("vb-pill")
            pill.add(box)
            return pill
        return box

    def px(self):
        """Icon size: the style's own size, made bigger or smaller by Settings › Dock & taskbar › Icon size."""
        # every style shows its icons at the size chosen once (Settings › Dock & taskbar › Dock icon size): the tile
        # a style draws around an icon (1.42 × the icon) equals the Dock's tile, so switching style never resizes them
        return max(16, min(96, round(int(C.settings().get("dock_size", 42)) / 1.42)))

    def build(self):
        self._force_poll = True       # new buttons: mark the open apps again on the next look
        self.s = C.settings()
        self.icon_px = self.px()
        self.prov = getattr(self, "prov", None)
        if self.prov:
            Gtk.StyleContext.remove_provider_for_screen(Gdk.Screen.get_default(), self.prov)
        self.prov = C.apply_css(self.css())
        for c in self.get_children():
            self.remove(c)
        self.items = {}
        orient = Gtk.Orientation.VERTICAL if self.vertical else Gtk.Orientation.HORIZONTAL
        bar = Gtk.Box(orientation=orient, spacing=4)
        bar.get_style_context().add_class("vb-bar")
        self.apps_box = Gtk.Box(orientation=orient, spacing=4)
        self.extra_box = Gtk.Box(orientation=orient, spacing=4)
        for a in self.pinned():
            if self.style_name == "shelf" and C.app_id(a) == "velthon-settings":
                continue                   # the Launcher bar has its own Settings button, next to Trash
            btn = self.app_button(a)
            self.items[C.app_id(a)] = btn
            self.apps_box.pack_start(btn, False, False, 0)
        self.apps_box.pack_start(self.extra_box, False, False, 0)
        if self.style_name == "taskbar" and self.s.get("taskbar_center", True):
            # Windows 11 layout: weather on the left; Start (the VELTHON button), search and apps centred together;
            # tray and the two-line clock on the right
            mid = Gtk.Box(spacing=4)
            mid.pack_start(self.start_button(), False, False, 0)
            sb = Gtk.Button()
            sb.get_style_context().add_class("vb-btn")
            sl = Gtk.Label(label="\uf002")
            sl.get_style_context().add_class("vb-icon")
            sb.add(sl)
            hint.attach(sb, "Search")
            sb.connect("clicked", lambda *_: C.run("velthon-search"))
            mid.pack_start(sb, False, False, 0)
            mid.pack_start(self.apps_box, False, False, 0)
            bar.set_center_widget(mid)
            bar.pack_start(self.weather_chip(), False, False, 6)
            bar.pack_end(self.tray(), False, False, 4)
            self.set_size_request(-1, self.icon_px + 18)
            GtkLayerShell.set_exclusive_zone(self, self.icon_px + 18)
        elif self.style_name == "taskbar":
            # Windows-style: start and search on the left, apps next to them, tray and clock on the right
            bar.pack_start(self.start_button(), False, False, 0)
            sb = Gtk.Button()
            sb.get_style_context().add_class("vb-btn")
            sl = Gtk.Label(label="⌕  Search", xalign=0)
            sl.get_style_context().add_class("vb-search")
            sl.set_size_request(190, -1)
            sb.add(sl)
            sb.connect("clicked", lambda *_: C.run("velthon-search"))
            bar.pack_start(sb, False, False, 4)
            if self.s.get("taskbar_center", True):
                bar.set_center_widget(self.apps_box)
            else:
                bar.pack_start(self.apps_box, False, False, 6)
            bar.pack_end(self.tray(), False, False, 4)
            self.set_size_request(-1, self.icon_px + 18)
            GtkLayerShell.set_exclusive_zone(self, self.icon_px + 18)
        elif self.style_name == "shelf":
            # the V Launcher's bar, centred: VELTHON | Trash, Settings | apps; status on the right
            tp = self.tile_px()
            pad = max(6, round(tp * 0.16))
            band = tp + 2 * (4 + 3) + 2 * pad - 6
            self.apps_box.set_spacing(max(8, round(tp * 0.22)))
            self.extra_box.set_spacing(max(8, round(tp * 0.22)))
            mid = Gtk.Box(spacing=max(8, round(tp * 0.22)))
            mid.set_valign(Gtk.Align.CENTER)
            # always: VELTHON | Trash, Settings | your apps
            def vline():
                line = Gtk.Box()
                line.get_style_context().add_class("vb-vline")
                line.set_size_request(2, int(tp * 0.62))
                line.set_valign(Gtk.Align.CENTER)
                line.set_margin_start(4)
                line.set_margin_end(4)
                return line
            mid.pack_start(self.start_button(), False, False, 0)
            mid.pack_start(vline(), False, False, 0)
            own = C.tile_style()[0] == "rgba(0,0,0,0)"
            tb = self.shelf_button(C.icon("user-trash", self.tile_px() if own else self.icon_px), "Trash")
            tb.connect("clicked", lambda *_: C.run("thunar", "trash:///"))
            mid.pack_start(tb, False, False, 0)
            sa = next((a for a in C.all_apps() if C.app_id(a) == "velthon-settings"), None)
            if sa:
                mid.pack_start(self.app_button(sa), False, False, 0)
            mid.pack_start(vline(), False, False, 0)
            mid.pack_start(self.apps_box, False, False, 0)
            bar.set_center_widget(mid)
            tray = self.tray()
            tray.set_valign(Gtk.Align.CENTER)
            bar.pack_end(tray, False, False, 4)
            self.set_size_request(-1, band)
            GtkLayerShell.set_exclusive_zone(self, band)
        else:  # side
            bar.pack_start(self.start_button(), False, False, 2)
            sep = Gtk.Box()
            sep.get_style_context().add_class("vb-sep")
            bar.pack_start(sep, False, False, 0)
            bar.pack_start(self.apps_box, False, False, 0)
            trash = Gtk.Button()
            trash.get_style_context().add_class("vb-btn")
            trash.add(Gtk.Image.new_from_pixbuf(C.icon("user-trash", self.icon_px)))
            hint.attach(trash, "Trash")
            trash.connect("clicked", lambda *_: C.run("thunar", "trash:///"))
            bar.pack_end(trash, False, False, 2)
            GtkLayerShell.set_exclusive_zone(self, self.icon_px + 30)
        self.add(bar)
        self.extras = []
        self.show_all()
        if self.vertical:
            # windows start where the Side Dock really ends (its tiles are wider than the bare icons)
            def fit():
                w = self.get_allocated_width()
                if w > 1:
                    GtkLayerShell.set_exclusive_zone(self, w + 4)
                return False
            GLib.timeout_add(300, fit)
            GLib.timeout_add(1500, fit)
        self.tick()
        self.poll()

    def reload_soon(self):
        """One rebuild shortly after the last settings change (not one per change while a slider moves)."""
        if getattr(self, "_reload_id", None):
            GLib.source_remove(self._reload_id)
        self._reload_id = GLib.timeout_add(400, self._reload_now)

    def _reload_now(self):
        self._reload_id = None
        return self.reload()

    def reload(self):
        st = C.settings().get("dock_style", "dock")
        if st != self.style_name:      # switched style: the right program takes over
            os.execv(sys.executable, [sys.executable, os.path.join(os.path.dirname(__file__), "dock.py")])
        self.build()
        return False

    # ------------------------------------------------------------------ live state
    def poll(self):
        ids = C.running_ids()
        active = C.active_id() if hasattr(C, "active_id") else None
        if (ids, active) == getattr(self, "_last_ids", None) and not getattr(self, "_force_poll", False):
            return True          # nothing opened, closed or focused since the last look: no work (saves the processor)
        self._last_ids, self._force_poll = (ids, active), False
        pinned = set(self.items)
        for aid, btn in self.items.items():
            a = next((x for x in C.all_apps() if C.app_id(x) == aid), None)
            on = bool(a and C.is_running(a, ids))
            ctx = btn.ind.get_style_context()
            (ctx.add_class if on else ctx.remove_class)("open")
            (ctx.add_class if on and active == aid else ctx.remove_class)("focus")
        running = [a for a in C.all_apps() if C.app_id(a) not in pinned | {"velthon-home", "velthon-dock"} and C.is_running(a, ids)]
        want = [C.app_id(a) for a in running]
        if want != [C.app_id(b.app) for b in self.extras]:
            for b in self.extras:
                self.extra_box.remove(b)
            self.extras = []
            for a in running:
                b = self.app_button(a)
                b.app = a
                b.ind.get_style_context().add_class("open")
                self.extras.append(b)
                self.extra_box.pack_start(b, False, False, 0)
            self.extra_box.show_all()
        return True

    def tick(self):
        if not hasattr(self, "time_l"):
            return True
        c24 = C.settings().get("clock24")
        self.time_l.set_text(time.strftime("%H:%M" if c24 else "%-I:%M %p"))
        self.date_l.set_text(time.strftime("%Y-%m-%d" if c24 else "%-m/%-d/%Y"))
        icon, name = network()
        self.net_l.set_text(icon)
        self.net_name = name
        b = battery()
        if b:
            self.bat_l.set_text(b[1])
            self.bat_pct.set_text(f"{b[0]}%")
        else:
            self.bat_l.get_parent().get_parent().hide()
        return True

    def menu(self, a, ev):
        m = Gtk.Menu()
        pins = list(C.settings().get("dock_pins", []))
        aid = C.app_id(a)

        def add(label, fn):
            mi = Gtk.MenuItem(label=label)
            mi.connect("activate", lambda *_: fn())
            m.append(mi)
        add("Open", lambda: C.launch(a))
        add("Unpin" if aid in pins else "Pin", lambda: C.save(dock_pins=[p for p in pins if p != aid] if aid in pins else pins + [aid]))
        add("Remove from VIP" if C.is_vip(a) else "Add to VIP  \u2605", lambda: C.toggle_vip(a))
        if C.is_running(a, C.running_ids()):
            add("Close", lambda: C.close_app(a))
        from velthon import uninstall
        if uninstall.how(a):
            m.append(Gtk.SeparatorMenuItem())
            add("Uninstall…", lambda: subprocess.Popen(["velthon-uninstall", aid], start_new_session=True))
        m.show_all()
        m.popup_at_pointer(ev)
        return True


def run(style):
    Bar(style)
    Gtk.main()
