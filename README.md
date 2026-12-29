# VELTHON OS — laptop edition

VELTHON OS 0.1 Preview: a light desktop OS for 64-bit PCs, laptops and Chromebooks, which detects
the hardware by itself and runs Linux apps, Windows programs and Android apps from one App Center.
First tested on the **Lenovo ThinkPad 11e Chromebook (GLIMMER)** with MrChromebox UEFI firmware.

**Runs on:** 64-bit Intel and AMD PCs (UEFI or BIOS). **Not supported:** 32-bit PCs (Debian 13 has no 32-bit
kernel), ARM laptops and Apple Silicon Macs.

### Will VELTHON run on my computer?

| Your computer | Works? | What to know |
|---|---|---|
| 64-bit Intel or AMD PC or laptop, 2 GB RAM or more, 16 GB disk or more | Yes | UEFI, legacy BIOS and Secure Boot all start from the USB stick |
| Intel Chromebook (for example Acer, Lenovo, HP with Celeron or Pentium) | Yes, after a firmware step | It must be able to start from USB: install the free MrChromebox UEFI firmware (or RW_LEGACY) first. 16 and 32 GB eMMC drives are supported |
| ARM Chromebook (MediaTek or Qualcomm Snapdragon processor) | No | The processor is ARM; VELTHON is built for 64-bit Intel and AMD. Check the processor in ChromeOS: Settings › About ChromeOS › Additional details |
| 32-bit PC (for example Atom N270/N280, Pentium 4 without 64-bit) | No | Debian 13 has no 32-bit version. The USB stick shows "This kernel requires an x86-64 CPU" |
| Tablet or mini PC with 32-bit UEFI on a 64-bit processor (some Bay Trail models) | Usually no | The firmware can't start a 64-bit USB stick |
| Computer that can't start from USB at all | No | Check the firmware's boot menu (often F12, F10, Esc or F2) for a USB option |
| Apple Silicon Mac (M1 and later) | No | ARM processor |


- Debian 13 base, Wayland desktop (labwc) tuned for 4 GB RAM and 16 GB storage
- VELTHON Dock (gold icons, gold V for all apps, grow-on-hover), All Apps with automatic folders,
  VELTHON Search (apps, files, sums, web), menu bar, Control Center, living-sky desktop, four themes
- Hardware detection (`velthon-hwdetect`): model, processor, memory, drives, graphics, Wi-Fi, sound, battery,
  missing firmware; per-model fixes (the Chromebook keyboard map is used on Chromebooks only); memory tier;
  Settings › This PC with firmware and NVIDIA driver installs and a hardware report
- Linux apps: Debian packages, Flathub (Flatpak) and double-click AppImage
- Windows programs through Wine, one Windows space per program; Steam with Proton for games
- Android apps (APK) through Waydroid, with or without Google Play
- A warning before opening an .exe, .msi, .apk or AppImage that didn't come from the App Center
- Drivers: Intel Wi-Fi/Bluetooth, Bay Trail graphics and video, audio, Chromebook top-row keys, touchpad
- Installer: VELTHON-branded Calamares

## Building and publishing

Every push builds the image (`VELTHON-OS-<version>-amd64.iso`, version from `VERSION`), boots it in a virtual
laptop and runs the self-test; any failure turns the build red. It also starts the image through its own boot menu
on an older BIOS PC, a UEFI PC and a UEFI PC with Secure Boot on, and checks that the desktop comes up each time.
The same build checks that the source code of every Debian package in the image can be downloaded at the exact
version shipped.

Before publishing an image, run the workflow by hand (Actions › Build VELTHON OS › Run workflow) with
**source_image** ticked, and publish `VELTHON-OS-<version>-source.iso` next to the ISO. The image contains GPL
software, so its complete source has to be offered with it; see
[Debian's guidance for image distributors](https://www.debian.org/CD/vendors/legal.en.html).

VELTHON's own files (`config/includes.chroot`) are built into Debian packages first, and the image is built from
them, so an installed PC gets VELTHON's fixes through Settings › Software updates like any other package. Each
build also tests that update from one build to the next. Turning it on for real PCs needs a signing key and a
place to publish the repository: see [docs/updates.md](docs/updates.md).

© 2026 VELTHON Design & Development · velthon.tech

## Copyright

© 2026 VELTHON. All rights reserved. VELTHON's own code, designs and brand are proprietary: see [LICENSE](LICENSE).
The free software VELTHON OS is built on (Debian and others) keeps its own licences.
