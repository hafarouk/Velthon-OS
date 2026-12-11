"""Church calendar, exactly as on the VELTHON launcher (Church.java): Coptic Orthodox (Coptic date, Orthodox Easter,
feasts and fasts of the Coptic year, monthly commemorations, saint of the day from the Synaxarium) or Catholic.
No verses. Settings › Church calendar chooses Coptic Orthodox, Catholic or Off."""
import datetime
import json
import os
import re
import threading
import time
import urllib.request

from velthon import common as C

NAMES = {
    "nativity": ("Nativity", "عيد الميلاد"),
    "theophany": ("Theophany", "عيد الغطاس"),
    "annunciation": ("Annunciation", "عيد البشارة"),
    "lent": ("Great Lent begins", "بداية الصوم الكبير"),
    "palm": ("Palm Sunday", "أحد الشعانين"),
    "thursday": ("Covenant Thursday", "خميس العهد"),
    "cross": ("Good Friday", "الجمعة العظيمة"),
    "resurrection": ("Feast of the Resurrection", "عيد القيامة"),
    "ascension": ("Ascension", "عيد الصعود"),
    "pentecost": ("Pentecost", "عيد العنصرة"),
    "jonah": ("Jonah's Fast begins", "بداية صوم يونان"),
    "jonah_end": ("Jonah's Passover", "فصح يونان"),
    "lazarus": ("Lazarus Saturday", "سبت لعازر"),
    "bright_sat": ("Bright Saturday", "سبت الفرح"),
    "thomas": ("Thomas Sunday", "أحد توما"),
    "apostles_fast": ("Apostles' Fast begins", "بداية صوم الرسل"),
    "circumcision": ("Feast of the Circumcision", "عيد الختان"),
    "cana": ("Wedding at Cana", "عرس قانا الجليل"),
    "temple": ("Entry into the Temple", "دخول المسيح الهيكل"),
    "egypt": ("Entry of the Lord into Egypt", "دخول المسيح أرض مصر"),
    "apostles": ("Feast of the Apostles", "عيد الرسل"),
    "mary_fast": ("St. Mary's Fast begins", "بداية صوم العذراء"),
    "transfiguration": ("Transfiguration", "عيد التجلي"),
    "assumption": ("Assumption of St. Mary", "صعود جسد العذراء"),
    "nayrouz": ("Nayrouz, Coptic New Year", "عيد النيروز"),
    "holycross": ("Feast of the Cross", "عيد الصليب"),
    "nativity_fast": ("Nativity Fast begins", "بداية صوم الميلاد"),
    "kiahk": ("Month of Kiahk begins", "بداية شهر كيهك"),
    "baptist": ("Martyrdom of St. John the Baptist", "استشهاد القديس يوحنا المعمدان"),
    "beasts": ("The Four Incorporeal Beasts", "الأربعة الحيوانات غير المتجسدين"),
    "michael": ("Feast of Archangel Michael", "عيد رئيس الملائكة ميخائيل"),
    "mina": ("Martyrdom of St. Mina", "استشهاد مار مينا العجايبي"),
    "priests": ("The 24 Priests", "الأربعة والعشرون قسيسًا"),
    "mary_temple": ("Presentation of St. Mary into the Temple", "دخول السيدة العذراء الهيكل"),
    "gabriel": ("Archangel Gabriel", "رئيس الملائكة غبريال"),
    "mary_dormition": ("Dormition of St. Mary", "نياحة السيدة العذراء"),
    "antony": ("Departure of St. Antony the Great", "نياحة الأنبا أنطونيوس"),
    "george": ("Martyrdom of St. George", "استشهاد مار جرجس"),
    "mark": ("Martyrdom of St. Mark the Apostle", "استشهاد مار مرقس الرسول"),
    "mary_nativity": ("Nativity of St. Mary", "ميلاد السيدة العذراء"),
    "raphael": ("Archangel Raphael", "رئيس الملائكة رافائيل"),
    "m_michael": ("Monthly commemoration of Archangel Michael", "تذكار رئيس الملائكة ميخائيل"),
    "m_mary": ("Monthly commemoration of St. Mary", "تذكار السيدة العذراء"),
    "ash": ("Ash Wednesday", "أربعاء الرماد"),
    "presentation": ("Presentation of the Lord", "تقدمة الرب للهيكل"),
    "assumption_c": ("Assumption of Mary", "انتقال العذراء"),
    "allsaints": ("All Saints", "عيد جميع القديسين"),
    "immaculate": ("Immaculate Conception", "الحبل بلا دنس"),
    "advent": ("Advent begins", "بداية زمن المجيء"),
    "Lent": ("الصوم الكبير", "Carême"),
    "Eastertide": ("الزمن الفصحي", "Temps pascal"),
    "Thout": ("Paopi", "Hathor"),
    "توت": ("بابة", "هاتور"),
}

