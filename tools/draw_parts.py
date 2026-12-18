#!/usr/bin/env python3
# /// script
# dependencies = ["pillow"]
# ///
"""Draw the placeholder parts: a head, a body and legs for each of the 10 animals in
assets/animals.json, as 360x360 PNGs in assets/parts/<id>_<part>.png that follow assets/layout.json.

These are simple hand-made shapes to try the game with. Final artwork replaces the PNGs (same
names, same layout); tools/pack_parts.py then checks and packs whatever is there.
   uv run tools/draw_parts.py [ROOT]"""
import json
import math
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent
LAYOUT = json.loads((ROOT / "assets/layout.json").read_text())
ANIMALS = json.loads((ROOT / "assets/animals.json").read_text())["animals"]
N = LAYOUT["canvas"]
SS = 4  # supersampling: shapes are drawn 4x larger and scaled down, for smooth edges
OUT = LAYOUT["outline"]
NECK, HIP = LAYOUT["seams"]["neck"], LAYOUT["seams"]["hip"]
WHITE = "#fffdf7"


def s(v):
    return round(v * SS)


class Pen:
    """Draws in display coordinates (0..360) on a supersampled transparent canvas."""

    def __init__(self):
        self.img = Image.new("RGBA", (N * SS, N * SS), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.img)

    def ell(self, cx, cy, rx, ry, c):
        self.d.ellipse([s(cx - rx), s(cy - ry), s(cx + rx), s(cy + ry)], fill=c)

    def rect(self, x0, y0, x1, y1, c, r=0):
        self.d.rounded_rectangle([s(x0), s(y0), s(x1) - 1, s(y1) - 1], radius=s(r), fill=c)

    def poly(self, pts, c):
        self.d.polygon([(s(x), s(y)) for x, y in pts], fill=c)

    def line(self, pts, w, c):
        """A thick line through pts with round joints and ends."""
        self.d.line([(s(x), s(y)) for x, y in pts], fill=c, width=s(w), joint="curve")
        for x, y in (pts[0], pts[-1]):
            self.ell(x, y, w / 2, w / 2, c)

    def arc(self, box, a0, a1, w, c=OUT):
        self.d.arc([s(v) for v in box], a0, a1, fill=c, width=s(w))

    def eye(self, cx, cy, r, iris=None, slit=False):
        self.ell(cx, cy, r, r, WHITE)
        if iris:
            self.ell(cx, cy, r * 0.7, r * 0.7, iris)
        if slit:
            self.ell(cx, cy, r * 0.55, r * 0.22, OUT)
        else:
            self.ell(cx, cy + r * 0.1, r * 0.45, r * 0.45, OUT)
        self.ell(cx - r * 0.25, cy - r * 0.2, r * 0.18, r * 0.18, WHITE)

    def dot(self, cx, cy, r, c=OUT):
        self.ell(cx, cy, r, r, c)

    # the seam stubs: every animal draws them, so all parts meet with the same width. They run 8 px
    # past the seam, so the cut there lands in flat colour (no resampling fringe, no visible line).
    def neck_down(self, c, top=108):  # head: the neck down to the seam
        self.rect(NECK["x"][0], top, NECK["x"][1], NECK["y"] + 8, c)

    def neck_up(self, c, bottom=142):  # body: the neck up to the seam
        self.rect(NECK["x"][0], NECK["y"] - 8, NECK["x"][1], bottom, c)

    def hip_down(self, c, top=222):  # body: the hips down to the seam
        self.rect(HIP["x"][0], top, HIP["x"][1], HIP["y"] + 8, c)

    def hip_up(self, c, bottom=250):  # legs: the hips up to the seam
        self.rect(HIP["x"][0], HIP["y"] - 8, HIP["x"][1], bottom, c)


RING = 3  # outline width in px


