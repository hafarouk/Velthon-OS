"""Small VELTHON tools that cost almost nothing: each runs only when you use it.

  velthon-clip store|pick|clear   clipboard history (Win+V): the last 20 bits of text you copied
  velthon-focus [minutes]         Focus: notifications quiet for a while, then a gentle notice
  velthon-qr [text or link]       Send to phone: a QR code of a link or text (the clipboard's when none is given)
  velthon-shot                    Screenshot of an area (Win+Shift+S), to draw on and copy
  velthon-summarise FILE          a short summary of a document by the private AI on this laptop
"""
import json
import os
import shutil
import subprocess
import sys
import time

sys.path.insert(0, "/usr/lib/velthon")

CLIP = os.path.expanduser("~/.cache/velthon/clipboard.json")
CLIP_MAX = 20


# ------------------------------------------------------------------ clipboard history
def clip_load():
    try:
        return json.load(open(CLIP))
    except Exception:
        return []


def clip_store():
    """Called by `wl-paste --type text --watch velthon-clip store` with the copied text on stdin."""
    from velthon import common as C
    if not C.settings().get("clip_history", True):
        return
    try:
        text = sys.stdin.buffer.read(65536).decode("utf-8", "replace")
    except Exception:
        return
    if not text.strip() or len(text) > 20000:
        return
    items = [t for t in clip_load() if t != text]
    items.insert(0, text)
    os.makedirs(os.path.dirname(CLIP), exist_ok=True)
    tmp = CLIP + ".tmp"
    with open(tmp, "w") as f:
        json.dump(items[:CLIP_MAX], f)
    os.chmod(tmp, 0o600)
    os.replace(tmp, CLIP)


def clip_pick():
    items = clip_load()
    if not items:
        subprocess.run(["notify-send", "-a", "VELTHON", "Clipboard history", "Nothing copied yet. Copy some text and press Win+V."])
        return
    lines = [" ".join(t.split())[:90] for t in items]
    p = subprocess.run(["fuzzel", "--dmenu", "--index", "--prompt", "Paste ▸ ", "--lines", str(min(12, len(lines))),
                        "--width", "60"], input="\n".join(lines), capture_output=True, text=True)
    try:
        i = int(p.stdout.strip())
    except ValueError:
        return
    subprocess.run(["wl-copy"], input=items[i], text=True)
    subprocess.run(["notify-send", "-a", "VELTHON", "-t", "1500", "Copied", "Press Ctrl+V to paste it."])


def clip_clear():
    try:
        os.remove(CLIP)
    except OSError:
        pass
    subprocess.run(["wl-copy", "--clear"], capture_output=True)


# ------------------------------------------------------------------ focus
def focus(minutes=25):
    minutes = max(5, min(240, int(minutes)))
    subprocess.run(["swaync-client", "-dn"], capture_output=True)
    subprocess.run(["systemctl", "--user", "stop", "velthon-focus.timer"], capture_output=True)
    subprocess.run(["systemd-run", "--user", "--unit=velthon-focus", "--collect", f"--on-active={minutes}m", "sh", "-c",
                    "swaync-client -df; notify-send -a VELTHON -i alarm-symbolic 'Focus time is over' "
                    "'Notifications are back on. Take a short break.'"], capture_output=True)
    subprocess.run(["notify-send", "-a", "VELTHON", "-t", "2500", f"Focus for {minutes} minutes",
                    "Notifications stay quiet until then."], capture_output=True)


# ------------------------------------------------------------------ send to phone (QR)
def qr(text=None):
    import gi
    gi.require_version("Gtk", "3.0")
    from gi.repository import GdkPixbuf, Gtk
    from velthon import common as C
    if not text:
        text = subprocess.run(["wl-paste", "--no-newline", "--type", "text"], capture_output=True, text=True).stdout.strip()
    win = Gtk.Window(title="Send to phone")
    win.set_default_size(380, 460)
    win.set_position(Gtk.WindowPosition.CENTER)
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin=22)
    win.add(box)
    if not text:
        box.pack_start(Gtk.Label(label="Copy a link or some text first, then open Send to phone again.", wrap=True), True, True, 0)
    elif not shutil.which("qrencode"):
        box.pack_start(Gtk.Label(label="The QR code maker isn't on this laptop yet. Update VELTHON to get it.", wrap=True), True, True, 0)
    else:
        png = os.path.expanduser("~/.cache/velthon/qr.png")
        os.makedirs(os.path.dirname(png), exist_ok=True)
        subprocess.run(["qrencode", "-o", png, "-s", "8", "-m", "2", text[:2000]])
        img = Gtk.Image.new_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_scale(png, 300, 300, True))
        box.pack_start(img, False, False, 0)
        lab = Gtk.Label(label="Point your phone's camera at the code.", wrap=True)
        box.pack_start(lab, False, False, 0)
        prev = Gtk.Label(label=(text[:80] + "…") if len(text) > 80 else text, wrap=True)
        prev.set_selectable(True)
        box.pack_start(prev, False, False, 0)
    close = Gtk.Button(label="Done")
    close.connect("clicked", lambda *_: Gtk.main_quit())
    box.pack_end(close, False, False, 0)
    win.connect("destroy", Gtk.main_quit)
    C.apply_css(f"window {{ background: {C.theme()['surface']}; }} label {{ color: {C.theme()['text']}; }}")
    win.show_all()
    Gtk.main()


