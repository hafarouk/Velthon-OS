"""Folders and files on the desktop (the Desktop folder), down the right-hand side of the screen.

Right-click the desktop for New folder; double-click an item to open it; right-click an item to open, rename or
move it to the Trash. Files and folders dropped on the desktop from Files are moved into the Desktop folder."""
import os
import subprocess

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, Gio, GLib, Gtk, Pango  # noqa: E402

from velthon import common as C  # noqa: E402

TILE = 64


def desktop_dir():
    d = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DESKTOP)
    if not d or os.path.realpath(d) == os.path.realpath(os.path.expanduser("~")):
        d = os.path.expanduser("~/Desktop")
    os.makedirs(d, exist_ok=True)
    return d


class TrashItem(Gtk.EventBox):
    """The Trash on the desktop. Drop anything on it from Files or the desktop; double-click to open it; right-click
    to empty it. While it holds something it shows how many and gives a little wiggle now and then (and right after
    you drop something), so you know it needs emptying."""
    SIZE = 34

    def __init__(self):
        super().__init__()
        self.set_visible_window(False)
        # the trash can is drawn in its own little window, which took the clicks; with the click area on top,
        # double-click opens the Trash and right-click offers Open / Empty Trash
        self.set_above_child(True)
        self.count = 0
        self.wiggle_t0 = 0.0
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        box.get_style_context().add_class("dk-item")
        box.set_size_request(96, -1)
        self.area = Gtk.DrawingArea()
        self.area.set_size_request(TILE, TILE)
        self.area.set_halign(Gtk.Align.CENTER)
        self.area.connect("draw", self.draw)
        self.name = Gtk.Label(label="Trash")
        self.name.get_style_context().add_class("dk-name")
        box.pack_start(self.area, False, False, 0)
        box.pack_start(self.name, False, False, 0)
        self.add(box)
        self.drag_dest_set(Gtk.DestDefaults.ALL, [Gtk.TargetEntry.new("text/uri-list", 0, 0)], Gdk.DragAction.MOVE | Gdk.DragAction.COPY)
        self.connect("drag-data-received", lambda w, ctx, x, y, data, info, t: self.receive(data.get_uris() or []))
        self.connect("drag-motion", lambda *_: (self.wiggle(), False)[1])
        self.connect("button-press-event", self.on_click)
        C.touch_right_click(self)
        self.set_tooltip_text("Trash: drop files here; double-click to open, right-click to empty")
        self.mons = []
        tf = os.path.expanduser("~/.local/share/Trash/files")
        os.makedirs(tf, exist_ok=True)
        for f in (Gio.File.new_for_path(tf), Gio.File.new_for_uri("trash:///")):
            try:
                m = f.monitor_directory(Gio.FileMonitorFlags.NONE, None)
                m.connect("changed", lambda *_: GLib.timeout_add(300, self.update))
                self.mons.append(m)
            except Exception:
                pass
        self.update()
        GLib.timeout_add_seconds(20, lambda: (self.update(), True)[1])
        GLib.timeout_add_seconds(45, self.nudge)

    def items(self):
        """What's in the Trash: your own Trash folder, counted directly (it doesn't need any helper running), or the
        system's count when that is bigger (Trash on other drives)."""
        n = 0
        try:
            n = len(os.listdir(os.path.expanduser("~/.local/share/Trash/files")))
        except OSError:
            pass
        try:
            info = Gio.File.new_for_uri("trash:///").query_info("trash::item-count", Gio.FileQueryInfoFlags.NONE, None)
            n = max(n, int(info.get_attribute_uint32("trash::item-count")))
        except Exception:
            pass
        return n

    def update(self):
        n = self.items()
        if n > self.count:
            self.wiggle()
        self.count = n
        self.name.set_text("Trash" if not n else f"Trash ({n})")
        self.area.queue_draw()
        return False

    def nudge(self):
        if self.count:
            self.wiggle()
        return True

    def wiggle(self):
        import time
        self.wiggle_t0 = time.time()

        def step():
            self.area.queue_draw()
            return time.time() - self.wiggle_t0 < 1.3
        GLib.timeout_add(33, step)

    def draw(self, w, cr):
        """A trash can drawn on its own (no tile): lid, body and ribs in the theme's colours; paper sticking out and a
        count when it holds something; a little wiggle now and then."""
        import math
        import time
        W, H = w.get_allocated_width(), w.get_allocated_height()
        acc = Gdk.RGBA()
        acc.parse(C.theme()["accent"])
        t = time.time() - self.wiggle_t0
        ang = math.sin(t * 22) * 0.16 * max(0.0, 1 - t / 1.3) if t < 1.3 else 0.0
        cr.save()
        cr.translate(W / 2, H * 0.62)
        cr.rotate(ang)
        bw, bh = W * 0.46, H * 0.50            # body
        top = -bh * 0.55
        # soft shadow so it reads on any wallpaper
        cr.set_source_rgba(0, 0, 0, 0.35)
        cr.move_to(-bw / 2 + 2, top + 2)
        cr.line_to(bw / 2 + 2, top + 2)
        cr.line_to(bw * 0.40 + 2, top + bh + 2)
        cr.line_to(-bw * 0.40 + 2, top + bh + 2)
        cr.close_path()
        cr.fill()
        if self.count:                          # paper sticking out of the top
            cr.set_source_rgba(1, 1, 1, 0.92)
            for dx, dy, rot in ((-bw * 0.18, -6, -0.25), (bw * 0.05, -9, 0.1), (bw * 0.22, -5, 0.35)):
                cr.save()
                cr.translate(dx, top + dy)
                cr.rotate(rot)
                cr.rectangle(-5, -9, 10, 13)
                cr.fill()
                cr.restore()
        cr.set_source_rgba(acc.red, acc.green, acc.blue, 1)
        cr.set_line_width(2.4)
        cr.set_line_join(1)
        cr.set_line_cap(1)
        cr.move_to(-bw / 2, top)                # body
        cr.line_to(-bw * 0.40, top + bh)
        cr.line_to(bw * 0.40, top + bh)
        cr.line_to(bw / 2, top)
        cr.stroke()
        for x in (-bw * 0.16, 0, bw * 0.16):    # ribs
            cr.move_to(x, top + bh * 0.22)
            cr.line_to(x * 0.9, top + bh * 0.82)
            cr.stroke()
        lid_lift = 5 if self.count else 0       # the lid sits a little open when it's full
        cr.move_to(-bw * 0.62, top - 4 - lid_lift)
        cr.line_to(bw * 0.62, top - 4 - lid_lift * 0.4)
        cr.stroke()
        cr.move_to(-bw * 0.14, top - 4 - lid_lift * 0.8)
        cr.line_to(-bw * 0.14, top - 9 - lid_lift * 0.8)
        cr.line_to(bw * 0.14, top - 9 - lid_lift * 0.6)
        cr.line_to(bw * 0.14, top - 4 - lid_lift * 0.6)
        cr.stroke()
        cr.restore()
        if self.count:                          # how many, in a gold badge
            txt = str(self.count) if self.count < 100 else "99+"
            cr.select_font_face("Inter", 0, 0)
            cr.set_font_size(11)
            ext = cr.text_extents(txt)
            bw2 = max(18, ext.width + 10)
            x0, y0 = W - bw2 - 6, 4
            cr.new_sub_path()
            cr.arc(x0 + 9, y0 + 9, 9, math.pi / 2, 3 * math.pi / 2)
            cr.arc(x0 + bw2 - 9, y0 + 9, 9, -math.pi / 2, math.pi / 2)
            cr.close_path()
            cr.set_source_rgba(acc.red, acc.green, acc.blue, 1)
            cr.fill()
            ink = Gdk.RGBA()
            ink.parse(C.theme()["ink"])
            cr.set_source_rgba(ink.red, ink.green, ink.blue, 1)
            cr.move_to(x0 + (bw2 - ext.width) / 2 - ext.x_bearing, y0 + 9 - ext.height / 2 - ext.y_bearing)
            cr.show_text(txt)
        return False

    def receive(self, uris):
        for u in uris:
            try:
                Gio.File.new_for_uri(u).trash(None)
            except Exception:
                f = Gio.File.new_for_uri(u).get_path()
                if f:
                    subprocess.run(["gio", "trash", f])
        self.wiggle()
        GLib.timeout_add(400, self.update)

    def on_click(self, _w, e):
        if e.button == 1 and e.type == Gdk.EventType.BUTTON_PRESS:
            return False                 # a single click: nothing to do (and a drag may start)
        if e.button == 1 and e.type == Gdk.EventType._2BUTTON_PRESS:
            subprocess.Popen(["thunar", "trash:///"], start_new_session=True)
        elif e.button == 3:
            m = Gtk.Menu()
            for label, fn, ok in (("Open", lambda *_: subprocess.Popen(["thunar", "trash:///"], start_new_session=True), True),
                                  ("Empty Trash…", lambda *_: self.empty(), bool(self.count))):
                it = Gtk.MenuItem(label=label)
                it.set_sensitive(ok)
                it.connect("activate", fn)
                m.append(it)
            m.show_all()
            m.popup_at_pointer(e)
        return True

    def empty(self):
        d = Gtk.MessageDialog(message_type=Gtk.MessageType.WARNING, buttons=Gtk.ButtonsType.NONE,
                              text=f"Empty the Trash ({self.count} item{'s' if self.count != 1 else ''})?")
        d.format_secondary_text("They are deleted for good.")
        d.add_button("Cancel", Gtk.ResponseType.CANCEL)
        d.add_button("Empty", Gtk.ResponseType.OK).get_style_context().add_class("destructive-action")
        d.set_position(Gtk.WindowPosition.CENTER)
        if d.run() == Gtk.ResponseType.OK:
            subprocess.run(["gio", "trash", "--empty"])
        d.destroy()
        GLib.timeout_add(300, self.update)


