"""VELTHON lock screen — the VELTHON launcher's lock screen on the laptop.

Deep navy, the launcher's clock on the left (tall narrow digits cut straight, a gold line on the cut that is exactly
as wide as the text under it), then the date and weather, Wi-Fi and battery, and the next event (its time in gold,
then its title). Under that: who is signed in, and the password box (with Show password and a Caps Lock warning).
No verse, nothing religious.

It locks the screen with the secure ext-session-lock protocol (gtk-session-lock): nothing behind it can be reached
until the right password is typed. The password is checked by the system's own checker (unix_chkpwd, the same one
the sign-in screen uses), with PAM as a second way. If the session lock can't be taken, swaylock is used instead,
so the laptop is never left unlocked.

  velthon-lock            lock now
  velthon-lock --preview  the same screen in an ordinary window for a few seconds (for the self-test screenshots)
"""
import ctypes
import ctypes.util
import datetime
import glob
import json
import os
import pwd
import subprocess
import sys
import threading
import time

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk  # noqa: E402
import cairo  # noqa: E402

sys.path.insert(0, "/usr/lib/velthon")
from velthon import common as C  # noqa: E402
from velthon import clockface  # noqa: E402
from velthon import quotes  # noqa: E402
from velthon import weatherfx  # noqa: E402

GLib.set_prgname("velthon-lock")
PREVIEW = "--preview" in sys.argv
USER = pwd.getpwuid(os.getuid())
NAVY_TOP, NAVY_BOTTOM = (0x0B / 255, 0x1A / 255, 0x3A / 255), (0x05 / 255, 0x0C / 255, 0x1F / 255)
GOLD = "#F2B640"

CSS = f"""
.lk-root {{ background: transparent; }}
.lk-status {{ color: rgba(255,255,255,0.94); font-size: 17px; }}
.lk-info {{ color: #9CCBF5; }}
.lk-icon {{ font-family: FontAwesome, "Font Awesome 6 Free", "Font Awesome"; font-size: 15px; }}
.lk-sep {{ color: {GOLD}; font-size: 18px; font-weight: 300; margin: 0 12px; }}
.lk-when {{ color: {GOLD}; font-size: 17px; font-weight: 400; }}
.lk-what {{ color: rgba(255,255,255,0.94); font-size: 17px; }}
.lk-ampm {{ color: {GOLD}; font-size: 34px; font-weight: 300; }}
.lk-quote {{ color: rgba(255,255,255,0.90); font-size: 19px; font-weight: 300; padding-bottom: 8px;
             border-bottom: 2px solid {GOLD}; }}
.lk-name {{ color: #FFFFFF; font-size: 16px; font-weight: 400; }}
.lk-sub {{ color: rgba(255,255,255,0.55); font-size: 12px; }}
.lk-entry {{ background: rgba(255,255,255,0.08); color: #FFFFFF; border: 1px solid rgba(255,255,255,0.22);
             border-radius: 12px; padding: 8px 14px; font-size: 16px; caret-color: {GOLD}; box-shadow: none; }}
.lk-entry:focus {{ border-color: {GOLD}; }}
.lk-go {{ background: {GOLD}; color: #14110A; border-radius: 12px; border: none; padding: 6px 16px; font-weight: 400; box-shadow: none; }}
.lk-go:hover {{ background: #F8C75E; }}
.lk-show {{ color: rgba(255,255,255,0.7); font-size: 13px; }}
.lk-show check {{ border-color: rgba(255,255,255,0.4); }}
.lk-msg {{ color: #FF8A7A; font-size: 14px; font-weight: 400; }}
.lk-caps {{ color: {GOLD}; font-size: 13px; }}
"""


# ------------------------------------------------------------------ what the screen shows

def network():
    up = []
    for d in glob.glob("/sys/class/net/*"):
        n = os.path.basename(d)
        if n == "lo" or n.startswith(("docker", "veth", "waydroid", "virbr", "br-")):
            continue
        try:
            if open(os.path.join(d, "operstate")).read().strip() == "up":
                up.append(os.path.isdir(os.path.join(d, "wireless")))
        except OSError:
            pass
    if True in up:
        return "Wi-Fi", ""
    if up:
        return "Ethernet", ""
    return "Offline", ""


