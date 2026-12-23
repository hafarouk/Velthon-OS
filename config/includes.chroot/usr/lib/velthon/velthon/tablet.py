"""VELTHON tablet mode, for PCs that turn into tablets (Surface Pro, convertibles, detachables).

Detection: a touchscreen and a tablet body (DMI chassis 30 Tablet, 31 Convertible, 32 Detachable, or a Surface,
or a tablet-mode switch). Settings › Display › Device mode: Automatic / PC / Tablet. Automatic follows the
hardware: the tablet switch (keyboard folded back), or the keyboard taken off (no real keyboard left).

Tablet mode: everything bigger for fingers (text 125%, icons 150%), a bigger Dock without the magnifying effect,
apps open full screen, Start full size, an on-screen keyboard with a button on the top bar, and the screen turns
with the device. PC mode brings back exactly what was there.

python3 tablet.py --watch     at sign-in on tablet-capable PCs: follows Automatic and turns the screen
python3 tablet.py --capable   prints yes/no
python3 tablet.py --apply     applies the current mode once
© 2026 VELTHON.
"""
import fcntl
import glob
import os
import re
import subprocess
import sys
import time

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
sys.path.insert(0, "/usr/lib/velthon")
from velthon import common as C  # noqa: E402

TABLET_CHASSIS = {"30", "31", "32"}
SW_TABLET_MODE = 1
KEYS = ("text_scale", "icon_scale", "dock_size", "dock_magnify", "dock_autohide", "start_full")


def rd(p, default=""):
    try:
        return open(p).read().strip()
    except OSError:
        return default


def devices():
    """[(name, handlers, capabilities text)] from /proc/bus/input/devices."""
    out = []
    for block in rd("/proc/bus/input/devices").split("\n\n"):
        name = re.search(r'N: Name="([^"]*)"', block)
        h = re.search(r"H: Handlers=(.*)", block)
        if name:
            out.append((name.group(1), h.group(1) if h else "", block))
    return out


def touchscreen():
    """A touchscreen: a direct-touch device (INPUT_PROP_DIRECT) with multi-touch positions, whatever its name
    (the Surface Pro 3's N-trig panel is called "NTRG0001:01 1B96:1B05")."""
    for n, _h, b in devices():
        prop = re.search(r"B: PROP=([0-9a-f]+)", b)
        absm = re.search(r"B: ABS=([0-9a-f ]+)", b)
        if prop and int(prop.group(1), 16) & 0x2 and absm:
            words = absm.group(1).split()
            bit = 0x35                                   # ABS_MT_POSITION_X
            idx = len(words) - 1 - bit // 64
            if idx >= 0 and int(words[idx], 16) & (1 << (bit % 64)):
                return True
        if re.search(r"touch ?screen|ntrg|ntrig|ipts|goodix|silead", n, re.I) and not re.search(r"pad", n, re.I):
            return True
    return False


def pen():
    """A pen (Surface Pen, Wacom, N-trig, any stylus): an input device that reports BTN_TOOL_PEN."""
    for n, _h, b in devices():
        m = re.search(r"B: KEY=([0-9a-f ]+)", b)
        if not m:
            continue
        words = m.group(1).split()
        bit = 0x140                                     # BTN_TOOL_PEN
        idx = len(words) - 1 - bit // 64
        if idx >= 0 and int(words[idx], 16) & (1 << (bit % 64)):
            return n
    return ""


def switch_events():
    """Event devices that report SW_TABLET_MODE."""
    found = []
    for n, h, b in devices():
        m = re.search(r"B: SW=([0-9a-f ]+)", b)
        if m and int(m.group(1).split()[-1], 16) & (1 << SW_TABLET_MODE):
            ev = re.search(r"event\d+", h)
            if ev:
                found.append("/dev/input/" + ev.group(0))
    return found


