"""The Today page on the desktop: a column of glass cards beside the clock.

Weather (now, high and low, the next days), Up next (calendar), an important note you pin to the desktop,
small indicators (storage, memory, updates, quiet hours) and Ask AI (the AI service you chose in Settings › AI)."""
import datetime
import json
import os
import shutil
import sys

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, GLib, Gtk, Pango  # noqa: E402

from velthon import common as C  # noqa: E402

WIDTH = 330


def _events(n=3):
    """What's next: VELTHON Calendar, your Mail & Calendar accounts and holidays (when, title)."""
    from velthon import calevents as CE
    return [(CE.when_label(d, e), e["title"]) for d, e in CE.upcoming(n)]


class Card(Gtk.EventBox):
    def __init__(self, title, icon, on_click=None):
        super().__init__()
        self.set_visible_window(False)
        self.box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.box.get_style_context().add_class("td-card")
        head = Gtk.Box(spacing=8)
        if icon:
            head.pack_start(Gtk.Image.new_from_pixbuf(C.vicon_pixbuf(icon, 16, C.theme()["accent"], style="line")), False, False, 0)
        lab = Gtk.Label(label=title.upper(), xalign=0)
        lab.get_style_context().add_class("td-head")
        head.pack_start(lab, True, True, 0)
        self.box.pack_start(head, False, False, 0)
        self.add(self.box)
        if on_click:
            self.connect("button-release-event", lambda *_: (on_click(), True)[1])


def light_wallpaper():
    """True when the desktop picture is light (Ivory, Daylight, Ocean…): cards and labels then use dark text."""
    try:
        return C.settings().get("wallpaper", "dusk") in C.LIGHT_WALLPAPERS
    except Exception:
        return False