MONTHS = ["Thout", "Paopi", "Hathor", "Kiahk", "Tobe", "Meshir", "Paremhat", "Paremoude", "Pashons", "Paoni", "Epip",
          "Mesori", "Pi Kogi Enavot"]
MONTHS_AR = ["توت", "بابة", "هاتور", "كيهك", "طوبة", "أمشير", "برمهات", "برمودة", "بشنس", "بؤونة", "أبيب", "مسرى", "النسيء"]


def calendar():
    return C.settings().get("church", "orthodox")       # "orthodox", "catholic" or "off"


def western_easter(y):
    a, b, c = y % 19, y // 100, y % 100
    d, e, f = b // 4, b % 4, (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month, day = (h + l - 7 * m + 114) // 31, ((h + l - 7 * m + 114) % 31) + 1
    return datetime.date(y, month, day)


def orthodox_easter(y):
    a, b, c = y % 4, y % 7, y % 19
    d = (19 * c + 15) % 30
    e = (2 * a + 4 * b - d + 34) % 7
    month, day = (d + e + 114) // 31, ((d + e + 114) % 31) + 1
    return datetime.date(y, month, day) + datetime.timedelta(days=13)


def _leap(y):
    return y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)


def _coptic_new_year(y):
    return datetime.date(y, 9, 12 if _leap(y + 1) else 11)


