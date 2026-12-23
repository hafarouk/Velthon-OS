"""VELTHON tablet swipes, read straight from the touchscreen (tablet mode only).

Reading the touchscreen itself (as Android does) means a swipe from an edge is seen however the desktop or the
app underneath treats that touch. It never takes touches away from apps; it only watches where a finger starts and
where it goes.

  Watcher(callback).start()     callback(side) with side "top", "bottom", "left" or "right" when a swipe that
                                started at that edge has travelled far enough inwards
© 2026 VELTHON.
"""
import fcntl
import json
import os
import re
import struct
import subprocess
import threading
import time

EV_SYN, EV_KEY, EV_ABS = 0, 1, 3
BTN_TOUCH = 0x14A
ABS_X, ABS_Y = 0x00, 0x01
ABS_MT_SLOT, ABS_MT_X, ABS_MT_Y, ABS_MT_ID = 0x2F, 0x35, 0x36, 0x39
EVENT = struct.Struct("llHHi")
EDGE = 0.035          # how close to an edge a swipe must start (share of the screen)
TRAVEL = 0.07         # how far inwards it must go


def absinfo(fd, code):
    """(minimum, maximum) of an axis (EVIOCGABS)."""
    req = (2 << 30) | (24 << 16) | (ord("E") << 8) | (0x40 + code)
    buf = fcntl.ioctl(fd, req, bytes(24))
    _value, lo, hi, _f, _fl, _res = struct.unpack("6i", buf)
    return lo, hi


def touchscreen():
    """/dev/input/eventN of the built-in touchscreen."""
    try:
        blocks = open("/proc/bus/input/devices").read().split("\n\n")
    except OSError:
        return ""
    for b in blocks:
        prop = re.search(r"B: PROP=([0-9a-f]+)", b)
        ev = re.search(r"event\d+", b)
        if prop and int(prop.group(1), 16) & 0x2 and ev and "B: ABS=" in b and "pen" not in b.lower():
            return "/dev/input/" + ev.group(0)
    return ""


def transform():
    """The screen's turn (normal, 90, 180, 270) from wlr-randr."""
    try:
        outs = json.loads(subprocess.run(["wlr-randr", "--json"], capture_output=True, text=True, timeout=3).stdout)
        o = next(o for o in outs if o.get("enabled"))
        return str(o.get("transform") or "normal")
    except Exception:
        return "normal"


def to_screen(u, v, turn):
    """Touchscreen position (0-1) to screen position (0-1) for the way the screen is turned."""
    if turn.endswith("90"):
        return 1 - v, u
    if turn.endswith("180"):
        return 1 - u, 1 - v
    if turn.endswith("270"):
        return v, 1 - u
    return u, v


class Watcher(threading.Thread):
    def __init__(self, callback):
        super().__init__(daemon=True)
        self.callback = callback
        self.turn = "normal"
        self.turn_t = 0

    def run(self):
        while True:
            dev = touchscreen()
            if dev:
                try:
                    self.watch(dev)
                except OSError:
                    pass                      # the device went away (driver reloaded): look again
            time.sleep(3)

    def watch(self, dev):
        fd = os.open(dev, os.O_RDONLY)
        try:
            try:
                xr, yr = absinfo(fd, ABS_X), absinfo(fd, ABS_Y)
                if xr[1] <= xr[0]:
                    raise OSError
            except OSError:
                xr, yr = absinfo(fd, ABS_MT_X), absinfo(fd, ABS_MT_Y)
            x = y = None
            down = False
            start = None          # (side, screen u, screen v)
            moved = False
            slot = 0
            while True:
                data = os.read(fd, EVENT.size * 64)
                for i in range(0, len(data) - EVENT.size + 1, EVENT.size):
                    _s, _us, typ, code, val = EVENT.unpack_from(data, i)
                    if typ == EV_ABS:
                        if code == ABS_MT_SLOT:
                            slot = val
                        elif code in (ABS_X, ABS_MT_X) and (code == ABS_X or slot == 0):
                            x = (val - xr[0]) / max(1, xr[1] - xr[0])
                            moved = True
                        elif code in (ABS_Y, ABS_MT_Y) and (code == ABS_Y or slot == 0):
                            y = (val - yr[0]) / max(1, yr[1] - yr[0])
                            moved = True
                        elif code == ABS_MT_ID and slot == 0:
                            down = val >= 0
                            if not down:
                                self.finish(start, x, y)
                                start = None
                    elif typ == EV_KEY and code == BTN_TOUCH:
                        if val == 0:
                            self.finish(start, x, y)
                            start = None
                        down = val == 1
                    elif typ == EV_SYN and moved:
                        moved = False
                        if down and start is None and x is not None and y is not None:
                            start = self.begin(x, y)
                        elif down and start and start[0] != "fired":
                            if self.travel(start, x, y) > TRAVEL:
                                self.callback(start[0])
                                start = ("fired", 0, 0)
        finally:
            os.close(fd)

    def begin(self, x, y):
        now = time.monotonic()
        if now - self.turn_t > 3:
            self.turn, self.turn_t = transform(), now
        u, v = to_screen(x, y, self.turn)
        side = ("top" if v < EDGE else "bottom" if v > 1 - EDGE else
                "left" if u < EDGE else "right" if u > 1 - EDGE else None)
        return (side, u, v) if side else ("none", u, v)

    def travel(self, start, x, y):
        side, su, sv = start
        if side == "none" or x is None or y is None:
            return 0
        u, v = to_screen(x, y, self.turn)
        return {"top": v - sv, "bottom": sv - v, "left": u - su, "right": su - u}[side]

    def finish(self, start, x, y):
        pass                                  # swipes fire as soon as they've travelled far enough
