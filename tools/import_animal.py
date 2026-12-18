#!/usr/bin/env python3
# /// script
# dependencies = ["pillow"]
# ///
"""Turn one generated picture of a whole animal (see assets/PROMPT.md) into its three parts.
   uv run tools/import_animal.py PICTURE ID [ROOT] [--neck Y] [--hip Y]    e.g. ~/Downloads/lion.png lion

The picture is square, any size, on flat cyan (#00FFFF) or transparent. The neck and the hips are
found in the picture (or given in its pixels with --neck/--hip), and head, body and legs are each
scaled into their band and centred. Image models never hit
the joins exactly, so rows near the neck and the hips are squeezed or stretched sideways until
they are exactly as wide as the seam (assets/layout.json): that is what lets every part fit every
other animal's. Writes assets/parts/ID_head.png, ID_body.png, ID_legs.png and says what it changed."""
import json
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw

BLEND = 10  # rows on each side of a seam that are bent towards the seam width (PROMPT.md keeps them plain)
KEY = (0, 255, 255)
SPILL_SOLID = 24  # "cyan excess" min(g, b) - r up to which a pixel is fully part of the figure


def load(path):
    img = Image.open(path).convert("RGBA")
    if img.width != img.height:
        sys.exit(f"{path} is {img.width}x{img.height}: the picture must be square")
    if img.getchannel("A").getextrema()[0] < 255:
        return img  # transparent already
    # Cyan key: how much more green and blue than red a pixel has says how much background is in
    # it (no animal is cyan). Edge pixels get the background taken out of their colour, so the
    # outline keeps no cyan fringe.
    px = img.load()
    for y in range(img.height):
        for x in range(img.width):
            r, g, b, _ = px[x, y]
            spill = min(g, b) - r
            if spill <= SPILL_SOLID:
                continue
            a = 1 - (spill - SPILL_SOLID) / (255 - SPILL_SOLID)
            if a < 0.04:
                px[x, y] = (0, 0, 0, 0)
                continue
            px[x, y] = tuple(max(0, min(255, round((c - (1 - a) * k) / a))) for c, k in zip((r, g, b), KEY)) \
                + (round(a * 255),)
    return img


def runs(alpha_row, thr=128):
    """Opaque runs in one row: [(x0, x1), ...], x1 exclusive."""
    out, start = [], None
    for x, v in enumerate(alpha_row + [0]):
        if v >= thr and start is None:
            start = x
        elif v < thr and start is not None:
            out.append((start, x))
            start = None
    return out


def central_run(img, y, cx, soft=False):
    """The run in row y that contains cx, or the nearest one. soft: including its anti-aliased edge
    (the faint pixels next to it), so that clearing it leaves no trace."""
    a = img.getchannel("A")
    row = [a.getpixel((x, y)) for x in range(img.width)]
    rs = runs(row)
    if not rs:
        return None
    x0, x1 = min(rs, key=lambda r: 0 if r[0] <= cx < r[1] else min(abs(r[0] - cx), abs(r[1] - 1 - cx)))
    if soft:
        while x0 > 0 and row[x0 - 1] > 0:
            x0 -= 1
        while x1 < len(row) and row[x1] > 0:
            x1 += 1
    return x0, x1


def components(alpha, y0, y1, thr=64):
    """Connected shapes (4-neighbour) of the pixels with alpha >= thr in rows y0..y1-1:
    {(x, y): label} and per label its pixel list."""
    w = alpha.width
    px = alpha.load()
    label, members = {}, {}
    for y in range(y0, y1):
        for x in range(w):
            if px[x, y] < thr or (x, y) in label:
                continue
            k = len(members)
            stack, members[k] = [(x, y)], []
            label[(x, y)] = k
            while stack:
                cx_, cy_ = stack.pop()
                members[k].append((cx_, cy_))
                for nx, ny in ((cx_ + 1, cy_), (cx_ - 1, cy_), (cx_, cy_ + 1), (cx_, cy_ - 1)):
                    if 0 <= nx < w and y0 <= ny < y1 and (nx, ny) not in label and px[nx, ny] >= thr:
                        label[(nx, ny)] = k
                        stack.append((nx, ny))
    return label, members


