"""VELTHON USB Maker: write any start-up image (.iso or .img, also .xz-compressed) to a USB stick or SD card,
so a PC can start from it: VELTHON itself, or any other system.

Only removable USB and SD drives are offered, never the drive VELTHON runs from. Writing happens in
velthon-admin (write-usb), which checks the drive again, at the lowest CPU and disk priority, so the desktop
stays smooth. © 2026 VELTHON.
"""
import json
import os
import re
import subprocess
import sys
import threading

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk  # noqa: E402

sys.path.insert(0, "/usr/lib/velthon")
from velthon import common as C  # noqa: E402

GLib.set_prgname("velthon-usb")


def human(n):
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1000 or unit == "TB":
            return f"{n:.0f} {unit}" if unit in ("B", "KB") else f"{n:.1f} {unit}"
        n /= 1000.0


def drives():
    """Removable USB / SD drives: [(path, label, size)]; never the disk the system runs from."""
    try:
        data = json.loads(subprocess.run(["lsblk", "-J", "-b", "-o", "NAME,PATH,SIZE,TRAN,RM,HOTPLUG,MODEL,VENDOR,TYPE,MOUNTPOINTS"],
                                         capture_output=True, text=True, timeout=5).stdout)
    except Exception:
        return []
    out = []
    for d in data.get("blockdevices", []):
        if d.get("type") != "disk" or not d.get("size"):
            continue
        usb = d.get("tran") == "usb" or (d.get("tran") in (None, "mmc") and str(d.get("name", "")).startswith("mmcblk")
                                         and (d.get("rm") or d.get("hotplug")))
        if not usb or not (d.get("rm") or d.get("hotplug") or d.get("tran") == "usb"):
            continue
        mounts = []

        def walk(n):
            mounts.extend(m for m in (n.get("mountpoints") or []) if m)
            for c in n.get("children") or []:
                walk(c)
        walk(d)
        if any(m in ("/", "/boot", "/boot/efi", "/usr", "/run/live/medium") or m.startswith("/run/live") for m in mounts):
            continue                                           # the drive VELTHON itself runs from
        name = " ".join(x for x in ((d.get("vendor") or "").strip(), (d.get("model") or "").strip()) if x) or "USB drive"
        out.append((d["path"], f"{name} · {human(int(d['size']))} · {d['path']}", int(d["size"])))
    return out


