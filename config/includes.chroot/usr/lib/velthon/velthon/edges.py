"""VELTHON tablet gestures, as on an Android tablet (tablet mode only).

Thin invisible strips along the screen edges take touches that start at an edge, so the app underneath never sees
them (no accidental taps or drags in the app):

  top edge, right side        Control Center (shade.py: tiles, brightness, volume, notifications)
  top edge, left / middle     notifications
  bottom, swipe up            Home (as the VELTHON launcher)
  bottom, long swipe up, or   the open apps, to switch, close or split the screen
    stop half-way
  left or right edge,         back
    swipe inwards

python3 edges.py     runs until tablet mode ends (tablet.py starts and stops it)
© 2026 VELTHON.
"""
import subprocess
import sys
import time

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gdk, GLib, Gtk, GtkLayerShell  # noqa: E402

sys.path.insert(0, "/usr/lib/velthon")
from velthon import common as C  # noqa: E402

GLib.set_prgname("velthon-edges")

EDGE = {"top": 12, "bottom": 18, "left": 14, "right": 14}     # thin: taps near the edges still reach the apps
PULL = 44          # how far a swipe must travel to count
LONG = 240         # a long swipe up from the bottom: the open apps
HOLD = 0.28        # seconds the finger rests half-way up for the open apps
STILL = 10         # points the finger may wander while resting