def battery():
    for d in sorted(glob.glob("/sys/class/power_supply/BAT*")):
        try:
            pct = int(open(os.path.join(d, "capacity")).read().strip())
            charging = open(os.path.join(d, "status")).read().strip() in ("Charging", "Full")
            return pct, charging
        except (OSError, ValueError):
            continue
    return None


def next_event():
    try:
        evs = json.load(open(os.path.expanduser("~/.local/share/velthon/events.json")))
    except Exception:
        return None
    now = datetime.datetime.now()
    today = now.date()
    for i in range(15):
        d = today + datetime.timedelta(days=i)
        for t, what, *_ in sorted(evs.get(d.isoformat(), []), key=lambda e: e[0] or ""):
            if i == 0 and t and t < now.strftime("%H:%M"):
                continue
            day = "Today" if i == 0 else "Tomorrow" if i == 1 else d.strftime("%a, %b %-d")
            when = day
            if t:
                try:
                    hh, mm = map(int, t.split(":"))
                    when += " " + (f"{hh:02d}:{mm:02d}" if C.settings().get("clock24") else
                                   f"{(hh % 12) or 12}:{mm:02d} {'AM' if hh < 12 else 'PM'}")
                except ValueError:
                    when += " " + t
            return when, what
    return None


def full_name():
    g = (USER.pw_gecos or "").split(",")[0].strip()
    return g or USER.pw_name


# ------------------------------------------------------------------ checking the password

def check_chkpwd(pw):
    """0 = right, 1 = wrong, 2 = could not check this way."""
    for helper in ("/usr/sbin/unix_chkpwd", "/sbin/unix_chkpwd"):
        if os.path.exists(helper):
            try:
                p = subprocess.run([helper, USER.pw_name, "nullok"], input=pw.encode() + b"\0",
                                   capture_output=True, timeout=20)
            except Exception:
                return 2
            if p.returncode == 0:
                return 0
            # 7 = PAM_AUTH_ERR (wrong password); anything else means the helper itself could not check
            return 1 if p.returncode in (7, 10, 13) else 2
    return 2


class _PamMessage(ctypes.Structure):
    _fields_ = [("msg_style", ctypes.c_int), ("msg", ctypes.c_char_p)]


class _PamResponse(ctypes.Structure):
    _fields_ = [("resp", ctypes.c_char_p), ("resp_retcode", ctypes.c_int)]


_CONV = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_int, ctypes.POINTER(ctypes.POINTER(_PamMessage)),
                         ctypes.POINTER(ctypes.POINTER(_PamResponse)), ctypes.c_void_p)


class _PamConv(ctypes.Structure):
    _fields_ = [("conv", _CONV), ("appdata_ptr", ctypes.c_void_p)]


def check_pam(pw):
    try:
        libpam = ctypes.CDLL(ctypes.util.find_library("pam") or "libpam.so.0")
        libc = ctypes.CDLL(ctypes.util.find_library("c") or "libc.so.6")
    except OSError:
        return 2
    libc.calloc.restype = ctypes.c_void_p
    libc.strdup.restype = ctypes.c_void_p
    libc.strdup.argtypes = [ctypes.c_char_p]

    @_CONV
    def conv(n, msgs, resp, _data):
        addr = libc.calloc(n, ctypes.sizeof(_PamResponse))
        arr = ctypes.cast(addr, ctypes.POINTER(_PamResponse))
        for i in range(n):
            if msgs[i].contents.msg_style == 1:      # PAM_PROMPT_ECHO_OFF
                arr[i].resp = ctypes.cast(libc.strdup(pw.encode()), ctypes.c_char_p)
                arr[i].resp_retcode = 0
        resp[0] = arr
        return 0

    handle = ctypes.c_void_p()
    service = b"velthon-lock" if os.path.exists("/etc/pam.d/velthon-lock") else b"swaylock"
    rc = libpam.pam_start(service, USER.pw_name.encode(), ctypes.byref(_PamConv(conv, None)), ctypes.byref(handle))
    if rc != 0:
        return 2
    rc = libpam.pam_authenticate(handle, 0)
    libpam.pam_end(handle, rc)
    return 0 if rc == 0 else 1