def bend_seam(img, seam, depth, notes, name, overhang=0):
    """Make the figure exactly as wide as the seam next to it. In the `depth` rows on each side the
    figure's trunk is resampled to the seam's span; in the BLEND rows beyond, to a straight taper from
    the seam out to the trunk's own outline, so the silhouette stays smooth.

    The trunk is every shape around the seam that touches the middle of it (neck, hips, both legs).
    Other shapes nearby are not bent. One that lies mostly above the seam (a hand, a wing tip) stays
    whole and belongs to the upper part, hanging up to `overhang` rows over the lower one, which is
    drawn below it. One that lies mostly below (a tail) is trimmed at the seam line.
    Returns the pixels below the seam that belong to the upper part."""
    sx0, sx1, sy = seam["x"][0], seam["x"][1], seam["y"]
    cx = (sx0 + sx1) / 2
    y0, y1 = sy - BLEND, sy + BLEND
    src = img.copy()
    alpha = src.getchannel("A")
    ybot = sy + max(overhang, BLEND)
    label, members = components(alpha, y0, ybot)
    hang = set()
    ref = central_run(src, sy - 2, cx) or (sx0, sx1)
    win = (ref[0] - 2, ref[1] + 2)
    trunk = {label[(x, y)] for y in (sy - 2, sy - 1, sy, sy + 1) for x in range(max(0, win[0]), min(img.width, win[1]))
             if (x, y) in label}
    if not trunk:
        notes.append(f"{name}: nothing at the seam, left as it is")
        return hang

    # Per row, the trunk span: the trunk's runs in that row that reach into the seam window (widened
    # a little more with every row away from the seam), from the first one's start to the last one's
    # end, so both legs and the gap between them count as one span.
    xs = {}
    for k in trunk:
        for x, y in members[k]:
            xs.setdefault(y, set()).add(x)
    rows = {}
    for y, row_xs in xs.items():
        g = 3 + 3 * (sy - 1 - y if y < sy else y - sy)
        runs_ = []
        for x in sorted(row_xs):
            if runs_ and x == runs_[-1][1]:
                runs_[-1][1] = x + 1
            else:
                runs_.append([x, x + 1])
        hit = [r for r in runs_ if r[1] > win[0] - g and r[0] < win[1] + g]
        if hit:
            rows[y] = (hit[0][0], hit[-1][1])
    # other shapes: keep each on the side of the seam where most of it lies
    for k, pts in members.items():
        if k in trunk:
            continue
        above = sum(1 for _, y in pts if y < sy)
        if len(pts) < 40 and all(abs(y - sy) < BLEND - 1 for _, y in pts):
            drop = lambda y: True  # a crumb left over from a fingertip or wing tip: remove it all
        elif min(y for _, y in pts) == y0 or (above * 2 >= len(pts) and max(y for _, y in pts) < ybot - 1):
            # it comes down from above the window (an arm) or lies mostly above: it hangs
            for x, y in pts:  # it hangs over the part below, with its faint anti-aliased edge
                for dx in range(-2, 3):
                    for dy in range(-2, 3):
                        q = (x + dx, y + dy)
                        if q[1] >= sy and 0 <= q[0] < img.width and (q == (x, y) or q not in label):
                            hang.add(q)
            continue
        else:
            drop = lambda y: y < sy
        for x, y in pts:
            if drop(y):
                # with its faint anti-aliased edge, so no specks are left
                for dx in range(-2, 3):
                    for dy in range(-2, 3):
                        nx, ny = x + dx, y + dy
                        if (0 <= nx < img.width and y0 <= ny < y1 and drop(ny)
                                and ((nx, ny) == (x, y) or (nx, ny) not in label)):
                            img.putpixel((nx, ny), (0, 0, 0, 0))

    def soft(y, r):  # the trunk span with its faint anti-aliased edge
        a0, a1 = r
        while a0 > 0 and 0 < alpha.getpixel((a0 - 1, y)) < 64 and (a0 - 1, y) not in label:
            a0 -= 1
        while a1 < img.width and 0 < alpha.getpixel((a1, y)) < 64 and (a1, y) not in label:
            a1 += 1
        return a0, a1

    anchor = {"up": rows.get(y0, (sx0, sx1)), "down": rows.get(y1 - 1, (sx0, sx1))}
    for y in range(y0, y1):
        up = y < sy
        dist = sy - 1 - y if up else y - sy  # 0 next to the seam
        r = rows.get(y)
        if r is None:
            notes.append(f"{name}: row {y} near the seam is empty, filled from the next row")
            r = rows.get(y + 1 if up else y - 1, (sx0, sx1))
            src_y = y + 1 if up else y - 1
        else:
            src_y = y
        a0, a1 = soft(src_y, r)
        t = 0.0 if dist < depth else (dist - depth + 1) / (BLEND - depth)
        ax0, ax1 = anchor["up" if up else "down"]
        tx0 = round(sx0 + (ax0 - sx0) * t)
        tx1 = round(sx1 + (ax1 - sx1) * t)
        # take the trunk pixels out (other shapes stay), then put the resampled trunk back
        for x in range(a0, a1):
            if (x, y) not in label or label[(x, y)] in trunk:
                img.putpixel((x, y), (0, 0, 0, 0))
        # only the solid core of the row is stretched: its faint edge would smear into a spike, and the
        # leftovers of the cyan background in it would show as green dots
        c0, c1 = a0, a1
        while c0 < c1 and alpha.getpixel((c0, src_y)) < 128:
            c0 += 1
        while c1 > c0 and alpha.getpixel((c1 - 1, src_y)) < 128:
            c1 -= 1
        if c1 <= c0:
            continue
        seg = src.crop((c0, src_y, c1, src_y + 1))
        segpx = seg.load()
        for x in range(seg.width):  # drop other shapes from the segment, they are not bent
            p = segpx[x, 0]
            if (c0 + x, src_y) in label and label[(c0 + x, src_y)] not in trunk:
                segpx[x, 0] = (0, 0, 0, 0)
            else:
                segpx[x, 0] = p[:3] + ((255 if p[3] >= 128 else 0),)
        seg = seg.resize((max(1, tx1 - tx0), 1), Image.NEAREST)
        img.alpha_composite(seg, (tx0, y))
        if dist < depth:
            row = img.crop((tx0, y, tx1, y + 1))
            inner = list(row.crop((2, 0, max(3, row.width - 2), 1)).getchannel("A").tobytes())
            if sum(v < 128 for v in inner) > len(inner) // 5:
                notes.append(f"{name}: row {y} has a gap in the seam: --{'hip' if name == 'hips' else 'neck'} Y "
                             f"a little {'higher' if name == 'hips' else 'lower'}")
            row.putalpha(255)
            img.paste(row, (tx0, y))
    w0, w1 = anchor["up"][1] - anchor["up"][0], anchor["down"][1] - anchor["down"][0]
    notes.append(f"{name}: tapered from {w0} px above and {w1} px below to the seam's {sx1 - sx0} px")
    return hang


