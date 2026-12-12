"""VELTHON App Center — curated laptop apps installed with one click.
The base system stays light; bigger apps (Office, Mail & Calendar, Windows apps…) are added only when wanted.
Installs run through /usr/lib/velthon/velthon-admin install <id>, which only accepts the ids listed in CATALOG."""
import json
import os
import re
import shutil
import subprocess
import sys
import threading

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, GLib, Gtk, Pango  # noqa: E402

sys.path.insert(0, "/usr/lib/velthon")
from velthon import common as C  # noqa: E402

GLib.set_prgname("velthon-store")

# id, name, what it is, category, size, line icon, command that shows it is installed, launch command
CATALOG = [
    ("windows", "Windows apps", "Run many Windows programs (.exe and .msi). Double-click an installer to start it.", "Essentials", "≈ 700 MB", "Spaces", "wine", "velthon-exe --setup"),
    ("android", "Android apps", "Run Android apps (APK) in their own windows.", "Essentials", "≈ 2 GB", "Android", None, "velthon-android"),
    ("office", "Office", "Documents, spreadsheets and presentations (LibreOffice). Opens Word, Excel and PowerPoint files.", "Work", "≈ 400 MB", "Document", "libreoffice", "libreoffice --writer"),
    ("office-lite", "Office Lite", "Small, fast word processor and spreadsheet (AbiWord and Gnumeric).", "Work", "≈ 60 MB", "Notes", "abiword", "abiword"),
    ("mail", "Mail & Calendar", "Mail, calendar and contacts. Works with Microsoft 365 / Exchange, Google and any email.", "Work", "≈ 150 MB", "Mail", "evolution", "evolution"),
    ("thunderbird", "Thunderbird", "Mozilla's mail app.", "Work", "≈ 250 MB", "Mail", "thunderbird", "thunderbird"),
    ("remote", "Remote desktop", "Connect to a Windows PC or server (RDP and VNC).", "Work", "≈ 30 MB", "Display", "remmina", "remmina"),
    ("chromium", "Chromium", "A second web browser.", "Internet", "≈ 300 MB", "Browser", "chromium", "chromium"),
    ("telegram", "Telegram", "Messaging app.", "Internet", "≈ 120 MB", "Messages", "telegram-desktop", "telegram-desktop"),
    ("vlc", "VLC", "Plays almost any video or music file.", "Media", "≈ 80 MB", "Play", "vlc", "vlc"),
    ("gimp", "Photo editor", "Edit and retouch photos (GIMP).", "Media", "≈ 200 MB", "Gallery", "gimp", "gimp"),
    ("inkscape", "Drawing", "Vector drawing and logos (Inkscape).", "Media", "≈ 150 MB", "Edit", "inkscape", "inkscape"),
    ("shotcut", "Video editor", "Simple video editing (Shotcut).", "Media", "≈ 250 MB", "Play", "shotcut", "shotcut"),
    ("steam", "Steam", "Games from Steam. Proton runs many Windows games; games with anti-cheat may not run.", "Games", "≈ 1 GB", "Play",
     "flatpak:com.valvesoftware.Steam", "flatpak run com.valvesoftware.Steam"),
    ("heroic", "Heroic Games", "Games from Epic and GOG.", "Games", "≈ 500 MB", "Play", "flatpak:com.heroicgameslauncher.hgl", "flatpak run com.heroicgameslauncher.hgl"),
    ("signal", "Signal", "Private messaging, linked to Signal on your phone.", "Internet", "≈ 400 MB", "Messages", "flatpak:org.signal.Signal", "flatpak run org.signal.Signal"),
    ("passwords", "Passwords", "Keep your passwords in an encrypted vault (KeePassXC).", "Work", "≈ 30 MB", "Vault", "keepassxc", "keepassxc"),
    ("disks", "Disks", "Format USB sticks and drives, check drive health (GNOME Disks).", "Essentials", "≈ 10 MB", "Files", "gnome-disks", "gnome-disks"),
    ("backup", "System restore points", "Snapshots of the system you can go back to after a bad change (Timeshift).", "Essentials", "≈ 10 MB",
     "Recents", "timeshift-launcher", "timeshift-launcher"),
    ("files-backup", "Backups", "Copies of your files to a USB drive or a network folder, on a schedule (Déjà Dup).", "Essentials", "≈ 15 MB",
     "Download", "deja-dup", "deja-dup"),
    ("phone-link", "Phone Link", "Your Android phone's notifications, files and clipboard on this PC (KDE Connect).", "Essentials", "≈ 250 MB",
     "Phone", "kdeconnect-app", "kdeconnect-app"),
]

