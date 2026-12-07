# cod4-live 0.1.2 for Windows and Steam Deck

This release adds a SteamOS helper for installing and launching the Win32 client
through Proton. It also fixes Steam library detection and path checks in the
Windows setup when it runs under Proton.

- `install-steamos.sh` and `install-steamos.py` find Steam's app-7940 library and
  an installed Proton version, then launch the Windows setup in the CoD4 Proton
  prefix.
- Setup detects Steam Deck library paths from Proton's environment. Its default
  output stays on the prefix's `C:` drive; the host `Z:` mapping is allowed as a
  source while symlink checks remain active below that mapped root.
- The helper creates a KDE app-menu entry and a Steam launcher that uses the
  existing CoD4 prefix and app ID. Add that launcher as a Non-Steam Game and
  select a Gamepad layout to use Steam Input.
- The original Steam game directory remains unchanged. Retail assets are copied
  from the user's directly owned Steam installation; no game data is included.

This remains the Windows x86 client running through Proton, not a native Linux
port. Use SteamOS Desktop Mode to install and add the generated launcher to Steam.
The Deck flow requires Steam to remain running and signed in so app-7940 ownership
authentication can complete.

Download `cod4-live-0.1.2-windows-setup.exe`, `install-steamos.sh`, and
`install-steamos.py` into one folder. Follow `INSTALL-STEAMOS.txt`. Windows users
can continue using `INSTALL.txt`.

The Windows build keeps protocol 10003 and the v0.1.1 controller, menu, bot,
aim-assist, and disconnect behavior. This release does not include a native
SteamOS executable. Steam Deck hardware and Proton runtime combinations vary;
the helper includes no device-specific tuning.

Release assets include the matching source archive, OpenAL source, install guides,
build metadata, and SHA-256 checksums. Retail data and account credentials are not
included.
