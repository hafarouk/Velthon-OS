"""More VELTHON Settings panels: Mouse & touchpad, Date & time, Users, Notifications, Updates, Storage, Printers, Default apps.
Mixed into the Settings window (settings.py), so self.row / self.h2 / self.button / self.switch are available."""
import json
import os
import pty
import re
import shutil
import subprocess
import threading
import time

from gi.repository import Gdk, GLib, Gio, Gtk

from velthon import common as C

ADMIN = "/usr/lib/velthon/velthon-admin"


def sh(*cmd, timeout=8):
    try:
        return subprocess.run(list(cmd), capture_output=True, text=True, timeout=timeout).stdout
    except Exception:
        return ""


def human(n):
    for u in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or u == "TB":
            return f"{n:.0f} {u}" if u in ("B", "KB") else f"{n:.1f} {u}"
        n /= 1024


def du(path):
    total = 0
    for root, _dirs, files in os.walk(path, onerror=lambda e: None):
        for f in files:
            try:
                total += os.lstat(os.path.join(root, f)).st_size
            except OSError:
                pass
    return total



def velthon_version():
    """VELTHON's version as the installed packages give it (velthon-desktop writes /usr/share/velthon/version),
    e.g. 0.1~preview+b231 -> 'VELTHON OS 0.1 Preview (build 231)'."""
    try:
        v = open("/usr/share/velthon/version").read().strip()
    except OSError:
        return "VELTHON OS 0.1 Preview"
    base, _, build = v.partition("+")
    num, _, tag = base.partition("~")
    text = f"VELTHON OS {num}" + (f" {tag.capitalize()}" if tag else "")
    if build:
        text += f" (build {build.lstrip('b')})"
    return text