# Every app is shown with its real name, its maker and its licence; none of them is a VELTHON app.
# id: (app, maker, licence, where it comes from)
ORIGIN = {
    "windows": ("Wine", "the Wine project (WineHQ)", "LGPL-2.1+", "Debian"),
    "android": ("Waydroid", "the Waydroid project", "GPL-3.0", "Debian; the Android system image is downloaded from Waydroid when you set it up"),
    "office": ("LibreOffice", "The Document Foundation", "MPL-2.0", "Debian"),
    "office-lite": ("AbiWord and Gnumeric", "the AbiWord and GNOME projects", "GPL-2.0+", "Debian"),
    "mail": ("Evolution", "the GNOME project", "LGPL-2.1+", "Debian"),
    "thunderbird": ("Thunderbird", "MZLA Technologies (Mozilla)", "MPL-2.0", "Debian"),
    "remote": ("Remmina", "the Remmina project", "GPL-2.0+", "Debian"),
    "chromium": ("Chromium", "The Chromium Authors", "BSD-3-Clause and others", "Debian"),
    "telegram": ("Telegram Desktop", "the Telegram Desktop project", "GPL-3.0", "Debian"),
    "vlc": ("VLC", "VideoLAN", "GPL-2.0+", "Debian"),
    "gimp": ("GIMP", "the GIMP team", "GPL-3.0+", "Debian"),
    "inkscape": ("Inkscape", "the Inkscape project", "GPL-2.0+", "Debian"),
    "shotcut": ("Shotcut", "Meltytech", "GPL-3.0+", "Debian"),
    "steam": ("Steam", "Valve", "Proprietary, free to download; Valve's terms apply", "Flathub, downloaded when you choose it"),
    "heroic": ("Heroic Games Launcher", "the Heroic project", "GPL-3.0", "Flathub, downloaded when you choose it"),
    "signal": ("Signal", "Signal Messenger", "AGPL-3.0", "Flathub, downloaded when you choose it"),
    "passwords": ("KeePassXC", "the KeePassXC team", "GPL-2.0 or GPL-3.0", "Debian"),
    "disks": ("GNOME Disks", "the GNOME project", "GPL-2.0+", "Debian"),
    "backup": ("Timeshift", "Linux Mint", "GPL-2.0+", "Debian"),
    "files-backup": ("Déjà Dup", "the Déjà Dup project", "GPL-3.0+", "Debian"),
    "phone-link": ("KDE Connect", "KDE", "GPL-2.0+", "Debian"),
}


