"""VELTHON power menu: Lock, Sleep, Log out, Restart, Shut down, and Restart to the PC's firmware setup.

Opens from the power key, Ctrl+Alt+Delete, Super+X, the Power chip on the Today page, the power button in
All Apps, the desktop's right-click menu and the VELTHON menu. Esc or a click on the dark background closes it."""
import os
import pwd
import struct
import subprocess
import sys

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gdk, GLib, Gtk, GtkLayerShell  # noqa: E402

sys.path.insert(0, "/usr/lib/velthon")
from velthon import common as C  # noqa: E402

EFI_VAR = "/sys/firmware/efi/efivars/OsIndicationsSupported-8be4df61-93ca-11d2-aa0d-00e098032b8c"


def firmware_setup_supported():
    """True when the firmware lets the system ask for its setup screen on the next start (UEFI OsIndications)."""
    try:
        data = open(EFI_VAR, "rb").read()
        return len(data) >= 12 and struct.unpack("<Q", data[4:12])[0] & 1 == 1
    except Exception:
        return False


def live_session():
    try:
        return "boot=live" in open("/proc/cmdline").read()
    except Exception:
        return False


def sh(*cmd):
    return subprocess.run(list(cmd), stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)


class Power(Gtk.Window):
    def __init__(self):
        super().__init__()
        self.set_title("Power")
        GtkLayerShell.init_for_window(self)
        GtkLayerShell.set_namespace(self, "velthon-power")
        GtkLayerShell.set_layer(self, GtkLayerShell.Layer.OVERLAY)
        GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.EXCLUSIVE)
        for e in (GtkLayerShell.Edge.TOP, GtkLayerShell.Edge.BOTTOM, GtkLayerShell.Edge.LEFT, GtkLayerShell.Edge.RIGHT):
            GtkLayerShell.set_anchor(self, e, True)
        GtkLayerShell.set_exclusive_zone(self, -1)
        scr = self.get_screen()
        vis = scr.get_rgba_visual()
        if vis:
            self.set_visual(vis)
        self.set_app_paintable(True)
        t = C.theme()
        acc = t["accent"]
        C.apply_css(f"""
        .pw-bg {{ background: rgba(8,12,24,0.78); }}
        .pw-hi {{ color: #FFFFFF; font-size: 26px; font-weight: 400; }}
        .pw-sub {{ color: rgba(255,255,255,0.62); font-size: 14px; }}
        .pw-btn {{ background: transparent; border: none; box-shadow: none; padding: 6px; }}
        .pw-ring {{ background: rgba(255,255,255,0.10); border: 1px solid rgba(255,255,255,0.18); border-radius: 999px;
                    min-width: 84px; min-height: 84px; }}
        .pw-btn:hover .pw-ring, .pw-btn:focus .pw-ring {{ background: rgba(255,255,255,0.22); border-color: {acc}; }}
        .pw-btn.pw-danger:hover .pw-ring, .pw-btn.pw-danger:focus .pw-ring {{ background: rgba(229,72,77,0.45); border-color: #E5484D; }}
        .pw-lab {{ color: #FFFFFF; font-size: 14px; font-weight: 500; }}
        .pw-link {{ background: rgba(255,255,255,0.08); border: 1px solid rgba(255,255,255,0.14); border-radius: 18px;
                    padding: 6px 16px; color: #FFFFFF; box-shadow: none; }}
        .pw-link:hover, .pw-link:focus {{ background: rgba(255,255,255,0.18); border-color: {acc}; }}
        .pw-link label {{ color: #FFFFFF; font-size: 13px; }}
        .pw-note {{ color: rgba(255,255,255,0.80); font-size: 13px; }}
        .pw-hint {{ color: rgba(255,255,255,0.45); font-size: 12px; }}
        """)
        root = Gtk.EventBox()
        root.get_style_context().add_class("pw-bg")
        root.connect("button-release-event", self.on_bg)
        self.add(root)
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=22)
        col.set_halign(Gtk.Align.CENTER)
        col.set_valign(Gtk.Align.CENTER)
        root.add(col)

        try:
            name = (pwd.getpwuid(os.getuid()).pw_gecos or "").split(",")[0].split(" ")[0] or pwd.getpwuid(os.getuid()).pw_name
        except Exception:
            name = ""
        hi = Gtk.Label(label=f"What would you like to do, {name}?" if name else "What would you like to do?")
        hi.get_style_context().add_class("pw-hi")
        col.pack_start(hi, False, False, 0)

        row = Gtk.Box(spacing=26)
        row.set_halign(Gtk.Align.CENTER)
        col.pack_start(row, False, False, 8)
        acts = [("Lock", "Lock", self.do_lock, False),
                ("Quiet", "Sleep", self.do_sleep, False)]
        if not live_session():
            acts.append(("LogOut", "Log out", self.do_logout, False))
        acts += [("Restart", "Restart", self.do_restart, False),
                 ("Power", "Shut down", self.do_poweroff, True)]
        self.first = None
        for icon, label, fn, danger in acts:
            b = self.big(icon, label, fn, danger)
            row.pack_start(b, False, False, 0)
            self.first = self.first or b
        self.shut_btn = b

        # Restart to the firmware setup (the PC's own setup / boot options screen)
        self.fw = firmware_setup_supported()
        fwb = Gtk.Button()
        fwb.get_style_context().add_class("pw-link")
        bx = Gtk.Box(spacing=8)
        bx.pack_start(Gtk.Image.new_from_pixbuf(C.vicon_pixbuf("Firmware", 16, "#FFFFFF", style="line")), False, False, 0)
        bx.pack_start(Gtk.Label(label="Restart to firmware setup (boot options)"), False, False, 0)
        fwb.add(bx)
        fwb.set_halign(Gtk.Align.CENTER)
        fwb.connect("clicked", self.do_firmware)
        col.pack_start(fwb, False, False, 0)
        self.note = Gtk.Label()
        self.note.get_style_context().add_class("pw-note")
        self.note.set_line_wrap(True)
        self.note.set_max_width_chars(70)
        self.note.set_justify(Gtk.Justification.CENTER)
        self.note.set_no_show_all(True)
        col.pack_start(self.note, False, False, 0)
        self.note_btn = Gtk.Button(label="Restart now")
        self.note_btn.get_style_context().add_class("pw-link")
        self.note_btn.set_halign(Gtk.Align.CENTER)
        self.note_btn.set_no_show_all(True)
        self.note_btn.connect("clicked", self.do_restart)
        col.pack_start(self.note_btn, False, False, 0)

        hint = Gtk.Label(label="Esc to cancel")
        hint.get_style_context().add_class("pw-hint")
        col.pack_start(hint, False, False, 6)

        self.connect("key-press-event", self.on_key)
        self.show_all()
        GLib.idle_add(lambda: self.first.grab_focus() and False)

    def big(self, icon, label, fn, danger):
        b = Gtk.Button()
        b.get_style_context().add_class("pw-btn")
        if danger:
            b.get_style_context().add_class("pw-danger")
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        ring = Gtk.Box()
        ring.get_style_context().add_class("pw-ring")
        img = Gtk.Image.new_from_pixbuf(C.vicon_pixbuf(icon, 34, "#FFFFFF", style="line"))
        img.set_hexpand(True)
        img.set_vexpand(True)
        ring.pack_start(img, True, True, 0)
        v.pack_start(ring, False, False, 0)
        lab = Gtk.Label(label=label)
        lab.get_style_context().add_class("pw-lab")
        v.pack_start(lab, False, False, 0)
        b.add(v)
        b.connect("clicked", lambda *_: fn())
        return b

    def on_bg(self, _w, e):
        if e.button == 1:
            Gtk.main_quit()
        return False

    def on_key(self, _w, e):
        if e.keyval == Gdk.KEY_Escape:
            Gtk.main_quit()
            return True
        if e.keyval == Gdk.KEY_XF86PowerOff:
            # pressing the power key again while the menu is open means "shut down"
            self.do_poweroff()
            return True
        return False

    def leave(self, *cmd, lock_first=False):
        self.hide()
        while Gtk.events_pending():
            Gtk.main_iteration()
        if lock_first:
            sh("velthon-session", "lock")
        r = sh(*cmd)
        if r.returncode != 0:
            subprocess.Popen(["notify-send", "-a", "VELTHON", "Couldn't do that", (r.stderr or "").strip()[:200]])
        Gtk.main_quit()

    def do_lock(self):
        self.hide()
        subprocess.Popen(["velthon-session", "lock"], start_new_session=True)
        Gtk.main_quit()

    def do_sleep(self):
        self.leave("systemctl", "suspend", lock_first=True)

    def do_logout(self):
        self.leave("labwc", "--exit")

    def do_restart(self, *_):
        self.leave("systemctl", "reboot")

    def do_poweroff(self):
        self.leave("systemctl", "poweroff")

    def do_firmware(self, *_):
        if self.fw:
            self.hide()
            while Gtk.events_pending():
                Gtk.main_iteration()
            r = sh("systemctl", "reboot", "--firmware-setup")
            if r.returncode == 0:
                Gtk.main_quit()
                return
            self.show_all()
        self.note.set_text("This PC doesn't let VELTHON open its setup screen directly. Restart, then while the logo "
                           "shows press Esc (Chromebooks with UEFI firmware: Esc opens the boot menu and setup), "
                           "or F2, F12 or Delete on most other PCs.")
        self.note.show()
        self.note_btn.show()
        self.note_btn.grab_focus()


def main():
    sock = C.single_instance("power")
    if sock is None:      # already open: the open menu closes (power key pressed twice is handled in the window)
        return
    Power()
    C.on_message(sock, lambda _m: Gtk.main_quit())
    Gtk.main()


if __name__ == "__main__":
    main()