def capable():
    d = rd("/sys/class/dmi/id/chassis_type")
    prod = rd("/sys/class/dmi/id/product_name") + " " + rd("/sys/class/dmi/id/product_family")
    body = d in TABLET_CHASSIS or "surface" in prod.lower() or bool(switch_events())
    return body and touchscreen()


def switch_on():
    """The tablet-mode switch (keyboard folded back or detached), read straight from the device."""
    buf = bytearray(8)
    for dev in switch_events():
        try:
            with open(dev, "rb") as f:
                fcntl.ioctl(f, 0x8000451B | (len(buf) << 16), buf)   # EVIOCGSW(len)
                if buf[0] & (1 << SW_TABLET_MODE):
                    return True
        except OSError:
            continue
    return False


LETTERS = (16, 30, 44, 57)     # KEY_Q, KEY_A, KEY_Z, space: a device with these is a real keyboard


def has_letters(keymask):
    """The KEY= capability bitmap (hex words, highest first, 64 bits each) has letter keys."""
    words = keymask.split()
    bits = 0
    for w in words:
        bits = (bits << 64) | int(w, 16)
    return all(bits >> k & 1 for k in LETTERS)


def keyboards():
    """The real keyboards now attached: devices with letter keys, named with their kind of connection.
    Not counted: virtual keyboards (the on-screen keyboard, VELTHON's own key presses), and on a detachable tablet
    such as the Surface (no fold-back switch) the built-in PS/2 controller, which stays listed with nothing on it."""
    found = []
    prod = (rd("/sys/class/dmi/id/product_name") + " " + rd("/sys/class/dmi/id/product_family")).lower()
    detachable = rd("/sys/class/dmi/id/chassis_type") in ("30", "32") or "surface" in prod or not switch_events()
    for n, h, b in devices():
        if "kbd" not in h:
            continue
        m = re.search(r"B: KEY=([0-9a-f ]+)", b)
        if not m or not has_letters(m.group(1)):
            continue
        bus = (re.search(r"I: Bus=([0-9a-f]{4})", b) or [None, ""])[1]
        if bus == "0006" or re.search(r"virtual|uinput|wtype|ydotool|velthon", n, re.I):
            continue
        if detachable and bus == "0011":          # i8042 (AT keyboard): not a keyboard you can take off
            continue
        found.append(f"{n} ({ {'0003': 'USB', '0005': 'Bluetooth', '0018': 'built-in', '0011': 'built-in'}.get(bus, 'connected')})")
    return found


def keyboard_attached():
    """A real keyboard (Type Cover, dock, USB or Bluetooth) is attached."""
    return bool(keyboards())


def wanted():
    """Automatic (the default): tablet when the keyboard is taken off or folded back, PC when it's attached.
    Tapping Tablet mode (Settings or the pull-down panel) switches now, and lasts until the keyboard is next
    attached or taken off; then Automatic takes over again. Settings › Display › Device mode can fix PC or Tablet."""
    s = C.settings()
    mode = s.get("device_mode", "auto")
    if mode in ("pc", "tablet"):
        return mode
    kb = keyboard_attached() and not switch_on()
    o = s.get("tablet_override")
    if isinstance(o, dict) and o.get("mode") in ("pc", "tablet"):
        if o.get("kbd") == kb:
            return o["mode"]
        C.save(tablet_override=None)          # the keyboard changed: Automatic again
    if not capable():
        return "pc"
    return "pc" if kb else "tablet"


def override(mode):
    """Switch to tablet or PC now (until the keyboard is next attached or taken off)."""
    if mode == "auto":
        C.save(tablet_override=None, device_mode="auto")
    else:
        C.save(tablet_override={"mode": mode, "kbd": keyboard_attached() and not switch_on()})


