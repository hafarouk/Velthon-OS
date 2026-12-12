"""VELTHON Installer — one place that opens every kind of app file on double-click.

  velthon-install-app <file>          show what it is, warn, install it, add it to All Apps
  velthon-install-app --list          the apps added this way (JSON), for the App Center's "Added by you"
  velthon-install-app --remove <key>  take one of them off again

Windows (.exe .msi) · Android (.apk, .xapk with one app inside) · Linux (.deb, .flatpak, .flatpakref, AppImage)
Not supported, with a clear message: .rpm (Fedora/openSUSE packages) and .snap (Ubuntu's store).
Everything added is recorded in ~/.local/share/velthon/installed.json so the App Center can remove it again."""
import configparser
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk, Pango  # noqa: E402

sys.path.insert(0, "/usr/lib/velthon")
from velthon import common as C  # noqa: E402
from velthon import trust  # noqa: E402

GLib.set_prgname("velthon-installer")
RECORD = os.path.expanduser("~/.local/share/velthon/installed.json")
APPS_DIR = os.path.expanduser("~/Applications")
DESKTOP_DIR = os.path.expanduser("~/.local/share/applications")

KINDS = {   # extension: (kind, what it is, risk)
    ".exe": ("windows", "Windows program", "Windows programs run through Wine and can read and change the files in your Home folder."),
    ".msi": ("windows", "Windows installer", "Windows programs run through Wine and can read and change the files in your Home folder."),
    ".apk": ("android", "Android app", "Android apps run in their own space, but can ask for your files, camera and microphone."),
    ".xapk": ("android", "Android app (XAPK)", "Android apps run in their own space, but can ask for your files, camera and microphone."),
    ".deb": ("deb", "Linux package (Debian)", "A package installs into the whole system with administrator rights. Only install packages from makers you trust."),
    ".flatpak": ("flatpak", "Linux app (Flatpak)", "Flatpak apps run in a sandbox and ask before using most of your files."),
    ".flatpakref": ("flatpak", "Linux app (Flatpak, from the internet)", "Flatpak apps run in a sandbox and ask before using most of your files."),
    ".appimage": ("appimage", "Linux app (AppImage)", "AppImage apps are not sandboxed: they can read and change the files in your Home folder."),
    ".rpm": ("rpm", "Linux package for Fedora or openSUSE", ""),
    ".snap": ("snap", "Linux app from Ubuntu's Snap Store", ""),
}


def kind_of(path):
    ext = os.path.splitext(path)[1].lower()
    return KINDS.get(ext, (None, "Unknown file", ""))


def human(n):
    for u in ("bytes", "KB", "MB", "GB"):
        if n < 1024 or u == "GB":
            return f"{n:.0f} {u}" if u == "bytes" else f"{n:.1f} {u}"
        n /= 1024


def load():
    try:
        return json.load(open(RECORD))
    except Exception:
        return []


def record(entry):
    items = [e for e in load() if e.get("key") != entry["key"]]
    items.append({**entry, "added": time.strftime("%Y-%m-%d")})
    os.makedirs(os.path.dirname(RECORD), exist_ok=True)
    with open(RECORD + ".tmp", "w") as f:
        json.dump(items, f, indent=2)
    os.replace(RECORD + ".tmp", RECORD)


def forget(key):
    items = [e for e in load() if e.get("key") != key]
    with open(RECORD + ".tmp", "w") as f:
        json.dump(items, f, indent=2)
    os.replace(RECORD + ".tmp", RECORD)


