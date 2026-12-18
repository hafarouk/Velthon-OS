"""VELTHON Study (Student mode): your timetable (type it in or take it from a photo), exams and homework with
countdowns, and a study plan made from both. Classes, exams and study sessions show in the Calendar and Up next,
and VELTHON reminds you before each one."""
import datetime as dt
import math
import os
import subprocess
import sys
import threading

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, GLib, Gtk  # noqa: E402

sys.path.insert(0, "/usr/lib/velthon")
from velthon import common as C  # noqa: E402
from velthon import studydata as S  # noqa: E402

SHORT = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def css():
    t = C.theme()
    C.apply_css(f"""
    .st-win {{ background: {t['surface']}; }}
    .st-hero {{ background: {t['card']}; border: 1px solid {t['edge']}; border-radius: 18px; padding: 18px 22px; }}
    .st-kicker {{ color: {t['accent']}; font-size: 12px; letter-spacing: 2px; }}
    .st-big {{ color: {t['text']}; font-size: 26px; font-weight: 300; }}
    .st-sub {{ color: {t['muted']}; font-size: 14px; }}
    .st-h {{ color: {t['text']}; font-size: 16px; font-weight: 400; }}
    .st-day {{ color: {t['muted']}; font-size: 12px; letter-spacing: 1px; padding: 4px 0 8px 2px; }}
    .st-today {{ color: {t['accent']}; }}
    .st-chip {{ background: {t['card']}; border-radius: 10px; padding: 8px 10px; border: 1px solid {t['edge']}; }}
    .st-chip:hover {{ border-color: {t['accent']}; }}
    .st-chip-t {{ color: {t['text']}; font-size: 13px; }}
    .st-chip-s {{ color: {t['muted']}; font-size: 11px; }}
    .st-row {{ background: {t['card']}; border-radius: 12px; padding: 10px 14px; border: 1px solid {t['edge']}; }}
    .st-pill {{ border-radius: 999px; padding: 2px 10px; font-size: 12px; color: {t['ink']}; background: {t['accent']}; }}
    .st-pill-soft {{ border-radius: 999px; padding: 2px 10px; font-size: 12px; color: {t['muted']}; border: 1px solid {t['edge']}; }}
    .st-empty {{ color: {t['muted']}; font-size: 14px; padding: 30px; }}
    .st-tabs button {{ padding: 6px 16px; }}
    """)


def _label(text, cls, xalign=0, wrap=False):
    l = Gtk.Label(label=text, xalign=xalign)
    l.get_style_context().add_class(cls)
    if wrap:
        l.set_line_wrap(True)
    return l


def _btn(text, cb, primary=False):
    b = Gtk.Button(label=text)
    if primary:
        b.get_style_context().add_class("suggested-action")
    b.connect("clicked", lambda *_: cb())
    return b


def _rgba(hexs):
    c = Gdk.RGBA()
    c.parse(hexs)
    return c


class Ring(Gtk.DrawingArea):
    """Days to the next exam inside a ring that fills as the day comes closer (it sweeps in when Study opens)."""

    def __init__(self, size=128):
        super().__init__()
        self.set_size_request(size, size)
        self.frac, self.shown, self.text, self.sub = 0.0, 0.0, "", ""
        self.connect("draw", self.draw)

    def set(self, frac, text, sub):
        self.frac, self.text, self.sub = max(0.0, min(1.0, frac)), text, sub
        self.shown = 0.0
        start = GLib.get_monotonic_time()

        def step():
            p = min(1.0, (GLib.get_monotonic_time() - start) / 900000.0)
            self.shown = self.frac * (1 - (1 - p) ** 3)          # ease out
            self.queue_draw()
            return p < 1.0
        GLib.timeout_add(16, step)

    def draw(self, w, cr):
        t = C.theme()
        W, H = w.get_allocated_width(), w.get_allocated_height()
        r = min(W, H) / 2 - 8
        cx, cy = W / 2, H / 2
        cr.set_line_width(9)
        e = _rgba(t["edge"])
        cr.set_source_rgba(e.red, e.green, e.blue, 0.9)
        cr.arc(cx, cy, r, 0, 2 * math.pi)
        cr.stroke()
        a = _rgba(t["accent"])
        cr.set_source_rgba(a.red, a.green, a.blue, 1)
        cr.set_line_cap(1)
        if self.shown > 0.001:
            cr.arc(cx, cy, r, -math.pi / 2, -math.pi / 2 + 2 * math.pi * self.shown)
            cr.stroke()
        x = _rgba(t["text"])
        cr.set_source_rgba(x.red, x.green, x.blue, 1)
        cr.select_font_face("Inter", 0, 0)
        cr.set_font_size(34)
        ext = cr.text_extents(self.text)
        cr.move_to(cx - ext.width / 2 - ext.x_bearing, cy + 4)
        cr.show_text(self.text)
        m = _rgba(t["muted"])
        cr.set_source_rgba(m.red, m.green, m.blue, 1)
        cr.set_font_size(12)
        ext = cr.text_extents(self.sub)
        cr.move_to(cx - ext.width / 2 - ext.x_bearing, cy + 24)
        cr.show_text(self.sub)


