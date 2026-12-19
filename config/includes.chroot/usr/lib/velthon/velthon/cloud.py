"""VELTHON Cloud accounts: Google Drive, OneDrive and iCloud Drive as folders in Files, kept in sync with the laptop.

Signing in uses rclone (Google and Microsoft sign-in pages open in the browser; iCloud asks for the Apple ID,
password and the 6-digit code). Each drive then appears under ~/Cloud and on the left in Files. Files open on
demand and are kept in a local cache (sized to the laptop), and changes go back to the cloud by themselves.

python3 cloud.py            the Cloud accounts window
python3 cloud.py --session  at sign-in: Windows-style folders and bookmarks, and the signed-in drives
© 2026 VELTHON.
"""
import json
import os
import shutil
import subprocess
import sys
import threading
import time

HOME = os.path.expanduser("~")
CLOUD = os.path.join(HOME, "Cloud")
BOOKMARKS = os.path.join(HOME, ".config", "gtk-3.0", "bookmarks")
SERVICES = [  # remote, rclone type, folder name, icon, how sign-in works
    ("gdrive", "drive", "Google Drive", "folder-remote", "A Google sign-in page opens in your browser."),
    ("onedrive", "onedrive", "OneDrive", "folder-remote", "A Microsoft sign-in page opens in your browser."),
    ("icloud", "iclouddrive", "iCloud Drive", "folder-remote", "You'll be asked for your Apple ID, password and the code sent to your Apple devices."),
]
FOLDERS = [("DESKTOP", "Desktop"), ("DOCUMENTS", "Documents"), ("DOWNLOAD", "Downloads"), ("PICTURES", "Pictures"),
           ("MUSIC", "Music"), ("VIDEOS", "Videos"), ("TEMPLATES", "Templates"), ("PUBLICSHARE", "Public")]


def rclone(*args, timeout=None):
    return subprocess.run(["rclone", *args], capture_output=True, text=True, timeout=timeout)


def remotes():
    if not shutil.which("rclone"):
        return []
    try:
        return [r.rstrip(":") for r in rclone("listremotes", timeout=10).stdout.split()]
    except Exception:
        return []


def folders_and_bookmarks():
    """Documents, Downloads, Pictures, Music, Videos… in the home folder and on the left in Files, like Windows."""
    lines = ["# VELTHON: the usual folders (written at sign-in)"]
    for key, name in FOLDERS:
        os.makedirs(os.path.join(HOME, name), exist_ok=True)
        lines.append(f'XDG_{key}_DIR="$HOME/{name}"')
    os.makedirs(os.path.join(HOME, "Pictures", "Screenshots"), exist_ok=True)
    conf = os.path.join(HOME, ".config", "user-dirs.dirs")
    os.makedirs(os.path.dirname(conf), exist_ok=True)
    try:
        if not os.path.exists(conf) or "XDG_DOCUMENTS_DIR" not in open(conf).read():
            open(conf, "w").write("\n".join(lines) + "\n")
    except OSError:
        pass
    want = [f"file://{HOME}/{n} {n}" for n in ("Documents", "Downloads", "Pictures", "Music", "Videos")]
    want.append("file:///home Users")
    for r, _t, name, _i, _h in SERVICES:
        if r in remotes_cache:
            want.append("file://" + os.path.join(CLOUD, name).replace(" ", "%20") + " " + name)
    set_bookmarks(want)


def set_bookmarks(want):
    os.makedirs(os.path.dirname(BOOKMARKS), exist_ok=True)
    try:
        have = [l.rstrip("\n") for l in open(BOOKMARKS)] if os.path.exists(BOOKMARKS) else []
    except OSError:
        have = []
    cloud_marks = {"file://" + os.path.join(CLOUD, n).replace(" ", "%20") for _r, _t, n, _i, _h in SERVICES}
    keep = [l for l in have if l and l.split(" ")[0] not in cloud_marks]      # cloud ones are re-added if signed in
    for w in want:
        if w.split(" ")[0] not in [k.split(" ")[0] for k in keep]:
            keep.append(w)
    try:
        open(BOOKMARKS, "w").write("\n".join(keep) + "\n")
    except OSError:
        pass


def cache_size():
    try:
        tier = json.load(open("/var/lib/velthon/hardware.json")).get("tier", "standard")
    except Exception:
        tier = "standard"
    return {"light": "1G", "standard": "3G", "full": "8G"}.get(tier, "2G")


def mounted(path):
    try:
        return any(l.split()[1].replace("\\040", " ") == path for l in open("/proc/mounts"))
    except OSError:
        return False