class Today(Gtk.Box):
    def __init__(self, screen_h):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        t = C.theme()
        self.set_halign(Gtk.Align.END)
        self.set_valign(Gtk.Align.START)
        self.set_margin_top(56)
        self.set_margin_end(36)
        self.set_size_request(WIDTH, -1)
        C.apply_css(f"""
        .td-card {{ background: rgba(12,14,22,0.46); border: 1px solid rgba(255,255,255,0.12); border-radius: 18px; padding: 12px 14px; }}
        .td-head {{ color: {t['accent']}; font-size: 11px; font-weight: 400; letter-spacing: 1px; }}
        .td-big {{ color: #FFFFFF; font-size: 30px; font-weight: 300; }}
        .td-txt {{ color: rgba(255,255,255,0.92); font-size: 14px; }}
        .td-sub {{ color: rgba(255,255,255,0.62); font-size: 12px; }}
        .td-when {{ color: {t['accent']}; font-size: 13px; font-weight: 400; }}
        .td-chip {{ background: rgba(255,255,255,0.08); border-radius: 12px; padding: 6px 8px; }}
        .td-chipv {{ color: #FFFFFF; font-size: 12px; font-weight: 400; }}
        .td-ask {{ background: rgba(255,255,255,0.10); border: 1px solid alpha({t['accent']}, 0.55); border-radius: 22px; padding: 9px 14px; }}
        .td-ask label {{ color: rgba(255,255,255,0.85); font-size: 14px; }}
        """)
        if light_wallpaper():
            # a light picture behind the cards: light glass cards with dark text (never white on white)
            acc = C.readable(t["accent"], "#FFFFFF", 3.0, t)
            C.apply_css(f"""
            .td-card {{ background: rgba(255,255,255,0.68); border: 1px solid rgba(0,0,0,0.08); }}
            .td-head, .td-when {{ color: {acc}; }}
            .td-big, .td-chipv {{ color: #15130F; }}
            .td-txt {{ color: rgba(21,19,15,0.90); }}
            .td-sub {{ color: rgba(21,19,15,0.62); }}
            .td-chip {{ background: rgba(255,255,255,0.62); border: 1px solid rgba(0,0,0,0.06); }}
            .td-ask {{ background: rgba(255,255,255,0.70); }}
            .td-ask label {{ color: rgba(21,19,15,0.70); }}
            """)
        small = screen_h < 760
        # Ask AI
        ask = Gtk.Button()
        ask.get_style_context().add_class("v-flat")
        ab = Gtk.Box(spacing=10)
        ab.get_style_context().add_class("td-ask")
        ab.pack_start(Gtk.Image.new_from_pixbuf(C.vicon_pixbuf("AI", 18, t["accent"], style="line")), False, False, 0)
        self.ask_label = Gtk.Label(label="Ask AI anything…", xalign=0)
        ab.pack_start(self.ask_label, True, True, 0)
        ask.add(ab)
        ask.connect("clicked", lambda *_: C.run("velthon-ai"))
        # Weather
        # click: the full forecast on a public weather site, and the weather here fetched again right away
        self.wx = Card("Weather", "Weather", lambda: (C.open_forecast(), C.refresh_weather(self.refresh)))
        row = Gtk.Box(spacing=12)
        self.wx_temp = Gtk.Label(xalign=0)
        self.wx_temp.get_style_context().add_class("td-big")
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        col.set_valign(Gtk.Align.CENTER)
        self.wx_what, self.wx_hilo = Gtk.Label(xalign=0), Gtk.Label(xalign=0)
        self.wx_what.get_style_context().add_class("td-txt")
        self.wx_hilo.get_style_context().add_class("td-sub")
        col.pack_start(self.wx_what, False, False, 0)
        col.pack_start(self.wx_hilo, False, False, 0)
        from velthon import wxicon
        th = C.theme()

        def rgb(h):
            h = h.lstrip("#")
            return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
        self.wx_icon = wxicon.WeatherIcon(46 if not small else 34, rgb(th["text"]), rgb(th["accent"]))
        row.pack_start(self.wx_icon, False, False, 0)
        row.pack_start(self.wx_temp, False, False, 0)
        row.pack_start(col, True, True, 0)
        self.wx.box.pack_start(row, False, False, 0)
        self.wx_where = Gtk.Label(xalign=0)
        self.wx_where.get_style_context().add_class("td-sub")
        where = Gtk.Button()                       # its own click: set your city (the card opens the forecast)
        where.get_style_context().add_class("v-flat")
        where.add(self.wx_where)
        where.set_halign(Gtk.Align.START)
        where.connect("clicked", lambda *_: C.run("velthon-settings", "weather"))
        where.set_no_show_all(True)
        self.wx_where_btn = where
        self.wx.box.pack_start(where, False, False, 0)
        self.wx_days = Gtk.Box(spacing=6, homogeneous=True)
        if not small:
            self.wx.box.pack_start(self.wx_days, False, False, 0)
        # Up next
        self.ev = Card("Up next", "Calendar", lambda: C.run("velthon-calendar"))
        self.ev_list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        self.ev.box.pack_start(self.ev_list, False, False, 0)
        # Important note
        self.note = Card("Important note", "Note", self.edit_note)
        self.note_lab = Gtk.Label(xalign=0)
        self.note_lab.set_line_wrap(True)
        self.note_lab.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
        self.note_lab.set_max_width_chars(34)
        self.note_lab.set_lines(3 if small else 4)
        self.note_lab.set_ellipsize(Pango.EllipsizeMode.END)
        self.note.box.pack_start(self.note_lab, False, False, 0)
        # Indicators
        self.chips = Gtk.Box(spacing=8, homogeneous=True)
        # the cards you chose, in your order (right-click the desktop or Settings › Appearance › Today cards)
        self.extra = []
        built = {"ask": ask, "weather": self.wx, "upnext": self.ev, "note": self.note, "indicators": self.chips}
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        for key in card_list():
            w = built.get(key)
            if w is None:
                maker = {"week": WeekCard, "month": MonthCard, "todo": TodoCard, "timer": TimerCard, "world": WorldCard, "battery": BatteryCard,
                         "study": StudyCard}.get(key)
                if not maker:
                    continue
                try:
                    w = maker()
                except Exception:          # a card that fails is left out; the desktop keeps running
                    import traceback
                    sys.stderr.write(f"velthon-home: the {key} card failed:\n{traceback.format_exc()}")
                    continue
                self.extra.append(w)
            col.pack_start(w, False, False, 0)
        edit = Gtk.Button()
        edit.get_style_context().add_class("v-flat")
        el = Gtk.Label(label="\u270e  Edit cards")
        el.get_style_context().add_class("td-sub")
        edit.add(el)
        edit.set_halign(Gtk.Align.END)
        edit.connect("clicked", lambda *_: edit_cards())
        col.pack_start(edit, False, False, 0)
        sc = Gtk.ScrolledWindow()
        sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sc.set_propagate_natural_height(True)
        sc.set_max_content_height(max(300, screen_h - 56 - 110))     # keeps clear of the Dock; scrolls when there are many
        sc.add(col)
        self.pack_start(sc, False, False, 0)
        self.refresh()
        GLib.timeout_add_seconds(30, lambda: (self.refresh(), True)[1])

    def chip(self, icon, value):
        b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        b.get_style_context().add_class("td-chip")
        b.pack_start(Gtk.Image.new_from_pixbuf(C.vicon_pixbuf(icon, 18, C.theme()["accent"], style="line")), False, False, 0)
        v = Gtk.Label(label=value)
        v.get_style_context().add_class("td-chipv")
        v.set_ellipsize(Pango.EllipsizeMode.END)
        b.pack_start(v, False, False, 0)
        return b

    def refresh(self, weather=None):
        w = weather or C.weather_cached()
        if w:
            self.wx_temp.set_text(f"{w['temp']}°")
            self.wx_what.set_text(C.weather_label(w["code"]) + (f" · {w['city']}" if w.get("city") else ""))
            self.wx_icon.set_weather(w)
            # placed from the internet address only: say so, and how to fix it in one click
            self.wx_where.set_text("Not your town? Click to set your city.")
            self.wx_where.show()
            self.wx_where_btn.set_visible(bool(w.get("approx")))
            days = w.get("days") or []
            self.wx_hilo.set_text(f"High {days[0]['max']}°  ·  Low {days[0]['min']}°" if days else "")
            for c in self.wx_days.get_children():
                self.wx_days.remove(c)
            for d in days[1:4]:
                day = datetime.date.fromisoformat(d["date"]).strftime("%a")
                lab = Gtk.Label(label=f"{day}  {d['max']}° / {d['min']}°")
                lab.get_style_context().add_class("td-sub")
                self.wx_days.pack_start(lab, True, True, 0)
            self.wx_days.show_all()
        else:
            self.wx_temp.set_text("—")
            self.wx_what.set_text("Weather appears once you're online")
            self.wx_hilo.set_text("")
        for c in self.ev_list.get_children():
            self.ev_list.remove(c)
        evs = _events(3)
        if not evs:
            lab = Gtk.Label(label="Nothing planned · click to add in Calendar", xalign=0)
            lab.get_style_context().add_class("td-sub")
            self.ev_list.pack_start(lab, False, False, 0)
        for when, what in evs:
            r = Gtk.Box(spacing=10)
            a, b = Gtk.Label(label=when, xalign=0), Gtk.Label(label=what, xalign=0)
            a.get_style_context().add_class("td-when")
            b.get_style_context().add_class("td-txt")
            b.set_ellipsize(Pango.EllipsizeMode.END)
            r.pack_start(a, False, False, 0)
            r.pack_start(b, True, True, 0)
            self.ev_list.pack_start(r, False, False, 0)
        self.ev_list.show_all()
        note = C.settings().get("today_note", "")
        self.note_lab.set_text(note or "Click to write something you mustn't forget.")
        ctx = self.note_lab.get_style_context()
        ctx.remove_class("td-txt" if not note else "td-sub")
        ctx.add_class("td-txt" if note else "td-sub")
        # indicators: storage, memory, updates, quiet hours
        for c in self.chips.get_children():
            self.chips.remove(c)
        du = shutil.disk_usage("/")
        try:
            mem = {l.split(":")[0]: int(l.split()[1]) for l in open("/proc/meminfo")}
            used = 100 - round(100 * mem["MemAvailable"] / mem["MemTotal"])
        except Exception:
            used = 0
        upd = C.settings().get("updates_status", "")
        upd_v = "Up to date" if "up to date" in upd.lower() else (upd.split(" update")[0] + " new") if "available" in upd else "Updates"
        if C.restart_pending():
            upd_v = "Restart now"        # the chip opens Software updates, where the Restart now button is
        for icon, value in (("Files", f"{du.free / 1e9:.1f} GB free"), ("Spaces", f"Memory {used}%"),
                            ("Download", upd_v), ("Quiet", "Quiet on" if C.quiet_now() else "Quiet off")):
            self.chips.pack_start(self.chip(icon, value), True, True, 0)
        self.chips.show_all()
        try:
            from velthon import ai
            n = ai.short_name()        # follows the AI picked in Settings › AI: "Ask ChatGPT…", "Ask Gemini…"
            self.ask_label.set_text(f"Ask {n} anything…")
        except Exception:
            pass
        for w in self.extra:
            try:
                w.refresh()
            except Exception:
                pass
        return False

    def edit_note(self):
        d = Gtk.Dialog(title="Important note")
        d.set_position(Gtk.WindowPosition.CENTER)
        d.set_default_size(420, 220)
        d.add_button("Clear", 1)
        d.add_button("Cancel", Gtk.ResponseType.CANCEL)
        ok = d.add_button("Pin to desktop", Gtk.ResponseType.OK)
        ok.get_style_context().add_class("suggested-action")
        tv = Gtk.TextView()
        tv.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        tv.get_buffer().set_text(C.settings().get("today_note", ""))
        sw = Gtk.ScrolledWindow()
        sw.set_min_content_height(140)
        sw.add(tv)
        area = d.get_content_area()
        area.set_border_width(12)
        area.pack_start(sw, True, True, 0)
        d.show_all()
        tv.grab_focus()
        r = d.run()
        b = tv.get_buffer()
        text = b.get_text(b.get_start_iter(), b.get_end_iter(), False).strip()
        d.destroy()
        if r == Gtk.ResponseType.OK:
            C.save(today_note=text[:500])
        elif r == 1:
            C.save(today_note="")


