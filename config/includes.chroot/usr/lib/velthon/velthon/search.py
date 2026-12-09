"""VELTHON Search (Super+Space): apps, Android apps, settings, files in your home folder,
quick sums (type 12*7) and a web search — like the launcher's smart search."""
import ast
import operator
import os
import sys
import urllib.parse

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gdk, GLib, Gtk, GtkLayerShell, Pango  # noqa: E402

sys.path.insert(0, "/usr/lib/velthon")
from velthon import common as C  # noqa: E402

GLib.set_prgname("velthon-search")

SETTINGS = [
    ("Wi‑Fi", "network-wireless", "wifi"), ("Bluetooth", "bluetooth", "bluetooth"), ("Display & brightness", "video-display", "display"),
    ("Sound", "audio-volume-high", "sound"), ("Appearance & themes", "preferences-desktop-theme", "appearance"), ("Dock", "user-desktop", "dock"),
    ("Android apps", "android", "android"), ("Battery", "battery", "battery"), ("Keyboard", "input-keyboard", "keyboard"), ("About this laptop", "computer", "about"),
]

OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv, ast.Pow: operator.pow,
       ast.Mod: operator.mod, ast.USub: operator.neg, ast.UAdd: operator.pos}


def calc(text):
    """Safe arithmetic only (no code is run)."""
    t = text.replace("×", "*").replace("÷", "/").replace("^", "**").replace(",", "").strip()
    if not t or not any(ch.isdigit() for ch in t) or not any(ch in "+-*/%^" for ch in t):
        return None

    def ev(n):
        if isinstance(n, ast.Expression):
            return ev(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return n.value
        if isinstance(n, ast.BinOp) and type(n.op) in OPS:
            if isinstance(n.op, ast.Pow) and abs(ev(n.right)) > 100:
                raise ValueError
            return OPS[type(n.op)](ev(n.left), ev(n.right))
        if isinstance(n, ast.UnaryOp) and type(n.op) in OPS:
            return OPS[type(n.op)](ev(n.operand))
        raise ValueError
    try:
        v = ev(ast.parse(t, mode="eval"))
    except Exception:
        return None
    if isinstance(v, float):
        v = round(v, 10)
        v = int(v) if v.is_integer() else v
    return f"{v:,}" if isinstance(v, int) else str(v)


def find_files(q, limit=8):
    out = []
    q = q.lower()
    for root, dirs, files in os.walk(C.HOME):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d not in ("snap",)]
        if root.count(os.sep) - C.HOME.count(os.sep) > 4:
            dirs[:] = []
        for f in files:
            if q in f.lower():
                out.append(os.path.join(root, f))
                if len(out) >= limit:
                    return out
    return out


