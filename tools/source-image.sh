#!/bin/bash
# GPL source for a VELTHON OS image (runs inside a Debian 13 container, repo mounted at /w).
# Names are source package names (--only-source), so a binary package with the same name cannot hide one.
# Reads manifest/source-packages.txt ("<source package> <version>" per line, written by build.sh).
# FULL=0: check that every source package can be downloaded at the exact version; fail if one can't.
# FULL=1: also download them all and write VELTHON-OS-<version>-source.iso.
set -euo pipefail
cd /w
V=$(cat manifest/VERSION 2>/dev/null || cat VERSION)
export DEBIAN_FRONTEND=noninteractive
cat > /etc/apt/sources.list.d/velthon-src.sources <<'EOF'
Types: deb-src
URIs: http://deb.debian.org/debian
Suites: trixie trixie-updates trixie-backports
Components: main contrib non-free non-free-firmware
Signed-By: /usr/share/keyrings/debian-archive-keyring.pgp

Types: deb-src
URIs: http://deb.debian.org/debian-security
Suites: trixie-security
Components: main contrib non-free non-free-firmware
Signed-By: /usr/share/keyrings/debian-archive-keyring.pgp
EOF
apt-get update -qq

# VELTHON's own packages (velthon-*) are built from this repository, whose source goes in velthon-os-src.tar.gz.
# rclone (MIT) comes from rclone.org, not Debian: its source is the matching upstream release on GitHub.
mapfile -t WANT < <(awk 'NF==2 && $1 !~ /^velthon-/ && $1 != "rclone" {print $1 "=" $2}' manifest/source-packages.txt)
RCLONE_V=$(awk '$1 == "rclone" {print $2}' manifest/source-packages.txt)
echo "${#WANT[@]} source packages"

# Never in the image: Microsoft fonts or software, Google apps, ARM translation add-ons (issue #27)
banned=$(grep -iE '^(ttf-mscorefonts-installer|msttcorefonts|mscorefonts|teams|skype|google-chrome|chrome|opengapps|gapps|libndk|libhoudini|widevine)[^ ]* ' manifest/source-packages.txt || true)
[ -z "$banned" ] || { echo "::error::Not allowed in the image: $banned"; exit 1; }
[ -s manifest/licences.tsv ] && echo "$(wc -l < manifest/licences.tsv) packages have a licence entry"

# One call for all of them; if it fails, find the ones that are missing.
if ! apt-get source --only-source --print-uris "${WANT[@]}" > uris.txt 2> uris.err; then
  missing=()
  for p in "${WANT[@]}"; do
    apt-get source --only-source --print-uris "$p" >/dev/null 2>&1 || missing+=("$p")
  done
  printf '::error::No source found for %s\n' "${missing[@]}"
  echo "${#missing[@]} of ${#WANT[@]} source packages could not be found"
  exit 1
fi
files=$(grep -c "^'" uris.txt || true)
bytes=$(awk "/^'/ {s+=\$3} END {print s+0}" uris.txt)
echo "All ${#WANT[@]} source packages found: $files files, $((bytes / 1024 / 1024)) MB"

[ "${FULL:-0}" = 1 ] || exit 0

apt-get install -y -qq xorriso dpkg-dev curl ca-certificates >/dev/null
out=/w/source-tree
mkdir -p "$out/debian"
cd "$out/debian"
apt-get source --only-source --download-only -qq "${WANT[@]}"
if [ -n "$RCLONE_V" ] && ! apt-get source --only-source --download-only -qq "rclone=$RCLONE_V" 2>/dev/null; then
  curl -fsSL -o "rclone-$RCLONE_V.tar.gz" "https://github.com/rclone/rclone/archive/refs/tags/v$RCLONE_V.tar.gz" || echo "rclone source: see https://github.com/rclone/rclone"
fi
cd "$out"
cp /w/manifest/source-packages.txt .
cp /w/manifest/licences.tsv . 2>/dev/null || true
cp /w/velthon-os-src.tar.gz .
cat > README.txt <<EOF
VELTHON OS $V: complete source code

debian/                 the source of every Debian package in VELTHON-OS-$V-amd64.iso,
                        at the exact version in that image (.dsc, .orig and .debian files).
                        Unpack one with: dpkg-source -x <name>.dsc
source-packages.txt     the list of those packages and versions
licences.tsv            every binary package in the image with its licences (firmware included)
velthon-os-src.tar.gz   VELTHON's own files and build scripts for this release
EOF
cd /w
xorriso -as mkisofs -quiet -r -J -joliet-long -V "VELTHON_SRC" -o "VELTHON-OS-$V-source.iso" "$out"
ls -la "VELTHON-OS-$V-source.iso"
