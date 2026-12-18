#!/usr/bin/env python3
# /// script
# dependencies = ["pillow"]
# ///
"""Check the 30 part images against assets/layout.json and pack them for the firmware.
   uv run tools/pack_parts.py [ROOT] [--check]

Checks every assets/parts/<id>_<part>.png: 360x360, nothing outside the part's band, and in the
seam rows exactly as wide as the seam through its middle (give or take the outline; separate
shapes beside it may stay), and inside the round screen
clear of the selection arcs on its rim. With --check it stops there.

Otherwise writes (both generated, gitignored, rebuilt by make before every build):
  firmware/main/parts.bin   the images, cropped to their content, as LVGL 8 TRUE_COLOR_ALPHA
                            pixels: RGB565 high byte first (CONFIG_LV_COLOR_16_SWAP), then alpha
  firmware/main/parts_gen.h how many animals, the bands, and where each image sits
"""
import json
import sys
from pathlib import Path

from PIL import Image

args = [a for a in sys.argv[1:] if not a.startswith("--")]
ROOT = Path(args[0]) if args else Path(__file__).resolve().parent.parent
CHECK_ONLY = "--check" in sys.argv
LAYOUT = json.loads((ROOT / "assets/layout.json").read_text())
ANIMALS = json.loads((ROOT / "assets/animals.json").read_text())["animals"]
N = LAYOUT["canvas"]
PARTS = ("head", "body", "legs")
SEAMS = {"head": [("neck", "bottom")], "body": [("neck", "top"), ("hip", "bottom")], "legs": [("hip", "top")]}
OPAQUE = 128  # alpha from which a pixel counts as part of the figure


def check(path, part):
    """Problems with one part image, as text; empty if it is fine."""
    errs = []
    img = Image.open(path)
    if img.size != (N, N):
        return [f"is {img.size[0]}x{img.size[1]}, must be {N}x{N}"]
    a = img.convert("RGBA").getchannel("A")
    px = a.load()
    y0, y1 = LAYOUT["bands"][part]
    bbox = a.point(lambda v: 255 if v >= 8 else 0).getbbox()
    if not bbox:
        return ["is empty"]
    if part != "legs":
        y1 += LAYOUT["overhang"]  # hands and the like may hang over the part below
    if bbox[1] < y0 or bbox[3] > y1:
        errs.append(f"draws at y {bbox[1]}..{bbox[3] - 1}, outside its band {y0}..{y1 - 1}")
    r = LAYOUT["safe_radius"]
    c = (N - 1) / 2
    out = [(x, y) for y in range(bbox[1], bbox[3]) for x in range(bbox[0], bbox[2])
           if px[x, y] >= 8 and (x - c) ** 2 + (y - c) ** 2 > r * r]
    if out:
        errs.append(f"{len(out)} pixels outside the round screen's safe radius {r} (e.g. x {out[0][0]} y {out[0][1]})")
    slack, depth = LAYOUT["outline_slack"], LAYOUT["seam_depth"]
    for name, side in SEAMS[part]:
        seam = LAYOUT["seams"][name]
        x0, x1 = seam["x"]
        rows = range(seam["y"], seam["y"] + depth) if side == "top" else range(seam["y"] - depth, seam["y"])
        for y in rows:
            # the run through the seam's centre must be exactly the seam span; separate shapes
            # beside it (a hand, a tail) may stay, they belong to this part either way
            c = (x0 + x1) // 2
            if px[c, y] < OPAQUE:
                errs.append(f"{name} seam: row {y} is empty in the middle, the part must cover x {x0}..{x1 - 1}")
                break
            a0, a1 = c, c
            while a0 > 0 and px[a0 - 1, y] >= OPAQUE:
                a0 -= 1
            while a1 < N - 1 and px[a1 + 1, y] >= OPAQUE:
                a1 += 1
            if a0 > x0 or a1 < x1 - 1 or a0 < x0 - slack or a1 > x1 - 1 + slack:
                errs.append(f"{name} seam: row {y} covers x {a0}..{a1}, must be x {x0}..{x1 - 1} "
                            f"(+-{slack} for the outline)")
                break
    return errs


def rgb565_swapped(r, g, b):
    v = ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)
    return bytes((v >> 8, v & 0xFF))


