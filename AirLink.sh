#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then python3 -m venv .venv; fi
if [ ! -f .venv/.airlink-ready ]; then
  .venv/bin/python -m pip install --no-cache-dir -r requirements.txt
  touch .venv/.airlink-ready
fi
# Install a desktop launcher only if there is no conflicting shortcut.
desktop="$(xdg-user-dir DESKTOP 2>/dev/null || printf '%s/Desktop' "$HOME")"
mkdir -p "$desktop"
link="$desktop/AirLink.desktop"
if [[ ! -e "$link" ]] || grep -Fxq "# AirLink source: $PWD" "$link"; then
  escaped="$(printf '%s' "$PWD/AirLink.sh" | sed 's/[\\"]/\\&/g; s/%/%%/g')"
  printf '[Desktop Entry]\nType=Application\nName=AirLink\nExec=bash "%s"\nIcon=network-wireless\nTerminal=false\n# AirLink source: %s\n' "$escaped" "$PWD" > "$link"
  chmod +x "$link"
fi
exec .venv/bin/python desktop/app.py
