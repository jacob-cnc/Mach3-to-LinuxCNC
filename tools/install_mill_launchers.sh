#!/usr/bin/env bash
# Add menu entries for the mill GUI on the mill PC (current user only):
#   "Industry Mill 3040 (SIM)"     starts LinuxCNC with config/sim, which opens the GUI
#   "Industry Mill 3040 (offline)" the GUI on its Python mock, no LinuxCNC
# No LIVE entry: LIVE is not released (P6+). Writes only ~/.local/share/applications.
#   tools/install_mill_launchers.sh [--remove]
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
apps="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
names=(industry-mill-3040-sim industry-mill-3040-offline)
if [[ "${1:-}" == "--remove" ]]; then
  for n in "${names[@]}"; do rm -f "$apps/$n.desktop"; done
  echo "Removed mill launchers from $apps"; exit 0
fi
[[ $# -eq 0 ]] || { echo "usage: $0 [--remove]" >&2; exit 2; }
[[ -x "$root/.venv-mill/bin/python" ]] || { echo "Run tools/setup_mill_venv.sh first" >&2; exit 2; }
mkdir -p "$apps"
write() {  # name title exec comment
  local q
  q=$(printf '%s' "$root" | sed 's/[\\"`$]/\\&/g')
  cat > "$apps/$1.desktop" <<DESK
[Desktop Entry]
Type=Application
Version=1.0
Name=$2
Comment=$4
Exec=$3
Path=$q
Terminal=false
Categories=Development;Engineering;
DESK
  chmod 0644 "$apps/$1.desktop"
}
write industry-mill-3040-sim "Industry Mill 3040 (SIM)" \
  "sh -c \"cd '$root/config/sim' && exec linuxcnc industry-mill-sim.ini\"" \
  "Mill GUI on the LinuxCNC simulation profile"
write industry-mill-3040-offline "Industry Mill 3040 (offline)" \
  "'$root/launch_gui.sh' offline" "Mill GUI on its Python mock, no LinuxCNC"
command -v update-desktop-database >/dev/null && update-desktop-database "$apps" >/dev/null 2>&1 || true
echo "Installed: ${names[*]} in $apps"
