#!/usr/bin/env python3
# /// script
# dependencies = ["pillow"]
# ///
"""Compose figures the way the display shows them, without the hardware: preview/animals.png (the
10 animals whole), preview/mixes.png (random combinations), each tile a round 360x360 screen, and
preview/template.png (the bands and seams, 3x, for making new pictures).
   uv run tools/preview.py [ROOT] [--seed N]"""
import json
import random
import sys
from pathlib import Path

from PIL import Image, ImageDraw

args = sys.argv[1:]
seed = 7
if "--seed" in args:
    i = args.index("--seed")
    seed = int(args[i + 1])
    del args[i:i + 2]
ROOT = Path(args[0]) if args else Path(__file__).resolve().parent.parent
LAYOUT = json.loads((ROOT / "assets/layout.json").read_text())
ANIMALS = json.loads((ROOT / "assets/animals.json").read_text())["animals"]
N = LAYOUT["canvas"]
PARTS = ("head", "body", "legs")


def part(aid, p):
    return Image.open(ROOT / "assets/parts" / f"{aid}_{p}.png").convert("RGBA")


def name(h, b, l):
    return " / ".join(ANIMALS[i]["name"] for i in (h, b, l))


def screen(h, b, l):
    img = Image.new("RGBA", (N, N), LAYOUT["background"])
    for i, p in zip((l, b, h), ("legs", "body", "head")):  # the order the firmware draws them in
        img.alpha_composite(part(ANIMALS[i]["id"], p))
    round_mask = Image.new("L", (N, N), 0)
    ImageDraw.Draw(round_mask).ellipse([0, 0, N - 1, N - 1], fill=255)
    tile = Image.new("RGB", (N, N + 28), "#202020")
    tile.paste(img.convert("RGB"), (0, 0), round_mask)
    ImageDraw.Draw(tile).text((N // 2, N + 14), name(h, b, l), fill="#e0e0e0", anchor="mm")
    return tile


def sheet(combos, path, cols=5):
    rows = (len(combos) + cols - 1) // cols
    out = Image.new("RGB", (cols * N, rows * (N + 28)), "#202020")
    for k, c in enumerate(combos):
        out.paste(screen(*c), ((k % cols) * N, (k // cols) * (N + 28)))
    out.save(path)
    print(path)


def template(path, scale=3):
    """The layout drawn large: the round screen, the three bands and the seam spans, for whoever
    makes the final pictures."""
    k = scale
    screen = Image.new("RGB", (N * k, N * k), LAYOUT["background"])
    d = ImageDraw.Draw(screen)
    tint = {"head": "#dcebf7", "body": "#f7e3dc", "legs": "#e3f2da"}
    for part, (y0, y1) in LAYOUT["bands"].items():  # the round screen cuts the bands' corners off
        d.rectangle([0, y0 * k, N * k, y1 * k - 1], fill=tint[part], outline="#9a8f80")
    img = Image.new("RGB", (N * k, N * k), "#202020")
    circle = Image.new("L", (N * k, N * k), 0)
    ImageDraw.Draw(circle).ellipse([0, 0, N * k - 1, N * k - 1], fill=255)
    img.paste(screen, (0, 0), circle)
    d = ImageDraw.Draw(img)
    for part, (y0, y1) in LAYOUT["bands"].items():
        d.text((96 * k, (y0 + 8) * k), f"{part.upper()}  y {y0}..{y1 - 1}", fill="#5a5048", font_size=9 * k)
    for name, sm in LAYOUT["seams"].items():
        x0, x1, y = sm["x"][0], sm["x"][1], sm["y"]
        d.rectangle([x0 * k, (y - 4) * k, x1 * k - 1, (y + 4) * k - 1], fill="#e2574c")
        d.text(((x1 + 6) * k, (y - 5) * k), f"{name}: x {x0}..{x1 - 1} at y {y}", fill="#b0392f", font_size=8 * k)
    img.save(path)
    print(path)


if __name__ == "__main__":
    d = ROOT / "preview"
    d.mkdir(exist_ok=True)
    n = len(ANIMALS)
    template(d / "template.png")
    sheet([(i, i, i) for i in range(n)], d / "animals.png")
    rnd = random.Random(seed)
    sheet([tuple(rnd.randrange(n) for _ in PARTS) for _ in range(10)], d / "mixes.png")