# ------------------------------------------------------------------ cards you can add (Edit cards)
CARDS = [("ask", "Ask AI (named after the AI you pick)"), ("weather", "Weather"), ("upnext", "Up next"), ("note", "Important note"),
         ("indicators", "Indicators"), ("week", "This week (tap a day for its events)"), ("month", "Month calendar"), ("todo", "To-do list"), ("timer", "Timer"),
         ("world", "World clock"), ("battery", "Battery"), ("study", "Study: next class and exam countdown")]
DEFAULT_CARDS = ["ask", "weather", "week", "upnext", "note", "indicators"]
CITIES = {"Toronto": "America/Toronto", "New York": "America/New_York", "Vancouver": "America/Vancouver",
          "Los Angeles": "America/Los_Angeles", "Mexico City": "America/Mexico_City", "São Paulo": "America/Sao_Paulo",
          "London": "Europe/London", "Paris": "Europe/Paris", "Berlin": "Europe/Berlin", "Istanbul": "Europe/Istanbul",
          "Cairo": "Africa/Cairo", "Johannesburg": "Africa/Johannesburg", "Riyadh": "Asia/Riyadh", "Dubai": "Asia/Dubai",
          "Mumbai": "Asia/Kolkata", "Singapore": "Asia/Singapore", "Beijing": "Asia/Shanghai", "Tokyo": "Asia/Tokyo",
          "Sydney": "Australia/Sydney", "Auckland": "Pacific/Auckland"}