# ------------------------------------------------------------------ what's inside each kind of file
def details(path, kind):
    """(name, publisher or None, version or None) without running anything from the file."""
    base = re.sub(r"\.(exe|msi|apk|xapk|deb|flatpak|flatpakref|appimage|rpm|snap)$", "", os.path.basename(path), flags=re.I)
    name, pub, ver = base, None, None
    try:
        if kind == "deb":
            out = subprocess.run(["dpkg-deb", "-f", path, "Package", "Version", "Maintainer", "Description"],
                                 capture_output=True, text=True, timeout=20).stdout
            f = dict(re.findall(r"^(\w+): (.*)$", out, re.M))
            name = f.get("Description", f.get("Package", base)).split("\n")[0][:60] + f"  ({f.get('Package', '')})"
            pub, ver = f.get("Maintainer"), f.get("Version")
        elif kind == "flatpak" and path.lower().endswith(".flatpakref"):
            cp = configparser.ConfigParser()
            cp.read(path)
            s = cp["Flatpak Ref"] if "Flatpak Ref" in cp else {}
            name = s.get("Title") or s.get("Name") or base
            pub = s.get("Url", "").split("/")[2] if "://" in s.get("Url", "") else None
        elif path.lower().endswith(".xapk"):
            with zipfile.ZipFile(path) as z:
                m = json.loads(z.read("manifest.json"))
            name, ver, pub = m.get("name", base), m.get("version_name"), m.get("package_name")
    except Exception:
        pass
    return name, pub, ver


# ------------------------------------------------------------------ installing
def install_windows(path):
    subprocess.Popen(["velthon-exe", path])
    record({"key": "windows:" + path, "kind": "windows", "name": os.path.basename(path), "file": path})
    return True, "Opening it with Windows apps. Its installer takes it from here."


def install_android(path):
    apk = path
    if path.lower().endswith(".xapk"):
        with zipfile.ZipFile(path) as z:
            apks = [n for n in z.namelist() if n.lower().endswith(".apk")]
            if len(apks) != 1:
                return False, ("This XAPK holds an app in several parts. Android apps on VELTHON can't install those yet; "
                               "get the app from an app store inside Android instead.")
            tmp = tempfile.mkdtemp(prefix="velthon-xapk-")
            apk = z.extract(apks[0], tmp)
    subprocess.Popen(["python3", "/usr/lib/velthon/velthon/android.py", "apk", apk])
    record({"key": "android:" + os.path.basename(path), "kind": "android", "name": os.path.basename(path), "file": path})
    return True, "Installing it in Android apps. It appears in All Apps when it's ready."


def install_deb(path):
    p = subprocess.run(["pkexec", "/usr/lib/velthon/velthon-admin", "deb-install", os.path.abspath(path)],
                       capture_output=True, text=True, timeout=3600)
    m = re.search(r"INSTALLED (\S+)", p.stdout)
    if p.returncode != 0 or not m:
        tail = (p.stdout + p.stderr).strip().splitlines()[-1:] or ["cancelled"]
        return False, "It wasn't installed: " + tail[0]
    if m.group(1) == "velthon-update":
        return True, "The VELTHON update is installing in the background. You'll get a message when it's done."
    record({"key": "deb:" + m.group(1), "kind": "deb", "name": m.group(1), "package": m.group(1)})
    return True, f"{m.group(1)} is installed."


def install_flatpak(path):
    if not shutil.which("flatpak"):
        return False, "Linux apps from Flathub aren't set up on this PC yet."
    subprocess.run(["flatpak", "remote-add", "--user", "--if-not-exists", "flathub",
                    "https://dl.flathub.org/repo/flathub.flatpakrepo"], capture_output=True)
    before = set(flatpak_apps())
    flag = "--from" if path.lower().endswith(".flatpakref") else "--bundle"
    p = subprocess.run(["flatpak", "install", "--user", "-y", "--noninteractive", flag, path], capture_output=True, text=True)
    new = [a for a in flatpak_apps() if a not in before]
    if p.returncode != 0 and not new:
        return False, "It wasn't installed. " + C.friendly_error(p.stderr or p.stdout, "install")
    for a in new or []:
        record({"key": "flatpak:" + a, "kind": "flatpak", "name": a, "app": a})
    return True, "Installed. It's in All Apps."