class Study(Gtk.Window):
    def __init__(self, page=None):
        super().__init__(title="Study")
        css()
        self.set_wmclass("velthon-study", "velthon-study")
        self.set_default_size(1040, 680)
        self.get_style_context().add_class("st-win")
        self.d = S.load()
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        for m in ("top", "bottom", "start", "end"):
            getattr(outer, f"set_margin_{m}")(22)
        self.add(outer)
        # hero: what's next, and the ring for the next exam
        hero = Gtk.Box(spacing=20)
        hero.get_style_context().add_class("st-hero")
        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        left.set_valign(Gtk.Align.CENTER)
        left.pack_start(_label("NEXT UP", "st-kicker"), False, False, 0)
        self.next_big = _label("", "st-big")
        self.next_sub = _label("", "st-sub", wrap=True)
        left.pack_start(self.next_big, False, False, 0)
        left.pack_start(self.next_sub, False, False, 0)
        hero.pack_start(left, True, True, 0)
        self.ring = Ring()
        hero.pack_end(self.ring, False, False, 0)
        outer.pack_start(hero, False, False, 0)
        # pages
        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.stack.set_transition_duration(220)
        sw = Gtk.StackSwitcher(stack=self.stack)
        sw.get_style_context().add_class("st-tabs")
        sw.set_halign(Gtk.Align.START)
        outer.pack_start(sw, False, False, 0)
        outer.pack_start(self.stack, True, True, 0)
        self.pages = {}
        for key, title in (("timetable", "Timetable"), ("exams", "Exams & homework"), ("plan", "Study plan"), ("remind", "Reminders")):
            sc = Gtk.ScrolledWindow()
            sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
            sc.add(box)
            self.stack.add_titled(sc, key, title)
            self.pages[key] = box
        self.refresh()
        self.show_all()
        if page in self.pages:
            self.stack.set_visible_child_name(page)
        self.connect("destroy", Gtk.main_quit)

    # ---------------------------------------------------------- data
    def store(self):
        S.save(self.d)
        self.refresh()

    def refresh(self):
        self.d = S.load() if not hasattr(self, "_keep") else self.d
        self.fill_hero()
        self.fill_timetable()
        self.fill_exams()
        self.fill_plan()
        self.fill_remind()

    def clear(self, key):
        for ch in self.pages[key].get_children():
            self.pages[key].remove(ch)
        return self.pages[key]

    def fill_hero(self):
        nc = S.next_class(self.d)
        ex = S.upcoming_exams(self.d)
        if nc:
            day, c = nc
            when = "Today" if day == dt.date.today() else "Tomorrow" if day == dt.date.today() + dt.timedelta(days=1) else S.DAYS[day.weekday()]
            self.next_big.set_text(f"{c.get('subject', 'Class')}")
            room = f"  ·  Room {c['room']}" if c.get("room") else ""
            self.next_sub.set_text(f"{when}, {c.get('start', '')}–{c.get('end', '')}{room}")
        elif ex:
            self.next_big.set_text(f"{ex[0].get('kind', 'Exam')}: {ex[0].get('subject', '')}")
            self.next_sub.set_text("No classes in your timetable yet: add them on Timetable, or from a photo.")
        else:
            self.next_big.set_text("Set up your week")
            self.next_sub.set_text("Add your classes (or take them from a photo of your timetable), then your exams and homework. "
                                   "VELTHON plans your study time and reminds you.")
        if ex:
            e = ex[0]
            n = S.days_left(e)
            lead = max(1, int(self.d["plan"].get("days_before", 10)))
            self.ring.set(1 - min(n, lead) / lead, "Today" if n == 0 else str(n),
                          f"{'day' if n == 1 else 'days'} to {e.get('subject', '')}"[:26] if n else e.get("subject", "")[:22])
            self.ring.show()
        else:
            self.ring.hide()

    # ---------------------------------------------------------- timetable
    def fill_timetable(self):
        box = self.clear("timetable")
        bar = Gtk.Box(spacing=8)
        bar.pack_start(_btn("+ Add class", lambda: self.edit_class(None), True), False, False, 0)
        bar.pack_start(_btn("From a photo of your timetable…", self.from_photo), False, False, 0)
        if self.d["classes"]:
            bar.pack_end(_btn("Clear timetable", self.clear_timetable), False, False, 0)
        box.pack_start(bar, False, False, 0)
        if not self.d["classes"]:
            box.pack_start(_label("No classes yet. Add them one by one, or choose a photo or screenshot of your timetable "
                                  "and VELTHON reads it for you (on this laptop: the photo isn't sent anywhere).",
                                  "st-empty", wrap=True), False, False, 0)
            return
        grid = Gtk.Grid(column_spacing=10, row_spacing=8, column_homogeneous=True)
        days = 7 if any(c.get("day", 0) >= 5 for c in self.d["classes"]) else 5
        today = dt.date.today().weekday()
        for i in range(days):
            col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
            h = _label(SHORT[i].upper(), "st-day")
            if i == today:
                h.get_style_context().add_class("st-today")
            col.pack_start(h, False, False, 0)
            for c in sorted((c for c in self.d["classes"] if c.get("day") == i), key=lambda c: c.get("start", "")):
                col.pack_start(self.class_chip(c), False, False, 0)
            grid.attach(col, i, 0, 1, 1)
        box.pack_start(grid, False, False, 0)
        box.show_all()

    def class_chip(self, c):
        ev = Gtk.EventBox()
        ev.get_style_context().add_class("st-chip")
        ev.set_tooltip_text("Click to change or remove")
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        top = Gtk.Box(spacing=6)
        dot = Gtk.DrawingArea()
        dot.set_size_request(8, 8)
        col = _rgba(S.colour(c.get("subject", ""), self.d))
        dot.connect("draw", lambda w, cr: (cr.set_source_rgba(col.red, col.green, col.blue, 1),
                                           cr.arc(4, 4, 4, 0, 6.3), cr.fill()))
        dot.set_valign(Gtk.Align.CENTER)
        top.pack_start(dot, False, False, 0)
        name = _label(c.get("subject", ""), "st-chip-t")
        name.set_ellipsize(3)
        top.pack_start(name, True, True, 0)
        v.pack_start(top, False, False, 0)
        room = f" · {c['room']}" if c.get("room") else ""
        v.pack_start(_label(f"{c.get('start', '')}–{c.get('end', '')}{room}", "st-chip-s"), False, False, 0)
        ev.add(v)
        ev.connect("button-press-event", lambda *_: self.edit_class(c))
        return ev

    def edit_class(self, c):
        dlg = Gtk.Dialog(title="Class", transient_for=self, modal=True)
        dlg.add_button("Cancel", Gtk.ResponseType.CANCEL)
        if c is not None:
            dlg.add_button("Remove", 2)
        dlg.add_button("Save", Gtk.ResponseType.OK).get_style_context().add_class("suggested-action")
        g = Gtk.Grid(column_spacing=10, row_spacing=10, margin=16)
        day = Gtk.ComboBoxText()
        for d in S.DAYS:
            day.append_text(d)
        day.set_active((c or {}).get("day", dt.date.today().weekday() if dt.date.today().weekday() < 5 else 0))
        subj, room = Gtk.Entry(text=(c or {}).get("subject", "")), Gtk.Entry(text=(c or {}).get("room", ""))
        start, end = Gtk.Entry(text=(c or {}).get("start", "09:00")), Gtk.Entry(text=(c or {}).get("end", "10:00"))
        subj.set_placeholder_text("e.g. Maths")
        for e in (start, end):
            e.set_width_chars(6)
        for r, (lab, w) in enumerate((("Subject", subj), ("Day", day), ("Starts", start), ("Ends", end), ("Room", room))):
            g.attach(Gtk.Label(label=lab, xalign=0), 0, r, 1, 1)
            g.attach(w, 1, r, 1, 1)
        dlg.get_content_area().add(g)
        dlg.show_all()
        r = dlg.run()
        if r == 2 and c is not None:
            self.d["classes"].remove(c)
            self.store()
        elif r == Gtk.ResponseType.OK and subj.get_text().strip():
            new = {"day": day.get_active(), "start": _norm(start.get_text(), "09:00"), "end": _norm(end.get_text(), "10:00"),
                   "subject": subj.get_text().strip(), "room": room.get_text().strip()}
            if c is not None:
                self.d["classes"][self.d["classes"].index(c)] = new
            else:
                self.d["classes"].append(new)
            self.store()
        dlg.destroy()

    def clear_timetable(self):
        if confirm(self, "Clear your timetable?", "Every class is removed. Exams and homework stay.", "Clear"):
            self.d["classes"] = []
            self.store()

    def from_photo(self):
        fc = Gtk.FileChooserDialog(title="A photo or screenshot of your timetable", transient_for=self,
                                   action=Gtk.FileChooserAction.OPEN)
        fc.add_buttons("Cancel", Gtk.ResponseType.CANCEL, "Read it", Gtk.ResponseType.OK)
        f = Gtk.FileFilter()
        f.set_name("Pictures")
        for m in ("image/png", "image/jpeg", "image/webp", "image/bmp", "image/tiff"):
            f.add_mime_type(m)
        fc.add_filter(f)
        pics = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_PICTURES)
        if pics and os.path.isdir(pics):
            fc.set_current_folder(pics)
        path = fc.get_filename() if fc.run() == Gtk.ResponseType.OK else None
        fc.destroy()
        if not path:
            return
        if not S.ocr_ready():
            if not confirm(self, "Read timetables from photos?",
                             "VELTHON needs its text reader for this (about 10 MB, added once). It works on this laptop: "
                             "your photo isn't sent anywhere.", "Add it"):
                return
        self.next_sub.set_text("Reading your timetable…")

        def work():
            msg, found = None, []
            try:
                if not S.ocr_ready():
                    r = subprocess.run(["pkexec", "/usr/lib/velthon/velthon-admin", "install", "ocr"], capture_output=True, text=True)
                    if r.returncode != 0 or not S.ocr_ready():
                        msg = C.friendly_error(r.stdout + r.stderr, "text reader")
                if msg is None:
                    found = S.parse_timetable(S.ocr(path))
            except Exception as e:
                msg = C.friendly_error(str(e), "timetable photo")
            GLib.idle_add(self.review, found, msg)
        threading.Thread(target=work, daemon=True).start()

    def review(self, found, msg):
        self.fill_hero()
        if msg or not found:
            m = Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.INFO, buttons=Gtk.ButtonsType.OK,
                                  text="No classes found in that picture" if not msg else "The photo couldn't be read")
            m.format_secondary_text(msg or "Try a straight, bright photo where the days and times are easy to see, or a "
                                    "screenshot of your school's timetable. You can also add classes by hand.")
            m.run()
            m.destroy()
            return False
        dlg = Gtk.Dialog(title="Classes found", transient_for=self, modal=True)
        dlg.set_default_size(560, 460)
        dlg.add_button("Cancel", Gtk.ResponseType.CANCEL)
        dlg.add_button(f"Add {len(found)} classes", Gtk.ResponseType.OK).get_style_context().add_class("suggested-action")
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin=14)
        v.pack_start(_label("Untick anything that was read wrong. You can change any class later by clicking it.", "st-sub", wrap=True),
                     False, False, 4)
        sc = Gtk.ScrolledWindow()
        sc.set_vexpand(True)
        lb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        checks = []
        for c in found:
            cb = Gtk.CheckButton(label=f"{S.DAYS[c['day']]}   {c['start']}–{c['end']}   {c['subject']}"
                                       + (f"   Room {c['room']}" if c.get("room") else ""))
            cb.set_active(True)
            checks.append((cb, c))
            lb.pack_start(cb, False, False, 0)
        sc.add(lb)
        v.pack_start(sc, True, True, 0)
        dlg.get_content_area().add(v)
        dlg.show_all()
        if dlg.run() == Gtk.ResponseType.OK:
            self.d["classes"] += [c for cb, c in checks if cb.get_active()]
            self.store()
        dlg.destroy()
        return False

    # ---------------------------------------------------------- exams & homework
    def fill_exams(self):
        box = self.clear("exams")
        bar = Gtk.Box(spacing=8)
        bar.pack_start(_btn("+ Add exam or homework", lambda: self.edit_exam(None), True), False, False, 0)
        box.pack_start(bar, False, False, 0)
        items = sorted(self.d["exams"], key=lambda e: (e.get("done", False), e.get("date", ""), e.get("time", "")))
        if not items:
            box.pack_start(_label("Nothing yet. Add your exams, quizzes, homework and projects: each gets a countdown, "
                                  "reminders, and a place in your study plan.", "st-empty", wrap=True), False, False, 0)
        for e in items:
            row = Gtk.Box(spacing=12)
            row.get_style_context().add_class("st-row")
            done = Gtk.CheckButton()
            done.set_active(bool(e.get("done")))
            done.set_tooltip_text("Done")
            done.connect("toggled", lambda b, e=e: (e.__setitem__("done", b.get_active()), self.store()))
            row.pack_start(done, False, False, 0)
            v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            v.pack_start(_label(f"{e.get('kind', 'Exam')}: {e.get('subject', '')}", "st-h"), False, False, 0)
            when = dt.date.fromisoformat(e["date"]).strftime("%A, %B %-d") if e.get("date") else ""
            v.pack_start(_label(f"{when}{'  ·  ' + e['time'] if e.get('time') else ''}{'  ·  ' + e['notes'] if e.get('notes') else ''}",
                                "st-sub"), False, False, 0)
            row.pack_start(v, True, True, 0)
            n = S.days_left(e)
            if n is not None and not e.get("done"):
                pill = _label("Today" if n == 0 else "Tomorrow" if n == 1 else f"in {n} days" if n > 0 else "Past",
                              "st-pill" if 0 <= n <= 3 else "st-pill-soft", 0.5)
                pill.set_valign(Gtk.Align.CENTER)
                row.pack_start(pill, False, False, 0)
            ed = _btn("Change", lambda e=e: self.edit_exam(e))
            ed.set_valign(Gtk.Align.CENTER)
            row.pack_start(ed, False, False, 0)
            box.pack_start(row, False, False, 0)
        box.show_all()

    def edit_exam(self, e):
        dlg = Gtk.Dialog(title="Exam or homework", transient_for=self, modal=True)
        dlg.add_button("Cancel", Gtk.ResponseType.CANCEL)
        if e is not None:
            dlg.add_button("Remove", 2)
        dlg.add_button("Save", Gtk.ResponseType.OK).get_style_context().add_class("suggested-action")
        g = Gtk.Grid(column_spacing=10, row_spacing=10, margin=16)
        kind = Gtk.ComboBoxText()
        for k in S.KINDS:
            kind.append_text(k)
        kind.set_active(S.KINDS.index((e or {}).get("kind", "Exam")) if (e or {}).get("kind", "Exam") in S.KINDS else 0)
        subj = Gtk.ComboBoxText.new_with_entry()
        for s in S.subjects(self.d):
            subj.append_text(s)
        subj.get_child().set_text((e or {}).get("subject", ""))
        cal = Gtk.Calendar()
        d0 = dt.date.fromisoformat(e["date"]) if e and e.get("date") else dt.date.today() + dt.timedelta(days=7)
        cal.select_month(d0.month - 1, d0.year)
        cal.select_day(d0.day)
        tm, notes = Gtk.Entry(text=(e or {}).get("time", "")), Gtk.Entry(text=(e or {}).get("notes", ""))
        tm.set_placeholder_text("e.g. 09:00 (optional)")
        notes.set_placeholder_text("Chapters, pages… (optional)")
        for r, (lab, w) in enumerate((("Type", kind), ("Subject", subj), ("Day", cal), ("Time", tm), ("Notes", notes))):
            g.attach(Gtk.Label(label=lab, xalign=0, valign=Gtk.Align.START), 0, r, 1, 1)
            g.attach(w, 1, r, 1, 1)
        dlg.get_content_area().add(g)
        dlg.show_all()
        r = dlg.run()
        if r == 2 and e is not None:
            self.d["exams"].remove(e)
            self.store()
        elif r == Gtk.ResponseType.OK and subj.get_child().get_text().strip():
            y, m, dd = cal.get_date()
            new = {"date": dt.date(y, m + 1, dd).isoformat(), "time": _norm(tm.get_text(), ""), "subject": subj.get_child().get_text().strip(),
                   "kind": kind.get_active_text(), "notes": notes.get_text().strip(), "done": (e or {}).get("done", False)}
            if e is not None:
                self.d["exams"][self.d["exams"].index(e)] = new
            else:
                self.d["exams"].append(new)
            self.store()
        dlg.destroy()

    # ---------------------------------------------------------- study plan
    def fill_plan(self):
        box = self.clear("plan")
        p = self.d["plan"]
        set_row = Gtk.Box(spacing=10)
        set_row.get_style_context().add_class("st-row")

        def spin(val, lo, hi, step, key):
            s = Gtk.SpinButton.new_with_range(lo, hi, step)
            s.set_value(val)
            s.connect("value-changed", lambda w: p.__setitem__(key, int(w.get_value())))
            return s
        frm, to = Gtk.Entry(text=p.get("from", "17:00")), Gtk.Entry(text=p.get("to", "21:00"))
        for e, key in ((frm, "from"), (to, "to")):
            e.set_width_chars(6)
            e.connect("changed", lambda w, key=key: p.__setitem__(key, _norm(w.get_text(), p.get(key))))
        block = Gtk.ComboBoxText()
        for m in (25, 45, 60):
            block.append(str(m), f"{m} min")
        block.set_active_id(str(p.get("block", 45)))
        block.connect("changed", lambda w: p.__setitem__("block", int(w.get_active_id())))
        for lab, w in (("Study between", frm), ("and", to), ("up to", spin(p.get("minutes_per_day", 90), 30, 360, 15, "minutes_per_day")),
                       ("min a day, in sessions of", block), ("starting", spin(p.get("days_before", 10), 2, 30, 1, "days_before")),
                       ("days before", None)):
            set_row.pack_start(_label(lab, "st-sub"), False, False, 0)
            if w:
                set_row.pack_start(w, False, False, 0)
        box.pack_start(set_row, False, False, 0)
        bar = Gtk.Box(spacing=8)
        bar.pack_start(_btn("Make my plan", self.make_plan, True), False, False, 0)
        bar.pack_start(_label("Plans around your classes; exams get more time than homework, and the nearest come first.",
                              "st-sub", wrap=True), True, True, 0)
        box.pack_start(bar, False, False, 0)
        prog = S.progress(self.d)
        if prog:
            pr = Gtk.Box(spacing=18)
            for subj, (a, t) in sorted(prog.items()):
                v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
                v.pack_start(_label(f"{subj}  {a}/{t}", "st-sub"), False, False, 0)
                lv = Gtk.LevelBar(min_value=0, max_value=max(1, t))
                lv.set_value(a)
                lv.set_size_request(140, 6)
                v.pack_start(lv, False, False, 0)
                pr.pack_start(v, False, False, 0)
            box.pack_start(pr, False, False, 6)
        upcoming = [s for s in self.d["sessions"] if s.get("date", "") >= dt.date.today().isoformat()]
        if not upcoming:
            box.pack_start(_label("No study sessions planned. Add an exam or homework, then press Make my plan.", "st-empty", wrap=True),
                           False, False, 0)
        last = None
        for s in sorted(upcoming, key=lambda s: (s["date"], s["time"]))[:60]:
            if s["date"] != last:
                last = s["date"]
                d = dt.date.fromisoformat(last)
                head = "Today" if d == dt.date.today() else "Tomorrow" if d == dt.date.today() + dt.timedelta(days=1) else d.strftime("%A, %B %-d")
                box.pack_start(_label(head.upper(), "st-day"), False, False, 4)
            row = Gtk.Box(spacing=12)
            row.get_style_context().add_class("st-row")
            cb = Gtk.CheckButton()
            cb.set_active(bool(s.get("done")))
            cb.connect("toggled", lambda b, s=s: (s.__setitem__("done", b.get_active()), self.store()))
            row.pack_start(cb, False, False, 0)
            row.pack_start(_label(f"{s['time']}  ·  {s.get('subject', '')}", "st-h"), False, False, 0)
            row.pack_start(_label(f"{s.get('minutes', 45)} min, for the {s.get('for', '').split(' ')[0].lower()} on "
                                  f"{dt.date.fromisoformat(s['for'].split(' ')[-1]).strftime('%a %b %-d')}"
                                  if s.get("for") else f"{s.get('minutes', 45)} min", "st-sub"), True, True, 0)
            go = _btn("Start", lambda s=s: self.start_session(s))
            row.pack_end(go, False, False, 0)
            box.pack_start(row, False, False, 0)
        box.show_all()

    def make_plan(self):
        self.d = S.make_plan(self.d)
        self.store()
        n = len([s for s in self.d["sessions"] if not s.get("done")])
        self.next_sub.set_text(f"Your plan has {n} study sessions. They're in your Calendar, and VELTHON reminds you." if n
                               else "Nothing to plan: add exams or homework with a date first.")

    def start_session(self, s):
        """A focus timer for the session (it rings even if Study is closed)."""
        mins = int(s.get("minutes", 45))
        subprocess.run(["systemd-run", "--user", "--unit=velthon-study-timer", "--collect", f"--on-active={mins}m", "notify-send",
                        "-a", "Study", "-u", "critical", "-i", "alarm-symbolic", "Study session done",
                        f"{mins} minutes of {s.get('subject', '')}. Take a short break."], capture_output=True)
        subprocess.run(["swaync-client", "-dn"], capture_output=True)       # quiet while you study
        subprocess.Popen(["sh", "-c", f"sleep {mins * 60}; swaync-client -df"], start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.next_sub.set_text(f"Studying {s.get('subject', '')} for {mins} minutes. Notifications are quiet until then.")

    # ---------------------------------------------------------- reminders
    def fill_remind(self):
        box = self.clear("remind")
        r = self.d["remind"]

        def row(title, sub, widget):
            b = Gtk.Box(spacing=12)
            b.get_style_context().add_class("st-row")
            v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            v.pack_start(_label(title, "st-h"), False, False, 0)
            v.pack_start(_label(sub, "st-sub", wrap=True), False, False, 0)
            b.pack_start(v, True, True, 0)
            widget.set_valign(Gtk.Align.CENTER)
            b.pack_end(widget, False, False, 0)
            box.pack_start(b, False, False, 0)

        def switch(key):
            s = Gtk.Switch(active=bool(r.get(key)))
            s.connect("notify::active", lambda w, _p: (r.__setitem__(key, w.get_active()), S.save(self.d)))
            return s
        cls = Gtk.ComboBoxText()
        for v, t in (("0", "Off"), ("5", "5 min before"), ("10", "10 min before"), ("15", "15 min before"), ("30", "30 min before")):
            cls.append(v, t)
        cls.set_active_id(str(r.get("class", 10)))
        cls.connect("changed", lambda w: (r.__setitem__("class", int(w.get_active_id())), S.save(self.d)))
        row("Before each class", "A notice with the subject and room.", cls)
        row("The evening before an exam", "At 6 pm the day before, with what's on it.", switch("exam_day_before"))
        row("One hour before an exam", "So you leave on time.", switch("exam_hour"))
        row("Study sessions", "When a session from your plan starts.", switch("study"))
        box.show_all()


def confirm(parent, title, body, yes):
    m = Gtk.MessageDialog(transient_for=parent, modal=True, message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.NONE,
                          text=title)
    m.format_secondary_text(body)
    m.add_button("Cancel", Gtk.ResponseType.CANCEL)
    m.add_button(yes, Gtk.ResponseType.OK).get_style_context().add_class("suggested-action")
    ok = m.run() == Gtk.ResponseType.OK
    m.destroy()
    return ok


def _norm(text, default):
    """'9', '9.30', '930', '9:30 pm' → 'HH:MM' (or the default)."""
    import re
    t = (text or "").strip().lower()
    if not t:
        return default
    m = re.match(r"^(\d{1,2})(?:[:.h]?(\d{2}))?\s*(am|pm)?$", t)
    if not m:
        return default
    h, mi, ap = int(m.group(1)), int(m.group(2) or 0), m.group(3)
    if ap == "pm" and h < 12:
        h += 12
    if ap == "am" and h == 12:
        h = 0
    return f"{h % 24:02d}:{min(mi, 59):02d}" if h < 24 else default


def main():
    page = sys.argv[1] if len(sys.argv) > 1 else None
    lock = C.single_instance("study")
    if not lock:
        return
    Study(page)
    Gtk.main()


if __name__ == "__main__":
    main()
