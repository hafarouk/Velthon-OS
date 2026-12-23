"""VELTHON intro — the phone's approved "Intro B", the same 8-second timeline, drawn full-screen when the laptop starts.

0.0–1.1 gold line opens · 1.2–2.0 brackets rise · 1.8–2.8 V revealed top-down · 2.65–3.0 gold stroke
2.8–3.3 tip drops · 3.3–3.85 VELTHON · 3.85–4.8 light sweep · 5.0–5.8 zoom out · 6.2–7.2 dive into the V to black.
The desktop loads underneath while it plays, so it costs no time. Click or press a key to skip.
"""
import os
import re
import sys
import time

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gdk, GLib, Gtk, GtkLayerShell  # noqa: E402
import cairo  # noqa: E402

GLib.set_prgname("velthon-intro")

W, H = 410.0, 420.0
SECONDS = 8.0
GOLD = (0xF8 / 255, 0xC4 / 255, 0)
INK = (0x0B / 255, 0x0B / 255, 0x0B / 255)


def parts():
    """Logo parts in order: left bracket, right bracket, V, gold stroke, tip, 7 wordmark letters."""
    svg = open("/usr/share/velthon/brand/velthon-logo.svg").read()
    out = []
    for m in re.finditer(r'<path[^>]*?d="([^"]+)"', svg):
        polys, cur = [], []
        for cmd, x, y in re.findall(r"([MLZ])\s*(?:([\d.]+)\s+([\d.]+))?", m.group(1)):
            if cmd == "M":
                if cur:
                    polys.append(cur)
                cur = [(float(x), float(y))]
            elif cmd == "L":
                cur.append((float(x), float(y)))
            elif cmd == "Z" and cur:
                polys.append(cur)
                cur = []
        if cur:
            polys.append(cur)
        xs = [p[0] for poly in polys for p in poly]
        ys = [p[1] for poly in polys for p in poly]
        out.append((polys, (min(xs), min(ys), max(xs), max(ys))))
    return out


def cubic(x1, y1, x2, y2):
    """CSS cubic-bezier easing."""
    def f(t):
        lo, hi = 0.0, 1.0
        for _ in range(26):
            mid = (lo + hi) / 2
            bx = 3 * (1 - mid) ** 2 * mid * x1 + 3 * (1 - mid) * mid ** 2 * x2 + mid ** 3
            if bx < t:
                lo = mid
            else:
                hi = mid
        s = (lo + hi) / 2
        return 3 * (1 - s) ** 2 * s * y1 + 3 * (1 - s) * s ** 2 * y2 + s ** 3
    return f


IN_OUT, OUT_SOFT, WIPE = cubic(.65, 0, .25, 1), cubic(.3, .8, .2, 1), cubic(.5, 0, .2, 1)
DIVE, OVERSHOOT, LINE, FADE = cubic(.7, 0, .9, .6), cubic(.3, 1.4, .4, 1), cubic(.6, 0, .2, 1), cubic(.4, 0, 1, 1)


def seg(t, a, b, e=None):
    v = min(1.0, max(0.0, (t - a) / (b - a)))
    return e(v) if e else v