def flatpak_apps():
    out = subprocess.run(["flatpak", "list", "--user", "--app", "--columns=application"], capture_output=True, text=True).stdout
    return [line.strip() for line in out.splitlines() if line.strip()]


def install_appimage(path):
    """Keep it in ~/Applications, make it runnable, and add it to All Apps with its own name and icon."""
    os.makedirs(APPS_DIR, exist_ok=True)
    dest = os.path.join(APPS_DIR, os.path.basename(path))
    if os.path.abspath(path) != os.path.abspath(dest):
        shutil.copy2(path, dest)
    os.chmod(dest, 0o755)
    key = re.sub(r"[^a-z0-9]+", "-", os.path.basename(dest).lower()).strip("-")
    name, icon = re.sub(r"[-_.]*(x86_64|amd64|v?\d[\w.]*)*\.appimage$", "", os.path.basename(dest), flags=re.I) or "App", "application-x-executable"
    tmp = tempfile.mkdtemp(prefix="velthon-appimage-")
    try:   # the AppImage's own name and icon (the user has just said yes to running it)
        subprocess.run([dest, "--appimage-extract", "*.desktop"], cwd=tmp, capture_output=True, timeout=60)
        subprocess.run([dest, "--appimage-extract", ".DirIcon"], cwd=tmp, capture_output=True, timeout=60)
        root = os.path.join(tmp, "squashfs-root")
        for f in os.listdir(root) if os.path.isdir(root) else []:
            if f.endswith(".desktop"):
                cp = configparser.ConfigParser(interpolation=None, strict=False)
                cp.read(os.path.join(root, f))
                name = cp.get("Desktop Entry", "Name", fallback=name)
        di = os.path.join(root, ".DirIcon")
        if os.path.exists(di):
            icons = os.path.expanduser("~/.local/share/icons")
            os.makedirs(icons, exist_ok=True)
            icon = os.path.join(icons, f"appimage-{key}.png")
            shutil.copyfile(os.path.realpath(di), icon)
    except Exception:
        pass
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(DESKTOP_DIR, exist_ok=True)
    desk = os.path.join(DESKTOP_DIR, f"appimage-{key}.desktop")
    with open(desk, "w") as f:
        f.write(f"[Desktop Entry]\nType=Application\nName={name}\nExec=\"{dest}\" %U\nIcon={icon}\n"
                f"Categories=Utility;\nComment=AppImage app\nX-Velthon-Installed=appimage\n")
    record({"key": "appimage:" + key, "kind": "appimage", "name": name, "file": dest, "desktop": desk})
    return True, f"{name} is in All Apps."


def add_web_app(name, url):
    """A website in its own window, like a Chromebook web app: Chromium's app mode, or a Firefox window if Chromium isn't added."""
    if not re.match(r"^https?://", url):
        url = "https://" + url
    if not re.match(r"^https://[A-Za-z0-9.-]+(:\d+)?(/[^\s\"'`$\\]*)?$", url):
        return False, "That doesn't look like a website address."
    key = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "web"
    # the browser you use: Google Chrome, then Chromium, then Firefox (your sign-ins live in that browser)
    flat = [os.path.expanduser("~/.local/share/flatpak/exports/bin/com.google.Chrome"), "/var/lib/flatpak/exports/bin/com.google.Chrome"]
    chrome = shutil.which("google-chrome") or shutil.which("google-chrome-stable") or next((f for f in flat if os.path.exists(f)), None)
    if chrome:
        exe = chrome if "/flatpak/" in chrome else os.path.basename(chrome)
        browser = f'{exe} --app="{url}" --class=velthon-web-{key} --password-store=basic'
    elif shutil.which("chromium"):
        browser = f'chromium --app="{url}" --class=velthon-web-{key}'
    else:
        browser = f'firefox-esr --new-window "{url}"'
    safe = re.sub(r"[\n\r=\[\]]", " ", name)[:60]
    os.makedirs(DESKTOP_DIR, exist_ok=True)
    desk = os.path.join(DESKTOP_DIR, f"velthon-web-{key}.desktop")
    with open(desk, "w") as f:
        f.write(f"[Desktop Entry]\nType=Application\nName={safe}\nComment={url}\nExec={browser}\nIcon=web-browser\n"
                f"Categories=Network;WebBrowser;\nStartupWMClass=velthon-web-{key}\nX-Velthon-Installed=web\n")
    record({"key": "web:" + key, "kind": "web", "name": safe, "url": url, "desktop": desk})
    return True, f"{safe} is in All Apps."


