#!/usr/bin/env python3
"""VELTHON's own files as Debian packages, and the apt repository that serves them (issue #5).

  velthon-pkg.py debs <includes.chroot> <out dir> <version> [--strip] [--repo-url URL --keyring FILE]
      Splits VELTHON's files into packages (see PACKAGES) and builds them with dpkg-deb.
      --strip removes the packaged files from <includes.chroot>, so the image gets them from the packages.
      --repo-url and --keyring (VELTHON's public key, packaging/velthon-archive-keyring.pgp) add the
      velthon-archive-keyring package, which turns on VELTHON's update repository on every PC.
  velthon-pkg.py repo <dir with .deb files> <repo dir> [--suite trixie]
      Writes a plain apt repository: pool/, dists/<suite>/main/binary-amd64/Packages(.gz) and Release.
      Signing Release (InRelease, Release.gpg) is done by tools/sign-repo.sh with VELTHON's offline key.

Debian's own packages update through the same Settings › Software updates button, so an installed PC
gets VELTHON fixes the moment this repository has a newer version (docs/updates.md)."""
import gzip, hashlib, os, shutil, subprocess, sys, tempfile, time

MAINTAINER = "VELTHON <hello@velthon.tech>"
HOMEPAGE = "https://velthon.tech"

# package -> (path prefixes relative to the image root, Depends, short description, long description)
# Order matters: a file goes to the first package with a matching prefix; velthon-desktop takes the rest.
PACKAGES = [
    ("velthon-branding",
     ["usr/share/themes/", "usr/share/plymouth/", "usr/share/grub/", "usr/share/fonts/", "usr/share/velthon/brand/",
      "usr/share/velthon/sky/", "usr/share/velthon/wallpapers/", "etc/calamares/branding/"],
     "", "VELTHON OS look: themes, wallpapers, boot screen and fonts",
     "Window and greeter themes, the VELTHON wallpapers and living sky, the boot screen,\n"
     "the VELTHON mark and the fonts the desktop uses (Roboto Condensed, Sofia Sans)."),
    ("velthon-hwdetect",
     ["usr/share/velthon/hw/", "usr/lib/velthon/velthon-hwdetect", "usr/lib/velthon/velthon-sound-fix",
      "usr/lib/velthon/velthon-initramfs", "etc/systemd/system/velthon-hwdetect.service", "etc/modprobe.d/", "etc/modules-load.d/"],
     "python3", "VELTHON OS hardware detection",
     "Detects the PC at every start and applies model fixes, drivers and the performance tier."),
    ("velthon-app-layers",
     ["usr/bin/velthon-android", "usr/bin/velthon-apk", "usr/bin/velthon-exe", "usr/bin/velthon-appimage",
      "usr/lib/velthon/velthon-android-root"],
     "velthon-desktop", "VELTHON OS app layers: Android, Windows and AppImage apps",
     "Starters for Android apps (Waydroid), Windows programs (Wine) and AppImages."),
    ("velthon-defaults",
     ["etc/", "usr/share/applications/mimeapps.list"],
     "nftables, unattended-upgrades, apparmor", "VELTHON OS default settings",
     "System settings VELTHON starts with: sign-in screen, memory and swap, keyboard, apps for each\n"
     "file type and the first-start settings for new people on this PC."),
    ("velthon-desktop", [""],
     "python3, python3-gi, python3-holidays, gir1.2-gtk-3.0, espeak-ng, poppler-utils, gir1.2-gtklayershell-0.1, gir1.2-gtksessionlock-0.1, libgtk-session-lock0, gir1.2-webkit2-4.1, velthon-branding, velthon-defaults, velthon-hwdetect",
     "VELTHON OS desktop: Home, Dock, All Apps, Store, Settings and the VELTHON apps",
     "The VELTHON desktop and its apps, written in Python with GTK."),
]
META = ("velthon-os", "velthon-desktop, velthon-branding, velthon-defaults, velthon-hwdetect, velthon-app-layers",
        "VELTHON OS (all of VELTHON's own packages)",
        "Installs every VELTHON package; updating it brings the whole of VELTHON up to date.")

