#!/usr/bin/env python3
"""Blue Paw Alibi.

One flat illustration: a cat sitting primly with its eyes closed and a
small halo, beside an overturned pot of blue paint. A single trail of
blue pawprints curves from the puddle straight to the cat's one
paint-coated paw. The cat has never seen that paint in its life.

Standard library only: shapes are rasterised by hand at double size,
averaged down, and written as a PNG with zlib.
"""

import math
import os
import struct
import tempfile
import zlib

SS = 2  # supersample factor, averaged down at the end for clean edges
W = H = 1024
SW = W * SS
SH = H * SS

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
FRAME_WOOD = (150, 96, 58)
FRAME_SKY = (190, 222, 235)
FRAME_HILL = (120, 175, 120)
FRAME_HILL2 = (96, 155, 104)
LABEL = (240, 240, 235)
WHISKER = (198, 162, 128)

canvas = bytearray(SW * SH * 3)


def span(y, x0, x1, color):
    """Fill one horizontal run, coordinates already supersampled."""
    if y < 0 or y >= SH:
        return
    x0 = max(0, int(round(x0)))
    x1 = min(SW - 1, int(round(x1)))
    if x1 < x0:
        return
    start = (y * SW + x0) * 3
    canvas[start:start + (x1 - x0 + 1) * 3] = bytes(color) * (x1 - x0 + 1)


def rect(x0, y0, x1, y1, color):
    for y in range(int(y0 * SS), int(y1 * SS) + 1):
        span(y, x0 * SS, x1 * SS, color)