# ------------------------------------------------------------------ screenshot to mark up
def shot():
    pics = subprocess.run(["xdg-user-dir", "PICTURES"], capture_output=True, text=True).stdout.strip() or os.path.expanduser("~/Pictures")
    d = os.path.join(pics, "Screenshots")
    os.makedirs(d, exist_ok=True)
    area = subprocess.run(["slurp"], capture_output=True, text=True).stdout.strip()
    if not area:
        return
    path = os.path.join(d, time.strftime("Screenshot %Y-%m-%d at %H.%M.%S.png"))
    if subprocess.run(["grim", "-g", area, path]).returncode != 0:
        return
    with open(path, "rb") as f:
        subprocess.run(["wl-copy", "--type", "image/png"], stdin=f)
    if shutil.which("swappy"):           # draw, highlight, add text; Ctrl+C copies, Ctrl+S saves
        subprocess.Popen(["swappy", "-f", path, "-o", path], start_new_session=True)
    else:
        subprocess.run(["notify-send", "-a", "VELTHON", "-i", path, "Screenshot copied", f"Saved in {d}."])


# ------------------------------------------------------------------ summarise with the private AI
def summarise(path):
    import threading
    import gi
    gi.require_version("Gtk", "3.0")
    from gi.repository import GLib, Gtk
    from velthon import ai, common as C
    win = Gtk.Window(title="Summary")
    win.set_default_size(560, 460)
    win.set_position(Gtk.WindowPosition.CENTER)
    t = C.theme()
    C.apply_css(f"window {{ background: {t['surface']}; }} .sm-h {{ color: {t['accent']}; font-size: 12px; letter-spacing: 1px; }}"
                f" textview, textview text {{ background: {t['surface']}; color: {t['text']}; font-size: 14px; }}")
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, margin=18)
    win.add(box)
    h = Gtk.Label(label=f"SUMMARY OF {os.path.basename(path).upper()}", xalign=0)
    h.get_style_context().add_class("sm-h")
    h.set_ellipsize(3)
    box.pack_start(h, False, False, 0)
    view = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD, editable=False, cursor_visible=False)
    buf = view.get_buffer()
    buf.set_text("Reading the document…  The private AI runs on this laptop: nothing is sent anywhere. "
                 "On a small laptop this can take a minute or two.")
    sc = Gtk.ScrolledWindow()
    sc.add(view)
    box.pack_start(sc, True, True, 0)
    row = Gtk.Box(spacing=8)
    copy = Gtk.Button(label="Copy")
    copy.connect("clicked", lambda *_: subprocess.run(["wl-copy"], input=buf.get_text(buf.get_start_iter(), buf.get_end_iter(), False), text=True))
    done = Gtk.Button(label="Done")
    done.connect("clicked", lambda *_: Gtk.main_quit())
    row.pack_end(done, False, False, 0)
    row.pack_end(copy, False, False, 0)
    box.pack_start(row, False, False, 0)
    win.connect("destroy", Gtk.main_quit)
    win.show_all()

    def show(text):
        buf.set_text(text)
        return False

    def work():
        try:
            text = ai.read_document(path, limit=12000)
        except Exception as e:
            GLib.idle_add(show, f"This file couldn't be read: {e}")
            return
        model = ai.load().get("models", {}).get("ollama") or "qwen2.5:0.5b"
        msgs = [{"role": "system", "content": "Summarise documents in five short bullet points, in the document's language."},
                {"role": "user", "content": f"Summarise this document:\n\n{text}"}]
        try:
            out = ai._ollama(model, msgs, on_text=lambda part, note=None: GLib.idle_add(show, part or note or ""))
            GLib.idle_add(show, out if isinstance(out, str) and out.strip() else "No summary came back. Try again.")
        except Exception:
            GLib.idle_add(show, "The private AI isn't set up on this laptop yet. Open Settings › AI › Free and private AI on "
                                "this laptop and press Download and use (once), then try again.")
    threading.Thread(target=work, daemon=True).start()
    Gtk.main()


def main():
    """velthon-clip, velthon-focus, velthon-qr, velthon-shot and velthon-summarise call this with their own name first."""
    tool, args = (sys.argv[1], sys.argv[2:]) if len(sys.argv) > 1 else ("", [])
    if tool == "velthon-clip":
        {"store": clip_store, "pick": clip_pick, "clear": clip_clear}.get(args[0] if args else "pick", clip_pick)()
    elif tool == "velthon-focus":
        focus(args[0] if args else 25)
    elif tool == "velthon-qr":
        qr(" ".join(args) if args else None)
    elif tool == "velthon-shot":
        shot()
    elif tool == "velthon-summarise" and args:
        summarise(args[0])


if __name__ == "__main__":
    main()
