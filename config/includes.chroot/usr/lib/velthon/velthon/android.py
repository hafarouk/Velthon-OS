"""VELTHON Android — turns on Android apps (APK support) once, with or without Google Play."""
import os
import subprocess
import sys
import threading
import time

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, GLib, Gtk  # noqa: E402

sys.path.insert(0, "/usr/lib/velthon")
from velthon import common as C  # noqa: E402

GLib.set_prgname("velthon-android")


def ready():
    return any(f.endswith(".img") for f in os.listdir("/var/lib/waydroid/images")) if os.path.isdir("/var/lib/waydroid/images") else False


def has_play():
    try:
        return "gapps" in open("/var/lib/waydroid/waydroid.cfg").read().lower()
    except OSError:
        return False


def session_running():
    return "RUNNING" in subprocess.run(["waydroid", "status"], capture_output=True, text=True).stdout.split("Session:")[-1][:20]


def start_session():
    if not session_running():
        subprocess.Popen(["waydroid", "session", "start"], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def is_live():
    try:
        return "boot=live" in open("/proc/cmdline").read() and not os.path.exists("/var/lib/waydroid/images/system.img")
    except Exception:
        return False


class Wizard(Gtk.Window):
    def __init__(self):
        super().__init__(title="Android apps")
        self.set_default_size(560, 460)
        self.set_icon_name("android")
        t = C.theme()
        C.apply_css(f"""
        window {{ background: {t['bg']}; }}
        .a-h1 {{ color: {t['text']}; font-size: 20px; font-weight: 400; }}
        .a-txt {{ color: {t['muted']}; font-size: 13px; }}
        .a-btn {{ background: {t['accent']}; color: {t['ink']}; border: none; border-radius: 12px; padding: 6px 16px; font-weight: 400; box-shadow: none; }}
        .a-sub {{ color: {t['muted']}; font-size: 11px; font-family: monospace; }}
        .a-choice {{ background: {t['card']}; border: 1px solid {t['edge']}; border-radius: 16px; padding: 14px; }}
        .a-choice:hover {{ border-color: {t['accent']}; }}
        .a-t {{ color: {t['text']}; font-size: 15px; font-weight: 400; }}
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

    def live_view(self):
        """On the USB stick everything new lives in memory, which is too small for Android — install VELTHON first."""
        self.clear()
        self.box.pack_start(Gtk.Image.new_from_pixbuf(C.icon("android", 64)), False, False, 0)
        self.label("Install VELTHON to use Android apps", "a-h1")
        self.label("You're running VELTHON from the USB stick. Here everything new is kept in the laptop's memory and is "
                   "erased when you restart, and Android needs about 3 GB of space. Install VELTHON on this laptop, "
                   "then turn on Android apps in Settings.", "a-txt")
        b = Gtk.Button(label="Install VELTHON on this laptop")
        b.get_style_context().add_class("a-btn")
        b.connect("clicked", lambda *_: C.run("velthon-install"))
        self.box.pack_start(b, False, False, 6)

    def choose_view(self):
        if is_live() and "--force" not in sys.argv:
            return self.live_view()
        self.clear()
        self.box.pack_start(Gtk.Image.new_from_pixbuf(C.icon("android", 64)), False, False, 0)
        self.label("Run Android apps on VELTHON", "a-h1")
        self.label("Android runs inside VELTHON, and its apps open in normal windows. This needs an internet connection "
                   "and about 3 GB of free space. It only runs while you use an Android app, so it doesn't slow the laptop down.", "a-txt")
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

        what = "Android with Google Play" if gapps else "Android"
        self.status.set_text(f"Getting ready to download {what}…")
        started = time.time()

        def show(line):
            """A friendly message for each step; the technical output only goes to the log."""
            import re
            m = re.search(r"([\d.]+)\s*MB\s*/\s*([\d.]+)\s*MB(?:\s+([\d.]+)\s*(MB|kB)/s)?", line)
            if m:
                done, total = float(m.group(1)), float(m.group(2)) or 1
                speed = float(m.group(3) or 0) / (1000 if m.group(4) == "kB" else 1)
                if self.pulse:
                    GLib.source_remove(self.pulse)
                    self.pulse = None
                self.bar.set_fraction(min(1, done / total))
                left = (total - done) / speed if speed > 0.05 else 0
                eta = f" · about {max(1, round(left / 60))} min left" if left else ""
                self.status.set_text(f"Downloading {what}… {round(100 * done / total)}%  ({done:.0f} of {total:.0f} MB){eta}")
                return False
            low = line.lower()
            for key, msg in (("validat", "Checking the download…"), ("extract", "Unpacking Android…"),
                             ("unpack", "Unpacking Android…"), ("starting the android", "Starting Android…"),
                             ("init", None), ("done", "Almost ready…")):
                if key in low and msg:
                    if not self.pulse:
                        self.pulse = GLib.timeout_add(150, lambda: (self.bar.pulse(), True)[1])
                    self.status.set_text(msg)
                    return False
            if time.time() - started > 90 and "Downloading" not in self.status.get_text():
                self.status.set_text(f"Setting up {what}… this can take 15–40 minutes on a slow connection.")
            return False

        def work():
            p = subprocess.Popen(["pkexec", "/usr/lib/velthon/velthon-android-root", typ], stdout=subprocess.PIPE,
                                 stderr=subprocess.STDOUT, text=True, bufsize=1)
            self.log = []
            buf = ""
            while True:
                ch = p.stdout.read(1)
                if not ch:
                    break
                if ch in "\r\n":           # downloads redraw their progress with \r, not new lines
                    line = buf.strip()
                    buf = ""
                    if line:
                        if ch == "\n":
                            self.log.append(line)
                        GLib.idle_add(show, line)
                else:
                    buf += ch
            ok = p.wait() == 0
            try:
                open(os.path.expanduser("~/android-setup.log"), "w").write("\n".join(self.log) + "\n")
            except Exception:
                pass
            GLib.idle_add(self.finish, ok, gapps)
        threading.Thread(target=work, daemon=True).start()

    def finish(self, ok, gapps):
        if self.pulse:
            GLib.source_remove(self.pulse)
            self.pulse = None
        if not ok:
            self.clear()
            self.label("Couldn’t set up Android", "a-h1")
            tail = "\n".join(getattr(self, "log", [])[-6:]) or "No details."
            low = tail.lower()
            if "no space" in low or "disk full" in low or "errno 28" in low:
                why = "The drive is full. Android needs about 3 GB free."
            elif "binder" in low:
                why = "This laptop's Android support (binder) didn't start. Restart and try again."
            elif "dns" in low or "connection" in low or "timed out" in low or "resolve" in low or "urlopen" in low:
                why = "The Android download didn't reach its server. Check the internet connection and try again."
            elif "not authorized" in low or "dismissed" in low:
                why = "The administrator password wasn't accepted."
            else:
                why = "Something went wrong while setting up Android. Try again; if it happens again, send VELTHON the file android-setup.log from your Home folder."
            self.label(why, "a-txt")
            d = Gtk.Label(label=tail, xalign=0)
            d.set_line_wrap(True)
            d.set_selectable(True)
            d.get_style_context().add_class("a-sub")
            more = Gtk.Expander(label="Technical details")
            more.add(d)
            self.box.pack_start(more, False, False, 0)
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
        if gapps or has_play():
            return self.register_view()
        self.clear()
        self.box.pack_start(Gtk.Image.new_from_pixbuf(C.icon("android", 64)), False, False, 0)
        self.label("Android apps are on", "a-h1")
        self.label("Double-click any .apk file to install it. Android apps appear in All Apps, in the Android folder, and open like any other window.", "a-txt")
        b = Gtk.Button(label="Done")
        b.connect("clicked", lambda *_: self.destroy())
        self.box.pack_start(b, False, False, 6)

    # ---------------------------------------------------------- Google Play: register this laptop
    def register_view(self):
        """Google only lets Play work on a registered device. VELTHON starts Android, reads the laptop's Google
        number for you, and walks through the three steps (no commands to type)."""
        self.clear()
        self.box.pack_start(Gtk.Image.new_from_pixbuf(C.icon("android", 64)), False, False, 0)
        self.label("One last step: register this laptop with Google", "a-h1")
        self.label("Google Play only works on devices Google knows. It takes a minute, once.", "a-txt")
        self.reg_status = Gtk.Label(label="Starting Android to get this laptop's Google number…", xalign=0)
        self.reg_status.set_line_wrap(True)
        self.reg_status.get_style_context().add_class("a-txt")
        self.box.pack_start(self.reg_status, False, False, 0)
        self.reg_bar = Gtk.ProgressBar()
        self.box.pack_start(self.reg_bar, False, False, 0)
        self.reg_area = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.box.pack_start(self.reg_area, False, False, 0)
        self.box.show_all()
        self.reg_pulse = GLib.timeout_add(150, lambda: (self.reg_bar.pulse(), True)[1])
        started = time.time()

        def work():
            start_session()
            # opening Play once makes Google's services create the number
            subprocess.Popen(["sh", "-c", "sleep 20; waydroid app launch com.android.vending"], start_new_session=True,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            num = ""
            while time.time() - started < 300 and not num:
                time.sleep(8)
                r = subprocess.run(["pkexec", "/usr/lib/velthon/velthon-android-root", "ID"], capture_output=True, text=True)
                num = "".join(ch for ch in (r.stdout or "") if ch.isdigit())
            GLib.idle_add(self.show_number, num)
        threading.Thread(target=work, daemon=True).start()

    def show_number(self, num):
        GLib.source_remove(self.reg_pulse)
        self.reg_bar.hide()
        for c in self.reg_area.get_children():
            self.reg_area.remove(c)
        if not num:
            self.reg_status.set_text("Android didn't give its Google number yet. Make sure you're online, wait a minute, "
                                     "then click Try again.")
            again = Gtk.Button(label="Try again")
            again.connect("clicked", lambda *_: self.register_view())
            self.reg_area.pack_start(again, False, False, 0)
            self.reg_area.show_all()
            return False
        self.reg_status.set_text("This laptop's Google number is ready. Follow the three steps:")
        entry = Gtk.Entry(text=num, editable=False)
        entry.get_style_context().add_class("a-t")
        self.reg_area.pack_start(entry, False, False, 0)
        steps = Gtk.Box(spacing=8)
        cp = Gtk.Button(label="1. Copy the number")
        cp.get_style_context().add_class("a-btn")
        cp.connect("clicked", lambda *_: (Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(num, -1), cp.set_label("✓ Copied")))
        op = Gtk.Button(label="2. Open Google's page")
        op.get_style_context().add_class("a-btn")
        op.connect("clicked", lambda *_: C.run("xdg-open", "https://www.google.com/android/uncertified"))
        steps.pack_start(cp, False, False, 0)
        steps.pack_start(op, False, False, 0)
        self.reg_area.pack_start(steps, False, False, 0)
        hint = Gtk.Label(label="On Google's page: sign in, paste the number into “Google Services Framework Android ID”, "
                               "tick “I'm not a robot” and click Register. You don't need the commands shown there.",
                         xalign=0)
        hint.set_line_wrap(True)
        hint.get_style_context().add_class("a-txt")
        self.reg_area.pack_start(hint, False, False, 0)
        done = Gtk.Button(label="3. I've registered: open Google Play")
        done.get_style_context().add_class("a-btn")
        done.connect("clicked", lambda *_: self.after_register())
        self.reg_area.pack_start(done, False, False, 0)
        later = Gtk.Label(label="Google can take up to 10 minutes to accept it. If Play still says “not certified”, "
                                "wait a little and click step 3 again.", xalign=0)
        later.set_line_wrap(True)
        later.get_style_context().add_class("a-txt")
        self.reg_area.pack_start(later, False, False, 0)
        self.reg_area.show_all()
        return False

    def after_register(self):
        """After the person registered on Google's page: VELTHON finishes by itself. It waits for Google to accept the
        laptop, starts Google Play over (its own data only), checks again every few minutes, and says clearly where it
        is. Nothing else to do but wait or click Check now."""
        C.save(play_registered_at=int(time.time()))
        for c in self.reg_area.get_children():
            self.reg_area.remove(c)
        self.steps = []
        for text in ("Registered with Google", "Google accepts this laptop (usually 5–20 minutes, sometimes longer)",
                     "Google Play starts over on this laptop", "Google Play is ready: sign in"):
            row = Gtk.Box(spacing=10)
            mark = Gtk.Label(label="\u2713" if not self.steps else "\u25CB")
            mark.get_style_context().add_class("a-txt")
            lab = Gtk.Label(label=text, xalign=0)
            lab.set_line_wrap(True)
            lab.get_style_context().add_class("a-txt")
            row.pack_start(mark, False, False, 0)
            row.pack_start(lab, True, True, 0)
            self.reg_area.pack_start(row, False, False, 0)
            self.steps.append(mark)
        btns = Gtk.Box(spacing=8)
        now = Gtk.Button(label="Check now")
        now.get_style_context().add_class("a-btn")
        now.connect("clicked", lambda *_: self.play_check(manual=True))
        again = Gtk.Button(label="Open Google's page again")
        again.connect("clicked", lambda *_: C.run("xdg-open", "https://www.google.com/android/uncertified"))
        btns.pack_start(now, False, False, 0)
        btns.pack_start(again, False, False, 0)
        self.reg_area.pack_start(btns, False, False, 0)
        self.reg_area.show_all()
        self.reg_tries = 0
        self.reg_status.set_text("Done on your side. VELTHON is finishing the rest: you can leave this window open.")
        self.play_check()
        GLib.timeout_add_seconds(240, self.play_check)       # every 4 minutes while this window is open

    def mark(self, i, state):
        if 0 <= i < len(getattr(self, "steps", [])):
            self.steps[i].set_text({"done": "\u2713", "busy": "\u25D4", "todo": "\u25CB"}[state])

    def play_check(self, manual=False):
        if getattr(self, "reg_busy", False):
            return True
        self.reg_busy = True
        self.reg_tries = getattr(self, "reg_tries", 0) + (0 if manual else 1)
        self.mark(1, "busy")
        self.reg_status.set_text("Checking with Google…")

        def work():
            start_session()
            for _ in range(60):
                if session_running():
                    break
                time.sleep(1)
            GLib.idle_add(self.mark, 2, "busy")
            subprocess.run(["pkexec", "/usr/lib/velthon/velthon-android-root", "REFRESH"], capture_output=True, text=True)
            subprocess.run(["waydroid", "app", "launch", "com.android.vending"], capture_output=True, text=True)
            time.sleep(40)          # Play asks Google again when it starts
            r = subprocess.run(["pkexec", "/usr/lib/velthon/velthon-android-root", "CHECK"], capture_output=True, text=True)
            GLib.idle_add(self.play_checked, (r.stdout or "").strip() == "ok")
        threading.Thread(target=work, daemon=True).start()
        return True

    def play_checked(self, ok):
        self.reg_busy = False
        if ok:
            for i in range(4):
                self.mark(i, "done")
            self.reg_status.set_text("Google Play is ready. Sign in with your Google account in the Play window.")
            subprocess.Popen(["notify-send", "-i", "android", "Google Play is ready", "Sign in with your Google account in Play."])
            return False
        self.mark(1, "busy")
        self.mark(2, "todo")
        mins = int((time.time() - int(C.settings().get("play_registered_at", time.time()))) / 60)
        self.reg_status.set_text(f"Google hasn't accepted this laptop yet ({mins} min so far). VELTHON checks again every "
                                 "4 minutes while this window is open. If it's been over an hour, open Google's page "
                                 "again and make sure the number was registered with the same Google account.")
        return False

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
          "Find it in All Apps → Android" if ok else C.friendly_error(r.stderr or r.stdout, "Android app"))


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
    if len(sys.argv) > 1 and sys.argv[1] == "register":       # App Center › Google Play › Register this laptop
        w = Wizard()
        w.register_view()
        Gtk.main()
        return
    w = Wizard()
    if "--gapps" in sys.argv and not is_live():      # App Center › Google Play: straight to "with Google Play"
        GLib.idle_add(lambda: (w.install(True), False)[1])
    Gtk.main()


if __name__ == "__main__":
    main()