class DesktopItems(Gtk.Box):
    def __init__(self, screen_h):
        super().__init__()
        self.dir = desktop_dir()
        self.set_halign(Gtk.Align.END)
        self.set_valign(Gtk.Align.START)
        self.set_margin_top(52)
        self.set_margin_end(28)
        C.apply_css("""
        .dk-item { border-radius: 14px; padding: 6px 4px; }
        .dk-item:hover { background: rgba(255,255,255,0.10); }
        .dk-item.sel { background: rgba(255,255,255,0.10); }
        .dk-tile { background: none; border: none; }
        .dk-name { color: #FFFFFF; font-size: 13px; font-weight: 400; text-shadow: 0 1px 4px rgba(0,0,0,0.85); }
        """)
        self.flow = Gtk.FlowBox(orientation=Gtk.Orientation.VERTICAL)
        self.flow.set_selection_mode(Gtk.SelectionMode.NONE)
        self.flow.set_max_children_per_line(max(2, (screen_h - 52 - 130) // 112))   # rows that fit above the Dock
        self.flow.set_row_spacing(4)
        self.flow.set_column_spacing(4)
        self.flow.set_homogeneous(True)
        self.pack_start(self.flow, False, False, 0)
        self.selected = None
        self.mon = Gio.File.new_for_path(self.dir).monitor_directory(Gio.FileMonitorFlags.WATCH_MOVES, None)
        self.mon.connect("changed", lambda *_: GLib.timeout_add(250, self.refresh_once))
        self._pending = False
        self.refresh()

    def refresh_once(self):
        self.refresh()
        return False

    def entries(self):
        try:
            names = [n for n in os.listdir(self.dir) if not n.startswith(".")]
        except OSError:
            return []
        full = [os.path.join(self.dir, n) for n in names]
        return sorted(full, key=lambda p: (not os.path.isdir(p), os.path.basename(p).lower()))

    def refresh(self):
        t = getattr(self, "trash_item", None)
        if t is not None and t.get_parent() is not None:
            t.get_parent().remove(t)                  # keep the Trash (and its watch) across refreshes
        for c in self.flow.get_children():
            self.flow.remove(c)
        if C.settings().get("desktop_trash", True):
            if getattr(self, "trash_item", None) is None:
                self.trash_item = TrashItem()
            else:
                self.trash_item.update()
            self.flow.add(self.trash_item)           # always first, top right
        for p in self.entries():
            self.flow.add(self.item(p))
        self.flow.show_all()
        self.set_visible(bool(self.flow.get_children()))

    def icon_for(self, path):
        if os.path.isdir(path):
            return C.vicon_pixbuf("Files", 48, C.icon_color())
        if path.endswith(".desktop"):
            try:
                a = Gio.DesktopAppInfo.new_from_filename(path)
                if a:
                    return C.icon(a, 48)
            except Exception:
                pass
        try:
            info = Gio.File.new_for_path(path).query_info("standard::icon", Gio.FileQueryInfoFlags.NONE, None)
            names = info.get_icon().get_names() if isinstance(info.get_icon(), Gio.ThemedIcon) else []
        except Exception:
            names = []
        for n in names:
            v = C.vicon_for(n)
            if v:
                return C.vicon_pixbuf(v, 48, C.icon_color())
        ext = os.path.splitext(path)[1].lower()
        v = ("Gallery" if ext in (".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg") else
             "Music" if ext in (".mp3", ".ogg", ".flac", ".wav", ".m4a") else
             "Play" if ext in (".mp4", ".mkv", ".webm", ".avi", ".mov") else
             "Vault" if ext in (".zip", ".tar", ".gz", ".xz", ".7z", ".rar") else
             "Android" if ext == ".apk" else "Install" if ext in (".exe", ".msi", ".deb", ".appimage") else "Document")
        return C.vicon_pixbuf(v, 48, C.icon_color())

    def item(self, path):
        ev = Gtk.EventBox()
        ev.set_visible_window(False)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        box.get_style_context().add_class("dk-item")
        box.set_size_request(96, -1)
        tile = Gtk.Box()
        tile.get_style_context().add_class("dk-tile")
        tile.set_size_request(TILE, TILE)
        tile.set_halign(Gtk.Align.CENTER)
        img = Gtk.Image.new_from_pixbuf(self.icon_for(path))
        img.set_hexpand(True)
        tile.add(img)
        name = os.path.basename(path)
        if name.endswith(".desktop"):
            try:
                name = Gio.DesktopAppInfo.new_from_filename(path).get_display_name()
            except Exception:
                pass
        lab = Gtk.Label(label=name)
        lab.set_ellipsize(Pango.EllipsizeMode.END)
        lab.set_max_width_chars(12)
        lab.set_lines(2)
        lab.set_line_wrap(True)
        lab.set_justify(Gtk.Justification.CENTER)
        lab.get_style_context().add_class("dk-name")
        box.pack_start(tile, False, False, 0)
        box.pack_start(lab, False, False, 0)
        ev.add(box)
        ev.connect("button-press-event", self.on_item, path, box)
        C.touch_right_click(ev)
        ev.drag_source_set(Gdk.ModifierType.BUTTON1_MASK, [Gtk.TargetEntry.new("text/uri-list", 0, 0)], Gdk.DragAction.MOVE | Gdk.DragAction.COPY)
        ev.drag_source_set_icon_pixbuf(self.icon_for(path))
        ev.connect("drag-data-get", lambda w, ctx, data, info, t, p=path: data.set_uris([Gio.File.new_for_path(p).get_uri()]))
        return ev

    def on_item(self, _w, e, path, box):
        if self.selected is not None:
            try:
                self.selected.get_style_context().remove_class("sel")
            except Exception:
                pass
        box.get_style_context().add_class("sel")
        self.selected = box
        if e.button == 1 and e.type == Gdk.EventType.BUTTON_PRESS:
            return False                 # let a drag begin (to the Trash, into Files…)
        if e.button == 1 and e.type == Gdk.EventType._2BUTTON_PRESS:
            self.open(path)
        elif e.button == 3:
            m = Gtk.Menu()
            for label, fn in (("Open", lambda *_: self.open(path)), ("Rename…", lambda *_: self.rename(path)),
                              ("Move to Trash", lambda *_: self.trash(path))):
                it = Gtk.MenuItem(label=label)
                it.connect("activate", fn)
                m.append(it)
            m.show_all()
            m.popup_at_pointer(e)
        return True

    # ---------------------------------------------------------- actions
    def open(self, path):
        if path.endswith(".desktop"):
            try:
                Gio.DesktopAppInfo.new_from_filename(path).launch([], None)
                return
            except Exception:
                pass
        subprocess.Popen(["xdg-open", path], start_new_session=True)

    def trash(self, path):
        try:
            Gio.File.new_for_path(path).trash(None)
        except Exception:
            subprocess.run(["gio", "trash", path])
        self.refresh()

    def ask_name(self, title, initial, button):
        d = Gtk.Dialog(title=title)
        d.set_position(Gtk.WindowPosition.CENTER)
        d.set_default_size(380, -1)
        d.add_button("Cancel", Gtk.ResponseType.CANCEL)
        ok = d.add_button(button, Gtk.ResponseType.OK)
        ok.get_style_context().add_class("suggested-action")
        d.set_default_response(Gtk.ResponseType.OK)
        area = d.get_content_area()
        area.set_border_width(16)
        area.set_spacing(10)
        area.pack_start(Gtk.Label(label=title, xalign=0), False, False, 0)
        e = Gtk.Entry(text=initial, activates_default=True)
        area.pack_start(e, False, False, 0)
        d.show_all()
        e.grab_focus()
        e.select_region(0, len(os.path.splitext(initial)[0]) if not initial.startswith(".") else -1)
        r = d.run()
        name = e.get_text().strip().replace("/", "-")
        d.destroy()
        return name if r == Gtk.ResponseType.OK and name else None

    def unique(self, base):
        p, i = os.path.join(self.dir, base), 2
        while os.path.exists(p):
            p = os.path.join(self.dir, f"{base} {i}")
            i += 1
        return p

    def new_folder(self, *_):
        name = self.ask_name("New folder", os.path.basename(self.unique("New folder")), "Create")
        if name:
            p = os.path.join(self.dir, name)
            if os.path.exists(p):
                p = self.unique(name)
            os.makedirs(p, exist_ok=True)
            self.refresh()

    def rename(self, path):
        old = os.path.basename(path)
        name = self.ask_name("Rename", old, "Rename")
        if name and name != old:
            dest = os.path.join(self.dir, name)
            if not os.path.exists(dest):
                os.rename(path, dest)
            self.refresh()

    def receive(self, uris):
        """Files dropped on the desktop are moved into the Desktop folder (kept, never replaced)."""
        for u in uris:
            try:
                src = Gio.File.new_for_uri(u)
                path = src.get_path()
                if not path or os.path.dirname(path) == self.dir:
                    continue
                dest = self.unique(os.path.basename(path))
                src.move(Gio.File.new_for_path(dest), Gio.FileCopyFlags.NONE, None, None, None)
            except Exception:
                pass
        self.refresh()


def desktop_menu(items, e):
    m = Gtk.Menu()
    refresh = getattr(items, "on_refresh", None)
    if refresh:
        it = Gtk.MenuItem(label="Refresh")
        it.connect("activate", lambda *_: refresh())
        m.append(it)
        m.append(Gtk.SeparatorMenuItem())
    for label, fn in (("New folder", items.new_folder),
                      ("Open the Desktop folder", lambda *_: subprocess.Popen(["xdg-open", items.dir], start_new_session=True)),
                      ("Change wallpaper…", lambda *_: C.run("velthon-settings", "appearance")),
                      ("Settings", lambda *_: C.run("velthon-settings")),
                      ("Sleep, restart or shut down…", lambda *_: C.run("velthon-session", "power"))):
        it = Gtk.MenuItem(label=label)
        it.connect("activate", fn)
        m.append(it)
    m.show_all()
    m.popup_at_pointer(e)
