# Install cod4-live on Steam Deck

One file installs everything: `cod4-live-steamos.sh`. It runs the Win32
cod4-live client through Proton (it is not a native Linux build) and never
changes your original Steam game folder.

## Before you start

- Install Steam's Call of Duty 4: Modern Warfare (2007), app 7940, on the
  account that owns it. Launch it once from Steam so it gets a Proton version.
- Switch to Desktop Mode (Steam button → Power → Switch to Desktop).

## Install (no typing)

1. In the Deck's browser, open the
   [latest release](https://github.com/JarvisUltronSlop/cod4-live/releases/latest)
   and tap `cod4-live-steamdeck-install.desktop` to download it.
2. Open **Dolphin** (the file manager), go to **Downloads** and tap the file.
3. KDE asks whether to trust or run it. Choose **Continue** (or **Execute**).

A terminal window shows the download, then the installer below runs.

## Install from Konsole

Or open **Konsole** from the app menu and paste this line (Ctrl+Shift+V):

```sh
curl -fL -o ~/Downloads/cod4-live-steamos.sh https://github.com/JarvisUltronSlop/cod4-live/releases/latest/download/cod4-live-steamos.sh && bash ~/Downloads/cod4-live-steamos.sh
```

Or download `cod4-live-steamos.sh` from the
[latest release](https://github.com/JarvisUltronSlop/cod4-live/releases/latest)
with the browser and run `bash ~/Downloads/cod4-live-steamos.sh` in Konsole.

The installer:

1. Finds Call of Duty 4 in any Steam library (internal storage or SD card).
2. Picks the Proton version CoD4 already uses.
3. Opens the cod4-live setup window inside CoD4's Proton prefix. Keep the
   suggested output folder (it starts with `C:`), accept the Microsoft runtime
   terms and press **Install**.
4. Creates the launcher `~/.local/share/cod4-live/cod4-live`, adds a
   **cod4-live** entry to the app menu, and asks Steam to add **cod4-live** to
   your library.

Go back to Gaming Mode and start **cod4-live** from your library. If it is not
there, in Desktop Mode open Steam, choose **Games → Add a Non-Steam Game**,
browse to `/home/deck/.local/share/cod4-live/cod4-live` and add it.

Leave the cod4-live entry's Compatibility option off: the launcher already runs
the game with CoD4's Proton. Keep Steam signed in while playing for the
ownership check. To update, run the installer again: it removes the old
install first (keeping your settings and profile) so only one copy uses space.

After each game session the launcher copies the game's logs to
`~/Desktop/cod4-live-logs/`. Attach `console_mp.log` from there to bug reports.
