"""VELTHON Study: the timetable, exams and homework, and a study plan made from them. Shared by the Study app, the
Today page, the Calendar (classes, exams and study sessions show there) and the reminders.

~/.local/share/velthon/study.json
  classes:  [{"day": 0-6 (Mon=0), "start": "09:00", "end": "10:30", "subject": "Maths", "room": "B12"}]
  exams:    [{"date": "2026-12-20", "time": "09:00", "subject": "Maths", "kind": "Exam|Quiz|Homework|Project", "done": false}]
  plan:     {"minutes_per_day": 90, "from": "17:00", "to": "21:00", "block": 45, "days_before": 10}
  sessions: [{"date": "2026-12-18", "time": "17:00", "minutes": 45, "subject": "Maths", "for": "Exam 2026-12-20", "done": false}]
  remind:   {"class": 10, "exam_day_before": true, "exam_hour": true, "study": true}"""
import datetime as dt
import json
import os
import re
import shutil
import subprocess

FILE = os.path.expanduser("~/.local/share/velthon/study.json")
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
KINDS = ["Exam", "Quiz", "Homework", "Project"]
# a calm colour per subject, the same everywhere (timetable chips, plan, calendar dots)
PALETTE = ["#4F7CFF", "#14A37F", "#F0A020", "#E5484D", "#8E5CF7", "#16A6C9", "#D9508A", "#7A9A2E", "#C77D3A", "#5B6B8C"]
_cache = {"mtime": None, "data": None}


def empty():
    return {"classes": [], "exams": [], "sessions": [],
            "plan": {"minutes_per_day": 90, "from": "17:00", "to": "21:00", "block": 45, "days_before": 10},
            "remind": {"class": 10, "exam_day_before": True, "exam_hour": True, "study": True}}


def load():
    try:
        m = os.path.getmtime(FILE)
    except OSError:
        return empty()
    if m != _cache["mtime"]:
        try:
            d = json.load(open(FILE))
        except Exception:
            d = {}
        base = empty()
        base.update({k: v for k, v in d.items() if k in base})
        base["plan"] = {**empty()["plan"], **(d.get("plan") or {})}
        base["remind"] = {**empty()["remind"], **(d.get("remind") or {})}
        _cache.update(mtime=m, data=base)
    return json.loads(json.dumps(_cache["data"]))


def save(d):
    os.makedirs(os.path.dirname(FILE), exist_ok=True)
    tmp = FILE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(d, f, indent=1)
    os.replace(tmp, FILE)


def subjects(d=None):
    d = d or load()
    seen = []
    for x in d["classes"] + d["exams"]:
        s = (x.get("subject") or "").strip()
        if s and s not in seen:
            seen.append(s)
    return seen


def colour(subject, d=None):
    subs = subjects(d)
    i = subs.index(subject) if subject in subs else abs(hash(subject))
    return PALETTE[i % len(PALETTE)]


def _date(s):
    try:
        return dt.date.fromisoformat(s)
    except (TypeError, ValueError):
        return None


def _mins(t):
    try:
        h, m = t.split(":")
        return int(h) * 60 + int(m)
    except (AttributeError, ValueError):
        return None


def _hhmm(m):
    return f"{m // 60:02d}:{m % 60:02d}"


# ------------------------------------------------------------------ what's next
def classes_on(day, d=None):
    d = d or load()
    return sorted((c for c in d["classes"] if c.get("day") == day.weekday()), key=lambda c: c.get("start", ""))


def next_class(d=None, now=None):
    d = d or load()
    now = now or dt.datetime.now()
    for i in range(8):
        day = now.date() + dt.timedelta(days=i)
        for c in classes_on(day, d):
            if i == 0 and c.get("end", c.get("start", "")) <= now.strftime("%H:%M"):
                continue
            return day, c
    return None


def upcoming_exams(d=None, include_done=False):
    d = d or load()
    today = dt.date.today()
    out = [e for e in d["exams"] if _date(e.get("date")) and _date(e["date"]) >= today and (include_done or not e.get("done"))]
    return sorted(out, key=lambda e: (e["date"], e.get("time") or ""))


