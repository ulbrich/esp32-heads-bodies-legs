#!/usr/bin/env bash
# Print the serial port of one of the knob's chips, found by USB vendor ID.
#   scripts/port.sh        the ESP32-S3 (Espressif 0x303a, native USB; also in bootloader mode)
#   scripts/port.sh esp32  the ESP32 behind the CH340 (WCH 0x1a86): the other USB-C plug orientation
set -euo pipefail
case "${1:-s3}" in
  s3)    vid=0x303a; hint="plug the knob in (USB-C orientation that reaches the S3)" ;;
  esp32) vid=0x1a86; hint="flip the USB-C plug to reach the ESP32 (CH340)" ;;
  *)     echo "usage: scripts/port.sh [s3|esp32]" >&2; exit 2 ;;
esac
port=$(uv run --quiet --no-project --with pyserial python3 - "$vid" <<'PY'
import sys
from serial.tools import list_ports
vid = int(sys.argv[1], 16)
all_ports = list(list_ports.comports())
ports = [p.device for p in all_ports if p.vid == vid]
ports.sort(key=lambda d: not d.startswith("/dev/cu."))  # macOS: the call-out device
if ports:
    print(ports[0])
else:  # tell what is there instead
    names = {0x303A: "ESP32-S3 (Espressif)", 0x1A86: "ESP32 via CH340 (flip the plug for the S3)"}
    usb = [p for p in all_ports if p.vid is not None]
    if usb:
        print("serial ports found:", file=sys.stderr)
        for p in usb:
            print(f"  {p.device}  {p.vid:04x}:{p.pid:04x}  {names.get(p.vid, p.description)}", file=sys.stderr)
    else:
        print("no USB serial ports at all (cable without data lines? knob powered off?)", file=sys.stderr)
PY
)
[[ -n $port ]] || { echo "no knob chip with USB vendor $vid: $hint" >&2; exit 1; }
echo "$port"
