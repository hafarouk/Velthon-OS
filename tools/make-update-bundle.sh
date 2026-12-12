#!/bin/sh
# VELTHON update as ONE file to double-click: VELTHON-Update-<version>.deb.
# It carries this build's VELTHON packages. Opening it (VELTHON Installer, Settings › Install an update file, or
# apt) installs it in seconds; its install script then applies the VELTHON packages in the background, once
# the package manager is free, and tells the person when it is done. Files, apps and settings stay.
#   tools/make-update-bundle.sh <dir with velthon-*.deb> <out dir>
set -e
IN=$1; OUT=$2
V=$(dpkg-deb -f "$(ls "$IN"/velthon-os_*.deb | head -1)" Version)
R=$(mktemp -d); chmod 755 "$R"; B=$R/usr/share/velthon/update-bundle
mkdir -p "$B" "$R/DEBIAN" "$OUT"
cp "$IN"/velthon-*.deb "$B/"
cat > "$B/apply.sh" <<'APPLY'
#!/bin/sh
# Applies the VELTHON packages in this bundle (started by velthon-update's install script).
B=/usr/share/velthon/update-bundle
LOG=/var/log/velthon-update.log
exec >>"$LOG" 2>&1
echo "== $(date) VELTHON update $(ls $B/velthon-os_*.deb)"
export DEBIAN_FRONTEND=noninteractive
apt-get -o DPkg::Lock::Timeout=900 update -qq || true
if apt-get -o DPkg::Lock::Timeout=900 install -y -o Dpkg::Options::=--force-confold \
     gir1.2-gtklayershell-0.1 gir1.2-gtksessionlock-0.1 libgtk-session-lock0 $B/velthon-*.deb; then
  title="VELTHON is up to date"; body="VELTHON $(cat /usr/share/velthon/version) is installed. Restart when it suits you to see everything new."
else
  title="The VELTHON update didn't finish"; body="Connect to the internet and open the update file again. Details: /var/log/velthon-update.log"
fi
/usr/lib/velthon/velthon-update-refresh enable-only 2>/dev/null || true
for d in /run/user/*; do
  u=$(stat -c %U "$d" 2>/dev/null) || continue; [ "$u" = root ] && continue
  runuser -u "$u" -- env DBUS_SESSION_BUS_ADDRESS="unix:path=$d/bus" WAYLAND_DISPLAY=wayland-0 XDG_RUNTIME_DIR="$d" \
    notify-send -a "VELTHON Update" -i software-update-available "$title" "$body" 2>/dev/null || true
done
APPLY
chmod 755 "$B/apply.sh"
cat > "$R/DEBIAN/control" <<CTL
Package: velthon-update
Version: $V
Architecture: all
Maintainer: VELTHON <updates@velthon.tech>
Section: admin
Priority: optional
Homepage: https://velthon.tech
Description: VELTHON update $V (double-click to install)
 Brings VELTHON on this PC up to $V. Your files, apps and settings stay.
CTL
cat > "$R/DEBIAN/postinst" <<'POST'
#!/bin/sh
set -e
# apply the bundled VELTHON packages once this install has finished (the package manager is busy until then)
if [ -d /run/systemd/system ] && command -v systemd-run >/dev/null; then
  systemd-run --quiet --unit="velthon-apply-update-$(date +%s)" --on-active=3 /usr/share/velthon/update-bundle/apply.sh || \
    { nohup /usr/share/velthon/update-bundle/apply.sh >/dev/null 2>&1 & }
else
  nohup /usr/share/velthon/update-bundle/apply.sh >/dev/null 2>&1 &
fi
echo "VELTHON update scheduled"
POST
chmod 755 "$R/DEBIAN/postinst"
# Proof it comes from VELTHON: a list of every file's SHA-256 (install script included), signed with VELTHON's key.
# Laptops check it with velthon-verify before installing anything (a changed or added file is refused).
( cd "$R" && find . -type f ! -path ./DEBIAN/control ! -name SHA256SUMS ! -name SHA256SUMS.asc | sed 's#^\./##' | sort \
    | while read -r f; do sha256sum "$f"; done > usr/share/velthon/update-bundle/SHA256SUMS )
if [ -n "$VELTHON_REPO_SIGNING_KEY" ]; then
  G=$(mktemp -d); printf '%s\n' "$VELTHON_REPO_SIGNING_KEY" | GNUPGHOME=$G gpg --batch --quiet --import
  GNUPGHOME=$G gpg --batch --yes --armor --detach-sign -o "$B/SHA256SUMS.asc" "$B/SHA256SUMS"
  GNUPGHOME=$G gpgconf --kill all 2>/dev/null; rm -rf "$G"; echo "update file signed"
else
  echo "::notice::update file unsigned (no signing key set up yet)"
fi
dpkg-deb --root-owner-group -Zxz --build "$R" "$OUT/VELTHON-Update-$(echo "$V" | tr '~+' '-.').deb" >/dev/null
ls -la "$OUT"
rm -rf "$R"