class Maker(Gtk.Window):
    def __init__(self):
        super().__init__(title="USB Maker")
        self.set_default_size(620, 440)
        self.set_icon_name("drive-removable-media")
        t = C.theme()
        C.apply_css(f"""
        .um {{ background: {t['bg']}; color: {t['text']}; }}
        .um-title {{ font-size: 22px; font-weight: 300; }}
        .um-sub {{ color: {t['muted']}; font-size: 13px; }}
        .um-card {{ background: {t['surface']}; border-radius: 12px; padding: 16px; }}
        .um-go {{ background: {t['accent']}; color: {t['ink']}; border: none; border-radius: 10px; padding: 10px 22px; font-weight: 400; }}
        .um-go:disabled {{ opacity: 0.4; }}
        .um-warn {{ color: #FFB547; font-size: 13px; }}
        progressbar trough {{ min-height: 8px; border-radius: 4px; background: {C.with_alpha(t['text'], 0.08)}; }}
        progressbar progress {{ min-height: 8px; border-radius: 4px; background: {t['accent']}; }}
        """)
        self.get_style_context().add_class("um")
        self.image = None
        self.proc = None
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        for m in ("top", "bottom", "start", "end"):
            getattr(col, f"set_margin_{m}")(26)
        self.add(col)
        h = Gtk.Label(label="Make a bootable USB", xalign=0)
        h.get_style_context().add_class("um-title")
        col.pack_start(h, False, False, 0)
        sub = Gtk.Label(label="Write a start-up image (.iso or .img) to a USB stick or SD card, then start any PC "
                              "from it: VELTHON, or another system.", xalign=0, wrap=True)
        sub.get_style_context().add_class("um-sub")
        col.pack_start(sub, False, False, 0)

        card = Gtk.Grid(column_spacing=14, row_spacing=14)
        card.get_style_context().add_class("um-card")
        col.pack_start(card, False, False, 0)
        card.attach(Gtk.Label(label="1  Image", xalign=0), 0, 0, 1, 1)
        self.pick = Gtk.FileChooserButton(title="Choose a start-up image", action=Gtk.FileChooserAction.OPEN)
        f = Gtk.FileFilter()
        f.set_name("Start-up images (.iso, .img, .xz)")
        for pat in ("*.iso", "*.img", "*.iso.xz", "*.img.xz", "*.ISO", "*.IMG"):
            f.add_pattern(pat)
        self.pick.add_filter(f)
        self.pick.set_current_folder(os.path.expanduser("~/Downloads") if os.path.isdir(os.path.expanduser("~/Downloads")) else os.path.expanduser("~"))
        self.pick.set_hexpand(True)
        self.pick.connect("file-set", self.on_image)
        card.attach(self.pick, 1, 0, 1, 1)
        card.attach(Gtk.Label(label="2  USB drive", xalign=0), 0, 1, 1, 1)
        self.combo = Gtk.ComboBoxText()
        self.combo.set_hexpand(True)
        self.combo.connect("changed", lambda *_: self.update())
        card.attach(self.combo, 1, 1, 1, 1)

        self.warn = Gtk.Label(xalign=0, wrap=True)
        self.warn.get_style_context().add_class("um-warn")
        col.pack_start(self.warn, False, False, 0)
        self.bar = Gtk.ProgressBar(show_text=False)
        self.bar.set_no_show_all(True)
        col.pack_start(self.bar, False, False, 0)
        self.status = Gtk.Label(xalign=0, wrap=True)
        self.status.get_style_context().add_class("um-sub")
        col.pack_start(self.status, False, False, 0)

        row = Gtk.Box(spacing=10)
        col.pack_end(row, False, False, 0)
        self.go = Gtk.Button(label="Make bootable USB")
        self.go.get_style_context().add_class("um-go")
        self.go.connect("clicked", self.on_go)
        row.pack_end(self.go, False, False, 0)
        foot = Gtk.Label(label="© 2026 VELTHON", xalign=0)
        foot.get_style_context().add_class("um-sub")
        row.pack_start(foot, False, False, 0)

        self.known = None
        self.refresh()
        GLib.timeout_add_seconds(3, self.refresh)        # sticks plugged in or taken out show up by themselves
        self.connect("destroy", Gtk.main_quit)
        self.show_all()
        self.update()

    def on_image(self, b):
        self.image = b.get_filename()
        self.update()

    def refresh(self):
        if self.proc:
            return True
        ds = drives()
        key = [d[0] for d in ds]
        if key != self.known:
            cur = self.combo.get_active_id()
            self.known = key
            self.combo.remove_all()
            for path, label, _size in ds:
                self.combo.append(path, label)
            if cur in key:
                self.combo.set_active_id(cur)
            elif ds:
                self.combo.set_active(0)
            self.update()
        return True

    def update(self):
        dev = self.combo.get_active_id()
        if not self.known:
            self.warn.set_text("Plug in a USB stick or SD card (8 GB or more for VELTHON).")
        elif dev:
            self.warn.set_text(f"Everything on {self.combo.get_active_text().split(' · ')[0]} will be erased.")
        else:
            self.warn.set_text("")
        size = next((s for p, _l, s in drives() if p == dev), 0) if dev else 0
        img = self.image
        ok = bool(img and dev and os.path.isfile(img))
        if ok and not img.endswith(".xz") and size and os.path.getsize(img) > size:
            self.warn.set_text("This image is bigger than the drive. Choose a bigger USB drive.")
            ok = False
        self.go.set_sensitive(ok and not self.proc)

    def on_go(self, _b):
        dev, label = self.combo.get_active_id(), self.combo.get_active_text().split(" · ")[0]
        d = Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.WARNING,
                              buttons=Gtk.ButtonsType.NONE, text=f"Erase {label} and write the image?")
        d.format_secondary_text(f"{os.path.basename(self.image)} will be written to {label} ({dev}). "
                                "Everything on it now will be lost.")
        d.add_button("Cancel", Gtk.ResponseType.CANCEL)
        d.add_button("Erase and write", Gtk.ResponseType.OK)
        r = d.run()
        d.destroy()
        if r != Gtk.ResponseType.OK:
            return
        self.total = os.path.getsize(self.image)
        self.bar.show()
        self.bar.set_fraction(0)
        self.status.set_text("Asking for your password…")
        self.pick.set_sensitive(False)
        self.combo.set_sensitive(False)
        self.proc = subprocess.Popen(["pkexec", "/usr/lib/velthon/velthon-admin", "write-usb", self.image, dev],
                                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
        self.update()
        threading.Thread(target=self.follow, daemon=True).start()

    def follow(self):
        last = ""
        for line in self.proc.stdout:
            line = line.strip()
            last = line or last
            m = re.match(r"^(\d+) bytes", line)
            if m:
                done = int(m.group(1))
                GLib.idle_add(self.progress, done)
            elif line.startswith("STEP "):
                GLib.idle_add(self.status.set_text, line[5:])
        rc = self.proc.wait()
        GLib.idle_add(self.finished, rc, last)

    def progress(self, done):
        frac = min(1.0, done / max(1, self.total))
        self.bar.set_fraction(frac)
        self.status.set_text(f"Writing… {human(done)} of {human(self.total)} ({frac * 100:.0f}%)")
        return False

    def finished(self, rc, last):
        self.proc = None
        self.pick.set_sensitive(True)
        self.combo.set_sensitive(True)
        if rc == 0:
            self.bar.set_fraction(1.0)
            self.status.set_text("Done. The USB drive is ready: you can take it out and start a PC from it "
                                 "(on most PCs, press F12, F9 or Esc at start-up to choose it).")
        elif rc in (126, 127):
            self.bar.hide()
            self.status.set_text("Cancelled.")
        else:
            self.status.set_text("Couldn't write the USB drive: " + (last or "unknown error") +
                                 ". Try another USB port or drive.")
        self.update()
        return False


def main():
    Maker()
    Gtk.main()


if __name__ == "__main__":
    main()