def install(path):
    kind = kind_of(path)[0]
    return {"windows": install_windows, "android": install_android, "deb": install_deb,
            "flatpak": install_flatpak, "appimage": install_appimage}[kind](path)


def remove(key):
    e = next((x for x in load() if x.get("key") == key), None)
    if not e:
        return False, "Not found."
    k = e["kind"]
    if k == "deb":
        p = subprocess.run(["pkexec", "/usr/lib/velthon/velthon-admin", "deb-remove", e["package"]], capture_output=True, text=True)
        if p.returncode != 0:
            return False, "It wasn't removed."
    elif k == "flatpak":
        subprocess.run(["flatpak", "uninstall", "--user", "-y", "--noninteractive", e["app"]], capture_output=True)
    elif k == "web":
        if e.get("desktop") and os.path.exists(e["desktop"]):
            os.remove(e["desktop"])
    elif k == "appimage":
        for f in (e.get("file"), e.get("desktop")):
            if f and os.path.exists(f):
                os.remove(f)
    elif k == "android":
        pass   # Android apps are removed with right-click › Uninstall in All Apps (Android knows their package name)
    elif k == "windows":
        pass   # a Windows program removes itself with its own uninstaller (Wine's "Uninstall programs")
    forget(key)
    return True, "Removed."


