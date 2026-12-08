#!/usr/bin/env python3
"""Launch the Windows setup in the installed CoD4 Proton prefix on SteamOS."""
from __future__ import annotations

import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import urllib.parse


APP_ID = "7940"
TOKEN = re.compile(r'"((?:\\.|[^"\\])*)"|([{}])')


def vdf_tokens(text: str):
    for match in TOKEN.finditer(text):
        if match.group(2):
            yield match.group(2)
        else:
            yield re.sub(r'\\(["\\])', r'\1', match.group(1))


def parse_vdf(path: Path):
    try:
        tokens = iter(vdf_tokens(path.read_text(encoding="utf-8-sig", errors="replace")))
        root = {}

        def read_object(result: dict, closing: bool = False):
            while True:
                try:
                    key = next(tokens)
                except StopIteration:
                    if closing:
                        raise ValueError("unterminated VDF object")
                    return
                if key == "}" and closing:
                    return
                if key in ("{", "}"):
                    raise ValueError("invalid VDF key")
                value = next(tokens)
                if value == "{":
                    child = {}
                    read_object(child, True)
                    result[key] = child
                elif value in ("}", "{"):
                    raise ValueError("invalid VDF value")
                else:
                    result[key] = value

        read_object(root)
        return root
    except (OSError, ValueError, StopIteration):
        return {}


def get_ci(mapping, key, default=None):
    if not isinstance(mapping, dict):
        return default
    return next((value for name, value in mapping.items() if name.lower() == key.lower()), default)


def steam_locations(home: Path):
    candidates = (
        home / ".local/share/Steam",
        home / ".steam/steam",
        home / ".steam/root",
        home / ".var/app/com.valvesoftware.Steam/.local/share/Steam",
    )
    roots = []
    for path in candidates:
        if path.is_dir():
            resolved = path.resolve()
            if resolved not in roots:
                roots.append(resolved)

    libraries = []
    for root in roots:
        if root not in libraries:
            libraries.append(root)
        vdf = parse_vdf(root / "steamapps/libraryfolders.vdf")
        folders = get_ci(vdf, "libraryfolders", {})
        if isinstance(folders, dict):
            for key, value in folders.items():
                if not key.isdigit():
                    continue
                library_path = get_ci(value, "path") if isinstance(value, dict) else value
                if library_path:
                    resolved = Path(library_path).expanduser()
                    if resolved.is_dir():
                        resolved = resolved.resolve()
                        if resolved not in libraries:
                            libraries.append(resolved)
    return roots, libraries


def discover_game(home: Path):
    roots, libraries = steam_locations(home)
    for library in libraries:
        manifest = parse_vdf(library / "steamapps/appmanifest_7940.acf")
        state = get_ci(manifest, "AppState", {})
        if get_ci(state, "appid") != APP_ID:
            continue
        install_dir = get_ci(state, "installdir")
        if not install_dir or Path(install_dir).name != install_dir:
            continue
        game = library / "steamapps/common" / install_dir
        if all((game / item).exists() for item in ("iw3mp.exe", "main", "zone", "localization.txt")):
            root = next((item for item in roots if (item / "steamapps").exists()), None)
            if root is None:
                root = library
            return root, library, game.resolve(), libraries
    return None


def proton_version(proton: Path):
    """Return the prefix version a Proton build writes, e.g. '9.0-203'."""
    try:
        fields = (proton.parent / "version").read_text(encoding="utf-8", errors="replace").split()
    except OSError:
        return None
    if len(fields) < 2:
        return None
    name = fields[1]
    return name[len("proton-"):] if name.startswith("proton-") else name


def choose_proton(options, prefix: Path):
    """Prefer the Proton that already owns CoD4's prefix, so it is never downgraded."""
    try:
        wanted = (prefix / "version").read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        wanted = ""
    if wanted:
        for proton in options:
            if proton_version(proton) == wanted:
                return proton
    return options[0]


