#!/usr/bin/env python3
"""Blue Paw Alibi.

One flat illustration: a cat sitting primly with its eyes closed and a
small halo, beside an overturned pot of blue paint. A single trail of
blue pawprints curves from the puddle straight to the cat's one
paint-coated paw. The cat has never seen that paint in its life.
"""

import math
import os
import tempfile

from PIL import Image, ImageDraw

SS = 2  # supersample factor, downscaled at the end for clean edges
W = H = 1024

WALL = (250, 231, 205)
FLOOR = (238, 220, 196)
FLOOR_LINE = (222, 198, 168)
PAINT = (38, 102, 220)
PAINT_DARK = (28, 78, 178)
PAINT_LIGHT = (96, 150, 240)
CAT = (244, 150, 62)
CAT_DARK = (214, 112, 38)
CAT_LIGHT = (252, 196, 128)
CREAM = (255, 243, 224)
PINK = (244, 140, 150)
INK = (74, 48, 36)
GOLD = (240, 190, 70)
POT = (120, 130, 145)
POT_DARK = (92, 102, 118)


def s(v):
    return v * SS


def box(x0, y0, x1, y1):
    return [s(x0), s(y0), s(x1), s(y1)]


def pawprint_layer(size, color):
    """One pawprint (main pad + four toes) on a transparent layer."""
    img = Image.new("RGBA", (s(size), s(size)), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c = size / 2
    # main pad
    d.ellipse(box(c - size * 0.32, c - size * 0.10, c + size * 0.32, c + size * 0.40), fill=color)
    # four toes fanned above the pad
    for dx, dy, r in ((-0.33, -0.20, 0.145), (-0.12, -0.30, 0.155),
                      (0.12, -0.30, 0.155), (0.33, -0.20, 0.145)):
        d.ellipse(box(c + size * (dx - r), c + size * (dy - r),
                      c + size * (dx + r), c + size * (dy + r)), fill=color)
    return img


def stamp_paw(base, cx, cy, size, angle_deg, color=PAINT + (255,)):
    layer = pawprint_layer(size, color)
    layer = layer.rotate(angle_deg, resample=Image.BICUBIC, expand=True)
    base.alpha_composite(layer, (int(s(cx) - layer.width / 2),
                                 int(s(cy) - layer.height / 2)))


def thick_curve(d, points, width, color):
    """Polyline with round joints/caps drawn as overlapping circles."""
    r = width / 2
    for i in range(len(points) - 1):
        x0, y0 = points[i]
        x1, y1 = points[i + 1]
        steps = max(2, int(math.hypot(x1 - x0, y1 - y0) / 3))
        for t in range(steps + 1):
            x = x0 + (x1 - x0) * t / steps
            y = y0 + (y1 - y0) * t / steps
            d.ellipse(box(x - r, y - r, x + r, y + r), fill=color)


def bezier(p0, p1, p2, p3, n=40):
    pts = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        x = u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0]
        y = u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1]
        pts.append((x, y))
    return pts


def draw_room(d):
    d.rectangle(box(0, 0, W, 640), fill=WALL)
    d.rectangle(box(0, 640, W, H), fill=FLOOR)
    d.rectangle(box(0, 632, W, 648), fill=FLOOR_LINE)
    # floor boards
    for y in (730, 830, 935):
        d.line([s(0), s(y), s(W), s(y)], fill=FLOOR_LINE, width=s(4))
    # one crooked picture frame on the wall
    frame = Image.new("RGBA", (s(210), s(170)), (0, 0, 0, 0))
    fd = ImageDraw.Draw(frame)
    fd.rounded_rectangle(box(4, 4, 206, 166), radius=s(10), fill=(150, 96, 58, 255))
    fd.rectangle(box(22, 22, 188, 148), fill=(190, 222, 235, 255))
    fd.ellipse(box(120, 38, 168, 86), fill=GOLD + (255,))
    fd.polygon([(s(22), s(148)), (s(90), s(84)), (s(140), s(148))], fill=(120, 175, 120, 255))
    fd.polygon([(s(96), s(148)), (s(152), s(96)), (s(188), s(148))], fill=(96, 155, 104, 255))
    frame = frame.rotate(7, resample=Image.BICUBIC, expand=True)
    return frame


