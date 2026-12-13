"""A small moving weather symbol for the Weather card: the sun's rays turn, clouds drift, rain and snow fall, lightning
flashes, wind lines blow, fog slides. Drawn with cairo at a few frames a second, and only while it is on screen;
it stands still on battery saver and on light PCs."""
import math
import time

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk  # noqa: E402

from velthon import weatherfx as FX  # noqa: E402


def kind(w):
    if not w:
        return "cloud"
    code = int(w.get("code", 3))
    night = not w.get("is_day", True)
    if code in FX.THUNDER:
        return "storm"
    if code in FX.SNOW:
        return "snow"
    if code in FX.RAIN:
        return "rain"
    if code in FX.FOG:
        return "fog"
    if float(w.get("wind", 0) or 0) >= 30:
        return "wind"
    if code in (0, 1):
        return "moon" if night else "sun"
    if code == 2:
        return "partmoon" if night else "partsun"
    return "cloud"


class WeatherIcon(Gtk.DrawingArea):
    def __init__(self, size=46, color=(1, 1, 1), accent=(0.97, 0.77, 0.0)):
        super().__init__()
        self.size, self.col, self.acc = size, color, accent
        self.k = "cloud"
        self.set_size_request(size, size)
        self.connect("draw", self.draw)
        self.timer = None
        self.connect("map", lambda *_: self.start())
        self.connect("unmap", lambda *_: self.stop())

    def set_weather(self, w):
        self.k = kind(w)
        self.queue_draw()

    def still(self):
        try:
            from velthon import common as C
            if C.settings().get("reduce_motion"):
                return True
            import json
            hw = json.load(open("/var/lib/velthon/hardware.json"))
            return hw.get("tier") == "light"
        except Exception:
            return False

    def start(self):
        if self.timer is None and not self.still():
            self.timer = GLib.timeout_add(100, lambda: (self.queue_draw(), True)[1])   # 10 frames a second

    def stop(self):
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = None

    # ------------------------------------------------------------------ drawing
    def cloud(self, cr, x, y, s, alpha=1.0, fill=None):
        cr.new_sub_path()
        cr.arc(x - 0.28 * s, y + 0.05 * s, 0.22 * s, math.pi * 0.5, math.pi * 1.5)
        cr.arc(x - 0.02 * s, y - 0.12 * s, 0.30 * s, math.pi * 1.05, math.pi * 1.95)
        cr.arc(x + 0.30 * s, y + 0.04 * s, 0.23 * s, math.pi * 1.5, math.pi * 0.5)
        cr.close_path()
        r, g, b = fill or self.col
        cr.set_source_rgba(r, g, b, 0.18 * alpha)
        cr.fill_preserve()
        cr.set_source_rgba(*self.col, alpha)
        cr.set_line_width(max(1.4, s * 0.06))
        cr.stroke()

    def sun(self, cr, x, y, s, t):
        cr.set_source_rgba(*self.acc, 1)
        cr.arc(x, y, 0.22 * s, 0, 2 * math.pi)
        cr.fill()
        cr.set_line_width(max(1.4, s * 0.06))
        cr.set_line_cap(1)
        rot = t * 0.6
        for i in range(8):
            a = rot + i * math.pi / 4
            cr.move_to(x + math.cos(a) * 0.32 * s, y + math.sin(a) * 0.32 * s)
            cr.line_to(x + math.cos(a) * 0.44 * s, y + math.sin(a) * 0.44 * s)
        cr.stroke()

    def moon(self, cr, x, y, s, t):
        import cairo
        glow = 0.75 + 0.25 * math.sin(t * 1.5)
        cr.push_group()
        cr.set_source_rgba(*self.acc, glow)
        cr.arc(x, y, 0.28 * s, 0, 2 * math.pi)
        cr.fill()
        cr.set_operator(cairo.OPERATOR_CLEAR)          # the crescent: a second circle cut out of the first
        cr.arc(x + 0.13 * s, y - 0.10 * s, 0.23 * s, 0, 2 * math.pi)
        cr.fill()
        cr.set_operator(cairo.OPERATOR_OVER)
        cr.pop_group_to_source()
        cr.paint()

    def draw(self, _w, cr):
        S = self.size
        t = time.monotonic()
        cx = cy = S / 2
        k = self.k
        cr.set_line_cap(1)
        if k == "sun":
            self.sun(cr, cx, cy, S, t)
        elif k == "moon":
            self.moon(cr, cx, cy, S, t)
        elif k in ("partsun", "partmoon"):
            (self.sun if k == "partsun" else self.moon)(cr, cx - 0.12 * S, cy - 0.14 * S, S * 0.75, t)
            drift = math.sin(t * 0.8) * 0.05 * S
            self.cloud(cr, cx + 0.08 * S + drift, cy + 0.12 * S, S * 0.72)
        elif k == "cloud":
            self.cloud(cr, cx - 0.10 * S + math.sin(t * 0.6) * 0.04 * S, cy - 0.06 * S, S * 0.55, 0.55)
            self.cloud(cr, cx + 0.06 * S + math.sin(t * 0.8 + 1) * 0.05 * S, cy + 0.08 * S, S * 0.72)
        elif k in ("rain", "storm", "snow"):
            self.cloud(cr, cx, cy - 0.14 * S, S * 0.78)
            if k == "storm" and (t % 2.4) < 0.18:            # the flash
                cr.set_source_rgba(*self.acc, 1)
                cr.move_to(cx + 0.02 * S, cy + 0.02 * S)
                cr.line_to(cx - 0.08 * S, cy + 0.22 * S)
                cr.line_to(cx + 0.02 * S, cy + 0.22 * S)
                cr.line_to(cx - 0.06 * S, cy + 0.44 * S)
                cr.set_line_width(max(1.6, S * 0.06))
                cr.stroke()
            for i in range(3):
                ph = (t * (0.6 if k == "snow" else 1.6) + i * 0.33) % 1.0
                x = cx + (i - 1) * 0.2 * S
                y = cy + 0.10 * S + ph * 0.34 * S
                cr.set_source_rgba(*self.col, 1 - ph * 0.8)
                if k == "snow":
                    cr.arc(x + math.sin(t * 2 + i) * 0.03 * S, y, max(1.4, S * 0.035), 0, 2 * math.pi)
                    cr.fill()
                else:
                    cr.set_line_width(max(1.3, S * 0.045))
                    cr.move_to(x, y)
                    cr.line_to(x - 0.03 * S, y + 0.09 * S)
                    cr.stroke()
        elif k == "fog":
            cr.set_line_width(max(1.4, S * 0.05))
            for i in range(3):
                off = math.sin(t * 0.7 + i) * 0.08 * S
                y = cy - 0.16 * S + i * 0.16 * S
                cr.set_source_rgba(*self.col, 0.9 - i * 0.2)
                cr.move_to(cx - 0.34 * S + off, y)
                cr.line_to(cx + 0.30 * S + off, y)
                cr.stroke()
        elif k == "wind":
            cr.set_line_width(max(1.4, S * 0.05))
            for i, (ln, yy) in enumerate(((0.62, -0.16), (0.74, 0.0), (0.5, 0.16))):
                ph = (t * 0.8 + i * 0.3) % 1.0
                x0 = cx - 0.40 * S + ph * 0.12 * S
                y = cy + yy * S
                cr.set_source_rgba(*self.col, 0.95)
                cr.move_to(x0, y)
                cr.line_to(x0 + ln * S * 0.8, y)
                cr.arc(x0 + ln * S * 0.8, y - 0.06 * S, 0.06 * S, math.pi * 0.5, math.pi * 1.9)
                cr.stroke()
        return False
