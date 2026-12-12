# VELTHON OS changelog

## 0.1 Preview (unreleased)

- AI by sign-in for every service: ChatGPT, Claude, Gemini and Mistral are reached through one OpenRouter sign-in
  (OAuth with PKCE), with a model list per service (free ones first, the rest marked "needs credit"); own keys moved to
  Advanced. The AI's short name follows the choice everywhere (Today's Ask box, "Ask ChatGPT" in All Apps through a
  per-user launcher copy, the VELTHON menu, the AI window title). Sign-in has a waiting state with Cancel and a 5-minute
  limit; Try it shows its result inline; voice goes through the sign-in (Gemini audio). Old sign-ins migrate.
- Readable colours: apply_css sets the GTK light/dark look of the running app to the theme and sets text colours on
  windows, lists, buttons, combo boxes and headers; C.readable()/C.contrast() keep chosen colours (message bar, line
  icons, light-theme glass symbols) above 3:1 against their background.
- VELTHON logo rule: velthon-mark, -ink and logo-dark are now the official black-and-gold artwork; the Dock, taskbar,
  Launcher bar and menu bar show it on its own light tile (never inverted or recoloured).
- Launcher bar (shelf style redone after the V Launcher): full-width glass band fading out at both ends, centred app
  tiles, accent line, then the VELTHON button; height from the icon size.
- App Center: official.py lists the real makers of popular apps; search shows an Official card (website as an app,
  Google Play, or a store-verified Linux app) and marks look-alikes Unofficial. Flathub and Snap results carry the
  store's publisher verification. The store bar on Microsoft Store and Google Play pages offers the official app in one
  click.
- Google Play: after registering, the window checks every 4 minutes (restarts Play's own data, reads Android's
  "not certified" notice) and shows each step's progress.

- Fixed: installing on a UEFI PC failed at "Create file system fat32": the image lacked dosfstools, the tool that formats
  the start-up partition. Fixed too: the installer made a swap partition (8 GB on a 32 GB eMMC); VELTHON's own disk
  settings now reach it. Every build now installs VELTHON with the installer onto a ChromeOS eMMC disk (4 GB and 2 GB
  laptops) and starts the installed system.
- Installer: the Dock leaves while it runs and comes back if you close it; the window opens maximised so Back, Next
  and Install stay on screen; every disk except the USB stick is unmounted and its swap turned off before the installer
  partitions (a busy old partition stops it making new ones); the time zone starts on Toronto instead of a guess.
  The laptop test now has an eMMC-style disk with a ChromeOS table and runs the installer's disk steps on it.
- Desktop clock: digits set closer together, like the owner's lock screen.
- New VELTHON apps: Calculator (replaces Galculator), Voice Recorder and Help and tips. The Store adds Backups (Déjà Dup)
  and Phone Link (KDE Connect). docs/apps.md lists every built-in app; the laptop test opens each app in All Apps.
- Settings › Accessibility: high contrast look, magnifier (Super + = and Super + −), screen reader on or off
  (also Super + Alt + S). Settings › Appearance › Weather turns the desktop's weather and its lookups off.
- VELTHON ships as Debian packages (velthon-desktop, -branding, -defaults, -hwdetect, -app-layers and the velthon-os
  metapackage), and the image is built from them. Settings › Software updates and About show the real version and build.
  Every build tests updating a PC from one build to the next through Settings. Signing and publishing the update
  repository are documented in docs/updates.md. Commands moved from /usr/local/bin to /usr/bin.
- Runs on any 64-bit PC: `velthon-hwdetect` detects the hardware at every start, applies per-model fixes and sizes
  compressed memory. The Chromebook keyboard map is now used on Chromebooks only (it used to remap F1–F10 on every PC).
- Settings › This PC: hardware, drivers, missing firmware (one-click install), NVIDIA driver install with Secure Boot steps,
  what kinds of apps this PC can run, and a hardware report to send to support.
