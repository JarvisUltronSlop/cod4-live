# Install cod4-live on Steam Deck

This helper runs the Win32 cod4-live client with Proton. It does not install a
native Linux build.

## Before you start

- Install Steam's Call of Duty 4: Modern Warfare (2007), app 7940, and sign in
  to the account that directly owns it.
- Install at least one Proton version for CoD4. If Steam has not installed one
  yet, set CoD4's Compatibility option to Proton Experimental and launch it once.
- In Desktop Mode, download these release assets into the same folder:
  `cod4-live-0.1.2-windows-setup.exe`, `install-steamos.sh`, and
  `install-steamos.py`.

## Install

Open Konsole in that folder and run:

```sh
bash ./install-steamos.sh
```

The helper detects CoD4's Steam library, chooses an installed Proton version,
and runs the Windows setup in app 7940's Proton prefix. Keep the setup's default
`C:` destination. This stores cod4-live inside the prefix and leaves the original
Steam game folder unchanged. Review and accept the Microsoft runtime terms in
the setup window.

After setup, the helper creates a KDE application named **cod4-live** and a
launcher at `~/.local/share/cod4-live/cod4-live-steamos.sh`.

## Add Steam Input

In Steam Desktop Mode, choose **Games → Add a Non-Steam Game**, browse to
`/home/deck/.local/share/cod4-live/cod4-live-steamos.sh` (replace `deck` with
your Linux account name if different), and add it. Open the new entry's
Controller settings and select a **Gamepad** layout. Leave Steam's compatibility
override off because the launcher selects the existing CoD4 Proton prefix and
app ID. Keep Steam running and signed in for Steam ownership checks.

The script can also accept the setup executable as an argument if it is stored
elsewhere:

```sh
bash ./install-steamos.sh "$HOME/Downloads/cod4-live-0.1.2-windows-setup.exe"
```
