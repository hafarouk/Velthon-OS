#!/bin/bash
# Start the VELTHON image the way a real PC does, through its own boot menu, and check that the desktop comes up.
#   tools/boot-check.sh bios|uefi|secureboot VELTHON-OS-<version>-amd64.iso
# BIOS: the isolinux menu (Tab, add "velthon.test=boot", Enter).
# UEFI and Secure Boot: the GRUB menu (c, then the kernel and initrd of the menu's own first entry).
# The image's self-test sees "velthon.test=boot", checks the desktop, writes report.txt to the results disk and
# switches off. The image is the first boot device (an empty results disk could otherwise stop an older BIOS).
# Fails unless the report is complete, clean and shows the expected boot mode.
set -uo pipefail
MODE=$1; ISO=$2
OUT=boot-$MODE; mkdir -p "$OUT"; SOCK=$OUT/mon.sock
truncate -s 64M "$OUT/results.img" && mkfs.vfat -n VTRESULTS "$OUT/results.img" >/dev/null
O=/usr/share/OVMF
case $MODE in
  bios)       want="OK boot mode: BIOS"; machine=q35; fw=() ;;
  uefi)       want="OK boot mode: UEFI secure boot off"; machine=q35; cp $O/OVMF_VARS_4M.fd "$OUT/vars.fd"
              fw=(-drive if=pflash,format=raw,unit=0,readonly=on,file=$O/OVMF_CODE_4M.fd -drive if=pflash,format=raw,unit=1,file="$OUT/vars.fd") ;;
  secureboot) want="OK boot mode: UEFI secure boot on"; machine=q35,smm=on; cp $O/OVMF_VARS_4M.ms.fd "$OUT/vars.fd"
              fw=(-global driver=cfi.pflash01,property=secure,value=on
                  -drive if=pflash,format=raw,unit=0,readonly=on,file=$O/OVMF_CODE_4M.secboot.fd -drive if=pflash,format=raw,unit=1,file="$OUT/vars.fd") ;;
  *) echo "mode: bios, uefi or secureboot"; exit 2 ;;
esac

key() { echo "sendkey $1" | socat - "UNIX-CONNECT:$SOCK" >/dev/null 2>&1; sleep 0.06; }
typetext() {
  local s=$1 c k i
  for ((i = 0; i < ${#s}; i++)); do
    c=${s:i:1}
    case $c in
      [a-z0-9]) k=$c ;; [A-Z]) k="shift-${c,,}" ;; ' ') k=spc ;; /) k=slash ;; .) k=dot ;; =) k=equal ;;
      -) k=minus ;; _) k=shift-minus ;; ,) k=comma ;; :) k=shift-semicolon ;; +) k=shift-equal ;;
      \$) k=shift-4 ;; \{) k=shift-bracket_left ;; \}) k=shift-bracket_right ;;
      *) echo "::error::can't type '$c'"; return 1 ;;
    esac
    key "$k"
  done
}
shot() { echo "screendump $OUT/$1.ppm" | socat - "UNIX-CONNECT:$SOCK" >/dev/null 2>&1; sleep 0.5; convert "$OUT/$1.ppm" "$OUT/$1.png" 2>/dev/null && rm -f "$OUT/$1.ppm"; }

timeout 1200 qemu-system-x86_64 -enable-kvm -cpu host -smp 2 -m 3584 -machine "$machine" "${fw[@]}" \
  -drive file="$ISO",if=none,id=cd,media=cdrom,readonly=on -device ide-cd,drive=cd,bootindex=0 \
  -drive file="$OUT/results.img",format=raw,if=none,id=res -device virtio-blk-pci,drive=res,bootindex=9 \
  -device virtio-vga -display none -device qemu-xhci -device usb-tablet -nic user,model=virtio-net-pci \
  -monitor unix:$SOCK,server,nowait &
QPID=$!
sleep 10; shot 1_menu
if [ "$MODE" = bios ]; then
  key tab; sleep 1; typetext " velthon.test=boot"; shot 2_edited; key ret
else
  # the kernel and initrd of the first entry in the image's own GRUB menu
  cfg=$(7z e -so "$ISO" boot/grub/grub.cfg 2>/dev/null)
  lin=$(echo "$cfg" | grep -m1 -E '^\s*linux\s' | sed -E 's/^\s*linux\s+//')
  ini=$(echo "$cfg" | grep -m1 -E '^\s*initrd\s' | sed -E 's/^\s*initrd\s+//')
  [ -n "$lin" ] && [ -n "$ini" ] || { echo "::error::no linux/initrd line in the GRUB menu"; kill $QPID; exit 1; }
  echo "GRUB entry: linux $lin | initrd $ini"
  key c; sleep 1
  typetext "linux $lin velthon.test=boot"; key ret; sleep 4
  typetext "initrd $ini"; key ret; sleep 6; shot 2_grub
  typetext "boot"; key ret
fi
for t in 30 60 120; do sleep 30; kill -0 $QPID 2>/dev/null && shot "3_${t}s"; done
wait $QPID; echo "qemu exit $?"
mkdir -p "$OUT/r"; mcopy -s -i "$OUT/results.img" ::/ "$OUT/r/" 2>/dev/null || true
R=$OUT/r/report.txt
[ -f "$R" ] || { echo "::error::$MODE: no report (the desktop didn't start, or the boot menu didn't take the keys)"; exit 1; }
cat "$R" | head -40
grep -q "== done" "$R" || { echo "::error::$MODE: the self-test did not finish"; exit 1; }
bad=$(grep -E "^[0-9:]+ (FAIL|NOSHOT) |Traceback \(most recent call last\)" "$R" || true)
[ -z "$bad" ] || { echo "$bad" | while IFS= read -r l; do echo "::error::$MODE: $l"; done; exit 1; }
grep -qF "$want" "$R" || { echo "::error::$MODE: expected '$want'"; grep "boot mode" "$R"; exit 1; }
echo "$MODE: desktop came up ($want)"
