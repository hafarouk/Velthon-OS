# VELTHON Home

The VELTHON OS experience as an app, for phones that can't be unlocked yet (first target: Redmi Note 11 Pro 4G, Global).

It replaces the home screen. After every restart it plays the VELTHON boot intro, then the VELTHON lock screen, then Home.

## What's inside
- **Boot intro**: the approved intro (gold line, brackets rise, V revealed, VELTHON, light sweep, zoom out, zoom into the V and fade to black). Plays once after each restart; can be replayed from the control panel.
- **Lock screen**: clock, date, current Space, battery and next alarm. Swipe up to open. The real security lock stays the phone's own PIN / fingerprint.
- **Home — Spaces**: Morning, Work, Home, Night, picked by the time of day or by tapping. Each Space shows today, next alarm, battery, and four apps for that Space.
- **Thumb arc**: Phone, Messages, Camera, Browser, Play Store and Gallery on an arc at the bottom; the gold V opens all apps.
- **All apps**: search, tap to open, long-press for app info.
- **Control panel**: swipe in from the right edge. Flashlight is a real toggle; Wi-Fi, Bluetooth, Quiet, Battery, Display, Location and Settings open the phone's own controls (Android doesn't let home-screen apps switch those directly).
- **Gestures**: swipe down for notifications, swipe up for all apps.

## Install on the phone
1. Download `VELTHON-Home.apk` from the latest run under **Actions → Build APK → Artifacts** (it arrives zipped; unzip it).
2. Copy it to the phone and open it. Allow "Install unknown apps" for your file manager when asked.
3. Press the Home button and choose **VELTHON Home → Always**. Or: Settings → Apps → Manage apps → Default apps → Home app → VELTHON Home.
4. Restart the phone to see the full sequence.

To go back: Settings → Default apps → Home app → System launcher.

## Build
Pushing to GitHub builds the APK automatically (`.github/workflows/build.yml`). Locally: open the folder in Android Studio and run.

Designed by Hany Salama · VELTHON Design & Development