QUICK_WIDTH = 440 - 70        # the search bar's width, less the row's label
TODO_FILE = os.path.expanduser("~/.local/share/velthon/todo.json")
TIMER_FILE = os.path.expanduser("~/.cache/velthon/timer-end")


def card_list():
    keys = [k for k, _ in CARDS]
    s = C.settings()
    got = list(s.get("today_cards") or (DEFAULT_CARDS[:2] + ["study"] + DEFAULT_CARDS[2:] if s.get("mode") == "student" else DEFAULT_CARDS))
    if not s.get("week_card_moved"):
        # this week sits right under the weather (it takes the month card's place)
        got = [k for k in got if k not in ("month", "week")]
        got.insert(got.index("weather") + 1 if "weather" in got else 0, "week")
        try:
            C.save(today_cards=got, week_card_moved=True)
        except Exception:
            pass
    return [k for k in got if k in keys]


def edit_cards(parent=None):
    """Choose which cards the Today page shows and in what order."""
    d = Gtk.Dialog(title="Today cards", transient_for=parent)
    d.set_position(Gtk.WindowPosition.CENTER)
    d.set_default_size(380, 470)
    d.add_button("Cancel", Gtk.ResponseType.CANCEL)
    ok = d.add_button("Save", Gtk.ResponseType.OK)
    ok.get_style_context().add_class("suggested-action")
    names = dict(CARDS)
    on = card_list()
    order = on + [k for k, _ in CARDS if k not in on]
    lb = Gtk.ListBox()
    lb.set_selection_mode(Gtk.SelectionMode.NONE)
    rows = []

    def redraw():
        for c in lb.get_children():
            lb.remove(c)
        for i, (k, chk) in enumerate(rows):
            r = Gtk.Box(spacing=6)
            r.set_border_width(4)
            if chk.get_parent():
                chk.get_parent().remove(chk)
            r.pack_start(chk, True, True, 0)
            for lab, step in (("▲", -1), ("▼", 1)):
                b = Gtk.Button(label=lab)
                b.set_relief(Gtk.ReliefStyle.NONE)
                b.set_sensitive(0 <= i + step < len(rows))
                b.connect("clicked", lambda _b, i=i, st=step: (rows.insert(i + st, rows.pop(i)), redraw()))
                r.pack_start(b, False, False, 0)
            lb.add(r)
        lb.show_all()
    for k in order:
        rows.append((k, Gtk.CheckButton(label=names[k], active=k in on)))
    redraw()
    sw = Gtk.ScrolledWindow()
    sw.set_min_content_height(320)
    sw.add(lb)
    area = d.get_content_area()
    area.set_border_width(12)
    area.set_spacing(8)
    hint = Gtk.Label(label="Tick the cards to show; the arrows change the order.", xalign=0)
    area.pack_start(hint, False, False, 0)
    area.pack_start(sw, True, True, 0)
    cities = Gtk.Entry(text=", ".join(C.settings().get("world_cities", ["London", "Dubai", "Tokyo"])))
    area.pack_start(Gtk.Label(label="World clock cities (" + ", ".join(list(CITIES)[:6]) + "…)", xalign=0), False, False, 0)
    area.pack_start(cities, False, False, 0)
    d.show_all()
    if d.run() == Gtk.ResponseType.OK:
        want = [c.strip() for c in cities.get_text().split(",") if c.strip()]
        known = {n.lower(): n for n in CITIES}
        C.save(today_cards=[k for k, chk in rows if chk.get_active()],
               world_cities=[known[w.lower()] for w in want if w.lower() in known][:4] or ["London"])
    d.destroy()


def _label(text, cls, xalign=0):
    lab = Gtk.Label(label=text, xalign=xalign)
    lab.get_style_context().add_class(cls)
    return lab


class MonthCard(Card):
    def __init__(self):
        super().__init__("This month", "Calendar", lambda: C.run("velthon-calendar"))
        C.apply_css(f".td-day {{ color: rgba(255,255,255,0.85); font-size: 12px; min-width: 30px; min-height: 22px; }}"
                    f" .td-today {{ background: {C.theme()['accent']}; color: {C.theme()['ink']}; border-radius: 11px; font-weight: 400; }}"
                    f" .td-busy {{ color: {C.theme()['accent']}; font-weight: 400; }}"
                    " .td-dim { color: rgba(255,255,255,0.45); font-size: 11px; min-width: 30px; }")
        self.grid = Gtk.Grid(row_spacing=2, column_spacing=2)
        self.box.pack_start(self.grid, False, False, 0)
        self.refresh()

    def refresh(self):
        import calendar
        for c in self.grid.get_children():
            self.grid.remove(c)
        today = datetime.date.today()
        try:
            evs = json.load(open(os.path.expanduser("~/.local/share/velthon/events.json")))
        except Exception:
            evs = {}
        for i, n in enumerate(("Mo", "Tu", "We", "Th", "Fr", "Sa", "Su")):
            self.grid.attach(_label(n, "td-dim", 0.5), i, 0, 1, 1)
        for r, week in enumerate(calendar.Calendar().monthdayscalendar(today.year, today.month)):
            for i, day in enumerate(week):
                if not day:
                    continue
                lab = _label(str(day), "td-day", 0.5)
                if day == today.day:
                    lab.get_style_context().add_class("td-today")
                elif evs.get(datetime.date(today.year, today.month, day).isoformat()):
                    lab.get_style_context().add_class("td-busy")
                self.grid.attach(lab, i, r + 1, 1, 1)
        self.grid.show_all()


