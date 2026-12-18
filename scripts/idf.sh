#!/usr/bin/env bash
# Run any command in the pinned ESP-IDF container, repo mounted at /project. Nothing installed on the host.
#   scripts/idf.sh idf.py build       (runs in firmware/)
# Docker on macOS has no USB passthrough: flashing runs on the host (scripts/flash.sh).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
IMAGE="espressif/idf:v5.5.4"
tty=(); [ -t 0 ] && [ -t 1 ] && tty=(-it)  # interactive for menuconfig
exec docker run --rm ${tty[@]+"${tty[@]}"} -e IDF_GIT_SAFE_DIR=/project \
  -v "$ROOT":/project -w /project/firmware "$IMAGE" "$@"
