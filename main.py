#!/usr/bin/env python3
"""Corgi astronaut slurping ramen in zero gravity.

Stdlib-only deterministic renderer: draws one 1024x1024 PNG to
/output/entry.png (falling back to ./output/entry.png locally).
"""
import math
import os
import struct
import zlib

W = H = 1024
buf = bytearray(W * H * 3)


def clamp(v):
    return 0 if v < 0 else 255 if v > 255 else int(v)


def blend_px(x, y, color, alpha=1.0):
    if 0 <= x < W and 0 <= y < H:
        i = (y * W + x) * 3
        if alpha >= 1.0:
            buf[i], buf[i + 1], buf[i + 2] = color
        elif alpha > 0.0:
            a = alpha
            buf[i] = clamp(buf[i] * (1 - a) + color[0] * a)
            buf[i + 1] = clamp(buf[i + 1] * (1 - a) + color[1] * a)
            buf[i + 2] = clamp(buf[i + 2] * (1 - a) + color[2] * a)


def span(y, x0, x1, color, alpha=1.0):
    if y < 0 or y >= H:
        return
    x0 = max(0, int(math.ceil(x0)))
    x1 = min(W - 1, int(math.floor(x1)))
    if x1 < x0:
        return
    if alpha >= 1.0:
        row = bytes(color) * (x1 - x0 + 1)
        i = (y * W + x0) * 3
        buf[i:i + len(row)] = row
    else:
        for x in range(x0, x1 + 1):
            blend_px(x, y, color, alpha)


def ellipse(cx, cy, rx, ry, color, alpha=1.0):
    for y in range(int(cy - ry), int(cy + ry) + 1):
        t = (y - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        span(y, cx - dx, cx + dx, color, alpha)


def circle(cx, cy, r, color, alpha=1.0):
    ellipse(cx, cy, r, r, color, alpha)


def polygon(points, color, alpha=1.0):
    ys = [p[1] for p in points]
    for y in range(int(min(ys)), int(max(ys)) + 1):
        xs = []
        n = len(points)
        for i in range(n):
            x1, y1 = points[i]
            x2, y2 = points[(i + 1) % n]
            if (y1 <= y < y2) or (y2 <= y < y1):
                xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            span(y, xs[i], xs[i + 1], color, alpha)


def rot_ellipse_pts(cx, cy, rx, ry, deg, n=48):
    a = math.radians(deg)
    ca, sa = math.cos(a), math.sin(a)
    pts = []
    for i in range(n):
        t = 2 * math.pi * i / n
        ex, ey = rx * math.cos(t), ry * math.sin(t)
        pts.append((cx + ex * ca - ey * sa, cy + ex * sa + ey * ca))
    return pts


def rot_ellipse(cx, cy, rx, ry, deg, color, alpha=1.0):
    polygon(rot_ellipse_pts(cx, cy, rx, ry, deg), color, alpha)


def stamp_line(x0, y0, x1, y1, width, color, alpha=1.0):
    dist = math.hypot(x1 - x0, y1 - y0)
    steps = max(1, int(dist * 2))
    r = width / 2
    for i in range(steps + 1):
        t = i / steps
        circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r, color, alpha)


def bezier(p0, p1, p2, p3, width, color, alpha=1.0):
    steps = 90
    prev = p0
    for i in range(1, steps + 1):
        t = i / steps
        mt = 1 - t
        x = mt**3 * p0[0] + 3 * mt * mt * t * p1[0] + 3 * mt * t * t * p2[0] + t**3 * p3[0]
        y = mt**3 * p0[1] + 3 * mt * mt * t * p1[1] + 3 * mt * t * t * p2[1] + t**3 * p3[1]
        stamp_line(prev[0], prev[1], x, y, width, color, alpha)
        prev = (x, y)


def arc(cx, cy, r, a0, a1, width, color, alpha=1.0):
    steps = max(8, int(abs(a1 - a0) * r / 3))
    prev = None
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        p = (cx + r * math.cos(a), cy + r * math.sin(a))
        if prev:
            stamp_line(prev[0], prev[1], p[0], p[1], width, color, alpha)
        prev = p


def ring(cx, cy, r, width, color, alpha=1.0):
    arc(cx, cy, r, 0, 2 * math.pi, width, color, alpha)