class WeekCard(Card):
    """This week, Monday to Sunday: a coloured dot under each day with something on (public holidays, your
    calendar's events, classes and exams). Tap a day to see what's on it, each with what kind it is."""

    def __init__(self):
        super().__init__("This week", "Calendar")
        t = C.theme()
        C.apply_css(f"""
        .wk-day {{ background: transparent; border: none; box-shadow: none; padding: 4px 0; border-radius: 12px; min-width: 0; }}
        .wk-day:hover {{ background: rgba(255,255,255,0.08); }}
        .wk-name {{ color: rgba(255,255,255,0.55); font-size: 11px; }}
        .wk-num {{ color: rgba(255,255,255,0.92); font-size: 15px; }}
        .wk-sel {{ background: alpha({t['accent']}, 0.22); }}
        .wk-today .wk-num {{ color: {t['accent']}; }}
        .wk-kind {{ color: rgba(255,255,255,0.55); font-size: 11px; }}
        .wk-link {{ background: transparent; border: none; box-shadow: none; padding: 0; min-height: 0; }}
        .wk-link label {{ color: {t['accent']}; font-size: 12px; }}
        """)
        if light_wallpaper():
            C.apply_css(".wk-name, .wk-kind { color: rgba(21,19,15,0.55); } .wk-num { color: #15130F; }"
                        " .wk-day:hover { background: rgba(0,0,0,0.06); }")
        self.strip = Gtk.Box(spacing=2, homogeneous=True)
        self.box.pack_start(self.strip, False, False, 0)
        self.list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        self.list.set_margin_top(4)
        self.box.pack_start(self.list, False, False, 0)
        link = Gtk.Button(label="Open Calendar ›")
        link.get_style_context().add_class("wk-link")
        link.set_halign(Gtk.Align.END)
        link.connect("clicked", lambda *_: C.run("velthon-calendar"))
        self.box.pack_start(link, False, False, 0)
        self.sel = datetime.date.today()
        self.refresh()
        GLib.timeout_add_seconds(300, lambda: (self.refresh(), True)[1])

    def events(self, day):
        try:
            from velthon import calevents
            return calevents.on(day)
        except Exception:
            return []

    def refresh(self):
        from velthon import calevents
        today = datetime.date.today()
        if self.sel < today - datetime.timedelta(days=today.weekday()) or self.sel > today + datetime.timedelta(days=6 - today.weekday()):
            self.sel = today                   # a new week began
        for c in self.strip.get_children():
            self.strip.remove(c)
        monday = today - datetime.timedelta(days=today.weekday())
        for i in range(7):
            day = monday + datetime.timedelta(days=i)
            evs = self.events(day)
            b = Gtk.Button()
            b.get_style_context().add_class("wk-day")
            if day == self.sel:
                b.get_style_context().add_class("wk-sel")
            if day == today:
                b.get_style_context().add_class("wk-today")
            v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
            v.pack_start(_label(day.strftime("%a")[:2], "wk-name", 0.5), False, False, 0)
            v.pack_start(_label(str(day.day), "wk-num", 0.5), False, False, 0)
            cols = []
            for e in evs:                       # one dot per kind of thing on that day, up to three
                col = calevents.color(e["status"])
                if col not in cols:
                    cols.append(col)
            dots = Gtk.DrawingArea()
            dots.set_size_request(-1, 6)
            dots.connect("draw", self.draw_dots, cols[:3])
            v.pack_start(dots, False, False, 0)
            b.add(v)
            b.set_tooltip_text(day.strftime("%A, %B %-d") + (f": {len(evs)} on" if evs else ""))
            b.connect("clicked", lambda _b, d=day: self.pick(d))
            self.strip.pack_start(b, True, True, 0)
        self.strip.show_all()
        self.fill_list()

    @staticmethod
    def draw_dots(w, cr, cols):
        if not cols:
            return
        W = w.get_allocated_width()
        x = W / 2 - (len(cols) - 1) * 4
        for c in cols:
            rgba = Gdk.RGBA()
            rgba.parse(c)
            cr.set_source_rgba(rgba.red, rgba.green, rgba.blue, 1)
            cr.arc(x, 3, 2.6, 0, 6.3)
            cr.fill()
            x += 8

    def pick(self, day):
        self.sel = day
        self.refresh()

    def fill_list(self):
        from velthon import calevents
        for c in self.list.get_children():
            self.list.remove(c)
        day = self.sel
        evs = self.events(day)
        name = "Today" if day == datetime.date.today() else day.strftime("%A")
        if not evs:
            self.list.pack_start(_label(f"Nothing on {name.lower() if name == 'Today' else name}.", "td-sub"), False, False, 0)
        for e in evs[:5]:
            row = Gtk.Box(spacing=8)
            dot = Gtk.DrawingArea()
            dot.set_size_request(8, 8)
            dot.set_valign(Gtk.Align.CENTER)
            dot.connect("draw", self.draw_dots, [calevents.color(e["status"])])
            row.pack_start(dot, False, False, 0)
            if e.get("time"):
                row.pack_start(_label(e["time"], "td-when"), False, False, 0)
            t = _label(e.get("title", ""), "td-txt")
            t.set_ellipsize(Pango.EllipsizeMode.END)
            row.pack_start(t, True, True, 0)
            row.pack_end(_label(calevents.name(e["status"]), "wk-kind"), False, False, 0)
            self.list.pack_start(row, False, False, 0)
        if len(evs) > 5:
            self.list.pack_start(_label(f"+{len(evs) - 5} more in Calendar", "td-sub"), False, False, 0)
        self.list.show_all()