class Search(Gtk.Window):
    def __init__(self, sock):
        super().__init__()
        self.connect("draw", self.clear_bg)
        self.set_app_paintable(True)
        vis = self.get_screen().get_rgba_visual()
        if vis:
            self.set_visual(vis)
        GtkLayerShell.init_for_window(self)
        GtkLayerShell.set_namespace(self, "velthon-search")
        GtkLayerShell.set_layer(self, GtkLayerShell.Layer.OVERLAY)
        GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.EXCLUSIVE)
        GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.TOP, True)
        GtkLayerShell.set_margin(self, GtkLayerShell.Edge.TOP, 140)
        t = C.theme()
        C.apply_css(f"""
        window, window.background {{ background-color: transparent; background-image: none; }}
        .s-box {{ background: {t['glass'].replace('0.62', '0.94')}; border: 1px solid {t['edge']}; border-radius: 22px; padding: 12px; box-shadow: 0 18px 40px rgba(0,0,0,0.45); }}
        .s-entry {{ background: transparent; border: none; box-shadow: none; color: {t['text']}; font-size: 18px; caret-color: {t['accent']}; }}
        .s-sec {{ color: {t['accent']}; font-size: 11px; letter-spacing: 1px; margin: 8px 10px 2px 10px; }}
        .s-title {{ color: {t['text']}; font-size: 13px; }}
        .s-sub {{ color: {t['muted']}; font-size: 12px; }}
        list, row {{ background: transparent; }}
        row {{ border-radius: 12px; padding: 6px 8px; }}
        row:selected, row:hover {{ background: alpha({t['accent']}, 0.20); }}
        """)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        box.get_style_context().add_class("s-box")
        box.set_size_request(620, -1)
        top = Gtk.Box(spacing=10)
        top.pack_start(Gtk.Image.new_from_pixbuf(C.icon("system-search", 20, gold=True)), False, False, 6)
        self.entry = Gtk.Entry()
        self.entry.set_placeholder_text("VELTHON Search")
        self.entry.get_style_context().add_class("s-entry")
        self.entry.connect("changed", self.on_change)
        self.entry.connect("activate", lambda *_: self.activate_row(self.list.get_selected_row() or self.list.get_row_at_index(0)))
        top.pack_start(self.entry, True, True, 0)
        box.pack_start(top, False, False, 0)
        self.scroll = Gtk.ScrolledWindow()
        self.scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.scroll.set_max_content_height(430)
        self.scroll.set_propagate_natural_height(True)
        self.list = Gtk.ListBox()
        self.list.connect("row-activated", lambda _l, r: self.activate_row(r))
        self.scroll.add(self.list)
        box.pack_start(self.scroll, False, False, 0)
        self.add(box)
        self.connect("key-press-event", self.on_key)
        self.apps = C.all_apps()
        self.show_all()
        self.scroll.hide()
        C.on_message(sock, lambda _m: Gtk.main_quit())

    def clear_bg(self, _w, cr):
        import cairo
        cr.set_operator(cairo.OPERATOR_CLEAR)
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)
        return False

    def row(self, pix, title, sub, action):
        r = Gtk.ListBoxRow()
        h = Gtk.Box(spacing=12)
        h.pack_start(Gtk.Image.new_from_pixbuf(pix) if pix else Gtk.Image(), False, False, 0)
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        a = Gtk.Label(label=title, xalign=0)
        a.set_ellipsize(Pango.EllipsizeMode.MIDDLE)
        a.get_style_context().add_class("s-title")
        v.pack_start(a, False, False, 0)
        if sub:
            b = Gtk.Label(label=sub, xalign=0)
            b.set_ellipsize(Pango.EllipsizeMode.MIDDLE)
            b.get_style_context().add_class("s-sub")
            v.pack_start(b, False, False, 0)
        h.pack_start(v, True, True, 0)
        r.add(h)
        r.action = action
        return r

    def section(self, text):
        r = Gtk.ListBoxRow()
        r.set_selectable(False)
        r.set_activatable(False)
        lab = Gtk.Label(label=text.upper(), xalign=0)
        lab.get_style_context().add_class("s-sec")
        r.add(lab)
        r.action = None
        return r

    def on_change(self, *_):
        for c in self.list.get_children():
            self.list.remove(c)
        q = self.entry.get_text().strip()
        if not q:
            self.scroll.hide()
            return
        ql = q.lower()
        rows = []
        v = calc(q)
        if v is not None:
            rows.append(self.section("Calculator"))
            rows.append(self.row(C.icon("accessories-calculator", 24), f"= {v}", "Enter to copy", ("copy", v)))
        apps = [a for a in self.apps if ql in a.get_display_name().lower() or any(ql in k.lower() for k in (a.get_keywords() or []))][:6]
        if apps:
            rows.append(self.section("Apps"))
            rows += [self.row(C.icon(a, 24), a.get_display_name(), C.folder_for(a), ("app", a)) for a in apps]
        sets = [s for s in SETTINGS if ql in s[0].lower()][:4]
        if sets:
            rows.append(self.section("Settings"))
            rows += [self.row(C.icon(i, 24), n, "VELTHON Settings", ("settings", p)) for n, i, p in sets]
        if len(q) >= 3:
            files = find_files(q)
            if files:
                rows.append(self.section("Files"))
                rows += [self.row(C.icon("text-x-generic", 24, gold=False), os.path.basename(f), f.replace(C.HOME, "~"), ("file", f)) for f in files]
        rows.append(self.section("Web"))
        rows.append(self.row(C.icon("web-browser", 24), f"Search the web for “{q}”", "DuckDuckGo", ("web", q)))
        for r in rows:
            self.list.add(r)
        self.list.show_all()
        self.scroll.set_min_content_height(min(430, sum(26 if r.action is None else 50 for r in rows)))
        self.scroll.show()
        first = next((r for r in rows if r.action), None)
        if first:
            self.list.select_row(first)

    def activate_row(self, r):
        if not r or not getattr(r, "action", None):
            return
        kind, val = r.action
        if kind == "app":
            C.launch(val)
        elif kind == "settings":
            C.run("velthon-settings", val)
        elif kind == "file":
            C.run("xdg-open", val)
        elif kind == "web":
            C.run("xdg-open", "https://duckduckgo.com/?q=" + urllib.parse.quote(val))
        elif kind == "copy":
            Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(val.replace(",", ""), -1)
            Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).store()
            GLib.timeout_add(150, Gtk.main_quit)
            return
        Gtk.main_quit()

    def on_key(self, _w, e):
        if e.keyval == Gdk.KEY_Escape:
            Gtk.main_quit()
            return True
        if e.keyval in (Gdk.KEY_Down, Gdk.KEY_Up):
            rows = [r for r in self.list.get_children() if r.action]
            if not rows:
                return True
            cur = self.list.get_selected_row()
            i = rows.index(cur) if cur in rows else -1
            i = min(len(rows) - 1, i + 1) if e.keyval == Gdk.KEY_Down else max(0, i - 1)
            self.list.select_row(rows[i])
            return True
        return False


def main():
    sock = C.single_instance("search")
    if sock is None:
        return
    Search(sock)
    Gtk.main()


if __name__ == "__main__":
    main()