def shaded_circle(cx, cy, r, base, light, dark):
    """Sphere-ish shading with an upper-left light source."""
    for y in range(int(cy - r), int(cy + r) + 1):
        for x in range(int(cx - r), int(cx + r) + 1):
            dx, dy = (x - cx) / r, (y - cy) / r
            d2 = dx * dx + dy * dy
            if d2 > 1:
                continue
            nz = math.sqrt(1 - d2)
            lum = max(0.0, -dx * 0.45 - dy * 0.55 + nz * 0.75)
            if lum > 0.62:
                t = (lum - 0.62) / 0.38
                col = tuple(clamp(base[i] + (light[i] - base[i]) * t) for i in range(3))
            else:
                t = lum / 0.62
                col = tuple(clamp(dark[i] + (base[i] - dark[i]) * t) for i in range(3))
            blend_px(x, y, col)


def star(x, y, s, color=(255, 246, 214)):
    stamp_line(x - s, y, x + s, y, 3, color, 0.9)
    stamp_line(x, y - s, x, y + s, 3, color, 0.9)
    circle(x, y, 3, (255, 255, 255))


def droplet(x, y, r, color=(255, 176, 66)):
    shaded_circle(x, y, r, color, (255, 226, 160), (214, 110, 30))
    circle(x - r * 0.35, y - r * 0.4, max(2, r * 0.22), (255, 255, 255), 0.85)


# ---------------------------------------------------------------- palette
NAVY_TOP = (16, 24, 58)
NAVY_BOT = (38, 54, 102)
WALL = (52, 74, 104)
WALL_D = (36, 54, 82)
METAL = (148, 168, 188)
METAL_D = (92, 112, 136)
ORANGE = (232, 138, 62)
ORANGE_D = (196, 102, 40)
CREAM = (255, 240, 214)
CREAM_D = (244, 214, 170)
PINK = (250, 160, 168)
SUIT = (244, 247, 250)
SUIT_D = (196, 210, 224)
TEAL = (38, 178, 178)
RED = (224, 72, 72)
NOODLE = (255, 214, 110)
NOODLE_D = (238, 176, 72)
INK = (38, 32, 40)


def background():
    for y in range(H):
        t = y / H
        col = tuple(clamp(NAVY_TOP[i] + (NAVY_BOT[i] - NAVY_TOP[i]) * t) for i in range(3))
        span(y, 0, W - 1, col)
    # cabin wall panels
    polygon([(0, 0), (560, 0), (430, 1024), (0, 1024)], WALL, 0.55)
    polygon([(0, 760), (1024, 660), (1024, 1024), (0, 1024)], WALL_D, 0.5)
    stamp_line(0, 762, 1024, 662, 6, METAL_D, 0.6)
    stamp_line(558, 0, 428, 1024, 5, METAL_D, 0.45)
    for x, y in [(70, 90), (70, 700), (180, 90), (940, 760), (940, 950), (90, 950)]:
        circle(x, y, 9, METAL_D)
        circle(x - 3, y - 3, 3, METAL)
    # small wall lights
    for x, y in [(120, 210), (150, 560)]:
        circle(x, y, 26, TEAL, 0.18)
        circle(x, y, 11, (170, 240, 235))
        ring(x, y, 15, 5, METAL_D)