def run(*cmd):
    try:
        subprocess.Popen(list(cmd), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError:
        pass


def toplevels():
    try:
        out = subprocess.run(["wlrctl", "toplevel", "list"], capture_output=True, text=True, timeout=2).stdout
    except Exception:
        return []
    res = []
    for line in out.splitlines():
        if ":" in line:
            aid, title = (x.strip() for x in line.split(":", 1))
            if aid and aid not in ("velthon-home", "velthon-desktop"):
                res.append((aid, title))
    return res


def close_overlays():
    """Close what's open on top: Control Center, the edge panel, All Apps, the open apps, the Start menu (never the
    home screen). True if something was closed."""
    closed = False
    try:
        out = subprocess.run(["pgrep", "-af", "velthon/(launchpad|spaces|startmenu|shade|edgepanel).py"],
                             capture_output=True, text=True).stdout
    except Exception:
        out = ""
    for line in out.splitlines():
        pid, _s, cmd = line.partition(" ")
        if "--home" in cmd or "--preload" in cmd:
            continue
        subprocess.run(["kill", pid], capture_output=True)
        closed = True
    return closed


def home():
    """Home: every app steps aside (as on a tablet) and the home screen shows; on the home screen, All Apps."""
    run("swaync-client", "-cp")
    close_overlays()
    wins = toplevels()
    if not wins:
        return
    for aid, title in wins:
        subprocess.run(["wlrctl", "toplevel", "minimize", f"app_id:{aid}", f"title:{title}"], capture_output=True)


def recents():
    if subprocess.run(["pkill", "-f", "velthon/spaces.py"], capture_output=True).returncode != 0:
        run("velthon-spaces")


HISTORY = []          # the apps you used, most recent last (app_id, title)
LAST = {"t": 0.0}


def back():
    """Back (swipe in from a side): close what's open on top; else the app you were in before; else Home."""
    run("swaync-client", "-cp")
    if close_overlays():
        return
    open_now = toplevels()
    for w in reversed(HISTORY[:-1]):
        if w in open_now:
            m = [f"app_id:{w[0]}"] + ([f"title:{w[1]}"] if w[1] else [])
            subprocess.run(["wlrctl", "toplevel", "focus", *m], capture_output=True, timeout=3)
            return
    home()


def act(side):
    """One swipe, one action: the touchscreen watcher and the edge strips may both see the same swipe."""
    now = time.monotonic()
    if now - LAST["t"] < 0.7:
        return False
    LAST["t"] = now
    if side == "top":
        run("swaync-client", "-cp")
        if subprocess.run(["pgrep", "-f", "velthon/shade.py"], capture_output=True).returncode != 0:
            run("python3", "/usr/lib/velthon/velthon/shade.py", "--open")
    elif side == "bottom":
        recents()            # swipe up from the bottom: every open app, to pick one (as on a tablet)
    elif side == "home":
        home()
    else:
        back()
    return False


class Strip(Gtk.Window):
    def __init__(self, side):
        super().__init__()
        self.side = side
        self.start = None        # (x, y, time) where the touch began
        self.track = []          # [(x, y, time)]
        self.done = False
        GtkLayerShell.init_for_window(self)
        GtkLayerShell.set_layer(self, GtkLayerShell.Layer.OVERLAY)
        GtkLayerShell.set_namespace(self, "velthon-edges")
        GtkLayerShell.set_exclusive_zone(self, -1)
        GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.NONE)
        along = {"top": ("left", "right"), "bottom": ("left", "right"), "left": ("top", "bottom"),
                 "right": ("top", "bottom")}[side]
        for e in (side,) + along:
            GtkLayerShell.set_anchor(self, getattr(GtkLayerShell.Edge, e.upper()), True)
        t = EDGE[side]
        self.set_size_request(t if side in ("left", "right") else -1, t if side in ("top", "bottom") else -1)
        scr = self.get_screen()
        vis = scr.get_rgba_visual()
        if vis is not None:
            self.set_visual(vis)
        self.set_app_paintable(True)
        self.connect("draw", self.draw)
        self.add_events(Gdk.EventMask.TOUCH_MASK | Gdk.EventMask.BUTTON_PRESS_MASK |
                        Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.POINTER_MOTION_MASK)
        self.connect("touch-event", self.on_touch)
        # a pen or the touchpad's emulated pointer: the same swipe with the button held
        self.connect("button-press-event", lambda _w, e: self.begin(e.x_root, e.y_root) or True)
        self.connect("motion-notify-event", lambda _w, e: (self.move(e.x_root, e.y_root)
                                                           if e.state & Gdk.ModifierType.BUTTON1_MASK else None) or True)
        self.connect("button-release-event", lambda _w, e: self.end(e.x_root, e.y_root) or True)
        self.show_all()

    def draw(self, _w, cr):
        cr.set_source_rgba(0, 0, 0, 0)
        cr.set_operator(0)      # CLEAR: the strip is invisible
        cr.paint()
        return True

    def on_touch(self, _w, e):
        t = e.type
        if t == Gdk.EventType.TOUCH_BEGIN:
            self.begin(e.x_root, e.y_root)
        elif t == Gdk.EventType.TOUCH_UPDATE:
            self.move(e.x_root, e.y_root)
        elif t in (Gdk.EventType.TOUCH_END, Gdk.EventType.TOUCH_CANCEL):
            self.end(e.x_root, e.y_root, cancel=t == Gdk.EventType.TOUCH_CANCEL)
        return True

    def begin(self, x, y):
        self.start = (x, y, time.monotonic())
        self.track = [self.start]
        self.anchor, self.anchor_t = (x, y), self.start[2]     # where the finger last came to rest
        self.done = False
        if self.side == "bottom":
            GLib.timeout_add(60, self.watch_hold)

    def travel(self, x, y):
        sx, sy, _t = self.start
        return {"top": y - sy, "bottom": sy - y, "left": x - sx, "right": sx - x}[self.side]

    def move(self, x, y):
        if self.start is None or self.done:
            return
        now = time.monotonic()
        self.track.append((x, y, now))
        self.track = self.track[-40:]
        if abs(x - self.anchor[0]) > STILL or abs(y - self.anchor[1]) > STILL:
            self.anchor, self.anchor_t = (x, y), now
        if self.travel(x, y) > PULL:
            self.done = True                       # acts at once, as on a tablet
            act(self.side)

    def watch_hold(self):
        return False

    def end(self, x, y, cancel=False):
        if self.start is None:
            return
        d = self.travel(x, y)
        moved = max(abs(x - self.start[0]), abs(y - self.start[1]))
        done, self.start = self.done, None
        if done or cancel:
            return
        if d >= PULL:
            act(self.side)
        elif moved < 12 and self.side == "bottom":
            act("home")                            # a tap on the home bar: Home


