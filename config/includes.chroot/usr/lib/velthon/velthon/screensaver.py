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
    """The screensaver is the lock screen itself (same clock on its line, date, weather, Wi-Fi, battery, next
    event, the profile's line), without the password, and with motion: slow light drifting across it, the
    profile's lines fading from one to the next, and the weather playing as on the desktop. Any key, click or
    real movement ends it."""

    def __init__(self, sock):
        super().__init__()
        from velthon import lock
        C.apply_css(lock.CSS)
        GtkLayerShell.init_for_window(self)
        GtkLayerShell.set_namespace(self, "velthon-screensaver")
        GtkLayerShell.set_layer(self, GtkLayerShell.Layer.OVERLAY)
        GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.EXCLUSIVE)
        for e in (GtkLayerShell.Edge.TOP, GtkLayerShell.Edge.BOTTOM, GtkLayerShell.Edge.LEFT, GtkLayerShell.Edge.RIGHT):
            GtkLayerShell.set_anchor(self, e, True)
        GtkLayerShell.set_exclusive_zone(self, -1)
        self.view = lock.LockView(True, self.quit, saver=True)
        self.add(self.view)
        self.add_events(Gdk.EventMask.KEY_PRESS_MASK | Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.POINTER_MOTION_MASK
                        | Gdk.EventMask.TOUCH_MASK)
        self.moved = 0
        for sig in ("key-press-event", "button-press-event", "touch-event"):
            self.connect(sig, lambda *_: self.quit())
        self.connect("motion-notify-event", self.on_motion)
        if sock is not None:
            C.on_message(sock, lambda _m: self.quit())
        self.show_all()

    def on_motion(self, *_):
        self.moved += 1
        if self.moved > 3:          # the first tiny movements are the screen waking; real movement ends it
            self.quit()

    def quit(self):
        Gtk.main_quit()


def main():
    sock = C.single_instance("screensaver")
    if sock is None:
        return
    Saver(sock)
    Gtk.main()


if __name__ == "__main__":
    main()
