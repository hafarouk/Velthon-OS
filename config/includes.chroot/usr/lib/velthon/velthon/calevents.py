"""Calendar events for the desktop: VELTHON's own Calendar, the accounts in Mail & Calendar (Exchange, Microsoft 365,
Google…) and public holidays, each with its status so the views can colour it: Busy, Tentative, Free, Out of office,
Holiday. Reading is cheap: files are parsed again only when they change."""
import datetime as dt
import glob
import json
import os
import re
import sqlite3

from velthon import common as C

# status → (name, colour)
STATUS = {
    "busy": ("Busy", "#2F6BFF"),
    "tentative": ("Tentative", "#F0B429"),
    "free": ("Free", "#14A37F"),
    "away": ("Out of office", "#8E5CF7"),
    "holiday": ("Holiday", "#E5484D"),
    # from Study (Student mode)
    "class": ("Class", "#4F7CFF"),
    "exam": ("Exam", "#FF8A1F"),
    "study": ("Study", "#14A37F"),
}
ORDER = ["busy", "tentative", "free", "away", "holiday"]
OWN = os.path.expanduser("~/.local/share/velthon/events.json")
_cache = {"sig": None, "days": {}}


def color(status):
    return STATUS.get(status, STATUS["busy"])[1]


def name(status):
    return STATUS.get(status, STATUS["busy"])[0]


def _own():
    """VELTHON Calendar: {"2026-12-14": [["09:00", "Team meeting", "tentative"], …]} (status optional = busy)."""
    out = {}
    try:
        data = json.load(open(OWN))
    except Exception:
        return out
    for day, evs in data.items():
        for e in evs:
            t, what = (e + ["", ""])[:2]
            st = e[2] if len(e) > 2 and e[2] in STATUS else "busy"
            out.setdefault(day, []).append({"time": t, "title": what, "status": st, "source": "VELTHON"})
    return out


def _ics_sources():
    files = glob.glob(os.path.expanduser("~/.local/share/evolution/calendar/*/calendar.ics"))
    dbs = glob.glob(os.path.expanduser("~/.cache/evolution/calendar/*/cache.db"))
    return files, dbs


def _ics_texts(files, dbs):
    for f in files:
        try:
            yield open(f, errors="ignore").read()
        except OSError:
            pass
    for db in dbs:
        try:
            con = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=1)
            for (txt,) in con.execute("SELECT ECacheOBJ FROM ECacheObjects"):
                if txt:
                    yield txt
            con.close()
        except Exception:
            pass


def _when(line):
    """DTSTART;TZID=…:20261214T090000 / DTSTART:20261214T140000Z / DTSTART;VALUE=DATE:20261214 → (date, "HH:MM" or "")."""
    v = line.split(":", 1)[1].strip()
    try:
        if "T" not in v:
            return dt.datetime.strptime(v[:8], "%Y%m%d").date(), ""
        t = dt.datetime.strptime(v[:15], "%Y%m%dT%H%M%S")
        if v.endswith("Z"):
            t = t.replace(tzinfo=dt.timezone.utc).astimezone().replace(tzinfo=None)
        return t.date(), t.strftime("%H:%M")
    except ValueError:
        return None, ""


def _parse(text, out):
    text = re.sub(r"\r?\n[ \t]", "", text)              # unfold long lines
    for blk in re.findall(r"BEGIN:VEVENT(.*?)END:VEVENT", text, re.S):
        f = {}
        for line in blk.splitlines():
            k = line.split(":", 1)[0].split(";", 1)[0].upper()
            if k and k not in f:
                f[k] = line
        if "DTSTART" not in f:
            continue
        day, tm = _when(f["DTSTART"])
        if not day:
            continue
        title = f.get("SUMMARY", "SUMMARY:Event").split(":", 1)[1].replace("\\,", ",").replace("\\n", " ").strip()
        stat = f.get("STATUS", ":").split(":", 1)[1].strip().upper()
        if stat == "CANCELLED":
            continue
        ms = f.get("X-MICROSOFT-CDO-BUSYSTATUS", ":").split(":", 1)[1].strip().upper()
        transp = f.get("TRANSP", ":").split(":", 1)[1].strip().upper()
        st = ("away" if ms == "OOF" else "tentative" if ms == "TENTATIVE" or stat == "TENTATIVE"
              else "free" if ms == "FREE" or transp == "TRANSPARENT" else "busy")
        out.setdefault(day.isoformat(), []).append({"time": tm, "title": title, "status": st, "source": "account"})


def _all():
    files, dbs = _ics_sources()
    from velthon import studydata
    paths = [OWN, studydata.FILE] + files + dbs
    sig = tuple((p, os.path.getmtime(p)) for p in paths if os.path.exists(p)) + (dt.date.today().isoformat(),)
    if sig != _cache["sig"]:
        days = _own()
        for txt in _ics_texts(files, dbs):
            _parse(txt, days)
        try:                                   # classes, exams and study sessions from Study
            for day, evs in studydata.calendar_events().items():
                days.setdefault(day, []).extend(evs)
        except Exception:
            pass
        _cache.update(sig=sig, days=days)
    return _cache["days"]


def on(day, holidays=True):
    """Events of one day (a date), all-day first, then by time."""
    evs = list(_all().get(day.isoformat(), []))
    if holidays:
        try:
            evs += [{"time": "", "title": h, "status": "holiday", "source": "holiday"} for h in C.holidays_on(day)]
        except Exception:
            pass
    return sorted(evs, key=lambda e: (e["time"] or "", e["title"]))


def upcoming(n=3, days=30):
    now = dt.datetime.now()
    out = []
    for i in range(days):
        d = now.date() + dt.timedelta(days=i)
        for e in on(d):
            if i == 0 and e["time"] and e["time"] < now.strftime("%H:%M"):
                continue
            out.append((d, e))
            if len(out) >= n:
                return out
    return out


def when_label(d, e):
    today = dt.date.today()
    day = "Today" if d == today else "Tomorrow" if d == today + dt.timedelta(days=1) else d.strftime("%a %b %-d")
    return f"{day} {e['time']}".strip()


def dot_pixbuf(status, size=8):
    from gi.repository import GdkPixbuf
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}">'
           f'<circle cx="{size / 2}" cy="{size / 2}" r="{size / 2 - 0.5}" fill="{color(status)}"/></svg>')
    ld = GdkPixbuf.PixbufLoader.new_with_type("svg")
    ld.write(svg.encode())
    ld.close()
    return ld.get_pixbuf()


def chip_css():
    """CSS for event chips: a coloured bar on the left; tentative is drawn with a dashed outline, like Outlook."""
    rules = []
    for k, (_n, c) in STATUS.items():
        if k == "tentative":
            rules.append(f".ev-{k} {{ background: transparent; border: 1px dashed {c}; border-left: 3px solid {c}; "
                         f"border-radius: 6px; padding: 3px 8px; }}")
        else:
            rules.append(f".ev-{k} {{ background: {C.with_alpha(c, 0.16)}; border-left: 3px solid {c}; "
                         f"border-radius: 6px; padding: 3px 8px; }}")
    return "\n".join(rules)
