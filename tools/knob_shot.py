#!/usr/bin/env python3
# /// script
# dependencies = ["pyserial", "pillow"]
# ///
"""Save a screenshot of the knob's display as PNG (the firmware streams its next full redraw).
   uv run tools/knob_shot.py PORT [out.png]"""
import json
import sys
import time

import serial
from PIL import Image

W = H = 360
port = sys.argv[1]
out = sys.argv[2] if len(sys.argv) > 2 else "knob-shot.png"

s = serial.Serial()
s.port, s.baudrate, s.timeout = port, 115200, 0.5
# Release RTS before DTR: DTR low while RTS is high means "reset" to the S3's USB-Serial/JTAG
# (that is how esptool resets it), and pyserial would apply DTR first.
s.rts = False
s.open()
s.dtr = False
s.reset_input_buffer()
s.write(b'{"c":"shot"}\n')

img = Image.new("RGB", (W, H))
px = img.load()
buf = b""
deadline = time.time() + 10


def fill(n):
    global buf
    while len(buf) < n:
        if time.time() > deadline:
            sys.exit("no screenshot from the knob (is the firmware running?)")
        buf += s.read(65536)


while True:
    fill(1)
    while b"\n" not in buf:
        fill(len(buf) + 1)
    line, buf = buf.split(b"\n", 1)
    if not line.startswith(b'{"e":"px'):
        continue  # log output
    msg = json.loads(line)
    if msg["e"] == "px_end":
        break
    x0, y0, w, h = msg["x"], msg["y"], msg["w"], msg["h"]
    fill(w * h * 2)
    data, buf = buf[:w * h * 2], buf[w * h * 2:]
    for i in range(w * h):
        v = (data[2 * i] << 8) | data[2 * i + 1]  # LV_COLOR_16_SWAP: big-endian RGB565
        x, y = x0 + i % w, y0 + i // w
        if x < W and y < H:
            px[x, y] = ((v >> 11) * 255 // 31, ((v >> 5) & 63) * 255 // 63, (v & 31) * 255 // 31)
img.save(out)
print(out)