def finish(pen, part):
    """Scale down, keep only the part's band, cut the seam rows to the seam width, add the outline."""
    img = pen.img.resize((N, N), Image.LANCZOS)
    fill = img.getchannel("A")
    img.putalpha(ImageChops.multiply(fill, band_mask(part, 0)))
    # outline: the silhouette grown by RING px, under the part; outside the band and beside the
    # seam spans it is cut away, so there is no line across a seam (the next part continues it)
    ring = ImageChops.multiply(img.getchannel("A").filter(ImageFilter.MaxFilter(2 * RING + 1)), band_mask(part, RING))
    out = Image.new("RGBA", (N, N), OUT)
    out.putalpha(ring)
    return Image.alpha_composite(out, img)


def band_mask(part, slack):
    """255 where the part may draw: its band, but only the seam span (+ slack) in the seam rows."""
    y0, y1 = LAYOUT["bands"][part]
    depth = LAYOUT["seam_depth"]
    m = Image.new("L", (N, N), 0)
    d = ImageDraw.Draw(m)
    d.rectangle([0, y0, N - 1, y1 - 1], fill=255)
    seams = {"head": [(NECK, "bottom")], "body": [(NECK, "top"), (HIP, "bottom")], "legs": [(HIP, "top")]}[part]
    for seam, side in seams:
        r0, r1 = (seam["y"], seam["y"] + depth) if side == "top" else (seam["y"] - depth, seam["y"])
        d.rectangle([0, r0, N - 1, r1 - 1], fill=0)
        d.rectangle([seam["x"][0] - slack, r0, seam["x"][1] - 1 + slack, r1 - 1], fill=255)
    return m


def spikes(p, cx, cy, r_out, r_in, n, c):
    pts = []
    for i in range(2 * n):
        r = r_out if i % 2 == 0 else r_in
        a = math.pi * i / n - math.pi / 2
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    p.poly(pts, c)


def mirror(f):
    """Call f(sign, x) for the left side (-1) and the right side (+1)."""
    for sg in (-1, 1):
        f(sg)


X = 180  # centre line

# ---------------------------------------------------------------- the animals


def lion(p, part):
    main, mane, light, nose = "#e3a74d", "#b5651d", "#f5d9a3", "#6b3a2a"
    if part == "head":
        spikes(p, X, 72, 56, 45, 18, mane)
        p.neck_down(main)
        mirror(lambda g: p.ell(X + g * 30, 44, 10, 10, main))
        p.ell(X, 78, 38, 35, main)
        p.ell(X, 97, 19, 12, light)
        p.poly([(171, 87), (189, 87), (X, 96)], nose)
        p.arc((166, 92, X, 106), 20, 160, 2)
        p.arc((X, 92, 194, 106), 20, 160, 2)
        p.eye(165, 72, 6, iris="#c58a1e")
        p.eye(195, 72, 6, iris="#c58a1e")
    elif part == "body":
        p.neck_up(main)
        p.ell(X, 182, 50, 50, main)
        p.hip_down(main)
        p.ell(X, 143, 34, 9, mane)
        mirror(lambda g: p.line([(X + g * 42, 152), (X + g * 66, 212)], 22, main))
        mirror(lambda g: p.ell(X + g * 68, 220, 14, 11, light))
        p.ell(X, 192, 27, 32, light)
    else:
        p.hip_up(main)
        p.line([(218, 262), (248, 278), (258, 300)], 6, main)
        p.ell(260, 306, 9, 11, mane)
        p.ell(X, 250, 42, 16, main)
        mirror(lambda g: p.line([(X + g * 20, 252), (X + g * 24, 318)], 26, main))
        mirror(lambda g: p.ell(X + g * 28, 328, 19, 10, light))
        for g in (-1, 1):
            for t in (-6, 0, 6):
                p.line([(X + g * 28 + t, 324), (X + g * 28 + t, 333)], 1.5, OUT)


