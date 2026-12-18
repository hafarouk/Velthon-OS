"""SD cards (and other add-in cards or sticks) as extra storage for apps.

"Use for apps" prepares the card for this laptop (ext4, erased once) and moves the places where apps live onto it:
App Center / Flathub apps, Snap Store apps, Android apps, Windows programs, AppImages, Chrome (and other apps in
/opt) and update downloads. From then on every new app of those kinds goes to the card by itself, so the laptop's
own disk stays roomy. velthon-admin sd-adopt / sd-release do the work; this module finds cards and reports."""
import json
import os
import shutil
import subprocess

MOUNT = "/var/lib/velthon/sd"
CONF = "/etc/velthon/sd.conf"
LOW_PCT = 12                 # the laptop's own disk is "nearly full" below this much free…
LOW_BYTES = 1.5 * 1024 ** 3  # …or below 1.5 GB


def _lsblk():
    try:
        out = subprocess.run(["lsblk", "-J", "-b", "-o", "NAME,PATH,RM,HOTPLUG,TRAN,TYPE,SIZE,MODEL,LABEL,MOUNTPOINTS,PKNAME"],
                             capture_output=True, text=True, timeout=10).stdout
        return json.loads(out).get("blockdevices", [])
    except Exception:
        return []


def root_disk():
    try:
        src = subprocess.run(["findmnt", "-no", "SOURCE", "/"], capture_output=True, text=True, timeout=5).stdout.strip()
        parent = subprocess.run(["lsblk", "-no", "PKNAME", src], capture_output=True, text=True, timeout=5).stdout.split()
        return "/dev/" + parent[0] if parent else src
    except Exception:
        return ""


def adopted():
    """{'uuid', 'dirs', 'free', 'total'} when a card is in use for apps, else None."""
    try:
        conf = dict(line.strip().split("=", 1) for line in open(CONF) if "=" in line)
    except OSError:
        return None
    info = {"uuid": conf.get("UUID", ""), "dirs": conf.get("DIRS", "").split(), "mounted": os.path.ismount(MOUNT)}
    if info["mounted"]:
        st = os.statvfs(MOUNT)
        info["free"], info["total"] = st.f_bavail * st.f_frsize, st.f_blocks * st.f_frsize
    else:
        info["free"] = info["total"] = 0
    return info


def cards():
    """Cards and sticks that could hold apps: not the laptop's own disk, not the VELTHON USB stick, 4 GB or more."""
    root = root_disk()
    out = []
    live = ""
    if os.path.isdir("/run/live/medium"):
        try:
            src = subprocess.run(["findmnt", "-no", "SOURCE", "/run/live/medium"], capture_output=True, text=True).stdout.strip()
            live = "/dev/" + (subprocess.run(["lsblk", "-no", "PKNAME", src], capture_output=True, text=True).stdout.split() or [""])[0]
        except Exception:
            pass
    for d in _lsblk():
        if d.get("type") != "disk" or d.get("path") in (root, live):
            continue
        name = d.get("name", "")
        if name.startswith(("loop", "zram", "sr", "ram")) or "boot" in name or "rpmb" in name:
            continue
        removable = str(d.get("rm")) in ("1", "True", "true") or str(d.get("hotplug")) in ("1", "True", "true") \
            or d.get("tran") in ("usb", "mmc") or name.startswith("mmcblk")
        size = int(d.get("size") or 0)
        if not removable or size < 4 * 1000 ** 3:
            continue
        kind = "SD card" if name.startswith("mmcblk") or d.get("tran") == "mmc" else "USB drive"
        labels = [c.get("label") for c in d.get("children") or [] if c.get("label")]
        out.append({"path": d["path"], "size": size, "kind": kind, "model": (d.get("model") or "").strip(),
                    "label": labels[0] if labels else "", "velthon": "VELTHON-SD" in labels})
    return out


def low_on_space():
    st = os.statvfs("/")
    free, total = st.f_bavail * st.f_frsize, st.f_blocks * st.f_frsize
    return total > 0 and (free < LOW_BYTES or free * 100 / total < LOW_PCT)


def human(n):
    n = float(n)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return f"{n:.0f} {unit}" if unit in ("B", "KB", "MB") else f"{n:.1f} {unit}"
        n /= 1024


def offer_if_low(settings, save):
    """Called now and then by the reminders: when the laptop is nearly full and a card is in, offer to use it for apps
    (at most every 3 days)."""
    import time
    if adopted() or not low_on_space() or os.path.isdir("/run/live/medium"):
        return
    if time.time() - float(settings.get("sd_offer_last", 0)) < 3 * 86400:
        return
    cs = cards()
    if not cs or not shutil.which("notify-send"):
        return
    save(sd_offer_last=time.time())
    c = cs[0]
    script = ('a=$(notify-send -a "VELTHON" -i drive-removable-media -A open="Use it for apps" '
              f'"This laptop is nearly full" "Use the {c["kind"]} ({human(c["size"])}) for apps? New apps then go to the card '
              'and the laptop stays fast."); [ "$a" = open ] && velthon-settings storage')
    subprocess.Popen(["sh", "-c", script], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def present():
    """True when the card in use for apps is in the laptop (None when no card is in use)."""
    a = adopted()
    if not a or not a.get("uuid"):
        return None
    return os.path.exists(f"/dev/disk/by-uuid/{a['uuid']}")


class Watch:
    """Run twice a minute by the reminders: a notice the moment the card is taken out, and when it is back."""

    def __init__(self):
        self.was = present()

    def check(self):
        now = present()
        if now is None or now == self.was:
            self.was = now if now is not None else self.was
            return
        if now is False:
            subprocess.Popen(["notify-send", "-a", "VELTHON", "-u", "critical", "-i", "drive-removable-media",
                              "The SD card was taken out",
                              "Apps on the card (from App Center, Android, Windows programs, Chrome…) won't open and may look "
                              "missing until you put it back. Your files on the laptop are fine."],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            subprocess.Popen(["notify-send", "-a", "VELTHON", "-i", "drive-removable-media", "The SD card is back",
                              "Apps on the card open again."], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.was = now

