"""VELTHON basic apps — Notes, Calendar and Clock — in the same look as Settings and the launcher.

velthon-notes      notes kept in ~/Documents/Notes as plain text files (also visible in Files)
velthon-calendar   month view, today highlighted, events kept in ~/.local/share/velthon/events.json
velthon-clock      world clock, alarms, timer and stopwatch (alarms ring with a notification and a sound)
"""
import calendar
import datetime as dt
import json
import os
import subprocess
import sys
import time

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk, Pango  # noqa: E402

sys.path.insert(0, "/usr/lib/velthon")
from velthon import common as C  # noqa: E402

DATA = os.path.expanduser("~/.local/share/velthon")
os.makedirs(DATA, exist_ok=True)


def load(name, default):
    try:
        return json.load(open(os.path.join(DATA, name)))
    except Exception:
        return default


def store(name, value):
    json.dump(value, open(os.path.join(DATA, name), "w"), indent=1)


def notify(title, body, sound=True):
    subprocess.Popen(["notify-send", "-a", "VELTHON", "-u", "critical", title, body])
    if sound:
        for f in ("/usr/share/sounds/freedesktop/stereo/alarm-clock-elapsed.oga", "/usr/share/sounds/freedesktop/stereo/complete.oga"):
            if os.path.exists(f):
                subprocess.Popen(["pw-play", f], stderr=subprocess.DEVNULL)
                break


class App(Gtk.Window):
    """Shared window: title bar text, theme CSS, header with the VELTHON line icon."""
    title_text, icon_name = "", ""

    def __init__(self):
        super().__init__(title=self.title_text)
        self.set_default_size(780, 520)
        self.set_icon_name(self.icon_name)
        t = self.t = C.theme()
        C.apply_css(f"""
        .ap-main {{ background: {t['bg']}; }}
        .ap-side {{ background: {t['surface']}; }}
        .ap-h1 {{ color: {t['text']}; font-size: 20px; font-weight: 400; }}
        .ap-big {{ color: {t['text']}; font-family: 'Sofia Sans Extra Condensed', Inter; font-size: 80px; }}
        .ap-mid {{ color: {t['text']}; font-size: 18px; font-weight: 400; }}
        .ap-txt {{ color: {t['text']}; font-size: 14px; }}
        .ap-sub {{ color: {t['muted']}; font-size: 12px; }}
        .ap-h2 {{ color: {t['accent']}; font-size: 11px; letter-spacing: 1px; }}
        .ap-card {{ background: {t['card']}; border: 1px solid {t['edge']}; border-radius: 10px; padding: 7px 12px; }}
        .ap-btn {{ background: {t['accent']}; color: {t['ink']}; border-radius: 12px; border: none; padding: 3px 12px; font-weight: 400; box-shadow: none; }}
        .ap-btn2 {{ background: {t['card']}; color: {t['text']}; border-radius: 12px; border: 1px solid {t['edge']}; padding: 3px 12px; box-shadow: none; }}
        .ap-day {{ color: {t['text']}; border-radius: 12px; padding: 6px; background: transparent; border: none; box-shadow: none; }}
        .ap-day:hover {{ background: alpha({t['accent']}, 0.14); }}
        .ap-day.other {{ color: alpha({t['muted']}, 0.5); }}
        .ap-day.holiday {{ color: {t['accent']}; }}
        .ap-day.today {{ background: {t['accent']}; color: {t['ink']}; font-weight: 400; }}
        .ap-day.sel {{ border: 1px solid {t['accent']}; }}
        .ap-dot {{ color: {t['accent']}; font-size: 9px; }}
        .ap-tab {{ color: {t['muted']}; background: transparent; border: none; box-shadow: none; padding: 6px 14px; border-radius: 10px; }}
        .ap-tab.on {{ color: {t['ink']}; background: {t['accent']}; }}
        /* text on gold is always dark (a general button rule made it white on pale gold) */
        .ap-btn label, .ap-btn, .ap-day.today label, .ap-day.today, .ap-tab.on label {{ color: {t['ink']}; }}
        .ap-btn2 label, .ap-tab label {{ color: inherit; }}
        .ap-day label {{ color: inherit; }}
        textview, textview text {{ background: {t['bg']}; color: {t['text']}; font-size: 13px; }}
        textview {{ padding: 18px; }}
        list {{ background: transparent; }}
        list row {{ border-radius: 10px; padding: 8px 10px; margin: 1px 8px; color: {t['text']}; }}
        list row:selected {{ background: alpha({t['accent']}, 0.22); }}
        entry {{ background: {t['card']}; color: {t['text']}; border: 1px solid {t['edge']}; border-radius: 10px; caret-color: {t['accent']}; box-shadow: none; }}
        spinbutton {{ background: {t['card']}; color: {t['text']}; border: 1px solid {t['edge']}; border-radius: 10px; }}
        """)
        self.get_style_context().add_class("ap-main")
        self.connect("destroy", Gtk.main_quit)

    def label(self, text, cls, **kw):
        l = Gtk.Label(label=text, **kw)
        l.get_style_context().add_class(cls)
        return l

    def btn(self, text, fn, primary=True):
        b = Gtk.Button(label=text)
        b.get_style_context().add_class("ap-btn" if primary else "ap-btn2")
        b.connect("clicked", lambda *_: fn())
        return b

    def header(self, box, title, vicon):
        h = Gtk.Box(spacing=12)
        h.pack_start(Gtk.Image.new_from_pixbuf(C.vicon_pixbuf(vicon, 22, C.icon_color())), False, False, 0)
        h.pack_start(self.label(title, "ap-h1", xalign=0), False, False, 0)
        box.pack_start(h, False, False, 0)
        return h


