#!/usr/bin/env python3
# /// script
# dependencies = ["pyserial"]
# ///
"""Send debug commands to the knob (newline-delimited JSON, see firmware/main/link.h) and print
what comes back for a moment.
   uv run tools/cmd.py PORT '{"c":"status"}' ['{"c":"knob","d":1}' ...] [--wait SECONDS]"""
import json
import sys
import time
from pathlib import Path

import serial

PARTS = ["head", "body", "legs"]
ANIMALS = [a["name"] for a in json.loads(
    (Path(__file__).resolve().parent.parent / "assets/animals.json").read_text())["animals"]]

args = sys.argv[1:]
wait = 1.0
if "--wait" in args:
    i = args.index("--wait")
    wait = float(args[i + 1])
    del args[i:i + 2]
port, cmds = args[0], args[1:]
for c in cmds:
    json.loads(c)  # fail early on a typo

s = serial.Serial()
s.port, s.baudrate, s.timeout = port, 115200, 0.1
# Release RTS before DTR: DTR low while RTS is high means "reset" to the S3's USB-Serial/JTAG
# (that is how esptool resets it), and pyserial would apply DTR first.
s.rts = False
s.open()
s.dtr = False
for c in cmds:
    s.write(c.encode() + b"\n")
    time.sleep(0.05)
end = time.time() + wait
buf = b""
while time.time() < end:
    buf += s.read(4096)


def animal(i):
    return ANIMALS[i] if 0 <= i < len(ANIMALS) else f"#{i}"


for line in buf.decode("utf-8", "replace").splitlines():
    if line.startswith('{"e":"status"'):
        st = json.loads(line)
        print(f"head {animal(st['head'])}, body {animal(st['body'])}, legs {animal(st['legs'])}; "
              f"the knob turns the {PARTS[st['sel']]}")
    elif line.strip():
        print(line)
