"""Child accounts: an administrator gives a person a bedtime and hides apps from them (Settings › Users & password).
The rules are kept in /etc/velthon/family.json, which only an administrator can change; the child's own session
follows them (the reminders helper checks twice a minute)."""
import datetime as dt
import json
import os
import pwd
import subprocess

FILE = "/etc/velthon/family.json"


def load():
    try:
        return json.load(open(FILE))
    except Exception:
        return {}


def rules(user=None):
    user = user or pwd.getpwuid(os.getuid()).pw_name
    return load().get(user)


def hidden_apps(user=None):
    r = rules(user)
    return set(r.get("hidden", [])) if r else set()


def _mins(t):
    h, m = (t or "0:0").split(":")
    return int(h) * 60 + int(m)


def in_bedtime(r, now=None):
    now = now or dt.datetime.now()
    m = now.hour * 60 + now.minute
    a, b = _mins(r.get("bedtime", "21:00")), _mins(r.get("wake", "07:00"))
    return (a <= m or m < b) if a > b else (a <= m < b)


def minutes_to_bedtime(r, now=None):
    now = now or dt.datetime.now()
    return (_mins(r.get("bedtime", "21:00")) - (now.hour * 60 + now.minute)) % 1440


class Guard:
    """In a child's session: a notice 5 minutes before bedtime, the screen locked during it, hidden apps closed."""

    def __init__(self):
        self.warned = ""
        self.locked_at = 0

    def check(self):
        import time
        r = rules()
        if not r:
            return
        today = dt.date.today().isoformat()
        if r.get("bedtime"):
            if minutes_to_bedtime(r) == 5 and self.warned != today:
                self.warned = today
                subprocess.run(["notify-send", "-a", "VELTHON", "-u", "critical", "-i", "weather-clear-night",
                                "Bedtime in 5 minutes", "Save what you're doing. The laptop locks at " + r["bedtime"] + "."])
            if in_bedtime(r) and time.time() - self.locked_at > 240:
                self.locked_at = time.time()
                subprocess.run(["notify-send", "-a", "VELTHON", "-i", "weather-clear-night", "It's bedtime",
                                "The laptop is resting until " + r.get("wake", "07:00") + "."])
                subprocess.Popen(["velthon-session", "lock"], start_new_session=True)
        for app in r.get("hidden", []):                 # an app hidden from this person closes if it opens anyway
            subprocess.run(["wlrctl", "toplevel", "close", f"app_id:{app}"], capture_output=True)