def installed(cmd):
    """An app is installed when its command exists, or for Flathub apps (flatpak:<id>) when Flatpak knows it."""
    if cmd and cmd.startswith("flatpak:"):
        return bool(shutil.which("flatpak")) and subprocess.run(["flatpak", "info", "--system", cmd[8:]],
                                                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
    return bool(cmd and shutil.which(cmd))


class Store(Gtk.Window):
    def __init__(self, focus=None):
        super().__init__(title="App Center")
        self.set_default_size(820, 560)
        self.set_icon_name("system-software-install")
        t = C.theme()
        C.apply_css(f"""
        window {{ background: {t['bg']}; }}
        .ap-side {{ background: {t['surface']}; border-right: 1px solid {t['edge']}; }}
        .ap-h1 {{ color: {t['text']}; font-size: 20px; font-weight: 400; }}
        .ap-cat {{ color: {t['muted']}; font-size: 13px; background: transparent; border: none; box-shadow: none; padding: 6px 12px; border-radius: 8px; }}
        .ap-cat.on {{ color: {t['text']}; background: alpha({t['accent']}, 0.16); }}
        .ap-row {{ padding: 14px 6px; border-bottom: 1px solid {t['edge']}; }}
        .ap-name {{ color: {t['text']}; font-size: 14px; font-weight: 400; }}
        .ap-desc {{ color: {t['muted']}; font-size: 12px; }}
        .ap-size {{ color: {t['muted']}; font-size: 11px; }}
        .ap-get {{ background: {t['accent']}; color: {t['ink']}; border: none; border-radius: 999px; padding: 2px 18px; min-height: 26px; font-weight: 400; box-shadow: none; }}
        .ap-open {{ background: alpha({t['text']}, 0.08); color: {t['text']}; border: none; border-radius: 999px; padding: 2px 18px; min-height: 26px; box-shadow: none; }}
        .ap-note {{ color: {t['muted']}; font-size: 12px; }}
        .ap-acc {{ background: {t['card']}; border: 1px solid {t['edge']}; border-radius: 14px; padding: 14px; }}
        .ap-acc-t {{ color: {t['text']}; font-size: 15px; font-weight: 400; }}
        .ap-badge {{ color: {C.readable(t['accent'], t['bg'], 3.0, t)}; font-size: 12px; border: 1px solid alpha({t['accent']}, 0.6);
                     border-radius: 10px; padding: 1px 8px; }}
        """)
        self.connect("destroy", Gtk.main_quit)
        root = Gtk.Box()
        self.add(root)
        side = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        side.get_style_context().add_class("ap-side")
        side.set_border_width(14)
        side.set_size_request(190, -1)
        h = Gtk.Box(spacing=10)
        h.pack_start(Gtk.Image.new_from_pixbuf(C.vicon_pixbuf("Store", 22, C.icon_color())), False, False, 0)
        title = Gtk.Label(label="App Center", xalign=0)
        title.get_style_context().add_class("ap-h1")
        h.pack_start(title, False, False, 0)
        side.pack_start(h, False, False, 10)
        self.cats = {}
        for cat in ("All apps", "Essentials", "Work", "Internet", "Media", "Games", "Windows programs", "Installed", "Added by you"):
            b = Gtk.Button(label=cat)
            b.get_style_context().add_class("ap-cat")
            b.get_child().set_xalign(0)
            b.connect("clicked", lambda _b, c=cat: self.show_cat(c))
            side.pack_start(b, False, False, 0)
            self.cats[cat] = b
        web = Gtk.Button(label="+  Website as an app")
        web.get_style_context().add_class("ap-cat")
        web.get_child().set_xalign(0)
        web.connect("clicked", lambda *_: self.add_web_app())
        side.pack_end(web, False, False, 0)
        root.pack_start(side, False, False, 0)
        right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        right.set_border_width(18)
        self.note = Gtk.Label(xalign=0)
        self.note.set_line_wrap(True)
        self.note.get_style_context().add_class("ap-note")
        if "boot=live" in open("/proc/cmdline").read():
            self.note.set_text("You're running VELTHON from the USB stick: apps you add here are removed when you restart. Install VELTHON to keep them.")
        right.pack_start(self.note, False, False, 0)
        # one search across the App Center, Debian, Flathub and F-Droid
        self.search = Gtk.SearchEntry(placeholder_text="Search every app: Debian, Flathub, Snap Store, AppImage, F-Droid (Android) and Windows")
        self.search.connect("activate", lambda e: self.do_search(e.get_text().strip()))
        self.search.set_margin_bottom(10)
        right.pack_start(self.search, False, False, 0)
        sc = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
        self.list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        sc.add(self.list)
        right.pack_start(sc, True, True, 0)
        root.pack_start(right, True, True, 0)
        self.busy = set()
        self.show_all()
        self.show_cat("All apps")
        if focus in self.cats:          # velthon-store "Added by you" opens that list
            self.show_cat(focus)
        elif focus and focus.startswith("search:"):   # velthon-store search:<words>
            self.search.set_text(focus[7:])
            self.do_search(focus[7:])
        elif focus:
            for it in CATALOG:
                if it[0] == focus and not installed(it[6]):
                    self.get(it)

    def show_cat(self, cat):
        self.cat = cat
        for c, b in self.cats.items():
            (b.get_style_context().add_class if c == cat else b.get_style_context().remove_class)("on")
        for ch in self.list.get_children():
            self.list.remove(ch)
        if cat == "Added by you":
            self.show_added()
            return
        if cat == "Windows programs":
            self.show_windows()
            return
        if cat == "Installed":
            self.show_installed()
            return
        if cat == "All apps":
            self.list.pack_start(self.accounts(), False, False, 0)
        for it in CATALOG:
            if cat == "Installed" and not installed(it[6]):
                continue
            if cat not in ("All apps", "Installed") and it[3] != cat:
                continue
            self.list.pack_start(self.row(it), False, False, 0)
        self.list.show_all()

    # ---------------------------------------------------------- search everywhere
    def do_search(self, q):
        if not q:
            self.show_cat(self.cat)
            return
        for ch in self.list.get_children():
            self.list.remove(ch)
        for c, b in self.cats.items():
            b.get_style_context().remove_class("on")
        ql = q.lower()
        mine = [it for it in CATALOG if ql in (it[1] + " " + it[2] + " " + ORIGIN.get(it[0], ("",))[0]).lower()]
        for it in mine:
            self.list.pack_start(self.row(it), False, False, 0)
        wait = Gtk.Label(label=f"Searching Debian, Flathub, Snap Store, AppImageHub, F-Droid and Windows programs for “{q}”…", xalign=0)
        wait.get_style_context().add_class("ap-note")
        self.list.pack_start(wait, False, False, 10)
        self.list.show_all()

        def work():
            from velthon import catalog
            res, err = catalog.search(q)
            GLib.idle_add(self.show_results, q, res, err, wait)
        threading.Thread(target=work, daemon=True).start()

    def show_results(self, q, res, err, wait):
        if self.search.get_text().strip() != q:
            return False
        from velthon import official
        entry = official.lookup(q)
        # the maker's own versions first (store-verified publishers), then everything else
        for r in res:
            r["official"] = official.is_official(r, entry) and (not entry or official.same_app(r, entry))
            r["unofficial"] = bool(entry) and official.same_app(r, entry) and not r["official"]
        res.sort(key=lambda r: (not r["official"], r["unofficial"]))
        wait.set_text(f"{len(res)} more from Debian, Flathub, Snap Store, AppImageHub, F-Droid and Windows programs" + (f"  ·  couldn't reach {', '.join(e.split(':')[0] for e in err)}" if err else ""))
        if entry:
            card = self.official_card(entry, [r for r in res if r["official"]])
            self.list.pack_start(card, False, False, 0)
            self.list.reorder_child(card, 0)
        for r in res:
            self.list.pack_start(self.result_row(r), False, False, 0)
        self.list.show_all()
        return False

    def official_card(self, entry, verified):
        """The real app first: who makes it, and the official ways to have it here (its website as an app, the
        Android app from Google Play, or the maker's own Linux app when a store has checked the publisher)."""
        name, maker, web, play = entry
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        box.get_style_context().add_class("ap-acc")
        head = Gtk.Box(spacing=8)
        head.pack_start(Gtk.Image.new_from_pixbuf(C.vicon_pixbuf("Store", 26, C.icon_color())), False, False, 0)
        t = Gtk.Label(label=name, xalign=0)
        t.get_style_context().add_class("ap-acc-t")
        head.pack_start(t, False, False, 0)
        badge = Gtk.Label(label="\u2713 Official · by " + maker)
        badge.get_style_context().add_class("ap-badge")
        head.pack_start(badge, False, False, 6)
        box.pack_start(head, False, False, 0)
        ways = []
        if verified:
            ways.append(f"{maker}'s own app for this laptop ({verified[0]['source'].replace('Snap', 'Snap Store')})")
        ways.append("the official website in its own window")
        if play:
            ways.append("the Android app from Google Play")
        d = Gtk.Label(label="Get the real one: " + ", or ".join(ways) + ". Apps below marked “Unofficial” are made by "
                      "other people.", xalign=0)
        d.set_line_wrap(True)
        d.get_style_context().add_class("ap-desc")
        box.pack_start(d, False, False, 0)
        row = Gtk.Box(spacing=8)
        if verified:
            b = self.pill("Get the app", lambda: None, True)
            b.connect("clicked", lambda btn, r=verified[0]: self.get_result(r, btn))
            row.pack_start(b, False, False, 0)
        row.pack_start(self.pill("Use the website as an app", lambda: self.official_web(name, web), not verified), False, False, 0)
        if play:
            row.pack_start(self.pill("Get from Google Play", lambda: self.official_play(name, play), False), False, False, 0)
        box.pack_start(row, False, False, 0)
        return box

    def official_web(self, name, url):
        p = subprocess.run(["velthon-install-app", "--webapp", name, url], capture_output=True, text=True)
        subprocess.Popen(["notify-send", "-a", "App Center", name,
                          f"{name} is in All Apps. Right-click it to keep it in the Dock." if p.returncode == 0
                          else f"{name} couldn't be added. Check the internet connection and try again."])
        if p.returncode == 0:
            key = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
            d = os.path.expanduser(f"~/.local/share/applications/velthon-web-{key}.desktop")
            if os.path.exists(d):
                from gi.repository import Gio
                a = Gio.DesktopAppInfo.new_from_filename(d)
                if a:
                    C.launch(a)

    def official_play(self, name, pkg):
        if self.gplay_state() == "play":
            # straight to the app's page inside Google Play on this laptop
            subprocess.Popen(["sh", "-c", "waydroid status | grep -q 'Session:.*RUNNING' || { waydroid session start & sleep 12; }; "
                              f"waydroid shell -- am start -a android.intent.action.VIEW -d 'market://details?id={pkg}' "
                              "|| waydroid app launch com.android.vending"], start_new_session=True)
            subprocess.Popen(["notify-send", "-a", "App Center", name, "Opening it in Google Play. Tap Install."])
        else:
            self.web_store("Google Play", f"play.google.com/store/apps/details?id={pkg}")

    def result_row(self, r):
        row = Gtk.Box(spacing=14)
        row.get_style_context().add_class("ap-row")
        vicon = {"Debian": "Install", "Flathub": "Store", "F-Droid": "Android", "Windows": "Spaces", "Snap": "Store", "AppImage": "Download"}.get(r["source"], "Store")
        ic = Gtk.Image.new_from_pixbuf(C.vicon_pixbuf(vicon, 32, C.icon_color()))
        ic.set_valign(Gtk.Align.START)
        row.pack_start(ic, False, False, 0)
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        n = Gtk.Label(label=r["name"], xalign=0)
        n.get_style_context().add_class("ap-name")
        d = Gtk.Label(label=r.get("summary", ""), xalign=0)
        d.set_line_wrap(True)
        d.set_max_width_chars(60)
        d.get_style_context().add_class("ap-desc")
        where = {"Snap": "Snap Store (Ubuntu)", "AppImage": "AppImageHub", "Windows": "Windows program"}.get(r["source"], r["source"])
        tag = "\u2713 Official  ·  " if r.get("official") else ("Unofficial  ·  " if r.get("unofficial") else "")
        o = Gtk.Label(label=f"{tag}from {where}  ·  by {r['maker']}  ·  {r['licence']}", xalign=0)
        o.set_ellipsize(Pango.EllipsizeMode.END)
        o.get_style_context().add_class("ap-size")
        for w in (n, d, o):
            v.pack_start(w, False, False, 0)
        row.pack_start(v, True, True, 0)
        b = Gtk.Button(label="Get")
        b.get_style_context().add_class("ap-get")
        b.set_valign(Gtk.Align.CENTER)
        b.connect("clicked", lambda btn: self.get_result(r, btn))
        row.pack_end(b, False, False, 0)
        return row

    def get_result(self, r, btn):
        btn.set_sensitive(False)
        btn.set_label("Getting…")

        def work():
            from velthon import catalog
            try:
                ok, msg = catalog.install(r["source"], r["id"])
            except Exception as e:
                ok, msg = False, str(e)
            GLib.idle_add(done, ok, msg)

        def done(ok, msg):
            btn.set_label("Added" if ok else "Try again")
            btn.set_sensitive(not ok)
            subprocess.Popen(["notify-send", "-a", "App Center", r["name"] + (" is ready" if ok else " didn't install"),
                              "Find it in All Apps." if ok else msg])
            return False
        threading.Thread(target=work, daemon=True).start()

    # ---------------------------------------------------------- apps added from files and websites
    def show_added(self):
        try:
            items = json.loads(subprocess.run(["velthon-install-app", "--list"], capture_output=True, text=True).stdout or "[]")
        except Exception:
            items = []
        if not items:
            lab = Gtk.Label(label="Apps you install by double-clicking a file (.exe, .apk, .deb, Flatpak, AppImage) and websites "
                                  "you add as apps show up here, so you can remove them again.", xalign=0)
            lab.set_line_wrap(True)
            lab.get_style_context().add_class("ap-note")
            self.list.pack_start(lab, False, False, 12)
        kinds = {"windows": ("Windows program", "Spaces"), "android": ("Android app", "Android"), "deb": ("Linux package", "Install"),
                 "flatpak": ("Flatpak app", "Store"), "appimage": ("AppImage app", "Store"), "web": ("Website app", "Browser")}
        for e in items:
            what, vicon = kinds.get(e.get("kind"), ("App", "Store"))
            r = Gtk.Box(spacing=14)
            r.get_style_context().add_class("ap-row")
            r.pack_start(Gtk.Image.new_from_pixbuf(C.vicon_pixbuf(vicon if vicon in C.VICONS else "Store", 32, C.icon_color())), False, False, 0)
            v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            n = Gtk.Label(label=e.get("name", "App"), xalign=0)
            n.get_style_context().add_class("ap-name")
            d = Gtk.Label(label=f"{what}  ·  added {e.get('added', '')}", xalign=0)
            d.get_style_context().add_class("ap-desc")
            v.pack_start(n, False, False, 0)
            v.pack_start(d, False, False, 0)
            r.pack_start(v, True, True, 0)
            if e.get("kind") in ("windows", "android"):
                hint = Gtk.Label(label="Uninstall from All Apps" if e["kind"] == "android" else "Use its own uninstaller")
                hint.get_style_context().add_class("ap-size")
                r.pack_end(hint, False, False, 0)
            else:
                b = Gtk.Button(label="Remove")
                b.get_style_context().add_class("ap-open")
                b.set_valign(Gtk.Align.CENTER)
                b.connect("clicked", lambda *_, k=e["key"]: self.remove_added(k))
                r.pack_end(b, False, False, 0)
            self.list.pack_start(r, False, False, 0)
        self.list.show_all()

    def show_installed(self):
        """Every app you added, from anywhere, with Uninstall (VELTHON's own apps can be hidden, not removed)."""
        from velthon import uninstall
        head = Gtk.Label(label="Apps you added: from here, Flathub, Google Play, Windows programs, website apps and files "
                               "you opened. Uninstall removes one; you can also right-click any app in All Apps or the Dock.",
                         xalign=0)
        head.set_line_wrap(True)
        head.get_style_context().add_class("ap-note")
        self.list.pack_start(head, False, False, 8)
        rows = []
        for a in sorted(C.all_apps(include_hidden=True), key=lambda x: x.get_display_name().lower()):
            h = uninstall.how(a)
            if h:
                rows.append((a, h))
        if not rows:
            lab = Gtk.Label(label="Nothing added yet. Apps you install show up here.", xalign=0)
            lab.get_style_context().add_class("ap-note")
            self.list.pack_start(lab, False, False, 12)
        for a, h in rows:
            r = Gtk.Box(spacing=14)
            r.get_style_context().add_class("ap-row")
            r.pack_start(Gtk.Image.new_from_pixbuf(C.icon(a, 32)), False, False, 0)
            v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            n = Gtk.Label(label=a.get_display_name(), xalign=0)
            n.get_style_context().add_class("ap-name")
            d = Gtk.Label(label=h[2][:1].upper() + h[2][1:], xalign=0)
            d.get_style_context().add_class("ap-desc")
            v.pack_start(n, False, False, 0)
            v.pack_start(d, False, False, 0)
            r.pack_start(v, True, True, 0)
            op = Gtk.Button(label="Open")
            op.get_style_context().add_class("ap-open")
            op.set_valign(Gtk.Align.CENTER)
            op.connect("clicked", lambda *_, a=a: C.launch(a))
            un = Gtk.Button(label="Uninstall")
            un.get_style_context().add_class("ap-open")
            un.set_valign(Gtk.Align.CENTER)
            un.connect("clicked", lambda *_, a=a: uninstall.confirm(self, a, lambda ok, msg: (self.show_cat("Installed"), False)[1]))
            r.pack_end(un, False, False, 0)
            r.pack_end(op, False, False, 0)
            self.list.pack_start(r, False, False, 0)
        self.list.show_all()

    def remove_added(self, key):
        subprocess.run(["velthon-install-app", "--remove", key])
        self.show_cat("Added by you")

    # ---------------------------------------------------------- Google Play and Microsoft
    MS_APPS = (("Outlook", "outlook.office.com/mail"), ("Word", "www.office.com/launch/word"),
               ("Excel", "www.office.com/launch/excel"), ("PowerPoint", "www.office.com/launch/powerpoint"),
               ("OneDrive", "onedrive.live.com"), ("Teams", "teams.microsoft.com"))

    def gplay_state(self):
        """'none' (Android not added), 'android' (Android without Google Play) or 'play'."""
        if not shutil.which("waydroid") or not os.path.isdir("/var/lib/waydroid/images"):
            return "none"
        try:
            cfg = open("/var/lib/waydroid/waydroid.cfg").read().lower()
        except OSError:
            cfg = ""
        return "play" if "gapps" in cfg else "android"

    def accounts(self):
        box = Gtk.Box(spacing=12, homogeneous=True)
        box.set_margin_bottom(12)
        live = "boot=live" in open("/proc/cmdline").read()
        # Google Play
        g = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        g.get_style_context().add_class("ap-acc")
        head = Gtk.Box(spacing=8)
        head.pack_start(Gtk.Image.new_from_pixbuf(C.vicon_pixbuf("Android", 22, C.icon_color())), False, False, 0)
        lab = Gtk.Label(label="Google Play", xalign=0)
        lab.get_style_context().add_class("ap-acc-t")
        head.pack_start(lab, False, False, 0)
        g.pack_start(head, False, False, 0)
        st = self.gplay_state()
        txt = {"none": "Get Android apps from Google Play: VELTHON adds Android with Google Play (about 2 GB), then you "
                       "sign in with your Google account inside Play.",
               "android": "Android apps are on, without Google Play. Add Google Play to sign in with your Google account.",
               "play": "Sign in with your Google account in Google Play. If Play says this device isn't certified, "
                       "register this laptop once (button below), then restart Android."}[st]
        d = Gtk.Label(label=txt, xalign=0)
        d.set_line_wrap(True)
        d.get_style_context().add_class("ap-desc")
        g.pack_start(d, False, False, 0)
        row = Gtk.Box(spacing=8)
        if live:
            d.set_text("Install VELTHON on the laptop first: Google Play needs about 2 GB of space.")
        elif st == "play":
            row.pack_start(self.pill("Open Google Play", self.open_play, True), False, False, 0)
            row.pack_start(self.pill("Register this laptop", self.register_play, False), False, False, 0)
        else:
            row.pack_start(self.pill("Set up Google Play", self.setup_play, True), False, False, 0)
        row.pack_start(self.pill("Browse Google Play", lambda: self.web_store("Google Play", "play.google.com/store/apps"), False), False, False, 0)
        g.pack_start(row, False, False, 0)
        box.pack_start(g, True, True, 0)
        # Microsoft
        m = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        m.get_style_context().add_class("ap-acc")
        head = Gtk.Box(spacing=8)
        head.pack_start(Gtk.Image.new_from_pixbuf(C.vicon_pixbuf("Document", 22, C.icon_color())), False, False, 0)
        lab = Gtk.Label(label="Microsoft 365", xalign=0)
        lab.get_style_context().add_class("ap-acc-t")
        head.pack_start(lab, False, False, 0)
        m.pack_start(head, False, False, 0)
        have = os.path.exists(os.path.expanduser("~/.local/share/applications/velthon-web-outlook.desktop"))
        d = Gtk.Label(label="Your Microsoft account gives you Outlook, Word, Excel, PowerPoint, OneDrive and Teams as apps. "
                            "The Microsoft Store itself installs only on Windows: browse it here and, for any app you open, "
                            "VELTHON offers the official version that runs on this laptop.", xalign=0)
        d.set_line_wrap(True)
        d.get_style_context().add_class("ap-desc")
        m.pack_start(d, False, False, 0)
        row = Gtk.Box(spacing=8)
        if have:
            # the apps themselves, one click each (they also are in All Apps)
            for name, _u in self.MS_APPS:
                row.pack_start(self.pill(name, lambda k=name.lower(): self.open_ms(k), False), False, False, 0)
            m.pack_start(row, False, False, 0)
            row = Gtk.Box(spacing=8)
            row.pack_start(self.pill("Sign in again", self.setup_ms, False), False, False, 0)
        else:
            row.pack_start(self.pill("Sign in and add the apps", self.setup_ms, True), False, False, 0)
        row.pack_start(self.pill("Windows programs", lambda: self.show_cat("Windows programs"), False), False, False, 0)
        row.pack_start(self.pill("Find apps in the Microsoft Store", lambda: self.web_store("Microsoft Store", "apps.microsoft.com/home"), False), False, False, 0)
        m.pack_start(row, False, False, 0)
        box.pack_start(m, True, True, 0)
        return box

    # popular Windows programs from Microsoft's open winget catalogue (installers from each publisher, run with Wine)
    WIN_POPULAR = ("Notepad++.Notepad++", "7zip.7zip", "IrfanSkiljan.IrfanView", "VideoLAN.VLC", "Audacity.Audacity",
                   "GIMP.GIMP", "Inkscape.Inkscape", "Mozilla.Firefox", "Zoom.Zoom", "SumatraPDF.SumatraPDF",
                   "WinMerge.WinMerge", "Greenshot.Greenshot", "PDFsam.PDFsam", "KeePassXCTeam.KeePassXC", "Foxit.FoxitReader")

    def show_windows(self):
        head = Gtk.Label(label="Windows programs run with Windows apps (Wine). These come from Microsoft's open program "
                               "catalogue (winget) and each publisher's own download. Search above to find thousands more. "
                               "Microsoft Store apps need Windows itself and can't be added.", xalign=0)
        head.set_line_wrap(True)
        head.get_style_context().add_class("ap-note")
        self.list.pack_start(head, False, False, 8)
        if not installed("wine"):
            it = next(i for i in CATALOG if i[0] == "windows")
            self.list.pack_start(self.row(it), False, False, 0)
        wait = Gtk.Label(label="Loading popular Windows programs…", xalign=0)
        wait.get_style_context().add_class("ap-note")
        self.list.pack_start(wait, False, False, 6)
        self.list.show_all()

        def work():
            res = []
            try:
                from velthon import catalog
                for pid in self.WIN_POPULAR:
                    res += [r for r in catalog.windows(pid, 20) if r["id"] == pid][:1]
                err = None
            except Exception as e:
                err = C.friendly_error(str(e), "windows catalogue")
            GLib.idle_add(done, res, err)

        def done(res, err):
            if self.cat != "Windows programs":
                return False
            wait.set_text(err or f"{len(res)} popular Windows programs")
            for r in res:
                self.list.pack_start(self.result_row(r), False, False, 0)
            self.list.show_all()
            return False
        threading.Thread(target=work, daemon=True).start()

    def web_store(self, name, url):
        """The store's own web pages in a VELTHON window of its own (its name and icon in the title and the Dock),
        signed in with your Google or Microsoft account in the browser."""
        key = name.lower().replace(" ", "-")
        d = os.path.expanduser(f"~/.local/share/applications/velthon-web-{key}.desktop")
        subprocess.run(["velthon-install-app", "--webapp", name, url], capture_output=True, text=True)
        from gi.repository import Gio
        a = Gio.DesktopAppInfo.new_from_filename(d) if os.path.exists(d) else None
        if a:
            C.launch(a)      # also opens VELTHON's bar for the store (Get on VELTHON)
            return
        tip = ("Install sends the app to this laptop's Android once you've set up Google Play and signed in with the same "
               "Google account (pick “VELTHON” as the device)." if name == "Google Play" else
               "Browse and read about apps here. Microsoft Store apps install only on Windows: for one you want, search "
               "its name in App Center › Windows programs.")
        subprocess.Popen(["notify-send", "-a", "App Center", name, tip])

    def pill(self, label, fn, primary):
        b = Gtk.Button(label=label)
        b.get_style_context().add_class("ap-get" if primary else "ap-open")
        b.connect("clicked", lambda *_: fn())
        return b

    def setup_play(self):
        if not shutil.which("waydroid"):
            it = next(i for i in CATALOG if i[0] == "android")
            self.after_android = True
            self.get(it)
            return
        C.run("velthon-android", "--gapps")

    def open_play(self):
        subprocess.Popen(["sh", "-c", "waydroid status | grep -q 'Session:.*RUNNING' || { waydroid session start & sleep 12; }; "
                          "waydroid app launch com.android.vending"], start_new_session=True)
        subprocess.Popen(["notify-send", "-a", "App Center", "Opening Google Play", "The first start takes a minute."])

    def register_play(self):
        C.run("velthon-android", "register")      # reads the laptop's Google number and walks through the steps

    def setup_ms(self):
        # (re)made each time, so they always open in the browser you signed in with (Chrome, Chromium or Firefox)
        for name, url in self.MS_APPS:
            subprocess.run(["velthon-install-app", "--webapp", name, url], capture_output=True, text=True)
        self.open_ms("outlook")
        subprocess.Popen(["notify-send", "-a", "App Center", "Microsoft 365 is ready",
                          "Sign in once in the Outlook window. Then Word, Excel, PowerPoint, OneDrive and Teams open "
                          "signed in, from here or from All Apps."])
        self.show_cat(self.cat)

    def open_ms(self, key):
        d = os.path.expanduser(f"~/.local/share/applications/velthon-web-{key}.desktop")
        if os.path.exists(d):
            from gi.repository import Gio
            a = Gio.DesktopAppInfo.new_from_filename(d)
            if a:
                C.launch(a)

    def add_web_app(self):
        d = Gtk.Dialog(title="Website as an app", transient_for=self, modal=True)
        d.add_button("Cancel", Gtk.ResponseType.CANCEL)
        d.add_button("Add", Gtk.ResponseType.OK)
        box = d.get_content_area()
        box.set_spacing(8)
        box.set_border_width(14)
        name, url = Gtk.Entry(placeholder_text="Name, for example Outlook"), Gtk.Entry(placeholder_text="Address, for example outlook.office.com")
        tip = Gtk.Label(label="It opens in its own window and shows up in All Apps and the Dock.", xalign=0)
        tip.get_style_context().add_class("ap-note")
        for w in (name, url, tip):
            box.pack_start(w, False, False, 0)
        d.show_all()
        ok = d.run() == Gtk.ResponseType.OK
        n, u = name.get_text().strip(), url.get_text().strip()
        d.destroy()
        if ok and n and u:
            p = subprocess.run(["velthon-install-app", "--webapp", n, u], capture_output=True, text=True)
            subprocess.Popen(["notify-send", "-a", "App Center", n, (p.stdout.strip() or "Added to All Apps.")])
            self.show_cat("Added by you")

    def row(self, it):
        aid, name, desc, _cat, size, vicon, cmd, run = it
        r = Gtk.Box(spacing=14)
        r.get_style_context().add_class("ap-row")
        ic = Gtk.Image.new_from_pixbuf(C.vicon_pixbuf(vicon, 32, C.icon_color()))
        ic.set_valign(Gtk.Align.START)
        r.pack_start(ic, False, False, 0)
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        n = Gtk.Label(label=name, xalign=0)
        n.get_style_context().add_class("ap-name")
        d = Gtk.Label(label=desc, xalign=0)
        d.set_line_wrap(True)
        d.set_max_width_chars(60)
        d.get_style_context().add_class("ap-desc")
        app, maker, lic, src = ORIGIN.get(aid, (name, "its authors", "see its licence", "Debian"))
        o = Gtk.Label(label=f"{app} by {maker}  ·  {lic}", xalign=0)
        o.set_line_wrap(True)
        o.set_max_width_chars(70)
        o.set_text(f"{app} by {maker}  ·  {lic}")
        o.get_style_context().add_class("ap-size")
        z = Gtk.Label(label=f"{size}  ·  from {src.split(',')[0].split(';')[0]}", xalign=0)
        z.get_style_context().add_class("ap-size")
        for w in (n, d, o, z):
            v.pack_start(w, False, False, 0)
        r.pack_start(v, True, True, 0)
        if aid in self.busy:
            sp = Gtk.Spinner()
            sp.start()
            r.pack_end(sp, False, False, 0)
        elif aid == "android" or installed(cmd):
            b = Gtk.Button(label="Open")
            b.get_style_context().add_class("ap-open")
            b.set_valign(Gtk.Align.CENTER)
            b.connect("clicked", lambda *_: subprocess.Popen(run, shell=True))
            r.pack_end(b, False, False, 0)
        else:
            b = Gtk.Button(label="Get")
            b.get_style_context().add_class("ap-get")
            b.set_valign(Gtk.Align.CENTER)
            b.connect("clicked", lambda *_: self.get(it))
            r.pack_end(b, False, False, 0)
        return r

    def get(self, it):
        aid, name = it[0], it[1]
        self.busy.add(aid)
        self.show_cat(self.cat)

        def work():
            try:
                p = subprocess.run(["pkexec", "/usr/lib/velthon/velthon-admin", "install", aid], capture_output=True, text=True, timeout=7200)
                ok, out = p.returncode == 0, (p.stdout + p.stderr)[-300:]
            except Exception as e:
                ok, out = False, str(e)
            GLib.idle_add(self.done, aid, name, ok, out)
        threading.Thread(target=work, daemon=True).start()

    def done(self, aid, name, ok, out):
        self.busy.discard(aid)
        if aid == "android" and ok and getattr(self, "after_android", False):
            self.after_android = False
            C.run("velthon-android", "--gapps")          # Google Play straight after Android is added
        subprocess.Popen(["notify-send", "-a", "App Center", name + (" is ready" if ok else " didn't install"),
                          "Find it in All Apps." if ok else C.friendly_error(out, name)])
        self.show_cat(self.cat)
        return False


def main():
    focus = sys.argv[1] if len(sys.argv) > 1 else None
    lock = C.single_instance("store", focus if focus and focus.startswith("search:") else "toggle")
    if not lock:
        return
    store = Store(focus)

    def message(msg):          # a second "velthon-store search:<words>" (Get on VELTHON) searches this window
        if msg.startswith("search:"):
            store.search.set_text(msg[7:])
            store.do_search(msg[7:])
        store.present()
    C.on_message(lock, message)
    Gtk.main()


if __name__ == "__main__":
    main()
