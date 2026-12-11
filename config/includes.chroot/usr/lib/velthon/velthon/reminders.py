"""VELTHON reminders (from the VELTHON launcher): drink water, stand up, medicines, and quiet hours.
Runs quietly in the session, checks twice a minute, and uses the normal notifications."""
import os
import subprocess
import sys
import time

sys.path.insert(0, "/usr/lib/velthon")
from velthon import common as C  # noqa: E402
from velthon import church  # noqa: E402


def notify(title, body, icon, urgent=False):
    subprocess.run(["notify-send", "-a", "VELTHON", "-i", icon] + (["-u", "critical"] if urgent else []) + [title, body],
                   capture_output=True)


def dnd(on):
    subprocess.run(["swaync-client", "-dn" if on else "-df"], capture_output=True)


def main():
    if C.single_instance("reminders") is None:
        return
    start = time.time()
    last = {"water": start, "stand": start}
    given = set()                   # medicines already reminded today: "YYYY-MM-DD HH:MM name"
    quiet_set = False
    while True:
        s = C.settings()
        now = time.localtime()
        hhmm = time.strftime("%H:%M", now)
        try:
            a, b = (int(x) for x in s.get("well_hours", "8-21").split("-"))
        except ValueError:
            a, b = 8, 21
        awake = a <= now.tm_hour < b
        for key, title, body, icon in (("water", "Time for some water", "A glass of water keeps you sharp.", "weather-showers"),
                                       ("stand", "Time to stand up", "Stand and stretch for a minute.", "preferences-desktop-accessibility")):
            every = s.get("well_" + key, "off")
            if every != "off" and awake and time.time() - last[key] >= int(every) * 60:
                notify(title, body, icon)
                last[key] = time.time()
            elif every == "off" or not awake:
                last[key] = time.time()     # the first reminder comes one interval after they start
        for m in s.get("medicines", []):
            tag = f"{time.strftime('%Y-%m-%d', now)} {m.get('time')} {m.get('name')}"
            if m.get("time") == hhmm and tag not in given:
                notify(f"Medicine: {m.get('name')}", f"It's {hhmm}. Time for {m.get('name')}.", "appointment-soon", urgent=True)
                given.add(tag)
        # the evening before a fast (Settings › Church calendar)
        fast = church.fast_starts_tomorrow() if s.get("fast_reminders", "on") == "on" else None
        tag = f"fast {time.strftime('%Y-%m-%d', now)}"
        if fast and hhmm >= "19:00" and tag not in given:
            notify(fast + " tomorrow", "A reminder for the fast that begins tomorrow.", "x-office-calendar")
            given.add(tag)
        # Agpeya prayer hours (Settings › Church calendar, Coptic Orthodox)
        ag = s.get("agpeya", "off") if church.calendar() == "orthodox" else "off"
        hours = {"three": [("06:00", "Prime"), ("12:00", "Sext"), ("17:00", "Vespers")],
                 "seven": [("06:00", "Prime"), ("09:00", "Terce"), ("12:00", "Sext"), ("15:00", "None"), ("17:00", "Vespers"),
                           ("18:00", "Compline"), ("00:00", "Midnight")]}.get(ag, [])
        for at, name in hours:
            tag = f"agpeya {time.strftime('%Y-%m-%d', now)} {at}"
            if hhmm == at and tag not in given:
                notify("Agpeya \u00b7 " + name, f"The {name} prayer hour.", "x-office-calendar")
                given.add(tag)
        q = C.quiet_now()
        if q != quiet_set:          # quiet hours: notifications stay quiet (medicines still come: they are urgent)
            dnd(q)
            quiet_set = q
        time.sleep(30)


if __name__ == "__main__":
    main()