# ------------------------------------------------------------------------------ Notes
class Notes(App):
    title_text, icon_name = "Notes", "accessories-text-editor"
    DIR = os.path.expanduser("~/Documents/Notes")

    def __init__(self):
        super().__init__()
        os.makedirs(self.DIR, exist_ok=True)
        self.current = None
        root = Gtk.Box()
        self.add(root)
        side = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        side.get_style_context().add_class("ap-side")
        side.set_size_request(250, -1)
        side.set_border_width(14)
        self.header(side, "Notes", "Notes")
        self.search = Gtk.SearchEntry(placeholder_text="Search notes")
        self.search.connect("search-changed", lambda *_: self.fill())
        side.pack_start(self.search, False, False, 0)
        self.list = Gtk.ListBox()
        self.list.connect("row-selected", self.open_row)
        sc = Gtk.ScrolledWindow()
        sc.add(self.list)
        side.pack_start(sc, True, True, 0)
        bar = Gtk.Box(spacing=8)
        bar.pack_start(self.btn("New note", self.new), True, True, 0)
        bar.pack_start(self.btn("Delete", self.delete, False), False, False, 0)
        side.pack_start(bar, False, False, 0)
        root.pack_start(side, False, False, 0)
        self.view = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR)
        self.view.get_buffer().connect("changed", self.changed)
        sc2 = Gtk.ScrolledWindow()
        sc2.add(self.view)
        root.pack_start(sc2, True, True, 0)
        self._save = None
        self.fill()
        if not self.files():
            self.new("Welcome to Notes\n\nNotes save as you type. They live in Documents › Notes, so Files and Search find them too.")
        self.show_all()

    def files(self):
        fs = [f for f in os.listdir(self.DIR) if f.endswith(".txt")]
        return sorted(fs, key=lambda f: os.path.getmtime(os.path.join(self.DIR, f)), reverse=True)

    def fill(self, select=None):
        q = self.search.get_text().lower()
        for r in self.list.get_children():
            self.list.remove(r)
        for f in self.files():
            text = open(os.path.join(self.DIR, f), errors="ignore").read()
            if q and q not in text.lower():
                continue
            lines = [l for l in text.splitlines() if l.strip()] or ["New note"]
            r = Gtk.ListBoxRow()
            r.fname = f
            v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            t = self.label(lines[0][:60], "ap-txt", xalign=0)
            t.set_ellipsize(Pango.EllipsizeMode.END)
            v.pack_start(t, False, False, 0)
            when = dt.datetime.fromtimestamp(os.path.getmtime(os.path.join(self.DIR, f))).strftime("%b %-d, %H:%M")
            sub = self.label(f"{when}  {lines[1][:40] if len(lines) > 1 else ''}", "ap-sub", xalign=0)
            sub.set_ellipsize(Pango.EllipsizeMode.END)
            v.pack_start(sub, False, False, 0)
            r.add(v)
            self.list.add(r)
            if f == (select or self.current):
                self.list.select_row(r)
        self.list.show_all()

    def open_row(self, _l, r):
        if r is None or r.fname == self.current:
            return
        self.current = r.fname
        self._loading = True
        self.view.get_buffer().set_text(open(os.path.join(self.DIR, r.fname), errors="ignore").read())
        self._loading = False

    def new(self, text=""):
        f = time.strftime("note-%Y%m%d-%H%M%S.txt")
        open(os.path.join(self.DIR, f), "w").write(text)
        self.current = None
        self.fill(f)
        self.view.grab_focus()

    def delete(self):
        if self.current:
            os.remove(os.path.join(self.DIR, self.current))
            self.current = None
            self.view.get_buffer().set_text("")
            self.fill()

    def changed(self, buf):
        if getattr(self, "_loading", False) or not self.current:
            return
        if self._save:
            GLib.source_remove(self._save)
        self._save = GLib.timeout_add(500, self.save)

    def save(self):
        self._save = None
        b = self.view.get_buffer()
        open(os.path.join(self.DIR, self.current), "w").write(b.get_text(b.get_start_iter(), b.get_end_iter(), True))
        self.fill()
        return False


