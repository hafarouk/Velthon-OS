"""VELTHON Dock — the launcher's bottom bar for the laptop.

Gold VELTHON icons on dark glass tiles, the gold V in the middle opens All Apps,
icons grow under the pointer, a gold dot marks open apps, right-click to keep or remove.
"""
import os
import subprocess
import sys

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk, GtkLayerShell  # noqa: E402

sys.path.insert(0, "/usr/lib/velthon")
from velthon import common as C  # noqa: E402
from velthon import hint  # noqa: E402

GLib.set_prgname("velthon-dock")

PAD = 8
SHADOW = 18  # room around the Dock for its shadow


class Item:
    def __init__(self, dock, app=None, kind="app"):
        self.dock, self.app, self.kind = dock, app, kind
        self.scale = 1.0
        self.base = None
        self.box = Gtk.EventBox()
        self.box.set_visible_window(False)
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        col.set_valign(Gtk.Align.END)
        self.tile = Gtk.Box()
        if kind != "v":
            self.tile.get_style_context().add_class("v-tile")
        # the VELTHON button brings its own light tile with the official mark (never recoloured)
        self.tile.set_halign(Gtk.Align.CENTER)
        self.img = Gtk.Image()
        self.img.set_halign(Gtk.Align.CENTER)
        self.img.set_valign(Gtk.Align.CENTER)
        self.img.set_hexpand(True)
        self.tile.add(self.img)
        self.dot = Gtk.Box()
        self.dot.set_size_request(5, 5)
        self.dot.set_halign(Gtk.Align.CENTER)
        self.dot.get_style_context().add_class("v-dot")
        col.pack_start(self.tile, False, False, 0)
        col.pack_start(self.dot, False, False, 0)
        self.box.add(col)
        name = {"v": "All Apps · right-click for Shut down", "trash": "Trash", "downloads": "Downloads"}.get(kind) or app.get_display_name()
        hint.attach(self.box, name)      # VELTHON's own hover name (GTK tooltips showed as a blank box)
        self.box.connect("button-release-event", self.on_click)
        C.touch_right_click(self.box, "button-release-event")
        self.load()

    def load(self):
        size = self.dock.size
        big = int(size * 2)               # drawn larger than shown, so resizing only ever shrinks it (stays sharp)
        if self.kind == "v":
            self.base = C.velthon_tile_pixbuf(big)
        elif self.kind == "trash":
            self.base = C.icon("user-trash", big)
        elif self.kind == "downloads":
            self.base = C.icon("folder-download", big)
        else:
            self.base = C.icon(self.app, big)
        self.apply(1.0)

    def apply(self, scale):
        self.scale = scale
        size = self.dock.size
        tile = int(size * scale)
        own = C.tile_style()[0] == "rgba(0,0,0,0)"       # the icon design draws its own tile: let it fill the space
        inner = int(tile * 0.94) if self.kind == "v" or own else int(tile * 0.56)
        self.tile.set_size_request(tile, tile)
        if self.base is not None:
            if self.kind == "v":
                # the VELTHON logo is drawn from its vector source at exactly the size shown: sharp at any Dock size
                cache = self.__dict__.setdefault("_vcache", {})
                key = max(inner, 8)
                if key not in cache:
                    cache[key] = C.velthon_tile_pixbuf(key)
                self.img.set_from_pixbuf(cache[key])
            else:
                k = C.pb_scale(self.base)
                px = max(inner, 8) * k
                self.img.set_from_pixbuf(C.hidpi(self.base.scale_simple(px, px, GdkPixbuf.InterpType.HYPER), k))

    def set_running(self, on):
        ctx = self.dot.get_style_context()
        (ctx.add_class if on else ctx.remove_class)("on")

    def on_click(self, _w, ev):
        if ev.button == 3 and self.kind == "app":
            self.dock.menu(self, ev)
            return True
        if ev.button == 3 and self.kind == "v":
            self._menu = C.velthon_menu(ev)     # keep a reference so the menu stays open
            return True
        if ev.button != 1:
            return False
        self.bounce()
        if self.kind == "v":
            C.run("velthon-launchpad")
        elif self.kind == "trash":
            C.run("thunar", "trash:///")
        elif self.kind == "downloads":
            C.run("thunar", os.path.join(C.HOME, "Downloads"))
        else:
            C.launch(self.app)
        return True

    def bounce(self):
        steps = [1.08, 1.16, 1.1, 1.04, 1.0]

        def tick():
            if not steps:
                self.dock.relayout()
                return False
            self.apply(max(self.scale, steps.pop(0)))
            return True
        GLib.timeout_add(45, tick)


