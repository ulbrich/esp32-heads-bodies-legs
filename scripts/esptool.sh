#!/usr/bin/env bash
# esptool, pinned, run through uv (downloaded and cached on first use; nothing installed globally).
exec uvx --quiet --from esptool==4.8.1 esptool.py "$@"
