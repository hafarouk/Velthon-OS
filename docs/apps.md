# VELTHON's built-in apps

Rule of thumb: VELTHON builds its own app where it is the face of the brand or no good light app exists;
otherwise it ships a proven open-source app, shown under its real name, maker and licence.

**Where:** *image* means it is on every VELTHON PC; *Store* means one click in VELTHON Store installs it.
**State:** *done* means it is in the image or the Store and the laptop test opens it; *planned* means not built yet.

## VELTHON's own apps

| App | Command | Where | State |
|---|---|---|---|
| Home (the desktop: clock, status, next event, living sky) | `velthon-home` | image | done |
| Dock | `velthon-dock` | image | done |
| All Apps (folders, colours, Move to folder) | `velthon-launchpad` | image | done |
| Search | `velthon-search` | image | done |
| Overview and Spaces | `velthon-spaces` | image | done |
| Settings (including This PC and drivers, Software updates, Licences) | `velthon-settings` | image | done |
| VELTHON Store (Debian, Flathub, F-Droid, Windows catalogue) | `velthon-store` | image | done |
| Installer for downloaded apps (.exe, .msi, .apk, .xapk, .deb, Flatpak, AppImage) | `velthon-install-app` | image | done |
| Notes | `velthon-notes` | image | done |
| Calendar | `velthon-calendar` | image | done |
| Clock (world clock, alarms, timer, stopwatch) | `velthon-clock` | image | done |
| Calculator | `velthon-calculator` | image | done (replaces Galculator) |
| Voice Recorder | `velthon-recorder` | image | done |
| Help and tips | `velthon-help` | image | done |
| VELTHON intro (start-up animation) | `velthon-intro` | image | done |
| Android apps (Waydroid set-up and APKs) | `velthon-android`, `velthon-apk` | image | done |
| Windows programs (each in its own Windows space) | `velthon-exe` | image | done |
| Welcome (first start: Wi-Fi, look, apps, privacy) | | image | planned; Settings › Set up VELTHON covers it today |
| Weather | | image | planned; waiting on the choice of weather service (see below) |
| Photos | | image | planned; Ristretto opens photos today |
| Music | | image | planned; Celluloid plays music today |
| Accessibility in Settings: high contrast, magnifier (Super + = / −), screen reader switch (Super + Alt + S) | `velthon-settings access` | image | done |
| Firewall page in Settings | | image | planned |

## Shipped open-source apps

| App | Real name, maker | Where | State |
|---|---|---|---|
| Web browser | Firefox ESR, Mozilla | image | done |
| Files | Thunar, Xfce | image | done |
| Terminal | foot | image | done |
| Text editor | Mousepad, Xfce | image | done |
| Image viewer | Ristretto, Xfce | image | done |
| Videos and music | Celluloid | image | done |
| Documents (PDF) | Evince, GNOME | image | done |
| Screen reader | Orca, GNOME | image | done |
| Install to this PC | Calamares | image | done |
| On-screen keyboard | Squeekboard | image | planned: needs a check that it works with VELTHON's window manager (labwc) |
| Passwords | KeePassXC | Store | done |
| Disks | GNOME Disks | Store | done |
| System restore points | Timeshift, Linux Mint | Store | done |
| Backups | Déjà Dup | Store | done |
| Phone Link | KDE Connect, KDE | Store | done |
| Office | LibreOffice | Store | done |
| Steam, Heroic Games, Signal | Valve; Heroic project; Signal | Store (Flathub) | done |
| Mail & Calendar, Thunderbird, Remote desktop, Chromium, Telegram, VLC, GIMP, Inkscape, Shotcut | various | Store | done |

## How the test checks them

The laptop test opens every app that All Apps lists, one at a time, and fails the build if one puts no
window on screen within 25 seconds (screenshots `28_app_*`). Settings, Store, Search and All Apps have their
own longer tests; the disk installer and Android are left out because they change the PC or start a whole
Android system, and the screen reader because it speaks rather than opening a window.

## Weather service

The desktop's weather uses Open-Meteo's free service, which its terms allow for non-commercial use only,
and get.geojs.io to find the town from the internet address. Before VELTHON is sold or carries ads, the
owner needs to choose one of: Open-Meteo's paid plan, MET Norway (free, CC BY 4.0 credit, but asks apps
on many devices to go through VELTHON's own caching server), or another paid service. Settings ›
Appearance › Weather turns weather off, and then neither service is asked.