# Settings files that another Debian package also ships: VELTHON's copy wins through dpkg-divert,
# and Debian's copy is kept next to it as <file>.debian.
DIVERT = ["etc/lightdm/lightdm-gtk-greeter.conf", "etc/default/earlyoom", "etc/default/zramswap", "etc/dconf/profile/user"]

POSTINST = {
    "velthon-desktop": """#!/bin/sh
set -e
python3 -m compileall -q /usr/lib/velthon >/dev/null 2>&1 || true
""",
    "velthon-defaults": """#!/bin/sh
set -e
command -v dconf >/dev/null && dconf update || true
[ -f /usr/share/applications/mimeapps.list ] && mkdir -p /etc/xdg && cp /usr/share/applications/mimeapps.list /etc/xdg/mimeapps.list || true
if [ -d /run/systemd/system ]; then systemctl daemon-reload || true; fi
systemctl enable velthon-update.timer velthon-tidy.timer velthon-cleanup.service >/dev/null 2>&1 || true
/usr/lib/velthon/velthon-admin login-screen >/dev/null 2>&1 || true
if [ -d /run/systemd/system ]; then systemctl start velthon-update.timer velthon-tidy.timer >/dev/null 2>&1 || true; systemctl start --no-block velthon-cleanup.service >/dev/null 2>&1 || true; fi
# security: firewall on, kernel and network hardening now, private home folders, Debian security fixes daily
systemctl enable velthon-firewall.service apparmor.service velthon-chrome.service >/dev/null 2>&1 || true
if [ -d /run/systemd/system ]; then
  systemctl restart velthon-firewall.service >/dev/null 2>&1 || true
  systemctl start --no-block velthon-chrome.service >/dev/null 2>&1 || true
  sysctl -q --system >/dev/null 2>&1 || true
fi
# start-up safety: a checked copy of the start-up file and the "VELTHON (safe start)" entry in the start menu
systemctl enable velthon-boot-ok.service >/dev/null 2>&1 || true
if [ ! -d /run/live/medium ] && [ -x /usr/sbin/update-grub ]; then
  v=$(uname -r); i=/boot/initrd.img-$v
  [ -s "$i" ] && lsinitramfs "$i" >/dev/null 2>&1 && cp -f "$i" "$i.velthon-good" && sync || true
  update-grub >/dev/null 2>&1 || true     # also brings Windows into the start menu on dual-start PCs
fi
sed -i 's/^#\\?\\s*HOME_MODE.*/HOME_MODE\\t0700/' /etc/login.defs 2>/dev/null || true
grep -q '^HOME_MODE' /etc/login.defs 2>/dev/null || printf 'HOME_MODE\\t0700\\n' >> /etc/login.defs
for h in /home/*; do
  [ -d "$h" ] || continue
  u=$(stat -c %u "$h"); [ "$u" -ge 1000 ] 2>/dev/null && chmod 0700 "$h" || true
done
""",
    "velthon-hwdetect": """#!/bin/sh
set -e
if [ -d /run/systemd/system ]; then systemctl daemon-reload || true; fi
systemctl enable velthon-hwdetect.service >/dev/null 2>&1 || true
# set this PC up now (sound drivers, model fixes) instead of waiting for the next start
[ -d /run/live/medium ] || /usr/lib/velthon/velthon-hwdetect --apply >/dev/null 2>&1 || true
""",
    # velthon-branding doesn't choose the boot screen (plymouth's own settings file made dpkg ask while the image was
    # built; the image's hook does that). It only brings a changed boot screen to the next start: the boot screen
    # lives inside the start-up file, which is rebuilt (checked, with the last good copy kept) when it changed.
    "velthon-branding": """#!/bin/sh
set -e
[ -d /run/live/medium ] && exit 0
mkdir -p /var/lib/velthon
# the boot menu's look (shown when another system is on the computer): the menu file is rebuilt when it changed
g=$(cat /usr/share/grub/themes/velthon/* 2>/dev/null | sha256sum | cut -c1-64)
if [ "$(cat /var/lib/velthon/bootmenu.sha 2>/dev/null)" != "$g" ] && command -v update-grub >/dev/null && [ -d /boot/grub ]; then
  update-grub >/dev/null 2>&1 && echo "$g" > /var/lib/velthon/bootmenu.sha || true
fi
f=/usr/share/plymouth/themes/velthon/logo.png; rec=/var/lib/velthon/bootscreen.sha
[ -f "$f" ] && [ -x /usr/lib/velthon/velthon-initramfs ] || exit 0
new=$(cat /usr/share/plymouth/themes/velthon/* 2>/dev/null | sha256sum | cut -c1-64)
[ "$(cat "$rec" 2>/dev/null)" = "$new" ] && exit 0
/usr/lib/velthon/velthon-initramfs >/dev/null 2>&1 && echo "$new" > "$rec" || true
""",
}
POSTRM = {
    "velthon-desktop": """#!/bin/sh
set -e
[ "$1" = remove ] || [ "$1" = purge ] && find /usr/lib/velthon -name __pycache__ -type d -prune -exec rm -rf {} + 2>/dev/null || true
""",
}


