#!/usr/bin/env bash
# DISPLAY program for the LIVE candidate profile. LinuxCNC calls:
# display.sh -ini <file>. LinuxCNC shuts down when this exits.
# MILL_HEADLESS=1 keeps LinuxCNC running without a window (bench checks only).
cd "$(dirname "$0")/../.."
if [[ "${MILL_HEADLESS:-0}" == "1" ]]; then
  trap 'exit 0' TERM INT
  while [[ ! -e "${MILL_HEADLESS_STOP:-/nonexistent}" ]]; do sleep 0.5; done
  exit 0
fi
exec ./launch_gui.sh live --confirm-live
