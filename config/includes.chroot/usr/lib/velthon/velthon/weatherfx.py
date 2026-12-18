"""Live weather on the desktop: the picture behind your apps shows the weather outside.

Rain falls (slanted by the wind), snow drifts, thunder flashes, wind blows streaks and leaves across, fog rolls
by, and a hot sunny day glows with slow sun rays. It follows the real weather (Open-Meteo, the same as the Weather
card), and Settings › Weather can show each one for a minute to try it.

Kept light on purpose:
  - drawn with simple lines and dots in one pass (no pictures, no extra files, no disk space)
  - frames per second follow the laptop: 24 on fast PCs, 15 on standard ones, 9 with fewer drops on light ones,
    and half as many on battery; nothing moves at all on clear, cloudy or calm days
  - stops while the screen is locked or off (the desktop isn't drawn then)
"""
import math
import random
import time

from velthon import common as C

# Open-Meteo / WMO weather codes
RAIN = {51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 80, 81, 82}
HEAVY_RAIN = {55, 65, 67, 82}
SNOW = {71, 73, 75, 77, 85, 86}
HEAVY_SNOW = {75, 86}
THUNDER = {95, 96, 99}
FOG = {45, 48}
CLEAR = {0, 1, 2}

KINDS = [("rain", "Rain"), ("storm", "Thunderstorm"), ("snow", "Snow"), ("wind", "Wind"), ("fog", "Fog"), ("hot", "Hot sun")]


def kind_for(w):
    """(kind, strength 0..1, wind km/h) from the weather, or (None, 0, wind) when nothing should move."""
    if not w:
        return None, 0, 0
    code = int(w.get("code", -1))
    wind = float(w.get("wind", 0) or 0)
    temp = float(w.get("temp", 0) or 0)
    hot = 86 if w.get("unit") == "f" else 30
    if code in THUNDER:
        return "storm", 1.0, max(wind, 25)
    if code in RAIN:
        return "rain", 1.0 if code in HEAVY_RAIN else 0.55 if code in (53, 63, 81) else 0.3, wind
    if code in SNOW:
        return "snow", 1.0 if code in HEAVY_SNOW else 0.55, wind
    if code in FOG:
        return "fog", 0.7, wind
    if wind >= 30:
        return "wind", min(1.0, (wind - 20) / 40), wind
    if code in CLEAR and w.get("is_day", True) and temp >= hot:
        return "hot", min(1.0, 0.5 + (temp - hot) / 20), wind
    return None, 0, wind


BRIEF_SECONDS = 8          # the weather plays for a few seconds, then the screen goes still…
REPEAT_SECONDS = 30 * 60   # …and again every 30 minutes while it lasts; a change of weather plays at once


def always():
    return setting() == "on" or preview() is not None


def setting():
    """auto = brief (plays at start, sign-in and unlock, then stops), on = always moving, off."""
    return C.settings().get("weather_fx", "auto")


def enabled():
    s = setting()
    if s == "off":
        return False
    return True      # every laptop, every desktop picture and mode: light laptops get fewer frames and drops


def preview():
    """A kind chosen in Settings › Weather to try for a minute, or None."""
    s = C.settings()
    k = s.get("weather_fx_preview")
    if k and time.time() < float(s.get("weather_fx_preview_until", 0)):
        return k
    return None