class TodoCard(Card):
    def __init__(self):
        super().__init__("To-do", "Edit")
        self.list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        self.box.pack_start(self.list, False, False, 0)
        add = Gtk.Button()
        add.get_style_context().add_class("v-flat")
        add.add(_label("+  Add a to-do", "td-when"))
        add.set_halign(Gtk.Align.START)
        add.connect("clicked", lambda *_: self.new_todo())
        self.box.pack_start(add, False, False, 0)
        self.refresh()

    def items(self):
        try:
            return [str(x) for x in json.load(open(TODO_FILE))]
        except Exception:
            return []

    def store(self, items):
        os.makedirs(os.path.dirname(TODO_FILE), exist_ok=True)
        json.dump(items, open(TODO_FILE, "w"))

    def new_todo(self):
        # a small window to type in (the desktop itself doesn't take the keyboard)
        d = Gtk.Dialog(title="New to-do")
        d.set_position(Gtk.WindowPosition.CENTER)
        d.set_default_size(380, -1)
        d.add_button("Cancel", Gtk.ResponseType.CANCEL)
        ok = d.add_button("Add", Gtk.ResponseType.OK)
        ok.get_style_context().add_class("suggested-action")
        d.set_default_response(Gtk.ResponseType.OK)
        e = Gtk.Entry(placeholder_text="What do you need to do?", activates_default=True)
        area = d.get_content_area()
        area.set_border_width(12)
        area.pack_start(e, False, False, 0)
        d.show_all()
        e.grab_focus()
        r = d.run()
        t = e.get_text().strip()
        d.destroy()
        if r == Gtk.ResponseType.OK and t:
            self.store(self.items() + [t[:120]])
            self.refresh()

    def done(self, text):
        it = self.items()
        if text in it:
            it.remove(text)
            self.store(it)
        GLib.timeout_add(600, lambda: (self.refresh(), False)[1])

    def refresh(self):
        for c in self.list.get_children():
            self.list.remove(c)
        it = self.items()
        if not it:
            self.list.pack_start(_label("Nothing to do. Enjoy!", "td-sub"), False, False, 0)
        for text in it[:7]:
            cb = Gtk.CheckButton(label=text)
            cb.get_child().get_style_context().add_class("td-txt")
            cb.get_child().set_ellipsize(Pango.EllipsizeMode.END)
            cb.connect("toggled", lambda b, t=text: b.get_active() and self.done(t))
            self.list.pack_start(cb, False, False, 0)
        if len(it) > 7:
            self.list.pack_start(_label(f"+ {len(it) - 7} more", "td-sub"), False, False, 0)
        self.list.show_all()