def draw_paint_pot(img, d):
    """Overturned paint pot on the left, puddle spilling toward the cat."""
    # puddle: overlapping blobs
    for cx, cy, rx, ry in ((215, 795, 150, 42), (300, 812, 110, 34),
                           (140, 815, 95, 30), (360, 795, 62, 22)):
        d.ellipse(box(cx - rx, cy - ry, cx + rx, cy + ry), fill=PAINT)
    d.ellipse(box(150, 768, 300, 800), fill=PAINT_LIGHT)
    # pot body lying on its side, mouth facing right
    pot = Image.new("RGBA", (s(300), s(240)), (0, 0, 0, 0))
    pd = ImageDraw.Draw(pot)
    pd.rounded_rectangle(box(30, 45, 215, 200), radius=s(18), fill=POT + (255,))
    pd.rectangle(box(30, 45, 78, 200), fill=POT_DARK + (255,))
    pd.ellipse(box(168, 38, 262, 207), fill=POT_DARK + (255,))
    pd.ellipse(box(182, 52, 250, 193), fill=PAINT_DARK + (255,))
    pd.ellipse(box(192, 66, 238, 150), fill=PAINT + (255,))
    # label stripe
    pd.rectangle(box(95, 45, 140, 200), fill=(240, 240, 235, 255))
    pd.ellipse(box(104, 100, 132, 128), fill=PAINT + (255,))
    pot = pot.rotate(-14, resample=Image.BICUBIC, expand=True)
    img.alpha_composite(pot, (int(s(28)), int(s(590))))
    # a drip running from the pot mouth into the puddle
    thick_curve(d, [(268, 735), (282, 765), (288, 792)], 15, PAINT)


def draw_trail(img):
    """Blue pawprints curving from the puddle to the cat's painted paw."""
    path = bezier((388, 822), (495, 962), (598, 968), (686, 928), n=60)
    # sample prints along the path, alternating sides of the centre line
    picks = [4, 19, 34, 49]
    for i, idx in enumerate(picks):
        x, y = path[idx]
        nx, ny = path[min(idx + 2, len(path) - 1)]
        ang = math.degrees(math.atan2(ny - y, nx - x))
        side = 24 if i % 2 == 0 else -24
        px = x + math.cos(math.radians(ang + 90)) * side
        py = y + math.sin(math.radians(ang + 90)) * side
        # print toes point along travel direction (layer toes point up)
        stamp_paw(img, px, py, 88, -(ang + 90))