def fps():
    tier = C.hardware().get("tier", "standard")
    f = {"full": 24, "standard": 15, "light": 9}.get(tier, 15)
    try:
        import glob
        for ac in glob.glob("/sys/class/power_supply/*/online"):
            kind = open(ac.replace("online", "type")).read().strip()
            if kind == "Mains" and open(ac).read().strip() == "0":
                f = max(8, f // 2)        # on battery: half the frames
                break
    except Exception:
        pass
    return f


class Fx:
    def __init__(self):
        self.kind, self.strength, self.wind = None, 0, 0
        self.parts = []
        self.size = (0, 0)
        self.flash = 0.0
        self.next_flash = time.time() + random.uniform(4, 9)
        self.bolt = None
        self.t = 0.0
        self.last = time.time()

    # ---------------------------------------------------------------- state
    def set_weather(self, w):
        k = preview()
        if k:
            kind, strength, wind = k, 0.9, 45 if k in ("wind", "storm") else 12
        else:
            kind, strength, wind = kind_for(w)
        if (kind, round(strength, 1)) != (self.kind, round(self.strength, 1)):
            self.parts = []
        self.kind, self.strength, self.wind = kind, strength, wind

    def moving(self):
        return self.kind is not None

    def _seed(self, w, h):
        self.size = (w, h)
        area = w * h / (1366 * 768)
        if C.hardware().get("tier") == "light":
            area *= 0.55          # older laptops: fewer drops and flakes, same look
        r = random.random
        if self.kind in ("rain", "storm"):
            n = int((150 + 230 * self.strength) * max(area, 0.6))
            self.parts = [[r() * w, r() * h, 0.6 + 0.4 * r()] for _ in range(n)]
        elif self.kind == "snow":
            n = int((90 + 150 * self.strength) * max(area, 0.6))
            self.parts = [[r() * w, r() * h, 0.5 + r(), r() * 6.28] for _ in range(n)]
        elif self.kind == "wind":
            n = int((34 + 40 * self.strength) * max(area, 0.6))
            # streaks and a few leaves: [x, y, speed, kind, phase]
            self.parts = [[r() * w, r() * h * 0.9, 0.6 + 0.8 * r(), "leaf" if r() < 0.3 else "streak", r() * 6.28]
                          for _ in range(n)]
        elif self.kind == "fog":
            self.parts = [[r() * w, h * (0.35 + 0.18 * i), 0.4 + 0.3 * r()] for i in range(4)]
        else:
            self.parts = []

    # ---------------------------------------------------------------- motion
    def step(self):
        now = time.time()
        dt = min(0.2, now - self.last)
        self.last = now
        self.t += dt
        w, h = self.size
        if not w:
            return
        slant = max(-0.9, min(0.9, self.wind / 60))       # wind leans the rain and snow
        if self.kind in ("rain", "storm"):
            v = h * (1.1 + 0.5 * self.strength)
            for p in self.parts:
                p[1] += v * p[2] * dt
                p[0] += v * p[2] * dt * slant
                if p[1] > h:
                    p[1] -= h + 40
                    p[0] = random.random() * (w + 200) - 100
                if p[0] > w + 60:
                    p[0] -= w + 120
        elif self.kind == "snow":
            for p in self.parts:
                p[3] += dt * 1.3
                p[1] += (28 + 34 * p[2]) * dt
                p[0] += (math.sin(p[3]) * 14 + self.wind * 1.2 * slant) * dt
                if p[1] > h + 6:
                    p[1], p[0] = -6, random.random() * w
                p[0] %= w
        elif self.kind == "wind":
            v = w * (0.45 + 0.5 * self.strength)
            for p in self.parts:
                p[0] += v * p[2] * dt
                p[4] += dt * 4
                if p[3] == "leaf":
                    p[1] += math.sin(p[4]) * 40 * dt + 10 * dt
                if p[0] > w + 80:
                    p[0], p[1] = -80 - random.random() * w * 0.5, random.random() * h * 0.9
        elif self.kind == "fog":
            for p in self.parts:
                p[0] = (p[0] + 14 * p[2] * dt) % (w * 2)
        if self.kind == "storm":
            if now >= self.next_flash:
                self.flash = 1.0
                self.next_flash = now + random.uniform(6, 16)
                x = random.uniform(0.15, 0.85) * w
                pts, y = [(x, 0)], 0
                while y < h * random.uniform(0.35, 0.6):
                    y += random.uniform(18, 46)
                    x += random.uniform(-26, 26)
                    pts.append((x, y))
                self.bolt = pts
            self.flash = max(0.0, self.flash - dt * 2.6)

    # ---------------------------------------------------------------- drawing
    def draw(self, cr, w, h, light=False):
        if not self.kind:
            return
        if (w, h) != self.size or not self.parts and self.kind not in ("hot",):
            self._seed(w, h)
        ink = (0.16, 0.20, 0.28) if light else (0.86, 0.90, 0.97)
        k = self.kind
        if k in ("rain", "storm"):
            cr.set_line_width(1.1)
            cr.set_line_cap(1)
            slant = max(-0.9, min(0.9, self.wind / 60))
            ln = 14 + 10 * self.strength
            cr.set_source_rgba(*ink, 0.30 + 0.18 * self.strength)
            for x, y, s in self.parts:
                cr.move_to(x, y)
                cr.line_to(x - ln * s * slant, y - ln * s)
            cr.stroke()
            # a cool tint of rainy light
            cr.set_source_rgba(0.10, 0.14, 0.22, 0.10 + 0.08 * self.strength)
            cr.paint()
            if k == "storm" and self.flash > 0:
                cr.set_source_rgba(0.92, 0.94, 1.0, 0.42 * self.flash)
                cr.paint()
                if self.bolt and self.flash > 0.5:
                    cr.set_line_width(7)
                    cr.set_source_rgba(0.75, 0.82, 1, 0.25 * self.flash)
                    cr.move_to(*self.bolt[0])
                    for pt in self.bolt[1:]:
                        cr.line_to(*pt)
                    cr.stroke()
                    cr.set_line_width(2.0)
                    cr.set_source_rgba(1, 1, 1, self.flash)
                    cr.move_to(*self.bolt[0])
                    for pt in self.bolt[1:]:
                        cr.line_to(*pt)
                    cr.stroke()
        elif k == "snow":
            cr.set_source_rgba(1, 1, 1, 0.85) if not light else cr.set_source_rgba(1, 1, 1, 0.95)
            for x, y, s, _ph in self.parts:
                cr.new_sub_path()
                cr.arc(x, y, 1.2 + 1.6 * s, 0, 6.283)
            cr.fill()
            if light:     # a faint outline so snow shows on light pictures too
                cr.set_line_width(0.6)
                cr.set_source_rgba(0.5, 0.58, 0.7, 0.35)
                for x, y, s, _ph in self.parts:
                    cr.new_sub_path()
                    cr.arc(x, y, 1.2 + 1.6 * s, 0, 6.283)
                cr.stroke()
        elif k == "wind":
            cr.set_line_cap(1)
            cr.set_line_width(1.0)
            cr.set_source_rgba(*ink, 0.26)
            for x, y, s, kind, ph in self.parts:
                if kind == "streak":
                    cr.move_to(x, y)
                    cr.curve_to(x + 40 * s, y - 4, x + 80 * s, y + 4, x + 130 * s, y)
            cr.stroke()
            for x, y, s, kind, ph in self.parts:
                if kind == "leaf":
                    cr.save()
                    cr.translate(x, y)
                    cr.rotate(ph)
                    cr.scale(1.0, 0.45)
                    cr.arc(0, 0, 4.5 + 2 * s, 0, 6.283)
                    cr.restore()
                    cr.set_source_rgba(0.80, 0.52, 0.18, 0.78)
                    cr.fill()
        elif k == "fog":
            import cairo
            # soft banks of mist drifting sideways (elliptical, no edges)
            for x, y, s in self.parts:
                for xx in (x - w * 2, x):
                    cr.save()
                    cr.translate(xx, y)
                    cr.scale(1.0, 0.28)
                    g = cairo.RadialGradient(0, 0, 0, 0, 0, w * 0.8)
                    g.add_color_stop_rgba(0, 0.93, 0.94, 0.96, 0.30 * s)
                    g.add_color_stop_rgba(0.6, 0.93, 0.94, 0.96, 0.10 * s)
                    g.add_color_stop_rgba(1, 0.93, 0.94, 0.96, 0)
                    cr.set_source(g)
                    cr.paint()
                    cr.restore()
        elif k == "hot":
            import cairo
            # warm light from the top right, and slow sun rays turning
            sx, sy = w * 0.86, -h * 0.08
            g = cairo.RadialGradient(sx, sy, 10, sx, sy, max(w, h) * 0.9)
            g.add_color_stop_rgba(0, 1.0, 0.86, 0.45, 0.34 * self.strength)
            g.add_color_stop_rgba(0.45, 1.0, 0.62, 0.20, 0.12 * self.strength)
            g.add_color_stop_rgba(1, 1.0, 0.55, 0.15, 0)
            cr.set_source(g)
            cr.paint()
            cr.save()
            cr.translate(sx, sy)
            cr.rotate(self.t * 0.03)
            n = 9
            for i in range(n):
                a = i * 6.283 / n
                cr.move_to(0, 0)
                cr.arc(0, 0, max(w, h) * 1.1, a, a + 0.09)
                cr.close_path()
            cr.restore()
            rg = cairo.RadialGradient(sx, sy, 20, sx, sy, max(w, h) * 1.1)
            rg.add_color_stop_rgba(0, 1, 0.92, 0.6, 0.10 * self.strength)
            rg.add_color_stop_rgba(0.55, 1, 0.92, 0.6, 0.03 * self.strength)
            rg.add_color_stop_rgba(1, 1, 0.92, 0.6, 0)
            cr.set_source(rg)
            cr.fill()