class TimerCard(Card):
    """A countdown that rings even if the desktop restarts (the alarm is kept by the system, not this card)."""

    def __init__(self):
        super().__init__("Timer", "Clock")
        self.big = _label("00:00", "td-big")
        self.box.pack_start(self.big, False, False, 0)
        row = Gtk.Box(spacing=6)
        for mins in (5, 10, 25, 60):
            b = Gtk.Button(label=f"{mins} min" if mins < 60 else "1 h")
            b.get_style_context().add_class("v-flat")
            b.get_child().get_style_context().add_class("td-chipv")
            b.connect("clicked", lambda _b, m=mins: self.start(m))
            row.pack_start(b, True, True, 0)
        self.stop_b = Gtk.Button(label="Stop")
        self.stop_b.get_style_context().add_class("v-flat")
        self.stop_b.get_child().get_style_context().add_class("td-when")
        self.stop_b.connect("clicked", lambda *_: self.stop())
        row.pack_start(self.stop_b, True, True, 0)
        self.box.pack_start(row, False, False, 0)
        self.refresh()
        GLib.timeout_add_seconds(1, lambda: (self.refresh(), True)[1])

    def end(self):
        try:
            return float(open(TIMER_FILE).read())
        except Exception:
            return 0

    def start(self, mins):
        import subprocess
        import time
        self.stop()
        subprocess.run(["systemd-run", "--user", "--unit=velthon-timer", f"--on-active={mins}m", "notify-send", "-a", "VELTHON",
                        "-u", "critical", "-i", "alarm-symbolic", "Time's up", f"Your {mins}-minute timer has finished."],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        os.makedirs(os.path.dirname(TIMER_FILE), exist_ok=True)
        open(TIMER_FILE, "w").write(str(time.time() + mins * 60))
        self.refresh()

    def stop(self):
        import subprocess
        subprocess.run(["systemctl", "--user", "stop", "velthon-timer.timer", "velthon-timer.service"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            os.remove(TIMER_FILE)
        except OSError:
            pass
        self.refresh()

    def refresh(self):
        import time
        left = int(self.end() - time.time())
        if left <= 0 and self.big.get_text() == "00:00" and not self.stop_b.get_visible():
            return True            # nothing running: no work each second
        if left > 0:
            self.big.set_text(f"{left // 3600}:{left % 3600 // 60:02d}:{left % 60:02d}" if left >= 3600 else f"{left // 60:02d}:{left % 60:02d}")
        else:
            self.big.set_text("00:00")
        self.stop_b.set_visible(left > 0)
        return True


class WorldCard(Card):
    def __init__(self):
        super().__init__("World clock", "Clock")
        self.rows = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self.box.pack_start(self.rows, False, False, 0)
        self.refresh()

    def refresh(self):
        from zoneinfo import ZoneInfo
        for c in self.rows.get_children():
            self.rows.remove(c)
        now = datetime.datetime.now().astimezone()
        h24 = C.settings().get("clock24")
        for city in C.settings().get("world_cities", ["London", "Dubai", "Tokyo"]):
            tz = CITIES.get(city)
            if not tz:
                continue
            t = now.astimezone(ZoneInfo(tz))
            diff = round((t.utcoffset() - now.utcoffset()).total_seconds() / 3600, 1)
            day = "" if t.date() == now.date() else (" · tomorrow" if t.date() > now.date() else " · yesterday")
            r = Gtk.Box(spacing=10)
            r.pack_start(_label(city, "td-txt"), True, True, 0)
            r.pack_start(_label(f"{'+' if diff >= 0 else ''}{diff:g} h{day}", "td-sub"), False, False, 0)
            r.pack_start(_label(t.strftime("%H:%M" if h24 else "%-I:%M %p"), "td-when"), False, False, 0)
            self.rows.pack_start(r, False, False, 0)
        self.rows.show_all()


class StudyCard(Card):
    """Student mode: the next class and how many days to the next exam (click for Study)."""

    def __init__(self):
        super().__init__("Study", "School", lambda: C.run("velthon-study"))
        self.big = _label("", "td-big")
        self.sub = _label("", "td-sub")
        self.exam = _label("", "td-when")
        for w in (self.big, self.sub, self.exam):
            w.set_line_wrap(True)
            self.box.pack_start(w, False, False, 0)
        self.refresh()
        GLib.timeout_add_seconds(60, lambda: (self.refresh(), True)[1])

    def refresh(self):
        import datetime as dt
        from velthon import studydata as S
        d = S.load()
        nc = S.next_class(d)
        if nc:
            day, c = nc
            when = "Today" if day == dt.date.today() else "Tomorrow" if day == dt.date.today() + dt.timedelta(days=1) else day.strftime("%A")
            self.big.set_text(c.get("subject", "Class"))
            self.sub.set_text(f"{when} {c.get('start', '')}" + (f"  ·  Room {c['room']}" if c.get("room") else ""))
        else:
            self.big.set_text("Your timetable")
            self.sub.set_text("Add your classes in Study, or take them from a photo.")
        ex = S.upcoming_exams(d)
        if ex:
            n = S.days_left(ex[0])
            self.exam.set_text(f"{ex[0].get('kind', 'Exam')} {ex[0].get('subject', '')}: "
                               + ("today" if n == 0 else "tomorrow" if n == 1 else f"in {n} days"))
        else:
            self.exam.set_text("")
        self.exam.set_visible(bool(ex))


class BatteryCard(Card):
    def __init__(self):
        super().__init__("Battery", "Battery", lambda: C.run("velthon-settings", "battery"))
        self.big = _label("", "td-big")
        self.sub = _label("", "td-sub")
        self.bar = Gtk.LevelBar(min_value=0, max_value=100)
        self.box.pack_start(self.big, False, False, 0)
        self.box.pack_start(self.bar, False, False, 0)
        self.box.pack_start(self.sub, False, False, 0)
        self.refresh()

    def refresh(self):
        import subprocess
        base = "/sys/class/power_supply"
        bat = next((os.path.join(base, d) for d in sorted(os.listdir(base)) if d.startswith("BAT")), None) if os.path.isdir(base) else None
        if not bat:
            self.big.set_text("Plugged in")
            self.sub.set_text("No battery in this PC")
            self.bar.set_value(100)
            return
        cap = int(open(os.path.join(bat, "capacity")).read().strip() or 0)
        st = open(os.path.join(bat, "status")).read().strip()
        self.big.set_text(f"{cap}%")
        self.bar.set_value(cap)
        extra = ""
        try:
            out = subprocess.run(["upower", "-i", "/org/freedesktop/UPower/devices/DisplayDevice"], capture_output=True, text=True, timeout=2).stdout
            for line in out.splitlines():
                if "time to empty" in line or "time to full" in line:
                    extra = " · " + line.split(":", 1)[1].strip() + (" left" if "empty" in line else " to full")
        except Exception:
            pass
        self.sub.set_text({"Charging": "Charging", "Discharging": "On battery", "Full": "Full"}.get(st, st) + extra)

class Quick(Gtk.Box):
    """Under the clock, as on the launcher's swipe-down panel: Recent apps, VIP, and direct access to settings and
    to your Personal and Work apps."""

    def __init__(self):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.set_halign(Gtk.Align.START)
        self.set_margin_top(16)
        C.apply_css("""
        .qk-lab { font-size: 11px; font-weight: 400; letter-spacing: 1px; min-width: 64px; }
        .qk-recent { color: #8FD0FF; } .qk-vip { color: #F2B640; } .qk-quick { color: rgba(255,255,255,0.75); }
        .qk-btn { background: rgba(12,14,22,0.40); border: 1px solid rgba(255,255,255,0.10); border-radius: 12px; padding: 4px; }
        .qk-btn:hover { background: rgba(255,255,255,0.16); }
        .qk-chip { background: rgba(12,14,22,0.40); border: 1px solid rgba(255,255,255,0.10); border-radius: 16px; padding: 4px 10px; }
        .qk-chip:hover { background: rgba(255,255,255,0.16); }
        .qk-chip label { color: #FFFFFF; font-size: 12px; }
        .qk-icon { padding: 8px 0; border-radius: 14px; }
        .qk-hint { color: rgba(255,255,255,0.55); font-size: 12px; }
        """)
        if light_wallpaper():
            C.apply_css("""
            .qk-recent { color: #1F6FD1; } .qk-vip { color: #8A6A00; } .qk-quick { color: rgba(21,19,15,0.70); }
            .qk-btn, .qk-chip { background: rgba(255,255,255,0.62); border: 1px solid rgba(0,0,0,0.08); }
            .qk-btn:hover, .qk-chip:hover { background: rgba(255,255,255,0.85); }
            .qk-chip label { color: #15130F; }
            .qk-hint { color: rgba(21,19,15,0.62); }
            """)
        self.rows = {}
        for key, title, cls in (("recent", "RECENT", "qk-recent"), ("vip", "VIP \u2605", "qk-vip"), ("quick", "QUICK", "qk-quick")):
            r = Gtk.Box(spacing=6)
            lab = Gtk.Label(label=title, xalign=0)
            lab.get_style_context().add_class("qk-lab")
            lab.get_style_context().add_class(cls)
            r.pack_start(lab, False, False, 0)
            inner = Gtk.Box(spacing=6)
            r.pack_start(inner, False, False, 0)
            self.rows[key] = inner
            self.pack_start(r, False, False, 0)
        q = self.rows["quick"]
        # Personal and Work: with a work space on this laptop (two or more people), the other one opens the sign-in
        # screen; the one you are in opens your apps
        ppl = C.people()
        me = os.environ.get("USER") or ""
        owner = ppl[0][0] if ppl else me
        spaces = len(ppl) >= 2
        personal_cmd = (["dm-tool", "switch-to-greeter"] if spaces and me != owner else ["velthon-launchpad"])
        work_cmd = (["dm-tool", "switch-to-greeter"] if spaces and me == owner else ["velthon-launchpad", "--folder", "Work"])
        for icon, name, cmd in (("Wifi", "Wi\u2011Fi", ["velthon-settings", "wifi"]), ("Bluetooth", "Bluetooth", ["velthon-settings", "bluetooth"]),
                                ("Speaker", "Sound", ["velthon-settings", "sound"]), ("Display", "Display", ["velthon-settings", "display"]),
                                ("Settings", "Settings", ["velthon-settings"]), ("AllApps", "Personal", personal_cmd),
                                ("Document", "Work", work_cmd),
                                ("Power", "Power", ["velthon-session", "power"])):
            # icons only (the name shows when you point at it); the row is as wide as the search bar above
            b = Gtk.Button()
            b.get_style_context().add_class("v-flat")
            bx = Gtk.Box()
            bx.get_style_context().add_class("qk-chip")
            bx.get_style_context().add_class("qk-icon")
            img = Gtk.Image.new_from_pixbuf(C.vicon_pixbuf(icon, 18, C.theme()["accent"], style="line"))
            bx.set_center_widget(img)
            b.add(bx)
            b.connect("clicked", lambda _b, c=cmd: C.run(*c))
            b.set_tooltip_text(name.replace("\u2011", "-") if not (cmd and cmd[0] == "dm-tool") else
                               name + ": opens the sign-in screen to choose your " + ("work" if name == "Work" else "personal")
                               + " space. This one stays open.")
            q.pack_start(b, True, True, 0)
        q.set_homogeneous(True)
        q.set_size_request(QUICK_WIDTH, -1)
        self.refresh()
        GLib.timeout_add_seconds(20, lambda: (self.refresh(), True)[1])

    def apps_row(self, key, apps, hint):
        row = self.rows[key]
        for c in row.get_children():
            row.remove(c)
        if not apps:
            lab = Gtk.Label(label=hint)
            lab.get_style_context().add_class("qk-hint")
            row.pack_start(lab, False, False, 0)
        for a in apps[:8]:
            b = Gtk.Button()
            b.get_style_context().add_class("v-flat")
            b.get_style_context().add_class("qk-btn")
            b.add(Gtk.Image.new_from_pixbuf(C.icon(a, 30)))
            b.connect("clicked", lambda _b, a=a: C.launch(a))
            row.pack_start(b, False, False, 0)
        row.show_all()

    def refresh(self):
        self.apps_row("recent", C.recent_apps(8), "Apps you open will show here.")
        self.apps_row("vip", C.vip_apps(), "Right-click any app \u203a Add to VIP \u2605")
        return False
