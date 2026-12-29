# VELTHON OS — laptop edition

VELTHON OS 0.1 Preview: a light desktop OS for 64-bit PCs, laptops and Chromebooks, which detects
the hardware by itself and runs Linux apps, Windows programs and Android apps from one App Center.
First tested on the **Lenovo ThinkPad 11e Chromebook (GLIMMER)** with MrChromebox UEFI firmware.

**Runs on:** 64-bit Intel and AMD PCs (UEFI or BIOS). **Not supported:** 32-bit PCs (Debian 13 has no 32-bit
kernel), ARM laptops and Apple Silicon Macs.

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

© 2026 VELTHON Design & Development · velthon.tech