def already_in_steam(launcher: Path):
    """True when a Steam account's shortcuts.vdf already points at the launcher."""
    needle = str(launcher).encode()
    for root in (Path.home() / ".local/share/Steam", Path.home() / ".steam/steam"):
        for shortcuts in root.glob("userdata/*/config/shortcuts.vdf"):
            try:
                if needle in shortcuts.read_bytes():
                    return True
            except OSError:
                continue
    return False


def remove_old_installs(prefix: Path, home: Path):
    """Delete earlier cod4-live installs so an update does not keep two copies.

    Only folders that contain cod4-live.exe are removed. The newest install's
    players folder (settings and profiles) is moved aside and returned so it
    can be restored into the new install.
    """
    candidates = list((prefix / "pfx/drive_c/users").glob("*/AppData/Local/cod4-live"))
    candidates.append(home / "Desktop/cod4live")  # earlier manual Proton attempts
    installs = [path for path in candidates
                if path.is_dir() and not path.is_symlink() and (path / "cod4-live.exe").is_file()]
    installs.sort(key=lambda path: (path / "cod4-live.exe").stat().st_mtime, reverse=True)
    keep = prefix / "cod4-live-update"
    # Settings left by an update that was interrupted before setup finished.
    saved = keep / "players" if (keep / "players").is_dir() else None
    for install in installs:
        players = install / "players"
        if saved is None and players.is_dir() and not players.is_symlink():
            keep.mkdir(parents=True, exist_ok=True)
            saved = keep / "players"
            shutil.move(str(players), str(saved))
        shutil.rmtree(install)
    return saved


