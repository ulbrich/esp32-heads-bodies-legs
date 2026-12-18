# CLAUDE.md

Guidance for coding agents in this repository. Humans: start with [README.md](README.md).

## What this is

The exquisite-corpse game ("Heads, Bodies and Legs") for the Waveshare ESP32-S3-Knob-Touch-LCD-1.8
(round 360×360 touchscreen on a rotary knob). One ESP32-S3 app in `firmware/`; the board's ESP32
is not used. `components/knob_board/` is shared with the sibling project ../esp32-synthy: keep
the two copies in step when fixing the board layer.

## Commands

```sh
make test         # game rules (host/test_game.c) + picture checks; run after any change
make preview      # preview/*.png: the animals, random mixes and the layout template
make parts        # check assets/parts/*.png against assets/layout.json and pack them
make build        # parts, then the firmware in Docker (espressif/idf:v5.5.4)
make help         # everything else: flash, dev, status, cmd, shot, monitor, ...
```

- Builds run only in Docker. Host tools (esptool, pyserial, Pillow) run through `uv`, and the host
  C compiler falls back to `uvx ziglang cc`. Don't add steps that install things on the Mac.
- Flashing, `status`, `cmd`, `shot` and `monitor` need the knob plugged in (S3 side). Without
  hardware, verify with `make test`, `make preview` (look at the images) and a clean build. Say
  plainly what was not tried on the device.
- ESP-IDF treats warnings as errors. Keep the app warning-free.

## The pictures

- **One layout for all.** `assets/layout.json` is the single source of the bands, the seams (neck,
  hips), the seam depth, the outline slack, the overhang (how far hands may hang over the part
  below; parts are drawn legs, body, head, then the arcs on top) and the safe radius. Every part of every animal meets
  the seams with exactly the seam's width, which is what makes every combination fit. Never
  special-case an animal in the firmware; fix its picture instead.
- `assets/parts/<id>_<part>.png` are sources and committed. They are placeholders from
  `tools/draw_parts.py` until final artwork replaces them; `make draw` overwrites them.
- `tools/pack_parts.py` rejects pictures that break the layout and writes
  `firmware/main/parts.bin` + `parts_gen.h` (generated, gitignored, rebuilt by `make build`).
  Pixels are LVGL 8 `TRUE_COLOR_ALPHA` with `CONFIG_LV_COLOR_16_SWAP`: RGB565 high byte first,
  then alpha. Keep the packer and `sdkconfig.defaults` in step.
- `assets/animals.json` holds the animals in knob order. Their names are for the tools only: the
  game shows no text (no translation needed). Keep it that way; give feedback with pictures,
  arcs and haptics.

## Architecture rules

- `game.c` is plain C without ESP-IDF, so `make test` runs it on the computer. Put rules there,
  not in `ui.c`.
- The UI runs in LVGL's task. Other tasks (the debug link) post to it with `ui_post()` and read
  with `ui_get()`. LVGL calls outside LVGL callbacks and timers need `kb_lock()`/`kb_unlock()`.
- Touch reacts on release (`LV_EVENT_SHORT_CLICKED`), so a long press (shuffle) never also taps.
- NVS writes stall both cores: the figure is saved once, 2 s after the last change.
- Debug link commands (JSON lines over USB, `firmware/main/link.h`) are ignored until
  `link_ready()` at the end of `app_main`. New modules must be safe if called before init.

## Hardware facts

- Opening the S3's USB-Serial/JTAG port with DTR low and RTS high **resets the chip**. The Python
  tools release RTS before DTR. Keep that order in any new tool.
- The knob is a bidirectional switch, not quadrature (GPIO 8 = right, 7 = left). The panel needs
  even-aligned flush areas (LVGL rounder); part images start at even x for the same reason.

## Conventions

- C11, 4-space indent, up to about 120 columns, `static` for everything file-local, `s_` prefix
  for file-scope state. Comments explain why, not what the next line does.
- User-facing text is plain and concrete. The UI uses only ASCII and LVGL's built-in symbols
  (Montserrat lacks most other glyphs).
- Never commit build output, `preview/` or screenshots (gitignored).
- Keep the README in step with behaviour changes, especially the controls table and the picture
  spec.