def days_left(e):
    x = _date(e.get("date"))
    return (x - dt.date.today()).days if x else None


def calendar_events():
    """For the Calendar and Up next: {"YYYY-MM-DD": [{"time", "title", "status"}]} for the next 8 weeks."""
    d = load()
    out = {}
    today = dt.date.today()
    if d["classes"]:
        for i in range(56):
            day = today + dt.timedelta(days=i)
            for c in classes_on(day, d):
                room = f" · {c['room']}" if c.get("room") else ""
                out.setdefault(day.isoformat(), []).append(
                    {"time": c.get("start", ""), "title": f"{c.get('subject', 'Class')}{room}", "status": "class", "source": "Study"})
    for e in d["exams"]:
        if not e.get("done") and _date(e.get("date")):
            out.setdefault(e["date"], []).append(
                {"time": e.get("time", ""), "title": f"{e.get('kind', 'Exam')}: {e.get('subject', '')}", "status": "exam", "source": "Study"})
    for s in d["sessions"]:
        if not s.get("done") and _date(s.get("date")):
            out.setdefault(s["date"], []).append(
                {"time": s.get("time", ""), "title": f"Study {s.get('subject', '')} · {s.get('minutes', 45)} min", "status": "study",
                 "source": "Study"})
    return out


# ------------------------------------------------------------------ study plan
def make_plan(d=None, today=None):
    """Study sessions until each exam or deadline: free time between 'from' and 'to' each day, around classes, more
    sessions as a date comes closer. Done sessions are kept; the rest are planned again."""
    d = d or load()
    today = today or dt.date.today()
    p = d["plan"]
    block = max(20, int(p.get("block", 45)))
    per_day = max(block, int(p.get("minutes_per_day", 90)))
    lead = max(1, int(p.get("days_before", 10)))
    a, b = _mins(p.get("from", "17:00")) or 17 * 60, _mins(p.get("to", "21:00")) or 21 * 60
    kept = [s for s in d["sessions"] if s.get("done")]
    targets = [e for e in upcoming_exams(d) if days_left(e) is not None and days_left(e) >= 1]
    if not targets:
        d["sessions"] = kept
        return d
    # how much each target still needs (an exam more than a quiz, homework the least), weighted by closeness
    need = {}
    for e in targets:
        weight = {"Exam": 6, "Project": 5, "Quiz": 3, "Homework": 2}.get(e.get("kind", "Exam"), 4)
        need[id(e)] = weight
    sessions = []
    for i in range(0, max(days_left(e) for e in targets)):
        day = today + dt.timedelta(days=i)
        # free windows inside from–to, around today's classes
        busy = sorted((_mins(c.get("start")), _mins(c.get("end"))) for c in classes_on(day, d) if _mins(c.get("start")) is not None)
        free, t = [], a
        if i == 0:
            now = dt.datetime.now()
            t = max(t, now.hour * 60 + now.minute + 15)
        for s, e in busy:
            e = e or s + 60
            if s > t:
                free.append((t, min(s, b)))
            t = max(t, e)
        if t < b:
            free.append((t, b))
        budget = per_day
        # who studies today: targets in their lead window, closest first, those with most left first
        live = [e for e in targets if 0 < (_date(e["date"]) - day).days <= lead and need[id(e)] > 0]
        live.sort(key=lambda e: ((_date(e["date"]) - day).days, -need[id(e)]))
        k = 0
        for s, e in free:
            t = s
            while live and budget >= block and t + block <= e:
                tgt = live[k % len(live)]
                sessions.append({"date": day.isoformat(), "time": _hhmm(t), "minutes": block, "subject": tgt.get("subject", ""),
                                 "for": f"{tgt.get('kind', 'Exam')} {tgt['date']}", "done": False})
                need[id(tgt)] -= 1
                if need[id(tgt)] <= 0:
                    live.remove(tgt)
                else:
                    k += 1
                t += block + 10           # a short break between sessions
                budget -= block
    d["sessions"] = kept + sessions
    return d