def draw_cat(img, d):
    cx = 742  # cat centre x

    # tail curled around the right side, striped
    tail = bezier((cx + 118, 880), (cx + 235, 880), (cx + 240, 770), (cx + 168, 745), n=40)
    thick_curve(d, tail, 46, CAT)
    for t in (0.25, 0.5, 0.75):
        x, y = tail[int(t * (len(tail) - 1))]
        d.ellipse(box(x - 13, y - 25, x + 13, y + 25), fill=CAT_DARK)
    tip = tail[-1]
    d.ellipse(box(tip[0] - 24, tip[1] - 24, tip[0] + 24, tip[1] + 24), fill=CREAM)

    # haunches and body (pear shape)
    d.ellipse(box(cx - 168, 742, cx + 168, 928), fill=CAT)
    d.ellipse(box(cx - 138, 548, cx + 138, 905), fill=CAT)
    # back stripes
    for dx, dy in ((-118, 640), (118, 640), (-128, 712), (128, 712)):
        d.rounded_rectangle(box(cx + dx - 12, dy, cx + dx + 12, dy + 52),
                            radius=s(12), fill=CAT_DARK)
    # cream chest
    d.ellipse(box(cx - 74, 596, cx + 74, 880), fill=CREAM)

    # front legs, straight and prim, paws together
    for lx in (cx - 52, cx + 14):
        d.rounded_rectangle(box(lx, 742, lx + 40, 900), radius=s(18), fill=CAT)
    # right paw (clean)
    d.ellipse(box(cx + 4, 880, cx + 64, 922), fill=CAT_LIGHT)
    for tx in (cx + 24, cx + 42):
        d.line([s(tx), s(896), s(tx), s(914)], fill=CAT_DARK, width=s(4))
    # left paw: coated in blue paint, with a drip
    d.ellipse(box(cx - 72, 912, cx + 8, 938), fill=PAINT)
    d.ellipse(box(cx - 66, 878, cx + 2, 922), fill=PAINT)

    # ears
    for sgn in (-1, 1):
        ex = cx + sgn * 92
        d.polygon([(s(ex - 52), s(428)), (s(ex + sgn * 6), s(300)),
                   (s(ex + 58), s(414))], fill=CAT)
        d.polygon([(s(ex - 28), s(410)), (s(ex + sgn * 2), s(336)),
                   (s(ex + 34), s(400))], fill=PINK)
    # head
    d.ellipse(box(cx - 142, 352, cx + 142, 632), fill=CAT)
    # forehead stripes
    for dx in (-46, 0, 46):
        d.rounded_rectangle(box(cx + dx - 10, 368, cx + dx + 10, 420),
                            radius=s(10), fill=CAT_DARK)
    # cheek fluff
    for sgn in (-1, 1):
        d.polygon([(s(cx + sgn * 128), s(520)), (s(cx + sgn * 168), s(556)),
                   (s(cx + sgn * 120), s(574))], fill=CAT)
    # muzzle
    d.ellipse(box(cx - 66, 508, cx + 66, 612), fill=CREAM)

    # eyes closed in serene arcs -- far too calm
    for sgn in (-1, 1):
        ex = cx + sgn * 62
        d.arc(box(ex - 34, 452, ex + 34, 502), start=15, end=165,
              fill=INK, width=s(9))
    # nose and small smug mouth
    d.polygon([(s(cx - 17), s(532)), (s(cx + 17), s(532)), (s(cx), s(554))], fill=PINK)
    d.arc(box(cx - 34, 540, cx + 2, 578), start=300, end=95, fill=INK, width=s(6))
    d.arc(box(cx - 2, 540, cx + 34, 578), start=85, end=240, fill=INK, width=s(6))
    # whiskers
    for sgn in (-1, 1):
        for i, dy in enumerate((-14, 4, 22)):
            x0 = cx + sgn * 52
            x1 = cx + sgn * 178
            d.line([s(x0), s(548 + dy), s(x1), s(536 + dy + i * 10)],
                   fill=(198, 162, 128), width=s(5))
    # one tiny blue smudge on the nose bridge: the second tell
    d.ellipse(box(cx + 12, 510, cx + 34, 528), fill=PAINT)

    # halo, tilted just slightly
    halo = Image.new("RGBA", (s(240), s(90)), (0, 0, 0, 0))
    hd = ImageDraw.Draw(halo)
    hd.ellipse(box(14, 22, 226, 68), outline=GOLD + (255,), width=s(15))
    halo = halo.rotate(6, resample=Image.BICUBIC, expand=True)
    img.alpha_composite(halo, (int(s(cx) - halo.width / 2), int(s(212))))


def render():
    img = Image.new("RGBA", (s(W), s(H)), WALL + (255,))
    d = ImageDraw.Draw(img)
    frame = draw_room(d)
    img.alpha_composite(frame, (int(s(96)), int(s(96))))
    draw_paint_pot(img, d)
    draw_cat(img, d)
    draw_trail(img)
    return img.convert("RGB").resize((W, H), Image.LANCZOS)


def main():
    out_dir = "/output" if os.path.isdir("/output") else "."
    target = os.path.join(out_dir, "entry.png")
    fd, tmp = tempfile.mkstemp(dir=out_dir, suffix=".png")
    os.close(fd)
    try:
        render().save(tmp, format="PNG", optimize=True)
        os.chmod(tmp, 0o644)
        os.replace(tmp, target)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


if __name__ == "__main__":
    main()
