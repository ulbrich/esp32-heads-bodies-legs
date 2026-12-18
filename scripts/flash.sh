#!/usr/bin/env bash
# Flash the firmware built by scripts/idf.sh from the host (Docker has no USB). esptool runs through uvx.
#   scripts/flash.sh PORT
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PORT=${1:?usage: scripts/flash.sh PORT}
B="$ROOT/firmware/build"
[[ -f "$B/flash_args" ]] || { echo "no build in firmware/: make build" >&2; exit 1; }
cd "$B"
exec "$ROOT/scripts/esptool.sh" --chip esp32s3 -p "$PORT" -b 921600 --before default_reset --after hard_reset \
  write_flash @flash_args
