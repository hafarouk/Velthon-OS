"""More VELTHON apps in the same look as Notes, Calendar and Clock (issue #8).

velthon-calculator   everyday calculator: keypad and keyboard, history, copy the result
velthon-recorder     voice recorder: records the microphone to ~/Music/Recordings (FLAC), plays and deletes recordings
velthon-help         help and tips: keyboard shortcuts, installing apps, updates, privacy, where things are
"""
import ast
import datetime as dt
import operator
import os
import subprocess
import sys
import time

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, Gio, GLib, Gtk, Pango  # noqa: E402

sys.path.insert(0, "/usr/lib/velthon")
from velthon import common as C  # noqa: E402
from velthon.apps import App, load, store  # noqa: E402


# ------------------------------------------------------------------------------ Calculator
_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
        ast.Mod: operator.mod, ast.Pow: operator.pow, ast.USub: operator.neg, ast.UAdd: operator.pos}


def calc(expr):
    """Numbers, + - × ÷ %, powers and brackets only; anything else is an error (never Python's eval)."""
    expr = expr.replace("×", "*").replace("÷", "/").replace("−", "-").replace(",", "").replace("^", "**")

    def ev(n):
        if isinstance(n, ast.Expression):
            return ev(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return n.value
        if isinstance(n, ast.BinOp) and type(n.op) in _OPS:
            a, b = ev(n.left), ev(n.right)
            if isinstance(n.op, ast.Pow) and abs(b) > 1000:
                raise ValueError("too big")
            return _OPS[type(n.op)](a, b)
        if isinstance(n, ast.UnaryOp) and type(n.op) in _OPS:
            return _OPS[type(n.op)](ev(n.operand))
        raise ValueError("not a sum")
    return ev(ast.parse(expr.strip(), mode="eval"))


def fmt_num(v):
    if isinstance(v, float):
        if v != v or v in (float("inf"), float("-inf")):
            raise ValueError("not a number")
        if not (v.is_integer() and abs(v) < 1e15):
            return f"{v:.12g}"
        v = int(v)
    return f"{v:,}"


class Calculator(App):
    title_text, icon_name = "Calculator", "accessories-calculator"
    KEYS = [["C", "⌫", "%", "÷"], ["7", "8", "9", "×"], ["4", "5", "6", "−"], ["1", "2", "3", "+"], ["±", "0", ".", "="]]

    def __init__(self):
        super().__init__()
        self.set_default_size(360, 560)
        t = self.t
        C.apply_css(f"""
        .ca-expr {{ color: {t['muted']}; font-size: 16px; }}
        .ca-res {{ color: {t['text']}; font-size: 44px; font-weight: 300; }}
        .ca-key {{ background: {t['card']}; color: {t['text']}; border: 1px solid {t['edge']}; border-radius: 16px; font-size: 20px; box-shadow: none; }}
        .ca-key:hover {{ background: alpha({t['accent']}, 0.12); }}
        .ca-op {{ color: {t['accent']}; font-weight: 600; }}
        .ca-eq {{ background: {t['accent']}; color: {t['ink']}; font-weight: 700; border: none; }}
        """)
        self.expr, self.just = "", False
        self.history = load("calculator.json", [])
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        for m in ("top", "bottom", "start", "end"):
            getattr(outer, f"set_margin_{m}")(18)
        self.header(outer, "Calculator", "Calc")
        self.hist = Gtk.Label(label=self.last_history(), xalign=1)
        self.hist.get_style_context().add_class("ap-sub")
        self.hist.set_ellipsize(Pango.EllipsizeMode.START)
        self.show_expr = self.label("", "ca-expr", xalign=1)
        self.show_res = self.label("0", "ca-res", xalign=1)
        self.show_res.set_ellipsize(Pango.EllipsizeMode.START)
        for w in (self.hist, self.show_expr, self.show_res):
            outer.pack_start(w, False, False, 0)
        grid = Gtk.Grid(row_spacing=10, column_spacing=10, row_homogeneous=True, column_homogeneous=True)
        for r, row in enumerate(self.KEYS):
            for c, k in enumerate(row):
                b = Gtk.Button(label=k)
                sc = b.get_style_context(); sc.add_class("ca-key")
                if k in "÷×−+%":
                    sc.add_class("ca-op")
                if k == "=":
                    sc.add_class("ca-eq")
                b.set_size_request(64, 56)
                b.connect("clicked", lambda _b, k=k: self.press(k))
                grid.attach(b, c, r, 1, 1)
        outer.pack_start(grid, True, True, 6)
        copy = self.btn("Copy result", self.copy, primary=False)
        copy.set_halign(Gtk.Align.END)
        outer.pack_start(copy, False, False, 0)
        self.add(outer)
        self.connect("key-press-event", self.on_key)
        self.show_all()

    def last_history(self):
        return "   ".join(self.history[-3:])

    def update(self, res=None):
        self.show_expr.set_text(self.expr)
        if res is not None:
            self.show_res.set_text(res)
        elif self.expr:
            try:
                self.show_res.set_text(fmt_num(calc(self.expr.rstrip("÷×−+%.") or "0")))
            except Exception:
                pass
        else:
            self.show_res.set_text("0")

    def press(self, k):
        if k == "C":
            self.expr = ""; self.update(); return
        if k == "⌫":
            self.expr = self.expr[:-1]; self.update(); return
        if k == "=":
            if not self.expr:
                return
            try:
                r = fmt_num(calc(self.expr))
            except ZeroDivisionError:
                self.update("Can't divide by zero"); return
            except Exception:
                self.update("Check the sum"); return
            self.history = (self.history + [f"{self.expr} = {r}"])[-50:]
            store("calculator.json", self.history)
            self.hist.set_text(self.last_history())
            self.expr, self.just = r.replace(",", ""), True
            self.show_expr.set_text(""); self.show_res.set_text(r)
            return
        if k == "±":
            self.expr = self.expr[1:] if self.expr.startswith("−") else "−" + self.expr
            self.update(); return
        if k == "%":
            try:
                self.expr = str(calc(self.expr) / 100) if self.expr else ""
            except Exception:
                pass
            self.update(); return
        if self.just and k not in "÷×−+":
            self.expr = ""
        self.just = False
        if k in "÷×−+" and self.expr[-1:] in "÷×−+":
            self.expr = self.expr[:-1]
        self.expr += k
        self.update()

    def on_key(self, _w, ev):
        name = Gdk.keyval_name(ev.keyval) or ""
        ch = chr(Gdk.keyval_to_unicode(ev.keyval)) if Gdk.keyval_to_unicode(ev.keyval) else ""
        if ev.state & Gdk.ModifierType.CONTROL_MASK and name.lower() == "c":
            self.copy(); return True
        m = {"Return": "=", "KP_Enter": "=", "BackSpace": "⌫", "Escape": "C", "Delete": "C"}
        k = m.get(name) or {"*": "×", "/": "÷", "-": "−", "+": "+", "=": "=", ",": ".", ".": ".", "%": "%",
                            "(": "(", ")": ")"}.get(ch) or (ch if ch.isdigit() else None)
        if k in ("(", ")"):
            self.expr += k; self.update(); return True
        if k:
            self.press(k); return True
        return False

    def copy(self):
        Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(self.show_res.get_text().replace(",", ""), -1)


# ------------------------------------------------------------------------------ Voice Recorder
class Recorder(App):
    title_text, icon_name = "Voice Recorder", "audio-input-microphone"
    DIR = os.path.expanduser("~/Music/Recordings")

    def __init__(self):
        super().__init__()
        self.set_default_size(460, 560)
        os.makedirs(self.DIR, exist_ok=True)
        t = self.t
        C.apply_css(f"""
        .rc-time {{ color: {t['text']}; font-family: 'Roboto Condensed', Inter; font-size: 56px; font-weight: 700; }}
        .rc-rec {{ background: #E5484D; color: #FFFFFF; border-radius: 40px; border: none; box-shadow: none; min-width: 80px; min-height: 80px; font-weight: 700; }}
        .rc-rec.on {{ background: {t['card']}; color: #E5484D; border: 2px solid #E5484D; }}
        .rc-dot {{ color: #E5484D; font-size: 13px; }}
        """)
        self.proc, self.play, self.t0, self.file = None, None, 0, None
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        for m in ("top", "bottom", "start", "end"):
            getattr(outer, f"set_margin_{m}")(20)
        self.header(outer, "Voice Recorder", "Record")
        self.clock = self.label("00:00", "rc-time")
        self.state = self.label("Ready to record", "ap-sub")
        outer.pack_start(self.clock, False, False, 8)
        outer.pack_start(self.state, False, False, 0)
        self.rec = Gtk.Button(label="Record")
        self.rec.get_style_context().add_class("rc-rec")
        self.rec.set_halign(Gtk.Align.CENTER)
        self.rec.connect("clicked", lambda *_: self.toggle())
        outer.pack_start(self.rec, False, False, 10)
        outer.pack_start(self.label("RECORDINGS", "ap-h2", xalign=0), False, False, 4)
        self.list = Gtk.ListBox()
        sw = Gtk.ScrolledWindow(); sw.add(self.list)
        outer.pack_start(sw, True, True, 0)
        self.add(outer)
        self.refresh()
        self.connect("destroy", lambda *_: self.stop_all())
        GLib.timeout_add(250, self.tick)
        self.show_all()

    def recordings(self):
        fs = [f for f in os.listdir(self.DIR) if f.lower().endswith((".flac", ".wav", ".ogg", ".oga"))]
        return sorted(fs, key=lambda f: os.path.getmtime(os.path.join(self.DIR, f)), reverse=True)

    def refresh(self):
        for c in self.list.get_children():
            self.list.remove(c)
        fs = self.recordings()
        if not fs:
            row = Gtk.ListBoxRow(); row.add(self.label("Your recordings appear here, in Music › Recordings.", "ap-sub", xalign=0))
            self.list.add(row)
        for f in fs:
            p = os.path.join(self.DIR, f)
            row = Gtk.ListBoxRow()
            h = Gtk.Box(spacing=10)
            v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            name = self.label(os.path.splitext(f)[0], "ap-txt", xalign=0)
            name.set_ellipsize(Pango.EllipsizeMode.END)
            v.pack_start(name, False, False, 0)
            v.pack_start(self.label(time.strftime("%b %-d, %H:%M", time.localtime(os.path.getmtime(p)))
                                    + f"  ·  {os.path.getsize(p) // 1024} KB", "ap-sub", xalign=0), False, False, 0)
            h.pack_start(v, True, True, 0)
            h.pack_start(self.btn("Play", lambda p=p: self.play_file(p), primary=False), False, False, 0)
            h.pack_start(self.btn("Delete", lambda p=p: self.delete(p), primary=False), False, False, 0)
            row.add(h)
            self.list.add(row)
        self.list.show_all()

    def toggle(self):
        if self.proc:
            self.proc.terminate()
            try:
                self.proc.wait(3)
            except Exception:
                self.proc.kill()
            self.proc = None
            self.rec.set_label("Record"); self.rec.get_style_context().remove_class("on")
            self.state.set_text(f"Saved as {os.path.basename(self.file)}")
            self.refresh()
            return
        self.stop_play()
        self.file = os.path.join(self.DIR, "Recording " + dt.datetime.now().strftime("%Y-%m-%d %H.%M.%S") + ".flac")
        try:
            self.proc = subprocess.Popen(["pw-record", "--channels", "1", self.file], stderr=subprocess.PIPE)
        except FileNotFoundError:
            self.state.set_text("Recording needs PipeWire, which isn't running."); return
        self.t0 = time.monotonic()
        self.rec.set_label("Stop"); self.rec.get_style_context().add_class("on")
        self.state.set_text("● Recording from the microphone")

    def tick(self):
        if self.proc:
            if self.proc.poll() is not None:
                err = (self.proc.stderr.read() or b"").decode(errors="replace").strip().splitlines()
                self.proc = None
                self.rec.set_label("Record"); self.rec.get_style_context().remove_class("on")
                self.state.set_text("No microphone found." if not err else "Recording stopped: " + err[-1][:80])
                return True
            s = int(time.monotonic() - self.t0)
            self.clock.set_text(f"{s // 60:02d}:{s % 60:02d}")
        if self.play and self.play.poll() is not None:
            self.play = None
            if not self.proc:
                self.state.set_text("Ready to record")
        return True

    def play_file(self, p):
        self.stop_play()
        self.play = subprocess.Popen(["pw-play", p], stderr=subprocess.DEVNULL)
        self.state.set_text(f"Playing {os.path.splitext(os.path.basename(p))[0]}")

    def stop_play(self):
        if self.play and self.play.poll() is None:
            self.play.terminate()
        self.play = None

    def delete(self, p):
        self.stop_play()
        try:
            Gio.File.new_for_path(p).trash(None)          # to the Trash, so it can be brought back
        except Exception:
            os.remove(p)
        self.refresh()

    def stop_all(self):
        self.stop_play()
        if self.proc:
            self.proc.terminate()


# ------------------------------------------------------------------------------ Help and tips
TIPS = [
    ("Keyboard shortcuts", "Keypad", [
        ("Super + Space", "Search apps, files and settings"),
        ("Super + A", "All Apps"),
        ("Super + W", "Overview of your open windows and Spaces"),
        ("Super + E", "Files"),
        ("Super + ,", "Settings"),
        ("Super + N", "Notifications and the Control Center"),
        ("Super + L", "Lock the screen"),
        ("Super + Q  or  Alt + F4", "Close the window"),
        ("Super + ← / →", "Put the window on the left or right half"),
        ("Super + ↑ / ↓", "Make the window full size, or hide it"),
        ("Alt + Tab", "Switch windows"),
        ("Print  or  Super + Shift + 3", "Screenshot of the whole screen"),
        ("Super + Shift + 4", "Screenshot of an area"),
        ("Super + Shift + 5", "Record the screen"),
        ("F11", "Full screen"),
    ]),
    ("Installing apps", "Store", [
        ("VELTHON Store", "Search Debian, Flathub, F-Droid and the Windows open catalogue from one place."),
        ("Files you downloaded", "Open an .exe, .msi, .apk, .xapk, .deb, .flatpakref or AppImage and the Installer guides you."),
        ("Websites as apps", "Store › Added by you › Website as an app gives a site its own window and icon."),
        ("Removing apps", "Store › Added by you removes what you added. Android apps: right-click in All Apps › Uninstall."),
    ]),
    ("Updates and safety", "Battery", [
        ("Software updates", "Settings › Software updates installs security fixes and VELTHON's own updates."),
        ("Programs from outside the Store", "VELTHON asks before opening them the first time."),
        ("Restore points", "Get System restore points in the Store to go back after a bad change."),
    ]),
    ("Your desktop", "Spaces", [
        ("The clock", "Settings › Appearance › Desktop changes its style, or turns the status and next event off."),
        ("Folders", "In All Apps, right-click an app › Move to folder. Right-click a folder to rename it, colour it or move it."),
        ("Icon design", "Settings › Appearance › Icon design: VELTHON Line or VELTHON Tiles."),
        ("Light mode", "Settings › Appearance › Effects › Reduced saves battery on older laptops."),
    ]),
    ("Privacy", "Vault", [
        ("Weather", "The desktop asks two services for your town and its weather. Settings › Appearance › Weather turns it off."),
        ("Microphone and camera", "Apps ask before they use them. Voice Recorder only records while the red button shows Stop."),
        ("No tracking", "VELTHON has no VELTHON account and collects no usage data. Store searches go to the stores you search."),
    ]),
]


class Help(App):
    title_text, icon_name = "Help and tips", "help-browser"

    def __init__(self, start=None):
        super().__init__()
        self.set_default_size(820, 560)
        t = self.t
        C.apply_css(f"""
        .hp-key {{ color: {t['text']}; background: {t['card']}; border: 1px solid {t['edge']}; border-radius: 8px; padding: 3px 9px; font-weight: 600; font-size: 12px; }}
        """)
        box = Gtk.Box()
        side = Gtk.ListBox(); side.get_style_context().add_class("ap-side"); side.set_size_request(220, -1)
        self.stack = Gtk.Stack(); self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        for title, icon, items in TIPS:
            row = Gtk.ListBoxRow(); row.name = title
            h = Gtk.Box(spacing=10)
            h.pack_start(Gtk.Image.new_from_pixbuf(C.vicon_pixbuf(icon, 18, C.icon_color())), False, False, 0)
            h.pack_start(self.label(title, "ap-txt", xalign=0), False, False, 0)
            row.add(h); side.add(row)
            page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
            for m in ("top", "bottom", "start", "end"):
                getattr(page, f"set_margin_{m}")(24)
            self.header(page, title, icon)
            for k, v in items:
                r = Gtk.Box(spacing=14)
                kl = self.label(k, "hp-key" if title == "Keyboard shortcuts" else "ap-mid", xalign=0)
                if title != "Keyboard shortcuts":
                    kl.get_style_context().remove_class("ap-mid"); kl.get_style_context().add_class("ap-txt")
                    kl.set_markup(f"<b>{GLib.markup_escape_text(k)}</b>")
                kl.set_halign(Gtk.Align.START); kl.set_valign(Gtk.Align.START)
                cell = Gtk.Box(); cell.set_size_request(230 if title == "Keyboard shortcuts" else 200, -1)
                cell.pack_start(kl, False, False, 0)
                r.pack_start(cell, False, False, 0)
                vl = self.label(v, "ap-txt", xalign=0); vl.set_line_wrap(True)
                r.pack_start(vl, True, True, 0)
                page.pack_start(r, False, False, 0)
            sw = Gtk.ScrolledWindow(); sw.add(page)
            self.stack.add_named(sw, title)
        side.connect("row-selected", lambda _l, r: r and self.stack.set_visible_child_name(r.name))
        box.pack_start(side, False, False, 0)
        box.pack_start(self.stack, True, True, 0)
        self.add(box)
        self.show_all()
        names = [t[0] for t in TIPS]
        i = next((n for n, x in enumerate(names) if start and x.lower().startswith(start.lower())), 0)
        side.select_row(side.get_row_at_index(i))


def main():
    which = sys.argv[1] if len(sys.argv) > 1 else "calculator"
    GLib.set_prgname("velthon-" + which)
    lock = C.single_instance(which)
    if not lock:
        return
    if which == "help":
        Help(sys.argv[2] if len(sys.argv) > 2 else None)
    else:
        {"calculator": Calculator, "recorder": Recorder}[which]()
    Gtk.main()


if __name__ == "__main__":
    main()