def ellipse(cx, cy, rx, ry, color):
    for yy in range(int((cy - ry) * SS), int((cy + ry) * SS) + 1):
        t = (yy / SS - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        span(yy, (cx - dx) * SS, (cx + dx) * SS, color)


def ellipse_box(x0, y0, x1, y1, color):
    ellipse((x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2, color)


def ellipse_outline(cx, cy, rx, ry, width, color):
    """Ring between the outer ellipse and a shrunken inner one."""
    for yy in range(int((cy - ry) * SS), int((cy + ry) * SS) + 1):
        t = (yy / SS - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        ti = (yy / SS - cy) / max(1.0, ry - width)
        if abs(ti) < 1:
            di = (rx - width) * math.sqrt(1 - ti * ti)
            span(yy, (cx - dx) * SS, (cx - di) * SS, color)
            span(yy, (cx + di) * SS, (cx + dx) * SS, color)
        else:
            span(yy, (cx - dx) * SS, (cx + dx) * SS, color)


def rounded_rect(x0, y0, x1, y1, radius, color):
    rect(x0 + radius, y0, x1 - radius, y1, color)
    rect(x0, y0 + radius, x1, y1 - radius, color)
    for cx, cy in ((x0 + radius, y0 + radius), (x1 - radius, y0 + radius),
                   (x0 + radius, y1 - radius), (x1 - radius, y1 - radius)):
        ellipse(cx, cy, radius, radius, color)


def polygon(points, color):
    ys = [p[1] for p in points]
    for yy in range(int(min(ys) * SS), int(max(ys) * SS) + 1):
        y = yy / SS
        nodes = []
        for i in range(len(points)):
            x0, y0 = points[i]
            x1, y1 = points[(i + 1) % len(points)]
            if (y0 <= y < y1) or (y1 <= y < y0):
                nodes.append(x0 + (y - y0) / (y1 - y0) * (x1 - x0))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            span(yy, nodes[i] * SS, nodes[i + 1] * SS, color)


def thick_line(x0, y0, x1, y1, width, color):
    steps = max(2, int(math.hypot(x1 - x0, y1 - y0) / 2))
    for i in range(steps + 1):
        x = x0 + (x1 - x0) * i / steps
        y = y0 + (y1 - y0) * i / steps
        ellipse(x, y, width / 2, width / 2, color)


def thick_curve(points, width, color):
    for i in range(len(points) - 1):
        thick_line(points[i][0], points[i][1],
                   points[i + 1][0], points[i + 1][1], width, color)


def arc(cx, cy, rx, ry, start_deg, end_deg, width, color):
    """Stroked elliptical arc, angles in degrees, 0 at three o'clock."""
    sweep = (end_deg - start_deg) % 360
    steps = max(8, int(sweep * max(rx, ry) / 40))
    prev = None
    for i in range(steps + 1):
        a = math.radians(start_deg + sweep * i / steps)
        point = (cx + rx * math.cos(a), cy + ry * math.sin(a))
        if prev is not None:
            thick_line(prev[0], prev[1], point[0], point[1], width, color)
        prev = point


def bezier(p0, p1, p2, p3, n=40):
    pts = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        x = u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0]
        y = u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1]
        pts.append((x, y))
    return pts


def pawprint(cx, cy, size, angle_deg, color=PAINT):
    """Main pad plus four toes, rotated so the toes lead the travel."""
    a = math.radians(angle_deg)
    ca, sa = math.cos(a), math.sin(a)

    def place(dx, dy):
        return (cx + dx * ca - dy * sa, cy + dx * sa + dy * ca)

    px, py = place(0, size * 0.15)
    ellipse(px, py, size * 0.32, size * 0.25, color)
    for dx, dy, r in ((-0.33, -0.20, 0.145), (-0.12, -0.30, 0.155),
                      (0.12, -0.30, 0.155), (0.33, -0.20, 0.145)):
        tx, ty = place(dx * size, dy * size)
        ellipse(tx, ty, r * size, r * size, color)


def draw_room():
    rect(0, 0, W, 640, WALL)
    rect(0, 640, W, H, FLOOR)
    rect(0, 632, W, 648, FLOOR_LINE)
    for y in (730, 830, 935):
        rect(0, y - 2, W, y + 2, FLOOR_LINE)
    # one slightly crooked picture frame on the wall
    tilt = 14
    polygon([(110, 120 - tilt), (320, 120 + tilt),
             (320, 290 + tilt), (110, 290 - tilt)], FRAME_WOOD)
    polygon([(130, 140 - tilt), (300, 140 + tilt),
             (300, 270 + tilt), (130, 270 - tilt)], FRAME_SKY)
    ellipse(258, 172, 24, 24, GOLD)
    polygon([(130, 262), (196, 196), (246, 262)], FRAME_HILL)
    polygon([(204, 262), (260, 210), (300, 262)], FRAME_HILL2)


def draw_paint_pot():
    """Overturned paint pot on the left, puddle spilling toward the cat."""
    for cx, cy, rx, ry in ((215, 795, 150, 42), (300, 812, 110, 34),
                           (140, 815, 95, 30), (360, 795, 62, 22)):
        ellipse(cx, cy, rx, ry, PAINT)
    ellipse_box(150, 768, 300, 800, PAINT_LIGHT)
    # pot body lying on its side, mouth facing right
    rounded_rect(58, 635, 243, 790, 18, POT)
    rect(58, 635, 106, 790, POT_DARK)
    rect(123, 635, 168, 790, LABEL)
    ellipse(145, 714, 14, 14, PAINT)
    ellipse(243, 712, 47, 84, POT_DARK)
    ellipse(243, 712, 34, 70, PAINT_DARK)
    ellipse(242, 700, 23, 42, PAINT)
    # a drip running from the pot mouth into the puddle
    thick_curve([(268, 760), (282, 782), (288, 800)], 15, PAINT)


def draw_trail():
    """Blue pawprints curving from the puddle to the cat's painted paw."""
    path = bezier((388, 822), (495, 962), (598, 968), (686, 928), n=60)
    for i, idx in enumerate((4, 19, 34, 49)):
        x, y = path[idx]
        nx, ny = path[min(idx + 2, len(path) - 1)]
        ang = math.degrees(math.atan2(ny - y, nx - x))
        side = 24 if i % 2 == 0 else -24
        px = x + math.cos(math.radians(ang + 90)) * side
        py = y + math.sin(math.radians(ang + 90)) * side
        pawprint(px, py, 88, ang + 90)


def draw_cat():
    cx = 742  # cat centre x

    # tail curled around the right side, striped
    tail = bezier((cx + 118, 880), (cx + 235, 880), (cx + 240, 770), (cx + 168, 745), n=40)
    thick_curve(tail, 46, CAT)
    for t in (0.25, 0.5, 0.75):
        x, y = tail[int(t * (len(tail) - 1))]
        ellipse(x, y, 13, 25, CAT_DARK)
    ellipse(tail[-1][0], tail[-1][1], 24, 24, CREAM)

    # haunches and body (pear shape)
    ellipse_box(cx - 168, 742, cx + 168, 928, CAT)
    ellipse_box(cx - 138, 548, cx + 138, 905, CAT)
    for dx, dy in ((-118, 640), (118, 640), (-128, 712), (128, 712)):
        rounded_rect(cx + dx - 12, dy, cx + dx + 12, dy + 52, 12, CAT_DARK)
    ellipse_box(cx - 74, 596, cx + 74, 880, CREAM)  # cream chest

    # front legs, straight and prim, paws together
    for lx in (cx - 52, cx + 14):
        rounded_rect(lx, 742, lx + 40, 900, 18, CAT)
    ellipse_box(cx + 4, 880, cx + 64, 922, CAT_LIGHT)  # right paw, clean
    for tx in (cx + 24, cx + 42):
        thick_line(tx, 896, tx, 914, 4, CAT_DARK)
    # left paw: coated in blue paint, with a drip
    ellipse_box(cx - 72, 912, cx + 8, 938, PAINT)
    ellipse_box(cx - 66, 878, cx + 2, 922, PAINT)

    # ears
    for sgn in (-1, 1):
        ex = cx + sgn * 92
        polygon([(ex - 52, 428), (ex + sgn * 6, 300), (ex + 58, 414)], CAT)
        polygon([(ex - 28, 410), (ex + sgn * 2, 336), (ex + 34, 400)], PINK)
    ellipse_box(cx - 142, 352, cx + 142, 632, CAT)  # head
    for dx in (-46, 0, 46):  # forehead stripes
        rounded_rect(cx + dx - 10, 368, cx + dx + 10, 420, 10, CAT_DARK)
    for sgn in (-1, 1):  # cheek fluff
        polygon([(cx + sgn * 128, 520), (cx + sgn * 168, 556),
                 (cx + sgn * 120, 574)], CAT)
    ellipse_box(cx - 66, 508, cx + 66, 612, CREAM)  # muzzle

    # eyes closed in serene arcs -- far too calm
    for sgn in (-1, 1):
        arc(cx + sgn * 62, 477, 34, 25, 15, 165, 9, INK)
    # nose and small smug mouth
    polygon([(cx - 17, 532), (cx + 17, 532), (cx, 554)], PINK)
    arc(cx - 16, 559, 18, 19, 20, 160, 6, INK)
    arc(cx + 16, 559, 18, 19, 20, 160, 6, INK)
    # whiskers
    for sgn in (-1, 1):
        for i, dy in enumerate((-14, 4, 22)):
            thick_line(cx + sgn * 52, 548 + dy,
                       cx + sgn * 178, 536 + dy + i * 10, 5, WHISKER)
    # one tiny blue smudge on the nose bridge: the second tell
    ellipse_box(cx + 12, 510, cx + 34, 528, PAINT)

    # halo, tilted just slightly
    ellipse_outline(cx, 262, 106, 23, 15, GOLD)


def downscale():
    """Average each SS-by-SS block into one output pixel."""
    out = bytearray(W * H * 3)
    for y in range(H):
        for x in range(W):
            r = g = b = 0
            for dy in range(SS):
                base = ((y * SS + dy) * SW + x * SS) * 3
                for dx in range(SS):
                    i = base + dx * 3
                    r += canvas[i]
                    g += canvas[i + 1]
                    b += canvas[i + 2]
            o = (y * W + x) * 3
            n = SS * SS
            out[o] = r // n
            out[o + 1] = g // n
            out[o + 2] = b // n
    return bytes(out)


def png_bytes(rgb):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)  # filter: none
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


def main():
    draw_room()
    draw_paint_pot()
    draw_cat()
    draw_trail()
    data = png_bytes(downscale())
    out_dir = "/output" if os.path.isdir("/output") else "."
    target = os.path.join(out_dir, "entry.png")
    fd, tmp = tempfile.mkstemp(dir=out_dir, suffix=".png")
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
        os.chmod(tmp, 0o644)
        os.replace(tmp, target)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


if __name__ == "__main__":
    main()