def pack(img):
    """Crop to the content and encode; returns (x, y, w, h, bytes)."""
    img = img.convert("RGBA")
    x0, y0, x1, y1 = img.getchannel("A").getbbox()
    x0, x1 = x0 & ~1, (x1 + 1) & ~1  # even x keeps redraw areas aligned for the panel
    crop = img.crop((x0, y0, x1, y1))
    raw, out = crop.tobytes(), bytearray()
    for i in range(0, len(raw), 4):
        r, g, b, al = raw[i:i + 4]
        out += rgb565_swapped(r, g, b) if al else b"\0\0"
        out.append(al)
    return x0, y0, x1 - x0, y1 - y0, bytes(out)


def verify(src, x, y, w, h, data, what):
    """Decode the packed pixels the way LVGL reads them and compare with the source image."""
    src = src.convert("RGBA")
    assert x >= 0 and x + w <= N and len(data) == w * h * 3, what
    full = src.getchannel("A")
    outside = full.crop((0, 0, N, N))
    outside.paste(0, (x, y, x + w, y + h))
    assert not outside.getbbox(), f"{what}: content outside the packed area"
    raw = src.crop((x, y, x + w, y + h)).tobytes()
    for i in range(0, w * h, 97):  # a sample of pixels is enough to catch a layout or byte-order slip
        r, g, b, al = raw[4 * i:4 * i + 4]
        hi, lo, pa = data[3 * i:3 * i + 3]
        v = (hi << 8) | lo
        assert pa == al, f"{what}: alpha at pixel {i}"
        if al:
            assert ((v >> 11), (v >> 5) & 63, v & 31) == (r >> 3, g >> 2, b >> 3), f"{what}: colour at pixel {i}"


def c_str(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def main():
    bad = 0
    for a in ANIMALS:
        for part in PARTS:
            path = ROOT / "assets/parts" / f"{a['id']}_{part}.png"
            errs = [f"missing ({path})"] if not path.exists() else check(path, part)
            for e in errs:
                print(f"{a['id']}_{part}.png: {e}", file=sys.stderr)
            bad += bool(errs)
    if bad:
        sys.exit(f"{bad} part image(s) do not fit the layout (assets/layout.json)")
    print(f"{len(ANIMALS) * 3} part images fit the layout")
    if CHECK_ONLY:
        return

    blob, rows = bytearray(), []
    for a in ANIMALS:
        for part in PARTS:
            src = Image.open(ROOT / "assets/parts" / f"{a['id']}_{part}.png")
            x, y, w, h, data = pack(src)
            verify(src, x, y, w, h, data, f"{a['id']}_{part}")
            rows.append(f"    {{{x}, {y}, {w}, {h}, {len(blob)}}},  // {a['id']} {part}")
            blob += data
            blob += b"\0" * (-len(blob) % 4)
    main_dir = ROOT / "firmware/main"
    (main_dir / "parts.bin").write_bytes(blob)
    neck, hip = LAYOUT["seams"]["neck"], LAYOUT["seams"]["hip"]
    bands = LAYOUT["bands"]
    bg = LAYOUT["background"].lstrip("#")
    (main_dir / "parts_gen.h").write_text(f"""// Generated by tools/pack_parts.py from assets/: do not edit.
#pragma once
#include <stdint.h>

// not every file that includes this uses every table
#define PARTS_UNUSED __attribute__((unused))
#define PARTS_ANIMALS {len(ANIMALS)}
#define PARTS_BG 0x{bg}
// y where each band starts and ends (head, body, legs), and the seams between them
PARTS_UNUSED static const int16_t k_band[3][2] = {{{{{bands['head'][0]}, {bands['head'][1]}}}, \
{{{bands['body'][0]}, {bands['body'][1]}}}, {{{bands['legs'][0]}, {bands['legs'][1]}}}}};
#define PARTS_NECK_Y {neck['y']}
#define PARTS_HIP_Y {hip['y']}
#define PARTS_OVERHANG {LAYOUT['overhang']}

typedef struct {{
    int16_t x, y, w, h;  // where the cropped image sits on the 360x360 screen
    uint32_t offset;     // into parts.bin: w * h pixels of 3 bytes (RGB565 swapped, alpha)
}} part_img_t;

// [animal * 3 + part], part 0 head, 1 body, 2 legs
PARTS_UNUSED static const part_img_t k_part_img[PARTS_ANIMALS * 3] = {{
{chr(10).join(rows)}
}};
""")
    print(f"packed {len(blob) // 1024} KiB into {main_dir / 'parts.bin'}")


if __name__ == "__main__":
    main()