def window():
    cx, cy, r = 716, 322, 292
    # glow + rim
    circle(cx, cy, r + 34, (90, 160, 220), 0.16)
    circle(cx, cy, r + 22, METAL_D)
    circle(cx, cy, r + 12, METAL)
    circle(cx, cy, r, (8, 14, 40))
    # stars inside window (deterministic scatter)
    seed = 12345
    for _ in range(90):
        seed = (seed * 1103515245 + 12345) % (2 ** 31)
        a = (seed % 628) / 100.0
        seed = (seed * 1103515245 + 12345) % (2 ** 31)
        rr = r * 0.96 * math.sqrt((seed % 1000) / 1000.0)
        x, y = cx + rr * math.cos(a), cy + rr * math.sin(a)
        if y < cy + 130:
            circle(x, y, 2 if seed % 3 else 3, (235, 242, 255), 0.9)
    star(cx - 190, cy - 170, 13)
    star(cx + 150, cy - 205, 10)
    # Earth: big arc rising from the bottom of the window
    ex, ey, er = cx - 10, cy + 430, 470
    for y in range(int(cy - r), int(cy + r) + 1):
        for x in range(int(cx - r), int(cx + r) + 1):
            if (x - cx) ** 2 + (y - cy) ** 2 > r * r:
                continue
            dx, dy = (x - ex) / er, (y - ey) / er
            d2 = dx * dx + dy * dy
            if d2 > 1:
                continue
            nz = math.sqrt(1 - d2)
            lum = max(0.12, -dx * 0.3 - dy * 0.8 + nz * 0.55)
            base = (46, 128, 220)
            col = tuple(clamp(c * (0.45 + 0.75 * lum)) for c in base)
            blend_px(x, y, col)
    # continents (clipped roughly by staying inside both circles)
    for (gx, gy, grx, gry, deg) in [
        (cx - 170, cy + 200, 66, 32, -18), (cx + 60, cy + 248, 84, 38, 8),
        (cx + 200, cy + 180, 50, 27, 24), (cx - 20, cy + 168, 40, 21, -8),
        (cx + 150, cy + 262, 58, 26, -12),
    ]:
        for (px, py) in rot_ellipse_pts(gx, gy, grx, gry, deg, 40):
            pass
        # fill via scanline but only where inside window+earth
        for y in range(int(gy - gry - 30), int(gy + gry + 30)):
            for x in range(int(gx - grx - 30), int(gx + grx + 30)):
                if (x - cx) ** 2 + (y - cy) ** 2 > r * r:
                    continue
                if (x - ex) ** 2 + (y - ey) ** 2 > er * er:
                    continue
                a = math.radians(deg)
                lx = (x - gx) * math.cos(a) + (y - gy) * math.sin(a)
                ly = -(x - gx) * math.sin(a) + (y - gy) * math.cos(a)
                wob = 1 + 0.18 * math.sin(math.atan2(ly, lx) * 3 + gx)
                if (lx / (grx * wob)) ** 2 + (ly / (gry * wob)) ** 2 <= 1:
                    blend_px(x, y, (74, 186, 110))
    # clouds
    for (gx, gy, grx) in [(cx - 200, cy + 232, 58), (cx - 150, cy + 222, 44),
                          (cx + 96, cy + 196, 62), (cx + 150, cy + 206, 42),
                          (cx + 222, cy + 256, 50), (cx - 52, cy + 282, 72),
                          (cx + 30, cy + 272, 48)]:
        for y in range(int(gy - 15), int(gy + 15)):
            for x in range(int(gx - grx), int(gx + grx)):
                if (x - cx) ** 2 + (y - cy) ** 2 > r * r:
                    continue
                if (x - ex) ** 2 + (y - ey) ** 2 > er * er:
                    continue
                if ((x - gx) / grx) ** 2 + ((y - gy) / 13) ** 2 <= 1:
                    blend_px(x, y, (255, 255, 255), 0.62)
    # atmosphere rim
    arc(ex, ey, er - 4, math.radians(195), math.radians(345), 10, (140, 210, 255), 0.55)
    # glass sheen + rim rivets
    arc(cx, cy, r - 26, math.radians(150), math.radians(215), 16, (255, 255, 255), 0.20)
    for i in range(12):
        a = i * math.pi / 6 + 0.26
        x, y = cx + (r + 17) * math.cos(a), cy + (r + 17) * math.sin(a)
        circle(x, y, 7, METAL_D)
        circle(x - 2, y - 2, 2.5, (220, 232, 244))


def noodle_strand(points, width=11):
    """points: 4 bezier control points; drawn with a darker under-stroke."""
    bezier(*points, width + 5, NOODLE_D)
    bezier(*points, width, NOODLE)