class Intro(Gtk.Window):
    def __init__(self, tune="startup", goodbye=False):
        super().__init__()
        self.tune, self.goodbye = tune, goodbye
        self.length = GOODBYE if goodbye else SECONDS
        vis = self.get_screen().get_rgba_visual()
        if vis:
            self.set_visual(vis)
        self.set_app_paintable(True)
        GtkLayerShell.init_for_window(self)
        GtkLayerShell.set_namespace(self, "velthon-intro")
        GtkLayerShell.set_layer(self, GtkLayerShell.Layer.OVERLAY)
        GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.EXCLUSIVE)
        for e in (GtkLayerShell.Edge.TOP, GtkLayerShell.Edge.BOTTOM, GtkLayerShell.Edge.LEFT, GtkLayerShell.Edge.RIGHT):
            GtkLayerShell.set_anchor(self, e, True)
        GtkLayerShell.set_exclusive_zone(self, -1)
        self.parts = parts()
        self.start = None
        area = Gtk.DrawingArea()
        area.connect("draw", self.draw)
        self.add(area)
        self.area = area
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        if not goodbye:                 # the start-up logo can be clicked away; the goodbye one is short and stays
            self.connect("button-press-event", lambda *_: Gtk.main_quit())
            self.connect("key-press-event", lambda *_: Gtk.main_quit())
        self.show_all()
        try:                                     # no mouse pointer over the logo
            gw = self.get_window()
            gw.set_cursor(Gdk.Cursor.new_for_display(gw.get_display(), Gdk.CursorType.BLANK_CURSOR))
        except Exception:
            pass
        GLib.timeout_add(16, self.tick)

    def tick(self):
        if self.start is None:
            self.start = time.monotonic()
            chime(self.tune)            # the tune starts on the logo's first frame, never before it is on screen
        if time.monotonic() - self.start > self.length:
            Gtk.main_quit()
            return False
        self.area.queue_draw()
        return True

    def fill(self, cr, idx, rgb, alpha=1.0):
        polys, _ = self.parts[idx]
        for poly in polys:
            cr.move_to(*poly[0])
            for p in poly[1:]:
                cr.line_to(*p)
            cr.close_path()
        cr.set_source_rgba(*rgb, alpha)
        cr.fill()

    def draw(self, w, cr):
        t = 0.0 if self.start is None else time.monotonic() - self.start
        a = w.get_allocation()
        if self.goodbye:
            self.paint_goodbye(cr, a.width, a.height, t)
        else:
            self.paint(cr, a.width, a.height, t)
        return False

    def paint_goodbye(self, cr, sw, sh, t):
        """Shut down / restart: the whole logo fades in on white, rests, and fades away with the shut-down tune."""
        cr.push_group()
        self.paint(cr, sw, sh, 4.9)              # the finished logo, before the start-up's dive
        if t > 1.7:
            cr.set_source_rgba(1, 1, 1, min(1.0, (t - 1.7) / 1.0))
            cr.paint()
        cr.pop_group_to_source()
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.paint_with_alpha(min(1.0, t / 0.35))

    def paint(self, cr, sw, sh, t):
        cr.set_source_rgb(1, 1, 1)
        cr.paint()
        # logo box: on a laptop the logo is sized by height so it never gets too big
        lw = min(sw * 0.564, sh * 0.62 * W / H)
        k = lw / W
        lh = H * k
        left = (sw - lw) / 2
        top = (sh - lh) / 2 - sh * 0.02
        # camera: zoom out, then dive into the V
        if t < 5.0:
            cam = 1.0
        elif t < 5.8:
            cam = 1 + (0.55 - 1) * seg(t, 5.0, 5.8, IN_OUT)
        elif t < 6.2:
            cam = 0.55
        else:
            cam = 0.55 + (9 - 0.55) * seg(t, 6.2, 7.2, DIVE)
        px, py = left + 205 * k, top + 158 * k
        cr.save()
        cr.translate(px, py)
        cr.scale(cam, cam)
        cr.translate(-px, -py)

        # gold line under the logo
        lp, la = seg(t, 0, 1.1, LINE), 1 - seg(t, 1.1, 1.6)
        if lp > 0 and la > 0:
            ly = top + 356 * k
            half = (lw / 2 + 45) * lp
            cx = left + lw / 2
            g = cairo.LinearGradient(cx - half, 0, cx + half, 0)
            g.add_color_stop_rgba(0, *GOLD, 0)
            g.add_color_stop_rgba(0.2, *GOLD, la)
            g.add_color_stop_rgba(0.5, 1, 0xD8 / 255, 0x4D / 255, la)
            g.add_color_stop_rgba(0.8, *GOLD, la)
            g.add_color_stop_rgba(1, *GOLD, 0)
            cr.rectangle(cx - half, ly, half * 2, 2.5)
            cr.set_source(g)
            cr.fill()

        cr.save()
        cr.translate(left, top)
        cr.scale(k, k)
        # brackets rise from the line
        bp = seg(t, 1.2, 2.0, OUT_SOFT)
        if t > 1.2 and bp > 0.001:
            for i in (0, 1):
                x0, y0, x1, y1 = self.parts[i][1]
                cr.save()
                cr.translate((x0 + x1) / 2, y1)
                cr.scale(1, bp)
                cr.translate(-(x0 + x1) / 2, -y1)
                self.fill(cr, i, GOLD)
                cr.restore()
        # V revealed top-down
        vp = seg(t, 1.8, 2.8, WIPE)
        if vp > 0:
            x0, y0, x1, y1 = self.parts[2][1]
            cr.save()
            cr.rectangle(x0 - 2, y0 - 2, x1 - x0 + 4, (y1 - y0) * vp + 2)
            cr.clip()
            cr.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
            self.fill(cr, 2, INK)
            cr.restore()
        # gold stroke
        sa = seg(t, 2.65, 3.0)
        if sa > 0:
            self.fill(cr, 3, GOLD, sa)
        # tip drops in
        if t > 2.8:
            tp = seg(t, 2.8, 3.3, OVERSHOOT)
            cr.save()
            cr.translate(0, -26 * (1 - tp))
            self.fill(cr, 4, GOLD, seg(t, 2.8, 3.1))
            cr.restore()
        # wordmark
        wa = seg(t, 3.3, 3.85)
        if wa > 0:
            cr.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
            for i in range(5, len(self.parts)):
                self.fill(cr, i, INK, wa)
        cr.restore()

        # soft gold light sweep across the logo
        sp = seg(t, 3.85, 4.8, IN_OUT)
        if 0 < sp < 1:
            u = lw / 220
            x = left + lw / 2 + (-260 + 520 * sp) * u - 40 * u
            bw = 80 * u
            cr.save()
            cr.rectangle(left, top, lw, lh)
            cr.clip()
            g = cairo.LinearGradient(x, 0, x + bw, 0)
            g.add_color_stop_rgba(0, *GOLD, 0)
            g.add_color_stop_rgba(0.5, *GOLD, 0.25)
            g.add_color_stop_rgba(1, *GOLD, 0)
            cr.rectangle(x, top, bw, lh)
            cr.set_source(g)
            cr.fill()
            cr.restore()
        cr.restore()

        # fade to black, then the desktop appears
        ba = seg(t, 6.6, 7.3, FADE)
        if ba > 0:
            cr.set_source_rgba(0, 0, 0, ba)
            cr.paint()
        if t > 7.4:
            # the last half-second lets the desktop show through
            cr.set_operator(cairo.OPERATOR_SOURCE)
            cr.set_source_rgba(0, 0, 0, max(0.0, 1 - (t - 7.4) / 0.6))
            cr.paint()