def elephant(p, part):
    grey, dark, pink, tusk = "#9aa3ad", "#7d8690", "#e8b9b9", "#fffaf0"
    if part == "head":
        mirror(lambda g: p.ell(X + g * 50, 68, 34, 37, grey))
        mirror(lambda g: p.ell(X + g * 52, 68, 23, 26, pink))
        p.neck_down(grey, top=100)
        p.ell(X, 64, 40, 40, grey)
        p.line([(X, 88), (182, 108), (196, 118), (212, 112), (218, 100)], 15, grey)
        for y in (96, 103):
            p.arc((172, y - 4, 190, y + 4), 20, 160, 1.5, dark)
        p.poly([(168, 92), (158, 110), (163, 111), (173, 95)], tusk)
        p.eye(165, 58, 5)
        p.eye(195, 58, 5)
    elif part == "body":
        p.neck_up(grey)
        p.ell(X, 182, 56, 52, grey)
        p.hip_down(grey)
        mirror(lambda g: p.line([(X + g * 46, 152), (X + g * 64, 214)], 28, grey))
        for g in (-1, 1):
            for t in (-8, 0, 8):
                p.ell(X + g * 64 + t, 226, 3.5, 3, tusk)
        for y in (170, 186, 202):
            p.arc((150, y - 6, 210, y + 6), 200, 340, 1.5, dark)
    else:
        p.hip_up(grey)
        p.line([(220, 252), (236, 272)], 4, grey)
        p.ell(238, 276, 4, 6, OUT)
        p.ell(X, 250, 40, 14, grey)
        mirror(lambda g: p.rect(X + g * 21 - 15, 244, X + g * 21 + 15, 330, grey, r=8))
        for g in (-1, 1):
            for t in (-9, 0, 9):
                p.ell(X + g * 21 + t, 327, 4, 3, tusk)


def penguin(p, part):
    black, white, orange = "#262a33", "#f7f7f2", "#f29a2e"
    if part == "head":
        p.neck_down(black)
        p.ell(X, 70, 42, 44, black)
        p.ell(166, 76, 16, 21, white)
        p.ell(194, 76, 16, 21, white)
        p.eye(167, 72, 6)
        p.eye(193, 72, 6)
        p.poly([(170, 88), (190, 88), (X, 101)], orange)
    elif part == "body":
        p.neck_up(black)
        p.ell(X, 186, 48, 54, black)
        p.hip_down(black)
        mirror(lambda g: p.poly([(X + g * 44, 150), (X + g * 74, 210), (X + g * 64, 216), (X + g * 38, 178)], black))
        p.ell(X, 190, 32, 40, white)
    else:
        p.hip_up(black)
        p.ell(X, 266, 44, 32, black)
        p.ell(X, 262, 30, 24, white)
        p.poly([(172, 292), (188, 292), (X, 306)], black)
        mirror(lambda g: p.ell(X + g * 22, 312, 20, 8, orange))
        for g in (-1, 1):
            for t in (-8, 0, 8):
                p.line([(X + g * 22 + t, 307), (X + g * 22 + t, 316)], 1.5, "#c6741a")


def giraffe(p, part):
    yellow, spot, hoof, mane, light = "#f2c14e", "#a0522d", "#4a3426", "#8b5a2b", "#f8e0a8"
    if part == "head":
        p.line([(176, 34), (172, 22)], 4, yellow)
        p.line([(194, 34), (198, 22)], 4, yellow)
        p.dot(172, 21, 4, hoof)
        p.dot(198, 21, 4, hoof)
        p.poly([(168, 52), (194, 52), (200, 128), (160, 128)], yellow)
        p.neck_down(yellow)
        p.line([(166, 54), (160, 116)], 5, mane)
        mirror(lambda g: p.ell(X + g * 26, 40, 11, 5, yellow))
        p.ell(186, 46, 22, 18, yellow)
        p.ell(198, 56, 14, 10, light)
        p.dot(196, 54, 1.5)
        p.dot(203, 54, 1.5)
        p.eye(179, 40, 4.5)
        for x, y, r in ((176, 74, 5), (186, 90, 6), (174, 104, 5), (190, 114, 5)):
            p.ell(x, y, r, r * 0.8, spot)
    elif part == "body":
        p.neck_up(yellow)
        p.ell(X, 184, 56, 46, yellow)
        p.hip_down(yellow)
        mirror(lambda g: p.line([(X + g * 40, 160), (X + g * 62, 222)], 12, yellow))
        mirror(lambda g: p.ell(X + g * 63, 228, 7, 5, hoof))
        for x, y, r in ((160, 164, 8), (196, 158, 7), (180, 186, 9), (150, 200, 7), (208, 196, 8),
                        (172, 214, 6), (196, 220, 6), (180, 146, 5)):
            p.ell(x, y, r, r * 0.8, spot)
    else:
        p.hip_up(yellow)
        p.line([(218, 252), (232, 286)], 3, yellow)
        p.ell(233, 292, 4, 7, mane)
        p.ell(X, 248, 40, 12, yellow)
        mirror(lambda g: p.line([(X + g * 20, 248), (X + g * 24, 324)], 13, yellow))
        mirror(lambda g: p.ell(X + g * 23, 288, 8, 6, yellow))
        mirror(lambda g: p.rect(X + g * 24 - 8, 322, X + g * 24 + 8, 334, hoof, r=3))
        for x, y in ((158, 262), (203, 268), (157, 304), (204, 306)):
            p.ell(x, y, 4, 3, spot)


