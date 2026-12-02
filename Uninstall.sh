#!/usr/bin/env bash
set -u
cd -- "$(dirname -- "$0")" || exit 1
echo 'Close all AirLink windows before continuing.'
read -r -p 'Remove AirLink dependencies and generated files? Type YES: ' answer
[[ "$answer" == YES ]] || exit 0
paths=(.venv build dist __pycache__ desktop/__pycache__ tests/__pycache__ .pytest_cache AirLink.spec)
read -r -p 'Also delete the default received folder and its files? Type YES: ' answer
[[ "$answer" != YES ]] || paths+=(received)
read -r -p 'Remove saved peer identities? Type YES: ' answer
[[ "$answer" != YES ]] || paths+=(.airlink-pairings)
desktop="$(xdg-user-dir DESKTOP 2>/dev/null || printf '%s/Desktop' "$HOME")"
link="$desktop/AirLink.desktop"
if [[ -f "$link" ]] && grep -Fxq "# AirLink source: $PWD" "$link"; then rm -- "$link"; fi
failed=0
for p in "${paths[@]}"; do
  if [[ -e "$p" || -L "$p" ]]; then
    if rm -rf -- "$p"; then printf 'Removed: %s\n' "$p"; else failed=1; fi
  fi
done
if (( failed )); then echo 'Some files could not be removed. Close AirLink and retry.'; exit 1; fi
echo 'Cleanup complete. Source code and external folders were preserved.'