CHIME = []


GOODBYE = 3.0


def sound_ready():
    """Wait (at most 2 s) for the sound server, so the tune and the logo begin together."""
    import subprocess
    for _ in range(8):
        try:
            if subprocess.run(["pactl", "info"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                              timeout=2).returncode == 0:
                return
        except (OSError, subprocess.TimeoutExpired):
            pass
        time.sleep(0.25)


def chime(name="startup"):
    import subprocess
    try:
        CHIME.append(subprocess.Popen(["velthon-session", "chime", name], start_new_session=True,
                                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
    except OSError:
        pass


def stop_chime():
    """The tune belongs to the logo: when the logo ends (or is clicked away), the tune ends with it."""
    import signal
    for pr in CHIME:
        try:
            os.killpg(pr.pid, signal.SIGTERM)
        except OSError:
            pass


def main():
    if "--goodbye" in sys.argv:              # shut down / restart: the logo with the shut-down tune, then gone
        sys.path.insert(0, "/usr/lib/velthon")
        from velthon import common as C
        if not C.settings().get("intro", True) or C.reduced_effects():
            return                           # no logo: no tune either
        Intro("shutdown", goodbye=True)
        Gtk.main()
        stop_chime()
        return
    flag = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "velthon-intro-played")
    if "--force" not in sys.argv:
        sys.path.insert(0, "/usr/lib/velthon")
        from velthon import common as C
        if os.path.exists(flag):
            return
        if not C.settings().get("intro", True) or C.reduced_effects():
            open(flag, "w").close()
            return               # no logo animation on this laptop: no tune either (it plays only with the logo)
    open(flag, "w").close()      # once per start-up (the runtime folder is emptied at shutdown)
    sound_ready()                # the tune belongs to the logo: both begin on the logo's first frame
    Intro()
    Gtk.main()
    stop_chime()


if __name__ == "__main__":
    main()