def frog(p, part):
    green, light, dark, mouth = "#6dbf4b", "#c8e88a", "#3f8a2e", "#e57373"
    if part == "head":
        p.neck_down(green)
        p.ell(X, 84, 62, 34, green)
        mirror(lambda g: p.ell(X + g * 32, 54, 19, 19, green))
        p.eye(148, 54, 12, iris="#e8d44d", slit=True)
        p.eye(212, 54, 12, iris="#e8d44d", slit=True)
        p.arc((136, 64, 224, 104), 25, 155, 3)
        mirror(lambda g: p.ell(X + g * 40, 88, 6, 4, mouth))
        p.dot(174, 78, 1.5)
        p.dot(186, 78, 1.5)
    elif part == "body":
        p.neck_up(green)
        p.ell(X, 186, 50, 48, green)
        p.hip_down(green)
        mirror(lambda g: p.line([(X + g * 42, 156), (X + g * 66, 192), (X + g * 56, 218)], 14, green))
        for g in (-1, 1):
            for t in (-8, 0, 8):
                p.ell(X + g * 56 + t, 224, 4, 4, light)
        p.ell(X, 194, 32, 34, light)
        for x, y in ((160, 160), (204, 168), (150, 214), (212, 212)):
            p.ell(x, y, 5, 4, dark)
    else:
        p.hip_up(green)
        p.ell(X, 250, 44, 18, green)
        mirror(lambda g: p.ell(X + g * 36, 272, 30, 22, green))
        mirror(lambda g: p.line([(X + g * 52, 286), (X + g * 28, 318)], 12, green))
        mirror(lambda g: p.poly([(X + g * 46, 334), (X + g * 10, 334), (X + g * 18, 316), (X + g * 38, 314)], light))
        for x, y in ((152, 268), (210, 276)):
            p.ell(x, y, 5, 4, dark)


def owl(p, part):
    brown, light, face, beak, dark = "#8b5e3c", "#dcbc97", "#ecd8b8", "#e3a21a", "#5c3b22"
    if part == "head":
        p.neck_down(brown)
        mirror(lambda g: p.poly([(X + g * 44, 44), (X + g * 36, 20), (X + g * 22, 40)], brown))
        p.ell(X, 74, 52, 46, brown)
        p.ell(160, 72, 22, 22, face)
        p.ell(200, 72, 22, 22, face)
        p.eye(160, 72, 13, iris="#f0b429")
        p.eye(200, 72, 13, iris="#f0b429")
        p.poly([(174, 88), (186, 88), (X, 103)], beak)
    elif part == "body":
        p.neck_up(brown)
        p.ell(X, 186, 52, 52, brown)
        p.hip_down(brown)
        mirror(lambda g: p.poly([(X + g * 46, 150), (X + g * 76, 222), (X + g * 56, 228), (X + g * 34, 180)], dark))
        p.ell(X, 194, 34, 38, light)
        for y in (170, 186, 202, 218):
            for x in (166, 180, 194):
                p.arc((x - 5, y - 4, x + 5, y + 4), 20, 160, 1.5, dark)
    else:
        p.hip_up(brown)
        p.ell(X, 256, 46, 26, brown)
        p.ell(X, 252, 30, 18, light)
        p.poly([(164, 276), (196, 276), (188, 302), (172, 302)], dark)
        mirror(lambda g: p.rect(X + g * 18 - 5, 278, X + g * 18 + 5, 308, light, r=3))
        for g in (-1, 1):
            x = X + g * 18
            for dx in (-12, 0, 12):
                p.line([(x, 306), (x + dx, 320)], 3, beak)