class Windows:
    """Every app window in tablet style: the ones already open when tablet mode starts, and each new one.
    Windows are counted per app, not by title: a title that changes (a browser tab, a terminal) is not a new
    window, so nothing is ever re-focused or resized while you use it."""
    def __init__(self):
        self.count = None
        # first pass once the Dock has moved above the navigation bar (tablet.py restarts it), then every 1.5 s
        self.busy = False
        GLib.timeout_add(3600, lambda: (self.kick(), GLib.timeout_add(800, self.kick), False)[2])

    def kick(self):
        """Off the screen's thread, so swipes and taps never wait for it."""
        if not self.busy:
            import threading
            self.busy = True

            def work():
                try:
                    self.tick()
                finally:
                    self.busy = False
            threading.Thread(target=work, daemon=True).start()
        return True

    def tick(self):
        from collections import Counter
        try:                                       # the app in front, for Back
            a = subprocess.run(["wlrctl", "toplevel", "list", "state:active"], capture_output=True, text=True,
                               timeout=2).stdout.splitlines()
            if a:
                aid, _s, title = a[0].partition(": ")
                w = (aid.strip(), title.strip())
                if w[0] and (not HISTORY or HISTORY[-1] != w):
                    if w in HISTORY:
                        HISTORY.remove(w)
                    HISTORY.append(w)
                    del HISTORY[:-20]
        except Exception:
            pass
        wins = [w for w in toplevels() if not w[0].startswith("velthon-edges")]
        now = Counter(aid for aid, _t in wins)
        if self.count is None:
            todo = wins                                            # tablet mode just started: all of them
        else:
            todo = []
            for aid, n in now.items():
                extra = n - self.count.get(aid, 0)
                if extra > 0:                                      # a new window of this app: the newest is focused
                    todo += [w for w in wins if w[0] == aid][-extra:]
        self.count = now
        if todo:
            try:
                act = subprocess.run(["wlrctl", "toplevel", "list", "state:active"], capture_output=True, text=True,
                                     timeout=2).stdout.splitlines()
            except Exception:
                act = []
            for aid, title in todo:
                tablet_look(aid, title)
            if act:                                                # the app you were in stays in front
                aid, _s, title = act[0].partition(": ")
                subprocess.run(["wlrctl", "toplevel", "focus", f"app_id:{aid}"] + ([f"title:{title}"] if title else []),
                               capture_output=True, timeout=3)
        return True


class Tab(Gtk.Window):
    """The gold tab on the right edge (as on the VELTHON launcher): tap or swipe it left for the edge panel."""
    def __init__(self):
        super().__init__()
        vis = self.get_screen().get_rgba_visual()
        if vis:
            self.set_visual(vis)
        self.set_app_paintable(True)
        GtkLayerShell.init_for_window(self)
        GtkLayerShell.set_layer(self, GtkLayerShell.Layer.OVERLAY)
        GtkLayerShell.set_namespace(self, "velthon-edges")
        GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.NONE)
        GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.RIGHT, True)
        GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.TOP, True)
        try:
            h = Gdk.Display.get_default().get_monitor(0).get_geometry().height
        except Exception:
            h = 800
        GtkLayerShell.set_margin(self, GtkLayerShell.Edge.TOP, int(h * 0.28))
        self.set_size_request(16, 96)
        self.accent = C.rgb01(C.theme()["accent"])
        self.connect("draw", self.draw)
        self.add_events(Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.TOUCH_MASK)
        self.connect("button-release-event", lambda *_: run("python3", "/usr/lib/velthon/velthon/edgepanel.py") or True)
        self.connect("touch-event", self.on_touch)
        self.show_all()

    def on_touch(self, _w, e):
        if e.type == Gdk.EventType.TOUCH_END:
            run("python3", "/usr/lib/velthon/velthon/edgepanel.py")
        return True

    def draw(self, _w, cr):
        cr.set_operator(0)
        cr.paint()
        cr.set_operator(2)
        r, g, b = self.accent[:3]
        cr.set_source_rgba(r, g, b, 0.75)
        x, y, w, hh, rad = 8, 4, 7, 88, 3.5
        cr.new_sub_path()
        import math
        cr.arc(x + w - rad, y + rad, rad, -math.pi / 2, 0)
        cr.arc(x + w - rad, y + hh - rad, rad, 0, math.pi / 2)
        cr.arc(x + rad, y + hh - rad, rad, math.pi / 2, math.pi)
        cr.arc(x + rad, y + rad, rad, math.pi, 3 * math.pi / 2)
        cr.close_path()
        cr.fill()
        return True