def coptic(day):
    """(month 1..13, day) in the Coptic calendar; month 13 is the little month (Nasie)."""
    y = day.year
    ny = _coptic_new_year(y)
    if day < ny:
        y -= 1
        ny = _coptic_new_year(y)
    n = (day - ny).days
    month = min(12, n // 30)
    m, d = month + 1, n - month * 30 + 1
    return (13, d - 30) if m == 12 and d > 30 else (m, d)


def coptic_date(day=None, arabic=False):
    """e.g. "Kiahk 2, 1743" (or the Arabic month name)."""
    day = day or datetime.date.today()
    y = day.year
    if day < _coptic_new_year(y):
        y -= 1
    m, d = coptic(day)
    return f"{d} {MONTHS_AR[m - 1]} {y - 283}" if arabic else f"{MONTHS[m - 1]} {d}, {y - 283}"


def _feast_on(day, orthodox):
    diff = (day - (orthodox_easter(day.year) if orthodox else western_easter(day.year))).days
    m, d = day.month, day.day
    fixed = {0: "resurrection", -7: "palm", -3: "thursday", -2: "cross", 39: "ascension", 49: "pentecost"}
    if diff in fixed:
        return fixed[diff]
    if orthodox:
        rel = {-69: "jonah", -66: "jonah_end", -55: "lent", -8: "lazarus", -1: "bright_sat", 7: "thomas", 50: "apostles_fast"}
        if diff in rel:
            return rel[diff]
        greg = {(1, 7): "nativity", (1, 14): "circumcision", (1, 19): "theophany", (1, 21): "cana", (8, 7): "mary_fast",
                (11, 25): "nativity_fast"}
        if (m, d) in greg:
            return greg[(m, d)]
        cm, cd = coptic(day)
        cop = {(1, 1): "nayrouz", (1, 2): "baptist", (1, 17): "holycross", (3, 8): "beasts", (3, 12): "michael",
               (3, 15): "mina", (3, 24): "priests", (4, 1): "kiahk", (4, 3): "mary_temple", (4, 22): "gabriel",
               (5, 21): "mary_dormition", (5, 22): "antony", (6, 8): "temple", (7, 10): "holycross", (7, 29): "annunciation",
               (8, 23): "george", (8, 30): "mark", (9, 1): "mary_nativity", (9, 24): "egypt", (10, 12): "michael",
               (11, 5): "apostles", (12, 13): "transfiguration", (12, 16): "assumption", (13, 3): "raphael"}
        return cop.get((cm, cd))
    if diff == -46:
        return "ash"
    greg = {(12, 25): "nativity", (1, 6): "theophany", (2, 2): "presentation", (3, 25): "annunciation",
            (8, 6): "transfiguration", (8, 15): "assumption_c", (9, 14): "holycross", (11, 1): "allsaints", (12, 8): "immaculate"}
    if (m, d) in greg:
        return greg[(m, d)]
    xmas = datetime.date(day.year, 12, 25)
    back = (xmas.isoweekday() % 7) or 7
    if (xmas - day).days == back + 21:
        return "advent"
    return None


def feast_of(day):
    """(id, English name) of the feast or monthly commemoration on a day, or None."""
    cal = calendar()
    if cal == "off":
        return None
    orth = cal == "orthodox"
    fid = _feast_on(day, orth)
    if not fid and orth:
        cd = coptic(day)[1]
        fid = "m_michael" if cd == 12 else "m_mary" if cd == 21 else None
    return (fid, NAMES[fid][0]) if fid else None


def today():
    """Today's feast (Christmas, Easter, Theophany and Pentecost last two days), or None."""
    cal = calendar()
    if cal == "off":
        return None
    t = datetime.date.today()
    fid = _feast_on(t, cal == "orthodox")
    if not fid:
        y = _feast_on(t - datetime.timedelta(days=1), cal == "orthodox")
        fid = y if y in ("nativity", "resurrection", "theophany", "pentecost") else None
    return (fid, NAMES[fid][0]) if fid else None


def upcoming(n=8):
    """[(date, id, name)] of the coming feasts, today first if it is one, within a year."""
    cal = calendar()
    out = []
    if cal == "off":
        return out
    d = datetime.date.today()
    for i in range(371):
        day = d + datetime.timedelta(days=i)
        fid = _feast_on(day, cal == "orthodox")
        if fid:
            out.append((day, fid, NAMES[fid][0]))
            if len(out) >= n:
                break
    return out


def season():
    """The church season or fast we are in today, or None."""
    cal = calendar()
    if cal == "off":
        return None
    t = datetime.date.today()
    orth = cal == "orthodox"
    diff = (t - (orthodox_easter(t.year) if orth else western_easter(t.year))).days
    if -7 <= diff <= -1:
        return "Holy Week"
    if orth:
        if -69 <= diff <= -67:
            return "Jonah's Fast"
        if -55 <= diff < -7:
            return "Great Lent"
        if 0 <= diff <= 49:
            return "The Holy Fifty Days"
        if diff >= 50 and t < datetime.date(t.year, 7, 12):
            return "Apostles' Fast"
        if t.month == 8 and 7 <= t.day <= 21:
            return "St. Mary's Fast"
        if (t.month == 11 and t.day >= 25) or t.month == 12 or (t.month == 1 and t.day <= 6):
            return "Nativity Fast"
        return None
    if -46 <= diff < -7:
        return "Lent"
    if 0 <= diff <= 49:
        return "Eastertide"
    return None


def fast_starts_tomorrow():
    """Name of a fast that begins tomorrow (for the evening-before reminder), or None."""
    if calendar() != "orthodox":
        return None
    fid = _feast_on(datetime.date.today() + datetime.timedelta(days=1), True)
    return NAMES[fid][0] if fid in ("jonah", "lent", "apostles_fast", "mary_fast", "nativity_fast") else None


# ---- the saint of the day (Synaxarium, from CopticChurch.net), fetched once a day and kept for offline use
SAINT_FILE = os.path.join(C.CACHE, "saint.json")


def saint():
    """Today's first commemoration, e.g. "The Departure of St. Justus", or None until it has been fetched."""
    if calendar() != "orthodox":
        return None
    m, d = coptic(datetime.date.today())
    try:
        j = json.load(open(SAINT_FILE))
        return j["name"] if j.get("day") == f"{m}_{d}" else None
    except Exception:
        return None


def fetch_saint(done=None):
    if calendar() != "orthodox":
        return

    def work():
        m, d = coptic(datetime.date.today())
        try:
            req = urllib.request.Request(f"https://copticchurch.net/synaxarium/{m}_{d}.html", headers={"User-Agent": "VELTHON-OS"})
            html = urllib.request.urlopen(req, timeout=15).read().decode("utf-8", "replace")
            items = []
            for t in re.findall(r'<a[^>]+href="#(?:\d+)"[^>]*>(.*?)</a>', html, re.S):
                t = re.sub(r"<[^>]+>", "", t).replace("&amp;", "&").replace("&#39;", "'").strip()
                if len(t) > 3 and t not in items:
                    items.append(t)
            if not items:
                for t in re.findall(r"<h3[^>]*>(.*?)</h3>", html, re.S):
                    t = re.sub(r"^\d+\.\s*", "", re.sub(r"<[^>]+>", "", t)).strip()
                    if len(t) > 3:
                        items.append(t)
            if items:
                os.makedirs(C.CACHE, exist_ok=True)
                json.dump({"day": f"{m}_{d}", "name": items[0], "all": items, "at": time.time()}, open(SAINT_FILE, "w"))
        except Exception:
            pass
        if done:
            from gi.repository import GLib
            GLib.idle_add(done)
    threading.Thread(target=work, daemon=True).start()


def church_line():
    """The launcher's line under the date: a feast day in gold, otherwise the Coptic date and today's saint."""
    f = today()
    if f:
        return "✦ " + f[1], True
    if calendar() != "orthodox":
        s = season()
        return (s, False) if s else (None, False)
    st = saint()
    if st:
        st = re.sub(r"^(?i:the)\s+", "", st).rstrip(".")
    cd = coptic_date()
    return (f"{cd}  ·  {st}" if st else cd), False