def crocodile(p, part):
    green, belly, dark = "#4f8a3a", "#dcd79e", "#2f5a22"
    if part == "head":
        p.neck_down(green, top=100)
        p.rect(150, 62, 262, 102, green, r=16)
        p.ell(168, 76, 34, 32, green)
        p.ell(160, 48, 13, 12, green)
        p.ell(190, 50, 11, 10, green)
        p.eye(160, 47, 7, iris="#d4c13a", slit=True)
        p.eye(190, 49, 6, iris="#d4c13a", slit=True)
        p.line([(146, 92), (258, 92)], 2.5, dark)
        for x in range(178, 254, 10):
            p.poly([(x, 92), (x + 6, 92), (x + 3, 99)], WHITE)
        p.dot(252, 70, 2)
        p.dot(244, 69, 2)
    elif part == "body":
        p.neck_up(green)
        p.rect(132, 136, 228, 236, green, r=30)
        p.hip_down(green)
        mirror(lambda g: p.line([(X + g * 44, 160), (X + g * 70, 198)], 16, green))
        for g in (-1, 1):
            for t in (-6, 0, 6):
                p.poly([(X + g * 72 + t - 3, 204), (X + g * 72 + t + 3, 204), (X + g * 74 + t, 212)], WHITE)
        p.rect(152, 150, 208, 230, belly, r=18)
        for y in range(162, 226, 12):
            p.line([(156, y), (204, y)], 1.5, "#b5b07a")
    else:
        p.hip_up(green)
        p.poly([(206, 246), (236, 262), (280, 300), (266, 312), (206, 278)], green)
        p.line([(214, 258), (226, 266), (238, 276), (250, 286), (262, 298)], 2, dark)
        p.ell(X, 252, 44, 18, green)
        mirror(lambda g: p.line([(X + g * 22, 252), (X + g * 30, 296), (X + g * 20, 318)], 18, green))
        for g in (-1, 1):
            for t in (-8, 0, 8):
                p.poly([(X + g * 20 + t - 3, 326), (X + g * 20 + t + 3, 326), (X + g * 20 + t, 334)], WHITE)


def flamingo(p, part):
    pink, dark, leg, beak = "#f28cb1", "#d85c8a", "#e57aa0", "#f5e6d8"
    if part == "head":
        p.line([(190, 54), (174, 72), (176, 94), (X, 108)], 14, pink)
        p.poly([(173, 100), (187, 100), (200, 116), (200, 128), (160, 128), (160, 116)], pink)
        p.neck_down(pink, top=116)
        p.ell(196, 40, 21, 18, pink)
        p.poly([(210, 34), (234, 44), (230, 62), (220, 54), (208, 50)], beak)
        p.poly([(224, 50), (234, 44), (230, 62)], OUT)
        p.eye(198, 36, 4.5, iris="#f0b429")
    elif part == "body":
        p.neck_up(pink)
        p.poly([(232, 170), (262, 184), (232, 200)], dark)
        p.ell(184, 184, 54, 44, pink)
        p.hip_down(pink)
        p.ell(196, 182, 36, 25, dark)
        for y in (174, 184, 194):
            p.line([(176, y), (214, y + 2)], 1.5, pink)
    else:
        p.hip_up(pink, bottom=244)
        p.poly([(140, 238), (220, 238), (198, 262), (162, 262)], pink)
        p.line([(172, 258), (172, 330)], 6, leg)
        p.dot(172, 296, 4.5, leg)
        p.poly([(158, 330), (186, 330), (180, 337), (156, 337)], leg)
        p.line([(190, 258), (192, 292), (218, 274)], 6, leg)
        p.dot(192, 292, 4.5, leg)


