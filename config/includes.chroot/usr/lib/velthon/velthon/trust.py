"""VELTHON: a clear warning before opening a program that didn't come from the App Center (.exe, .msi, .apk, AppImage).

  python3 trust.py <windows|android|linux> <file>   → exit 0 to go ahead, 1 to stop

Programs from other systems run with access to your files: Windows programs (Wine) and AppImages are not sandboxed.
A file you have allowed once is remembered by its contents, so you're not asked again for the same file."""
import hashlib
import os
import sys

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Pango  # noqa: E402

KINDS = {
    "windows": ("Open this Windows program?", "Windows programs run through Wine and can read and change the files in your Home folder."),
    "android": ("Install this Android app?", "Android apps run in their own space, but can ask for your files, camera and microphone."),
    "linux": ("Open this app?", "AppImage apps run with access to the files in your Home folder."),
}
LIST = os.path.expanduser("~/.config/velthon/trusted-files")


def digest(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def known(sha):
    try:
        return sha in open(LIST).read().split()
    except OSError:
        return False


def remember(sha):
    os.makedirs(os.path.dirname(LIST), exist_ok=True)
    with open(LIST, "a") as f:
        f.write(sha + "\n")


def ask(kind, path):
    title, risk = KINDS.get(kind, KINDS["linux"])
    try:
        sha = digest(path)
    except OSError:
        return False
    if known(sha):
        return True
    d = Gtk.MessageDialog(message_type=Gtk.MessageType.WARNING, buttons=Gtk.ButtonsType.NONE, text=title)
    d.set_title("VELTHON")
    name = os.path.basename(path)
    d.format_secondary_text(f"{name}\n\nThis didn't come from the App Center, so VELTHON hasn't checked it. {risk} "
                            "Only open programs from people or companies you trust.")
    for lbl in d.get_message_area().get_children():
        if isinstance(lbl, Gtk.Label):
            lbl.set_line_wrap(True)
            lbl.set_ellipsize(Pango.EllipsizeMode.NONE)
    d.add_button("Cancel", Gtk.ResponseType.CANCEL)
    ok = d.add_button("Open" if kind != "android" else "Install", Gtk.ResponseType.OK)
    ok.get_style_context().add_class("suggested-action")
    d.set_default_response(Gtk.ResponseType.CANCEL)
    r = d.run()
    d.destroy()
    if r == Gtk.ResponseType.OK:
        remember(sha)
        return True
    return False


if __name__ == "__main__":
    if len(sys.argv) != 3 or not os.path.isfile(sys.argv[2]):
        sys.exit(1)
    sys.exit(0 if ask(sys.argv[1], sys.argv[2]) else 1)
