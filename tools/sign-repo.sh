#!/bin/sh
# Signs a VELTHON apt repository made by tools/velthon-pkg.py repo (issue #5):
# writes dists/<suite>/InRelease and Release.gpg next to Release.
#   tools/sign-repo.sh <repo dir> [suite]
# The key comes from $VELTHON_REPO_SIGNING_KEY (an ASCII-armoured signing subkey, see docs/updates.md).
# It is imported into a throw-away keyring that is deleted when this script ends.
set -e
REPO=$1; SUITE=${2:-trixie}
[ -f "$REPO/dists/$SUITE/Release" ] || { echo "no $REPO/dists/$SUITE/Release"; exit 1; }
[ -n "$VELTHON_REPO_SIGNING_KEY" ] || { echo "VELTHON_REPO_SIGNING_KEY is not set: repository left unsigned"; exit 2; }
GNUPGHOME=$(mktemp -d); export GNUPGHOME
trap 'gpgconf --kill all 2>/dev/null; rm -rf "$GNUPGHOME"' EXIT
printf '%s\n' "$VELTHON_REPO_SIGNING_KEY" | gpg --batch --quiet --import
cd "$REPO/dists/$SUITE"
rm -f InRelease Release.gpg
gpg --batch --yes --digest-algo SHA512 --clearsign -o InRelease Release
gpg --batch --yes --digest-algo SHA512 -abs -o Release.gpg Release
gpg --batch --verify InRelease >/dev/null 2>&1 && echo "signed $REPO/dists/$SUITE (InRelease, Release.gpg)"