def ramen_cup():
    # floating cup, tilted, at lower right of the corgi
    cx, cy = 782, 690
    # soft shadow blob behind
    ellipse(cx + 16, cy + 96, 128, 30, (10, 16, 40), 0.35)
    # cup body (trapezoid with curved sides)
    polygon([(cx - 118, cy - 46), (cx + 118, cy - 66), (cx + 88, cy + 104),
             (cx - 82, cy + 116)], (250, 250, 252))
    polygon([(cx - 118, cy - 46), (cx + 118, cy - 66), (cx + 104, cy + 6),
             (cx - 106, cy + 24)], RED)
    polygon([(cx - 106, cy + 24), (cx + 104, cy + 6), (cx + 96, cy + 44),
             (cx - 96, cy + 60)], (255, 196, 84))
    # shading on the right side
    polygon([(cx + 58, cy - 60), (cx + 118, cy - 66), (cx + 88, cy + 104),
             (cx + 40, cy + 110)], (190, 200, 216), 0.45)
    # broth surface + noodle mound
    rot_ellipse(cx, cy - 56, 120, 34, -5, (196, 104, 38))
    rot_ellipse(cx, cy - 60, 108, 28, -5, (232, 140, 54))
    for i in range(7):
        a = i * 0.9
        arc(cx + 52 * math.cos(a), cy - 66 + 12 * math.sin(a), 26 - i,
            0.2, 2.8, 9, NOODLE)
    # egg half + greens on the broth
    rot_ellipse(cx - 62, cy - 66, 30, 17, -14, (255, 252, 240))
    circle(cx - 62, cy - 68, 11, (255, 176, 48))
    for gx, gy in [(cx + 58, cy - 78), (cx + 78, cy - 62), (cx + 38, cy - 52)]:
        ring(gx, gy, 8, 5, (70, 190, 100))
    # steam blobs escaping upward
    for sx, sy, sr in [(cx - 70, cy - 150, 20), (cx - 96, cy - 205, 15),
                       (cx + 30, cy - 165, 17)]:
        circle(sx, sy, sr, (255, 255, 255), 0.28)
        circle(sx + sr * 0.7, sy + 6, sr * 0.7, (255, 255, 255), 0.22)