def apply(mode=None, notify=True):
    mode = mode or wanted()
    s = C.settings()
    active = bool(s.get("tablet_active"))
    if (mode == "tablet") == active:
        keyboard(active)
        gestures(active)
        return
    if mode == "tablet":
        prev = {k: s.get(k) for k in KEYS}
        C.save(tablet_active=True, tablet_prev=prev, text_scale=max(1.25, float(s.get("text_scale", 1.0))),
               icon_scale=max(1.5, float(s.get("icon_scale", 1.0))), dock_size=max(60, int(s.get("dock_size", 42))),
               dock_magnify=False, dock_autohide=False, start_full=True)
    else:
        prev = s.get("tablet_prev") or {}
        C.save(tablet_active=False, **{k: v for k, v in prev.items() if v is not None})
    import shutil
    shutil.rmtree(os.path.join(C.CACHE, "icons"), ignore_errors=True)
    subprocess.run(["velthon-session", "apply-theme"], capture_output=True, timeout=60)
    subprocess.run(["labwc", "--reconfigure"], capture_output=True)
    subprocess.run(["pkill", "-SIGUSR2", "-x", "waybar"], capture_output=True)       # menu bar reloads its look
    keyboard(mode == "tablet")
    gestures(mode == "tablet")
    if mode == "tablet" and not C.settings().get("tablet_guide_seen"):     # the first time: the swipe guide
        subprocess.Popen(["sh", "-c", "sleep 4; python3 /usr/lib/velthon/velthon/guide.py"], start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if mode == "tablet":           # no cursor on a tablet (it comes back when a mouse is moved)
        subprocess.Popen(["sh", "-c", "sleep 1.5; wtype -M ctrl -M alt -M logo -k F7 -m logo -m alt -m ctrl"],
                         start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if notify:
        subprocess.Popen(["notify-send", "-a", "VELTHON", "-i", "input-tablet",
                          "Tablet mode" if mode == "tablet" else "PC mode",
                          "Swipe down from the top for notifications, in from an edge to go back, up from the bottom for all apps"
                          if mode == "tablet"
                          else "Back to your PC layout"])


def touch_event():
    """The touchscreen's /dev/input/eventN (direct touch with multi-touch positions)."""
    for n, h, b in devices():
        prop = re.search(r"B: PROP=([0-9a-f]+)", b)
        ev = re.search(r"event\d+", h)
        if prop and int(prop.group(1), 16) & 0x2 and ev and "B: ABS=" in b:
            return "/dev/input/" + ev.group(0)
    return ""


def gestures(on):
    """Android-tablet swipes in tablet mode (edges.py: invisible strips along the edges take swipes that start there,
    so the app underneath never gets them). Nothing runs in PC mode."""
    running = subprocess.run(["pgrep", "-f", "velthon/edges.py"], capture_output=True).returncode == 0
    # the home page stays VELTHON's own Today page in tablet mode too (no separate app-grid home): any old one goes
    subprocess.run(["pkill", "-f", "launchpad.py --direct --home"], capture_output=True)
    if on and not running:
        subprocess.Popen(["python3", "/usr/lib/velthon/velthon/edges.py"], start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        # the Dock starts again after the navigation bar, so it sits above the bar (the bar along the very bottom)
        subprocess.Popen(["sh", "-c", "sleep 1.5; pkill -f 'velthon/(dock|taskbar).py'; sleep 0.4; velthon-dock"],
                         start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    elif not on and running:
        subprocess.run(["pkill", "-f", "velthon/edges.py"], capture_output=True)
        for p in ("velthon/shade.py", "velthon/edgepanel.py"):
            subprocess.run(["pkill", "-f", p], capture_output=True)
        pc_look()
        subprocess.Popen(["sh", "-c", "sleep 0.5; pkill -f 'velthon/(dock|taskbar).py'; sleep 0.4; velthon-dock"],
                         start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    shade(on)


def pc_look():
    """Back in PC mode: every window gets its title bar back (close, minimise, full size)."""
    key = ["wtype", "-M", "ctrl", "-M", "alt", "-M", "logo", "-k", "F10", "-m", "logo", "-m", "alt", "-m", "ctrl"]
    try:
        out = subprocess.run(["wlrctl", "toplevel", "list"], capture_output=True, text=True, timeout=3).stdout
    except Exception:
        return
    for line in out.splitlines():
        aid, _s, title = line.partition(": ")
        if not aid or aid in ("velthon-home", "velthon-desktop"):
            continue
        m = [f"app_id:{aid}"] + ([f"title:{title}"] if title else [])
        if subprocess.run(["wlrctl", "toplevel", "focus", *m], capture_output=True, timeout=3).returncode == 0:
            time.sleep(0.05)
            subprocess.run(key, capture_output=True, timeout=3)


def shade(on):
    """The pull-down panel: in tablet mode wide across the top like an Android tablet's, with the quick tiles
    (Wi-Fi, Bluetooth, night light, screen rotation lock, tablet/PC mode, screenshot, lock, settings…), volume and
    brightness, then the notifications. PC mode keeps the menu bar's Control Center."""
    import json
    conf = os.path.join(os.path.expanduser("~"), ".config", "velthon", "swaync.json")
    had = os.path.exists(conf)
    if on:
        try:
            c = json.load(open("/etc/velthon/swaync/config.json"))
        except (OSError, ValueError):
            return
        try:
            w = Gdk_width()
        except Exception:
            w = 1280
        c.update({"positionX": "center", "control-center-width": max(360, min(760, w - 24)),
                  "control-center-margin-top": 0, "control-center-margin-right": 0,
                  "control-center-margin-left": 0, "notification-window-width": min(560, w - 24)})
        c["widget-config"]["title"]["text"] = "Quick settings"
        acts = c["widget-config"]["buttons-grid"]["actions"]
        acts[3:3] = [
            {"label": "\uf01e", "type": "toggle",
             "command": "sh -c 'python3 /usr/lib/velthon/velthon/tablet.py --rotation-lock \"$SWAYNC_TOGGLE_STATE\"'",
             "update-command": "sh -c 'python3 /usr/lib/velthon/velthon/tablet.py --rotation-lock-state'"},
            {"label": "\uf10a", "type": "toggle",
             "command": "sh -c '[ \"$SWAYNC_TOGGLE_STATE\" = true ] && m=tablet || m=pc; swaync-client -cp; "
                        "python3 /usr/lib/velthon/velthon/tablet.py --set $m'",
             "update-command": "sh -c 'echo true'"},
        ]
        new = json.dumps(c, indent=2, ensure_ascii=False)
        if had and open(conf).read() == new:
            return
        os.makedirs(os.path.dirname(conf), exist_ok=True)
        open(conf, "w").write(new)
    elif had:
        os.remove(conf)
    else:
        return
    subprocess.run(["pkill", "-x", "swaync"], capture_output=True)
    time.sleep(0.3)
    css = os.path.join(os.path.expanduser("~"), ".config", "velthon", "swaync.css")
    subprocess.Popen(["swaync", "-c", conf if on else "/etc/velthon/swaync/config.json", "-s", css],
                     start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def Gdk_width():
    from gi.repository import Gdk
    d = Gdk.Display.get_default()
    g = d.get_monitor(0).get_geometry()
    return g.width


def keyboard(on):
    """The on-screen keyboard in tablet mode: VELTHON's own (osk.py), started hidden so it comes up at once when you
    tap a text box (common.py shows it on focus) or the Keyboard button; gone in PC mode."""
    running = subprocess.run(["pgrep", "-f", "velthon/osk.py"], capture_output=True).returncode == 0
    if on and not running:
        subprocess.Popen(["python3", "/usr/lib/velthon/velthon/osk.py", "hide"], start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    elif not on and running:
        subprocess.run(["pkill", "-f", "velthon/osk.py"], capture_output=True)
    # every other app (Chrome, Firefox, Files…): the desktop reports their text boxes to velthon-imwatch
    w = subprocess.run(["pgrep", "-x", "velthon-imwatch"], capture_output=True).returncode == 0
    if on and not w and os.path.exists("/usr/lib/velthon/velthon-imwatch"):
        os.makedirs(os.path.expanduser("~/.cache/velthon"), exist_ok=True)
        subprocess.Popen(["/usr/lib/velthon/velthon-imwatch"], start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=open(os.path.expanduser("~/.cache/velthon/imwatch.log"), "w"))
    elif not on and w:
        subprocess.run(["pkill", "-x", "velthon-imwatch"], capture_output=True)


def rotate_loop():
    """The screen turns with the device in tablet mode (accelerometer through iio-sensor-proxy)."""
    turn = {"normal": "normal", "bottom-up": "180", "left-up": "90", "right-up": "270"}
    try:
        p = subprocess.Popen(["monitor-sensor", "--accel"], stdout=subprocess.PIPE, text=True)
    except OSError:
        return
    out = None
    for line in p.stdout:
        m = re.search(r"orientation changed: (\S+)|Accelerometer orientation: (\S+)", line)
        if not m or not C.settings().get("tablet_active") or C.settings().get("rotation_lock"):
            continue
        o = m.group(1) or m.group(2)
        if o not in turn:
            continue
        if out is None:
            try:
                out = subprocess.run(["wlr-randr"], capture_output=True, text=True).stdout.split()[0]
            except Exception:
                continue
        subprocess.run(["wlr-randr", "--output", out, "--transform", turn[o]], capture_output=True)


def watch():
    """Runs for the whole session: a touchscreen or keyboard driver that loads late is noticed too, and a tap on
    Tablet mode (Settings, Control Center) applies on any PC."""
    s = C.settings()
    if not s.get("device_mode_v2"):
        # before: the Tablet mode switch fixed the mode for good, so taking the keyboard off did nothing
        C.save(device_mode="auto", device_mode_v2=True)
    import threading
    rot = None
    last = None
    t0 = time.monotonic()
    while True:
        # a PC that can't become a tablet (no touchscreen, no detachable keyboard) doesn't need this running: after
        # a minute (time for a late driver) it stops and frees its memory. Tapping Tablet mode still works there
        # (tablet.py --set applies it straight away).
        if time.monotonic() - t0 > 60 and rot is None and last == "pc" and not capable():
            s = C.settings()
            if s.get("device_mode", "auto") == "auto" and not s.get("tablet_override"):
                return
        try:
            if rot is None and capable():          # the screen turns with the device (tablets only)
                rot = threading.Thread(target=rotate_loop, daemon=True)
                rot.start()
            m = wanted()
            if m != last:
                apply(m, notify=last is not None)
                last = m
        except Exception as e:                   # one bad reading never stops the switching
            print("tablet:", e, file=sys.stderr)
        time.sleep(1.2)


if __name__ == "__main__":
    if "--capable" in sys.argv:
        print("yes" if capable() else "no")
    elif "--pen" in sys.argv:
        print(pen() or "none")
    elif "--set" in sys.argv:              # --set tablet|pc|auto (the tile in the pull-down panel, Settings)
        m = sys.argv[sys.argv.index("--set") + 1] if len(sys.argv) > sys.argv.index("--set") + 1 else "auto"
        override(m if m in ("tablet", "pc", "auto") else "auto")
        if subprocess.run(["pgrep", "-f", "tablet.py --watch"], capture_output=True).returncode != 0:
            apply()
    elif "--rotation-lock" in sys.argv:    # --rotation-lock true|false
        C.save(rotation_lock=sys.argv[-1] == "true")
    elif "--rotation-lock-state" in sys.argv:
        print("true" if C.settings().get("rotation_lock") else "false")
    elif "--keyboards" in sys.argv:         # what VELTHON sees (Settings › Tablet mode shows it too)
        print("\n".join(keyboards()) or "no keyboard")
        print("tablet body:", "yes" if capable() else "no", "· switch:", "on" if switch_on() else "off/none")
    elif "--watch" in sys.argv:
        watch()
    else:
        apply()