class Dock(Gtk.Window):
    def __init__(self):
        super().__init__()
        self.s = C.settings()
        self.reduced = C.reduced_effects()
        self.size = int(self.s["dock_size"])
        self.items = []
        self.mouse_x = None
        self.set_app_paintable(True)
        vis = self.get_screen().get_rgba_visual()
        if vis:
            self.set_visual(vis)
        GtkLayerShell.init_for_window(self)
        GtkLayerShell.set_namespace(self, "velthon-dock")
        GtkLayerShell.set_layer(self, GtkLayerShell.Layer.TOP)
        GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.BOTTOM, True)
        # the V Launcher's look: a band across the whole bottom that fades out at both ends, apps in the middle
        GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.LEFT, True)
        GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.RIGHT, True)
        GtkLayerShell.set_margin(self, GtkLayerShell.Edge.BOTTOM, 0)
        self.connect("size-allocate", lambda *_: GLib.idle_add(self.set_input_area))

        self.outer = Gtk.EventBox()
        self.outer.set_visible_window(False)
        self.outer.add_events(Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK | Gdk.EventMask.ENTER_NOTIFY_MASK)
        self.outer.connect("motion-notify-event", self.on_motion)
        self.outer.connect("leave-notify-event", self.on_leave)
        self.outer.connect("enter-notify-event", lambda *_: self.reveal(True))
        self.add(self.outer)
        self.css = None
        self.build()
        self.connect("draw", self.clear_bg)
        self.connect("destroy", Gtk.main_quit)
        self.show_all()
        GLib.timeout_add_seconds(2, self.poll)
        self.quiet = C.quiet_now()
        GLib.timeout_add_seconds(120, self.check_quiet)   # quiet hours start or end: only VIP apps, or all of them
        mon = Gio.File.new_for_path(os.path.join(C.CONF_DIR, "settings.json")).monitor_file(Gio.FileMonitorFlags.NONE, None)
        mon.connect("changed", lambda *_: self.reload_soon())
        self._mon = mon
        Gio.AppInfoMonitor.get().connect("changed", lambda *_: GLib.timeout_add(800, self.reload))

    def band_h(self):
        return self.size + PAD + 14

    def clear_bg(self, _w, cr):
        import cairo
        cr.set_operator(cairo.OPERATOR_CLEAR)
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)
        if C.settings().get("dock_glass") != "clear":
            h = self.get_allocated_height()
            C.paint_fade_band(cr, self.get_allocated_width(), h - self.band_h(), self.band_h())
        return False

    def set_input_area(self):
        """Only the band and the icons take clicks; the clear space beside and above them goes to the desktop."""
        try:
            import cairo
            w, h = self.get_allocated_width(), self.get_allocated_height()
            reg = cairo.Region(cairo.RectangleInt(0, h - self.band_h(), w, self.band_h()))
            row = getattr(self, "row", None)
            if row is not None:
                ok, x, y = row.translate_coordinates(self, 0, 0)
                if ok:
                    a = row.get_allocation()
                    reg.union(cairo.RectangleInt(x, max(0, y - int(self.size * 0.7)), a.width, a.height + int(self.size * 0.7)))
            self.input_shape_combine_region(reg)
        except Exception:
            pass
        return False

    # ---------------------------------------------------------- style
    def style(self):
        t = C.theme()
        s = C.settings()
        glass = dict((k, v) for k, _n, v in C.DOCK_GLASS).get(s.get("dock_glass", "theme")) or t['glass']
        tile, ring = C.tile_style(t)
        edge = "transparent" if s.get("dock_glass") == "clear" else t['edge']
        if s.get("dock_glass", "theme") == "theme" and not t["dark"]:
            edge = C.with_alpha(t['text'], 0.16)
        if s.get("dock_glass") != "clear":
            glass = C.with_alpha(glass, C.dock_opacity())   # see-through level from Settings (50% by default)
        shadow = "none" if s.get("dock_glass") == "clear" or C.reduced_effects() else (
            "0 6px 16px rgba(0,0,0,0.30)" if t["dark"] else "0 6px 16px rgba(0,0,0,0.20)")
        extra = f"""
        window, window.background, .background {{ background-color: transparent; background-image: none; box-shadow: none; }}
        .v-dock {{ background: transparent; border: none; padding: {PAD}px {PAD + 4}px 4px {PAD + 4}px;
                   box-shadow: none; margin: 0 {SHADOW}px 4px {SHADOW}px; }}
        .v-tile {{ background: {tile}; border: {ring}; border-radius: 30%; }}
        .v-dot {{ border-radius: 3px; background: transparent; }}
        .v-dot.on {{ background: {t['accent']}; }}
        .v-sep {{ background: {t['accent']}; min-width: 2px; margin: 8px 6px 10px 6px; }}
        """
        if self.css:
            Gtk.StyleContext.remove_provider_for_screen(Gdk.Screen.get_default(), self.css)
        self.css = C.apply_css(extra)

    # ---------------------------------------------------------- content
    def check_quiet(self):
        q = C.quiet_now()
        if q != self.quiet:
            self.quiet = q
            self.reload()
        return True

    def pinned_apps(self):
        if C.quiet_now() and C.vip_apps():
            return C.vip_apps()             # the launcher's quiet hours: just your VIP apps
        apps = C.all_apps()
        out = []
        for p in self.s["dock_pins"]:
            pl = p.lower()
            hit = next((a for a in apps if C.app_id(a).lower() == pl), None) or \
                next((a for a in apps if C.app_id(a).lower().split(".")[-1] == pl), None)
            if hit and hit not in out:
                out.append(hit)
        return out

    def build(self):
        self._force_poll = True       # new buttons: mark the open apps again on the next look
        self.style()
        for c in self.outer.get_children():
            self.outer.remove(c)
        self.items = []
        row = Gtk.Box(spacing=7)
        row.get_style_context().add_class("v-dock")
        row.set_valign(Gtk.Align.END)
        pins = self.pinned_apps()
        # always: the VELTHON button | Trash, Settings, Downloads | your apps
        def sep():
            b = Gtk.Box()
            b.get_style_context().add_class("v-sep")
            row.pack_start(b, False, False, 0)
        self.add_item(row, Item(self, kind="v"))
        sep()
        self.add_item(row, Item(self, kind="trash"))
        sa = next((a for a in C.all_apps() if C.app_id(a) == "velthon-settings"), None)
        if sa:
            self.add_item(row, Item(self, sa))
        self.add_item(row, Item(self, kind="downloads"))
        sep()
        for a in pins:
            if C.app_id(a) == "velthon-settings":
                continue
            self.add_item(row, Item(self, a))
        self.extra_box = Gtk.Box(spacing=7)
        row.pack_start(self.extra_box, False, False, 0)
        self.row = row
        row.set_halign(Gtk.Align.CENTER)
        holder = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        holder.set_size_request(-1, int(self.size * 1.6) + PAD + 16)
        holder.pack_end(row, False, False, 0)
        self.outer.add(holder)
        self.extras = []
        self.update_exclusive()
        self.outer.show_all()
        self.poll()

    def add_item(self, row, item):
        self.items.append(item)
        row.pack_start(item.box, False, False, 0)

    def update_exclusive(self):
        if self.s["dock_autohide"]:
            GtkLayerShell.set_exclusive_zone(self, 0)
        else:
            # auto-hide off: the Dock comes back on screen (it stayed pushed below the edge if it was hidden)
            GtkLayerShell.set_margin(self, GtkLayerShell.Edge.BOTTOM, 0)
            GtkLayerShell.set_exclusive_zone(self, self.size + PAD + 6 + SHADOW)

    def reload_soon(self):
        """One rebuild shortly after the last settings change (not one per change while a slider moves)."""
        if getattr(self, "_reload_id", None):
            GLib.source_remove(self._reload_id)
        self._reload_id = GLib.timeout_add(400, self._reload_now)

    def _reload_now(self):
        self._reload_id = None
        return self.reload()

    def reload(self):
        if C.settings().get("dock_style", "dock") != "dock":   # another style chosen: the bar takes over
            os.execv(sys.executable, [sys.executable] + sys.argv)
        self.s = C.settings()
        self.reduced = C.reduced_effects()
        self.size = int(self.s["dock_size"])
        self.build()
        self.resize(1, 1)          # let the Dock window grow or shrink to the new icon size
        return False

    # ---------------------------------------------------------- open apps
    def poll(self):
        ids = C.running_ids()
        if ids == getattr(self, "_last_ids", None) and not getattr(self, "_force_poll", False):
            return True          # nothing opened or closed since the last look: no work (saves the processor)
        self._last_ids, self._force_poll = ids, False
        pinned = {C.app_id(a) for a in self.pinned_apps()}
        pinned |= {"velthon-home", "velthon-dock"}
        for it in self.items:
            if it.kind == "app":
                it.set_running(C.is_running(it.app, ids))
        # open apps that are not pinned appear after the pinned ones
        running = [a for a in C.all_apps() if C.app_id(a) not in pinned and C.is_running(a, ids)]
        want = [C.app_id(a) for a in running]
        have = [C.app_id(i.app) for i in self.extras]
        if want != have:
            for i in self.extras:
                self.extra_box.remove(i.box)
                self.items.remove(i)
            self.extras = []
            for a in running:
                it = Item(self, a)
                it.set_running(True)
                self.extras.append(it)
                self.items.append(it)
                self.extra_box.pack_start(it.box, False, False, 0)
            self.extra_box.show_all()
        return True

    # ---------------------------------------------------------- magnification
    def on_motion(self, _w, ev):
        if not self.s["dock_magnify"] or self.reduced:
            return False
        self.mouse_x = ev.x
        self.relayout()
        return False

    def on_leave(self, _w, ev):
        if ev.detail == Gdk.NotifyType.INFERIOR:
            return False
        self.mouse_x = None
        self.relayout()
        if self.s["dock_autohide"]:
            GLib.timeout_add(700, lambda: self.reveal(False))
        return False

    def relayout(self):
        span = self.size * 2.6
        for it in self.items:
            if self.mouse_x is None:
                target = 1.0
            else:
                alloc = it.box.get_allocation()
                ok, x, _y = it.box.translate_coordinates(self.outer, 0, 0)
                cx = (x if ok else alloc.x) + alloc.width / 2
                d = abs(self.mouse_x - cx)
                target = 1.0 + 0.5 * max(0.0, 1.0 - d / span)
            if abs(target - it.scale) > 0.03:
                it.apply(target)
        return False

    def reveal(self, show):
        if not self.s["dock_autohide"]:
            return False
        GtkLayerShell.set_margin(self, GtkLayerShell.Edge.BOTTOM, 0 if show else -(self.size + 18 + SHADOW))
        return False

    # ---------------------------------------------------------- right-click menu
    def menu(self, item, ev):
        m = Gtk.Menu()
        pins = list(self.s["dock_pins"])
        aid = C.app_id(item.app)

        def add(label, fn):
            mi = Gtk.MenuItem(label=label)
            mi.connect("activate", lambda *_: fn())
            m.append(mi)
        add("Open", lambda: C.launch(item.app))
        add("New window", lambda: item.app.launch([], None))
        if aid in pins:
            add("Remove from Dock", lambda: C.save(dock_pins=[p for p in pins if p != aid]))
        else:
            add("Keep in Dock", lambda: C.save(dock_pins=pins + [aid]))
        add("Remove from VIP" if C.is_vip(item.app) else "Add to VIP  \u2605", lambda: C.toggle_vip(item.app))
        if item in self.extras or C.is_running(item.app, C.running_ids()):
            m.append(Gtk.SeparatorMenuItem())
            add("Quit", lambda: C.close_app(item.app))
        from velthon import uninstall
        if uninstall.how(item.app):
            m.append(Gtk.SeparatorMenuItem())
            add("Uninstall…", lambda: subprocess.Popen(["velthon-uninstall", aid], start_new_session=True))
        m.show_all()
        m.popup_at_pointer(ev)


def main():
    sock = C.single_instance("dock")
    if not sock:
        return
    style = C.settings().get("dock_style", "dock")
    if style in ("taskbar", "shelf", "side"):
        from velthon import taskbar
        taskbar.run(style)
        return
    Dock()
    Gtk.main()


if __name__ == "__main__":
    main()
