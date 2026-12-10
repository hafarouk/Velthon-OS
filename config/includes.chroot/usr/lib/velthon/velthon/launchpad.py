"""VELTHON Launchpad — every app, sorted into automatic folders (same classification as the phone), or A–Z.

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

ICON = 48  # scaled by Settings › Icon size inside C.icon


class Launchpad(Gtk.Window):
    def __init__(self, sock):
        super().__init__()
        self.set_app_paintable(True)
        vis = self.get_screen().get_rgba_visual()
        if vis:
            self.set_visual(vis)
        GtkLayerShell.init_for_window(self)
        GtkLayerShell.set_namespace(self, "velthon-launchpad")
        GtkLayerShell.set_layer(self, GtkLayerShell.Layer.OVERLAY)
        GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.EXCLUSIVE)
        for e in (GtkLayerShell.Edge.TOP, GtkLayerShell.Edge.BOTTOM, GtkLayerShell.Edge.LEFT, GtkLayerShell.Edge.RIGHT):
            GtkLayerShell.set_anchor(self, e, True)
        GtkLayerShell.set_exclusive_zone(self, -1)
        t = C.theme()
        C.apply_css(f"""
        window, window.background {{ background-color: transparent; }}
        .lp-title {{ color: {t['text']}; font-size: 12px; }}
        .lp-tab {{ color: {t['muted']}; font-size: 13px; padding: 6px 4px; border-bottom: 3px solid transparent; }}
        .lp-tab.on {{ color: {t['text']}; border-bottom-color: {t['accent']}; }}
        .lp-folder {{ background: {t['card']}; border: 1px solid {t['edge']}; border-radius: 30%; padding: 8px; }}
        .lp-head {{ color: {t['text']}; font-size: 21px; }}
        flowboxchild {{ border-radius: 18px; padding: 8px; }}
        flowboxchild:hover, flowboxchild:selected {{ background: alpha({t['accent']}, 0.14); }}
        """)
        self.dim = (0, 0, 0, 0.82) if t["dark"] else (0.965, 0.945, 0.902, 0.93)
        self.connect("draw", self.paint_bg)
        self.apps = C.all_apps()
        self.mode = "folders"
        self.folder = None
        self.connect("key-press-event", self.on_key)
        root = Gtk.EventBox()
        root.set_visible_window(False)
        root.connect("button-release-event", self.on_bg_click)
        self.add(root)
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        col.set_margin_top(48)
        col.set_margin_bottom(30)
        col.set_margin_start(60)
        col.set_margin_end(60)
        root.add(col)

        self.search = Gtk.Entry()
        self.search.set_placeholder_text("Search apps")
        self.search.get_style_context().add_class("v-entry")
        self.search.set_halign(Gtk.Align.CENTER)
        self.search.set_size_request(380, -1)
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
        col.pack_start(tabs, False, False, 0)

        self.head = Gtk.Label(xalign=0.5)
        self.head.get_style_context().add_class("lp-head")
        col.pack_start(self.head, False, False, 0)

        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.grid = Gtk.FlowBox()
        self.grid.set_valign(Gtk.Align.START)
        self.grid.set_homogeneous(True)
        self.grid.set_max_children_per_line(8)
        self.grid.set_min_children_per_line(4)
        self.grid.set_row_spacing(10)
        self.grid.set_column_spacing(10)
        self.grid.set_selection_mode(Gtk.SelectionMode.NONE)
        scroll.add(self.grid)
        col.pack_start(scroll, True, True, 0)
        self.render()
        self.show_all()
        self.search.grab_focus()
        C.on_message(sock, lambda _m: Gtk.main_quit())

    def paint_bg(self, _w, cr):
        import cairo
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_rgba(*self.dim)
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)
        return False

    # ---------------------------------------------------------- views
    def set_mode(self, m):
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
        name.set_max_width_chars(14)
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
        return ev

    def folder_cell(self, name, apps):
        ev = Gtk.EventBox()
        ev.set_visible_window(False)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        # a folder is exactly the size of an app tile, with four tiny previews inside
        side = round(ICON * C.icon_scale()) + 22
        frame = Gtk.Grid(row_spacing=3, column_spacing=3, row_homogeneous=True, column_homogeneous=True)
        frame.get_style_context().add_class("lp-folder")
        frame.set_size_request(side, side)
        frame.set_halign(Gtk.Align.CENTER)
        mini = max(14, (side - 22) // 2)
        for i, a in enumerate(apps[:4]):
            im = Gtk.Image.new_from_pixbuf(C.icon(a, round(mini / C.icon_scale())))
            frame.attach(im, i % 2, i // 2, 1, 1)
        lab = Gtk.Label(label=name)
        lab.get_style_context().add_class("lp-title")
        box.pack_start(frame, False, False, 0)
        box.pack_start(lab, False, False, 0)
        ev.add(box)
        ev.connect("button-release-event", lambda *_: self.open_folder(name))
        return ev

    def open_folder(self, name):
        self.folder = name
        self.render()
        return True

    def render(self):
        for c in self.grid.get_children():
            self.grid.remove(c)
        for k, b in self.tab_btns.items():
            ctx = b.get_child().get_style_context()
            (ctx.add_class if k == self.mode and not self.search.get_text() else ctx.remove_class)("on")
        q = self.search.get_text().strip().lower()
        self.head.set_text(self.folder or "")
        self.head.set_visible(bool(self.folder))
        if q or self.mode == "az" or self.folder:
            apps = self.apps
            if self.folder:
                apps = [a for a in apps if C.folder_for(a) == self.folder]
            if q:
                apps = [a for a in apps if q in a.get_display_name().lower() or q in (a.get_keywords() and " ".join(a.get_keywords()).lower() or "")
                        or q in (a.get_description() or "").lower()]
            self.shown = apps
            for a in apps:
                self.grid.add(self.cell(a.get_display_name(), C.icon(a, ICON), lambda a=a: self.open(a), lambda e, a=a: self.app_menu(a, e)))
        else:
            groups = {}
            for a in self.apps:
                groups.setdefault(C.folder_for(a), []).append(a)
            self.shown = []
            for name in C.FOLDER_ORDER:
                if groups.get(name):
                    self.grid.add(self.folder_cell(name, groups[name]))
        self.grid.show_all()

    # ---------------------------------------------------------- actions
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
        if aid in pins:
            add("Remove from Dock", lambda: C.save(dock_pins=[p for p in pins if p != aid]))
        else:
            add("Add to Dock", lambda: C.save(dock_pins=pins + [aid]))
        if C.folder_for(a) == "Android":
            pkg = aid.split(".", 1)[1] if "." in aid else aid
            add("Uninstall", lambda: (subprocess.Popen(["waydroid", "app", "remove", pkg]), Gtk.main_quit()))
        m.show_all()
        m.popup_at_pointer(e)

    def on_key(self, _w, e):
        if e.keyval == Gdk.KEY_Escape:
            if self.search.get_text():
                self.search.set_text("")
            elif self.folder:
                self.folder = None
                self.render()
            else:
                Gtk.main_quit()
            return True
        return False

    def on_bg_click(self, _w, e):
        if e.button == 1:
            if self.folder:
                self.folder = None
                self.render()
            else:
                Gtk.main_quit()
        return False


def main():
    sock = C.single_instance("launchpad")
    if sock is None:       # already open → the running copy closes itself
        return
    Launchpad(sock)
    Gtk.main()


if __name__ == "__main__":
    main()
