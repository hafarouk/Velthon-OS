#!/bin/bash
# Full install test, like the owner's Acer Chromebook: VELTHON's installer puts VELTHON on an eMMC-style disk that
# held ChromeOS, then the installed system has to start on its own and bring up the desktop.
#   tools/install-check.sh VELTHON-OS-<version>-amd64.iso
# 1. The USB image starts with "velthon.test=install" on a UEFI laptop (MEM, DISK and RES; default 4 GB, 32 GB, 1366x768)
#    with an SD/eMMC disk.
#    Its self-test gives the disk a ChromeOS table, runs the installer with the keyboard (erase disk, a test user
#    who signs in automatically), checks what it wrote, and adds "velthon.test=boot" to the installed start menu.
# 2. The installed disk starts alone (no USB image; attached as an ordinary disk, because the virtual laptop's firmware
#    can't start from an SD card). Its self-test must report that it runs from the installed disk
#    with the Dock and Home running.
set -uo pipefail
ISO=$1; MEM=${MEM:-4096}; DISK=${DISK:-32G}; RES=${RES:-1366x768}; OUT=install-$MEM-$DISK; mkdir -p "$OUT"
# NET=offline: the laptop has no internet while installing (like Wi-Fi whose name lookup fails); nothing may be needed
NIC="user,model=virtio-net-pci"; [ "${NET:-}" = offline ] && NIC="$NIC,restrict=on" && echo "installing with no internet"
X=${RES%x*}; Y=${RES#*x}; echo "laptop: $MEM MB memory, $DISK eMMC, $RES screen"
res() { truncate -s 64M "$OUT/$1.img" && mkfs.vfat -n VTRESULTS "$OUT/$1.img" >/dev/null; }
collect() { mkdir -p "$OUT/$1"; mcopy -s -i "$OUT/$1.img" ::/ "$OUT/$1/" 2>/dev/null || true; }
check() {   # $1 phase dir, $2 the line that must be there
  local R=$OUT/$1/report.txt
  [ -f "$R" ] || { echo "::error::install test ($1): no report"; return 1; }
  sed -n '1,400p' "$R" | grep -E "^[0-9:]+ (OK|FAIL|INFO|PERF|NOSHOT)" | head -60
  grep -q "== done" "$R" || { echo "::error::install test ($1): the self-test did not finish"; return 1; }
  bad=$(grep -E "^[0-9:]+ (FAIL|NOSHOT) |Traceback \(most recent call last\)" "$R" || true)
  [ -z "$bad" ] || { echo "$bad" | while IFS= read -r l; do echo "::error::install test ($1): $l"; done; return 1; }
  grep -q "$2" "$R" || { echo "::error::install test ($1): expected '$2'"; return 1; }
}
7z e -y -o"$OUT" "$ISO" live/vmlinuz live/initrd.img >/dev/null
truncate -s "$DISK" "$OUT/emmc.img"
cp /usr/share/OVMF/OVMF_VARS_4M.fd "$OUT/vars.fd"
FW=(-drive if=pflash,format=raw,unit=0,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd -drive if=pflash,format=raw,unit=1,file="$OUT/vars.fd")

echo "== 1. install from the USB image"
res r1
timeout 5400 qemu-system-x86_64 -enable-kvm -cpu host -smp 2 -m "$MEM" -machine q35 "${FW[@]}" \
  -kernel "$OUT/vmlinuz" -initrd "$OUT/initrd.img" \
  -append "boot=live components quiet splash username=velthon user-fullname=VELTHON hostname=velthon velthon.test=install" \
  -drive file="$ISO",if=none,id=cd,media=cdrom,readonly=on -device ide-cd,drive=cd \
  -device sdhci-pci -drive if=none,id=sd,file="$OUT/emmc.img",format=raw,cache=unsafe,aio=threads -device sd-card,drive=sd \
  -drive file="$OUT/r1.img",format=raw,if=virtio \
  -device virtio-vga,xres=$X,yres=$Y -display none -device qemu-xhci -device usb-tablet -nic $NIC
echo "qemu exit $?"; collect r1
check r1 "OK install:" || exit 1

echo "== 2. start the installed system alone (with an 8 GB card plugged in, to use for apps)"
res r2
truncate -s 8G "$OUT/card.img"
timeout 900 qemu-system-x86_64 -enable-kvm -cpu host -smp 2 -m "$MEM" -machine q35 "${FW[@]}" \
  -drive file="$OUT/emmc.img",format=raw,if=none,id=d0 -device virtio-blk-pci,drive=d0,bootindex=0 \
  -drive file="$OUT/r2.img",format=raw,if=virtio \
  -device virtio-vga,xres=$X,yres=$Y -display none -device qemu-xhci -device usb-tablet -nic user,model=virtio-net-pci \
  -drive if=none,id=card,file="$OUT/card.img",format=raw,cache=unsafe -device usb-storage,drive=card,removable=on \
  -monitor unix:$OUT/mon.sock,server,nowait &
QPID=$!
for t in 20 45 90 150; do sleep $(( t - ${prev:-0} )); prev=$t; kill -0 $QPID 2>/dev/null || break
  echo "screendump $OUT/boot_$t.ppm" | socat - "UNIX-CONNECT:$OUT/mon.sock" >/dev/null 2>&1; done
wait $QPID; echo "qemu exit $?"
for f in "$OUT"/boot_*.ppm; do [ -f "$f" ] && convert "$f" "${f%.ppm}.png" && rm -f "$f"; done
collect r2
check r2 "OK started from the installed disk" || exit 1
echo "Installed onto the eMMC disk and started from it"