def version_ok(v):
    return v and v[0].isdigit() and all(c.isalnum() or c in ".+~-" for c in v)


def owner(rel):
    for name, prefixes, *_ in PACKAGES:
        for p in prefixes:
            if p == "" or rel == p or (p.endswith("/") and rel.startswith(p)):
                return name
    return "velthon-desktop"


def control(name, version, depends, short, long, size_kb, extra=""):
    lines = [f"Package: {name}", f"Version: {version}", "Architecture: all", f"Maintainer: {MAINTAINER}",
             f"Installed-Size: {size_kb}", "Section: misc", "Priority: optional", f"Homepage: {HOMEPAGE}"]
    if depends:
        lines.append(f"Depends: {depends}")
    lines.append(extra) if extra else None
    lines.append(f"Description: {short}")
    lines += [" " + (l if l else ".") for l in long.split("\n")]
    return "\n".join(l for l in lines if l) + "\n"


def build_debs(src, out, version, strip, repo_url=None, keyring=None):
    if not version_ok(version):
        sys.exit(f"bad version {version!r}")
    os.makedirs(out, exist_ok=True)
    files = {}
    for root, dirs, names in os.walk(src):
        dirs.sort()
        for n in sorted(names):
            full = os.path.join(root, n)
            rel = os.path.relpath(full, src)
            files.setdefault(owner(rel), []).append(rel)
    built = []
    with tempfile.TemporaryDirectory() as tmp:
        for name, _p, depends, short, long in PACKAGES:
            rels = files.get(name, [])
            if not rels:
                print(f"{name}: no files, skipped"); continue
            root = os.path.join(tmp, name)
            for rel in rels:
                dst = os.path.join(root, rel)
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copy2(os.path.join(src, rel), dst, follow_symlinks=False)
            # what the PC shows as its VELTHON version (Settings › Software updates, About)
            if name == "velthon-desktop":
                vdir = os.path.join(root, "usr/share/velthon"); os.makedirs(vdir, exist_ok=True)
                with open(os.path.join(vdir, "version"), "w") as f:
                    f.write(version + "\n")
            os.makedirs(os.path.join(root, "DEBIAN"))
            size = sum(os.path.getsize(os.path.join(dp, f)) for dp, _d, fs in os.walk(root) for f in fs) // 1024 + 1
            with open(os.path.join(root, "DEBIAN/control"), "w") as f:
                f.write(control(name, version, depends, short, long, size))
            conf = sorted("/" + r for r in rels if r.startswith("etc/"))
            if conf:
                with open(os.path.join(root, "DEBIAN/conffiles"), "w") as f:
                    f.write("\n".join(conf) + "\n")
            scripts = {"postinst": POSTINST.get(name), "postrm": POSTRM.get(name)}
            div = [d for d in DIVERT if d in rels]
            if div:
                pre = "#!/bin/sh\nset -e\nif [ \"$1\" = install ] || [ \"$1\" = upgrade ]; then\n"
                pre += "".join(f"  dpkg-divert --package {name} --add --rename --divert /{d}.debian /{d}\n" for d in div)
                scripts["preinst"] = pre + "fi\n"
                post = (scripts.get("postrm") or "#!/bin/sh\nset -e\n") + "if [ \"$1\" = remove ] || [ \"$1\" = abort-install ]; then\n"
                post += "".join(f"  dpkg-divert --package {name} --remove --rename --divert /{d}.debian /{d}\n" for d in div)
                scripts["postrm"] = post + "fi\n"
            for s, body in scripts.items():
                if body:
                    p = os.path.join(root, "DEBIAN", s)
                    with open(p, "w") as f:
                        f.write(body)
                    os.chmod(p, 0o755)
            deb = os.path.join(out, f"{name}_{version}_all.deb")
            subprocess.run(["dpkg-deb", "--root-owner-group", "-Zxz", "--build", root, deb], check=True, stdout=subprocess.DEVNULL)
            built.append((name, len(rels), deb))
        # VELTHON's update repository: its public key and the apt source that uses it
        meta_depends = META[1]
        if repo_url and keyring:
            name = "velthon-archive-keyring"
            root = os.path.join(tmp, name)
            os.makedirs(os.path.join(root, "usr/share/keyrings")); os.makedirs(os.path.join(root, "usr/share/velthon/apt"))
            os.makedirs(os.path.join(root, "DEBIAN"))
            shutil.copy(keyring, os.path.join(root, "usr/share/keyrings/velthon-archive-keyring.pgp"))
            # the apt source waits here; velthon-update-refresh puts it in /etc/apt once the address answers,
            # so apt (and the image build) never fails while the update repository isn't published yet
            with open(os.path.join(root, "usr/share/velthon/apt/velthon.sources"), "w") as f:
                f.write("# VELTHON OS updates (Settings > Software updates installs them with Debian's)\n"
                        f"Types: deb\nURIs: {repo_url}\nSuites: trixie\nComponents: main\n"
                        "Signed-By: /usr/share/keyrings/velthon-archive-keyring.pgp\n")
            with open(os.path.join(root, "DEBIAN/postinst"), "w") as f:
                f.write("#!/bin/sh\nset -e\n[ -x /usr/lib/velthon/velthon-update-refresh ] && /usr/lib/velthon/velthon-update-refresh enable-only >/dev/null 2>&1 || true\n")
            os.chmod(os.path.join(root, "DEBIAN/postinst"), 0o755)
            with open(os.path.join(root, "DEBIAN/control"), "w") as f:
                f.write(control(name, version, "", "VELTHON OS update repository and its signing key",
                                "The key VELTHON signs its packages with, and the apt source for VELTHON's updates.", 8))
            deb = os.path.join(out, f"{name}_{version}_all.deb")
            subprocess.run(["dpkg-deb", "--root-owner-group", "-Zxz", "--build", root, deb], check=True, stdout=subprocess.DEVNULL)
            built.append((name, 2, deb))
            meta_depends += ", velthon-archive-keyring"
        # the metapackage
        name, _depends, short, long = META
        depends = meta_depends
        # what's new: shown on laptops when this version is offered (apt checks it with VELTHON's key)
        notes_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "packaging", "release-notes.txt")
        try:
            notes = [l.strip() for l in open(notes_file, encoding="utf-8") if l.strip() and not l.lstrip().startswith("#")]
        except OSError:
            notes = []
        if notes:
            long += "\n\nWhat's new in this update:\n" + "\n".join("- " + n for n in notes[:8])
        root = os.path.join(tmp, name); os.makedirs(os.path.join(root, "DEBIAN"))
        with open(os.path.join(root, "DEBIAN/control"), "w") as f:
            f.write(control(name, version, depends.replace(", ", f" (= {version}), ") + f" (= {version})", short, long, 1))
        deb = os.path.join(out, f"{name}_{version}_all.deb")
        subprocess.run(["dpkg-deb", "--root-owner-group", "-Zxz", "--build", root, deb], check=True, stdout=subprocess.DEVNULL)
        built.append((name, 0, deb))
    for name, n, deb in built:
        print(f"{name} {version}: {n} files, {os.path.getsize(deb) // 1024} KB")
    if strip:
        for rels in files.values():
            for rel in rels:
                os.remove(os.path.join(src, rel))
        for root, dirs, names in os.walk(src, topdown=False):
            if root != src and not os.listdir(root):
                os.rmdir(root)
        left = sum(len(n) for _r, _d, n in os.walk(src))
        print(f"removed the packaged files from {src} ({left} left)")


