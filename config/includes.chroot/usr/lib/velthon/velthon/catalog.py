"""VELTHON Store search: one search across every place apps come from, each result with its source, maker and licence.

  Debian    — the system's own package archive (apt), installed with the administrator password
  Flathub   — Linux apps in a sandbox (flathub.org), installed for this user
  F-Droid   — open-source Android apps (f-droid.org), checked against F-Droid's signed list, installed in Android apps

Nothing here signs in anywhere or reads any store's private data. Each source is asked only when you search."""
import json
import os
import re
import subprocess
import time
import urllib.parse
import urllib.request

CACHE = os.path.expanduser("~/.cache/velthon/catalog")
UA = {"User-Agent": "VELTHON-Store/0.1"}


def _get(url, data=None, timeout=20):
    req = urllib.request.Request(url, data=data, headers={**UA, **({"Content-Type": "application/json"} if data else {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


# ------------------------------------------------------------------ Debian
def debian(q, limit=12):
    out = subprocess.run(["apt-cache", "search", "--names-only", q], capture_output=True, text=True, timeout=20).stdout
    res = []
    for line in out.splitlines()[:200]:
        pkg, _, summary = line.partition(" - ")
        if re.search(r"(-dev|-dbg|-doc|-data|-common|^lib)", pkg):
            continue
        res.append({"source": "Debian", "id": pkg, "name": pkg, "summary": summary, "maker": "Debian", "licence": "see its licence"})
        if len(res) >= limit:
            break
    return res


def debian_install(pkg):
    p = subprocess.run(["pkexec", "/usr/lib/velthon/velthon-admin", "apt-install", pkg], capture_output=True, text=True, timeout=7200)
    return p.returncode == 0, (p.stdout + p.stderr).strip().splitlines()[-1:] or [""]


# ------------------------------------------------------------------ Flathub
def flathub(q, limit=12):
    body = json.dumps({"query": q, "hits_per_page": limit}).encode()
    data = json.loads(_get("https://flathub.org/api/v2/search", body))
    res = []
    for h in data.get("hits", [])[:limit]:
        res.append({"source": "Flathub", "id": h.get("app_id"), "name": h.get("name") or h.get("app_id"),
                    "summary": h.get("summary", ""), "maker": h.get("developer_name") or "its developer",
                    "licence": h.get("project_license") or "see Flathub"})
    return res


def flathub_install(app_id):
    if not re.match(r"^[A-Za-z0-9_.-]+$", app_id or ""):
        return False, ["bad app id"]
    subprocess.run(["flatpak", "remote-add", "--user", "--if-not-exists", "flathub",
                    "https://dl.flathub.org/repo/flathub.flatpakrepo"], capture_output=True)
    p = subprocess.run(["flatpak", "install", "--user", "-y", "--noninteractive", "flathub", app_id], capture_output=True, text=True)
    return p.returncode == 0, (p.stderr or p.stdout).strip().splitlines()[-1:] or [""]


# ------------------------------------------------------------------ F-Droid
FDROID = "https://f-droid.org/repo"


def _fdroid_index():
    """F-Droid's list of apps (index-v2), kept for a day."""
    os.makedirs(CACHE, exist_ok=True)
    f = os.path.join(CACHE, "fdroid-index-v2.json")
    if not os.path.exists(f) or time.time() - os.path.getmtime(f) > 86400:
        data = _get(FDROID + "/index-v2.json", timeout=120)
        with open(f + ".tmp", "wb") as fh:
            fh.write(data)
        os.replace(f + ".tmp", f)
    return json.load(open(f))


def _en(d):
    if isinstance(d, dict):
        return d.get("en-US") or next(iter(d.values()), "")
    return d or ""


def fdroid(q, limit=12):
    idx = _fdroid_index()
    ql = q.lower()
    res = []
    for pkg, p in idx.get("packages", {}).items():
        m = p.get("metadata", {})
        name, summary = _en(m.get("name")), _en(m.get("summary"))
        if ql in name.lower() or ql in pkg.lower() or ql in summary.lower():
            res.append({"source": "F-Droid", "id": pkg, "name": name or pkg, "summary": summary,
                        "maker": m.get("authorName") or "its developer", "licence": m.get("license") or "see F-Droid",
                        "score": 0 if ql in name.lower() else 1})
    res.sort(key=lambda r: (r["score"], r["name"].lower()))
    return res[:limit]


def fdroid_install(pkg):
    """Download the newest version, check it against F-Droid's list (SHA-256), then install it in Android apps."""
    p = _fdroid_index().get("packages", {}).get(pkg)
    if not p:
        return False, ["not found in F-Droid"]
    versions = sorted(p.get("versions", {}).values(), key=lambda v: v.get("manifest", {}).get("versionCode", 0), reverse=True)
    if not versions:
        return False, ["no version to install"]
    f = versions[0]["file"]
    data = _get(FDROID + f["name"], timeout=300)
    import hashlib
    if hashlib.sha256(data).hexdigest() != f.get("sha256"):
        return False, ["the download didn't match F-Droid's list, so it wasn't installed"]
    os.makedirs(CACHE, exist_ok=True)
    apk = os.path.join(CACHE, os.path.basename(f["name"]))
    with open(apk, "wb") as fh:
        fh.write(data)
    r = subprocess.run(["python3", "/usr/lib/velthon/velthon/android.py", "apk", apk], capture_output=True, text=True)
    return r.returncode == 0, [(r.stdout + r.stderr).strip().splitlines()[-1] if (r.stdout + r.stderr).strip() else "installed"]


SOURCES = {"Debian": (debian, debian_install), "Flathub": (flathub, flathub_install), "F-Droid": (fdroid, fdroid_install)}


def search(q, sources=None, limit=8):
    """Results from every source; a source that can't be reached gives an error line instead of results."""
    results, errors = [], []
    for name in sources or SOURCES:
        try:
            results += SOURCES[name][0](q, limit)
        except Exception as e:
            errors.append(f"{name}: {e.__class__.__name__}")
    return results, errors


def install(source, app_id):
    ok, msg = SOURCES[source][1](app_id)
    if ok:
        sys_path = "/usr/lib/velthon"
        import sys
        sys.path.insert(0, sys_path)
        from velthon import installer
        kind = {"Debian": "deb", "Flathub": "flatpak", "F-Droid": "android"}[source]
        key = {"deb": "deb:", "flatpak": "flatpak:", "android": "android:"}[kind] + app_id
        installer.record({"key": key, "kind": kind, "name": app_id, "source": source,
                          **({"package": app_id} if kind == "deb" else {"app": app_id} if kind == "flatpak" else {})})
    return ok, msg[0] if msg else ""


if __name__ == "__main__":   # velthon-store-search <words>  (also used by the laptop test)
    import sys
    if len(sys.argv) > 2 and sys.argv[1] == "--install":
        ok, m = install(sys.argv[2], sys.argv[3])
        print(("OK " if ok else "FAIL ") + m)
        sys.exit(0 if ok else 1)
    res, err = search(" ".join(sys.argv[1:]) or "editor")
    for r in res:
        print(f"{r['source']}\t{r['id']}\t{r['name']}\t{r['maker']}\t{r['licence']}")
    for e in err:
        print("ERROR\t" + e)
