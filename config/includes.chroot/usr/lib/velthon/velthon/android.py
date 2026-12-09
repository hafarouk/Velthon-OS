"""VELTHON Android — turns on Android apps (APK support) once, with or without Google Play."""
import os
import subprocess
import sys
import threading

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk  # noqa: E402

sys.path.insert(0, "/usr/lib/velthon")
from velthon import common as C  # noqa: E402

GLib.set_prgname("velthon-android")


def ready():
    return any(f.endswith(".img") for f in os.listdir("/var/lib/waydroid/images")) if os.path.isdir("/var/lib/waydroid/images") else False


def session_running():
    return "RUNNING" in subprocess.run(["waydroid", "status"], capture_output=True, text=True).stdout.split("Session:")[-1][:20]


def start_session():
    if not session_running():
        subprocess.Popen(["waydroid", "session", "start"], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


class Wizard(Gtk.Window):
    def __init__(self):
        super().__init__(title="Android apps")
        self.set_default_size(560, 460)
        self.set_icon_name("android")
        t = C.theme()
        C.apply_css(f"""
        window {{ background: {t['bg']}; }}
        .a-h1 {{ color: {t['text']}; font-size: 24px; font-weight: 600; }}
        .a-txt {{ color: {t['muted']}; font-size: 14px; }}
        .a-choice {{ background: {t['card']}; border: 1px solid {t['edge']}; border-radius: 16px; padding: 14px; }}
        .a-choice:hover {{ border-color: {t['accent']}; }}
        .a-t {{ color: {t['text']}; font-size: 15px; font-weight: 600; }}
        progressbar progress {{ background: {t['accent']}; border-radius: 4px; }}
        """)
        self.box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.box.set_margin_top(28)
        self.box.set_margin_start(30)
        self.box.set_margin_end(30)
        self.box.set_margin_bottom(24)
        self.add(self.box)
        self.connect("destroy", Gtk.main_quit)
        if ready():
            self.done_view()
        else:
            self.choose_view()
        self.show_all()

    def clear(self):
        for c in self.box.get_children():
            self.box.remove(c)

    def label(self, text, cls):
        l = Gtk.Label(label=text, xalign=0)
        l.set_line_wrap(True)
        l.get_style_context().add_class(cls)
        self.box.pack_start(l, False, False, 0)

    def choose_view(self):
        self.clear()
        self.box.pack_start(Gtk.Image.new_from_pixbuf(C.icon("android", 64)), False, False, 0)
        self.label("Run Android apps on VELTHON", "a-h1")
        self.label("Android runs inside VELTHON, and its apps open in normal windows. This needs an internet connection "
                   "and about 1 GB. It only runs while you use an Android app, so it doesn't slow the laptop down.", "a-txt")
        for gapps, title, sub in ((False, "Android apps (recommended)", "Lighter. Install any APK by double-clicking it, or use a store like F-Droid or Aurora."),
                                  (True, "Android apps with Google Play", "Adds Google Play and Google services. Heavier. Google asks you to register the device once.")):
            b = Gtk.Button()
            b.get_style_context().add_class("v-flat")
            v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            v.get_style_context().add_class("a-choice")
            a = Gtk.Label(label=title, xalign=0)
            a.get_style_context().add_class("a-t")
            s = Gtk.Label(label=sub, xalign=0)
            s.set_line_wrap(True)
            s.get_style_context().add_class("a-txt")
            v.pack_start(a, False, False, 0)
            v.pack_start(s, False, False, 0)
            b.add(v)
            b.connect("clicked", lambda _b, g=gapps: self.install(g))
            self.box.pack_start(b, False, False, 0)

    def install(self, gapps):
        self.clear()
        self.label("Setting up Android…", "a-h1")
        self.status = Gtk.Label(label="Downloading Android. This takes a few minutes.", xalign=0)
        self.status.get_style_context().add_class("a-txt")
        self.status.set_line_wrap(True)
        self.box.pack_start(self.status, False, False, 0)
        self.bar = Gtk.ProgressBar()
        self.box.pack_start(self.bar, False, False, 6)
        self.box.show_all()
        self.pulse = GLib.timeout_add(150, lambda: (self.bar.pulse(), True)[1])
        typ = "GAPPS" if gapps else "VANILLA"

        def work():
            p = subprocess.Popen(["pkexec", "/usr/lib/velthon/velthon-android-root", typ], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            for line in p.stdout:
                line = line.strip()
                if line:
                    GLib.idle_add(self.status.set_text, line[-120:])
            ok = p.wait() == 0
            GLib.idle_add(self.finish, ok, gapps)
        threading.Thread(target=work, daemon=True).start()

    def finish(self, ok, gapps):
        GLib.source_remove(self.pulse)
        if not ok:
            self.clear()
            self.label("Couldn’t set up Android", "a-h1")
            self.label("Check the internet connection and try again.", "a-txt")
            b = Gtk.Button(label="Try again")
            b.connect("clicked", lambda *_: self.choose_view() or self.box.show_all())
            self.box.pack_start(b, False, False, 0)
            self.box.show_all()
            return False
        subprocess.run(["waydroid", "prop", "set", "persist.waydroid.multi_windows", "true"], capture_output=True)
        start_session()
        self.done_view(gapps)
        self.box.show_all()
        return False

    def done_view(self, gapps=False):
        self.clear()
        self.box.pack_start(Gtk.Image.new_from_pixbuf(C.icon("android", 64)), False, False, 0)
        self.label("Android apps are on", "a-h1")
        self.label("Double-click any .apk file to install it. Android apps appear in Launchpad, in the Android folder, and open like any other window.", "a-txt")
        if gapps:
            self.label("Google Play: if it says this device isn't certified, open google.com/android/uncertified, sign in, "
                       "and register this device. Then restart Android in Settings.", "a-txt")
        b = Gtk.Button(label="Done")
        b.connect("clicked", lambda *_: self.destroy())
        self.box.pack_start(b, False, False, 6)


def install_apk(path):
    if not ready():
        C.run("velthon-android")
        return
    C.run("notify-send", "-i", "android", "Installing Android app", os.path.basename(path))
    start_session()
    for _ in range(60):
        if session_running():
            break
        import time
        time.sleep(1)
    r = subprocess.run(["waydroid", "app", "install", path], capture_output=True, text=True)
    ok = r.returncode == 0
    C.run("notify-send", "-i", "android", "Android app installed" if ok else "Couldn’t install the app",
          "Find it in Launchpad → Android" if ok else (r.stderr or r.stdout)[-160:])


def main():
    if len(sys.argv) > 2 and sys.argv[1] == "apk":
        install_apk(sys.argv[2])
        return
    if len(sys.argv) > 1 and sys.argv[1] == "restart":
        subprocess.run(["waydroid", "session", "stop"], capture_output=True)
        start_session()
        return
    if len(sys.argv) > 1 and sys.argv[1] == "stop":
        subprocess.run(["waydroid", "session", "stop"], capture_output=True)
        return
    Wizard()
    Gtk.main()


if __name__ == "__main__":
    main()
