"""VELTHON screensaver: the motivation lines of your mode, one at a time, over a slowly moving sky.

Starts after the minutes set in Settings › Appearance (before the screen locks). The lines are the same ones the
message bar shows, so the two match. Any key, click or touch ends it. Light on the laptop: about 10 frames a second
(6 on light PCs), simple gradients and text, nothing loaded from disk but the VELTHON mark.
"""
import math
import sys
import time

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Gdk, GLib, Gtk, GtkLayerShell, Pango, PangoCairo  # noqa: E402

sys.path.insert(0, "/usr/lib/velthon")
from velthon import common as C  # noqa: E402
from velthon import quotes
from velthon import weatherfx  # noqa: E402

GLib.set_prgname("velthon-screensaver")
EVERY = 12          # seconds per line

# sky colours per mode (top, bottom)
SKIES = {"everyday": ((0.05, 0.05, 0.08), (0.30, 0.22, 0.10)), "student": ((0.06, 0.12, 0.26), (0.30, 0.55, 0.80)),
         "work": ((0.07, 0.08, 0.10), (0.20, 0.24, 0.30)), "web": ((0.05, 0.10, 0.22), (0.10, 0.45, 0.55))}


class Saver(Gtk.Window):
    def __init__(self, sock):
        super().__init__()
        GtkLayerShell.init_for_window(self)
        GtkLayerShell.set_namespace(self, "velthon-screensaver")
        GtkLayerShell.set_layer(self, GtkLayerShell.Layer.OVERLAY)
        GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.EXCLUSIVE)
        for e in (GtkLayerShell.Edge.TOP, GtkLayerShell.Edge.BOTTOM, GtkLayerShell.Edge.LEFT, GtkLayerShell.Edge.RIGHT):
            GtkLayerShell.set_anchor(self, e, True)
        GtkLayerShell.set_exclusive_zone(self, -1)
        self.mode = C.settings().get("mode", "everyday")
        self.lines = quotes.lines(self.mode)
        self.start = time.time()
        self.idx = int(time.time() // EVERY) % len(self.lines)
        try:
            self.mark = C.velthon_tile_pixbuf(44)
        except Exception:
            self.mark = None
        area = Gtk.DrawingArea()
        area.connect("draw", self.draw)
        self.add(area)
        self.area = area
        self.add_events(Gdk.EventMask.KEY_PRESS_MASK | Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.POINTER_MOTION_MASK
                        | Gdk.EventMask.TOUCH_MASK)
        self.moved = 0
        for sig in ("key-press-event", "button-press-event", "touch-event"):
            self.connect(sig, lambda *_: self.quit())
        self.connect("motion-notify-event", self.on_motion)
        if sock is not None:
            C.on_message(sock, lambda _m: self.quit())
        # the weather, the same way as on the desktop and the lock screen: it plays for a few seconds, again every
        # 30 minutes while it lasts, and at once when it changes
        self.fx = None
        try:
            if weatherfx.enabled():
                self.fx = weatherfx.Fx()
                self.fx.set_weather(C.weather_cached())
        except Exception:
            self.fx = None
        self.fx_until = time.time() + weatherfx.BRIEF_SECONDS
        GLib.timeout_add_seconds(weatherfx.REPEAT_SECONDS, self.fx_again)
        GLib.timeout_add_seconds(300, lambda: (C.refresh_weather(self.got_weather), True)[1])
        self.fps = 6 if C.hardware().get("tier") == "light" else 10
        GLib.timeout_add(int(1000 / self.fps), self.tick)
        self.show_all()

    def fx_again(self):
        if self.fx is not None and self.fx.moving():
            self.fx_until = time.time() + weatherfx.BRIEF_SECONDS
        return True

    def got_weather(self, w):
        if self.fx is not None and w:
            before = self.fx.kind
            self.fx.set_weather(w)
            if self.fx.kind != before and self.fx.kind:
                self.fx_until = time.time() + weatherfx.BRIEF_SECONDS
        return False

    def fx_on(self):
        return self.fx is not None and self.fx.moving() and (weatherfx.always() or time.time() < self.fx_until)

    def on_motion(self, *_):
        self.moved += 1
        if self.moved > 3:          # the first tiny movements are the screen waking; real movement ends it
            self.quit()

    def quit(self):
        Gtk.main_quit()

    def tick(self):
        if self.fx_on():
            self.fx.step()
        self.area.queue_draw()
        return True

    def draw(self, w, cr):
        import cairo
        W, H = w.get_allocated_width(), w.get_allocated_height()
        t = time.time() - self.start
        top, bot = SKIES.get(self.mode, SKIES["everyday"])
        g = cairo.LinearGradient(0, 0, 0, H)
        g.add_color_stop_rgb(0, *top)
        g.add_color_stop_rgb(1, *bot)
        cr.set_source(g)
        cr.paint()
        # two soft lights drifting slowly
        for i, (r, gg, b) in enumerate(((1.0, 0.78, 0.25), (0.45, 0.65, 1.0))):
            x = W * (0.3 + 0.4 * i) + math.sin(t / (23 + 9 * i) + i) * W * 0.18
            y = H * (0.35 + 0.25 * i) + math.cos(t / (31 + 7 * i)) * H * 0.12
            rg = cairo.RadialGradient(x, y, 0, x, y, max(W, H) * 0.45)
            rg.add_color_stop_rgba(0, r, gg, b, 0.16)
            rg.add_color_stop_rgba(1, r, gg, b, 0)
            cr.set_source(rg)
            cr.paint()
        if self.fx_on():
            try:
                self.fx.draw(cr, W, H)
            except Exception:
                self.fx = None
        # the line: fades in, stays, fades out; then the next
        idx = int(time.time() // EVERY) % len(self.lines)
        phase = (time.time() % EVERY) / EVERY
        alpha = min(1.0, phase * 6, (1 - phase) * 6)
        layout = PangoCairo.create_layout(cr)
        size = max(26, min(54, int(W / 26)))
        layout.set_font_description(Pango.FontDescription(f"Inter Light {size}px"))
        layout.set_width(int(W * 0.7 * Pango.SCALE))
        layout.set_alignment(Pango.Alignment.CENTER)
        layout.set_wrap(Pango.WrapMode.WORD)
        layout.set_text(self.lines[idx], -1)
        tw, th = layout.get_pixel_size()
        cr.set_source_rgba(1, 1, 1, 0.95 * alpha)
        cr.move_to((W - W * 0.7) / 2, (H - th) / 2 - H * 0.04 + (1 - alpha) * 8)
        PangoCairo.show_layout(cr, layout)
        # underlined in gold, as on the lock screen
        lw = min(tw, W * 0.5)
        cr.set_source_rgba(0.95, 0.76, 0.19, 0.9 * alpha)
        cr.rectangle((W - lw) / 2, (H - th) / 2 - H * 0.04 + (1 - alpha) * 8 + th + 14, lw, 2)
        cr.fill()
        # time, small, and the VELTHON mark in its own colours
        cl = PangoCairo.create_layout(cr)
        cl.set_font_description(Pango.FontDescription(f"Inter {max(16, size // 2)}px"))
        cl.set_text(time.strftime("%H:%M" if C.settings().get("clock24") else "%-I:%M %p"), -1)
        cw, ch = cl.get_pixel_size()
        cr.set_source_rgba(1, 1, 1, 0.7)
        cr.move_to((W - cw) / 2, H - ch - 70)
        PangoCairo.show_layout(cr, cl)
        if self.mark is not None:
            Gdk.cairo_set_source_pixbuf(cr, self.mark, (W - self.mark.get_width()) / 2, H - 56)
            cr.paint_with_alpha(0.9)
        return False


def main():
    sock = C.single_instance("screensaver")
    if sock is None:
        return
    Saver(sock)
    Gtk.main()


if __name__ == "__main__":
    main()