- More firmware for common Wi-Fi, Bluetooth, AMD graphics and sound chips; AMD microcode; screen reader (Orca) and
  accessibility service.
- App layers: Flathub and AppImage; each Windows program gets its own Windows space; Steam (Proton), Heroic, Signal,
  Passwords, Disks and System restore points in the App Center.
- A warning before opening programs that didn't come from the App Center.
- Fixed: double-clicking an .apk did nothing (its file type was never registered).
- Renamed Mission Control to Overview and Launchpad to All Apps (Apple trademarks). Version is 0.1 Preview.
- The image file is now named from `VERSION` (VELTHON-OS-0.1-preview-amd64.iso, was VELTHON-OS-1.0-amd64.iso).
- GPL source: every build checks that the source of every Debian package in the image can be downloaded; a hand-run
  build makes VELTHON-OS-<version>-source.iso to publish next to the image. The licence notice says so.
- Starts with Secure Boot on: the image uses Debian's signed boot files. Every build starts it through its own boot
  menu on an older BIOS PC, a UEFI PC and a UEFI PC with Secure Boot, and fails if the desktop doesn't come up.
- VELTHON Store: one search across VELTHON's list, Debian, Flathub and F-Droid, each result with its source, maker and
  licence; Get installs it from the right place (F-Droid downloads are checked against F-Droid's list).
- Icon design: VELTHON Tiles, a second VELTHON icon design (white line drawings on colourful rounded tiles), next to
  VELTHON Line in Settings › Appearance. App logos from other projects are shown as their makers drew them.
- Polish: All Apps is a centred grid of laptop-sized cells with even spacing and softer folder corners; App Center
  buttons are compact pills centred in their rows; theme cards in Settings are filled edge to edge; text fields get a
  soft focus ring instead of a hard yellow border.
- VELTHON Installer: double-click any app file (.exe, .msi, .apk, .xapk, .deb, Flatpak, AppImage) to see its name,
  publisher and size with a safety note, then install it into All Apps; .rpm and .snap get a clear explanation.
  Websites can be added as apps. App Center › Added by you removes them again.
- Licences: each App Center app shows its maker, licence and where it comes from; Settings › About › Licences lists
  every package with its licence and credits the icon themes and fonts; the build fails if Microsoft fonts, Google
  apps or ARM translation add-ons ever get in.
- Faster start-up: LXC's network bridge and the Bluetooth helper start only when needed.
- Performance: Settings › Appearance › Effects (Automatic, Full, Reduced). Older PCs (under 3.5 GB) get light mode by
  themselves: the sky stays still, no Dock magnifying or shadow, no start-up animation. Every test measures start-up
  time, memory and processor use.
- All Apps folders like the VELTHON phone: give a folder a colour, rename it, move it, make your own folders and move
  apps between them (right-click); apps are still sorted into folders by themselves. Icon and folder size in Settings.
- Desktop clock redone after the owner's lock screen: very large, heavy, narrow digits on the left, standing on a thick
  gold line that runs on to the right; date, weather, Wi-Fi and battery, the next event and a greeting in small text
  under the line. New VELTHON Navy background colour.
- Desktop clock in the VELTHON phone's style: date, Wi-Fi and battery above a very large clock with a line in the theme
  colour; a greeting with the weather and the next calendar event under it. Settings › Appearance › Desktop picks
  VELTHON, Classic or Off. No place names on the desktop.
- Look: Control Center, notifications, Search and All Apps are solid on every theme (on most themes text used to
  show through); the menu bar, notification dot, date and setup button follow the theme; the Dock stands out on light
  wallpapers and its shadow no longer leaves a grey box.
- No Apple feature names left in the code, and the build fails if one comes back.
- The laptop test now fails the build on any FAIL, missing screenshot or Python error. Removed two false failures
  (nm-applet is intentionally not started; labwc's window switcher has no "icon" field).
