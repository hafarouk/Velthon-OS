# How VELTHON updates installed PCs

VELTHON's own files (the desktop, its apps, themes, settings and hardware detection) are Debian packages.
The image is built from them, and Settings › Software updates installs newer ones together with Debian's
security fixes, through the same button (`velthon-admin upgrade`, which runs `apt-get full-upgrade`).

## The packages

`tools/velthon-pkg.py debs` splits `config/includes.chroot` into:

| Package | What it holds |
|---|---|
| `velthon-desktop` | Home, Dock, All Apps, Store, Settings and the other VELTHON apps (`/usr/lib/velthon`, `/usr/bin/velthon-*`), and `/usr/share/velthon/version` |
| `velthon-branding` | Themes, wallpapers, living sky, boot screen, VELTHON mark, fonts |
| `velthon-defaults` | System settings in `/etc` and the first-start settings for new people (`/etc/skel`) |
| `velthon-hwdetect` | Hardware detection, model fixes and its start-up service |
| `velthon-app-layers` | Starters for Android apps, Windows programs and AppImages |
| `velthon-archive-keyring` | VELTHON's public key and the apt source for VELTHON's repository (only once the repository exists) |
| `velthon-os` | Depends on all of the above at the same version, so they always update together |

Versions are `VERSION` with `-` written as `~`, plus the build number: build 231 of `0.1-preview` is
`0.1~preview+b231`, which sorts after build 230 and before the final `0.1`.

Settings files that another Debian package also ships (`/etc/default/earlyoom`, `/etc/default/zramswap`,
`/etc/lightdm/lightdm-gtk-greeter.conf`, `/etc/dconf/profile/user`) are taken over with `dpkg-divert`;
Debian's copy stays next to VELTHON's as `<file>.debian`.

## What every build does

- The ISO is built from the packages, and the build fails if any of them is missing from the image.
- The same packages become an apt repository, uploaded as the `velthon-apt-repo` artifact. It is signed
  only when the `VELTHON_REPO_SIGNING_KEY` secret exists.
- The laptop test serves the next build's packages (one version newer, signed with a throw-away key),
  runs Settings' update step, and fails unless every VELTHON package moved to the new version.
  Screenshots `27a_settings_before_update` and `27b_settings_after_update` show the page.

## Turning on updates for real PCs (decisions for the owner)

These steps need the repository owner, because they create a key, add a secret and publish files.

1. **Make the key on a computer that is not connected to the internet**, and keep it there:

   ```
   gpg --quick-gen-key "VELTHON OS archive key <security@velthon.tech>" ed25519 cert 5y
   gpg --quick-add-key <FINGERPRINT> ed25519 sign 2y
   ```

   The main key only certifies; the signing subkey does the daily signing.

2. **Back it up**: `gpg --armor --export-secret-keys <FINGERPRINT>` to two encrypted USB sticks kept in
   different places, and print the revocation certificate from `~/.gnupg/openpgp-revocs.d/`.

3. **Give the build only the signing subkey**: `gpg --armor --export-secret-subkeys <SUBKEY>!` and store it as
   the repository secret `VELTHON_REPO_SIGNING_KEY`. The main key never leaves the offline computer.

4. **Put the public key in the repository**: `gpg --export <FINGERPRINT> > packaging/velthon-archive-keyring.pgp`.

5. **Choose where the repository lives** (for example GitHub Pages or velthon.tech) and write it in
   `packaging/repo.conf`:

   ```
   REPO_URL=https://updates.velthon.tech/apt
   ```

   From the next build on, every image carries `velthon-archive-keyring` and its PCs use that address.

6. **Publish** the signed `velthon-apt-repo` artifact of a green build at that address. Publish only builds
   that passed every check, and never an unsigned repository.

## Changing the key (rotation)

Do this before the signing subkey expires, or at once if it may have leaked.

1. On the offline computer, add a new signing subkey (step 1's second command), and export the public key
   again into `packaging/velthon-archive-keyring.pgp`. It now holds both subkeys.
2. Release one build signed with the **old** subkey. Installed PCs update to it and receive the new public key.
3. Replace the `VELTHON_REPO_SIGNING_KEY` secret with the new subkey. Later builds are signed with it.
4. Once the old subkey has expired, remove it from the public key and release once more.

If the main key itself is lost or leaked: revoke it with the printed certificate, make a new key, and ship
the new public key in a release signed with a key the PCs still trust. A PC that missed that release needs
the new key installed by hand (`/usr/share/keyrings/velthon-archive-keyring.pgp`).

## How updates are protected

- Laptops only **download** from the public `velthon-updates` repository over HTTPS. They hold no GitHub
  password, token or key, so a laptop can never change anything on GitHub.
- Every update is **signed** with VELTHON's private key. Laptops carry only the public key
  (`velthon-archive-keyring`) and refuse anything not signed by it: apt checks the repository's `InRelease`,
  and `velthon-verify` checks double-click update files (every file's SHA-256, install scripts included).
- The private signing key exists only as the GitHub secret `VELTHON_REPO_SIGNING_KEY`. Publishing uses a deploy
  key (`VELTHON_UPDATES_DEPLOY_KEY`) that can write to `velthon-updates` and nothing else.
- From the first signed build on, laptops accept **only signed** update files (`require-signed-updates`).
