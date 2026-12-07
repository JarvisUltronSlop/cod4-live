#!/usr/bin/env python3
"""Build the single-file Steam Deck installer (cod4-live-steamos.sh).

The output is a Bash script with the Windows setup and the SteamOS helper
appended as a base64 tarball. On the Deck it unpacks to a temporary folder,
verifies the payload checksum and runs the helper, which installs through
Proton in Call of Duty 4's own prefix.
"""
import argparse
import base64
import hashlib
import io
from pathlib import Path
import tarfile


HEADER = r'''#!/usr/bin/env bash
# cod4-live @VERSION@ installer for Steam Deck / SteamOS.
# In Desktop Mode, open Konsole and run:  bash ~/Downloads/cod4-live-steamos.sh
set -euo pipefail

fail() {
  printf 'cod4-live: %s\n' "$1" >&2
  command -v kdialog >/dev/null 2>&1 && kdialog --error "$1" >/dev/null 2>&1 || true
  exit 1
}

for tool in python3 awk tail base64 sha256sum tar mktemp; do
  command -v "$tool" >/dev/null 2>&1 || fail "This installer needs '$tool', which is missing."
done

self_path="$(readlink -f -- "${BASH_SOURCE[0]}")"
work="$(mktemp -d "${TMPDIR:-/tmp}/cod4-live-steamos.XXXXXX")"
trap 'rm -rf -- "$work"' EXIT

line="$(awk '$0 == "__COD4LIVE_PAYLOAD_BELOW__" { print NR + 1; exit }' "$self_path")"
[[ "$line" =~ ^[0-9]+$ ]] || fail "The installer file is damaged. Download it again."
tail -n "+$line" "$self_path" | base64 --decode > "$work/payload.tar.gz" 2>/dev/null \
  || fail "The installer file is damaged. Download it again."
printf '%s  %s\n' '@SHA256@' "$work/payload.tar.gz" | sha256sum --check --status \
  || fail "The installer file is incomplete or damaged. Download it again."
tar -xzf "$work/payload.tar.gz" -C "$work"

status=0
python3 "$work/install-steamos.py" "$work/cod4-live-@VERSION@-windows-setup.exe" || status=$?
exit "$status"
__COD4LIVE_PAYLOAD_BELOW__
'''


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--version", required=True)
    parser.add_argument("--installer", type=Path, required=True)
    parser.add_argument("--helper", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    archive = io.BytesIO()
    with tarfile.open(fileobj=archive, mode="w:gz") as package:
        package.add(args.installer, arcname=f"cod4-live-{args.version}-windows-setup.exe")
        package.add(args.helper, arcname="install-steamos.py")
    payload = archive.getvalue()

    header = (HEADER.replace("@VERSION@", args.version)
              .replace("@SHA256@", hashlib.sha256(payload).hexdigest()))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with open(args.output, "w", encoding="ascii", newline="\n") as output:
        output.write(header)
        output.write(base64.encodebytes(payload).decode("ascii"))
    print(f"Created {args.output} ({args.output.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