def field(ctl, key):
    for line in ctl.splitlines():
        if line.startswith(key + ":"):
            return line.split(":", 1)[1].strip()
    return ""


def build_repo(debdir, repo, suite):
    pool = os.path.join(repo, "pool/main/v")
    os.makedirs(pool, exist_ok=True)
    bindir = os.path.join(repo, f"dists/{suite}/main/binary-amd64")
    os.makedirs(bindir, exist_ok=True)
    entries = []
    for deb in sorted(f for f in os.listdir(debdir) if f.endswith(".deb")):
        src = os.path.join(debdir, deb)
        name = deb.split("_")[0]
        dst_dir = os.path.join(pool, name); os.makedirs(dst_dir, exist_ok=True)
        dst = os.path.join(dst_dir, deb)
        if os.path.abspath(src) != os.path.abspath(dst):
            shutil.copy2(src, dst)
        ctl = subprocess.run(["dpkg-deb", "-f", dst], capture_output=True, text=True, check=True).stdout.rstrip("\n")
        data = open(dst, "rb").read()
        rel = os.path.relpath(dst, repo)
        entries.append(ctl + f"\nFilename: {rel}\nSize: {len(data)}\nMD5sum: {hashlib.md5(data).hexdigest()}\n"
                       f"SHA256: {hashlib.sha256(data).hexdigest()}\n")
    packages = "\n".join(entries).encode()
    open(os.path.join(bindir, "Packages"), "wb").write(packages)
    with gzip.GzipFile(os.path.join(bindir, "Packages.gz"), "wb", mtime=0) as g:
        g.write(packages)
    dist = os.path.join(repo, f"dists/{suite}")
    sums_md5, sums_sha = [], []
    for f in ("main/binary-amd64/Packages", "main/binary-amd64/Packages.gz"):
        d = open(os.path.join(dist, f), "rb").read()
        sums_md5.append(f" {hashlib.md5(d).hexdigest()} {len(d)} {f}")
        sums_sha.append(f" {hashlib.sha256(d).hexdigest()} {len(d)} {f}")
    release = (f"Origin: VELTHON\nLabel: VELTHON OS\nSuite: {suite}\nCodename: {suite}\n"
               f"Date: {time.strftime('%a, %d %b %Y %H:%M:%S UTC', time.gmtime())}\n"
               "Architectures: amd64 all\nComponents: main\nDescription: VELTHON OS packages\n"
               "MD5Sum:\n" + "\n".join(sums_md5) + "\nSHA256:\n" + "\n".join(sums_sha) + "\n")
    open(os.path.join(dist, "Release"), "w").write(release)
    print(f"repository {repo}: {len(entries)} packages in {suite}")


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) >= 4 and a[0] == "debs":
        opt = lambda k: a[a.index(k) + 1] if k in a else None
        build_debs(a[1], a[2], a[3], "--strip" in a, opt("--repo-url"), opt("--keyring"))
    elif len(a) >= 3 and a[0] == "repo":
        suite = a[a.index("--suite") + 1] if "--suite" in a else "trixie"
        build_repo(a[1], a[2], suite)
    else:
        sys.exit(__doc__)