# ------------------------------------------------------------------ the window
class Installer(Gtk.Window):
    def __init__(self, path):
        super().__init__(title="VELTHON Installer")
        self.path = path
        self.set_default_size(520, -1)
        self.set_resizable(False)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.connect("destroy", Gtk.main_quit)
        t = C.theme()
        C.apply_css(f"""
        window {{ background: {t['surface']}; }}
        .in-title {{ color: {t['text']}; font-size: 18px; font-weight: 400; }}
        .in-kind {{ color: {t['accent']}; font-size: 12px; font-weight: 400; letter-spacing: 1px; }}
        .in-fact {{ color: {t['muted']}; font-size: 13px; }}
        .in-warn {{ color: {t['text']}; font-size: 13px; background: {C.with_alpha(t['accent'], 0.10)}; border-radius: 10px; padding: 10px 12px; }}
        .in-go {{ background: {t['accent']}; color: {t['ink']}; border: none; border-radius: 16px; padding: 4px 18px; font-weight: 400; }}
        """)
        kind, what, risk = kind_of(path)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        box.set_border_width(22)
        self.add(box)
        k = Gtk.Label(label=what.upper(), xalign=0)
        k.get_style_context().add_class("in-kind")
        box.pack_start(k, False, False, 0)
        name, pub, ver = details(path, kind)
        title = Gtk.Label(label=name, xalign=0)
        title.set_line_wrap(True)
        title.get_style_context().add_class("in-title")
        box.pack_start(title, False, False, 0)
        facts = [f"Publisher: {pub or 'not stated in the file'}"]
        if ver:
            facts.append(f"Version: {ver}")
        facts.append(f"Size: {human(os.path.getsize(path))}  ·  {os.path.basename(path)}")
        for f in facts:
            lab = Gtk.Label(label=f, xalign=0)
            lab.set_ellipsize(Pango.EllipsizeMode.MIDDLE)
            lab.get_style_context().add_class("in-fact")
            box.pack_start(lab, False, False, 0)
        self.msg = Gtk.Label(xalign=0)
        self.msg.set_line_wrap(True)
        self.msg.set_max_width_chars(60)
        self.msg.get_style_context().add_class("in-warn")
        box.pack_start(self.msg, False, False, 6)
        btns = Gtk.Box(spacing=8)
        btns.set_halign(Gtk.Align.END)
        self.cancel = Gtk.Button(label="Cancel")
        self.cancel.connect("clicked", lambda *_: self.destroy())
        self.go = Gtk.Button(label="Install")
        self.go.get_style_context().add_class("in-go")
        self.go.connect("clicked", self.on_go)
        btns.pack_start(self.cancel, False, False, 0)
        btns.pack_start(self.go, False, False, 0)
        box.pack_start(btns, False, False, 0)
        if kind == "rpm":
            self.msg.set_text("VELTHON uses Debian's packages, so .rpm files (made for Fedora and openSUSE) can't be installed "
                              "safely. Look for this app in the App Center or on Flathub, or download its .deb, Flatpak or AppImage.")
            self.stop("Open App Center", lambda: C.run("velthon-store"))
        elif kind == "snap":
            self.msg.set_text("Snap apps come from Ubuntu's Snap Store, which VELTHON doesn't include. Most of them are also on "
                              "Flathub: look for this app in the App Center.")
            self.stop("Open App Center", lambda: C.run("velthon-store"))
        elif kind is None:
            self.msg.set_text("VELTHON doesn't know how to install this kind of file.")
            self.stop("Close", self.destroy)
        else:
            self.msg.set_text("This didn't come from the App Center, so VELTHON hasn't checked it. " + risk +
                              " Only install apps from people or companies you trust.")
            if kind == "windows":
                self.go.set_label("Open")
        self.show_all()

    def stop(self, label, fn):
        self.go.set_label(label)
        self.go.disconnect_by_func(self.on_go)
        self.go.connect("clicked", lambda *_: (fn(), self.destroy()))
        self.cancel.hide()

    def on_go(self, *_):
        try:
            trust.remember(trust.digest(self.path))   # the Windows and Android helpers won't ask a second time
        except OSError:
            pass
        self.go.set_sensitive(False)
        self.cancel.set_sensitive(False)
        self.msg.set_text("Installing…")

        def work():
            try:
                ok, text = install(self.path)
            except Exception as e:   # keep the window honest rather than crash
                ok, text = False, f"It wasn't installed: {e}"
            GLib.idle_add(self.done, ok, text)
        import threading
        threading.Thread(target=work, daemon=True).start()

    def done(self, ok, text):
        self.msg.set_text(text)
        self.go.set_label("Done")
        self.go.set_sensitive(True)
        self.go.disconnect_by_func(self.on_go)
        self.go.connect("clicked", lambda *_: self.destroy())
        return False


def main():
    a = sys.argv[1:]
    if a[:1] == ["--list"]:
        print(json.dumps(load()))
        return
    if a[:1] == ["--remove"] and len(a) == 2:
        ok, text = remove(a[1])
        print(text)
        sys.exit(0 if ok else 1)
    if a[:1] == ["--webapp"] and len(a) == 3:
        ok, text = add_web_app(a[1], a[2])
        print(text)
        sys.exit(0 if ok else 1)
    if a[:1] == ["--yes"] and len(a) == 2:      # the build test: install without the window (never from the desktop)
        if "velthon.test" not in open("/proc/cmdline").read():
            sys.exit(2)
        ok, text = install(a[1])
        print(("OK " if ok else "FAIL ") + text)
        sys.exit(0 if ok else 1)
    if len(a) != 1 or not os.path.isfile(a[0]):
        sys.exit(1)
    Installer(a[0])
    Gtk.main()


if __name__ == "__main__":
    main()
