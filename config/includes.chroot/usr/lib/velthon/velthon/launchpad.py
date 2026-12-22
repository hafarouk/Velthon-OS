"""VELTHON All Apps — every app, sorted into automatic folders (same classification as the phone), or A–Z.

Opens from the gold V in the Dock, the F4/overview key or Super+A. Type to search. Esc or click empty space to close.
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

GLib.set_prgname("velthon-launchpad")

def _screen_h():
    try:
        return Gdk.Display.get_default().get_monitor(0).get_geometry().height
    except Exception:
        return 768


SH = _screen_h()
# laptop-sized and easy to read: sizes follow the screen (at 1366x768: 64 px icons, 124 px folders)
ICON = max(56, min(96, round(SH * 0.083)))   # scaled by Settings › Icon size inside C.icon
FOLDER = max(108, min(176, round(SH * 0.162)))


class AllApps(Gtk.Window):
    def __init__(self, sock):
        super().__init__()
        self.set_app_paintable(True)
        vis = self.get_screen().get_rgba_visual()
        if vis:
            self.set_visual(vis)
        GtkLayerShell.init_for_window(self)
        GtkLayerShell.set_namespace(self, "velthon-launchpad")
        # tablet mode's home screen (--home): the app grid on the wallpaper, under every app, as on an iPad
        self.home = HOME
        GtkLayerShell.set_layer(self, GtkLayerShell.Layer.BOTTOM if HOME else GtkLayerShell.Layer.OVERLAY)
        GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.ON_DEMAND if HOME else
                                        GtkLayerShell.KeyboardMode.EXCLUSIVE)
        for e in (GtkLayerShell.Edge.TOP, GtkLayerShell.Edge.BOTTOM, GtkLayerShell.Edge.LEFT, GtkLayerShell.Edge.RIGHT):
            GtkLayerShell.set_anchor(self, e, True)
        GtkLayerShell.set_exclusive_zone(self, 0 if HOME else -1)       # the home grid stays clear of the bars
        t = C.theme()
        C.apply_css(f"""
        window, window.background {{ background-color: transparent; }}
        .lp-title {{ color: {t['text']}; font-size: 15px; font-weight: 400; }}
        .lp-tab {{ color: {t['muted']}; font-size: 16px; font-weight: 400; padding: 8px 6px; border-bottom: 3px solid transparent; }}
        .lp-tab.on {{ color: {t['text']}; border-bottom-color: {t['accent']}; }}
        .lp-folder {{ background: linear-gradient(to bottom, {"rgba(255,255,255,0.80)" if not t['dark'] else "#1B1B1F"}, {"rgba(255,255,255,0.62)" if not t['dark'] else "#0B0B0D"});
                      border: 1.5px solid alpha({t['accent']}, 0.55); border-radius: 30px; padding: 14px;
                      box-shadow: 0 6px 18px rgba(0,0,0,0.35); }}
        .lp-recent {{ color: #8FD0FF; font-size: 14px; font-weight: 400; margin-right: 6px; }}
        .lp-vip {{ border: 2px solid #F2B640; }}
        .lp-star-big {{ color: #F2B640; font-size: 42px; }}
        .lp-badge {{ background: #F2B640; color: #14110A; border-radius: 12px; min-width: 24px; min-height: 24px; font-size: 13px; }}
        .lp-head {{ color: {t['text']}; font-size: 26px; font-weight: 400; }}
        .lp-power {{ background: {t['card']}; border: 1px solid {t['edge']}; border-radius: 999px; padding: 10px; }}
        .lp-power:hover {{ background: rgba(229,72,77,0.45); }}
        .lp-close {{ background: {t['card']}; border: 1px solid {t['edge']}; border-radius: 999px; padding: 8px 16px; }}
        .lp-close label {{ color: {t['text']}; font-size: 14px; }}
        .lp-close:hover {{ background: alpha({t['accent']}, 0.22); }}
        .lp-tool {{ background: {t['card']}; border: 1px solid {t['edge']}; border-radius: 999px; padding: 6px 14px; }}
        .lp-tool label {{ color: {t['text']}; font-size: 13px; }}
        .lp-tool:hover {{ background: alpha({t['accent']}, 0.22); }}
        .lp-dot {{ border-radius: 999px; min-width: 22px; min-height: 22px; padding: 0; border: 2px solid transparent; }}
        .lp-dot.on {{ border-color: {t['text']}; }}
        .lp-search {{ font-size: 17px; padding: 10px 18px; border-radius: 16px; min-height: 26px; }}
        flowboxchild {{ border-radius: 22px; padding: 12px 8px; min-width: {FOLDER + 16}px; }}
        flowboxchild:hover, flowboxchild:selected {{ background: alpha({t['accent']}, 0.14); }}
        """)
        self.dim = C.rgb01(t["bg"]) + ((0.30,) if HOME else (1.0,))   # All Apps solid; the home grid on the wallpaper
        self.connect("draw", self.paint_bg)
        self.apps = C.all_apps()
        self.mode = "folders"
        self.folder = sys.argv[sys.argv.index("--folder") + 1] if "--folder" in sys.argv[:-1] else None   # open one folder
        self.connect("key-press-event", self.on_key)
        root = Gtk.EventBox()
        root.set_visible_window(False)
        root.connect("button-release-event", self.on_bg_click)
        ov = Gtk.Overlay()
        ov.add(root)
        if HOME:                 # the home grid's apps stop above the Dock; only the wallpaper runs under it
            root.set_margin_bottom(34)
        self.add(ov)
        # power button, top right: sleep, restart, shut down, firmware setup
        pb = Gtk.Button()
        pb.get_style_context().add_class("v-flat")
        pb.get_style_context().add_class("lp-power")
        pb.add(Gtk.Image.new_from_pixbuf(C.vicon_pixbuf("Power", 22, C.theme()["text"], style="line")))
        pb.set_halign(Gtk.Align.END)
        pb.set_valign(Gtk.Align.START)
        pb.set_margin_top(44)
        pb.set_margin_end(40)
        pb.connect("clicked", lambda *_: (C.run("velthon-session", "power"), Gtk.main_quit()))
        ov.add_overlay(pb)
        # Close (top left): All Apps never needs Esc to go away
        xb = Gtk.Button(label="\u2715  Close")
        xb.get_style_context().add_class("v-flat")
        xb.get_style_context().add_class("lp-close")
        xb.set_halign(Gtk.Align.START)
        xb.set_valign(Gtk.Align.START)
        xb.set_margin_top(46)
        xb.set_margin_start(40)
        xb.connect("clicked", lambda *_: Gtk.main_quit())
        if not HOME:                       # the home screen is always there: nothing to close
            ov.add_overlay(xb)
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        col.set_margin_top(48)
        col.set_margin_bottom(30)
        col.set_margin_start(60)
        col.set_margin_end(60)
        # Simple style has the same side as Desk style: Recent, the calendar (Day, Week, Month) and what's next
        from velthon import startmenu as SM
        sw = 1366
        try:
            sw = Gdk.Display.get_default().get_monitor(0).get_geometry().width
        except Exception:
            pass
        hb = Gtk.Box()
        hb.pack_start(col, True, True, 0)
        if sw >= 1000:
            C.apply_css(SM.side_css(C.theme()) + f"""
            .lp-side {{ background: {C.with_alpha(C.theme()['surface'], 0.82)}; border: 1px solid {C.theme()['edge']};
                        border-radius: 14px; }}""")
            side = self.side_column()
            side.get_style_context().add_class("lp-side")
            side.set_size_request(290 if sw >= 1200 else 250, -1)
            side.set_margin_top(96)
            side.set_margin_bottom(30)
            side.set_margin_end(30)
            hb.pack_start(side, False, False, 0)
        root.add(hb)

        self.search = Gtk.Entry()
        self.search.set_placeholder_text("Search apps")
        self.search.get_style_context().add_class("v-entry")
        self.search.set_halign(Gtk.Align.CENTER)
        self.search.set_size_request(520, -1)
        self.search.get_style_context().add_class("lp-search")
        self.search.set_icon_from_icon_name(Gtk.EntryIconPosition.PRIMARY, "system-search-symbolic")
        self.search.connect("changed", lambda *_: self.render())
        self.search.connect("activate", self.open_first)
        col.pack_start(self.search, False, False, 0)

        tabs = Gtk.Box(spacing=26)
        tabs.set_halign(Gtk.Align.CENTER)
        self.tab_btns = {}
        for key, label in (("folders", "Folders"), ("az", "A–Z")):
            b = Gtk.Button(label=label)
            b.get_style_context().add_class("v-flat")
            b.get_child().get_style_context().add_class("lp-tab")
            b.connect("clicked", lambda _b, k=key: self.set_mode(k))
            tabs.pack_start(b, False, False, 0)
            self.tab_btns[key] = b
        # Style: change how All Apps looks right here, in every mode (Simple style or Desk style)
        sb = Gtk.Button(label="Style \u25BE")
        sb.get_style_context().add_class("v-flat")
        sb.get_child().get_style_context().add_class("lp-tab")
        sb.connect("button-release-event", lambda w, e: (self.style_menu(e), True)[1])
        tabs.pack_start(sb, False, False, 0)
        col.pack_start(tabs, False, False, 0)

        # a small inline question (folder name), because a separate window would open behind All Apps
        self.prompt = Gtk.Box(spacing=8)
        self.prompt.set_halign(Gtk.Align.CENTER)
        self.prompt_label = Gtk.Label()
        self.prompt_label.get_style_context().add_class("lp-title")
        self.prompt_entry = Gtk.Entry()
        self.prompt_entry.get_style_context().add_class("v-entry")
        self.prompt_entry.set_size_request(240, -1)
        self.prompt_entry.connect("activate", lambda *_: self.prompt_done(True))
        ok, cancel = Gtk.Button(label="Done"), Gtk.Button(label="Cancel")
        ok.get_style_context().add_class("v-btn")
        ok.connect("clicked", lambda *_: self.prompt_done(True))
        cancel.connect("clicked", lambda *_: self.prompt_done(False))
        for w in (self.prompt_label, self.prompt_entry, ok, cancel):
            self.prompt.pack_start(w, False, False, 0)
        self.prompt.set_no_show_all(True)
        self.prompt_fn = None
        col.pack_start(self.prompt, False, False, 0)

        self.head = Gtk.Label(xalign=0.5)
        self.head.get_style_context().add_class("lp-head")
        col.pack_start(self.head, False, False, 0)
        # folder tools, the launcher's: Back, colour, add apps, rename (inside a folder) or New folder (on the folders page)
        self.ftools = Gtk.Box(spacing=10)
        self.ftools.set_halign(Gtk.Align.CENTER)
        self.ftools.set_no_show_all(True)
        col.pack_start(self.ftools, False, False, 0)
        # the launcher's swipe-down panel: your recent apps, light blue, above the folders
        self.recent = Gtk.Box(spacing=18)
        self.recent.set_halign(Gtk.Align.CENTER)
        self.recent.set_no_show_all(True)
        col.pack_start(self.recent, False, False, 0)

        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.grid = Gtk.FlowBox()
        # a centred grid of laptop-sized cells (like the phone's folders), not cells stretched across the screen
        self.grid.set_valign(Gtk.Align.START)
        self.grid.set_halign(Gtk.Align.CENTER)
        self.grid.set_homogeneous(True)
        self.grid.set_max_children_per_line(6)
        self.grid.set_min_children_per_line(3)
        self.grid.set_row_spacing(30)
        self.grid.set_column_spacing(40)
        self.grid.set_margin_top(28)
        self.grid.set_selection_mode(Gtk.SelectionMode.NONE)
        scroll.add(self.grid)
        col.pack_start(scroll, True, True, 0)
        self.render()
        self.show_all()
        if not HOME:
            self.search.grab_focus()
        C.on_message(sock, lambda _m: Gtk.main_quit())

    def paint_bg(self, w, cr):
        import cairo
        cr.set_operator(cairo.OPERATOR_SOURCE)
        if self.home:
            # the home screen shows the wallpaper itself (not the PC desktop's widgets under it), softly darkened
            a = w.get_allocation()
            k = max(1, w.get_scale_factor())
            if getattr(self, "_wall", None) is None or self._wall_size != (a.width, a.height):
                self._wall, self._wall_size = None, (a.width, a.height)
                t = C.theme()
                wp = C.settings().get("wallpaper") or t.get("wallpaper", "dusk")
                f = C.wallpaper_file(wp) if not wp.startswith("#") else ""
                if f and not os.path.exists(f):
                    f = C.wallpaper_file(t.get("wallpaper", "dusk"))
                try:
                    from gi.repository import GdkPixbuf
                    pb = GdkPixbuf.Pixbuf.new_from_file(f)
                    sc = max(a.width * k / pb.get_width(), a.height * k / pb.get_height())
                    pb = pb.scale_simple(int(pb.get_width() * sc), int(pb.get_height() * sc), GdkPixbuf.InterpType.BILINEAR)
                    self._wall = pb
                except Exception:
                    self._wall = False
            if self._wall:
                cr.save()
                cr.scale(1 / k, 1 / k)
                Gdk.cairo_set_source_pixbuf(cr, self._wall, (a.width * k - self._wall.get_width()) / 2,
                                            (a.height * k - self._wall.get_height()) / 2)
                cr.paint()
                cr.restore()
                cr.set_operator(cairo.OPERATOR_OVER)
        dim = self.dim if not self.home or self._wall else self.dim[:3] + (1.0,)
        cr.set_source_rgba(*dim)
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)
        return False

    # ---------------------------------------------------------- views
    def set_mode(self, m):
        self.mode_changed = GLib.get_monotonic_time()
        self.mode, self.folder = m, None
        self.render()

    def cell(self, label, pix, on_click, on_menu=None):
        ev = Gtk.EventBox()
        ev.set_visible_window(False)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        tile = Gtk.Box()
        tile.get_style_context().add_class("v-tile")
        tile.set_size_request(round(ICON * C.icon_scale()) + 22, round(ICON * C.icon_scale()) + 22)
        tile.set_halign(Gtk.Align.CENTER)
        img = Gtk.Image.new_from_pixbuf(pix) if pix else Gtk.Image()
        img.set_hexpand(True)
        tile.add(img)
        name = Gtk.Label(label=label)
        name.set_ellipsize(Pango.EllipsizeMode.END)
        name.set_max_width_chars(16)
        name.get_style_context().add_class("lp-title")
        box.pack_start(tile, False, False, 0)
        box.pack_start(name, False, False, 0)
        ev.add(box)

        def click(_w, e):
            if e.button == 3 and on_menu:
                on_menu(e)
            elif e.button == 1:
                on_click()
            return True
        ev.connect("button-release-event", click)
        C.touch_right_click(ev, "button-release-event")
        return ev

    def folder_cell(self, name, apps):
        color = C.folder_color(name)
        ev = Gtk.EventBox()
        ev.set_visible_window(False)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        # a large glass folder, as on the VELTHON launcher, with up to nine of its apps inside
        side = round(FOLDER * C.icon_scale())
        frame = Gtk.Grid(row_spacing=6, column_spacing=6, row_homogeneous=True, column_homogeneous=True)
        frame.get_style_context().add_class("lp-folder")
        if color != "theme":
            css = Gtk.CssProvider()
            css.load_from_data(f".lp-folder {{ background: {C.with_alpha(color, 0.26)}; border-color: {C.with_alpha(color, 0.60)}; }}".encode())
            frame.get_style_context().add_provider(css, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)  # above the theme's own folder style
        frame.set_size_request(side, side)
        frame.set_halign(Gtk.Align.CENTER)
        per = 2 if len(apps) <= 4 else 3
        mini = max(18, (side - 28 - 6 * (per - 1)) // per)
        for i, a in enumerate(apps[:per * per]):
            im = Gtk.Image.new_from_pixbuf(C.icon(a, round(mini / C.icon_scale())))
            frame.attach(im, i % per, i // per, 1, 1)
        lab = Gtk.Label(label=name)
        lab.get_style_context().add_class("lp-title")
        box.pack_start(frame, False, False, 0)
        box.pack_start(lab, False, False, 0)
        ev.add(box)
        ev.connect("button-release-event", lambda _w, e: self.folder_menu(name, e) if e.button == 3 else self.open_folder(name))
        C.touch_right_click(ev, "button-release-event")
        return ev

    def fill_recent(self, show):
        for c in self.recent.get_children():
            self.recent.remove(c)
        apps = C.recent_apps(8) if show else []
        self.recent.set_visible(bool(apps))
        if not apps:
            return
        lab = Gtk.Label(label="Recent")
        lab.get_style_context().add_class("lp-recent")
        lab.set_valign(Gtk.Align.CENTER)
        self.recent.pack_start(lab, False, False, 0)
        for a in apps:
            b = Gtk.Button()
            b.get_style_context().add_class("v-flat")
            b.add(Gtk.Image.new_from_pixbuf(C.icon(a, 40)))
            b.set_tooltip_text(None)
            b.connect("clicked", lambda _b, a=a: self.open(a))
            self.recent.pack_start(b, False, False, 0)
        self.recent.show_all()

    def vip_cell(self):
        """VIP: the launcher's gold folder with a star — your favourite apps."""
        ev = Gtk.EventBox()
        ev.set_visible_window(False)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        side = round(FOLDER * C.icon_scale())
        frame = Gtk.Overlay()
        grid = Gtk.Grid(row_spacing=6, column_spacing=6, row_homogeneous=True, column_homogeneous=True)
        grid.get_style_context().add_class("lp-folder")
        grid.get_style_context().add_class("lp-vip")
        grid.set_size_request(side, side)
        apps = C.vip_apps()
        if apps:
            per = 2 if len(apps) <= 4 else 3
            mini = max(18, (side - 28 - 6 * (per - 1)) // per)
            for i, a in enumerate(apps[:per * per]):
                grid.attach(Gtk.Image.new_from_pixbuf(C.icon(a, round(mini / C.icon_scale()))), i % per, i // per, 1, 1)
        else:
            star = Gtk.Label(label="★")
            star.get_style_context().add_class("lp-star-big")
            star.set_hexpand(True)
            star.set_vexpand(True)
            grid.attach(star, 0, 0, 1, 1)
        frame.add(grid)
        badge = Gtk.Label(label="★")
        badge.get_style_context().add_class("lp-badge")
        badge.set_halign(Gtk.Align.END)
        badge.set_valign(Gtk.Align.START)
        frame.add_overlay(badge)
        frame.set_halign(Gtk.Align.CENTER)
        lab = Gtk.Label(label="VIP")
        lab.get_style_context().add_class("lp-title")
        box.pack_start(frame, False, False, 0)
        box.pack_start(lab, False, False, 0)
        ev.add(box)
        ev.connect("button-release-event", lambda *_: self.open_folder("VIP") if apps else self.toast_vip())
        return ev

    def toast_vip(self):
        self.head.set_text("Right-click any app and choose \u201cAdd to VIP \u2605\u201d")
        self.head.show()
        return True

    def start_pick(self, name):
        self.picking, self.folder = name, None
        self.search.set_text("")
        self.render()
        self.search.set_placeholder_text(f"Search apps to add to {name}")
        self.search.grab_focus()

    def plus_pixbuf(self, size):
        """A big "+" tile in the folder's own colour."""
        col = C.folder_color(self.folder or "") if self.folder else "theme"
        col = C.theme()["accent"] if col == "theme" else col
        px = round(size * C.icon_scale())
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{px}" height="{px}" viewBox="0 0 48 48">'
               f'<rect x="3" y="3" width="42" height="42" rx="13" fill="{col}" fill-opacity="0.18" stroke="{col}" '
               f'stroke-opacity="0.8" stroke-width="1.4" stroke-dasharray="4 3"/>'
               f'<path d="M24 15v18M15 24h18" stroke="{col}" stroke-width="3" stroke-linecap="round"/></svg>')
        from gi.repository import GdkPixbuf
        ld = GdkPixbuf.PixbufLoader.new_with_type("svg")
        ld.write(svg.encode())
        ld.close()
        return ld.get_pixbuf()

    def pick_toggle(self, a):
        if C.folder_for(a) == self.picking:
            auto = C.auto_folder(a)                          # untick: back to where VELTHON sorts it
            C.move_app_to_folder(a, C.settings().get("folder_renames", {}).get(auto, auto))
        else:
            C.move_app_to_folder(a, self.picking)
        self.render()

    def open_folder(self, name):
        self.folder = name
        self.render()
        return True

    def render(self):
        self.mode_changed = GLib.get_monotonic_time()   # a click that re-drew the page never counts as a click outside
        for c in self.grid.get_children():
            self.grid.remove(c)
        self.grid.set_max_children_per_line(6)
        for k, b in self.tab_btns.items():
            ctx = b.get_child().get_style_context()
            (ctx.add_class if k == self.mode and not self.search.get_text() else ctx.remove_class)("on")
        q = self.search.get_text().strip().lower()
        self.head.set_text(self.folder or "")
        self.head.set_visible(bool(self.folder))
        self.fill_tools(q)
        self.fill_recent(not (q or self.mode == "az" or self.folder or getattr(self, "picking", None)))
        if getattr(self, "picking", None):
            self.head.set_text(f"Add apps to {self.picking}  \u00b7  click apps to tick them, Esc when done")
            self.head.set_visible(True)
        if q or self.mode == "az" or self.folder or getattr(self, "picking", None):
            apps = self.apps
            if getattr(self, "picking", None):
                pass                                   # every app, ticked when it is in the folder
            elif self.folder == "VIP":
                apps = C.vip_apps()
            elif self.folder == "Work":
                apps = C.work_apps()
            elif self.folder:
                apps = [a for a in apps if C.folder_for(a) == self.folder]
            if q:
                apps = [a for a in apps if q in a.get_display_name().lower() or q in (a.get_keywords() and " ".join(a.get_keywords()).lower() or "")
                        or q in (a.get_description() or "").lower()]
            self.shown = apps
            plus_for = self.folder if (self.folder and self.folder not in ("VIP", "Work") and not q
                                       and not getattr(self, "picking", None)) else None
            for a in apps:
                if getattr(self, "picking", None):        # the launcher's "Add apps": tick the apps for this folder
                    mark = "\u2713 " if C.folder_for(a) == self.picking else ""
                    self.grid.add(self.cell(mark + a.get_display_name(), C.icon(a, ICON), lambda a=a: self.pick_toggle(a)))
                else:
                    self.grid.add(self.cell(a.get_display_name(), C.icon(a, ICON), lambda a=a: self.open(a), lambda e, a=a: self.app_menu(a, e)))
            if plus_for:
                # "+" at the end of the folder: add more apps — search for them right away
                self.grid.add(self.cell("Add apps", self.plus_pixbuf(ICON), lambda n=plus_for: self.start_pick(n)))
        else:
            groups = {}
            for a in self.apps:
                groups.setdefault(C.folder_for(a), []).append(a)
            self.shown = []
            self.order = C.folder_order(list(groups))
            self.grid.add(self.vip_cell())        # VIP first, as on the launcher
            for name in self.order:
                self.grid.add(self.folder_cell(name, groups[name]))
        n = len(self.grid.get_children())
        self.grid.set_max_children_per_line(max(1, min(6, n)))   # a short row is centred, not pushed to the left
        self.grid.show_all()

    # ---------------------------------------------------------- actions
    def tool(self, label, fn):
        b = Gtk.Button(label=label)
        b.get_style_context().add_class("v-flat")
        b.get_style_context().add_class("lp-tool")
        b.connect("clicked", lambda *_: fn())
        self.ftools.pack_start(b, False, False, 0)
        return b

    def fill_tools(self, q):
        for c in self.ftools.get_children():
            self.ftools.remove(c)
        picking = getattr(self, "picking", None)
        if picking:
            self.tool("\u2713  Done", lambda: self.end_pick())
        elif self.folder:
            self.tool("\u2039  Back", lambda: self.back())
            if self.folder not in ("VIP", "Work"):
                name = self.folder
                self.tool("+  Add apps", lambda: self.start_pick(name))
                self.tool("Rename", lambda: self.ask("Rename " + name, name, lambda v: (C.rename_folder(name, v), self.open_folder(v))))
                cur = C.folder_color(name)
                for code, label in C.FOLDER_COLORS:
                    dot = C.theme()["accent"] if code == "theme" else code
                    b = Gtk.Button()
                    b.get_style_context().add_class("lp-dot")
                    if code == cur:
                        b.get_style_context().add_class("on")
                    prov = Gtk.CssProvider()
                    prov.load_from_data(f"button {{ background: {dot}; }}".encode())
                    b.get_style_context().add_provider(prov, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)
                    b.connect("clicked", lambda _b, c=code: (self.set_colour(name, c)))
                    self.ftools.pack_start(b, False, False, 0)
        elif self.mode == "folders" and not q:
            self.tool("+  New folder", lambda: self.ask("New folder", "", lambda v: v and self.start_pick(v)))
        self.ftools.set_visible(bool(self.ftools.get_children()))
        self.ftools.show_all()

    def style_menu(self, e):
        m = Gtk.Menu()
        s = C.settings()

        def item(label, on, fn):
            mi = Gtk.MenuItem(label=("\u2713  " if on else "     ") + label)
            mi.connect("activate", lambda *_: fn())
            m.append(mi)

        def head(text):
            mi = Gtk.MenuItem(label=text)
            mi.set_sensitive(False)
            m.append(mi)
        head("Style")
        item("Simple style \u2014 folders and pages", s.get("apps_view", "phone") == "phone",
             lambda: self.restyle(apps_view="phone", apps_view_own="phone"))
        item("Desk style \u2014 menu above the taskbar", s.get("apps_view") == "windows",
             lambda: self.restyle(apps_view="windows", apps_view_own="windows"))
        m.show_all()
        m.popup_at_pointer(e)
        self._menu = m

    def restyle(self, **kw):
        C.save(**kw)
        # reopen in the chosen look
        subprocess.Popen(["sh", "-c", "sleep 0.4; velthon-launchpad"], start_new_session=True)
        Gtk.main_quit()

    def back(self):
        self.folder = None
        self.search.set_text("")
        self.render()

    def end_pick(self):
        self.folder, self.picking = self.picking, None
        self.search.set_placeholder_text("")
        self.render()

    def open(self, a):
        C.launch(a)
        Gtk.main_quit()

    def open_first(self, *_):
        if getattr(self, "shown", None):
            self.open(self.shown[0])

    def app_menu(self, a, e):
        m = Gtk.Menu()
        pins = C.settings()["dock_pins"]
        aid = C.app_id(a)

        def add(label, fn):
            mi = Gtk.MenuItem(label=label)
            mi.connect("activate", lambda *_: fn())
            m.append(mi)
        add("Open", lambda: self.open(a))
        add("Remove from VIP" if C.is_vip(a) else "Add to VIP  \u2605", lambda: (C.toggle_vip(a), self.render()))
        add("Add to desktop", lambda: (C.add_to_desktop(a), self.toast_msg(a.get_display_name() + " is on the desktop.")))
        if aid in pins:
            add("Remove from Dock", lambda: C.save(dock_pins=[p for p in pins if p != aid]))
        else:
            add("Add to Dock", lambda: C.save(dock_pins=pins + [aid]))
        here = C.folder_for(a)
        sub = Gtk.Menu()
        names = C.folder_order({C.folder_for(x) for x in self.apps})
        for n in names:
            if n != here:
                mi = Gtk.MenuItem(label=n)
                mi.connect("activate", lambda *_, n=n: self.move_app(a, n))
                sub.append(mi)
        sub.append(Gtk.SeparatorMenuItem())
        mi = Gtk.MenuItem(label="New folder…")
        mi.connect("activate", lambda *_: self.ask("New folder for " + a.get_display_name(), "", lambda v: self.move_app(a, v)))
        sub.append(mi)
        mv = Gtk.MenuItem(label="Move to folder")
        mv.set_submenu(sub)
        m.append(mv)
        add("Hide from All Apps", lambda: (C.hide_app(a), self.apps.remove(a) if a in self.apps else None, self.render()))
        from velthon import uninstall
        if uninstall.how(a):
            m.append(Gtk.SeparatorMenuItem())
            add("Uninstall…", lambda: (subprocess.Popen(["velthon-uninstall", aid], start_new_session=True), Gtk.main_quit()))
        m.show_all()
        m.popup_at_pointer(e)
        self._menu = m                 # held, so the menu stays open

    def toast_msg(self, text):
        try:
            subprocess.Popen(["notify-send", "-a", "VELTHON", "-t", "2500", text])
        except Exception:
            pass

    # ---------------------------------------------------------- your own folders
    def move_app(self, a, folder):
        folder = folder.strip()
        if folder:
            C.move_app_to_folder(a, folder)
            self.render()

    def folder_menu(self, name, e):
        m = Gtk.Menu()

        def add(label, fn, markup=False):
            mi = Gtk.MenuItem(label="")
            (mi.get_child().set_markup if markup else mi.get_child().set_text)(label)
            mi.connect("activate", lambda *_: fn())
            m.append(mi)
            return mi
        add("Open", lambda: self.open_folder(name))
        add("Add apps…", lambda: self.start_pick(name))
        add("Rename…", lambda: self.ask("Rename " + name, name, lambda v: (C.rename_folder(name, v), self.render())))
        colours = Gtk.Menu()
        cur = C.folder_color(name)
        for code, label in C.FOLDER_COLORS:
            dot = C.theme()["accent"] if code == "theme" else code
            mi = Gtk.MenuItem(label="")
            mi.get_child().set_markup(f"<span foreground='{dot}'>●</span>  {label}{'  ✓' if code == cur else ''}")
            mi.connect("activate", lambda *_, c=code: self.set_colour(name, c))
            colours.append(mi)
        ci = Gtk.MenuItem(label="Colour")
        ci.set_submenu(colours)
        m.append(ci)
        i = self.order.index(name) if name in self.order else -1
        if i > 0:
            add("Move left", lambda: self.reorder(name, -1))
        if 0 <= i < len(self.order) - 1:
            add("Move right", lambda: self.reorder(name, 1))
        m.append(Gtk.SeparatorMenuItem())
        if name in C.FOLDER_ORDER:
            add("Reset to how VELTHON sorts it", lambda: (C.remove_folder(name), self.render()))
        else:
            add("Remove folder (apps go back to their own folders)", lambda: (C.remove_folder(name), self.render()))
        m.show_all()
        m.popup_at_pointer(e)
        return True

    def set_colour(self, name, code):
        colours = dict(C.settings().get("folder_colors", {}))
        if code == "theme":
            colours.pop(name, None)
        else:
            colours[name] = code
        C.save(folder_colors=colours)
        self.render()

    def reorder(self, name, step):
        order = list(self.order)
        i = order.index(name)
        j = max(0, min(len(order) - 1, i + step))
        order[i], order[j] = order[j], order[i]
        C.save(folder_order=order)
        self.render()

    def ask(self, question, initial, fn):
        self.prompt_label.set_text(question)
        self.prompt_entry.set_text(initial)
        self.prompt_fn = fn
        self.prompt.set_no_show_all(False)
        self.prompt.show_all()
        self.prompt_entry.grab_focus()

    def prompt_done(self, ok):
        fn, self.prompt_fn = self.prompt_fn, None
        value = self.prompt_entry.get_text().strip()
        self.prompt.hide()
        self.search.grab_focus()
        if ok and fn and value:
            fn(value)

    def on_key(self, _w, e):
        if e.keyval == Gdk.KEY_Escape:
            if getattr(self, "picking", None):
                self.folder, self.picking = self.picking, None
                self.render()
            elif self.prompt.get_visible():
                self.prompt_done(False)
            elif self.search.get_text():
                self.search.set_text("")
            elif self.folder:
                self.folder = None
                self.render()
            else:
                Gtk.main_quit()
            return True
        return False

    def on_bg_click(self, root, e):
        # only a click on empty space closes All Apps: a click on a tab (Folders, A–Z), a button, the search box or
        # the scroll bar must never reach here as "outside" (A–Z used to close the whole window)
        w = Gtk.get_event_widget(e)
        while w is not None and w is not root:
            if isinstance(w, (Gtk.Button, Gtk.Entry, Gtk.Scrollbar, Gtk.Range)):
                return False
            w = w.get_parent()
        if GLib.get_monotonic_time() - getattr(self, "mode_changed", 0) < 400000:
            return False
        if e.button == 1:
            if self.folder:
                self.folder = None
                self.render()
            else:
                Gtk.main_quit()
        return False


def _borrow():
    from velthon import startmenu as SM
    for n in ("side_column", "ev_row", "fill_cal"):
        setattr(AllApps, n, getattr(SM.Start, n))
    if not hasattr(AllApps, "close_now"):
        AllApps.close_now = lambda self: Gtk.main_quit()


_borrow()


HOME = "--home" in sys.argv
if HOME:
    # the home screen never closes when an app is opened from it (it sits under the apps); tablet mode ends it
    _quit = Gtk.main_quit
    Gtk.main_quit = lambda *a: None


def main():
    # Desk style (the Start menu) on a PC; in tablet mode always the full-screen app grid, as on a tablet
    if C.settings().get("apps_view", "phone") == "windows" and "--direct" not in sys.argv and \
            not C.settings().get("tablet_active"):
        from velthon import startmenu
        return startmenu.main()
    sock = C.single_instance("launchpad-home" if HOME else "launchpad")
    if sock is None:       # already open → the running copy closes itself
        return
    AllApps(sock)
    Gtk.main()


if __name__ == "__main__":
    main()
