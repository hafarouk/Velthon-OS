"""The Today page on the desktop: a column of glass cards beside the clock.

Weather (now, high and low, the next days), Up next (calendar), an important note you pin to the desktop,
small indicators (storage, memory, updates, quiet hours) and Ask AI (the AI service you chose in Settings › AI)."""
import datetime
import json
import os
import shutil

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk, Pango  # noqa: E402

from velthon import common as C  # noqa: E402

WIDTH = 330


def _events(n=3):
    try:
        evs = json.load(open(os.path.expanduser("~/.local/share/velthon/events.json")))
    except Exception:
        return []
    now = datetime.datetime.now()
    out = []
    for i in range(30):
        d = now.date() + datetime.timedelta(days=i)
        for t, what in sorted(evs.get(d.isoformat(), []), key=lambda e: e[0] or ""):
            if i == 0 and t and t < now.strftime("%H:%M"):
                continue
            day = "Today" if i == 0 else "Tomorrow" if i == 1 else d.strftime("%a %b %-d")
            out.append((f"{day} {t}".strip(), what))
            if len(out) >= n:
                return out
    return out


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
        .td-head {{ color: {t['accent']}; font-size: 11px; font-weight: 600; letter-spacing: 1px; }}
        .td-big {{ color: #FFFFFF; font-size: 30px; font-weight: 300; }}
        .td-txt {{ color: rgba(255,255,255,0.92); font-size: 14px; }}
        .td-sub {{ color: rgba(255,255,255,0.62); font-size: 12px; }}
        .td-when {{ color: {t['accent']}; font-size: 13px; font-weight: 600; }}
        .td-chip {{ background: rgba(255,255,255,0.08); border-radius: 12px; padding: 6px 8px; }}
        .td-chipv {{ color: #FFFFFF; font-size: 12px; font-weight: 500; }}
        .td-ask {{ background: rgba(255,255,255,0.10); border: 1px solid alpha({t['accent']}, 0.55); border-radius: 22px; padding: 9px 14px; }}
        .td-ask label {{ color: rgba(255,255,255,0.85); font-size: 14px; }}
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
        self.wx = Card("Weather", "Weather", lambda: C.run("velthon-settings", "weather"))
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
        row.pack_start(self.wx_temp, False, False, 0)
        row.pack_start(col, True, True, 0)
        self.wx.box.pack_start(row, False, False, 0)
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
        for w in (ask, self.wx, self.ev, self.note, self.chips):
            self.pack_start(w, False, False, 0)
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
        for icon, value in (("Files", f"{du.free / 1e9:.1f} GB free"), ("Spaces", f"Memory {used}%"),
                            ("Download", upd_v), ("Quiet", "Quiet on" if C.quiet_now() else "Quiet off")):
            self.chips.pack_start(self.chip(icon, value), True, True, 0)
        self.chips.show_all()
        try:
            from velthon import ai
            ok, who = ai.ready()
            self.ask_label.set_text(f"Ask {who.split(' (')[0]}…" if ok else "Ask AI anything…")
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


class Quick(Gtk.Box):
    """Under the clock, as on the launcher's swipe-down panel: Recent apps, VIP, and direct access to settings and
    to your Personal and Work apps."""

    def __init__(self):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.set_halign(Gtk.Align.START)
        self.set_margin_top(16)
        C.apply_css("""
        .qk-lab { font-size: 11px; font-weight: 600; letter-spacing: 1px; min-width: 64px; }
        .qk-recent { color: #8FD0FF; } .qk-vip { color: #F2B640; } .qk-quick { color: rgba(255,255,255,0.75); }
        .qk-btn { background: rgba(12,14,22,0.40); border: 1px solid rgba(255,255,255,0.10); border-radius: 12px; padding: 4px; }
        .qk-btn:hover { background: rgba(255,255,255,0.16); }
        .qk-chip { background: rgba(12,14,22,0.40); border: 1px solid rgba(255,255,255,0.10); border-radius: 16px; padding: 4px 10px; }
        .qk-chip:hover { background: rgba(255,255,255,0.16); }
        .qk-chip label { color: #FFFFFF; font-size: 12px; }
        .qk-hint { color: rgba(255,255,255,0.55); font-size: 12px; }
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
        for icon, name, cmd in (("Wifi", "Wi\u2011Fi", ["velthon-settings", "wifi"]), ("Bluetooth", "Bluetooth", ["velthon-settings", "bluetooth"]),
                                ("Speaker", "Sound", ["velthon-settings", "sound"]), ("Display", "Display", ["velthon-settings", "display"]),
                                ("Settings", "Settings", ["velthon-settings"]), ("AllApps", "Personal", ["velthon-launchpad"]),
                                ("Document", "Work", ["velthon-launchpad", "--folder", "Work"]),
                                ("Power", "Power", ["velthon-session", "power"])):
            b = Gtk.Button()
            b.get_style_context().add_class("v-flat")
            bx = Gtk.Box(spacing=6)
            bx.get_style_context().add_class("qk-chip")
            bx.pack_start(Gtk.Image.new_from_pixbuf(C.vicon_pixbuf(icon, 14, C.theme()["accent"], style="line")), False, False, 0)
            bx.pack_start(Gtk.Label(label=name), False, False, 0)
            b.add(bx)
            b.connect("clicked", lambda _b, c=cmd: C.run(*c))
            q.pack_start(b, False, False, 0)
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