def corgi():
    # ---- suit body (tilted, floating diagonally) ----
    # tail nub
    circle(238, 742, 34, CREAM)
    circle(238, 742, 34, ORANGE_D, 0.0)
    ellipse(240, 736, 30, 26, ORANGE)
    # legs kicking (behind torso bottom)
    stamp_line(330, 800, 268, 884, 64, SUIT)          # left leg
    stamp_line(452, 822, 512, 896, 64, SUIT)          # right leg
    rot_ellipse(252, 902, 52, 30, 38, RED)            # boots
    rot_ellipse(532, 912, 52, 30, -30, RED)
    rot_ellipse(252, 902, 52, 30, 38, (255, 255, 255), 0.0)
    stamp_line(300, 852, 272, 884, 66, SUIT_D, 0.35)
    # torso
    rot_ellipse(392, 712, 168, 152, -14, SUIT_D)
    rot_ellipse(386, 704, 164, 148, -14, SUIT)
    rot_ellipse(340, 650, 110, 88, -20, (255, 255, 255), 0.65)
    # belly patch + belt
    rot_ellipse(400, 760, 104, 78, -14, (232, 240, 248))
    arc(392, 712, 150, math.radians(28), math.radians(152), 26, TEAL)
    circle(392, 856, 17, (255, 196, 84))
    ring(392, 856, 17, 5, ORANGE_D)
    # chest control panel
    polygon([(330, 632), (438, 614), (452, 700), (344, 720)], (58, 78, 104))
    polygon([(338, 640), (430, 624), (442, 692), (350, 710)], (84, 108, 140))
    for i, col in enumerate([RED, (255, 196, 84), (92, 220, 140), TEAL]):
        circle(362 + i * 26, 652 - i * 3, 10, col)
        circle(359 + i * 26, 649 - i * 3, 3.5, (255, 255, 255), 0.8)
    stamp_line(356, 684, 428, 672, 9, (170, 240, 235))
    # shoulder patch (planet badge, no text)
    circle(268, 640, 30, (38, 92, 160))
    ring(268, 640, 30, 5, (255, 196, 84))
    circle(268, 640, 15, (74, 186, 220))
    arc(268, 640, 24, math.radians(160), math.radians(340), 6, (255, 214, 110))
    # oxygen hose looping from the helmet down to the suit
    bezier((196, 470), (110, 560), (150, 700), (252, 742), 26, METAL_D)
    bezier((196, 470), (110, 560), (150, 700), (252, 742), 15, TEAL)
    bezier((196, 470), (110, 560), (150, 700), (252, 742), 6, (140, 230, 225))
    # left arm flailing up
    stamp_line(262, 660, 168, 560, 58, SUIT)
    stamp_line(262, 660, 168, 560, 58, SUIT_D, 0.25)
    circle(158, 546, 36, SUIT)
    for fx, fy in [(132, 512), (158, 502), (184, 512)]:
        stamp_line(158, 540, fx, fy, 20, SUIT)
    ellipse(158, 552, 17, 13, PINK)                   # paw pad
    # right arm reaching to the ramen with chopsticks
    stamp_line(512, 668, 618, 614, 58, SUIT)
    circle(628, 610, 34, SUIT)
    ellipse(636, 618, 15, 12, PINK)

    # ---- head inside helmet ----
    hx, hy = 392, 424
    # ears
    polygon([(hx - 124, hy - 84), (hx - 150, hy - 196), (hx - 50, hy - 146)], ORANGE_D)
    polygon([(hx - 114, hy - 100), (hx - 134, hy - 180), (hx - 64, hy - 140)], ORANGE)
    polygon([(hx - 108, hy - 112), (hx - 120, hy - 162), (hx - 78, hy - 136)], PINK)
    polygon([(hx + 124, hy - 84), (hx + 156, hy - 190), (hx + 54, hy - 148)], ORANGE_D)
    polygon([(hx + 114, hy - 100), (hx + 142, hy - 174), (hx + 66, hy - 142)], ORANGE)
    polygon([(hx + 108, hy - 112), (hx + 128, hy - 156), (hx + 80, hy - 138)], PINK)
    # head
    ellipse(hx, hy, 158, 142, ORANGE_D)
    ellipse(hx, hy - 6, 154, 138, ORANGE)
    ellipse(hx - 40, hy - 62, 96, 66, (244, 164, 92), 0.8)
    # cream face blaze + muzzle
    ellipse(hx, hy + 58, 104, 86, CREAM)
    polygon([(hx - 34, hy - 118), (hx + 34, hy - 118), (hx + 52, hy + 30),
             (hx - 52, hy + 30)], CREAM)
    ellipse(hx, hy - 96, 40, 34, CREAM)
    # cheeks / blush
    ellipse(hx - 104, hy + 52, 34, 20, PINK, 0.75)
    ellipse(hx + 104, hy + 52, 34, 20, PINK, 0.75)
    # eyes looking up-right at the escaping noodle, joyful arcs + pupils
    for ex in (hx - 72, hx + 72):
        ellipse(ex, hy - 18, 27, 33, (255, 255, 255))
        circle(ex + 9, hy - 28, 15, INK)
        circle(ex + 14, hy - 34, 5.5, (255, 255, 255))
        circle(ex + 3, hy - 20, 3, (255, 255, 255), 0.9)
        arc(ex, hy - 22, 30, math.radians(195), math.radians(345), 7, ORANGE_D)
    # brows raised
    arc(hx - 72, hy - 62, 30, math.radians(205), math.radians(320), 8, ORANGE_D)
    arc(hx + 72, hy - 62, 30, math.radians(220), math.radians(335), 8, ORANGE_D)
    # nose + open slurping mouth with tongue
    ellipse(hx, hy + 34, 30, 21, INK)
    ellipse(hx - 10, hy + 27, 10, 6, (255, 255, 255), 0.55)
    ellipse(hx + 6, hy + 92, 44, 36, (122, 44, 52))   # mouth cavity
    ellipse(hx + 8, hy + 108, 30, 20, (250, 130, 150))  # tongue
    arc(hx + 6, hy + 88, 46, math.radians(15), math.radians(165), 7, ORANGE_D)
    # upturned smile corners so the O reads as delight, not shock
    arc(hx - 44, hy + 78, 18, math.radians(100), math.radians(215), 7, ORANGE_D)
    arc(hx + 56, hy + 78, 18, math.radians(-35), math.radians(80), 7, ORANGE_D)
    # little fang
    polygon([(hx - 26, hy + 66), (hx - 12, hy + 66), (hx - 19, hy + 84)], (255, 255, 255))
    # chin fluff
    for fx in (-52, 0, 52):
        polygon([(hx + fx - 22, hy + 122), (hx + fx + 22, hy + 122),
                 (hx + fx, hy + 156)], CREAM)

    # helmet glass over the head
    ring(hx, hy - 16, 218, 20, METAL_D)
    ring(hx, hy - 16, 218, 12, METAL)
    circle(hx, hy - 16, 208, (170, 220, 255), 0.10)
    arc(hx, hy - 16, 188, math.radians(140), math.radians(215), 20, (255, 255, 255), 0.35)
    arc(hx, hy - 16, 196, math.radians(155), math.radians(195), 9, (255, 255, 255), 0.55)
    arc(hx, hy - 16, 182, math.radians(-38), math.radians(8), 12, (255, 255, 255), 0.22)
    # helmet base ring + side lamp
    arc(hx, hy - 16, 218, math.radians(38), math.radians(142), 30, TEAL)
    circle(hx - 216, hy - 30, 20, METAL_D)
    circle(hx - 216, hy - 30, 12, (255, 230, 150))
    circle(hx + 216, hy - 30, 20, METAL_D)
    circle(hx + 216, hy - 30, 12, RED)