def mount(remote, name):
    """The drive as a folder: opens files on demand, keeps them in a local cache, sends changes back by itself."""
    path = os.path.join(CLOUD, name)
    os.makedirs(path, exist_ok=True)
    if mounted(path):
        return True
    log = os.path.join(HOME, ".cache", "velthon", f"cloud-{remote}.log")
    os.makedirs(os.path.dirname(log), exist_ok=True)
    subprocess.Popen(["nice", "-n", "10", "rclone", "mount", f"{remote}:", path, "--vfs-cache-mode", "full",
                      "--vfs-cache-max-size", cache_size(), "--vfs-cache-max-age", "720h", "--dir-cache-time", "1m",
                      "--poll-interval", "1m", "--vfs-write-back", "5s", "--volname", name, "--log-file", log,
                      "--log-level", "NOTICE"], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(20):
        if mounted(path):
            return True
        time.sleep(0.5)
    return mounted(path)


def unmount(name):
    path = os.path.join(CLOUD, name)
    subprocess.run(["fusermount3", "-uz", path], capture_output=True)
    subprocess.run(["fusermount", "-uz", path], capture_output=True)
    try:
        os.rmdir(path)
    except OSError:
        pass


remotes_cache = []


def session():
    global remotes_cache
    remotes_cache = remotes()
    folders_and_bookmarks()
    for _ in range(30):                      # wait for the internet (at most a minute) before showing the drives
        if subprocess.run(["getent", "hosts", "www.google.com"], capture_output=True).returncode == 0:
            break
        time.sleep(2)
    for r, _t, name, _i, _h in SERVICES:
        if r in remotes_cache:
            mount(r, name)


# ---------------------------------------------------------------------------------------------- the window
def window():
    import gi
    gi.require_version("Gtk", "3.0")
    from gi.repository import GLib, Gtk
    sys.path.insert(0, "/usr/lib/velthon")
    from velthon import common as C
    GLib.set_prgname("velthon-cloud")
    t = C.theme()
    C.apply_css(f"""
    .cl {{ background: {t['bg']}; color: {t['text']}; }}
    .cl-title {{ font-size: 22px; font-weight: 300; }}
    .cl-sub {{ color: {t['muted']}; font-size: 13px; }}
    .cl-card {{ background: {t['surface']}; border-radius: 12px; padding: 14px 16px; }}
    .cl-name {{ font-size: 16px; font-weight: 400; }}
    .cl-go {{ background: {t['accent']}; color: {t['ink']}; border: none; border-radius: 9px; padding: 7px 16px; }}
    .cl-btn {{ border-radius: 9px; padding: 7px 14px; }}
    """)

    win = Gtk.Window(title="Cloud accounts")
    win.set_default_size(620, 460)
    win.set_icon_name("folder-remote")
    win.get_style_context().add_class("cl")
    col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
    for m in ("top", "bottom", "start", "end"):
        getattr(col, f"set_margin_{m}")(24)
    win.add(col)
    h = Gtk.Label(label="Cloud accounts", xalign=0)
    h.get_style_context().add_class("cl-title")
    col.pack_start(h, False, False, 0)
    sub = Gtk.Label(label="Sign in once and your cloud drive appears in Files (on the left and in the Cloud folder). "
                          "Files open on demand, recent ones stay on the laptop, and changes sync back by themselves.",
                    xalign=0, wrap=True)
    sub.get_style_context().add_class("cl-sub")
    col.pack_start(sub, False, False, 0)
    status = Gtk.Label(xalign=0, wrap=True)
    status.get_style_context().add_class("cl-sub")
    rows = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
    col.pack_start(rows, False, False, 0)
    col.pack_end(status, False, False, 0)

    def ask(option):
        """A question from the sign-in (Apple ID, password, 2FA code…): a small dialog; None when cancelled."""
        d = Gtk.Dialog(title="Sign in", transient_for=win, modal=True)
        d.add_button("Cancel", Gtk.ResponseType.CANCEL)
        d.add_button("Continue", Gtk.ResponseType.OK)
        box = d.get_content_area()
        box.set_spacing(10)
        for m in ("top", "bottom", "start", "end"):
            getattr(box, f"set_margin_{m}")(16)
        name = option.get("Name", "")
        nice = {"apple_id": "Apple ID (email)", "password": "Apple ID password", "config_2fa": "6-digit code from your Apple device"}
        lab = Gtk.Label(label=nice.get(name, (option.get("Help") or name).split("\n")[0]), xalign=0, wrap=True)
        lab.set_max_width_chars(48)
        box.pack_start(lab, False, False, 0)
        e = Gtk.Entry()
        e.set_visibility(not option.get("IsPassword"))
        e.set_activates_default(True)
        d.set_default_response(Gtk.ResponseType.OK)
        box.pack_start(e, False, False, 0)
        d.show_all()
        r = d.run()
        v = e.get_text()
        d.destroy()
        return v if r == Gtk.ResponseType.OK else None

    def sign_in(remote, kind, name):
        status.set_text(f"Signing in to {name}…")

        def step(args):
            out = rclone(*args, "--non-interactive", timeout=600).stdout
            try:
                return json.loads(out) if out.strip() else {}
            except ValueError:
                return {"Error": out.strip()[-200:]}

        def work():
            st = step(["config", "create", remote, kind])
            while st.get("State"):
                opt = st.get("Option") or {}
                if st.get("Error"):
                    GLib.idle_add(status.set_text, "Sign-in problem: " + st["Error"])
                need = opt.get("Name") in ("apple_id", "password", "config_2fa") or (
                    opt.get("Required") and opt.get("Default") in (None, "") and not opt.get("Examples"))
                if need:
                    box = {}
                    ev = threading.Event()

                    def prompt():
                        box["v"] = ask(opt)
                        ev.set()
                        return False
                    GLib.idle_add(prompt)
                    ev.wait()
                    if box["v"] is None:
                        rclone("config", "delete", remote)
                        GLib.idle_add(status.set_text, "Sign-in cancelled.")
                        GLib.idle_add(fill)
                        return
                    val = box["v"]
                else:
                    d = opt.get("Default")
                    val = ("true" if d else "false") if isinstance(d, bool) else str(d if d is not None else
                          (opt.get("Examples") or [{}])[0].get("Value", ""))
                st = step(["config", "update", remote, "--continue", "--state", st["State"], "--result", val])
            ok = remote in remotes() and rclone("lsd", f"{remote}:", "--max-depth", "1", timeout=60).returncode == 0
            if ok:
                global remotes_cache
                remotes_cache = remotes()
                folders_and_bookmarks()
                mount(remote, name)
                GLib.idle_add(status.set_text, f"{name} is ready: open Files and find it on the left, or in Cloud.")
            else:
                GLib.idle_add(status.set_text, f"Couldn't sign in to {name}. " + (st.get("Error") or "Please try again."))
            GLib.idle_add(fill)
        threading.Thread(target=work, daemon=True).start()

    def sign_out(remote, name):
        unmount(name)
        rclone("config", "delete", remote)
        global remotes_cache
        remotes_cache = remotes()
        folders_and_bookmarks()
        status.set_text(f"Signed out of {name}. Its files stay in the cloud.")
        fill()

    def fill():
        for c in rows.get_children():
            c.destroy()
        have = remotes()
        if not shutil.which("rclone"):
            status.set_text("The cloud tool is missing; install updates first.")
        for remote, kind, name, icon, how in SERVICES:
            card = Gtk.Box(spacing=12)
            card.get_style_context().add_class("cl-card")
            card.pack_start(Gtk.Image.new_from_icon_name(icon, Gtk.IconSize.DND), False, False, 0)
            txt = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            n = Gtk.Label(label=name, xalign=0)
            n.get_style_context().add_class("cl-name")
            txt.pack_start(n, False, False, 0)
            sl = Gtk.Label(label=("Signed in · in Files under Cloud › " + name) if remote in have else how, xalign=0, wrap=True)
            sl.get_style_context().add_class("cl-sub")
            txt.pack_start(sl, False, False, 0)
            card.pack_start(txt, True, True, 0)
            if remote in have:
                o = Gtk.Button(label="Open")
                o.get_style_context().add_class("cl-go")
                o.connect("clicked", lambda _b, nm=name: subprocess.Popen(["thunar", os.path.join(CLOUD, nm)], start_new_session=True))
                x = Gtk.Button(label="Sign out")
                x.get_style_context().add_class("cl-btn")
                x.connect("clicked", lambda _b, r=remote, nm=name: sign_out(r, nm))
                card.pack_end(x, False, False, 0)
                card.pack_end(o, False, False, 0)
            else:
                b = Gtk.Button(label="Sign in")
                b.get_style_context().add_class("cl-go")
                b.connect("clicked", lambda _b, r=remote, k=kind, nm=name: sign_in(r, k, nm))
                card.pack_end(b, False, False, 0)
            rows.pack_start(card, False, False, 0)
        rows.show_all()
        return False

    fill()
    win.connect("destroy", Gtk.main_quit)
    win.show_all()
    Gtk.main()


if __name__ == "__main__":
    if "--session" in sys.argv:
        session()
    else:
        window()