def progress(d=None):
    """{subject: (done, total)} over the plan."""
    d = d or load()
    out = {}
    for s in d["sessions"]:
        a, t = out.get(s.get("subject", ""), (0, 0))
        out[s.get("subject", "")] = (a + (1 if s.get("done") else 0), t + 1)
    return out


# ------------------------------------------------------------------ a timetable from a photo
DAY_RE = re.compile(r"\b(mon|tue|tues|wed|thu|thur|thurs|fri|sat|sun)(day|sday|nesday|rsday|urday)?\b", re.I)
TIME_RE = re.compile(r"(\d{1,2})[:.h](\d{2})\s*(am|pm)?\s*(?:-|–|—|to|until)\s*(\d{1,2})[:.h](\d{2})\s*(am|pm)?", re.I)
DAY_KEYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


def ocr_ready():
    return shutil.which("tesseract") is not None


def ocr(path):
    """Text of a photo (tesseract, on this laptop: nothing is sent anywhere)."""
    p = subprocess.run(["tesseract", path, "-", "--psm", "6"], capture_output=True, text=True, timeout=180)
    return p.stdout


def _t(h, m, ap):
    h, m = int(h), int(m)
    if ap:
        ap = ap.lower()
        if ap == "pm" and h < 12:
            h += 12
        if ap == "am" and h == 12:
            h = 0
    elif 1 <= h <= 7:                 # "2:00-3:30" on a school timetable is afternoon
        h += 12
    return f"{h % 24:02d}:{m:02d}"


def _day(word):
    w = word.lower()[:3]
    return DAY_KEYS.index(w) if w in DAY_KEYS else None


def parse_timetable(text):
    """Classes found in a timetable's text. Two layouts: lines that name a day and a time ("Mon 9:00-10:30 Maths B12"),
    or a grid with the days across the top and a time at the start of each row ("9:00-10:00 Maths English Science…")."""
    classes = []
    header = []                     # day columns of a grid, in order
    current = None                  # a day heading on its own line ("Monday")
    for raw in text.splitlines():
        line = raw.strip(" |\t")
        if not line:
            continue
        days = [_day(m.group(0)) for m in DAY_RE.finditer(line)]
        days = [x for x in days if x is not None]
        tm = TIME_RE.search(line)
        if not tm:
            if len(days) >= 3:
                header = days
            elif len(days) == 1 and len(line.split()) <= 2:
                current = days[0]
            continue
        start, end = _t(tm.group(1), tm.group(2), tm.group(3)), _t(tm.group(4), tm.group(5), tm.group(6) or tm.group(3))
        rest = (line[:tm.start()] + " " + line[tm.end():]).strip(" -–|:,")
        if days:                    # "Mon 9:00-10:30 Maths Room 12"
            rest = DAY_RE.sub("", rest).strip(" -–|:,")
            subj, room = _subject_room(rest)
            if subj:
                classes.append({"day": days[0], "start": start, "end": end, "subject": subj, "room": room})
        elif header:                # grid row: one cell per day column
            cells = [c.strip() for c in re.split(r"\s{2,}|\t|\|", rest) if c.strip()]
            if len(cells) < len(header):
                cells = rest.split()
            for day, cell in zip(header, cells):
                if cell and cell not in ("-", "—", "free", "Free"):
                    subj, room = _subject_room(cell)
                    classes.append({"day": day, "start": start, "end": end, "subject": subj, "room": room})
        elif current is not None:   # under a "Monday" heading
            subj, room = _subject_room(rest)
            if subj:
                classes.append({"day": current, "start": start, "end": end, "subject": subj, "room": room})
    return classes


def _subject_room(text):
    m = re.search(r"\b(?:room|rm|r\.)\s*([A-Za-z]?\d+[A-Za-z]?)\b", text, re.I) or re.search(r"\b([A-Z]\d{1,3})\b$", text)
    room = m.group(1) if m else ""
    subj = (text[:m.start()] + text[m.end():]).strip(" -–,") if m else text.strip()
    subj = re.sub(r"\s{2,}", " ", subj)
    return subj[:40], room