def chopsticks_and_noodles():
    # lifted noodle bundle hanging from the chopstick tips, wavy + curling
    for i, off in enumerate([-30, -16, -2, 12, 26]):
        sway = 22 if i % 2 else -18
        noodle_strand([(798 + off, 618), (770 + off + sway, 672),
                       (812 + off - sway, 716), (788 + off + sway // 2, 762)], 10)
    # wavy strands being slurped: from the bundle all the way to the mouth
    noodle_strand([(776, 632), (676, 516), (570, 612), (456, 510)], 11)
    noodle_strand([(762, 648), (652, 560), (552, 636), (452, 526)], 9)
    noodle_strand([(788, 620), (706, 500), (596, 578), (462, 498)], 8)
    # chopsticks on top, thick and dark so they read at a glance
    stamp_line(600, 588, 812, 632, 17, (110, 62, 32))
    stamp_line(600, 588, 812, 632, 7, (196, 132, 76))
    stamp_line(632, 570, 838, 604, 17, (110, 62, 32))
    stamp_line(632, 570, 838, 604, 7, (196, 132, 76))
    # paw gripping over the sticks
    circle(622, 592, 30, SUIT)
    ellipse(614, 600, 14, 11, PINK)
    for fx, fy in [(600, 566), (626, 560), (648, 568)]:
        stamp_line(622, 586, fx, fy, 17, SUIT)
    # escaping noodles spiralling away in zero gravity
    noodle_strand([(730, 600), (660, 470), (760, 400), (688, 300)], 11)
    noodle_strand([(812, 586), (900, 500), (856, 392), (936, 330)], 10)
    noodle_strand([(690, 636), (576, 700), (540, 806), (636, 862)], 10)
    # a noodle looped around the helmet lamp (the gag)
    arc(176, 394, 44, math.radians(-30), math.radians(300), 11, NOODLE_D)
    arc(176, 394, 44, math.radians(-30), math.radians(300), 7, NOODLE)
    noodle_strand([(214, 420), (300, 470), (330, 560), (268, 622)], 9)
    # broth droplets floating everywhere
    for x, y, r in [(660, 420, 15), (716, 356, 11), (880, 452, 14),
                    (928, 556, 10), (596, 742, 12), (700, 852, 14),
                    (540, 330, 10), (848, 268, 9), (640, 238, 8)]:
        droplet(x, y, r)
    # floating green-onion rings + a runaway egg
    for x, y in [(612, 452), (902, 646), (566, 640)]:
        ring(x, y, 11, 6, (70, 190, 100))
    rot_ellipse(918, 742, 34, 24, 24, (255, 252, 240))
    circle(918, 742, 14, (255, 176, 48))
    circle(912, 736, 4.5, (255, 255, 255), 0.85)


def foreground():
    star(120, 360, 12)
    star(930, 120, 11)
    star(150, 850, 10)
    # drifting sparkle dots
    seed = 777
    for _ in range(46):
        seed = (seed * 1103515245 + 12345) % (2 ** 31)
        x = seed % W
        seed = (seed * 1103515245 + 12345) % (2 ** 31)
        y = seed % H
        circle(x, y, 2.5, (255, 255, 255), 0.35)
    # soft vignette
    for y in range(H):
        for x in (0, W - 1):
            pass
    for i in range(46):
        a = 0.16 * (1 - i / 46)
        span(i, 0, W - 1, (4, 6, 20), a)
        span(H - 1 - i, 0, W - 1, (4, 6, 20), a)
        for y in range(H):
            blend_px(i, y, (4, 6, 20), a)
            blend_px(W - 1 - i, y, (4, 6, 20), a)


def write_png(path):
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        raw += buf[y * W * 3:(y + 1) * W * 3]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as fh:
        fh.write(png)


def main():
    background()
    window()
    ramen_cup()
    corgi()
    chopsticks_and_noodles()
    foreground()
    out_dir = "/output" if os.path.isdir("/output") else "output"
    os.makedirs(out_dir, exist_ok=True)
    for name in os.listdir(out_dir):
        p = os.path.join(out_dir, name)
        if os.path.isfile(p):
            os.remove(p)
    write_png(os.path.join(out_dir, "entry.png"))


if __name__ == "__main__":
    main()
