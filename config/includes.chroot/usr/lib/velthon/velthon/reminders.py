"""VELTHON reminders (from the VELTHON launcher): drink water, stand up, medicines, and quiet hours.
Runs quietly in the session, checks twice a minute, and uses the normal notifications."""
import os
import subprocess
import sys
import time

sys.path.insert(0, "/usr/lib/velthon")
from velthon import common as C  # noqa: E402


def notify(title, body, icon, urgent=False):
    subprocess.run(["notify-send", "-a", "VELTHON", "-i", icon] + (["-u", "critical"] if urgent else []) + [title, body],
                   capture_output=True)


def dnd(on):
    subprocess.run(["swaync-client", "-dn" if on else "-df"], capture_output=True)


def study_reminders(now, given):
    """Study (Student mode): before each class, the evening before and an hour before an exam, and study sessions."""
    import datetime as dt
    from velthon import studydata as S
    d = S.load()
    r = d["remind"]
    n = dt.datetime(*now[:5])
    today = n.date().isoformat()

    def once(tag, title, body, icon, urgent=False):
        if tag not in given:
            given.add(tag)
            notify(title, body, icon, urgent)
    before = int(r.get("class", 10) or 0)
    if before:
        soon = (n + dt.timedelta(minutes=before)).strftime("%H:%M")
        for c in S.classes_on(n.date(), d):
            if c.get("start") == soon:
                room = f" in room {c['room']}" if c.get("room") else ""
                once(f"{today} class {c.get('start')} {c.get('subject')}", f"{c.get('subject', 'Class')} in {before} minutes",
                     f"Starts at {c.get('start')}{room}.", "x-office-calendar")
    for e in S.upcoming_exams(d):
        what = f"{e.get('kind', 'Exam')}: {e.get('subject', '')}"
        notes = f" {e['notes']}." if e.get("notes") else ""
        if r.get("exam_day_before") and S.days_left(e) == 1 and n.strftime("%H:%M") == "18:00":
            once(f"{today} eve {e['date']} {what}", f"Tomorrow: {what}",
                 f"{'At ' + e['time'] + '. ' if e.get('time') else ''}Get some rest tonight.{notes}", "appointment-soon", True)
        if r.get("exam_hour") and e.get("date") == today and e.get("time"):
            if (n + dt.timedelta(hours=1)).strftime("%H:%M") == e["time"]:
                once(f"{today} hour {e['date']} {what}", f"{what} in one hour", f"At {e['time']}. Good luck.{notes}",
                     "appointment-soon", True)
    if r.get("study"):
        for x in d["sessions"]:
            if x.get("date") == today and x.get("time") == n.strftime("%H:%M") and not x.get("done"):
                once(f"{today} study {x['time']} {x.get('subject')}", f"Time to study {x.get('subject', '')}",
                     f"{x.get('minutes', 45)} minutes, from your study plan. Open Study and press Start.", "x-office-calendar")


class Reminders:
    """One check (run it twice a minute). The message bar's process runs it, so VELTHON keeps one helper in memory."""

    def __init__(self):
        self.last = {"water": time.time(), "stand": time.time()}
        self.given = set()          # already reminded: "YYYY-MM-DD HH:MM what"
        self.quiet_set = False

    def tick(self):
        try:
            self.check()
        except Exception:
            pass
        return True

    def sd_tick(self):
        """Every few seconds: the SD card for apps taken out or put back is said right away."""
        try:
            if not hasattr(self, "sd"):
                from velthon import sdcard
                self.sd = sdcard.Watch()
                if self.sd.was is False:
                    self.sd.was = True       # out already when you sign in: say it once
            self.sd.check()
        except Exception:
            pass
        return True

    def check(self):
        last, given = self.last, self.given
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
        try:
            study_reminders(now, given)
        except Exception:
            pass
        try:                        # a child account: bedtime and hidden apps
            if not hasattr(self, "family"):
                from velthon import family
                self.family = family.Guard()
            self.family.check()
        except Exception:
            pass
        if time.time() - getattr(self, "space_checked", 0) > 1800:      # nearly full and an SD card in: offer it
            self.space_checked = time.time()
            try:
                from velthon import sdcard
                sdcard.offer_if_low(s, C.save)
                sdcard.advise_monthly(s, C.save)
            except Exception:
                pass
        if len(given) > 500:
            today = time.strftime("%Y-%m-%d", now)
            self.given = {g for g in given if g.startswith(today)}
        q = C.quiet_now()
        if q != self.quiet_set:     # quiet hours: notifications stay quiet (medicines still come: they are urgent)
            dnd(q)
            self.quiet_set = q


def main():
    """On its own (older sessions): the same checks in a loop."""
    if C.single_instance("reminders") is None:
        return
    r = Reminders()
    while True:
        r.tick()
        time.sleep(30)


if __name__ == "__main__":
    main()
