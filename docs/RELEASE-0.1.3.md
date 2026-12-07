# cod4-live 0.1.3 for Windows and Steam Deck

Steam Deck install, no typing: in Desktop Mode, download
`cod4-live-steamdeck-install.desktop` below, open Dolphin → Downloads, tap the
file and choose **Continue**. It downloads and runs `cod4-live-steamos.sh`.

Or open Konsole and run:

```sh
curl -fL -o ~/Downloads/cod4-live-steamos.sh https://github.com/JarvisUltronSlop/cod4-live/releases/latest/download/cod4-live-steamos.sh && bash ~/Downloads/cod4-live-steamos.sh
```

- Contains the Windows setup and the Deck helper, checked with SHA-256 before it runs.
- Finds CoD4 (app 7940) in any Steam library, including SD cards, and uses the
  Proton version that already owns CoD4's prefix.
- Installs inside CoD4's Proton prefix, so the `Z:` path error from 0.1.1 can't happen.
- Adds a **cod4-live** entry to the Steam library and the app menu.
- Running it again updates an existing install.

This is the Win32 client running through Proton, not a native Linux build.
Steam must be running and signed in to the account that owns app 7940. The
Deck flow was tested against a simulated SteamOS layout, not on Deck hardware.

Windows users install with `cod4-live-0.1.3-windows-setup.exe`. Release assets
include matching source archives, install guides, build metadata and SHA-256
checksums. No retail game data or account credentials are included.
