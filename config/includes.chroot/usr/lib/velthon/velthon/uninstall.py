"""Uninstall any app you added, whatever kind it is: website apps, Flathub apps, Android apps, Windows programs,
AppImages and Linux packages. VELTHON itself and the apps it needs can't be removed (they can be hidden instead).

  how(app)                -> (kind, target, label) or None if it is part of VELTHON
  remove(app, done=None)  -> runs the removal in the background; done(ok, message) on the main thread
  confirm(parent, app)    -> asks "Uninstall X?" and removes it"""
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

HOME = os.path.expanduser("~")


def _exec_line(path):
    try:
        for line in open(path, errors="ignore"):
            if line.startswith("Exec="):
                return line[5:].strip()
    except OSError:
        pass
    return ""


def how(app):
    path = app.get_filename() or ""
    aid = C.app_id(app)
    base = os.path.basename(path)
    if not path:
        return None
    if base.startswith("velthon-web-"):
        return ("web", path, "website app")
    if "/flatpak/exports/" in path:
        return ("flatpak-user" if path.startswith(HOME) else "flatpak-system", base[:-8], "Flathub app")
    if path.startswith("/var/lib/snapd/desktop/applications/"):
        return ("snap", base.split("_")[0], "Snap Store app")
    m = re.match(r"waydroid\.(.+)\.desktop$", base)
    if m:
        return ("android", m.group(1), "Android app")
    if "/applications/wine/" in path or "wine " in _exec_line(path).lower():
        return ("windows", path, "Windows program")
    ex = _exec_line(path)
    if ".appimage" in ex.lower():
        img = next((w.strip('"') for w in ex.split() if w.lower().strip('"').endswith(".appimage")), "")
        return ("appimage", (path, img), "AppImage app")
    if path.startswith("/usr/share/applications/") or path.startswith("/usr/local/share/applications/"):
        r = subprocess.run(["dpkg", "-S", path], capture_output=True, text=True)
        pkg = r.stdout.split(":")[0].strip() if r.returncode == 0 else ""
        if pkg and not pkg.startswith("velthon") and pkg not in ("firefox-esr", "thunar", "foot", "mousepad", "ristretto",
                                                                  "celluloid", "evince", "xarchiver", "pavucontrol", "blueman",
                                                                  "network-manager-gnome", "nwg-look", "wdisplays", "calamares"):
            return ("deb", pkg, "app")
    if path.startswith(os.path.join(HOME, ".local/share/applications/")) and not aid.startswith("velthon"):
        return ("shortcut", path, "shortcut")
    return None


def _run(kind, target):
    try:
        if kind in ("web", "shortcut"):
            os.remove(target)
            return True, "Removed."
        if kind == "windows":
            os.remove(target)
            return True, "Removed from All Apps. Its files stay in your Windows apps folder."
        if kind == "appimage":
            desk, img = target
            for f in (desk, img):
                if f and os.path.exists(f):
                    os.remove(f)
            return True, "Removed."
        if kind == "snap":
            r = subprocess.run(["pkexec", "/usr/lib/velthon/velthon-admin", "snap-remove", target], capture_output=True, text=True, timeout=600)
            return r.returncode == 0, "Removed." if r.returncode == 0 else C.friendly_error(r.stdout + r.stderr, "snap remove")
        if kind == "android":
            r = subprocess.run(["waydroid", "app", "remove", target], capture_output=True, text=True, timeout=120)
            return r.returncode == 0, "Removed." if r.returncode == 0 else C.friendly_error(r.stdout + r.stderr, "android remove")
        if kind in ("flatpak-user", "flatpak-system"):
            scope = "--user" if kind == "flatpak-user" else "--system"
            r = subprocess.run(["flatpak", "uninstall", scope, "-y", "--noninteractive", target], capture_output=True, text=True, timeout=600)
            return r.returncode == 0, "Removed." if r.returncode == 0 else C.friendly_error(r.stdout + r.stderr, "flatpak remove")
        if kind == "deb":
            r = subprocess.run(["pkexec", "/usr/lib/velthon/velthon-admin", "app-remove", target], capture_output=True, text=True, timeout=1800)
            if "part of VELTHON" in r.stdout:
                return False, "This app is part of VELTHON and can't be removed. You can hide it from All Apps instead."
            return r.returncode == 0, "Removed." if r.returncode == 0 else C.friendly_error(r.stdout + r.stderr, "app remove")
    except Exception as e:
        return False, C.friendly_error(str(e), "uninstall")
    return False, "This app can't be removed here."


def remove(app, done=None):
    h = how(app)
    if not h:
        if done:
            done(False, "This app is part of VELTHON and can't be removed. You can hide it from All Apps instead.")
        return
    name = app.get_display_name()

    def work():
        ok, msg = _run(h[0], h[1])
        subprocess.Popen(["notify-send", "-a", "VELTHON", f"{name} uninstalled" if ok else f"{name} wasn't removed", msg])
        if done:
            GLib.idle_add(done, ok, msg)
    threading.Thread(target=work, daemon=True).start()


def confirm(parent, app, done=None):
    h = how(app)
    name = app.get_display_name()
    if not h:
        subprocess.Popen(["notify-send", "-a", "VELTHON", name,
                          "This app is part of VELTHON and can't be removed. Right-click it in All Apps › Hide to tuck it away."])
        return
    d = Gtk.MessageDialog(transient_for=parent, modal=True, message_type=Gtk.MessageType.QUESTION,
                          buttons=Gtk.ButtonsType.NONE, text=f"Uninstall {name}?")
    d.format_secondary_text(f"This removes the {h[2]} from this laptop." + (" Your password may be asked." if h[0] == "deb" else ""))
    d.add_button("Cancel", Gtk.ResponseType.CANCEL)
    b = d.add_button("Uninstall", Gtk.ResponseType.OK)
    b.get_style_context().add_class("destructive-action")
    r = d.run()
    d.destroy()
    if r == Gtk.ResponseType.OK:
        remove(app, done)


def main():
    """velthon-uninstall <app id>: the "Uninstall…" question on its own (from All Apps or the Dock)."""
    import sys
    from gi.repository import Gio
    aid = sys.argv[1] if len(sys.argv) > 1 else ""
    app = next((a for a in C.all_apps(include_hidden=True) if C.app_id(a) == aid), None)
    if app is None:
        try:
            app = Gio.DesktopAppInfo.new(aid if aid.endswith(".desktop") else aid + ".desktop")
        except TypeError:
            app = None
    if app is None:
        return
    C.apply_css()
    confirm(None, app, lambda ok, msg: Gtk.main_quit())
    if how(app):
        Gtk.main()


if __name__ == "__main__":
    import sys
    sys.path.insert(0, "/usr/lib/velthon")
    main()
