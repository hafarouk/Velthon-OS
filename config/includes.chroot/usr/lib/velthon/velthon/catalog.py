"""VELTHON Store search: one search across every place apps come from, each result with its source, maker and licence.

  Debian    — the system's own package archive (apt), installed with the administrator password
  Flathub   — Linux apps in a sandbox (flathub.org), installed for this user
  F-Droid   — open-source Android apps (f-droid.org), checked against F-Droid's signed list, installed in Android apps
  Windows   — winget's open catalogue (MIT licence); installers from each publisher's own address, checked, run with Wine
  Snap      — Ubuntu's Snap Store (snapcraft.io); the snap service is added the first time you install a snap
  AppImage  — AppImageHub (appimage.github.io); the app file comes from its developer's GitHub releases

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
    skip = r"(-dev$|-dbg$|-dbgsym$|-doc$|-data$|-common$|-l10n|-help-|-locale|-plugin|^lib|^gir1\.2-|^python3?-|^fonts-|^golang-|^node-|^ruby-|^r-cran-|^texlive)"
    for line in out.splitlines()[:400]:
        pkg, _, summary = line.partition(" - ")
        if re.search(skip, pkg):
            continue
        res.append({"source": "Debian", "id": pkg, "name": pkg, "summary": summary, "maker": "Debian", "licence": "see its licence"})
    ql = q.lower()
    res.sort(key=lambda r: (r["id"] != ql, not r["id"].startswith(ql), len(r["id"])))   # the app itself first
    return res[:limit]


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
                    "licence": h.get("project_license") or "see Flathub",
                    "verified": bool(h.get("verification_verified"))})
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


# ------------------------------------------------------------------ Windows (winget's open catalogue)
# Microsoft's winget package list is open (MIT licence). VELTHON reads its index for names, publishers and licences;
# each installer is downloaded from the publisher's own address in the manifest, checked against the manifest's
# SHA-256, and opened with Windows apps (Wine). Nothing is signed in to and no store account is used.
WINGET = "https://cdn.winget.microsoft.com/cache"


def _winget_db():
    import sqlite3
    import zipfile
    os.makedirs(CACHE, exist_ok=True)
    db = os.path.join(CACHE, "winget-index.db")
    if not os.path.exists(db) or time.time() - os.path.getmtime(db) > 86400:
        msix = os.path.join(CACHE, "winget-source.msix")
        with open(msix, "wb") as fh:
            fh.write(_get(WINGET + "/source.msix", timeout=120))
        with zipfile.ZipFile(msix) as z:
            with open(db + ".tmp", "wb") as fh:
                fh.write(z.read("Public/index.db"))
        os.replace(db + ".tmp", db)
        os.remove(msix)
    return sqlite3.connect(db)


def _winget_path(con, part):
    parts = []
    while part:
        row = con.execute("SELECT parent, pathpart FROM pathparts WHERE rowid = ?", (part,)).fetchone()
        if not row:
            break
        part, name = row
        parts.append(name)
    return "/".join(reversed(parts))


def windows(q, limit=12):
    con = _winget_db()
    rows = con.execute(
        "SELECT ids.id, names.name, versions.version, manifest.pathpart FROM manifest "
        "JOIN ids ON manifest.id = ids.rowid JOIN names ON manifest.name = names.rowid "
        "JOIN versions ON manifest.version = versions.rowid "
        "WHERE names.name LIKE ? OR ids.id LIKE ? ORDER BY names.name", (f"%{q}%", f"%{q}%")).fetchall()
    newest = {}
    for pid, name, ver, part in rows:      # newest version of each app
        def key(v):
            return [int(x) if x.isdigit() else 0 for x in re.split(r"[.-]", v)]
        if pid not in newest or key(ver) > key(newest[pid][1]):
            newest[pid] = (name, ver, part)
    res = []
    for pid, (name, ver, part) in list(newest.items())[:limit]:
        res.append({"source": "Windows", "id": pid, "name": name, "summary": f"Windows program, version {ver}, runs with Windows apps (Wine)",
                    "maker": pid.split(".")[0], "licence": "see the publisher", "manifest": _winget_path(con, part)})
    return res


def windows_install(pid):
    import hashlib
    import yaml
    hit = [r for r in windows(pid, 50) if r["id"] == pid]
    if not hit:
        return False, ["not found in the Windows catalogue"]
    man = yaml.safe_load(_get(WINGET + "/" + hit[0]["manifest"], timeout=60))
    inst = [i for i in (man.get("Installers") or []) if (i.get("InstallerType") or man.get("InstallerType") or "").lower()
            in ("exe", "msi", "nullsoft", "inno", "burn", "wix", "portable")]
    inst.sort(key=lambda i: {"x64": 0, "x86": 1}.get(i.get("Architecture"), 9))
    if not inst:
        try:
            from velthon import official
            o = official.lookup(man.get("PackageName", pid))
        except Exception:
            o = None
        if o:
            return False, [f"{o[0]} comes only from the Microsoft Store, which needs Windows. Use the official website as "
                           "an app or its Android app (App Center shows both), or Windows mode if this laptop has it."]
        return False, ["it comes only as a Microsoft Store package, which needs Windows (or Windows mode, where this "
                       "laptop can run it)"]
    i = inst[0]
    url = i.get("InstallerUrl", "")
    if not url.startswith("https://"):
        return False, ["the installer address isn't a secure https address"]
    data = _get(url, timeout=900)
    if hashlib.sha256(data).hexdigest().lower() != str(i.get("InstallerSha256", "")).lower():
        return False, ["the download didn't match the catalogue's checksum, so it wasn't opened"]
    name = os.path.basename(urllib.parse.urlparse(url).path) or (pid + ".exe")
    if not re.search(r"\.(exe|msi)$", name, re.I):
        name += ".msi" if (i.get("InstallerType") or "").lower() in ("msi", "wix") else ".exe"
    d = os.path.expanduser("~/Downloads")
    os.makedirs(d, exist_ok=True)
    path = os.path.join(d, name)
    with open(path, "wb") as fh:
        fh.write(data)
    import sys
    sys.path.insert(0, "/usr/lib/velthon")
    from velthon import trust
    trust.remember(trust.digest(path))    # the user chose it in the Store; checksum matched the catalogue
    kind = (i.get("InstallerType") or man.get("InstallerType") or "").lower()
    sw = dict(man.get("InstallerSwitches") or {}, **(i.get("InstallerSwitches") or {}))
    silent = sw.get("Silent") or sw.get("SilentWithProgress") or {
        "nullsoft": "/S", "inno": "/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /SP-", "msi": "/qn /norestart",
        "wix": "/qn /norestart", "burn": "/quiet /norestart"}.get(kind, "")
    needs = windows_needs(man, i)
    cmd = ["velthon-exe", "--space", pid.split(".")[-1] if "." in pid else pid, "--name", man.get("PackageName", pid)]
    if silent and kind != "portable":
        cmd += ["--silent", silent]
    if needs:
        cmd += ["--needs", " ".join(needs)]
    subprocess.Popen(cmd + [path])
    return True, [f"{man.get('PackageName', pid)} by {man.get('Publisher', 'its publisher')} ({man.get('License', 'see the publisher')}) "
                  + ("is installing" if silent else "is opening")]


# what winetricks adds before a program installs, from the catalogue's own list of what the program needs
_NEEDS = [(r"VCRedist\.2015|VCRedist\.2017|VCRedist\.2019|VCRedist\.2022|VCRedist\.2015\+", "vcrun2022"),
          (r"VCRedist\.2013", "vcrun2013"), (r"VCRedist\.2012", "vcrun2012"), (r"VCRedist\.2010", "vcrun2010"),
          (r"VCRedist\.2008", "vcrun2008"), (r"DotNet\.DesktopRuntime\.8|DotNet\.Runtime\.8", "dotnetdesktop8"),
          (r"DotNet\.DesktopRuntime\.7", "dotnetdesktop7"), (r"DotNet\.DesktopRuntime\.6|DotNet\.Runtime\.6", "dotnetdesktop6"),
          (r"DotNet\.Framework\.DeveloperPack_4|DotNet\.Framework\.4", "dotnet48"), (r"DirectX", "d3dx9"),
          (r"EdgeWebView2", "")]


def windows_needs(man, inst):
    deps = (inst.get("Dependencies") or man.get("Dependencies") or {})
    ids = [d.get("PackageIdentifier", "") for d in deps.get("PackageDependencies", []) or []]
    ids += deps.get("WindowsFeatures", []) or []
    out = []
    for x in ids:
        for pat, verb in _NEEDS:
            if re.search(pat, x, re.I) and verb and verb not in out:
                out.append(verb)
    # most Windows programs expect the common Windows fonts
    if "corefonts" not in out:
        out.insert(0, "corefonts")
    return out


# ------------------------------------------------------------------ Snap Store (Ubuntu's store)
def snap(q, limit=12):
    url = "https://api.snapcraft.io/v2/snaps/find?" + urllib.parse.urlencode(
        {"q": q, "fields": "title,summary,publisher,license,confinement"})
    req = urllib.request.Request(url, headers={**UA, "Snap-Device-Series": "16"})
    with urllib.request.urlopen(req, timeout=20) as r:
        data = json.loads(r.read())
    res = []
    for h in data.get("results", [])[:limit]:
        sn = h.get("snap", {})
        res.append({"source": "Snap", "id": h.get("name"), "name": sn.get("title") or h.get("name"),
                    "summary": sn.get("summary", ""), "maker": (sn.get("publisher") or {}).get("display-name") or "its publisher",
                    "licence": sn.get("license") or "see the Snap Store",
                    "verified": ((sn.get("publisher") or {}).get("validation") in ("verified", "starred"))})
    return res


def snap_install(name):
    if not re.match(r"^[a-z0-9][a-z0-9-]{0,39}$", name or ""):
        return False, ["bad snap name"]
    p = subprocess.run(["pkexec", "/usr/lib/velthon/velthon-admin", "snap-install", name], capture_output=True, text=True, timeout=7200)
    return p.returncode == 0, (p.stdout + p.stderr).strip().splitlines()[-1:] or [""]


# ------------------------------------------------------------------ AppImageHub
def _appimage_feed():
    os.makedirs(CACHE, exist_ok=True)
    f = os.path.join(CACHE, "appimagehub.json")
    if not os.path.exists(f) or time.time() - os.path.getmtime(f) > 86400:
        data = _get("https://appimage.github.io/feed.json", timeout=40)
        with open(f + ".tmp", "wb") as o:
            o.write(data)
        os.replace(f + ".tmp", f)
    return json.load(open(f)).get("items", [])


def _github_repo(item):
    for l in item.get("links") or []:
        u = l.get("url", "")
        if l.get("type") == "GitHub" and re.match(r"^[\w.-]+/[\w.-]+$", u):
            return u
        m = re.match(r"^https://github\.com/([\w.-]+/[\w.-]+)", u)
        if m:
            return m.group(1)
    return ""


def appimagehub(q, limit=12):
    ql = q.lower()
    res = []
    for it in _appimage_feed():
        name = it.get("name") or ""
        text = (name + " " + (it.get("description") or "")).lower()
        if ql not in text or not _github_repo(it):
            continue
        desc = re.sub(r"<[^>]+>", "", it.get("description") or "").strip().split("\n")[0][:160]
        authors = ", ".join(a.get("name", "") for a in (it.get("authors") or []) if a.get("name")) or "its developer"
        res.append({"source": "AppImage", "id": _github_repo(it), "name": name, "summary": desc, "maker": authors,
                    "licence": it.get("license") or "see its licence"})
    res.sort(key=lambda r: (r["name"].lower() != ql, not r["name"].lower().startswith(ql)))
    return res[:limit]


def appimage_install(repo):
    """The newest x86_64 AppImage from the developer's GitHub releases, added to All Apps."""
    if not re.match(r"^[\w.-]+/[\w.-]+$", repo or ""):
        return False, ["bad address"]
    rel = json.loads(_get(f"https://api.github.com/repos/{repo}/releases/latest"))
    assets = [a for a in rel.get("assets", []) if a.get("name", "").lower().endswith(".appimage")]
    pick = ([a for a in assets if re.search(r"x86[_-]64|amd64", a["name"], re.I)] or
            [a for a in assets if not re.search(r"arm|aarch64|i386|i686", a["name"], re.I)])
    if not pick:
        return False, ["This app has no download for this laptop yet."]
    a = pick[0]
    d = os.path.expanduser("~/Applications")
    os.makedirs(d, exist_ok=True)
    path = os.path.join(d, os.path.basename(a["name"]))
    data = _get(a["browser_download_url"], timeout=600)
    with open(path + ".part", "wb") as o:
        o.write(data)
    os.replace(path + ".part", path)
    os.chmod(path, 0o755)
    p = subprocess.run(["velthon-install-app", "--yes", path], capture_output=True, text=True)
    return p.returncode == 0, (p.stdout + p.stderr).strip().splitlines()[-1:] or [""]


SOURCES = {"Flathub": (flathub, flathub_install), "Debian": (debian, debian_install), "F-Droid": (fdroid, fdroid_install),
           "Snap": (snap, snap_install), "AppImage": (appimagehub, appimage_install), "Windows": (windows, windows_install)}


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
        kind = {"Debian": "deb", "Flathub": "flatpak", "F-Droid": "android", "Windows": "windows",
                "Snap": "snap", "AppImage": "appimage"}[source]
        if kind == "appimage":
            return ok, msg[0] if msg else ""          # velthon-install-app already recorded it
        key = kind + ":" + app_id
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