def bear(p, part):
    brown, muzzle, nose, inner = "#7b4a2a", "#c89f74", "#2a1a10", "#b07a52"
    if part == "head":
        mirror(lambda g: p.ell(X + g * 34, 36, 15, 15, brown))
        mirror(lambda g: p.ell(X + g * 34, 36, 8, 8, inner))
        p.neck_down(brown)
        p.ell(X, 70, 46, 42, brown)
        p.ell(X, 90, 20, 15, muzzle)
        p.ell(X, 83, 8, 6, nose)
        p.line([(X, 88), (X, 95)], 2, OUT)
        p.arc((170, 90, X, 100), 20, 160, 2)
        p.arc((X, 90, 190, 100), 20, 160, 2)
        p.eye(163, 64, 5)
        p.eye(197, 64, 5)
    elif part == "body":
        p.neck_up(brown)
        p.ell(X, 184, 54, 54, brown)
        p.hip_down(brown)
        mirror(lambda g: p.line([(X + g * 46, 152), (X + g * 66, 212)], 24, brown))
        mirror(lambda g: p.ell(X + g * 66, 220, 14, 12, brown))
        mirror(lambda g: p.ell(X + g * 66, 222, 7, 6, muzzle))
        p.ell(X, 192, 34, 38, muzzle)
    else:
        p.hip_up(brown)
        p.dot(224, 252, 8, brown)
        p.ell(X, 250, 46, 18, brown)
        mirror(lambda g: p.rect(X + g * 22 - 17, 244, X + g * 22 + 17, 318, brown, r=14))
        mirror(lambda g: p.ell(X + g * 24, 322, 22, 12, brown))
        mirror(lambda g: p.ell(X + g * 24, 323, 10, 6, muzzle))


def octopus(p, part):
    purple, light, sucker = "#8e5bb5", "#c9a3e3", "#f0d6ff"
    if part == "head":
        p.neck_down(purple, top=100)
        p.ell(X, 64, 50, 46, purple)
        for x, y, r in ((160, 42, 6), (198, 36, 5), (210, 58, 4), (150, 62, 4)):
            p.dot(x, y, r, light)
        p.eye(162, 86, 10, iris="#f5d76e", slit=True)
        p.eye(198, 86, 10, iris="#f5d76e", slit=True)
    elif part == "body":
        p.neck_up(purple)
        p.ell(X, 172, 46, 42, purple)
        p.poly([(146, 200), (214, 200), (220, 238), (140, 238)], purple)
        mirror(lambda g: p.line([(X + g * 40, 160), (X + g * 70, 182), (X + g * 80, 210), (X + g * 64, 226),
                                 (X + g * 50, 214)], 14, purple))
        for g in (-1, 1):
            for x, y in ((62, 178), (76, 198), (76, 216)):
                p.dot(X + g * x, y, 2.5, sucker)
        p.arc((166, 182, 194, 200), 20, 160, 2)
    else:
        p.hip_up(purple)
        p.ell(X, 248, 42, 14, purple)
        for x0, wiggle in ((150, -1), (170, 1), (190, -1), (210, 1)):
            pts = [(x0, 248), (x0 + wiggle * 12, 274), (x0 - wiggle * 6, 300), (x0 + wiggle * 14, 322),
                   (x0 + wiggle * 26, 318)]
            p.line(pts, 13, purple)
            for (ax, ay), (bx, by) in zip(pts[1:], pts[2:]):
                p.dot((ax + bx) / 2, (ay + by) / 2, 2.5, sucker)


DRAW = {f.__name__: f for f in (lion, elephant, penguin, giraffe, frog, owl, crocodile, flamingo, bear, octopus)}

if __name__ == "__main__":
    out = ROOT / "assets/parts"
    out.mkdir(parents=True, exist_ok=True)
    for a in ANIMALS:
        for part in ("head", "body", "legs"):
            p = Pen()
            DRAW[a["id"]](p, part)
            finish(p, part).save(out / f"{a['id']}_{part}.png", optimize=True)
    print(f"drew {len(ANIMALS) * 3} parts into {out}")
