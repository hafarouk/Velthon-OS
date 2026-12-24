"""VELTHON Control Center for tablet mode (swipe down from the top right, as on an iPad; the same shade as the
VELTHON launcher on phones): the time and date in large type, the battery, rounded tiles with their names (Wi-Fi,
Bluetooth, Do not disturb, Rotation lock, Night light, Airplane mode, Tablet/PC, Split screen, Screenshot, Record,
Keyboard, Lock, Settings, Power), brightness and volume, and the notifications.

It slides down from the top; swipe it up, tap outside or press Esc to close it.
© 2026 VELTHON.
"""
import os
import re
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

GLib.set_prgname("velthon-shade")


def out(*cmd, timeout=2):
    try:
        return subprocess.run(list(cmd), capture_output=True, text=True, timeout=timeout).stdout
    except Exception:
        return ""


def run(*cmd):
    try:
        subprocess.Popen(list(cmd), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError:
        pass


def battery():
    for b in sorted(os.listdir("/sys/class/power_supply")) if os.path.isdir("/sys/class/power_supply") else []:
        p = f"/sys/class/power_supply/{b}"
        try:
            if open(f"{p}/type").read().strip() == "Battery":
                cap = int(open(f"{p}/capacity").read().strip())
                st = open(f"{p}/status").read().strip()
                return cap, st == "Charging"
        except (OSError, ValueError):
            continue
    return None, False


# each tile: (key, name, symbolic icon, state() -> bool or None, action(on) ; closes the shade if it opens something)
def wifi_on():
    return "enabled" in out("nmcli", "radio", "wifi")


def bt_on():
    return "Powered: yes" in out("bluetoothctl", "show")


def dnd_on():
    return out("swaync-client", "-D").strip() == "true"


def night_on():
    return subprocess.run(["pgrep", "-x", "wlsunset"], capture_output=True).returncode == 0


def plane_on():
    return "disabled" in out("nmcli", "radio", "all") and not bt_on()


TILES = [
    ("wifi", "Wi-Fi", "network-wireless-symbolic", wifi_on,
     lambda on: run("nmcli", "radio", "wifi", "on" if on else "off"), False),
    ("bt", "Bluetooth", "bluetooth-active-symbolic", bt_on,
     lambda on: run("bluetoothctl", "power", "on" if on else "off"), False),
    ("dnd", "Do not disturb", "notifications-disabled-symbolic", dnd_on,
     lambda on: run("swaync-client", "-dn" if on else "-df"), False),
    ("rot", "Rotation lock", "rotation-locked-symbolic", lambda: bool(C.settings().get("rotation_lock")),
     lambda on: C.save(rotation_lock=on), False),
    ("night", "Night light", "night-light-symbolic", night_on,
     lambda on: (open(os.path.join(C.CONF_DIR, "night-light"), "w").close(), run("velthon-session", "night-light")) if on
     else (os.path.exists(os.path.join(C.CONF_DIR, "night-light")) and os.remove(os.path.join(C.CONF_DIR, "night-light")),
           run("pkill", "-x", "wlsunset")), False),
    ("plane", "Airplane mode", "airplane-mode-symbolic", plane_on,
     lambda on: (run("nmcli", "radio", "all", "off" if on else "on"), run("bluetoothctl", "power", "off" if on else "on")), False),
    ("tablet", "Tablet mode", "input-tablet-symbolic", lambda: bool(C.settings().get("tablet_active")),
     lambda on: run("python3", "/usr/lib/velthon/velthon/tablet.py", "--set", "tablet" if on else "pc"), True),
    ("split", "Split screen", "view-dual-symbolic", None, lambda _on: run("velthon-spaces", "--split"), True),
    ("shot", "Screenshot", "camera-photo-symbolic", None,
     lambda _on: run("sh", "-c", "sleep 0.6; velthon-session screenshot"), True),
    ("rec", "Record screen", "media-record-symbolic", None, lambda _on: run("velthon-session", "record"), True),
    ("kbd", "Keyboard", "input-keyboard-symbolic", None, lambda _on: run("velthon-keyboard", "show"), True),
    ("lock", "Lock", "system-lock-screen-symbolic", None, lambda _on: run("velthon-session", "lock"), True),
    ("settings", "Settings", "preferences-system-symbolic", None, lambda _on: run("velthon-settings"), True),
    ("power", "Power", "system-shutdown-symbolic", None, lambda _on: run("velthon-session", "power"), True),
]


class Shade(Gtk.Window):
    def __init__(self):
        super().__init__()
        vis = self.get_screen().get_rgba_visual()
        if vis:
            self.set_visual(vis)
        self.set_app_paintable(True)
        GtkLayerShell.init_for_window(self)
        GtkLayerShell.set_namespace(self, "velthon-shade")
        GtkLayerShell.set_layer(self, GtkLayerShell.Layer.OVERLAY)
        GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.ON_DEMAND)
        for e in (GtkLayerShell.Edge.TOP, GtkLayerShell.Edge.BOTTOM, GtkLayerShell.Edge.LEFT, GtkLayerShell.Edge.RIGHT):
            GtkLayerShell.set_anchor(self, e, True)
        GtkLayerShell.set_exclusive_zone(self, -1)
        t = C.theme()
        self.t = t
        C.apply_css(f"""
        .sh-panel {{ background: alpha({t['surface']}, 0.94); border: 1px solid alpha({t['edge']}, 0.8);
                     border-radius: 28px; padding: 22px 24px; box-shadow: 0 18px 48px rgba(0,0,0,0.45); }}
        .sh-time {{ color: {t['text']}; font-size: 48px; font-weight: 300; }}
        .sh-date {{ color: {t['accent']}; font-size: 13px; letter-spacing: 1px; }}
        .sh-batt {{ color: {t['muted']}; font-size: 14px; }}
        .sh-tile {{ background: alpha({t['text']}, 0.08); border: 1px solid alpha({t['edge']}, 0.9); border-radius: 22px;
                    min-width: 66px; min-height: 66px; padding: 0; box-shadow: none; }}
        .sh-tile.on {{ background: {t['accent']}; border-color: {t['accent']}; }}
        .sh-tile image {{ color: {t['text']}; }}
        .sh-tile.on image {{ color: {t['ink']}; }}
        .sh-name {{ color: {t['muted']}; font-size: 11px; }}
        .sh-row {{ background: alpha({t['text']}, 0.06); border-radius: 20px; padding: 10px 16px; }}
        .sh-row image {{ color: {t['text']}; }}
        .sh-row scale trough {{ min-height: 10px; border-radius: 5px; }}
        .sh-row scale highlight {{ background: {t['accent']}; border-radius: 5px; }}
        .sh-row scale slider {{ min-width: 26px; min-height: 26px; }}
        .sh-notes {{ background: alpha({t['text']}, 0.06); border-radius: 20px; padding: 14px 16px; border: none; box-shadow: none; }}
        .sh-notes label {{ color: {t['text']}; font-size: 14px; }}
        .sh-grab {{ background: alpha({t['text']}, 0.35); border-radius: 3px; min-height: 5px; min-width: 52px; }}
        """)
        self.connect("draw", self.paint)
        self.connect("key-press-event", lambda _w, e: e.keyval == Gdk.KEY_Escape and self.close_now())
        self.add_events(Gdk.EventMask.BUTTON_RELEASE_MASK)
        self.connect("button-release-event", lambda *_: self.close_now())      # a tap outside the panel closes it

        try:
            geo = Gdk.Display.get_default().get_monitor(0).get_geometry()
            sw = geo.width
        except Exception:
            sw = 1280
        width = max(360, min(560, sw - 32))
        ev = Gtk.EventBox()
        ev.add_events(Gdk.EventMask.BUTTON_RELEASE_MASK)
        ev.connect("button-release-event", lambda *_: True)                  # taps in the panel stay in the panel
        panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        panel.get_style_context().add_class("sh-panel")
        panel.set_size_request(width, -1)
        ev.add(panel)
        ev.set_halign(Gtk.Align.END)
        ev.set_valign(Gtk.Align.START)
        ev.set_margin_top(10)
        ev.set_margin_end(12)
        self.ev = ev

        # header: the time, the date, the battery
        head = Gtk.Box(spacing=8)
        tv = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.time_l = Gtk.Label(xalign=0)
        self.time_l.get_style_context().add_class("sh-time")
        self.date_l = Gtk.Label(xalign=0)
        self.date_l.get_style_context().add_class("sh-date")
        tv.pack_start(self.time_l, False, False, 0)
        tv.pack_start(self.date_l, False, False, 0)
        head.pack_start(tv, True, True, 0)
        self.batt_l = Gtk.Label(xalign=1, valign=Gtk.Align.END)
        self.batt_l.get_style_context().add_class("sh-batt")
        head.pack_end(self.batt_l, False, False, 0)
        panel.pack_start(head, False, False, 0)
        self.tick()
        GLib.timeout_add_seconds(15, self.tick)

        # tiles, four to a row (five on a wide panel)
        grid = Gtk.Grid(column_spacing=12, row_spacing=12, column_homogeneous=True)
        per = 5 if width >= 520 else 4
        self.tiles = {}
        for i, (key, name, icon, state, act, closes) in enumerate(TILES):
            cell = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            b = Gtk.Button()
            b.get_style_context().add_class("sh-tile")
            b.set_halign(Gtk.Align.CENTER)
            img = Gtk.Image.new_from_icon_name(icon, Gtk.IconSize.LARGE_TOOLBAR)
            img.set_pixel_size(26)
            b.add(img)
            b.connect("clicked", self.on_tile, key, state, act, closes)
            cell.pack_start(b, False, False, 0)
            lab = Gtk.Label(label=name)
            lab.get_style_context().add_class("sh-name")
            lab.set_max_width_chars(12)
            lab.set_ellipsize(3)
            cell.pack_start(lab, False, False, 0)
            grid.attach(cell, i % per, i // per, 1, 1)
            self.tiles[key] = (b, state)
        panel.pack_start(grid, False, False, 0)
        GLib.idle_add(self.refresh_tiles)

        # brightness and volume (their levels are read off the screen's thread and fill in a moment later)
        self.bright = self.slider("display-brightness-symbolic", 50,
                                  lambda v: run("brightnessctl", "-q", "s", f"{max(5, v)}%"))
        self.bright.set_no_show_all(True)
        panel.pack_start(self.bright, False, False, 0)
        self.vol = self.slider("audio-volume-high-symbolic", 50,
                               lambda v: run("wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", f"{v}%"))
        panel.pack_start(self.vol, False, False, 0)

        # notifications (VELTHON's notification list opens from here, or swipe down from the top left)
        nb = Gtk.Button(label="Notifications")
        self.nb = nb
        nb.get_style_context().add_class("sh-notes")
        nb.connect("clicked", lambda *_: (self.close_now(), run("swaync-client", "-op")))
        panel.pack_start(nb, False, False, 0)

        grab = Gtk.Box(halign=Gtk.Align.CENTER)
        grab.get_style_context().add_class("sh-grab")
        panel.pack_start(grab, False, False, 0)

        # swipe the panel up to close it
        drag = Gtk.GestureDrag.new(ev)
        drag.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        drag.connect("drag-update", lambda _g, _dx, dy: self.follow(min(0, dy)))
        drag.connect("drag-end", lambda _g, _dx, dy: self.close_now() if dy < -70 else self.follow(0))
        self._drag = drag

        self.add(ev)
        self.show_all()
        import threading
        threading.Thread(target=self.read_levels, daemon=True).start()
        # slides down from the top
        self.slide = -40
        self.follow(self.slide)
        GLib.timeout_add(12, self.slide_in)

    def read_levels(self):
        try:
            cur, mx = int(out("brightnessctl", "g") or 0), int(out("brightnessctl", "m") or 0)
            bval = round(cur * 100 / mx) if mx else None
        except ValueError:
            bval = None
        m = re.search(r"([\d.]+)", out("wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"))
        vval = int(float(m.group(1)) * 100) if m else None
        n = out("swaync-client", "-c").strip()

        def apply():
            if bval is not None:
                self.bright.sc.handler_block(self.bright.hid)
                self.bright.sc.set_value(bval)
                self.bright.sc.handler_unblock(self.bright.hid)
                self.bright.set_no_show_all(False)
                self.bright.show_all()
            if vval is not None:
                self.vol.sc.handler_block(self.vol.hid)
                self.vol.sc.set_value(vval)
                self.vol.sc.handler_unblock(self.vol.hid)
            self.nb.set_label(f"Notifications  ·  {n}" if n and n != "0" else "No new notifications")
            return False
        GLib.idle_add(apply)

    def slide_in(self):
        self.slide = min(0, self.slide + 8)
        self.follow(self.slide)
        return self.slide < 0

    def follow(self, dy):
        self.ev.set_margin_top(int(10 + dy))
        self.ev.set_opacity(max(0.2, 1 + dy / 260))

    def tick(self):
        self.time_l.set_text(time.strftime("%I:%M").lstrip("0") if not C.settings().get("clock24") else time.strftime("%H:%M"))
        self.date_l.set_text(time.strftime("%A, %B %d").upper())
        cap, ch = battery()
        self.batt_l.set_text("" if cap is None else f"{cap}%" + ("  · charging" if ch else ""))
        return True

    def refresh_tiles(self):
        """Reads each tile's state off the screen's thread (Bluetooth or Wi-Fi can take a moment to answer), so the
        panel opens at once and the tiles light up as their answers come in."""
        import threading

        def work():
            res = {}
            for key, (b, state) in list(self.tiles.items()):
                if state is None:
                    continue
                try:
                    res[key] = bool(state())
                except Exception:
                    res[key] = False
            GLib.idle_add(self.paint_tiles, res)
        threading.Thread(target=work, daemon=True).start()
        return False

    def paint_tiles(self, res):
        for key, on in res.items():
            ctx = self.tiles[key][0].get_style_context()
            ctx.add_class("on") if on else ctx.remove_class("on")
        return False

    def on_tile(self, b, key, state, act, closes):
        on = not b.get_style_context().has_class("on") if state is not None else True
        try:
            act(on)
        except Exception:
            pass
        if closes:
            self.close_now()
            return
        ctx = b.get_style_context()
        ctx.add_class("on") if on else ctx.remove_class("on")
        GLib.timeout_add(1200, self.refresh_tiles)

    def slider(self, icon, val, setter):
        row = Gtk.Box(spacing=12)
        row.get_style_context().add_class("sh-row")
        img = Gtk.Image.new_from_icon_name(icon, Gtk.IconSize.LARGE_TOOLBAR)
        img.set_pixel_size(22)
        row.pack_start(img, False, False, 0)
        sc = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
        sc.set_draw_value(False)
        sc.set_value(val)
        pend = {"t": 0}

        def changed(s):
            if pend["t"]:
                GLib.source_remove(pend["t"])
            pend["t"] = GLib.timeout_add(60, lambda: (setter(int(s.get_value())), pend.update(t=0), False)[2])
        row.hid = sc.connect("value-changed", changed)
        row.sc = sc
        row.pack_start(sc, True, True, 0)
        return row

    def paint(self, _w, cr):
        cr.set_source_rgba(0, 0, 0, 0.28)
        cr.set_operator(1)
        cr.paint()
        cr.set_operator(2)
        return False

    def close_now(self):
        Gtk.main_quit()
        return True


def main():
    # --open (the swipe down and the top bar in tablet mode) only opens: a swipe that also lands on the bar must
    # not open and close it again. Without it (a tile, a key), a second call closes the open Control Center.
    opening = "--open" in sys.argv
    sock = C.single_instance("shade", "open" if opening else "toggle")
    if sock is None:
        return
    Shade()
    C.on_message(sock, lambda m: None if (m or "").strip() == "open" else Gtk.main_quit())
    Gtk.main()


if __name__ == "__main__":
    main()