def landmarks(img, notes, opts):
    """Where the figure's neck and hips are in the generated picture (its own pixels): the neck is
    the lowest of the narrowest rows between head and chest, the hip seam sits just above the gap
    between the legs. Image models do not follow pixel positions in a prompt, so the import finds
    these and scales each part into its band instead. --neck Y / --hip Y override (picture pixels)."""
    a = img.getchannel("A")
    top, bottom = a.point(lambda v: 255 if v >= 128 else 0).getbbox()[1::2]
    h = bottom - top
    col = [x for x in range(img.width) if a.getpixel((x, top + h // 2)) >= 128]
    cx = (col[0] + col[-1]) / 2 if col else img.width / 2

    def width(y):
        r = central_run(img, y, cx)
        return r[1] - r[0] if r and r[0] <= cx < r[1] else None

    neck = opts.get("neck")
    if neck is None:
        rows = [(y, width(y)) for y in range(top + int(0.2 * h), top + int(0.55 * h))]
        rows = [(y, w) for y, w in rows if w]
        wmin = min(w for _, w in rows)
        # the narrow part around the lowest narrowest row; the seam goes into its middle, so that the
        # rows on both sides of it are still neck, not chin or shoulders
        low = max(y for y, w in rows if w <= wmin * 1.12)
        width_at = dict(rows)
        y0 = low
        while width_at.get(y0 - 1) and width_at[y0 - 1] <= wmin * 1.2:
            y0 -= 1
        neck = (y0 + low) // 2
    hip = opts.get("hip")
    if hip is None:
        # the crotch: the first row below the middle where the centre line is empty down to the feet
        crotch = None
        for y in range(top + int(0.5 * h), bottom - int(0.05 * h)):
            if all(a.getpixel((round(cx) + dx, y)) < 128 for dx in (-2, 0, 2)):
                crotch = y
                break
        if crotch is None:
            hip = top + round(h * 0.67)
            notes.append("no gap between the legs found: hip seam put at two thirds of the height (--hip Y to set it)")
        else:
            hip = crotch - max(12, round(0.035 * h))  # in the solid pelvis, clear of the legs' split
    notes.append(f"found the neck at y {neck} and the hips at y {hip} of the picture (figure y {top}..{bottom})")
    return top, neck, hip, bottom, cx


def fit_zones(big, layout, notes, opts, kx=1.0):
    """Scale head, body and legs of the picture each into its band, centred on x = 180. The height scale
    differs per part (each fills its band), the width scale is the same for all, so the widths of
    neck and hips stay as drawn; the seams then bend them to the exact seam width."""
    n = layout["canvas"]
    top, neck, hip, bottom, cx = landmarks(big, notes, opts)
    bands = layout["bands"]
    overall = (bands["legs"][1] - bands["head"][0]) / (bottom - top)
    out = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    for (y0, y1), (t0, t1) in (((top, neck), bands["head"]), ((neck, hip), bands["body"]), ((hip, bottom), bands["legs"])):
        sy = (t1 - t0) / (y1 - y0)
        sx = overall * kx  # one width scale for all parts: a body and its own legs stay as wide as drawn
        part = big.crop((0, y0, big.width, y1))
        part = part.resize((max(1, round(big.width * sx)), t1 - t0), Image.LANCZOS)
        out.alpha_composite(part, (round(n / 2 - cx * sx), t0))
        if not 0.75 < sy / overall < 1.33:
            notes.append(f"the zone at y {y0}..{y1} is {'stretched' if sy > overall else 'squeezed'} by "
                         f"{sy / overall:.2f} against the rest: check its proportions")
    return out


def main():
    if len([a for a in sys.argv[1:] if not a.startswith("--")]) < 2:
        sys.exit(__doc__)
    args, opts = sys.argv[1:], {}
    for name in ("--neck", "--hip"):
        if name in args:
            i = args.index(name)
            opts[name[2:]] = int(args[i + 1])
            del args[i:i + 2]
    src, aid = Path(args[0]).expanduser(), args[1]
    root = Path(args[2]) if len(args) > 2 else Path(__file__).resolve().parent.parent
    layout = json.loads((root / "assets/layout.json").read_text())
    ids = [a["id"] for a in json.loads((root / "assets/animals.json").read_text())["animals"]]
    if aid not in ids:
        sys.exit(f"unknown animal id {aid}: one of {', '.join(ids)} (assets/animals.json)")
    n, depth, radius = layout["canvas"], layout["seam_depth"], layout["safe_radius"]
    neck, hip = layout["seams"]["neck"], layout["seams"]["hip"]
    notes = []

    big = load(src)
    # scale the width so that the hips are exactly as wide as the hip seam: then a body on its own
    # legs needs no bending at all, and the seam only bends where other animals meet
    img = fit_zones(big, layout, [], opts)
    r = central_run(img, hip["y"] - 2, (hip["x"][0] + hip["x"][1]) / 2)
    kx = (hip["x"][1] - hip["x"][0]) / (r[1] - r[0]) if r else 1.0
    img = fit_zones(big, layout, notes, opts, kx)
    overhang = layout["overhang"]
    hang = {"head": bend_seam(img, neck, depth, notes, "neck", overhang),
            "body": bend_seam(img, hip, depth, notes, "hips", overhang)}

    # the round screen: fade out anything beyond the safe radius
    c = (n - 1) / 2
    circle = Image.new("L", (n, n), 0)
    ImageDraw.Draw(circle).ellipse([c - radius + 0.5, c - radius + 0.5, c + radius - 0.5, c + radius - 0.5], fill=255)
    a = img.getchannel("A")
    lost = sum(1 for v, m in zip(a.tobytes(), circle.tobytes()) if v >= 128 and m < 128)
    if lost:
        notes.append(f"cut off {lost} pixels beyond the round screen's safe radius")
    img.putalpha(ImageChops.multiply(a, circle))

    out = root / "assets/parts"
    parts = {}
    for part, (y0, y1) in layout["bands"].items():
        p = Image.new("RGBA", (n, n), (0, 0, 0, 0))
        p.paste(img.crop((0, y0, n, y1)), (0, y0))
        parts[part] = p
    for upper, lower in (("head", "body"), ("body", "legs")):  # hands and the like hang over the part below
        for q in hang[upper]:
            if 0 <= q[1] < n:
                parts[upper].putpixel(q, img.getpixel(q))
                parts[lower].putpixel(q, (0, 0, 0, 0))
    for part, (y0, y1) in layout["bands"].items():
        p = parts[part]
        lost = sum(1 for v in img.crop((0, 0, n, layout["bands"]["head"][0])).getchannel("A").tobytes() if v >= 128) \
            if part == "head" else 0
        if lost:
            notes.append(f"cut off {lost} pixels above the head band (y < {y0}): the head is too tall")
        p.save(out / f"{aid}_{part}.png", optimize=True)
    bottom = layout["bands"]["legs"][1]
    lost = sum(1 for v in img.crop((0, bottom, n, n)).getchannel("A").tobytes() if v >= 128)
    if lost:
        notes.append(f"cut off {lost} pixels below the legs band (y >= {bottom}): the feet reach too low")
    for s in notes:
        print(f"  {s}")
    print(f"wrote assets/parts/{aid}_head.png, _body.png, _legs.png: run make preview to look at them")


if __name__ == "__main__":
    main()
