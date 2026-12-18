# Heads, Bodies and Legs

The exquisite-corpse game ("Heads, Bodies and Legs") for the
[Waveshare ESP32-S3-Knob-Touch-LCD-1.8](https://www.waveshare.com/esp32-s3-knob-touch-lcd-1.8.htm):
a round 360×360 touchscreen on a rotary knob. The screen shows one figure, made of the head of one
animal, the body of another and the legs of a third. All 10 animals are drawn on the same skeleton:
every neck has the same width at the same height, and so do the hips. Any head fits any body,
and any body fits any pair of legs, so all 1000 figures look strange but still "correct".

## Playing

| Do this | What happens |
|---|---|
| Tap the head, body or legs | That part is selected: a red arc runs round the top of the screen (head), round the bottom (legs), or two arcs mark the sides (body) |
| Turn the knob | The selected part changes to the next animal (left: previous), with a tick |
| Hold anywhere | A random figure: three new parts from three different animals |

The game shows no text at all, so it needs no translation. When all three parts come from the
same animal, the knob gives a double tick. The knob starts where it was left: the figure and the selected part are saved 2 s
after the last change.

```
          .-""""""-.
        /   HEAD     \      y 18..127     tap to select, knob to change
       |----[neck]----|     y 128, x 160..199: every head ends here, every body starts here
       |     BODY     |     y 128..237
       |----[ hip  ]--|     y 238, x 140..219: every body ends here, every pair of legs starts here
        \    LEGS    /      y 238..345
          '-......-'
```

## The 10 animals

Lion, Elephant, Penguin, Giraffe, Frog, Owl, Crocodile, Flamingo, Bear, Octopus: in this knob
order, in [assets/animals.json](assets/animals.json). The names there are only for the tools.

The pictures in `assets/parts/` are placeholders drawn by code (`tools/draw_parts.py`): flat
shapes with an outline, made to try the game. Final pictures replace them file by file (see below).

## Building and flashing

Everything runs through `make` (`make help` lists all targets). Builds run in Docker
(`espressif/idf:v5.5.4`); the Python tools run through [uv](https://docs.astral.sh/uv/), so nothing
is installed on the Mac.

```sh
make doctor      # Docker, the IDF image, uv and the knob
make preview     # the 10 animals and 10 random mixes as images in preview/, no hardware needed
make test        # the game rules and the packed pictures, on the computer
make dev         # pack the pictures, build, flash and watch the console
make shot        # screenshot of the display (knob-shot.png)
make status      # which animals the figure is made of
make cmd C='{"c":"knob","d":1}'   # debug commands: see firmware/main/link.h
```

Plug the knob in with the USB-C orientation that reaches the ESP32-S3 (Espressif USB ID). The
board's second chip, the ESP32, is not used by this game.

## Making the final pictures

The layout lives in [assets/layout.json](assets/layout.json); `make preview` also draws it as
`preview/template.png` (three times larger). Each part is one PNG:

- **Name and size:** `assets/parts/<id>_<head|body|legs>.png`, 360×360 pixels, transparent
  background. The `<id>`s are in `assets/animals.json`. The picture sits where it will be on the
  screen: the PNG is the whole round screen, and only the part's band is used.
- **Bands:** a head only uses rows 18..127, a body 128..237, legs 238..345. Head and body may hang
  up to 40 rows over the part below, beside the seam (hands, wing tips): they are drawn on top of
  it. Anything may reach the screen's round edge; the selection arcs are drawn over the picture.
- **Seams:** in the 4 rows next to a seam a part is exactly as wide as the seam: the neck
  x 160..199 (bottom 4 rows of a head, top 4 rows of a body), the hips x 140..219 (bottom 4 rows of
  a body, top 4 rows of the legs). An outline may add up to 4 px on each side. Draw the neck and
  the hips as plain, straight-sided stubs of one colour there, and no outline across the seam:
  the next part continues the shape.
- **Look:** front view, upright, standing, centred on x = 180, the same outline width and style
  on all 30 pictures, flat colours work best on the small screen. Colours are reduced to RGB565
  (65 536 colours), so avoid fine gradients.

[assets/PROMPT.md](assets/PROMPT.md) is a ready prompt for an image model that says all this,
with a detail line per animal. It asks for one whole animal per picture on flat cyan; the import
cuts it into the three parts and bends the neck and hips to the exact seam width:

`make generate` sends that prompt (with the template attached) to an image model through
[OpenRouter](https://openrouter.ai), Nano Banana 3 by default. The key comes from
`OPENROUTER_API_KEY` or the file `.secrets/openrouter`; both `.secrets/` and the pictures in
`generated/` are gitignored. The chosen style is `assets/style/reference.png` (lion-3); it goes
with every request as the style reference:

```sh
make generate-all                      # 3 pictures of each animal: generated/<id>-1.png ... -3.png
make generate-all ONLY="bear owl" N=2  # only some
make generate ID=bear ARGS="--dry-run" # only show the prompt
```

Or use any image app with the prompt by hand. Either way, then:

```sh
make import IMG=~/Downloads/lion.png ID=lion   # writes assets/parts/lion_*.png and checks them
make preview     # look at the new animal, whole and mixed with the others
make flash
```

To change the skeleton itself (other seam widths or heights), edit `assets/layout.json`, redraw
the placeholders with `make draw` (or adapt the final pictures) and run `make parts`. To add or
rename an animal, edit `assets/animals.json` and add its three pictures; the firmware takes the
count from there.

## How it is built

- `firmware/main/game.c`: the rules (knob, taps, shuffle), plain C, tested by `make test`.
- `firmware/main/ui.c`: the screen (LVGL 8.4): the three part images, the rim arcs, the knob and
  touch handling.
- `firmware/main/store.c`: the last figure in NVS. `link.c`: the debug link over USB.
- `components/knob_board/`: display, touch, knob and haptics; the same component as in
  esp32-synthy.
- `tools/pack_parts.py` checks the PNGs and packs them into `firmware/main/parts.bin`
  (cropped, RGB565 + alpha as LVGL draws it, about 1.3 MB in flash) and `parts_gen.h` (count,
  positions, bands). Both are generated by every `make build` and not committed.
