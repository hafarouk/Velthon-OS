#!/bin/bash
# Builds the VELTHON OS USB image (runs inside a Debian 13 container).
set -e
apt-get update -qq
apt-get install -y -qq live-build debootstrap xorriso squashfs-tools mtools dosfstools grub-efi-amd64-bin grub-pc-bin syslinux syslinux-common isolinux cpio zstd grub-common fonts-inter >/dev/null
# VELTHON boot-menu fonts (Inter, turned into GRUB fonts)
mkdir -p /w/work/config/velthon-boot
for w in Regular:14 Medium:18 Bold:18; do
  f=$(fc-list 2>/dev/null | grep -i "/Inter-${w%%:*}\." | cut -d: -f1 | head -1); [ -n "$f" ] || f=$(find /usr/share/fonts -iname "Inter-${w%%:*}.*tf" | head -1)
  [ -n "$f" ] && grub-mkfont -n Velthon -s ${w##*:} -o /w/work/config/velthon-boot/velthon-${w%%:*}-${w##*:}.pf2 "$f" && echo "font $f -> ${w}" || echo "no Inter ${w}"
done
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
  --bootappend-live "boot=live components quiet splash username=velthon user-fullname=VELTHON hostname=velthon locales=en_US.UTF-8" \
  --firmware-binary false --firmware-chroot false \
  --linux-packages linux-image --linux-flavours amd64 \
  --chroot-squashfs-compression-type zstd \
  --memtest none --checksums sha256
lb build 2>&1 | tee /w/build.log | grep -E "^P:|^E:|Err:|error|Unable|unmet|VELTHON|menuentry|submenu|font " || true
ls -la
iso=$(ls *.iso | head -1)
[ -n "$iso" ] || { echo "NO ISO"; tail -80 /w/build.log; exit 1; }
V=$(cat /w/VERSION)
mv "$iso" "/w/VELTHON-OS-$V-amd64.iso"
ls -la "/w/VELTHON-OS-$V-amd64.iso"
# Every source package in the image with its exact version, for the GPL source image (see .github/workflows/iso.yml)
dpkg-query --admindir=chroot/var/lib/dpkg -W -f='${source:Package} ${source:Version}\n' | sort -u > /w/source-packages.txt
echo "source packages: $(wc -l < /w/source-packages.txt)"
cp chroot/usr/share/velthon/legal/licences.tsv /w/licences.tsv 2>/dev/null || echo "no licences.tsv"
