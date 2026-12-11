# Which PCs and Chromebooks VELTHON runs on

VELTHON is built for older PCs and Chromebooks. It needs:

- **A 64-bit Intel or AMD processor** (x86-64). Almost every PC and Chromebook sold since about 2008 has one.
- **2 GB of memory** (4 GB is comfortable; the installer asks for 1.5 GB, since a 2 GB machine shows a little less). VELTHON uses compressed memory instead of a swap partition.
- **8 GB of storage** to install; a 16 GB or 32 GB eMMC is enough.
- **Firmware that can start a USB stick:** UEFI (with or without Secure Boot) or an older BIOS.

## Machines that can't run it

- **ARM Chromebooks** (MediaTek, Rockchip, Qualcomm or Samsung Exynos processors). The image is for Intel and AMD
  processors only, so these won't start it at all.
- **PCs with a 32-bit-only processor** (for example the first Intel Atom netbooks and Pentium 4s without 64-bit).
- **Intel Chromebooks still on Google's own firmware.** Google's firmware only starts ChromeOS. These need new
  firmware first: either the RW_LEGACY option, which adds a "start from USB" choice next to ChromeOS, or a full
  UEFI firmware. Both are done by the owner of the Chromebook, from the Chromebook itself; on many models the full
  firmware also needs the write-protect turned off. VELTHON doesn't change a computer's firmware.

Because the image only starts on machines that meet these needs, the installer never runs on one of the machines
above: they stop before VELTHON appears.

## What every build is tested on

| Check | How |
|---|---|
| Older BIOS PC, UEFI PC, UEFI with Secure Boot | the image is started through its own boot menu on each (boot test) |
| Laptop screen 1366 × 768 | the laptop test and the install test |
| Chromebook eMMC that held ChromeOS | the install test gives a 32 GB SD/eMMC disk ChromeOS's 12-partition table, installs VELTHON on it with the installer and starts the installed system |
| Small laptop | the install test runs twice: 4 GB memory, 32 GB eMMC, 1366 × 768, and 2 GB memory, 16 GB eMMC, 1280 × 800 |
| Older Intel and AMD graphics | on real machines only; see the hardware list in Settings › This PC |