class More:
    # ------------------------------------------------------------------ Mouse & touchpad
    RC = os.path.expanduser("~/.config/labwc/rc.xml")

    def rc_get(self, tag, default):
        try:
            m = re.search(rf'<device category="touchpad">.*?<{tag}>([^<]*)</{tag}>', open(self.RC).read(), re.S)
            return m.group(1) if m else default
        except Exception:
            return default

    def rc_set(self, tag, value, category="touchpad"):
        try:
            x = open(self.RC).read()
        except Exception:
            return
        block = re.search(rf'(<device category="{category}">)(.*?)(</device>)', x, re.S)
        if not block:
            return
        inner = block.group(2)
        if f"<{tag}>" in inner:
            inner = re.sub(rf"<{tag}>[^<]*</{tag}>", f"<{tag}>{value}</{tag}>", inner)
        else:
            inner += f"<{tag}>{value}</{tag}>"
        x = x[:block.start(2)] + inner + x[block.end(2):]
        open(self.RC, "w").write(x)
        sh("labwc", "--reconfigure")

    def p_mouse(self):
        self.clear("Mouse & touchpad")
        self.h2("Touchpad")
        speed = float(self.rc_get("pointerSpeed", "0.2"))
        sl = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, -1, 1, 0.1)
        sl.set_value(speed)
        sl.set_draw_value(False)
        sl.set_size_request(240, -1)
        sl.connect("value-changed", lambda w: self.rc_set("pointerSpeed", f"{w.get_value():.1f}"))
        self.row("Pointer speed", None, sl, "Spaces")
        self.row("Tap to click", "Tap with one finger to click, two fingers to right-click",
                 self.switch(self.rc_get("tap", "yes") == "yes", lambda v: self.rc_set("tap", "yes" if v else "no")), "Add")
        self.row("Natural scrolling", "Content moves with your fingers, like a phone",
                 self.switch(self.rc_get("naturalScroll", "yes") == "yes", lambda v: self.rc_set("naturalScroll", "yes" if v else "no")), "Spaces")
        self.row("Ignore the touchpad while typing", None,
                 self.switch(self.rc_get("disableWhileTyping", "yes") == "yes", lambda v: self.rc_set("disableWhileTyping", "yes" if v else "no")), "input-keyboard")
        self.h2("Mouse")
        self.row("Natural scrolling for a mouse", None,
                 self.switch(False, lambda v: self.rc_set("naturalScroll", "yes" if v else "no", "default")), "Spaces")
        self.h2("Gestures and shortcuts")
        for k, v in [("Search key + ← / →", "Snap the window to the left or right half"),
                     ("Search key + Ctrl + ← / →", "Snap to the left or right corner"),
                     ("Search key + ↑", "Fill the screen"), ("Overview key (or Search + W)", "See all open windows"),
                     ("Drag a window to the top edge", "Fill the screen"), ("Drag a window to a side edge", "Half of the screen")]:
            self.row(k, v)

    # ------------------------------------------------------------------ Date & time
    def p_datetime(self):
        self.clear("Date & time")
        info = sh("timedatectl", "show")
        tz = re.search(r"Timezone=(.*)", info)
        tz = tz.group(1) if tz else "UTC"
        ntp = "NTP=yes" in info
        now = Gtk.Label(label=time.strftime("%A, %B %-d, %Y   %H:%M"), xalign=0)
        now.get_style_context().add_class("st-h2")
        self.body.pack_start(now, False, False, 0)
        self.row("Set the time automatically", "Uses the internet", self.switch(ntp, lambda v: self.admin("ntp", "true" if v else "false")), "Clock")
        hc = Gtk.ComboBoxText()
        hc.append("auto", f"Automatic ({C.holiday_country()})")
        for code, name in C.holiday_countries():
            hc.append(code, name if name == code else f"{name}")
        hc.set_active_id(C.settings().get("holiday_country", "auto"))
        hc.connect("changed", lambda c: C.save(holiday_country=c.get_active_id()))
        self.row("Public holidays", "Shown in Calendar and Today. Automatic uses the country this laptop is in.", hc, "Calendar")
        zones = [z for z in sh("timedatectl", "list-timezones").split() if "/" in z] or [tz]
        cb = Gtk.ComboBoxText.new_with_entry()
        for z in zones:
            cb.append_text(z.replace("_", " "))
        if tz.replace("_", " ") in [z.replace("_", " ") for z in zones]:
            cb.set_active([z.replace("_", " ") for z in zones].index(tz.replace("_", " ")))
        comp = Gtk.EntryCompletion()
        store = Gtk.ListStore(str)
        for z in zones:
            store.append([z.replace("_", " ")])
        comp.set_model(store)
        comp.set_text_column(0)
        comp.set_match_func(lambda c, key, it: key.lower() in store[it][0].lower())
        cb.get_child().set_completion(comp)

        def chosen(w):
            z = w.get_active_text().replace(" ", "_")
            if z in zones and z != tz:
                self.admin("tz", z)
                C.save(time_zone=z)
        cb.connect("changed", chosen)
        cb.set_size_request(260, -1)
        self.row("Time zone", "Type a city, for example Toronto", cb, "Location")
        self.row("24-hour time", "Show 17:30 instead of 5:30 PM",
                 self.switch(bool(C.settings().get("clock24")), lambda v: (C.save(clock24=v), subprocess.Popen(["velthon-session", "apply-theme"]))), "Clock")

    def admin(self, *args, stdin=None, done=None):
        def work():
            try:
                p = subprocess.run(["pkexec", ADMIN, *args], input=stdin, capture_output=True, text=True, timeout=3600)
                out = (p.returncode, p.stdout + p.stderr)
            except Exception as e:
                out = (1, str(e))
            if done:
                GLib.idle_add(done, *out)
        threading.Thread(target=work, daemon=True).start()

    # ------------------------------------------------------------------ Users
    def p_users(self):
        self.clear("Users & password")
        import pwd
        me = pwd.getpwuid(os.getuid())
        face = os.path.expanduser("~/.face")
        pic = face if os.path.exists(face) else f"{C.SHARE}/brand/velthon-user.png"
        from gi.repository import GdkPixbuf
        try:
            img = Gtk.Image.new_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_size(pic, 72, 72))
        except Exception:
            img = Gtk.Image()
        top = Gtk.Box(spacing=16)
        top.pack_start(img, False, False, 0)
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        n = Gtk.Label(label=(me.pw_gecos.split(",")[0] or me.pw_name), xalign=0)
        n.get_style_context().add_class("st-h1")
        v.pack_start(n, False, False, 0)
        s = Gtk.Label(label=f"{me.pw_name} · Administrator", xalign=0)
        s.get_style_context().add_class("st-sub")
        v.pack_start(s, False, False, 0)
        top.pack_start(v, False, False, 0)
        self.body.pack_start(top, False, False, 0)
        self.row("Picture", "Shown on the sign-in screen", self.button("Choose…", self.choose_face, False), "Gallery")
        self.row("Password", "Change the password you use to sign in", self.button("Change…", self.change_password, False), "Vault")
        self.h2("Other people")
        people = [p for p in pwd.getpwall() if 1000 <= p.pw_uid < 60000 and p.pw_name != me.pw_name]
        if not people:
            self.row("Only you use this laptop", None)
        from velthon import family
        fam = family.load()
        for p in people:
            r = fam.get(p.pw_name)
            sub = p.pw_name + (f"  ·  Child account: bedtime {r['bedtime']}–{r['wake']}, {len(r.get('hidden', []))} apps hidden"
                               if r and r.get("bedtime") else "  ·  Child account" if r else "")
            self.row(p.pw_gecos.split(",")[0] or p.pw_name, sub,
                     self.button("Child account…", lambda u=p.pw_name: self.child_account(u), False), "Contacts")
        self.row("Add a person", "They get their own desktop, files and settings", self.button("Add…", self.add_person), "Add")

    def child_account(self, user):
        """Bedtime and hidden apps for a child (only an administrator can change them; the child can't)."""
        from velthon import family
        r = family.load().get(user) or {}
        d = Gtk.Dialog(title=f"Child account: {user}", transient_for=self, modal=True)
        d.set_default_size(460, 520)
        d.add_button("Cancel", Gtk.ResponseType.CANCEL)
        if r:
            d.add_button("Turn off", 2)
        d.add_button("Save", Gtk.ResponseType.OK).get_style_context().add_class("suggested-action")
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, margin=16)
        intro = Gtk.Label(label="The laptop locks at bedtime until wake-up (with a notice 5 minutes before), and the apps "
                                "you tick are hidden and close if opened.", xalign=0, wrap=True)
        v.pack_start(intro, False, False, 0)
        times = [f"{h:02d}:{m:02d}" for h in range(24) for m in (0, 30)]
        row = Gtk.Box(spacing=8)
        bed, wake = Gtk.ComboBoxText(), Gtk.ComboBoxText()
        bed.append("", "No bedtime")
        for t in times:
            bed.append(t, t)
            wake.append(t, t)
        bed.set_active_id(r.get("bedtime", "21:00") if r else "21:00")
        wake.set_active_id(r.get("wake", "07:00"))
        for w in (Gtk.Label(label="Bedtime"), bed, Gtk.Label(label="until"), wake):
            row.pack_start(w, False, False, 0)
        v.pack_start(row, False, False, 0)
        v.pack_start(Gtk.Label(label="Hide these apps:", xalign=0), False, False, 4)
        sc = Gtk.ScrolledWindow()
        sc.set_vexpand(True)
        lst = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        hidden = set(r.get("hidden", []))
        checks = []
        for a in C.all_apps(include_hidden=True):
            aid = C.app_id(a)
            if aid.startswith("velthon-settings"):
                continue
            cb = Gtk.CheckButton(label=a.get_display_name())
            cb.set_active(aid in hidden)
            checks.append((cb, aid))
            lst.pack_start(cb, False, False, 0)
        sc.add(lst)
        v.pack_start(sc, True, True, 0)
        d.get_content_area().add(v)
        d.show_all()
        res = d.run()
        rule = None
        if res == 2:
            rule = "off"
        elif res == Gtk.ResponseType.OK:
            rule = json.dumps({"bedtime": bed.get_active_id() or "", "wake": wake.get_active_id() or "07:00",
                               "hidden": [aid for cb, aid in checks if cb.get_active()]})
        d.destroy()
        if rule is None:
            return
        out = subprocess.run(["pkexec", "/usr/lib/velthon/velthon-admin", "family-set", user, rule], capture_output=True, text=True)
        self.toast(("Child account saved." if rule != "off" else "Child account turned off.") if out.returncode == 0
                   else ("An administrator can't be a child account." if "administrator" in out.stdout
                         else C.friendly_error(out.stdout + out.stderr, "child account")))
        self.p_users()
        self.body.show_all()

    def choose_face(self):
        d = Gtk.FileChooserDialog(title="Choose a picture", transient_for=self, action=Gtk.FileChooserAction.OPEN)
        d.add_buttons("Cancel", Gtk.ResponseType.CANCEL, "Choose", Gtk.ResponseType.OK)
        f = Gtk.FileFilter()
        f.set_name("Pictures")
        for m in ("image/png", "image/jpeg", "image/webp"):
            f.add_mime_type(m)
        d.add_filter(f)
        if d.run() == Gtk.ResponseType.OK:
            from gi.repository import GdkPixbuf
            try:
                pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(d.get_filename(), 256, 256, True)
                pb.savev(os.path.expanduser("~/.face"), "png", [], [])
            except Exception:
                pass
        d.destroy()
        self.p_users()
        self.body.show_all()

    def form(self, title, fields, ok_label):
        d = Gtk.Dialog(title=title, transient_for=self, modal=True)
        d.add_buttons("Cancel", Gtk.ResponseType.CANCEL, ok_label, Gtk.ResponseType.OK)
        box = d.get_content_area()
        box.set_spacing(8)
        box.set_border_width(16)
        entries = []
        for label, secret in fields:
            l = Gtk.Label(label=label, xalign=0)
            box.pack_start(l, False, False, 0)
            e = Gtk.Entry(visibility=not secret)
            e.set_activates_default(True)
            box.pack_start(e, False, False, 0)
            entries.append(e)
        d.set_default_response(Gtk.ResponseType.OK)
        d.show_all()
        ok = d.run() == Gtk.ResponseType.OK
        vals = [e.get_text() for e in entries]
        d.destroy()
        return vals if ok else None

    def toast(self, text):
        subprocess.Popen(["notify-send", "-a", "Settings", "VELTHON", text])

    def change_password(self):
        v = self.form("Change password", [("Current password", True), ("New password", True), ("New password again", True)], "Change")
        if not v:
            return
        cur, new, again = v
        if new != again or len(new) < 4:
            self.toast("The new passwords don't match, or are shorter than 4 characters.")
            return
        ok = self.run_passwd(cur, new)
        self.toast("Password changed." if ok else "That didn't work. Check the current password and try a longer new one.")

    @staticmethod
    def run_passwd(cur, new):
        pid, fd = pty.fork()
        if pid == 0:
            os.execvp("passwd", ["passwd"])
        out = b""
        answers = [cur, new, new]
        deadline = time.time() + 20
        try:
            while time.time() < deadline:
                try:
                    chunk = os.read(fd, 1024)
                except OSError:
                    break
                if not chunk:
                    break
                out += chunk
                if out.rstrip().endswith(b":") and answers:
                    os.write(fd, (answers.pop(0) + "\n").encode())
                    out = b""
        finally:
            _p, status = os.waitpid(pid, 0)
        return os.WEXITSTATUS(status) == 0

    def add_person(self):
        v = self.form("Add a person", [("Full name", False), ("User name (lowercase, no spaces)", False), ("Password", True)], "Add")
        if not v:
            return
        full, user, pw = v
        user = user.strip().lower()
        if not re.match(r"^[a-z][a-z0-9_-]{0,30}$", user) or len(pw) < 4:
            self.toast("Use a lowercase user name without spaces, and a password of 4+ characters.")
            return

        def done(code, out):
            self.toast(f"{full or user} can now sign in." if code == 0 else "Couldn't add that person. " + C.friendly_error(out, "add person"))
            self.p_users()
            self.body.show_all()
        self.admin("adduser", user, full, stdin=pw + "\n", done=done)

    # ------------------------------------------------------------------ Accounts (mail, calendar, contacts, work)
    def p_accounts(self):
        self.clear("Accounts")
        have = shutil.which("evolution")
        cfg = os.path.expanduser("~/.config/evolution/sources")
        added = []
        if os.path.isdir(cfg):
            for f in os.listdir(cfg):
                try:
                    t = open(os.path.join(cfg, f)).read()
                except Exception:
                    continue
                if "[Mail Account]" in t:
                    m = re.search(r"^DisplayName=(.*)$", t, re.M)
                    kind = "Microsoft Exchange" if "ews" in t.lower() else "Google" if "gmail" in t.lower() else "Email"
                    added.append((m.group(1) if m else f, kind))
        try:            # accounts signed in with Google or Microsoft (their own sign-in page)
            goa = open(os.path.expanduser("~/.config/goa-1.0/accounts.conf")).read()
            for blk in goa.split("[Account ")[1:]:
                prov = re.search(r"^Provider=(.*)$", blk, re.M)
                ident = re.search(r"^Identity=(.*)$", blk, re.M) or re.search(r"^PresentationIdentity=(.*)$", blk, re.M)
                kind = {"google": "Google", "ms365": "Microsoft 365", "exchange": "Microsoft Exchange"}.get(
                    prov.group(1) if prov else "", "Online account")
                added.append((ident.group(1) if ident else kind, kind))
        except OSError:
            pass
        self.h2("Your accounts")
        if not added:
            self.row("No accounts yet", "Add one to get your mail, calendar and contacts on this laptop", None, "Mail")
        for name, kind in added:
            self.row(name, kind, self.button("Open", lambda: C.run("evolution"), False), "Mail")
        self.h2("Add an account")
        if not have:
            self.row("Add Mail & Calendar first", "Works with Microsoft 365 / Exchange, Google and any email. About 150 MB.",
                     self.button("Get Mail & Calendar", lambda: C.run("velthon-store", "mail")), "Mail")
            return
        for kind, title, sub, icon in [
                ("ms", "Microsoft 365 · Exchange · Outlook", "Work or school mail, calendar and contacts (Exchange server or Office 365)", "Mail"),
                ("google", "Google", "Gmail, Google Calendar and Contacts", "Mail"),
                ("other", "Other email", "Any provider that supports IMAP and SMTP (iCloud, Yahoo, your company…)", "Mail")]:
            self.row(title, sub, self.button("Add…", lambda k=kind: self.add_account(k)), icon)
        self.row("How it works", "Google and Microsoft open their own sign-in page: sign in there and your mail, calendar and "
                 "contacts appear in Mail & Calendar by themselves. Other email: type your address and the right settings are found.")
        self.h2("Work profile")
        self.row("Keep work and personal apart", "A work profile is a separate sign-in on this laptop with its own desktop, files, "
                 "browser and accounts. Switch by signing out.", self.button("Create…", self.add_work_profile, False), "Contacts")

    def add_account(self, kind="other"):
        if kind in ("google", "ms"):
            # Google and Microsoft: their own sign-in page (online accounts), then Mail & Calendar shows the account
            if shutil.which("gnome-online-accounts-gtk"):
                C.run("gnome-online-accounts-gtk")
                self.toast("Choose " + ("Google" if kind == "google" else "Microsoft 365 (or Microsoft Exchange)")
                           + ", then sign in on its page.")
                return
            self.toast("Getting the sign-in pages ready…")

            def done(code, _out):
                if code == 0 and shutil.which("gnome-online-accounts-gtk"):
                    self.add_account(kind)
                else:     # no network or not available: the Mail & Calendar assistant, with the steps
                    C.run("evolution", "--component=mail")
                    self.toast("Click “create a collection account”, type your address, press Look Up, then sign in.")
            self.admin("install", "accounts", done=done)
            return
        # other email: the assistant opens on first run; afterwards open it straight away
        C.run("evolution", "--component=mail")
        if os.path.isdir(os.path.expanduser("~/.config/evolution/sources")):
            GLib.timeout_add(2500, lambda: subprocess.Popen(["wtype", "-M", "ctrl", "-M", "shift", "-k", "a", "-m", "shift", "-m", "ctrl"]) and False)

    def add_work_profile(self):
        v = self.form("Create a work profile", [("Name shown at sign-in (for example: Work)", False), ("Password for the work profile", True)], "Create")
        if not v:
            return
        name, pw = v
        name = name.strip() or "Work"
        user = re.sub(r"[^a-z0-9]", "", name.lower())[:20] or "work"
        if not user[0].isalpha():
            user = "w" + user
        if len(pw) < 4:
            self.toast("Use a password of 4 or more characters.")
            return

        def done(code, out):
            self.toast(f"Work profile “{name}” is ready. Sign out and choose it to set up your work accounts." if code == 0
                       else "Couldn't create the work profile. " + C.friendly_error(out, "work profile"))
        self.admin("adduser", user, name, stdin=pw + "\n", done=done)

    # ------------------------------------------------------------------ Modes and Dock styles
    def style_card(self, key, name, about, on, fn):
        """A small drawn preview of a Dock style (or mode), with its name; the chosen one has the gold ring."""
        b = Gtk.Button()
        b.get_style_context().add_class("v-flat")
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        v.get_style_context().add_class("st-swatch")
        if on:
            v.get_style_context().add_class("on")
        da = Gtk.DrawingArea()
        da.set_size_request(168, 96)
        da.connect("draw", self.draw_style_preview, key)
        v.pack_start(da, False, False, 0)
        l = Gtk.Label(label=name, xalign=0)
        l.get_style_context().add_class("st-txt")
        v.pack_start(l, False, False, 0)
        a = Gtk.Label(label=about, xalign=0)
        a.set_line_wrap(True)
        a.set_max_width_chars(26)
        a.get_style_context().add_class("st-sub")
        v.pack_start(a, False, False, 0)
        b.add(v)
        b.connect("clicked", lambda *_: fn())
        return b

    def draw_style_preview(self, w, cr, key):
        import math
        from gi.repository import Gdk
        # a mode is drawn in its own theme's colours and wallpaper, a Dock style in the current theme
        mode = C.MODES.get(key)
        t = C.THEMES.get(mode["theme"], C.theme()) if mode else C.theme()
        a = w.get_allocation()
        W, H = a.width, a.height
        rg = Gdk.RGBA()
        if not hasattr(self, "_prev_walls"):
            self._prev_walls = {}

        def col(c, alpha=None):
            rg.parse(c)
            cr.set_source_rgba(rg.red, rg.green, rg.blue, rg.alpha if alpha is None else alpha)

        def rr(x, y, w_, h_, r):
            cr.new_sub_path()
            cr.arc(x + w_ - r, y + r, r, -math.pi / 2, 0)
            cr.arc(x + w_ - r, y + h_ - r, r, 0, math.pi / 2)
            cr.arc(x + r, y + h_ - r, r, math.pi / 2, math.pi)
            cr.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
            cr.close_path()
        rr(0, 0, W, H, 10)
        cr.clip()
        wall = t.get("wallpaper", "dusk")
        if wall not in self._prev_walls:
            from gi.repository import GdkPixbuf
            try:
                self._prev_walls[wall] = GdkPixbuf.Pixbuf.new_from_file_at_scale(C.wallpaper_file(wall), W, H, False)
            except Exception:
                self._prev_walls[wall] = None
        pb = self._prev_walls.get(wall)
        if pb is not None:
            Gdk.cairo_set_source_pixbuf(cr, pb, 0, 0)
            cr.paint()
        else:
            col(t["bg"])
            cr.paint()
        col("#000000", 0.18)                     # a window with a soft shadow, then its title bar
        rr(W * 0.2 + 2, 18, W * 0.6, H * 0.44, 4)
        cr.fill()
        col(t["surface"], 0.98)
        rr(W * 0.2, 16, W * 0.6, H * 0.44, 4)
        cr.fill()
        col(t["text"], 0.10)
        cr.rectangle(W * 0.2, 16, W * 0.6, 7)
        cr.fill()
        col(t["accent"])
        cr.rectangle(W * 0.2 + 8, 30, W * 0.22, 4)
        cr.fill()
        col(t["text"], 0.25)
        for i in range(3):
            cr.rectangle(W * 0.2 + 8, 40 + i * 7, W * (0.42 - i * 0.08), 3)
        cr.fill()
        top = key in ("dock", "side", "everyday", "web")
        if top:
            col(t["glass"], 0.9)
            cr.rectangle(0, 0, W, 8)
            cr.fill()
        acc = t["accent"]
        if key in ("dock", "everyday", "web"):
            col(t["glass"], 0.95)
            rr(W * 0.22, H - 22, W * 0.56, 16, 6)
            cr.fill()
            for i in range(7):
                col(acc if i == 3 else t["muted"], 1 if i == 3 else 0.8)
                cr.arc(W * 0.27 + i * W * 0.077, H - 14, 4.2 if i == 3 else 3.4, 0, 6.3)
                cr.fill()
        elif key in ("taskbar", "work"):
            col(t["surface"])
            cr.rectangle(0, H - 16, W, 16)
            cr.fill()
            col(acc)
            rr(5, H - 13, 10, 10, 2)
            cr.fill()
            col(t["muted"], 0.5)
            rr(19, H - 12, 30, 8, 4)
            cr.fill()
            for i in range(5):
                col(t["muted"], 0.85)
                rr(W * 0.38 + i * 12, H - 12, 8, 8, 2)
                cr.fill()
            col(t["text"], 0.8)
            cr.rectangle(W - 26, H - 11, 20, 3)
            cr.rectangle(W - 26, H - 6, 14, 2)
            cr.fill()
        elif key in ("shelf", "student"):
            col(t["glass"], 0.6)
            cr.rectangle(0, H - 18, W, 18)
            cr.fill()
            col(acc)
            cr.arc(10, H - 9, 5, 0, 6.3)
            cr.fill()
            for i in range(5):
                col(t["muted"], 0.85)
                cr.arc(W * 0.36 + i * 11, H - 9, 3.6, 0, 6.3)
                cr.fill()
            col(t["glass"], 0.95)
            rr(W - 42, H - 15, 36, 12, 6)
            cr.fill()
        elif key == "side":
            col(t["glass"], 0.95)
            rr(4, 14, 14, H - 22, 5)
            cr.fill()
            col(acc)
            cr.arc(11, 22, 4, 0, 6.3)
            cr.fill()
            for i in range(5):
                col(t["muted"], 0.85)
                cr.arc(11, 34 + i * 10, 3, 0, 6.3)
                cr.fill()
        return False

    def p_modes(self):
        self.clear("Modes")
        cur = C.settings().get("mode", "everyday")
        intro = Gtk.Label(label="One choice sets up the whole laptop for what you do: the theme with its icons and wallpaper, "
                                "the Dock or taskbar, the window buttons, the apps you see first and suggested apps. "
                                "You can still change any part afterwards.", xalign=0)
        intro.set_line_wrap(True)
        intro.set_max_width_chars(70)
        intro.get_style_context().add_class("st-sub")
        self.body.pack_start(intro, False, False, 0)
        flow = Gtk.FlowBox(max_children_per_line=4, min_children_per_line=2, selection_mode=Gtk.SelectionMode.NONE,
                           column_spacing=12, row_spacing=12, homogeneous=True)
        for key, m in C.MODES.items():
            flow.add(self.style_card(key, m["name"], m["about"], key == cur, lambda k=key: self.set_mode(k)))
        self.body.pack_start(flow, False, False, 0)
        m = C.MODES.get(cur, C.MODES["everyday"])
        if m.get("suggest"):
            self.h2(f"Suggested for {m['name']}")
            names = {"office": "Office", "office-lite": "Office Lite", "mail": "Mail & Calendar", "remote": "Remote desktop",
                     "vlc": "VLC", "chromium": "Chromium"}
            for k in m["suggest"]:
                self.row(names.get(k, k), "From the App Center", self.button("Get", lambda k=k: C.run("velthon-store", k), False), "Store")

    def set_mode(self, key):
        C.apply_mode(key)
        import shutil
        shutil.rmtree(os.path.join(C.CACHE, "icons"), ignore_errors=True)
        subprocess.Popen(["velthon-session", "apply-theme"])
        self.toast(f"{C.MODES[key]['name']} mode is on.")
        GLib.timeout_add(1800, lambda: (self.show_panel("modes"), False)[1])

    # ------------------------------------------------------------------ App Center and Windows apps
    def p_apps(self):
        self.clear("App Center")
        self.row("Add apps with one click", "Office, Mail & Calendar, Windows apps, VLC, photo and video editors and more. "
                 "VELTHON stays light: big apps are only added when you want them.", self.button("Open App Center", lambda: C.run("velthon-store")), "Store")
        self.h2("Ways to install apps")
        self.row("Laptop apps", "From the App Center", None, "Store")
        self.row("Windows apps (.exe, .msi)", "Double-click the file after adding Windows apps", self.button("Set up…", lambda: self.show_panel("windows"), False), "Spaces")
        self.row("Android apps (.apk)", "Double-click the file after turning on Android apps", self.button("Set up…", lambda: self.show_panel("android"), False), "Android")

    def p_windows(self):
        self.clear("Windows apps")
        have = shutil.which("wine")
        if have:
            self.row("Windows apps are on", "Double-click any .exe or .msi file to install or run it. Each program gets its own "
                     "Windows space, so one program can't break another. Installed programs appear in All Apps.", None, "Spaces")
            spaces = os.path.expanduser("~/.local/share/velthon/windows")
            names = sorted(d for d in os.listdir(spaces) if os.path.isdir(os.path.join(spaces, d))) if os.path.isdir(spaces) else []
            old = os.path.expanduser("~/.wine")
            if os.path.isdir(old):
                names.append("(older programs)")
            if names:
                self.h2("Windows spaces")
            for n in names:
                pre = old if n == "(older programs)" else os.path.join(spaces, n)
                env = dict(os.environ, WINEPREFIX=pre)
                box = Gtk.Box(spacing=6)
                for lbl, cmd in (("C: drive", ["xdg-open", os.path.join(pre, "drive_c")]), ("Settings", ["winecfg"]), ("Uninstall", ["wine", "uninstaller"])):
                    b = Gtk.Button(label=lbl)
                    b.get_style_context().add_class("st-btn2")
                    b.connect("clicked", lambda _b, c=cmd, e=env: subprocess.Popen(c, env=e))
                    box.pack_start(b, False, False, 0)
                self.row(n, None, box, "Spaces")
        else:
            self.row("Run Windows programs on VELTHON", "Adds Wine, which runs many Windows programs and installers. About 700 MB.",
                     self.button("Add Windows apps", lambda: C.run("velthon-store", "windows")), "Spaces")
        self.windows_mode_rows()
        self.h2("Good to know")
        self.row("Installing from the App Center", "Search any Windows program: VELTHON installs it quietly, adds what it "
                 "needs first (Visual C++, .NET, Windows fonts) and puts it in All Apps.")
        self.row("Works well", "Most everyday Windows programs, utilities, many installers and simple games.")
        self.row("May not work", "Programs that need special drivers or anti-cheat, and apps sold only in the Microsoft "
                 "Store. Windows mode runs those, on laptops that can carry it.")
        hw = self.hw() or {}
        mem = hw.get("memory_gb")
        if mem:
            self.row("On this laptop", f"Windows programs share this laptop's {mem} GB of memory"
                     + (" — close other apps for heavier ones." if mem < 8 else "."))

    def windows_mode_rows(self):
        """Windows mode: offered only when this PC can carry real Windows; otherwise says plainly why not."""
        import json as _j
        hw = self.hw() or {}
        self.h2("Windows mode")
        mem = float(hw.get("memory_gb") or 0)
        virt = bool((hw.get("cpu") or {}).get("virtualization"))
        try:
            st = os.statvfs("/var/lib")
            free = st.f_bavail * st.f_frsize / 1e9
        except OSError:
            free = 0
        why = []
        if hw.get("vm"):
            why.append("VELTHON itself is running in a virtual machine")
        if not virt:
            why.append("the processor's virtualisation is off or missing (it can often be turned on in the BIOS/UEFI settings)")
        if mem < 7.5:
            why.append(f"it needs 8 GB of memory and this laptop has {mem:g} GB")
        if free < 75:
            why.append(f"it needs about 75 GB of free space and {free:.0f} GB is free")
        if hw.get("live"):
            why = ["install VELTHON on the laptop first"]
        ready = os.path.exists(os.path.expanduser("~/.config/velthon/windows-vm.pw"))
        if ready:
            box = Gtk.Box(spacing=6)
            for lbl, args in (("Open Windows", []), ("Microsoft Store", ["store"])):
                b = Gtk.Button(label=lbl)
                b.get_style_context().add_class("st-btn2")
                b.connect("clicked", lambda _b, a=args: subprocess.Popen(["velthon-windows"] + a))
                box.pack_start(b, False, False, 0)
            self.row("Windows mode is on", "Real Windows runs in the background. The Microsoft Store and any Windows app work "
                     "there, signed in with your Microsoft account, and open as windows next to your other apps.", box, "Spaces")
            self.row("Remove Windows mode", "Frees its disk space (about 64 GB).",
                     self.button("Remove", lambda: (subprocess.Popen(["pkexec", "/usr/lib/velthon/velthon-admin", "windows-mode", "remove"]),
                                                    os.remove(os.path.expanduser("~/.config/velthon/windows-vm.pw")),
                                                    self.show_panel("windows")), False), "Trash")
        elif not why:
            self.row("This laptop can run Windows mode", f"{mem:g} GB memory, virtualisation on, {free:.0f} GB free. Real Windows "
                     "runs in the background so every Windows app and the Microsoft Store work. Setting up downloads Windows "
                     "from Microsoft (about 6 GB) and takes 20 to 40 minutes. Activate it with your own Windows licence.",
                     self.button("Set up", self.windows_mode_setup), "Spaces")
        else:
            self.row("Windows mode isn't available on this laptop", "It runs real Windows in the background, but "
                     + "; ".join(why) + ". Windows apps (above) still run most programs.", None, "Spaces")

    def windows_mode_setup(self):
        self.toast("Setting up Windows mode. You'll be asked for your password once.")

        def work():
            p = subprocess.run(["pkexec", "/usr/lib/velthon/velthon-admin", "windows-mode", "install"], capture_output=True, text=True)
            GLib.idle_add(done, p.returncode == 0, (p.stdout + p.stderr)[-300:])

        def done(ok, out):
            if ok:
                d = os.path.expanduser("~/.local/share/applications")
                os.makedirs(d, exist_ok=True)
                for fid, name, arg, icon in (("velthon-windows", "Windows", "", "Spaces"),
                                             ("velthon-windows-store", "Microsoft Store (Windows mode)", " store", "Store")):
                    open(os.path.join(d, fid + ".desktop"), "w").write(
                        f"[Desktop Entry]\nType=Application\nName={name}\nExec=velthon-windows{arg}\nIcon=velthon-store\n"
                        "Categories=System;\n")
                subprocess.Popen(["velthon-windows", "setup"])
                self.toast("Windows is being set up. You can watch it; it takes 20 to 40 minutes.")
            else:
                self.toast("Windows mode couldn't be set up: " + C.friendly_error(out, "windows mode"))
            self.show_panel("windows")
            return False
        threading.Thread(target=work, daemon=True).start()

    # ------------------------------------------------------------------ This PC (hardware detection and drivers)
    def hw(self):
        try:
            import json
            return json.load(open("/var/lib/velthon/hardware.json"))
        except Exception:
            try:
                import json
                return json.loads(sh("/usr/lib/velthon/velthon-hwdetect", "--json", timeout=20))
            except Exception:
                return None

    def hw_check_rows(self, hw):
        """Check this laptop: each part with a plain answer, and a test you can run for sound and the microphone."""
        self.h2("Check this laptop")
        ok, no = "\u2713 ", "\u2717 "
        a = hw["audio"]
        self.row(("" if a.get("works") else no) + "Speakers and headphones",
                 ("Working" + (f" ({a['platform']} Chromebook setup)" if a.get("platform") else "")) if a.get("works") else
                 "Not working yet." + (" Restart once: VELTHON set up this laptop's sound chip." if hw.get("restart_for") == "sound" else
                                       " Save the report below and send it to VELTHON."),
                 self.button("Play a test sound", lambda: subprocess.Popen(
                     ["sh", "-c", "pw-play /usr/share/sounds/freedesktop/stereo/complete.oga || speaker-test -t sine -l 1"]), False),
                 "Speaker")
        if a.get("speakers_off"):
            self.row("Speakers kept off", "This model's speaker chip has no volume limit on Linux, so VELTHON keeps the speakers "
                     "off to protect them. Headphones, Bluetooth and HDMI sound work.", None, "dialog-warning")
        self.mic_row = self.row(("" if a.get("mic") else no) + "Microphone", "Found. Press Test and say something."
                                if a.get("mic") else "No microphone found.", self.button("Test", self.mic_test, False) if a.get("mic") else None, "Mute")
        x = hw.get("extras", {})
        cams = x.get("camera") or []
        self.row(("" if cams else no) + "Camera", ", ".join(cams) if cams else "No camera found", None, "Camera")
        inp = hw.get("input", {})
        self.row("Touchpad and touchscreen", f"Touchpad {'yes' if inp.get('touchpad') else 'no'}  ·  touchscreen "
                 f"{'yes' if inp.get('touchscreen') else 'no'}", None, "input-mouse")
        self.row("Screen and keyboard lights", f"Brightness control {'yes' if x.get('screen_brightness') else 'no'}  ·  "
                 f"keyboard light {'yes' if x.get('keyboard_light') else 'no'}", None, "Display")
        extra = [n for k, n in (("rotation_sensor", "screen rotation"), ("light_sensor", "light sensor"),
                                ("fingerprint", "fingerprint reader"), ("card_reader", "SD card reader")) if x.get(k)]
        if extra:
            self.row("Also found", ", ".join(extra), None, "Settings")
        tier = hw["tier"]
        what = {"light": "lighter effects, fewer animation frames, more compressed memory and balanced power — to stay quick",
                "standard": "full look with moderate animations and compressed memory",
                "full": "every effect at full smoothness"}[tier]
        disk = "hard disk tuned to stay responsive while copying" if any(d.get("kind") == "HDD" for d in hw["disks"]) else "SSD"
        self.row(f"Performance: {tier} mode", f"Chosen from this PC's {hw['memory_gb']} GB and processor: {what}; {disk}.", None, "cpu")

    def mic_test(self):
        """Record three seconds and say whether the microphone heard anything."""
        self.toast("Listening for 3 seconds… say something.")

        def work():
            import array, os as _o, tempfile
            f = tempfile.mktemp(suffix=".wav")
            subprocess.run(["timeout", "4", "pw-record", "--rate", "16000", "--channels", "1", "--format", "s16", f],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            peak = 0
            try:
                data = open(f, "rb").read()[44:]
                samples = array.array("h", data[: len(data) // 2 * 2])
                peak = max((abs(v) for v in samples), default=0)
                _o.remove(f)
            except Exception:
                pass
            GLib.idle_add(done, peak)

        def done(peak):
            pct = round(100 * peak / 32767)
            self.toast("\u2713 The microphone hears you." if pct >= 3 else
                       "\u2717 The microphone heard nothing. Check Sound › Input, or that it isn't muted.")
            return False
        threading.Thread(target=work, daemon=True).start()

    def p_thispc(self):
        self.clear("This PC")
        hw = self.hw()
        if not hw:
            self.row("Couldn't read this PC's hardware", "Restart and try again.", None, "cpu")
            return
        fw = hw["firmware"]
        sb = {True: "Secure Boot on", False: "Secure Boot off", None: "no Secure Boot"}[fw["secure_boot"]]
        kind = {"laptop": "Laptop", "desktop": "Desktop"}.get(hw["form"], "Computer")
        self.row(hw["model"], f"{kind}  ·  {fw['type']} start-up, {sb}" + (f"  ·  virtual machine ({hw['vm']})" if hw["vm"] else ""), None, "computer")
        c = hw["cpu"]
        self.row("Processor", f"{c['model']}  ·  {c['threads']} threads", None, "cpu")
        self.row("Memory", f"{hw['memory_gb']} GB  ·  VELTHON runs in its {hw['tier']} mode on this PC", None, "media-flash")
        for d in hw["disks"]:
            self.row("Drive", f"{d['gb']} GB {d['kind']}  {d['model']}".strip(), None, "drive-harddisk")
        b = hw["battery"]
        if b.get("present"):
            self.row("Battery", f"{b['percent']}%, {b['status'].lower()}" + (f"  ·  health {b['health']}%" if b.get("health") else ""), None, "battery")

        self.h2("Drivers")
        live = hw.get("live")
        for g in hw["graphics"]:
            w = None
            if g.get("offer") == "nvidia":
                w = self.button("Install NVIDIA driver", self.install_nvidia) if not live else None
            sub = g["status"] + ("  ·  install VELTHON first to add NVIDIA's driver" if g.get("offer") == "nvidia" and live else "")
            self.row(f"Graphics: {g['vendor']} {g['name']}", sub, w, "video-display")
        n = hw["network"]
        self.row("Wi-Fi", ", ".join(n["wifi"]) or "No Wi-Fi found. A USB Wi-Fi adapter or missing firmware may help.", None, "network-wireless")
        self.row("Bluetooth", "Ready" if n["bluetooth"] else "Not found", None, "bluetooth")
        self.row("Sound", ", ".join(hw["audio"]["cards"]) or "No sound card found. Try Fix sound in Sound.", None, "audio-card")
        miss = hw.get("missing_firmware") or []
        if miss:
            self.row(f"{len(miss)} firmware file{'s' if len(miss) > 1 else ''} missing",
                     "Some parts of this PC asked for firmware VELTHON doesn't have yet: " + ", ".join(miss[:4]) + ("…" if len(miss) > 4 else ""),
                     self.button("Install firmware", self.install_firmware) if not live else None, "dialog-warning")
        else:
            self.row("Firmware", "Everything this PC asked for is installed", None, "emblem-default")
        if hw["profiles"]:
            self.row("Model fixes in use", ", ".join(hw["profiles"]), None, "Settings")

        self.hw_check_rows(hw)
        self.h2("Apps this PC can run")
        la = hw["layers"]
        andro = {"yes": "Yes", "after-install": "After VELTHON is installed", "too-little-memory": "Needs at least 4 GB of memory",
                 "limited": "Yes, but slower: NVIDIA graphics need extra setup for Android"}.get(la["android"], la["android"])
        self.row("Linux apps", "Yes, from the App Center (Debian, Flathub and AppImage)", None, "Store")
        self.row("Windows programs", "Yes, through Wine. Games with anti-cheat and programs that install drivers won't run.", None, "Spaces")
        self.row("Android apps", andro, None, "android")
        self.row("Windows in a virtual machine", "Possible on this PC" if la["windows_vm"] == "yes" else
                 "Needs virtualisation in the processor and 8 GB of memory", None, "Display")

        self.h2("Help us support more PCs")
        self.row("Save hardware report", "Saves a text file with this PC's details in your Home folder, to send to VELTHON support",
                 self.button("Save report", self.save_hw_report, False), "Document")

    def save_hw_report(self):
        path = os.path.expanduser("~/VELTHON-hardware-report.txt")
        txt = sh("/usr/lib/velthon/velthon-hwdetect", "--report", timeout=20)
        if not txt:
            return self.toast("Couldn't make the hardware report.")
        open(path, "w").write(txt)
        self.toast("Saved VELTHON-hardware-report.txt in your Home folder.")

    def install_firmware(self):
        self.toast("Looking for the missing firmware. This needs the internet and can take a few minutes.")
        self.admin("firmware", done=lambda c, o: (self.toast("Firmware installed. Restart the PC to use it." if c == 0 else
                                                             "Couldn't install the firmware. Check the internet connection."), None))

    def install_nvidia(self):
        self.toast("Installing NVIDIA's graphics driver. This needs the internet and can take 10 minutes or more.")

        def done(code, out):
            if code != 0:
                self.toast("Couldn't install the NVIDIA driver. Check the internet connection and try again.")
            elif "SECUREBOOT" in out:
                self.toast("Driver installed. Secure Boot is on, so allow the driver once: in Terminal run "
                           "\u201csudo mokutil --import /var/lib/dkms/mok.pub\u201d, choose a one-time password, restart, "
                           "pick \u201cEnroll MOK\u201d on the blue screen and type that password.")
            else:
                self.toast("NVIDIA driver installed. Restart the PC to use it.")
        self.admin("nvidia", done=done)

    # ------------------------------------------------------------------ Notifications
    def p_notifications(self):
        self.clear("Notifications")
        dnd = sh("swaync-client", "-D").strip() == "true"
        self.row("Do Not Disturb", "Silence notifications. They still collect in the Control Center.",
                 self.switch(dnd, lambda v: sh("swaync-client", "-dn" if v else "-df")), "Quiet")
        self.row("Show the Control Center", "Or click the bell in the menu bar", self.button("Open", lambda: sh("swaync-client", "-op"), False), "Settings")
        self.row("Clear all notifications", None, self.button("Clear", lambda: sh("swaync-client", "-C"), False), "Delete")

    # ------------------------------------------------------------------ Updates
    def p_updates(self):
        self.clear("Software updates")
        self.upd_label = Gtk.Label(label=C.updates_status() or "Check for VELTHON and app updates.", xalign=0)
        pending = C.restart_pending()
        if not pending and C.updates_status().startswith("Updates installed") \
                and C.settings().get("updates_boot") == C.boot_id():
            pending = "update"           # installed in this start: the restart button is offered whatever else says
        self.upd_label.set_line_wrap(True)
        self.upd_label.get_style_context().add_class("st-sub")
        self.row(velthon_version(), None, self.button("Check now", self.check_updates), "Recents")
        self.body.pack_start(self.upd_label, False, False, 0)
        self.upd_btn = self.button("Install updates", self.install_updates)
        self.upd_btn.set_halign(Gtk.Align.START)
        self.upd_btn.set_no_show_all(True)
        self.body.pack_start(self.upd_btn, False, False, 0)
        if pending:
            # an update is installed but this start still runs the old version: one big, obvious button
            self.restart_pending = True
            self.upd_label.set_text(("The update is installed." if pending == "update" else f"VELTHON {pending} is installed.")
                                    + " Restart to finish.")
            self.upd_btn.set_label("Restart now")
            self.upd_btn.set_visible(True)
        self.news = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self.body.pack_start(self.news, False, False, 0)
        self.fill_news()
        self.row("Install an update file", "A VELTHON update you downloaded (a .zip). It is applied on top of this laptop: "
                 "your files, apps and settings stay.", self.button("Choose…", self.update_file, False), "Download")
        self.h2("Good to know")
        if os.path.exists("/etc/apt/sources.list.d/velthon.sources"):
            self.row("VELTHON updates are on", "Fixes to the desktop and VELTHON's apps arrive with Debian's security fixes, through this button.")
        else:
            self.row("Updates come from VELTHON's Debian base", "Security fixes arrive here. This preview gets VELTHON's own fixes with the next image.")
        self.row("Apps you added", "Android apps update in their own store, Flathub apps in the Store.")
        self.row("Keep the laptop plugged in", "Large updates can take a while on this laptop.")

    def fill_news(self):
        """What's new: the notes of the update waiting to be installed, or else of the version on this laptop."""
        box = self.news

        def work():
            from velthon import whatsnew
            ver, notes = whatsnew.available()
            waiting = bool(ver)
            if not ver:
                ver, notes = whatsnew.installed()
            GLib.idle_add(show, ver, notes, waiting)

        def show(ver, notes, waiting):
            try:
                for ch in box.get_children():
                    box.remove(ch)
            except Exception:
                return False          # the page was left meanwhile
            if not ver or not notes:
                return False
            from velthon import whatsnew
            b = whatsnew.build(ver)
            h = Gtk.Label(label=(f"WHAT'S NEW IN BUILD {b}" if waiting else f"IN THIS VERSION (BUILD {b})"), xalign=0)
            h.get_style_context().add_class("st-h2")
            h.set_margin_top(12)
            box.pack_start(h, False, False, 0)

            def line(n, into):
                lab = Gtk.Label(label="•  " + n, xalign=0)
                lab.set_line_wrap(True)
                lab.set_max_width_chars(80)
                lab.get_style_context().add_class("st-sub")
                into.pack_start(lab, False, False, 0)
            for n in notes[:5]:                      # the highlights; the rest on request
                line(n, box)
            if len(notes) > 5:
                more = Gtk.Expander(label=f"Show all {len(notes)} changes")
                inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
                for n in notes[5:]:
                    line(n, inner)
                more.add(inner)
                box.pack_start(more, False, False, 4)
            box.show_all()
            return False
        threading.Thread(target=work, daemon=True).start()

    def set_upd(self, text, show_install=False):
        self.upd_label.set_text(text)
        C.save(updates_status=text, updates_boot=C.boot_id())
        self.upd_btn.set_visible(show_install)

    def check_updates(self):
        self.set_upd("Checking…")

        def done(code, out):
            import re
            m = re.search(r"VELTHON (\d+) OTHER (\d+)", out or "")
            when = time.strftime("%b %-d, %-I:%M %p") if not C.settings().get("clock24") else time.strftime("%b %-d, %H:%M")
            if not m:
                self.set_upd("Couldn't check. Are you connected to the internet?")
                return
            v, o = int(m.group(1)), int(m.group(2))
            from velthon import whatsnew
            ver, _notes = whatsnew.available()
            fixes = f"{o} security and stability fix{'es' if o != 1 else ''} from Debian"
            if v and ver:
                self.set_upd(f"VELTHON build {whatsnew.build(ver)} is ready" + (f", with {fixes}." if o else "."), True)
            elif v or o:
                self.set_upd((f"{fixes} {'are' if o != 1 else 'is'} ready." if o else "Small VELTHON fixes are ready.")
                             + f" You have the newest VELTHON (build {whatsnew.build(whatsnew.running())}).", True)
            else:
                self.set_upd(f"You're up to date: VELTHON build {whatsnew.build(whatsnew.running())}. Checked {when}.")
            self.fill_news()
        self.admin("check", done=done)

    def install_updates(self):
        if getattr(self, "restart_pending", False):          # the same button says "Restart now" once installed
            subprocess.Popen(["velthon-session", "do-power", "reboot"])
            return
        self.set_upd("Installing updates… you can keep working.")

        def done(code, out):
            self.set_upd("Updates installed. Restart to finish." if code == 0 else "Some updates didn't install. Try again later.")
            self.fill_news()
            if code == 0:
                self.restart_offer()
        self.admin("upgrade", done=done)

    def restart_offer(self):
        """After updates install: Restart now, right here and in a notice (or later, when it suits you)."""
        self.restart_pending = True
        try:
            self.upd_btn.set_label("Restart now")
            self.upd_btn.set_visible(True)
        except Exception:
            pass
        subprocess.Popen(["sh", "-c", 'a=$(notify-send -a "VELTHON Update" -i system-reboot -t 0 -A restart="Restart now" -A later="Later" '
                          '"Updates installed" "Restart to finish. Your open work: save it first."); '
                          '[ "$a" = restart ] && velthon-session do-power reboot'], start_new_session=True)

    def tidy_rows(self):
        """Regular clean-up, on a schedule: idle priority, on mains power only, so it never slows the laptop."""
        cur = {"every": "7", "trash": "0"}
        try:
            for line in open("/etc/velthon/tidy.conf"):
                k, _, v = line.strip().partition("=")
                cur[k] = v
        except OSError:
            pass
        every = Gtk.ComboBoxText()
        for k, n in (("1", "Every day"), ("7", "Every week"), ("30", "Every month"), ("0", "Off")):
            every.append(k, n)
        every.set_active_id(cur["every"] if cur["every"] in ("1", "7", "30", "0") else "7")
        trash = Gtk.ComboBoxText()
        for k, n in (("0", "Never"), ("30", "After 30 days"), ("60", "After 60 days")):
            trash.append(k, n)
        trash.set_active_id(cur["trash"] if cur["trash"] in ("0", "30", "60") else "0")

        def keep(*_):
            self.admin("tidy-set", every.get_active_id(), trash.get_active_id(),
                       done=lambda code, _o: self.toast("Clean-up schedule saved." if code == 0 else "It couldn't be saved."))
        every.connect("changed", keep)
        trash.connect("changed", keep)
        self.row("Clean up automatically", "Caches, logs and old temporary files, in the background at the lowest priority and "
                 "only on mains power, so it never slows you down. Also runs early if the disk gets over 90% full.",
                 every, "Trash")
        self.row("Empty old items from Trash", "Only what has been in the Trash that long. Off unless you choose.", trash, "Trash")
        self.row("Memory", "VELTHON compresses memory (zram) and stops a runaway app before the laptop freezes. If memory runs "
                 "low, a notice shows which app uses the most, with a button to close it.", None, "Spaces")

    def free_space(self, *_):
        self.clean_btn.set_sensitive(False)
        self.clean_btn.set_label("Cleaning…")

        def done(code, out):
            m = re.search(r"FREED (-?\d+)", out or "")
            mb = int(m.group(1)) if m else 0
            self.clean_btn.set_label("Done")
            self.toast(f"Freed {mb / 1024:.1f} GB." if mb >= 1024 else f"Freed {max(0, mb)} MB." if code == 0 else "It couldn't finish.")
            GLib.timeout_add_seconds(2, lambda: (self.show_panel("storage"), False)[1])
        self.admin("cleanup", done=done)

    def make_portable(self, *_):
        self.port_btn.set_sensitive(False)
        self.port_btn.set_label("Preparing…")

        def done(code, out):
            last = (out.strip().splitlines() or [""])[-1]
            if code == 0:
                self.port_btn.set_label("Done")
                self.toast("Ready. Restart and choose “VELTHON OS — keep my changes” in the boot menu.")
            else:
                self.port_btn.set_sensitive(True)
                self.port_btn.set_label("Make portable…")
                self.toast("It couldn't be set up: " + last)
        self.admin("portable", done=done)

    def update_file(self, *_):
        d = Gtk.FileChooserDialog(title="Choose the VELTHON update", transient_for=self, action=Gtk.FileChooserAction.OPEN)
        d.add_buttons("Cancel", Gtk.ResponseType.CANCEL, "Install", Gtk.ResponseType.OK)
        f = Gtk.FileFilter()
        f.set_name("VELTHON update (.zip, .deb)")
        for pat in ("*.zip", "*.ZIP", "*.deb"):
            f.add_pattern(pat)
        d.add_filter(f)
        d.set_current_folder(os.path.expanduser("~/Downloads"))
        r = d.run()
        path = d.get_filename()
        d.destroy()
        if r != Gtk.ResponseType.OK or not path:
            return
        self.set_upd("Installing the update… you can keep working.")

        def done(code, out):
            if code == 0:
                v = out.strip().splitlines()[-1].replace("UPDATED", "").strip() if out.strip() else ""
                self.set_upd(f"Update installed{' — VELTHON ' + v if v else ''}. Sign out and in again (or restart) to see it.")
            else:
                self.set_upd("That update didn't install. " + C.friendly_error(out, "update"))
        self.admin("update-file", path, done=done)

    # ------------------------------------------------------------------ VIP, hidden apps, quiet hours (launcher)
    def combo(self, key, options, default, after=None):
        c = Gtk.ComboBoxText()
        for code, name in options:
            c.append(code, name)
        c.set_active_id(str(C.settings().get(key, default)))
        c.connect("changed", lambda w: (C.save(**{key: w.get_active_id()}), after() if after else None))
        return c

    def p_launcher(self):
        self.clear("VIP & quiet hours")
        self.row("Quiet hours", "During these hours the Dock shows only your VIP apps and notifications stay quiet, "
                 "as on the VELTHON launcher.", self.combo("quiet_hours", C.QUIET_HOURS, "off"), "Quiet")
        self.h2("VIP \u2605")
        vip = C.vip_apps()
        if not vip:
            self.row("No VIP apps yet", "Right-click any app in All Apps or the Dock and choose \u201cAdd to VIP \u2605\u201d.", None, "AllApps")
        for a in vip:
            self.row(a.get_display_name(), "VIP \u2605", self.button("Remove", lambda a=a: (C.toggle_vip(a), self.show_panel("launcher")), False), None)
        self.h2("Hidden apps")
        hidden = set(C.settings().get("hidden_apps", []))
        shown = [a for a in C.all_apps(include_hidden=True) if C.app_id(a) in hidden]
        if not shown:
            self.row("No hidden apps", "Right-click an app in All Apps and choose \u201cHide from All Apps\u201d.", None, "Vault")
        for a in shown:
            self.row(a.get_display_name(), "Hidden from All Apps", self.button("Show", lambda a=a: (C.hide_app(a, False), self.show_panel("launcher")), False), None)

    # ------------------------------------------------------------------ AI (any provider you choose)
    def ai_recheck(self, pid):
        """While the AI page is open: the sign-in row turns to Signed in as soon as you have signed in."""
        from velthon import ai
        if getattr(self, "current", "") != "ai":
            self._ai_timer = None
            return False
        if ai.web_signed_in(pid):
            self._ai_timer = None
            self.show_panel("ai")
            return False
        return True

    def ai_signin(self):
        """Sign in for the AI picked above: a secure page opens in the browser; Cancel stops waiting."""
        from velthon import ai
        self.ai_cancel = threading.Event()
        self.ai_waiting = True
        self.show_panel("ai")

        def work():
            try:
                ai.signin(cancel=self.ai_cancel)
                ok, msg = True, f"Signed in. Ask {ai.short_name()} anything from the desktop."
            except Exception as e:
                ok = False
                msg = "" if str(e) == "CANCELLED" else C.friendly_error(str(e), "AI sign-in") \
                    if "urlopen" in str(e).lower() or "resolve" in str(e).lower() else str(e)
            GLib.idle_add(done, ok, msg)

        def done(ok, msg):
            self.ai_waiting = False
            if msg:
                self.toast(msg)
            if self.current == "ai":
                self.show_panel("ai")
            return False
        threading.Thread(target=work, daemon=True).start()

    def ai_signin_cancel(self):
        ev = getattr(self, "ai_cancel", None)
        if ev:
            ev.set()

    def p_ai(self):
        from velthon import ai
        ai.migrate()
        cfg = ai.load()
        pid = cfg.get("provider", "")
        p = ai.provider_info(pid)
        name = ai.short_name(cfg)
        self.clear("AI")
        prov = Gtk.ComboBoxText()
        for i, n, *_ in ai.PROVIDERS:
            prov.append(i, n)
        prov.set_active_id(pid or "")

        def pick(c):
            c2 = ai.load()
            c2["provider"] = c.get_active_id()
            ai.save(c2)
            self.show_panel("ai")
        prov.connect("changed", pick)
        self.row("AI", "The desktop's Ask box and the Ask app use it and take its name"
                 + (f" (“Ask {name}”)." if p else "."), prov, "AI")
        if not p:
            self.row("Pick an AI to start", "ChatGPT, Claude, Gemini and Mistral only need you to sign in. "
                     "The private one runs on this laptop with no account.", None, "Help")
            return
        needs_key = p[3]
        signin = ai.uses_signin(pid, cfg)
        web = ai.uses_web(pid, cfg)
        site = ai.WEB.get(pid, ("",))[0].split("//")[-1].split("/")[0]
        if needs_key and web:
            # your own ChatGPT (Claude, Gemini, Mistral) account on the official site: no key, no other service
            if ai.web_signed_in(pid):
                self.row(f"Signed in to {name} \u2713", f"Your {name} account on {site}. My Desktop AI uses it.",
                         self.button("Sign in again", lambda: ai.open_web(pid, login=True), False), "Contacts")
            else:
                self.row(f"Sign in with your {name} account",
                         f"Opens {site} in My Desktop AI. Sign in there once with your {name} account (Google, Microsoft, "
                         f"Apple or email) and it stays signed in. Nothing to copy, no key.",
                         self.button("Sign in", lambda: ai.open_web(pid, login=True)), "Contacts")
                if getattr(self, "_ai_timer", None):
                    GLib.source_remove(self._ai_timer)
                self._ai_timer = GLib.timeout_add_seconds(5, self.ai_recheck, pid)
            self.row("My Desktop AI", f"{name} in a panel on the right, about a fifth of the screen, beside your apps. "
                     "It stays until you close it. The desktop's Ask box and Super+J open it too.",
                     self.button("Open", lambda: ai.open_web(pid), False), "AI")
        elif needs_key and signin:
            waiting = getattr(self, "ai_waiting", False)
            if waiting:
                box = Gtk.Box(spacing=6)
                sp = Gtk.Spinner()
                sp.start()
                box.pack_start(sp, False, False, 0)
                box.pack_start(self.button("Cancel", self.ai_signin_cancel, False), False, False, 0)
                self.row("Finish signing in in the browser", "A secure page opened in your browser. Sign in there with "
                         "Google, GitHub or email, then come back here. Nothing to copy.", box, "Contacts")
            elif ai.signed_in(cfg):
                self.row(f"Signed in \u2713", f"VELTHON reaches {name if name != 'AI' else 'the AI'} through OpenRouter, "
                         "the secure service that connects apps to ChatGPT, Claude, Gemini and others. No key needed.",
                         self.button("Sign out", lambda: (ai.signout(), self.show_panel("ai")), False), "Contacts")
            else:
                self.row(f"Sign in to use {name if name != 'AI' else 'the AI'}",
                         ("OpenAI, Anthropic and Google don't let other apps sign in with their accounts, so VELTHON uses "
                          "OpenRouter, which connects to all of them. " if pid != "openrouter" else "")
                         + "Sign in with Google, GitHub or email on their secure page. Your password is typed only there.",
                         self.button("Sign in", self.ai_signin), "Contacts")
            # model: the service's models that sign-in reaches, free ones first
            mbox = Gtk.ComboBoxText()
            cur = ai.model_for(pid, cfg)
            mbox.append(cur, cur.split("/")[-1])
            mbox.set_active_id(cur)
            mbox.set_size_request(240, -1)

            def fill():
                try:
                    ms = ai.models_for(pid)
                except Exception:
                    ms = []
                GLib.idle_add(show, ms)

            def show(ms):
                if not ms:
                    return False
                mbox.handler_block(hid)
                mbox.remove_all()
                for mid, label, _free in ms:
                    mbox.append(mid, label)
                pick = cur
                if not ai.load().get("signin_models", {}).get(pid) and any(m[2] for m in ms):
                    pick = next(m[0] for m in ms if m[2])        # not chosen yet: start with a free one
                    c2 = ai.load()
                    c2.setdefault("signin_models", {})[pid] = pick
                    ai.save(c2)
                if not mbox.set_active_id(pick):
                    mbox.append(cur, cur.split("/")[-1])
                    mbox.set_active_id(cur)
                mbox.handler_unblock(hid)
                return False

            def keep_model(c):
                c2 = ai.load()
                c2.setdefault("signin_models", {})[pid] = c.get_active_id()
                ai.save(c2)
            hid = mbox.connect("changed", keep_model)
            threading.Thread(target=fill, daemon=True).start()
            self.row("Model", "Free models cost nothing. Others need credit on your OpenRouter account "
                     "(openrouter.ai/credits).", mbox, "Spaces")
        elif needs_key and not web:
            key = Gtk.Entry(visibility=False, placeholder_text="Paste your key", text=cfg.get("keys", {}).get(pid, ""))
            key.set_width_chars(26)

            def keep(e):
                c2 = ai.load()
                c2.setdefault("keys", {})[pid] = e.get_text().strip()
                ai.save(c2)
                self.toast("Key saved on this laptop.")
            key.connect("activate", keep)
            key.connect("focus-out-event", lambda e, *_: (keep(e), False)[1])
            self.row(f"Your {p[1]} key", f"Get one at {p[4]}, paste it here and press Enter. It stays on this laptop "
                     "and is sent only to that service.", key, "Vault")
            model = Gtk.Entry(text=ai.model_for(pid, cfg))
            model.set_width_chars(22)

            def keep_m(e):
                c2 = ai.load()
                c2.setdefault("models", {})[pid] = e.get_text().strip() or p[2]
                ai.save(c2)
            model.connect("activate", keep_m)
            model.connect("focus-out-event", lambda e, *_: (keep_m(e), False)[1])
            self.row("Model", f"For example {p[2]}.", model, "Spaces")
        # check: on only when the AI can answer; the answer shows right here
        ok, why = ai.ready()
        self.test_btn = self.button("Try it", (lambda: ai.open_web(pid, "Say hello to a new VELTHON user in one short sentence."))
                                    if web else self.ai_test, False)
        self.test_btn.set_sensitive(ok)
        self.test_row = self.row("Check", (f"Opens {name} with a one-line hello." if web else "Asks a one-line question to make sure everything works.") if ok else why.replace(" (Settings › AI)", "").replace(" in Settings › AI", ""),
                                 self.test_btn, "Help")
        if pid == "ollama":
            self.ollama_rows()
        if needs_key:
            # advanced: how the answers come — your account on the official site (default), inside VELTHON, or a key
            how = Gtk.ComboBoxText()
            if pid in ai.WEB:
                how.append("web", f"On {site} with my account")
            how.append("signin", "Inside VELTHON (free models)")
            how.append("key", "Inside VELTHON with my own key")
            how.set_active_id("web" if web else ("signin" if signin else "key"))

            def use_how(c):
                c2 = ai.load()
                c2.setdefault("via", {})[pid] = c.get_active_id()
                ai.save(c2)
                self.show_panel("ai")
            how.connect("changed", use_how)
            self.h2("Advanced")
            self.row("Where answers come from", (f"Most people use {site} with their own account. " if pid in ai.WEB else "")
                     + "Inside VELTHON answers right in the Ask window and can do things on this laptop: free models "
                     "need a free OpenRouter sign-in; a key is for people who pay for a developer account.", how, "Vault")
        self.h2(f"What {name if name != 'AI' else 'the AI'} can do")

        def flag(k, default):
            def setv(v):
                c2 = ai.load()
                c2[k] = v
                ai.save(c2)
            return self.switch(cfg.get(k, default), setv)
        if web:
            self.row("Answers inside VELTHON", f"To have {name} open apps, set timers or read documents here, choose "
                     "Inside VELTHON under Advanced.", None, "Help")
            return
        self.row("Do things on this laptop", "Open apps, turn Wi-Fi or Bluetooth on or off, change volume, brightness or "
                 "theme, set timers, add to-dos and calendar events. Restart and shut down always ask first.",
                 flag("actions", True), "Settings")
        self.row("Read answers aloud", "Uses the laptop's own voice (works offline).", flag("speak", False), "Speaker")
        self.row("Documents", f"The paper clip in Ask {name} attaches a PDF, Word or text file to summarise or ask about.",
                 None, "Document")
        if ai.signed_in(cfg) or pid in ("openai", "gemini") and cfg.get("keys", {}).get(pid):
            self.row("Talk", f"Click Talk in Ask {name}, or press Super+Shift+J, and speak.", None, "Mute")
        else:
            self.row("Talk", "Sign in above to talk instead of typing (Super+Shift+J).", None, "Mute")

    OLLAMA_MODELS = (("qwen2.5:0.5b", "Small and quick (0.4 GB)"), ("llama3.2:1b", "Better answers (1.3 GB)"),
                     ("gemma3:1b", "Google Gemma (0.8 GB)"), ("llama3.2", "Best, needs 8 GB of memory (2 GB)"))

    def ollama_rows(self):
        """Free and private: install Ollama and a model from here, no Terminal."""
        from velthon import ai
        self.h2("Free and private AI on this laptop")
        installed = os.path.exists("/usr/local/bin/ollama")
        live = "boot=live" in open("/proc/cmdline").read()
        mem_gb = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 1e9
        if live:
            self.row("Install VELTHON first", "Private AI needs VELTHON installed on the laptop (the USB version has no room).",
                     None, "Vault")
            return
        pick = Gtk.ComboBoxText()
        for mid, name in self.OLLAMA_MODELS:
            pick.append(mid, name)
        light = C.hardware().get("tier") == "light"
        pick.set_active_id(ai.load().get("models", {}).get("ollama") or ("qwen2.5:0.5b" if mem_gb < 6 or light else "llama3.2:1b"))
        self.row("Model", "Runs on this laptop only: nothing you ask leaves it, no key, no cost. "
                 + ("On this laptop (4 GB, older processor) answers come slowly; the small model is the quickest."
                    if mem_gb < 6 else "Bigger models answer better but use more memory."), pick, "Vault")
        self.ol_status = Gtk.Label(xalign=0)
        self.ol_status.get_style_context().add_class("st-sub")
        btn = self.button("Install" if not installed else "Download and use", lambda: self.ollama_install(pick.get_active_id(), btn))
        got = []
        if installed:
            try:
                import urllib.request, json as _j
                with urllib.request.urlopen("http://127.0.0.1:11434/api/tags", timeout=3) as r:
                    got = [m.get("name", "") for m in _j.loads(r.read().decode()).get("models", [])]
            except Exception:
                got = None
        if installed and got == []:
            self.row("No model downloaded yet", "Pick a model above, then click “Download and use”. Until then the private AI "
                     "can't answer.", None, "dialog-warning")
        elif installed and got:
            self.row("Downloaded", ", ".join(got), None, "Vault")
        elif installed and got is None:
            self.row("Ollama isn't running", "Restart the laptop. If it still doesn't start, click Remove and install it again.",
                     None, "dialog-warning")
        self.row("Ollama" + (" ✓ installed" if installed else ""),
                 "Downloads Ollama from ollama.com and the model you picked (about 10–30 minutes). Asks for your password once.",
                 btn, "Download")
        self.body.pack_start(self.ol_status, False, False, 0)
        self.ol_status.show()
        if installed:
            self.row("Remove Ollama", "Frees the space its models use.",
                     self.button("Remove", lambda: self.admin("ollama", "remove",
                                 done=lambda c, o: (self.toast("Ollama removed." if c == 0 else "Nothing changed."), self.show_panel("ai"))), False),
                     "Trash")

    def ollama_install(self, model, btn):
        from velthon import ai
        btn.set_sensitive(False)
        self.ol_status.set_text("Installing Ollama… keep the laptop plugged in and online.")

        def pulled(code):
            btn.set_sensitive(True)
            if code == 0:
                cfg = ai.load()
                cfg["provider"] = "ollama"
                cfg.setdefault("models", {})["ollama"] = model
                ai.save(cfg)
                self.toast("Private AI is ready. Ask it from the desktop's Ask AI box.")
                self.show_panel("ai")
            else:
                self.ol_status.set_text("The model didn't download. Check the internet connection and try again.")
            return False

        def pull():
            import subprocess as sp
            import threading as th

            def work():
                p = sp.Popen(["/usr/local/bin/ollama", "pull", model], stdout=sp.PIPE, stderr=sp.STDOUT, text=True)
                buf = ""
                while True:
                    ch = p.stdout.read(1)
                    if not ch:
                        break
                    if ch in "\r\n":
                        line = buf.strip()
                        buf = ""
                        if "%" in line:
                            pct = line.split("%")[0].split()[-1] if line.split("%")[0].split() else ""
                            GLib.idle_add(self.ol_status.set_text, f"Downloading the {model} model… {pct}%")
                    else:
                        buf += ch
                GLib.idle_add(pulled, p.wait())
            th.Thread(target=work, daemon=True).start()

        def installed(code, out):
            if code != 0 and not os.path.exists("/usr/local/bin/ollama"):
                btn.set_sensitive(True)
                self.ol_status.set_text("Ollama wasn't installed. " + C.friendly_error(out, "ollama"))
                return False
            self.ol_status.set_text(f"Downloading the {model} model…")
            pull()
            return False
        if os.path.exists("/usr/local/bin/ollama"):
            installed(0, "")
        else:
            self.admin("ollama", "install", done=installed)

    def ai_test(self):
        from velthon import ai
        self.test_btn.set_sensitive(False)
        self.test_btn.set_label("Asking…")

        def work():
            try:
                a = ai.ask([{"role": "user", "content": "Say hello to a new VELTHON user in one short sentence."}])
                msg = "\u2713 It works: " + a[:120]
            except Exception as e:
                msg = f"\u2717 It didn't work: {e}"
            GLib.idle_add(done, msg)

        def done(msg):
            self.test_btn.set_sensitive(True)
            self.test_btn.set_label("Try it")
            shown = False
            try:
                for v in self.test_row.get_children():
                    if isinstance(v, Gtk.Box) and v.get_orientation() == Gtk.Orientation.VERTICAL:
                        for w in v.get_children()[1:]:
                            w.set_text(msg)
                            shown = True
            except Exception:
                pass
            if not shown:
                self.toast(msg)
            return False
        threading.Thread(target=work, daemon=True).start()

    # ------------------------------------------------------------------ Weather (launcher: city, units, forecast)
    def p_security(self):
        self.clear("Privacy & security")
        live = "boot=live" in open("/proc/cmdline").read()
        ok, warn = "Vault", "dialog-warning"

        def active(unit):
            return subprocess.run(["systemctl", "is-active", unit], capture_output=True, text=True).stdout.strip() == "active"
        fw = active("velthon-firewall.service")
        sw = Gtk.Switch(active=fw)
        sw.set_valign(Gtk.Align.CENTER)

        def flip(w, _p):
            if w.get_active() != fw:
                self.admin("firewall", "on" if w.get_active() else "off",
                           done=lambda c, o: (self.toast("Firewall on" if w.get_active() else "Firewall off") if c == 0 else
                                              self.toast("Nothing changed."), self.show_panel("security")))
        sw.connect("notify::active", flip)
        self.row("Firewall", "On: nothing from the network can reach this laptop unless the laptop asked for it. "
                 "Browsing, Wi-Fi, printers and Android apps keep working." if fw else
                 "Off: other devices on the network can try to connect to this laptop.", sw, ok if fw else warn)
        uu = os.path.exists("/etc/apt/apt.conf.d/52velthon-unattended") and os.path.exists("/usr/bin/unattended-upgrade")
        self.row("Security fixes", "Installed by themselves every day from Debian and VELTHON." if uu and not live else
                 "The USB version doesn't update itself. Install VELTHON to get security fixes." if live else
                 "Not set up. Install the latest VELTHON update.", None, ok if uu and not live else warn)
        try:
            enc = "crypt" in subprocess.run(["lsblk", "-no", "TYPE"], capture_output=True, text=True).stdout.split()
        except Exception:
            enc = False
        self.row("Disk encryption", "On: your files can't be read if the laptop is lost or stolen." if enc else
                 "Off. To protect your files if the laptop is lost, reinstall and tick “Encrypt system” "
                 "(back up first: Settings › Storage › Back up my set-up).", None, ok if enc else "dialog-information")
        sb = None
        try:
            for f in os.listdir("/sys/firmware/efi/efivars"):
                if f.startswith("SecureBoot-"):
                    sb = open("/sys/firmware/efi/efivars/" + f, "rb").read()[-1] == 1
        except OSError:
            pass
        self.row("Secure Boot", "On: only signed start-up software can run." if sb else
                 "Off or not offered by this PC's firmware (normal on Chromebooks)." if sb is False else
                 "This PC starts in legacy mode, without Secure Boot.", None, ok if sb else "dialog-information")
        try:
            mode = os.stat(os.path.expanduser("~")).st_mode & 0o777
        except OSError:
            mode = 0
        self.row("Your home folder", "Private: other people on this PC can't open your files." if mode & 0o077 == 0 else
                 "Other people on this PC can look inside. It becomes private after the next VELTHON update.", None,
                 ok if mode & 0o077 == 0 else warn)
        self.row("Screen lock", "The screen locks after 10 minutes, when the lid closes and before sleep. "
                 "After 3 wrong passwords it waits longer each time." if not live else
                 "The USB version doesn't lock (it has no password).", None, ok)
        self.row("Wi-Fi privacy", "Each Wi-Fi network sees a different address for this laptop, so it can't be followed "
                 "from place to place.", None, ok)
        self.row("Browser", "Firefox opens sites over secure connections only, blocks trackers and sends no usage data.", None, ok)
        self.row("AI keys", "Your AI service key stays on this laptop, readable only by you.", None, ok)

    def place_entry(self):
        """The city box: as you type, matching places appear in a list under it (town, province or state, country);
        picking one keeps its exact position, so the weather is for that town and not another of the same name.
        (A popover list: GTK's own completion popup showed up empty on Wayland.)"""
        e = Gtk.Entry(placeholder_text="Found automatically", text=C.settings().get("weather_city", ""))
        e.set_width_chars(26)
        e.set_icon_from_icon_name(Gtk.EntryIconPosition.PRIMARY, "edit-find-symbolic")
        t = C.theme()
        C.apply_css(f"""
        .vp-list {{ background: transparent; }}
        .vp-row {{ padding: 8px 12px; border-radius: 8px; color: {t['text']}; }}
        .vp-row:hover, .vp-row:selected {{ background: {t['accent']}; color: {t['ink']}; }}
        .vp-row:hover label, .vp-row:selected label {{ color: {t['ink']}; }}
        .vp-sub {{ font-size: 12px; opacity: 0.75; }}
        """)
        pop = Gtk.Popover(relative_to=e, position=Gtk.PositionType.BOTTOM)
        pop.set_modal(False)                     # typing carries on in the box while the list is open
        lb = Gtk.ListBox()
        lb.get_style_context().add_class("vp-list")
        lb.set_selection_mode(Gtk.SelectionMode.SINGLE)
        lb.set_activate_on_single_click(True)
        lb.set_margin_top(6); lb.set_margin_bottom(6); lb.set_margin_start(6); lb.set_margin_end(6)
        pop.add(lb)
        state = {"timer": 0, "asked": "", "filling": False, "places": []}

        def use(label, lat, lon, cc):
            pop.popdown()
            state["filling"] = True
            e.set_text(label)
            state["filling"] = False
            C.save(weather_city=label, weather_place={"label": label, "lat": lat, "lon": lon, "cc": cc})
            C.refresh_weather(lambda _w: self.show_panel("weather"))

        lb.connect("row-activated", lambda _l, row: use(*state["places"][row.get_index()]))

        def got(q, places):
            if q != e.get_text().strip():
                return False
            for c in lb.get_children():
                c.destroy()
            state["places"] = places
            if not places:
                row = Gtk.Label(label="No place with that name", xalign=0)
                row.get_style_context().add_class("vp-sub")
                row.set_margin_start(12); row.set_margin_top(6); row.set_margin_bottom(6)
                lb.add(row)
                lb.get_children()[-1].set_activatable(False)
            for label, *_ in places:
                town, _c, rest = label.partition(", ")
                box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
                box.get_style_context().add_class("vp-row")
                box.pack_start(Gtk.Label(label=town, xalign=0), False, False, 0)
                if rest:
                    sub = Gtk.Label(label=rest, xalign=0)
                    sub.get_style_context().add_class("vp-sub")
                    box.pack_start(sub, False, False, 0)
                lb.add(box)
            lb.show_all()
            pop.popup()
            return False

        def ask():
            state["timer"] = 0
            q = e.get_text().strip()
            if len(q) < 2:
                pop.popdown()
                return False
            if q == state["asked"]:
                return False
            state["asked"] = q

            def work():
                places = C.find_places(q)
                GLib.idle_add(got, q, places)
            threading.Thread(target=work, daemon=True).start()
            return False

        def changed(_e):
            if state["filling"]:
                return
            if state["timer"]:
                GLib.source_remove(state["timer"])
            state["timer"] = GLib.timeout_add(300, ask)     # once typing pauses, so it doesn't ask on every letter
        e.connect("changed", changed)

        def key(_e, ev):
            if ev.keyval == Gdk.KEY_Down and state["places"] and pop.get_visible():
                first = lb.get_row_at_index(0)
                lb.select_row(first)
                first.grab_focus()
                return True
            if ev.keyval == Gdk.KEY_Escape and pop.get_visible():
                pop.popdown()
                return True
            return False
        e.connect("key-press-event", key)

        def enter(_e):
            q = e.get_text().strip()
            if not q:                                       # empty: back to finding it automatically
                pop.popdown()
                C.save(weather_city="", weather_place=None)
                C.refresh_weather(lambda _w: self.show_panel("weather"))
                return
            if state["places"] and state["asked"] == q:     # Enter takes the first place in the list
                use(*state["places"][0])
                return

            def work():
                places = C.find_places(q)
                GLib.idle_add(lambda: use(*places[0]) if places else self.toast(f"No place called \u201c{q}\u201d was found."))
            threading.Thread(target=work, daemon=True).start()
        e.connect("activate", enter)
        return e

    def p_weather(self):
        import datetime
        self.clear("Weather")
        self.row("Weather on the desktop", "Your town's weather on the desktop, the lock screen and the screensaver. "
                 "VELTHON asks Open-Meteo for it (and get.geojs.io for your town when it isn't set). Off: neither is asked.",
                 self.switch(C.settings().get("weather", True), lambda v: C.save(weather=v)), "weather-few-clouds")
        e = self.place_entry()
        GLib.idle_add(e.grab_focus)          # ready to type a town ("Not your town?" on the desktop opens here)
        w = C.weather_cached() or {}
        where = ("Now: " + w["city"] + (" (found automatically, may be a nearby town)" if w.get("approx") else "")) \
            if w.get("city") and not C.settings().get("weather_city") else None
        self.row("Weather city", "Start typing your city or town and pick it from the list. Leave it empty to find "
                 "it automatically (from the Wi-Fi networks around, else the internet address)."
                 + (f" {where}." if where else ""), e, "Location")
        self.row("Temperature", None, self.combo("temp_unit", [("auto", "Automatic"), ("c", "Celsius (\u00b0C)"), ("f", "Fahrenheit (\u00b0F)")],
                                                  "auto", lambda: C.refresh_weather(lambda _w: self.show_panel("weather"))), "Weather")
        # live weather on the desktop
        from velthon import weatherfx
        tier = C.hardware().get("tier", "standard")
        self.row("Live weather on the desktop", "Rain, snow, thunder, wind, fog and hot sun move on the desktop when it's "
                 "that weather outside: for a few seconds when the laptop starts and when you sign in or unlock, then it "
                 "stays still so it never distracts. Nothing moves on calm days."
                 + (" On this laptop it uses fewer frames to stay fast." if tier == "light" else ""),
                 self.combo("weather_fx", [("auto", "A few seconds at start and unlock"), ("on", "Always"), ("off", "Off")], "auto"), "Weather")
        try_box = Gtk.ComboBoxText()
        try_box.append("", "Choose one…")
        for k, n in weatherfx.KINDS:
            try_box.append(k, n)
        try_box.set_active_id("")

        def show_it(c):
            k = c.get_active_id()
            if k:
                import time as _t
                C.save(weather_fx_preview=k, weather_fx_preview_until=_t.time() + 60, weather_fx="on" if C.settings().get("weather_fx") == "off" else C.settings().get("weather_fx", "auto"))
                self.toast(f"{dict(weatherfx.KINDS)[k]} on the desktop for a minute.")
        try_box.connect("changed", show_it)
        self.row("Try it", "Shows one kind of weather on the desktop for a minute.", try_box, "Weather")
        w = C.weather_cached()
        if w and w.get("wind") is not None:
            self.row("Now", f"{C.weather_label(w['code'])}  \u00b7  {w['temp']}\u00b0  \u00b7  wind {w['wind']} km/h", None, "Weather")
        self.h2("Forecast" + (f" \u00b7 {w['city']}" if w and w.get("city") else ""))
        if not w or not w.get("days"):
            self.row("No forecast yet", "It appears once VELTHON is online.", None, "Weather")
            return
        for d in w["days"]:
            day = datetime.date.fromisoformat(d["date"])
            name = "Today" if day == datetime.date.today() else day.strftime("%A")
            self.row(f"{name}  \u00b7  {C.weather_label(d['code'])}", f"{d['max']}\u00b0 / {d['min']}\u00b0", None, "Weather")

    # ------------------------------------------------------------------ Wellbeing (launcher: water, stand up, medicines)
    def p_wellbeing(self):
        self.clear("Wellbeing")
        every = [("off", "Off"), ("60", "Every hour"), ("90", "Every 1½ hours"), ("120", "Every 2 hours")]
        self.row("Drink water", "A gentle reminder to have a glass of water.", self.combo("well_water", every, "off"), "Weather")
        self.row("Stand up", "A nudge to stand and stretch after sitting a while.", self.combo("well_stand", every, "off"), "Access")
        self.row("Reminder hours", "Water and stand-up reminders only come between these times.",
                 self.combo("well_hours", [("7-20", "7 AM – 8 PM"), ("8-21", "8 AM – 9 PM"), ("9-22", "9 AM – 10 PM")], "8-21"), "Clock")
        self.h2("Medicines")
        meds = C.settings().get("medicines", [])
        for i, m in enumerate(meds):
            self.row(m.get("name", ""), f"Every day at {m.get('time', '')}",
                     self.button("Remove", lambda i=i: (C.save(medicines=[x for j, x in enumerate(C.settings().get('medicines', [])) if j != i]),
                                                        self.show_panel("wellbeing")), False), "Recents")
        self.row("Add a medicine", "A reminder pops up with the medicine's name at its time.", self.button("Add…", self.add_medicine), "Add")

    def add_medicine(self):
        v = self.form("Add a medicine", [("Medicine name", False), ("Time (for example 8:00 or 20:30)", False)], "Add")
        if not v or not v[0].strip():
            return
        m = re.match(r"^\s*(\d{1,2})[:.](\d{2})\s*(am|pm)?\s*$", v[1].lower())
        if not m:
            self.toast("Write the time like 8:00 or 20:30.")
            return
        h, mi, ap = int(m.group(1)), int(m.group(2)), m.group(3)
        if ap == "pm" and h < 12:
            h += 12
        if ap == "am" and h == 12:
            h = 0
        if h > 23 or mi > 59:
            self.toast("Write the time like 8:00 or 20:30.")
            return
        C.save(medicines=C.settings().get("medicines", []) + [{"name": v[0].strip()[:60], "time": f"{h:02d}:{mi:02d}"}])
        self.show_panel("wellbeing")

    # ------------------------------------------------------------------ Back up my set-up (launcher)
    def backup_setup(self):
        import json
        dest = os.path.join(os.path.expanduser("~/Documents"), time.strftime("VELTHON set-up %Y-%m-%d.json"))
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        data = {"velthon_setup": 1, "settings": C.settings()}
        try:
            data["recent"] = json.load(open(C.RECENT_FILE))
        except Exception:
            pass
        json.dump(data, open(dest, "w"), indent=1)
        self.toast(f"Saved to Documents: {os.path.basename(dest)}")

    def restore_setup(self):
        import json
        d = Gtk.FileChooserDialog(title="Choose a VELTHON set-up file", transient_for=self, action=Gtk.FileChooserAction.OPEN)
        d.add_buttons("Cancel", Gtk.ResponseType.CANCEL, "Restore", Gtk.ResponseType.OK)
        f = Gtk.FileFilter()
        f.set_name("VELTHON set-up (.json)")
        f.add_pattern("*.json")
        d.add_filter(f)
        d.set_current_folder(os.path.expanduser("~/Documents"))
        ok = d.run() == Gtk.ResponseType.OK
        path = d.get_filename()
        d.destroy()
        if not ok or not path:
            return
        try:
            data = json.load(open(path))
            assert data.get("velthon_setup") == 1 and isinstance(data.get("settings"), dict)
        except Exception:
            self.toast("That isn't a VELTHON set-up file.")
            return
        C.save(**data["settings"])
        subprocess.Popen(["velthon-session", "apply-theme"])
        self.toast("Your layout, folders, VIP and choices are back.")

    # ------------------------------------------------------------------ Storage
    def sd_rows(self):
        """An SD card (or USB drive) as extra storage for apps."""
        from velthon import sdcard
        if os.path.exists("/run/live/medium"):
            return
        a = sdcard.adopted()
        if a:
            if a["mounted"]:
                self.row(f"SD card: {sdcard.human(a['free'])} free of {sdcard.human(a['total'])}",
                         "New apps go here: App Center, Snap, Android, Windows programs, AppImages and Chrome. Keep the card in.",
                         self.button("Stop using it…", self.sd_release, False), "Download")
                last = sdcard.last_backup()
                sw = self.switch(sdcard.backup_on(), lambda v: (sdcard.set_backup(v), self.toast(
                    "Weekly backup to the SD card is on." if v else "Weekly backup is off.")))
                self.row("Weekly backup to the SD card", "Documents, Desktop and Pictures, copied every week. "
                         + (f"Last backup: {last}." if last else "No backup yet."), sw, "Vault")
                if sdcard.backup_on():
                    self.row("Back up now", None, self.button("Back up now", lambda: (sdcard.backup_now(),
                             self.toast("Backing up to the SD card… you can keep working.")), False), "Download")
            else:
                self.row("Put the SD card back in", "Apps installed on the card are missing until it is back.", None, "Download")
            return
        cs = sdcard.cards()
        if not cs:
            self.row("More room with an SD card", "Put in an SD card (or a USB drive) of 16 GB or more: VELTHON can use it for apps, "
                     "so this laptop's own disk stays roomy and fast.", None, "Download")
            return
        c = cs[0]
        low = sdcard.low_on_space()
        self.row(f"Use the {c['kind']} for apps ({sdcard.human(c['size'])})",
                 ("This laptop is nearly full. " if low else "") +
                 "The card becomes part of this laptop's storage: new apps go there by themselves. It erases the card.",
                 self.button("Use it…", lambda c=c: self.sd_adopt(c), low), "Download")

    def sd_adopt(self, c):
        from velthon import sdcard
        d = Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.WARNING, buttons=Gtk.ButtonsType.NONE,
                              text=f"Use the {c['kind']} for apps?")
        d.format_secondary_text(f"Everything on the {c['kind']} ({sdcard.human(c['size'])}{', ' + c['label'] if c['label'] else ''}) "
                                "is erased, and it is set up for this laptop only. Apps from App Center, Snap, Android, Windows "
                                "programs, AppImages and Chrome move onto it, and new ones go there too.\n\n"
                                "Keep the card in the laptop: without it those apps don't open.")
        d.add_button("Cancel", Gtk.ResponseType.CANCEL)
        d.add_button("Erase and use it", Gtk.ResponseType.OK).get_style_context().add_class("destructive-action")
        ok = d.run() == Gtk.ResponseType.OK
        d.destroy()
        if not ok:
            return
        self.toast("Setting up the card and moving apps… this can take a few minutes.")

        def work():
            r = subprocess.run(["pkexec", "/usr/lib/velthon/velthon-admin", "sd-adopt", c["path"]], capture_output=True, text=True)
            msg = "The card is ready: new apps go there now." if r.returncode == 0 else C.friendly_error(r.stdout + r.stderr, "SD card")
            GLib.idle_add(lambda: (self.toast(msg), self.p_storage(), self.body.show_all(), False)[3])
        threading.Thread(target=work, daemon=True).start()

    def sd_release(self):
        d = Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.NONE,
                              text="Stop using the SD card?")
        d.format_secondary_text("The apps on the card are copied back to this laptop (when there is room), then you can take it out.")
        d.add_button("Cancel", Gtk.ResponseType.CANCEL)
        d.add_button("Copy back and stop", Gtk.ResponseType.OK)
        ok = d.run() == Gtk.ResponseType.OK
        d.destroy()
        if not ok:
            return
        self.toast("Copying apps back to the laptop…")

        def work():
            r = subprocess.run(["pkexec", "/usr/lib/velthon/velthon-admin", "sd-release"], capture_output=True, text=True)
            out = r.stdout + r.stderr
            msg = ("Done: you can take the card out." if r.returncode == 0 else
                   "There isn't enough room on the laptop for the apps on the card. Remove some apps first." if "not enough room" in out
                   else C.friendly_error(out, "SD card"))
            GLib.idle_add(lambda: (self.toast(msg), self.p_storage(), self.body.show_all(), False)[3])
        threading.Thread(target=work, daemon=True).start()

    def p_storage(self):
        self.clear("Storage")
        st = os.statvfs("/")
        total, free = st.f_blocks * st.f_frsize, st.f_bavail * st.f_frsize
        used = total - free
        bar = Gtk.LevelBar.new_for_interval(0, 1)
        bar.set_value(used / total if total else 0)
        bar.set_size_request(-1, 10)
        self.row(f"{human(free)} free of {human(total)}", f"{human(used)} used", None, "drive-harddisk")
        self.body.pack_start(bar, False, False, 4)
        self.clean_btn = self.button("Free up space", self.free_space, False)
        self.row("Free up space", "Removes what VELTHON no longer needs (installer leftovers, old downloads of updates, "
                 "caches and logs). Your files and apps stay.", self.clean_btn, "Trash")
        self.tidy_rows()
        self.sd_rows()
        if os.path.exists("/run/live/medium"):
            # the USB version: offer to keep files and settings on the stick (portable VELTHON)
            keeping = os.path.isdir("/run/live/persistence") and bool(os.listdir("/run/live/persistence"))
            if keeping:
                self.row("This USB stick keeps your changes", "Your files and settings stay on the stick between starts.", None, "Vault")
            else:
                self.port_btn = self.button("Make portable…", self.make_portable, False)
                self.row("Keep your changes on this USB stick", "Uses the stick's free space for your files and settings. "
                         "Then start with “VELTHON OS — keep my changes” in the boot menu.", self.port_btn, "Vault")
        self.row("Back up my set-up", "Your layout, folders, VIP and choices, saved to a file in Documents.",
                 self.button("Back up", self.backup_setup, False), "Download")
        self.row("Restore a set-up", "Bring back a set-up you saved, here or on another VELTHON laptop.",
                 self.button("Restore…", self.restore_setup, False), "Recents")
        self.h2("What's using space")
        self.store_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.body.pack_start(self.store_box, False, False, 0)
        wait = Gtk.Label(label="Measuring…", xalign=0)
        wait.get_style_context().add_class("st-sub")
        self.store_box.pack_start(wait, False, False, 0)
        home = os.path.expanduser("~")
        places = [("Documents", "Document"), ("Downloads", "Download"), ("Pictures", "Gallery"), ("Music", "Music"),
                  ("Videos", "Play"), ("Desktop", "Files")]

        def measure():
            rows = [(n, ic, du(os.path.join(home, n))) for n, ic in places]
            rows.append(("Trash", "Trash", du(os.path.join(home, ".local/share/Trash"))))
            rows.append(("Temporary files (cache)", "Recents", du(os.path.join(home, ".cache"))))
            GLib.idle_add(show, rows)

        def show(rows):
            for c in self.store_box.get_children():
                self.store_box.remove(c)
            for n, ic, size in sorted(rows, key=lambda r: -r[2]):
                b = Gtk.Box(spacing=12)
                b.get_style_context().add_class("st-row")
                b.pack_start(Gtk.Image.new_from_pixbuf(C.vicon_pixbuf(ic, 18, C.icon_color())), False, False, 0)
                l = Gtk.Label(label=n, xalign=0)
                l.get_style_context().add_class("st-txt")
                b.pack_start(l, True, True, 0)
                s = Gtk.Label(label=human(size))
                s.get_style_context().add_class("st-sub")
                b.pack_end(s, False, False, 0)
                self.store_box.pack_start(b, False, False, 0)
            self.store_box.show_all()
        threading.Thread(target=measure, daemon=True).start()
        self.h2("Biggest files")
        self.big_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.body.pack_start(self.big_box, False, False, 0)
        wait2 = Gtk.Label(label="Looking…", xalign=0)
        wait2.get_style_context().add_class("st-sub")
        self.big_box.pack_start(wait2, False, False, 0)

        def find_big():
            from velthon import sdcard
            GLib.idle_add(show_big, sdcard.big_files())

        def show_big(files):
            try:
                for c in self.big_box.get_children():
                    self.big_box.remove(c)
            except Exception:
                return False
            if not files:
                l = Gtk.Label(label="No files of 200 MB or more. Nothing big to tidy.", xalign=0)
                l.get_style_context().add_class("st-sub")
                self.big_box.pack_start(l, False, False, 0)
            for size, path in files:
                b = Gtk.Box(spacing=10)
                b.get_style_context().add_class("st-row")
                v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
                n = Gtk.Label(label=os.path.basename(path), xalign=0)
                n.set_ellipsize(3)
                n.get_style_context().add_class("st-txt")
                w = Gtk.Label(label=f"{human(size)}  ·  {os.path.dirname(path).replace(os.path.expanduser('~'), 'Home')}", xalign=0)
                w.set_ellipsize(3)
                w.get_style_context().add_class("st-sub")
                v.pack_start(n, False, False, 0)
                v.pack_start(w, False, False, 0)
                b.pack_start(v, True, True, 0)
                show = Gtk.Button(label="Show")
                show.connect("clicked", lambda *_, p=path: subprocess.Popen(["thunar", os.path.dirname(p)], start_new_session=True))
                tr = Gtk.Button(label="Move to Trash")
                tr.connect("clicked", lambda btn, p=path, row=b: (subprocess.run(["gio", "trash", p]), row.destroy()))
                for x in (show, tr):
                    x.set_valign(Gtk.Align.CENTER)
                    b.pack_end(x, False, False, 0)
                self.big_box.pack_start(b, False, False, 0)
            self.big_box.show_all()
            return False
        threading.Thread(target=find_big, daemon=True).start()
        self.h2("Free up space")
        self.row("Empty the Trash", None, self.button("Empty", lambda: (sh("gio", "trash", "--empty"), self.p_storage(), self.body.show_all()), False), "Trash")
        self.row("Clear temporary files", "Thumbnails and app caches. Apps rebuild them when needed.",
                 self.button("Clear", self.clear_cache, False), "Recents")

    def clear_cache(self):
        cache = os.path.expanduser("~/.cache")
        for n in os.listdir(cache) if os.path.isdir(cache) else []:
            if n in ("velthon",):
                continue
            p = os.path.join(cache, n)
            shutil.rmtree(p, ignore_errors=True) if os.path.isdir(p) else os.path.exists(p) and os.remove(p)
        self.p_storage()
        self.body.show_all()

    # ------------------------------------------------------------------ Printers
    def p_printers(self):
        self.clear("Printers")
        have = shutil.which("lpstat")
        out = sh("lpstat", "-p") if have else ""
        printers = re.findall(r"printer (\S+) (?:is )?(\w+)", out)
        if not printers:
            self.row("No printers yet", "Turn the printer on and connect it by USB or to the same Wi‑Fi", None, "Copy")
        for name, state in printers:
            self.row(name.replace("_", " "), "Ready" if state in ("idle", "enabled") else state.capitalize(),
                     self.button("Test page", lambda n=name: sh("lp", "-d", n, "/usr/share/cups/data/testprint"), False), "Copy")
        if shutil.which("system-config-printer"):
            self.row("Add a printer", "VELTHON finds most Wi‑Fi and USB printers by itself", self.button("Add…", lambda: C.run("system-config-printer")), "Add")
        else:
            self.row("Printing isn't installed on this copy", None)

    # ------------------------------------------------------------------ Default apps
    def p_defaults(self):
        self.clear("Default apps")
        kinds = [("Web browser", "x-scheme-handler/https", ["x-scheme-handler/http", "text/html"], "Browser"),
                 ("Email", "x-scheme-handler/mailto", [], "Mail"),
                 ("Music", "audio/mpeg", ["audio/flac", "audio/ogg", "audio/x-wav", "audio/mp4"], "Music"),
                 ("Videos", "video/mp4", ["video/x-matroska", "video/webm", "video/quicktime", "video/x-msvideo"], "Play"),
                 ("Photos", "image/jpeg", ["image/png", "image/webp", "image/gif"], "Gallery"),
                 ("PDF documents", "application/pdf", [], "Document"),
                 ("Text files", "text/plain", [], "Edit")]
        for title, main, more, icon in kinds:
            apps = Gio.AppInfo.get_all_for_type(main)
            if not apps:
                self.row(title, "No app installed for this yet", None, icon)
                continue
            cur = Gio.AppInfo.get_default_for_type(main, False)
            cb = Gtk.ComboBoxText()
            ids = []
            for a in apps:
                cb.append_text(a.get_display_name())
                ids.append(a)
                if cur and a.get_id() == cur.get_id():
                    cb.set_active(len(ids) - 1)

            def pick(w, ids=ids, types=[main] + more, browser=(title == "Web browser")):
                a = ids[w.get_active()]
                for t in types:
                    try:
                        a.set_as_default_for_type(t)
                    except Exception:
                        pass
                if browser:     # the setting browsers themselves read, so Chrome and Firefox agree with VELTHON
                    subprocess.run(["xdg-settings", "set", "default-web-browser", a.get_id()], capture_output=True)
                    C.save(browser_chosen=True)      # your choice is kept; VELTHON won't switch it back to Chrome
                    self.toast(f"{a.get_display_name()} is now your web browser.")
            cb.connect("changed", pick)
            cb.set_size_request(220, -1)
            self.row(title, None, cb, icon)
