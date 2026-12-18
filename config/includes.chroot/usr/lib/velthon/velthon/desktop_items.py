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
        .dk-item.sel { background: rgba(242,182,64,0.22); }
        .dk-tile { background: linear-gradient(to bottom, rgba(30,30,34,0.88), rgba(10,10,12,0.88));
                   border: 1px solid rgba(242,182,64,0.45); border-radius: 18px; }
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
        for c in self.flow.get_children():
            self.flow.remove(c)
        for p in self.entries():
            self.flow.add(self.item(p))
        self.flow.show_all()
        self.set_visible(bool(self.flow.get_children()))

    def icon_for(self, path):
        if os.path.isdir(path):
            return C.vicon_pixbuf("Files", 34, C.icon_color())
        if path.endswith(".desktop"):
            try:
                a = Gio.DesktopAppInfo.new_from_filename(path)
                if a:
                    return C.icon(a, 34)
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
                return C.vicon_pixbuf(v, 34, C.icon_color())
        ext = os.path.splitext(path)[1].lower()
        v = ("Gallery" if ext in (".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg") else
             "Music" if ext in (".mp3", ".ogg", ".flac", ".wav", ".m4a") else
             "Play" if ext in (".mp4", ".mkv", ".webm", ".avi", ".mov") else
             "Vault" if ext in (".zip", ".tar", ".gz", ".xz", ".7z", ".rar") else
             "Android" if ext == ".apk" else "Install" if ext in (".exe", ".msi", ".deb", ".appimage") else "Document")
        return C.vicon_pixbuf(v, 34, C.icon_color())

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
        return ev

    def on_item(self, _w, e, path, box):
        if self.selected is not None:
            try:
                self.selected.get_style_context().remove_class("sel")
            except Exception:
                pass
        box.get_style_context().add_class("sel")
        self.selected = box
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