class Pill(Strip):
    """The bottom edge: a thin home bar (as on a tablet) that takes the swipe up."""
    def __init__(self):
        EDGE["bottom"] = 18
        super().__init__("bottom")
        self.ink = C.rgb01(C.theme()["text"])

    def draw(self, w, cr):
        cr.set_operator(0)
        cr.paint()
        cr.set_operator(2)
        a = w.get_allocation()
        import math
        pw, ph = 120, 5
        x, y = (a.width - pw) / 2, a.height - ph - 5
        r, g, b = self.ink[:3]
        cr.set_source_rgba(r, g, b, 0.55)
        cr.new_sub_path()
        cr.arc(x + ph / 2, y + ph / 2, ph / 2, math.pi / 2, 3 * math.pi / 2)
        cr.arc(x + pw - ph / 2, y + ph / 2, ph / 2, -math.pi / 2, math.pi / 2)
        cr.close_path()
        cr.fill()
        return True


class NavBar(Strip):
    """The tablet navigation bar along the bottom: Back, Home and Open apps, always there (as Android's three
    buttons), and the swipes up from the bottom work on it too (up = All Apps, up and hold = open apps)."""
    H = 46

    def __init__(self):
        EDGE["bottom"] = self.H
        super().__init__("bottom")
        GtkLayerShell.set_layer(self, GtkLayerShell.Layer.TOP)
        GtkLayerShell.set_exclusive_zone(self, self.H)       # apps and the Dock sit above it
        t = C.theme()
        C.apply_css(f"""
        .nav-bar {{ background: alpha({t['surface']}, 0.92); border-top: 1px solid alpha({t['edge']}, 0.6); }}
        .nav-btn {{ background: transparent; border: none; box-shadow: none; border-radius: 999px; min-width: 96px;
                    min-height: 40px; color: {t['text']}; font-size: 22px; padding: 0; }}
        .nav-btn:active, .nav-btn:hover {{ background: alpha({t['accent']}, 0.22); }}
        """)
        bar = Gtk.Box(homogeneous=True)
        bar.get_style_context().add_class("nav-bar")
        for glyph, tip, act in (("\u25C1", "Back", back), ("\u25CB", "Home", home), ("\u25A2", "Open apps", recents)):
            b = Gtk.Button(label=glyph)
            b.set_tooltip_text(tip)
            b.get_style_context().add_class("nav-btn")
            b.set_halign(Gtk.Align.CENTER)
            b.connect("clicked", lambda _b, a=act: a())
            bar.pack_start(b, True, True, 0)
        self.add(bar)
        self.set_app_paintable(False)
        self.show_all()

    def draw(self, _w, _cr):
        return False

    def on_touch(self, w, e):
        # a tap goes to the button under the finger; a swipe up is the gesture
        if e.type == Gdk.EventType.TOUCH_BEGIN:
            self.begin(e.x_root, e.y_root)
        elif e.type == Gdk.EventType.TOUCH_UPDATE:
            self.move(e.x_root, e.y_root)
            if self.start and self.travel(e.x_root, e.y_root) > 12:
                return True
        elif e.type in (Gdk.EventType.TOUCH_END, Gdk.EventType.TOUCH_CANCEL):
            moved = self.start and self.travel(e.x_root, e.y_root) > PULL
            self.end(e.x_root, e.y_root, cancel=e.type == Gdk.EventType.TOUCH_CANCEL)
            if moved:
                return True
        return False


def main():
    for side in ("top", "left", "right"):
        Strip(side)
    # gestures by default (swipe up for Home, long swipe or hold for Open apps), as on a tablet;
    # Settings › Tablet mode › Navigation buttons adds the ◁ ○ ▢ bar instead
    if C.settings().get("tablet_nav_buttons"):
        NavBar()
    else:
        Pill()
    Tab()
    Windows()
    # the swipes read straight from the touchscreen as well (they work whatever the app underneath does)
    try:
        from velthon import touchgest
        touchgest.Watcher(lambda side: GLib.idle_add(act, side)).start()
    except Exception as e:
        print("edges: touchscreen watcher:", e, file=sys.stderr)
    # tablet mode ended (tablet.py stops this with a signal; this is the fallback)
    def check():
        if not C.settings().get("tablet_active"):
            Gtk.main_quit()
            return False
        return True
    GLib.timeout_add_seconds(5, check)
    Gtk.main()


if __name__ == "__main__":
    main()