# ------------------------------------------------------------------------------ Calendar
class Calendar(App):
    title_text, icon_name = "Calendar", "x-office-calendar"

    def __init__(self):
        super().__init__()
        from velthon import calevents as CE
        self.CE = CE
        C.apply_css(CE.chip_css() + f"""
        .ap-seg {{ border-radius: 8px; padding: 2px 10px; }}
        .ap-seg.on {{ background: alpha({C.theme()['accent']}, 0.25); }}
        .ap-wcol {{ border-left: 1px solid alpha({C.theme()['text']}, 0.10); padding: 4px; }}
        """)
        self.events = load("events.json", {})
        today = dt.date.today()
        self.year, self.month, self.sel = today.year, today.month, today
        self.view = C.settings().get("calendar_view", "month")
        root = Gtk.Box()
        self.add(root)
        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        left.set_border_width(18)
        h = self.header(left, "Calendar", "Calendar")
        nav = Gtk.Box(spacing=6)
        self.seg = {}
        for k, lab in (("day", "Day"), ("week", "Week"), ("month", "Month")):
            b = self.btn(lab, lambda k=k: self.set_view(k), False)
            b.get_style_context().add_class("ap-seg")
            self.seg[k] = b
            nav.pack_start(b, False, False, 0)
        nav.pack_start(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL), False, False, 4)
        nav.pack_start(self.btn("‹", lambda: self.step(-1), False), False, False, 0)
        nav.pack_start(self.btn("Today", self.today), False, False, 0)
        nav.pack_start(self.btn("›", lambda: self.step(1), False), False, False, 0)
        h.pack_end(nav, False, False, 0)
        self.title = self.label("", "ap-mid", xalign=0)
        left.pack_start(self.title, False, False, 0)
        self.grid = Gtk.Grid(column_homogeneous=True, row_homogeneous=False, column_spacing=4, row_spacing=4)
        sc = Gtk.ScrolledWindow()
        sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sc.add(self.grid)
        left.pack_start(sc, True, True, 0)
        legend = Gtk.Box(spacing=14)
        for k in CE.ORDER:
            lb = Gtk.Box(spacing=5)
            lb.pack_start(Gtk.Image.new_from_pixbuf(CE.dot_pixbuf(k, 10)), False, False, 0)
            lb.pack_start(self.label(CE.name(k), "ap-sub"), False, False, 0)
            legend.pack_start(lb, False, False, 0)
        left.pack_start(legend, False, False, 0)
        root.pack_start(left, True, True, 0)
        right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        right.get_style_context().add_class("ap-side")
        right.set_size_request(290, -1)
        right.set_border_width(18)
        self.day_title = self.label("", "ap-mid", xalign=0)
        right.pack_start(self.day_title, False, False, 0)
        self.day_list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        right.pack_start(self.day_list, True, True, 0)
        add = Gtk.Box(spacing=6)
        self.time_e = Gtk.Entry(placeholder_text="09:00", width_chars=5)
        self.what_e = Gtk.Entry(placeholder_text="New event")
        self.what_e.connect("activate", lambda *_: self.add_event())
        add.pack_start(self.time_e, False, False, 0)
        add.pack_start(self.what_e, True, True, 0)
        right.pack_start(add, False, False, 0)
        self.status_c = Gtk.ComboBoxText()
        for k in ("busy", "tentative", "free", "away"):
            self.status_c.append(k, "Show as: " + CE.name(k))
        self.status_c.set_active_id("busy")
        right.pack_start(self.status_c, False, False, 0)
        right.pack_start(self.btn("Add event", self.add_event), False, False, 0)
        root.pack_start(right, False, False, 0)
        self.redraw()
        self.show_all()

    def set_view(self, k):
        self.view = k
        C.save(calendar_view=k)
        self.redraw()

    def step(self, d):
        if self.view == "day":
            self.pick(self.sel + dt.timedelta(days=d))
            return
        if self.view == "week":
            self.pick(self.sel + dt.timedelta(days=7 * d))
            return
        m = self.month + d
        self.year, self.month = self.year + (m - 1) // 12, (m - 1) % 12 + 1
        self.redraw()

    def today(self):
        t = dt.date.today()
        self.year, self.month, self.sel = t.year, t.month, t
        self.redraw()

    def pick(self, d):
        self.sel = d
        self.year, self.month = d.year, d.month
        self.redraw()

    def chip(self, e, full=True):
        lab = ((e["time"] or "All day") + "  " if full else (e["time"] + "\n" if e["time"] else "")) + e["title"]
        w = self.label(lab, "ap-txt", xalign=0)
        if full:
            w.set_ellipsize(Pango.EllipsizeMode.END)
        else:                                  # week columns are narrow: the title wraps instead of being cut
            w.set_line_wrap(True)
            w.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
            w.set_max_width_chars(10)
        w.get_style_context().add_class("ev-" + e["status"])
        w.set_tooltip_text(f"{e['time'] or 'All day'}  {e['title']}\n{self.CE.name(e['status'])}")
        return w

    def redraw(self):
        CE = self.CE
        for k, b in self.seg.items():
            (b.get_style_context().add_class if k == self.view else b.get_style_context().remove_class)("on")
        for c in self.grid.get_children():
            self.grid.remove(c)
        today = dt.date.today()
        if self.view == "month":
            self.title.set_text(dt.date(self.year, self.month, 1).strftime("%B %Y"))
            for i, n in enumerate(["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]):
                self.grid.attach(self.label(n, "ap-sub"), i, 0, 1, 1)
            for r, week in enumerate(calendar.Calendar(0).monthdatescalendar(self.year, self.month)):
                for c, d in enumerate(week):
                    b = Gtk.Button()
                    b.set_size_request(-1, 64)
                    v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
                    v.pack_start(Gtk.Label(label=str(d.day)), False, False, 0)
                    evs = CE.on(d)
                    dots = Gtk.Box(spacing=3)
                    dots.set_halign(Gtk.Align.CENTER)
                    for e in evs[:4]:
                        dots.pack_start(Gtk.Image.new_from_pixbuf(CE.dot_pixbuf(e["status"], 7)), False, False, 0)
                    v.pack_start(dots, False, False, 0)
                    if evs:
                        b.set_tooltip_text("\n".join(f"{e['time'] or 'All day'}  {e['title']} ({CE.name(e['status'])})" for e in evs))
                    if any(e["status"] == "holiday" for e in evs):
                        b.get_style_context().add_class("holiday")
                    b.add(v)
                    sc = b.get_style_context()
                    sc.add_class("ap-day")
                    if d.month != self.month:
                        sc.add_class("other")
                    if d == today:
                        sc.add_class("today")
                    if d == self.sel:
                        sc.add_class("sel")
                    b.connect("clicked", lambda _b, d=d: self.pick(d))
                    self.grid.attach(b, c, r + 1, 1, 1)
        elif self.view == "week":
            start = self.sel - dt.timedelta(days=self.sel.weekday())
            end = start + dt.timedelta(days=6)
            self.title.set_text(f"{start.strftime('%b %-d')} – {end.strftime('%b %-d, %Y')}")
            for i in range(7):
                d = start + dt.timedelta(days=i)
                col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
                col.get_style_context().add_class("ap-wcol")
                hb = self.btn(d.strftime("%a %-d"), lambda d=d: self.pick(d), False)
                if d == today:
                    hb.get_style_context().add_class("suggested-action")
                col.pack_start(hb, False, False, 0)
                for e in CE.on(d):
                    col.pack_start(self.chip(e, full=False), False, False, 0)
                col.set_size_request(-1, 360)
                self.grid.attach(col, i, 0, 1, 1)
        else:
            self.title.set_text(self.sel.strftime("%A, %B %-d, %Y"))
            evs = CE.on(self.sel)
            hours = sorted({e["time"][:2] for e in evs if e["time"]} | {f"{h:02d}" for h in range(8, 19)})
            row = 0
            allday = [e for e in evs if not e["time"]]
            if allday:
                self.grid.attach(self.label("All day", "ap-sub", xalign=0), 0, row, 1, 1)
                box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
                for e in allday:
                    box.pack_start(self.chip(e), False, False, 0)
                self.grid.attach(box, 1, row, 6, 1)
                row += 1
            for hh in hours:
                self.grid.attach(self.label(f"{hh}:00", "ap-sub", xalign=0), 0, row, 1, 1)
                box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
                box.set_size_request(-1, 34)
                for e in evs:
                    if e["time"][:2] == hh:
                        box.pack_start(self.chip(e), False, False, 0)
                self.grid.attach(box, 1, row, 6, 1)
                row += 1
        self.grid.show_all()
        self.day_title.set_text(self.sel.strftime("%A, %B %-d"))
        for c in self.day_list.get_children():
            self.day_list.remove(c)
        evs = CE.on(self.sel)
        if not evs:
            self.day_list.pack_start(self.label("No events", "ap-sub", xalign=0), False, False, 0)
        for e in evs:
            row = Gtk.Box(spacing=6)
            row.pack_start(self.chip(e), True, True, 0)
            if e["source"] == "VELTHON":
                x = Gtk.Button(label="×")
                x.get_style_context().add_class("v-flat")
                x.connect("clicked", lambda _b, e=e: self.remove_event(e))
                row.pack_end(x, False, False, 0)
            self.day_list.pack_start(row, False, False, 0)
        self.day_list.show_all()

    def add_event(self):
        what = self.what_e.get_text().strip()
        if not what:
            return
        self.events.setdefault(self.sel.isoformat(), []).append(
            [self.time_e.get_text().strip(), what, self.status_c.get_active_id() or "busy"])
        store("events.json", self.events)
        self.what_e.set_text("")
        self.time_e.set_text("")
        self.redraw()

    def remove_event(self, e):
        k = self.sel.isoformat()
        self.events[k] = [x for x in self.events.get(k, []) if not (x[0] == e["time"] and x[1] == e["title"])]
        store("events.json", self.events)
        self.redraw()


# ------------------------------------------------------------------------------ Clock
CITIES = [("Toronto", "America/Toronto"), ("London", "Europe/London"), ("Cairo", "Africa/Cairo"), ("Dubai", "Asia/Dubai"),
          ("Tokyo", "Asia/Tokyo"), ("Los Angeles", "America/Los_Angeles"), ("Paris", "Europe/Paris"), ("Sydney", "Australia/Sydney")]


class Clock(App):
    title_text, icon_name = "Clock", "preferences-system-time"

    def __init__(self):
        super().__init__()
        self.alarms = load("alarms.json", [])
        self.timer_end = None
        self.sw_start, self.sw_acc = None, 0.0
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        root.set_border_width(18)
        self.add(root)
        h = self.header(root, "Clock", "Clock")
        tabs = Gtk.Box(spacing=4)
        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE)
        self.tabs = {}
        for key, name in (("world", "World"), ("alarm", "Alarms"), ("timer", "Timer"), ("stop", "Stopwatch")):
            b = Gtk.Button(label=name)
            b.get_style_context().add_class("ap-tab")
            b.connect("clicked", lambda _b, k=key: self.show_tab(k))
            tabs.pack_start(b, False, False, 0)
            self.tabs[key] = b
        h.pack_end(tabs, False, False, 0)
        root.pack_start(self.stack, True, True, 0)
        self.stack.add_named(self.world_page(), "world")
        self.stack.add_named(self.alarm_page(), "alarm")
        self.stack.add_named(self.timer_page(), "timer")
        self.stack.add_named(self.stop_page(), "stop")
        self.show_all()
        self.show_tab(sys.argv[2] if len(sys.argv) > 2 else "world")
        GLib.timeout_add(200, self.tick)

    def show_tab(self, k):
        self.stack.set_visible_child_name(k)
        for key, b in self.tabs.items():
            (b.get_style_context().add_class if key == k else b.get_style_context().remove_class)("on")

    def world_page(self):
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.big = self.label("", "ap-big")
        self.date = self.label("", "ap-sub")
        v.pack_start(self.big, False, False, 0)
        v.pack_start(self.date, False, False, 0)
        g = Gtk.FlowBox(max_children_per_line=4, selection_mode=Gtk.SelectionMode.NONE, column_spacing=8, row_spacing=8)
        self.city_labels = []
        for name, tz in CITIES:
            c = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            c.get_style_context().add_class("ap-card")
            c.pack_start(self.label(name, "ap-sub", xalign=0), False, False, 0)
            t = self.label("", "ap-mid", xalign=0)
            c.pack_start(t, False, False, 0)
            g.add(c)
            self.city_labels.append((tz, t))
        v.pack_start(g, False, False, 8)
        return v

    def alarm_page(self):
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        add = Gtk.Box(spacing=8)
        self.ah = Gtk.SpinButton.new_with_range(0, 23, 1)
        self.am = Gtk.SpinButton.new_with_range(0, 59, 1)
        self.ah.set_value(7)
        self.alabel = Gtk.Entry(placeholder_text="Label")
        add.pack_start(self.ah, False, False, 0)
        add.pack_start(self.label(":", "ap-mid"), False, False, 0)
        add.pack_start(self.am, False, False, 0)
        add.pack_start(self.alabel, True, True, 0)
        add.pack_start(self.btn("Add alarm", self.add_alarm), False, False, 0)
        v.pack_start(add, False, False, 0)
        self.alist = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        v.pack_start(self.alist, True, True, 0)
        v.pack_start(self.label("Alarms ring while VELTHON is on. Keep the laptop awake for early alarms.", "ap-sub", xalign=0), False, False, 0)
        self.draw_alarms()
        return v

    def draw_alarms(self):
        for c in self.alist.get_children():
            self.alist.remove(c)
        for i, a in enumerate(sorted(self.alarms, key=lambda a: a["t"])):
            r = Gtk.Box(spacing=12)
            r.get_style_context().add_class("ap-card")
            r.pack_start(self.label(a["t"], "ap-mid"), False, False, 0)
            r.pack_start(self.label(a.get("label") or "Alarm", "ap-txt", xalign=0), True, True, 0)
            s = Gtk.Switch(active=a.get("on", True))
            s.connect("notify::active", lambda w, _p, a=a: (a.update(on=w.get_active()), store("alarms.json", self.alarms)))
            r.pack_end(s, False, False, 0)
            x = Gtk.Button(label="×")
            x.get_style_context().add_class("v-flat")
            x.connect("clicked", lambda _b, a=a: (self.alarms.remove(a), store("alarms.json", self.alarms), self.draw_alarms()))
            r.pack_end(x, False, False, 0)
            self.alist.pack_start(r, False, False, 0)
        self.alist.show_all()

    def add_alarm(self):
        self.alarms.append({"t": f"{int(self.ah.get_value()):02d}:{int(self.am.get_value()):02d}", "label": self.alabel.get_text(), "on": True})
        store("alarms.json", self.alarms)
        self.alabel.set_text("")
        self.draw_alarms()

    def timer_page(self):
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.tlabel = self.label("05:00", "ap-big")
        v.pack_start(self.tlabel, False, False, 0)
        row = Gtk.Box(spacing=8, halign=Gtk.Align.CENTER)
        for m in (1, 3, 5, 10, 15, 30):
            row.pack_start(self.btn(f"{m} min", lambda m=m: self.start_timer(m * 60), False), False, False, 0)
        v.pack_start(row, False, False, 0)
        v.pack_start(self.btn("Cancel", lambda: self.start_timer(0), False), False, False, 0)
        return v

    def start_timer(self, secs):
        self.timer_end = time.monotonic() + secs if secs else None
        self.tlabel.set_text(f"{secs // 60:02d}:{secs % 60:02d}" if secs else "00:00")

    def stop_page(self):
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.slabel = self.label("00:00.0", "ap-big")
        v.pack_start(self.slabel, False, False, 0)
        row = Gtk.Box(spacing=8, halign=Gtk.Align.CENTER)
        row.pack_start(self.btn("Start / Pause", self.toggle_sw), False, False, 0)
        row.pack_start(self.btn("Lap", self.lap, False), False, False, 0)
        row.pack_start(self.btn("Reset", self.reset_sw, False), False, False, 0)
        v.pack_start(row, False, False, 0)
        self.laps = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        v.pack_start(self.laps, True, True, 0)
        return v

    def sw_value(self):
        return self.sw_acc + (time.monotonic() - self.sw_start if self.sw_start else 0)

    def toggle_sw(self):
        if self.sw_start:
            self.sw_acc, self.sw_start = self.sw_value(), None
        else:
            self.sw_start = time.monotonic()

    def lap(self):
        n = len(self.laps.get_children()) + 1
        self.laps.pack_start(self.label(f"Lap {n}   {self.fmt(self.sw_value())}", "ap-txt", xalign=0.5), False, False, 0)
        self.laps.show_all()

    def reset_sw(self):
        self.sw_start, self.sw_acc = None, 0.0
        for c in self.laps.get_children():
            self.laps.remove(c)

    @staticmethod
    def fmt(s):
        return f"{int(s // 60):02d}:{s % 60:04.1f}"

    def tick(self):
        now = dt.datetime.now()
        self.big.set_text(now.strftime("%H:%M"))
        self.date.set_text(now.strftime("%A, %B %-d"))
        try:
            from zoneinfo import ZoneInfo
            for tz, lab in self.city_labels:
                lab.set_text(dt.datetime.now(ZoneInfo(tz)).strftime("%H:%M"))
        except Exception:
            pass
        hm = now.strftime("%H:%M")
        for a in self.alarms:
            if a.get("on", True) and a["t"] == hm and a.get("rang") != now.strftime("%Y-%m-%d %H:%M"):
                a["rang"] = now.strftime("%Y-%m-%d %H:%M")
                store("alarms.json", self.alarms)
                notify("Alarm " + a["t"], a.get("label") or "Alarm")
        if self.timer_end:
            left = max(0, self.timer_end - time.monotonic())
            self.tlabel.set_text(f"{int(left // 60):02d}:{int(left % 60):02d}")
            if left <= 0:
                self.timer_end = None
                notify("Timer", "Time is up")
        self.slabel.set_text(self.fmt(self.sw_value()))
        return True


def main():
    which = sys.argv[1] if len(sys.argv) > 1 else "notes"
    GLib.set_prgname("velthon-" + which)
    global _lock
    _lock = C.single_instance(which)
    if not _lock:
        return
    {"notes": Notes, "calendar": Calendar, "clock": Clock}[which]()
    Gtk.main()


if __name__ == "__main__":
    main()