def add_to_steam(launcher: Path):
    """Ask the running Steam client to add the launcher as a non-Steam game."""
    if already_in_steam(launcher):
        return True
    helper = shutil.which("steamos-add-to-steam")
    if helper:
        return subprocess.run([helper, str(launcher)], check=False,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
    opener = shutil.which("steam") or shutil.which("xdg-open")
    if not opener:
        return False
    url = "steam://addnonsteamgame/" + urllib.parse.quote(str(launcher), safe="")
    Path("/tmp/addnonsteamgamefile").touch()
    return subprocess.run([opener, url], check=False, stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL).returncode == 0


def proton_candidates(libraries, home: Path):
    found = []
    for library in libraries:
        common = library / "steamapps/common"
        try:
            for path in common.glob("Proton*/proton"):
                if path.is_file() and os.access(path, os.X_OK):
                    found.append(path.resolve())
        except OSError:
            continue
    for common in (home / ".local/share/Steam/compatibilitytools.d",
                   home / ".steam/root/compatibilitytools.d"):
        try:
            for path in common.glob("*/proton"):
                if path.is_file() and os.access(path, os.X_OK):
                    found.append(path.resolve())
        except OSError:
            continue
    def rank(path: Path):
        name = path.parent.name.lower()
        numbers = tuple(int(value) for value in re.findall(r"\d+", name))
        return ("experimental" in name, "hotfix" in name, numbers)
    return sorted(set(found), key=rank, reverse=True)


def dialog(kind: str, message: str):
    if shutil.which("kdialog"):
        command = ["kdialog", "--error" if kind == "error" else "--msgbox", message]
    elif shutil.which("zenity"):
        command = ["zenity", "--error" if kind == "error" else "--info", "--text", message]
    else:
        print(message, file=sys.stderr if kind == "error" else sys.stdout)
        return
    subprocess.run(command, check=False)


def choose_installer(script_dir: Path, supplied: str | None):
    if supplied:
        path = Path(supplied).expanduser().resolve()
        if path.is_file():
            return path
        raise RuntimeError(f"Setup file not found: {path}")
    nearby = sorted(script_dir.glob("cod4-live-*-windows-setup.exe"),
                    key=lambda path: path.stat().st_mtime, reverse=True)
    nearby += sorted((Path.home() / "Downloads").glob("cod4-live-*-windows-setup.exe"),
                     key=lambda path: path.stat().st_mtime, reverse=True)
    if nearby:
        return nearby[0].resolve()
    if shutil.which("kdialog"):
        result = subprocess.run(["kdialog", "--getopenfilename", str(Path.home() / "Downloads"),
                                 "Windows setup (*.exe)"], text=True, capture_output=True)
        if result.returncode == 0 and result.stdout.strip():
            return Path(result.stdout.strip()).resolve()
    if shutil.which("zenity"):
        result = subprocess.run(["zenity", "--file-selection", "--title=Select cod4-live Windows setup",
                                 "--file-filter=Windows setup | *.exe"], text=True, capture_output=True)
        if result.returncode == 0 and result.stdout.strip():
            return Path(result.stdout.strip()).resolve()
    raise RuntimeError("Put cod4-live-*-windows-setup.exe beside this script or in Downloads, then rerun it.")


def make_launcher(proton: Path, steam_root: Path, prefix: Path, exe: Path):
    app_dir = Path.home() / ".local/share/cod4-live"
    app_dir.mkdir(parents=True, exist_ok=True)
    # No extension: Steam names a non-Steam shortcut after the file name.
    launcher = app_dir / "cod4-live"
    stale = app_dir / "cod4-live-steamos.sh"
    if stale.is_file():
        stale.unlink()
    lines = [
        "#!/usr/bin/env bash",
        "set -euo pipefail",
        f"if [[ ! -f {shlex.quote(str(exe))} || ! -x {shlex.quote(str(proton))} ]]; then",
        "  message='cod4-live or its Proton version is missing. Download and run the cod4-live Steam Deck installer again.'",
        "  command -v kdialog >/dev/null && kdialog --error \"$message\" || printf '%s\\n' \"$message\" >&2",
        "  exit 1",
        "fi",
        # Keep a log of the last launch for troubleshooting.
        "exec > \"$HOME/.local/share/cod4-live/last-launch.log\" 2>&1",
        "echo \"cod4-live launch $(date) SteamGameId=${SteamGameId:-unset}\"",
        # Gaming Mode (gamescope) only shows windows tagged with the id of the
        # Steam entry that launched them, which Proton reads from SteamGameId.
        # Keep Steam's value; SteamAppId=7940 still drives the ownership check.
        "status=0",
        "env \\",
        f"  STEAM_COMPAT_CLIENT_INSTALL_PATH={shlex.quote(str(steam_root))} \\",
        f"  STEAM_COMPAT_DATA_PATH={shlex.quote(str(prefix))} \\",
        "  STEAM_COMPAT_APP_ID=7940 SteamAppId=7940 SteamGameId=\"${SteamGameId:-7940}\" \\",
        f"  {shlex.quote(str(proton))} run {shlex.quote(str(exe))} +set logfile 2 \"$@\" || status=$?",
        # Copy the game's logs somewhere easy to find and attach to a bug report.
        "logs=\"$HOME/Desktop/cod4-live-logs\"",
        "mkdir -p \"$logs\"",
        f"cp -f {shlex.quote(str(exe.parent / 'main'))}/*.log \"$logs/\" 2>/dev/null || true",
        "cp -f \"$HOME/.local/share/cod4-live/last-launch.log\" \"$logs/launcher.log\" 2>/dev/null || true",
        "exit \"$status\"",
        "",
    ]
    launcher.write_text("\n".join(lines), encoding="utf-8")
    launcher.chmod(0o755)

    applications = Path.home() / ".local/share/applications"
    applications.mkdir(parents=True, exist_ok=True)
    desktop = applications / "cod4-live.desktop"
    desktop_path = str(launcher).replace("\\", "\\\\").replace('"', '\\"')
    desktop_exec = f'/bin/bash "{desktop_path}"'
    desktop.write_text(
        "[Desktop Entry]\nType=Application\nName=cod4-live\n"
        f"Exec={desktop_exec}\nTerminal=false\nStartupNotify=false\nCategories=Game;\n",
        encoding="utf-8",
    )
    return launcher, desktop


def main():
    if not sys.platform.startswith("linux") or not Path("/etc/os-release").exists():
        raise RuntimeError("Run this installer from SteamOS Desktop Mode on the Steam Deck.")
    home = Path.home()
    result = discover_game(home)
    if not result:
        raise RuntimeError("Steam app 7940 was not found. Install Call of Duty 4 (2007) in Steam, then rerun this installer.")
    steam_root, library, game, libraries = result
    proton_options = proton_candidates(libraries, home)
    if not proton_options:
        raise RuntimeError("No Proton version is installed. In Steam, enable Proton Experimental for Call of Duty 4 and launch the game once, then rerun this installer.")
    prefix = next((item / "steamapps/compatdata" / APP_ID
                   for item in libraries
                   if (item / "steamapps/compatdata" / APP_ID / "pfx").is_dir()),
                  library / "steamapps/compatdata" / APP_ID)
    prefix.mkdir(parents=True, exist_ok=True)
    proton = choose_proton(proton_options, prefix)
    installer = choose_installer(Path(__file__).resolve().parent,
                                 sys.argv[1] if len(sys.argv) > 1 else None)
    info = ("cod4-live setup will use your installed Steam CoD4 data and the game's Proton prefix.\n\n"
            f"Game: {game}\nProton: {proton.parent.name}\n\n"
            "Any existing cod4-live install is removed first to save space; "
            "your settings and player profile are kept.\n\n"
            "The Windows setup opens next. Keep its output folder at the default C: path.")
    if shutil.which("kdialog"):
        approved = subprocess.run(["kdialog", "--yesno", info, "--title", "Install cod4-live on SteamOS"])
        if approved.returncode != 0:
            return 1
    elif shutil.which("zenity"):
        approved = subprocess.run(["zenity", "--question", "--text", info,
                                   "--title=Install cod4-live on SteamOS"])
        if approved.returncode != 0:
            return 1
    else:
        print(info)

    saved_players = remove_old_installs(prefix, home)

    environment = os.environ.copy()
    environment.update({
        "STEAM_COMPAT_CLIENT_INSTALL_PATH": str(steam_root),
        "STEAM_COMPAT_DATA_PATH": str(prefix),
        "STEAM_COMPAT_APP_ID": APP_ID,
        "SteamAppId": APP_ID,
        "SteamGameId": APP_ID,
        "STEAM_COMPAT_INSTALL_PATH": str(game),
    })
    completed = subprocess.run([str(proton), "run", str(installer)], env=environment)
    if completed.returncode:
        raise RuntimeError(f"Windows setup exited with status {completed.returncode}.")

    drive_c = prefix / "pfx/drive_c/users"
    installed = []
    if drive_c.is_dir():
        for user in drive_c.iterdir():
            exe = user / "AppData/Local/cod4-live/cod4-live.exe"
            if exe.is_file():
                installed.append(exe.resolve())
    if not installed:
        raise RuntimeError("Setup closed without a cod4-live install. Rerun this helper and keep the default output folder."
                           + (f"\n\nYour saved settings are in {saved_players}" if saved_players else ""))

    installed.sort(key=lambda path: path.stat().st_mtime, reverse=True)
    if saved_players:
        target = installed[0].parent / "players"
        if target.exists():
            shutil.rmtree(target)
        shutil.move(str(saved_players), str(target))
        shutil.rmtree(saved_players.parent, ignore_errors=True)
    launcher, desktop = make_launcher(proton, steam_root, prefix, installed[0])
    if add_to_steam(launcher):
        steam_step = ("Steam was asked to add \"cod4-live\" to your library. If it is not there, "
                      "choose Games > Add a Non-Steam Game in Steam and browse to the launcher below.")
    else:
        steam_step = ("Add it to Steam: choose Games > Add a Non-Steam Game in Steam, "
                      "then browse to the launcher below.")
    message = ("cod4-live is installed.\n\n"
               f"{steam_step}\n\nLauncher: {launcher}\n\n"
               "Leave Steam's compatibility option off for the cod4-live entry; the launcher "
               "already runs it with Proton. Return to Gaming Mode and play from your library.")
    if shutil.which("kdialog") or shutil.which("zenity"):
        print(message)
    dialog("info", message)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (RuntimeError, OSError) as error:
        dialog("error", str(error))
        raise SystemExit(1)
