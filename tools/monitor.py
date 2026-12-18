#!/usr/bin/env python3
# /// script
# dependencies = ["pyserial"]
# ///
"""Print the S3 console for N seconds (default 60) without resetting the chip. Reconnects when
the port drops (the native USB re-enumerates after a reset).
   uv run tools/monitor.py PORT [SECONDS]"""
import sys
import time

import serial

port, secs = sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 60
end = time.time() + secs
while time.time() < end:
    try:
        s = serial.Serial()
        s.port, s.baudrate, s.timeout = port, 115200, 0.2
        s.rts = False  # release RTS before DTR, see tools/cmd.py
        s.open()
        s.dtr = False
        while time.time() < end:
            data = s.read(4096)
            if data:
                sys.stdout.write(data.decode("utf-8", "replace"))
                sys.stdout.flush()
        s.close()
    except (serial.SerialException, OSError):
        time.sleep(0.3)
