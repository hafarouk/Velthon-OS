#!/bin/bash
# Builds the VELTHON OS USB image (runs inside a Debian 13 container).
set -e
apt-get update -qq
apt-get install -y -qq live-build debootstrap xorriso squashfs-tools mtools dosfstools grub-efi-amd64-bin grub-pc-bin syslinux syslinux-common isolinux cpio zstd grub-common fonts-inter python3 curl ca-certificates >/dev/null
# VELTHON boot-menu fonts (Inter, turned into GRUB fonts)
mkdir -p /w/work/config/velthon-boot
for w in Regular:14 Medium:18 Bold:18; do
  f=$(fc-list 2>/dev/null | grep -i "/Inter-${w%%:*}\." | cut -d: -f1 | head -1); [ -n "$f" ] || f=$(find /usr/share/fonts -iname "Inter-${w%%:*}.*tf" | head -1)
  [ -n "$f" ] && grub-mkfont -n Velthon -s ${w##*:} -o /w/work/config/velthon-boot/velthon-${w%%:*}-${w##*:}.pf2 "$f" && echo "font $f -> ${w}" || echo "no Inter ${w}"
done
# the same boot menu on installed PCs (shown for 5 s when another system such as Windows is on the computer)
T=/w/work/config/includes.chroot/usr/share/grub/themes/velthon; mkdir -p $T
cp /w/work/config/velthon-boot/theme.txt /w/work/config/velthon-boot/logo.png /w/work/config/velthon-boot/sel_*.png $T/
for f in /w/work/config/velthon-boot/velthon-Regular-14.pf2 /w/work/config/velthon-boot/velthon-Medium-18.pf2; do [ -f $f ] && cp $f $T/; done
# VELTHON's own files go into the image as Debian packages, so installed PCs update them like any other
# package (issue #5). Version: VERSION with "-" as "~" (sorts before the final release) plus the build number.
V=$(cat /w/VERSION)
PV="$(echo "$V" | sed 's/-/~/')+b${GITHUB_RUN_NUMBER:-0}"
[ -f /w/packaging/repo.conf ] && . /w/packaging/repo.conf   # REPO_URL=... once VELTHON publishes its update repository
KEYS=""; [ -n "$REPO_URL" ] && [ -s /w/packaging/velthon-archive-keyring.pgp ] && KEYS="--repo-url $REPO_URL --keyring /w/packaging/velthon-archive-keyring.pgp"
# the on-screen keyboard for every app: a tiny Wayland input method that shows VELTHON's keyboard when any app's
# text box is focused (tools/velthon-imwatch.c, built here against the input-method-v2 protocol)
apt-get install -y -qq gcc libc6-dev libwayland-dev libwayland-bin >/dev/null 2>&1 || true
if sh /w/tools/build-imwatch.sh /w/work/config/includes.chroot/usr/lib/velthon/velthon-imwatch; then echo "VELTHON imwatch built"
else echo "VELTHON imwatch: not built"; fi
python3 /w/tools/velthon-pkg.py debs /w/work/config/includes.chroot /w/work/config/packages.chroot "$PV" --strip $KEYS
echo velthon-os > /w/work/config/package-lists/velthon-packages.list.chroot
rm -rf /w/velthon-debs && mkdir -p /w/velthon-debs && cp /w/work/config/packages.chroot/*.deb /w/velthon-debs/
# rclone's current release for Cloud accounts (Debian's 1.60 has no iCloud Drive): installed into the image by
# live-build from packages.chroot, after its SHA256 is checked against rclone's published list
RV=$(curl -fsSL https://downloads.rclone.org/version.txt 2>/dev/null | sed -n 's/^rclone v\([0-9.]*\).*/\1/p')
if [ -n "$RV" ] && curl -fsSL -o /tmp/rclone.deb "https://downloads.rclone.org/v$RV/rclone-v$RV-linux-amd64.deb" \
   && curl -fsSL -o /tmp/rclone.sums "https://downloads.rclone.org/v$RV/SHA256SUMS"; then
  want=$(grep "rclone-v$RV-linux-amd64.deb" /tmp/rclone.sums | awk '{print $1}' | head -1)
  if [ -n "$want" ] && [ "$(sha256sum /tmp/rclone.deb | awk '{print $1}')" = "$want" ]; then
    cp /tmp/rclone.deb "/w/work/config/packages.chroot/rclone_${RV}_amd64.deb"; echo "VELTHON rclone $RV (checksum ok)"
  else echo "VELTHON rclone $RV: checksum mismatch, not used"; fi
else echo "VELTHON rclone: download failed (version '$RV')"; fi
cd /w/work
lb config \
  --distribution trixie --architectures amd64 \
  --archive-areas "main contrib non-free non-free-firmware" \
  --mirror-bootstrap http://deb.debian.org/debian --mirror-chroot http://deb.debian.org/debian --mirror-binary http://deb.debian.org/debian \
  --security true --updates true \
  --apt-recommends false \
  --debian-installer none \
  --binary-images iso-hybrid --bootloaders grub-efi,syslinux --uefi-secure-boot enable \
  --iso-volume "VELTHON" --iso-application "VELTHON OS" --iso-publisher "VELTHON - velthon.tech" \
  --bootappend-live "boot=live components quiet splash i915.enable_psr=0 username=velthon user-fullname=VELTHON hostname=velthon locales=en_US.UTF-8" \
  --firmware-binary false --firmware-chroot false \
  --linux-packages linux-image --linux-flavours amd64 \
  --chroot-squashfs-compression-type zstd \
  --memtest none --checksums sha256
lb build 2>&1 | tee /w/build.log | grep -E "^P:|^E:|Err:|error|Unable|unmet|VELTHON|menuentry|submenu|font " || true
ls -la
iso=$(ls *.iso | head -1)
[ -n "$iso" ] || { echo "NO ISO"; tail -80 /w/build.log; exit 1; }
mv "$iso" "/w/VELTHON-OS-$V-amd64.iso"
ls -la "/w/VELTHON-OS-$V-amd64.iso"
# the image must carry VELTHON as packages (Settings › Software updates relies on it)
for pk in velthon-os velthon-desktop velthon-branding velthon-defaults velthon-hwdetect velthon-app-layers; do
  dpkg-query --admindir=chroot/var/lib/dpkg -W -f='${Package} ${Version} ${Status}\n' "$pk" | grep "install ok installed" \
    || { echo "NOT INSTALLED: $pk"; exit 1; }
done
# Every source package in the image with its exact version, for the GPL source image (see .github/workflows/iso.yml)
dpkg-query --admindir=chroot/var/lib/dpkg -W -f='${source:Package} ${source:Version}\n' | sort -u > /w/source-packages.txt
echo "source packages: $(wc -l < /w/source-packages.txt)"
cp chroot/usr/share/velthon/legal/licences.tsv /w/licences.tsv 2>/dev/null || echo "no licences.tsv"