def password_ok(pw):
    r = check_chkpwd(pw)
    if r == 2:
        r = check_pam(pw)
    return r == 0


# ------------------------------------------------------------------ the screen

SAVER_EVERY = 20         # seconds each line stays on the screensaver


class LockView(Gtk.Overlay):
    def __init__(self, main, on_unlock, saver=False):
        super().__init__()
        self.main, self.on_unlock, self.saver = main, on_unlock, saver
        self.t0 = time.time()
        self.weather = C.weather_cached()
        bg = Gtk.DrawingArea()
        bg.connect("draw", self.paint)
        self.add(bg)
        self.bg = bg
        # the weather outside moves across the lock screen for a few seconds, again every 30 minutes while it lasts
        # and at once when it changes; otherwise still, so a locked laptop doesn't spend its battery on it
        self.fx = None
        if main and weatherfx.enabled():
            try:
                self.fx = weatherfx.Fx()
                self.fx.set_weather(self.weather)
            except Exception:
                self.fx = None
        self.fx_until = time.time() + weatherfx.BRIEF_SECONDS
        self._fx_timer = None
        if self.fx is not None:
            self.fx_start()
            GLib.timeout_add_seconds(weatherfx.REPEAT_SECONDS, lambda: (self.wake_fx(), True)[1])
        if not main:          # second screens: navy only
            return
        try:
            mon = Gdk.Display.get_default().get_monitor(0).get_geometry()
            sw, sh = mon.width, mon.height
        except Exception:
            sw, sh = 1366, 768
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        col.set_halign(Gtk.Align.START)
        col.set_valign(Gtk.Align.CENTER)
        col.set_margin_start(max(48, int(sw * 0.075)))
        col.set_margin_bottom(int(sh * 0.04))
        size = int(max(120, min(300, sh * 0.27)))
        self.clock = clockface.Clock(size, line_to_edge=False)
        self.clock.set_halign(Gtk.Align.START)
        crow = Gtk.Box(spacing=16)
        crow.set_halign(Gtk.Align.START)
        crow.pack_start(self.clock, False, False, 0)
        self.ampm = Gtk.Label()                          # AM / PM beside the digits in 12-hour time
        self.ampm.get_style_context().add_class("lk-ampm")
        self.ampm.set_no_show_all(True)
        self.ampm.set_valign(Gtk.Align.START)
        self.ampm.set_margin_top(int(size * 0.14))
        crow.pack_start(self.ampm, False, False, 0)
        col.pack_start(crow, False, False, 0)

        # under the line, small: date and weather | Wi-Fi | battery
        info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        info.set_halign(Gtk.Align.START)
        status = Gtk.Box()
        status.set_margin_top(20)
        self.date = Gtk.Label()
        self.net_icon, self.net = Gtk.Label(), Gtk.Label()
        self.bat, self.bat_icon = Gtk.Label(), Gtk.Label()
        self.sep2 = Gtk.Label(label="|")
        for w, cls in ((self.date, "lk-status"), (Gtk.Label(label="|"), "lk-sep"), (self.net_icon, "lk-icon"),
                       (self.net, "lk-status"), (self.sep2, "lk-sep"), (self.bat, "lk-status"), (self.bat_icon, "lk-icon")):
            w.get_style_context().add_class(cls)
            if w in (self.net_icon, self.net, self.bat, self.bat_icon):
                w.get_style_context().add_class("lk-status")
                w.get_style_context().add_class("lk-info")
            status.pack_start(w, False, False, 0)
        for x in (self.sep2, self.bat, self.bat_icon):
            x.set_no_show_all(True)       # shown only on a PC with a battery (show_all mustn't bring them back)
        self.net_icon.set_margin_end(8)
        self.bat_icon.set_margin_start(8)
        info.pack_start(status, False, False, 0)
        # the next event: its time in gold, then its title
        self.ev = Gtk.Box()
        self.ev.set_margin_top(10)
        self.when, self.what = Gtk.Label(), Gtk.Label()
        self.what.set_ellipsize(3)
        self.what.set_max_width_chars(44)
        self.when.get_style_context().add_class("lk-when")
        self.what.get_style_context().add_class("lk-what")
        self.what.set_margin_start(12)
        self.ev.pack_start(self.when, False, False, 0)
        self.ev.pack_start(self.what, False, False, 0)
        self.ev.set_no_show_all(True)
        info.pack_start(self.ev, False, False, 0)
        col.pack_start(info, False, False, 0)
        info.connect("size-allocate", lambda w, r: GLib.idle_add(self.clock.set_line_width, r.width))
        # a line for your profile (Work, Study, Everyday, Web & media), underlined in gold: the same one the message
        # bar and the screensaver show
        self.quote = Gtk.Label(xalign=0)
        self.quote.set_line_wrap(True)
        self.quote.set_max_width_chars(52)
        self.quote.set_halign(Gtk.Align.START)
        self.quote.get_style_context().add_class("lk-quote")
        self.quote.set_margin_top(22)
        col.pack_start(self.quote, False, False, 0)

        if saver:
            # the screensaver: this same screen without the password, with slow light moving across it and the
            # profile's lines taking turns (fading out and in)
            self.add_overlay(col)
            self.q_idx = -1
            self.tick()
            GLib.timeout_add_seconds(5, self.tick)
            C.refresh_weather(self.got_weather)
            GLib.timeout_add_seconds(300, lambda: (C.refresh_weather(self.got_weather), True)[1])
            fps = 6 if C.hardware().get("tier") == "light" else 10
            GLib.timeout_add(int(1000 / fps), self.saver_tick)
            return

        # who is signed in, and the password
        who = Gtk.Box(spacing=12)
        who.set_margin_top(int(sh * 0.06))
        who.pack_start(self.avatar(40), False, False, 0)
        names = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        names.set_valign(Gtk.Align.CENTER)
        n = Gtk.Label(label=full_name(), xalign=0)
        n.get_style_context().add_class("lk-name")
        s = Gtk.Label(label="Locked · type your password to unlock", xalign=0)
        s.get_style_context().add_class("lk-sub")
        names.pack_start(n, False, False, 0)
        names.pack_start(s, False, False, 0)
        who.pack_start(names, False, False, 0)
        col.pack_start(who, False, False, 0)

        row = Gtk.Box(spacing=8)
        row.set_margin_top(12)
        self.entry = Gtk.Entry(visibility=False, placeholder_text="Password")
        self.entry.set_size_request(300, -1)
        self.entry.get_style_context().add_class("lk-entry")
        self.entry.connect("activate", self.try_unlock)
        self.entry.connect("key-press-event", self.on_key)
        self.go = Gtk.Button(label="Unlock")
        self.go.get_style_context().add_class("lk-go")
        self.go.connect("clicked", self.try_unlock)
        self.spin = Gtk.Spinner()
        row.pack_start(self.entry, False, False, 0)
        row.pack_start(self.go, False, False, 0)
        row.pack_start(self.spin, False, False, 0)
        col.pack_start(row, False, False, 0)
        opts = Gtk.Box(spacing=16)
        opts.set_margin_top(8)
        show = Gtk.CheckButton(label="Show password")
        show.get_style_context().add_class("lk-show")
        show.connect("toggled", lambda b: self.entry.set_visibility(b.get_active()))
        self.caps = Gtk.Label(label="Caps Lock is on")
        self.caps.get_style_context().add_class("lk-caps")
        self.caps.set_no_show_all(True)
        opts.pack_start(show, False, False, 0)
        opts.pack_start(self.caps, False, False, 0)
        col.pack_start(opts, False, False, 0)
        self.msg = Gtk.Label(xalign=0)
        self.msg.get_style_context().add_class("lk-msg")
        self.msg.set_margin_top(6)
        col.pack_start(self.msg, False, False, 0)

        self.add_overlay(col)
        self.tick()
        GLib.timeout_add_seconds(5, self.tick)
        if not PREVIEW:
            C.refresh_weather(self.got_weather)
            GLib.timeout_add_seconds(300, lambda: (C.refresh_weather(self.got_weather), True)[1])
        keymap = Gdk.Keymap.get_for_display(Gdk.Display.get_default())
        keymap.connect("state-changed", lambda k: self.caps.set_visible(k.get_caps_lock_state()))
        self.caps.set_visible(keymap.get_caps_lock_state())

    def avatar(self, size):
        area = Gtk.DrawingArea()
        area.set_size_request(size, size)
        face = None
        for f in ("~/.face", "~/.face.icon"):
            p = os.path.expanduser(f)
            if os.path.exists(p):
                try:
                    face = GdkPixbuf.Pixbuf.new_from_file_at_scale(p, size, size, False)
                except Exception:
                    face = None
                break
        letter = (full_name()[:1] or "?").upper()

        def draw(w, cr):
            cr.arc(size / 2, size / 2, size / 2 - 1, 0, 6.2832)
            cr.save()
            cr.clip_preserve()
            if face:
                Gdk.cairo_set_source_pixbuf(cr, face, 0, 0)
                cr.paint()
            else:
                cr.set_source_rgb(0.12, 0.20, 0.38)
                cr.fill_preserve()
            cr.restore()
            cr.set_source_rgb(0xF2 / 255, 0xB6 / 255, 0x40 / 255)
            cr.set_line_width(2)
            cr.stroke()
            if not face:
                cr.select_font_face("Inter", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
                cr.set_font_size(size * 0.44)
                e = cr.text_extents(letter)
                cr.move_to(size / 2 - e.width / 2 - e.x_bearing, size / 2 - e.height / 2 - e.y_bearing)
                cr.set_source_rgb(1, 1, 1)
                cr.show_text(letter)
            return False
        area.connect("draw", draw)
        return area

    def paint(self, w, cr):
        a = w.get_allocation()
        g = cairo.LinearGradient(0, 0, 0, a.height)
        g.add_color_stop_rgb(0, *NAVY_TOP)
        g.add_color_stop_rgb(1, *NAVY_BOTTOM)
        cr.set_source(g)
        cr.paint()
        # a very soft glow behind the clock, so the navy isn't flat
        r = cairo.RadialGradient(a.width * 0.22, a.height * 0.36, 0, a.width * 0.22, a.height * 0.36, a.width * 0.6)
        r.add_color_stop_rgba(0, 0.25, 0.38, 0.70, 0.22)
        r.add_color_stop_rgba(1, 0.25, 0.38, 0.70, 0.0)
        cr.set_source(r)
        cr.paint()
        if self.saver:
            # two soft lights drifting slowly across the navy
            import math
            t = time.time() - self.t0
            W, H = a.width, a.height
            for i, (rr, gg, bb) in enumerate(((1.0, 0.78, 0.25), (0.45, 0.65, 1.0))):
                x = W * (0.3 + 0.4 * i) + math.sin(t / (23 + 9 * i) + i) * W * 0.18
                y = H * (0.35 + 0.25 * i) + math.cos(t / (31 + 7 * i)) * H * 0.12
                rg = cairo.RadialGradient(x, y, 0, x, y, max(W, H) * 0.45)
                rg.add_color_stop_rgba(0, rr, gg, bb, 0.16)
                rg.add_color_stop_rgba(1, rr, gg, bb, 0)
                cr.set_source(rg)
                cr.paint()
        if self.fx is not None and self._fx_timer:
            try:
                self.fx.draw(cr, a.width, a.height)
            except Exception:
                self.fx = None
        return False

    def got_weather(self, w):
        if w:
            self.weather = w
            if self.fx is not None:
                before = self.fx.kind
                self.fx.set_weather(w)
                if self.fx.kind != before and self.fx.kind:   # the weather changed while locked: show it now
                    self.wake_fx()
        self.tick()
        return False

    # ---------------------------------------------------------- moving weather
    def fx_start(self):
        if self.fx is None or self._fx_timer or not self.fx.moving():
            return
        f = weatherfx.fps()
        if self.fx.kind in ("fog", "hot"):
            f = min(f, 8)
        self._fx_timer = GLib.timeout_add(int(1000 / f), self.fx_tick)

    def fx_tick(self):
        if time.time() > self.fx_until and not weatherfx.always():
            self._fx_timer = None
            self.bg.queue_draw()
            return False
        self.fx.step()
        self.bg.queue_draw()
        return True

    def wake_fx(self):
        if self.fx is not None:
            self.fx_until = time.time() + weatherfx.BRIEF_SECONDS
            self.fx_start()
        return False

    def tick(self):
        h24 = C.settings().get("clock24")
        self.clock.set_text(time.strftime("%H:%M" if h24 else "%-I:%M"), "" if h24 else time.strftime("%p").upper())
        self.ampm.hide()                          # drawn by the clock itself, right beside the digits
        try:
            if self.saver:
                lines = quotes.lines(C.settings().get("mode", "everyday")) or [quotes.current()]
                q = lines[int(time.time() // SAVER_EVERY) % len(lines)]
            else:
                q = quotes.current()
        except Exception:
            q = ""
        self.quote.set_text(q)
        self.quote.set_visible(bool(q) and (self.saver or C.settings().get("lock_quote", True)))
        w = self.weather
        wx = f"{w['temp']}°  {C.weather_label(w['code'])}" if w else ""
        self.date.set_text(time.strftime("%a, %b %-d") + (f"  ·  {wx}" if wx else ""))
        net, icon = network()
        self.net.set_text(net)
        self.net_icon.set_text(icon)
        b = battery()
        for x in (self.sep2, self.bat, self.bat_icon):
            x.set_visible(b is not None)
        if b:
            pct, charging = b
            self.bat.set_text(f"{pct}%")
            self.bat_icon.set_text("" if charging else ("" if pct > 85 else "" if pct > 60 else
                                                             "" if pct > 35 else "" if pct > 12 else ""))
        ev = next_event()
        self.ev.set_visible(ev is not None)
        if ev:
            self.when.set_text(ev[0])
            self.what.set_text(ev[1])
            self.when.show()
            self.what.show()
        return True

    def saver_tick(self):
        """The screensaver's motion: the lights move, and each line fades out and the next fades in."""
        self.bg.queue_draw()
        phase = (time.time() % SAVER_EVERY) / SAVER_EVERY
        self.quote.set_opacity(max(0.0, min(1.0, phase * 8, (1 - phase) * 8)))
        idx = int(time.time() // SAVER_EVERY)
        if idx != self.q_idx:
            self.q_idx = idx
            self.tick()
        return True

    def on_key(self, w, e):
        # Enter unlocks however the keyboard sends it (some on-screen and virtual keyboards send a bare CR)
        if e.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter, Gdk.KEY_ISO_Enter) or (e.string or "") in ("\r", "\n"):
            self.try_unlock()
            return True
        if e.keyval == Gdk.KEY_Escape:
            self.entry.set_text("")
            self.msg.set_text("")
            return True
        if self.msg.get_text():
            self.msg.set_text("")
        return False

    def try_unlock(self, *_):
        pw = self.entry.get_text().rstrip("\r\n")
        if self.spin.get_property("active"):
            return
        self.entry.set_sensitive(False)
        self.go.set_sensitive(False)
        self.spin.start()
        self.msg.set_text("")

        def work():
            ok = PREVIEW or password_ok(pw)
            GLib.idle_add(self.done, ok)
        threading.Thread(target=work, daemon=True).start()

    def done(self, ok):
        print(f"velthon-lock: password {'accepted' if ok else 'not accepted'}", file=sys.stderr, flush=True)
        self.spin.stop()
        if ok:
            self.fails = 0
            self.on_unlock()
            return False
        self.entry.set_text("")
        # guessing protection: after 3 wrong tries, wait a little longer each time (up to a minute)
        self.fails = getattr(self, "fails", 0) + 1
        wait = 0 if self.fails < 3 else min(60, 10 * (self.fails - 2))
        if wait == 0:
            self.entry.set_sensitive(True)
            self.go.set_sensitive(True)
            self.msg.set_text("Wrong password — try again. Tick Show password to see what you type.")
            self.entry.grab_focus()
            return False
        self.left = wait

        def tick():
            if self.left <= 0:
                self.entry.set_sensitive(True)
                self.go.set_sensitive(True)
                self.msg.set_text("Wrong password — try again.")
                self.entry.grab_focus()
                return False
            self.msg.set_text(f"Too many wrong tries. Try again in {self.left} s.")
            self.left -= 1
            return True
        tick()
        GLib.timeout_add_seconds(1, tick)
        return False


def fallback(why=""):
    """The session lock isn't available: lock with swaylock rather than leave the laptop open."""
    print(f"velthon-lock: using swaylock: {why}", file=sys.stderr, flush=True)
    os.execvp("swaylock", ["swaylock", "-f", "-c", "0B1A3A", "--indicator-radius", "70", "--ring-color", "F2B640",
                           "--inside-color", "0B1A3Acc", "--key-hl-color", "F4EFE2", "--line-color", "00000000",
                           "--text-color", "F4EFE2", "--font", "Inter"])


def main():
    C.apply_css(CSS)
    display = Gdk.Display.get_default()
    if PREVIEW:
        win = Gtk.Window(title="VELTHON lock screen")
        win.set_decorated(False)
        win.fullscreen()
        view = LockView(True, Gtk.main_quit)
        win.add(view)
        win.show_all()
        view.entry.grab_focus()
        GLib.timeout_add_seconds(int(os.environ.get("VELTHON_LOCK_PREVIEW_S", "12")), Gtk.main_quit)
        Gtk.main()
        return
    sock = C.single_instance("lock")
    if sock is None:
        return
    try:
        gi.require_version("GtkSessionLock", "0.1")
        from gi.repository import GtkSessionLock
        if not GtkSessionLock.is_supported():
            raise RuntimeError("the compositor offers no ext-session-lock")
    except Exception as e:
        fallback(repr(e))
        return
    lock = GtkSessionLock.prepare_lock()
    state = {"locked": False}

    def unlock():
        try:
            os.remove(os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "velthon-locked"))
        except OSError:
            pass
        lock.unlock_and_destroy()
        display.sync()
        Gtk.main_quit()

    def finished(*_):
        if not state["locked"]:
            fallback("the compositor refused the lock")          # swaylock instead
        Gtk.main_quit()

    flag = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "velthon-locked")

    def locked(*_):
        state["locked"] = True
        try:
            open(flag, "w").close()      # velthon-session waits for this before the laptop sleeps
        except OSError:
            pass

    lock.connect("locked", locked)
    lock.connect("finished", finished)
    # build the whole lock screen first (clock, network, battery, next event, weather), and only then take the
    # lock: the compositor blanks the screen from the moment of the lock until a lock screen is shown, so
    # building it afterwards showed a black screen for a second
    wins, views = [], []
    for i in range(display.get_n_monitors()):
        win = Gtk.Window()
        view = LockView(i == 0, unlock)
        win.add(view)
        view.show_all()
        wins.append(win)
        views.append(view)
    lock.lock_lock()
    for i, win in enumerate(wins):
        lock.new_surface(win, display.get_monitor(i))
        win.show_all()
    if views and hasattr(views[0], "entry"):
        GLib.idle_add(views[0].entry.grab_focus)
    Gtk.main()


if __name__ == "__main__":
    main()
