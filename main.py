#!/usr/bin/env python3
"""World's Worst Alarm Clock: Wake the Cat.

A caption-free procedural illustration, drawn with the pure standard
library: a frantic twin-bell alarm clock shouts through a megaphone
while an enormous orange cat, eyes blissfully shut, reaches over in
its sleep and presses the snooze button.
"""
import math
import os
import struct
import sys
import zlib

W = H = 1024
buf = bytearray(W * H * 3)


def hx(s):
    return tuple(int(s[i:i + 2], 16) for i in (1, 3, 5))


def blend(x, y, col, a):
    if a <= 0.0 or x < 0 or y < 0 or x >= W or y >= H:
        return
    if a > 1.0:
        a = 1.0
    i = (y * W + x) * 3
    ia = 1.0 - a
    buf[i] = int(buf[i] * ia + col[0] * a)
    buf[i + 1] = int(buf[i + 1] * ia + col[1] * a)
    buf[i + 2] = int(buf[i + 2] * ia + col[2] * a)


def shade(col, f):
    return tuple(max(0, min(255, int(c * f))) for c in col)


def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def sdf_fill(x0, y0, x1, y1, dist, col, alpha=1.0):
    """Fill where dist(x, y) <= 0, with one pixel of anti-aliasing."""
    for y in range(max(0, int(y0)), min(H, int(y1) + 1)):
        for x in range(max(0, int(x0)), min(W, int(x1) + 1)):
            d = dist(x + 0.5, y + 0.5)
            if d < 0.5:
                blend(x, y, col, alpha * min(1.0, 0.5 - d))


def ellipse(cx, cy, rx, ry, col, rot=0.0, alpha=1.0):
    cs, sn = math.cos(rot), math.sin(rot)
    m = min(rx, ry)
    r = max(rx, ry) + 2

    def dist(x, y):
        dx, dy = x - cx, y - cy
        u = (dx * cs + dy * sn) / rx
        v = (-dx * sn + dy * cs) / ry
        return (math.hypot(u, v) - 1.0) * m

    sdf_fill(cx - r, cy - r, cx + r, cy + r, dist, col, alpha)


def circle(cx, cy, r, col, alpha=1.0):
    ellipse(cx, cy, r, r, col, alpha=alpha)


def capsule(x1, y1, x2, y2, w, col, alpha=1.0):
    """Thick round-ended line segment."""
    dx, dy = x2 - x1, y2 - y1
    ln2 = dx * dx + dy * dy or 1.0
    r = w / 2.0

    def dist(x, y):
        t = max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / ln2))
        return math.hypot(x - (x1 + t * dx), y - (y1 + t * dy)) - r

    sdf_fill(min(x1, x2) - r - 2, min(y1, y2) - r - 2,
             max(x1, x2) + r + 2, max(y1, y2) + r + 2, dist, col, alpha)


def poly(pts, col, alpha=1.0):
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    n = len(pts)

    def dist(x, y):
        inside = False
        best = 1e9
        for i in range(n):
            ax, ay = pts[i]
            bx, by = pts[(i + 1) % n]
            if (ay > y) != (by > y) and x < (bx - ax) * (y - ay) / (by - ay) + ax:
                inside = not inside
            dx, dy = bx - ax, by - ay
            t = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) /
                             (dx * dx + dy * dy or 1.0)))
            best = min(best, math.hypot(x - (ax + t * dx), y - (ay + t * dy)))
        return -best if inside else best

    sdf_fill(min(xs) - 2, min(ys) - 2, max(xs) + 2, max(ys) + 2,
             dist, col, alpha)


def arc(cx, cy, r, a0, a1, w, col, alpha=1.0, ry=None):
    """Stroked arc; angles in radians, y grows downward."""
    ry = r if ry is None else ry
    steps = max(8, int(abs(a1 - a0) * max(r, ry) / 3))
    px = py = None
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        x, y = cx + r * math.cos(a), cy + ry * math.sin(a)
        if px is not None:
            capsule(px, py, x, y, w, col, alpha)
        px, py = x, y


def curve(pts, w, col, alpha=1.0):
    """Smooth stroke through points (Catmull-Rom)."""
    p = [pts[0]] + list(pts) + [pts[-1]]
    for i in range(len(p) - 3):
        for j in range(16):
            t = j / 16.0
            xy = []
            for k in (0, 1):
                v = [p[i + m][k] for m in range(4)]
                xy.append(0.5 * ((2 * v[1]) + (-v[0] + v[2]) * t +
                                 (2 * v[0] - 5 * v[1] + 4 * v[2] - v[3]) * t * t +
                                 (-v[0] + 3 * v[1] - 3 * v[2] + v[3]) * t ** 3))
            circle(xy[0], xy[1], w / 2.0, col, alpha)
    circle(pts[-1][0], pts[-1][1], w / 2.0, col, alpha)


def rrect(cx, cy, hw, hh, rad, col, alpha=1.0):
    def dist(x, y):
        qx = abs(x - cx) - (hw - rad)
        qy = abs(y - cy) - (hh - rad)
        return math.hypot(max(qx, 0), max(qy, 0)) + min(max(qx, qy), 0) - rad

    sdf_fill(cx - hw - 2, cy - hh - 2, cx + hw + 2, cy + hh + 2,
             dist, col, alpha)


# ---------------------------------------------------------------- scene

def background():
    top, mid, floor = hx("#141f42"), hx("#2c4470"), hx("#4a3350")
    for y in range(H):
        if y < 800:
            col = mix(top, mid, y / 800.0)
        else:
            col = mix(floor, hx("#33223c"), (y - 800) / 224.0)
        row = bytes(col) * W
        buf[y * W * 3:(y + 1) * W * 3] = row
    # floor boards
    for i, y in enumerate(range(812, H, 52)):
        capsule(0, y, W, y, 4, hx("#2a1c34"), 0.55)
    for x in range(90, W, 210):
        capsule(x, 800, x - 70, H, 4, hx("#2a1c34"), 0.35)
    # stars
    stars = [(70, 90), (190, 60), (330, 120), (470, 70), (610, 110),
             (730, 55), (860, 130), (960, 80), (120, 210), (900, 240),
             (540, 180), (40, 330), (980, 350), (700, 210), (260, 250)]
    for i, (x, y) in enumerate(stars):
        r = 4 if i % 3 else 6
        circle(x, y, r, hx("#ffe9a8"), 0.85)
        capsule(x - r * 2.2, y, x + r * 2.2, y, 3, hx("#ffe9a8"), 0.5)
        capsule(x, y - r * 2.2, x, y + r * 2.2, 3, hx("#ffe9a8"), 0.5)
    # sleepy crescent moon, top right
    circle(905, 118, 58, hx("#ffdf8e"))
    circle(938, 100, 50, mix(top, mid, 0.13))
    arc(878, 128, 16, 0.15 * math.pi, 0.85 * math.pi, 6, hx("#c99a3f"))
    circle(872, 104, 6, hx("#c99a3f"))
    # rug
    ellipse(540, 892, 470, 112, hx("#1f6f6b"))
    ellipse(540, 892, 420, 94, hx("#27857e"))
    ellipse(540, 892, 350, 74, hx("#1f6f6b"))
    ellipse(540, 892, 270, 54, hx("#2b948a"))
    for a in range(0, 360, 24):
        x = 540 + 385 * math.cos(math.radians(a))
        y = 892 + 84 * math.sin(math.radians(a))
        circle(x, y, 7, hx("#ffd166"), 0.8)


ORANGE = hx("#f59a3c")
ORANGE_D = hx("#d97a24")
CREAM = hx("#fff1d6")
INK = hx("#33231d")


def cushion():
    ellipse(675, 812, 355, 128, hx("#000000"), alpha=0.28)   # shadow
    ellipse(675, 792, 355, 132, hx("#8e3a63"))
    ellipse(675, 778, 330, 116, hx("#a84877"))
    arc(675, 778, 330, 0.05 * math.pi, 0.95 * math.pi, 10,
        hx("#ffd166"), ry=116)
    for x in range(400, 980, 72):                            # tuft buttons
        circle(x, 838, 8, hx("#7c2f55"))


def discarded_props():
    """Everything the clock already tried, abandoned on the floor."""
    ellipse(108, 918, 86, 22, hx("#000000"), alpha=0.25)
    ellipse(108, 908, 86, 22, hx("#e8b93e"))                 # cymbal
    ellipse(108, 902, 58, 15, hx("#f6d06b"))
    circle(108, 894, 13, hx("#c99a3f"))
    capsule(150, 940, 248, 902, 11, hx("#c98d54"))           # drumstick
    circle(252, 900, 13, hx("#e8b98a"))
    rrect(300, 940, 26, 40, 12, hx("#2b948a"))               # air horn can
    poly([(300, 906), (352, 884), (352, 922)], hx("#e4572e"))
    ellipse(352, 903, 9, 20, hx("#ffb59d"))


def clock():
    cx, cy = 255, 652
    ellipse(cx, 848, 180, 34, hx("#000000"), alpha=0.28)     # shadow
    # legs and shoes, mid-scramble
    capsule(195, 782, 168, 830, 26, hx("#8e2f35"))
    capsule(320, 782, 352, 826, 26, hx("#8e2f35"))
    ellipse(158, 838, 44, 20, INK)
    ellipse(366, 834, 44, 20, INK)
    # left arm flailing
    capsule(122, 668, 58, 748, 30, hx("#c63b42"))
    circle(52, 758, 24, CREAM)
    for dx, dy in ((-16, 18), (2, 24), (18, 14)):
        capsule(52, 758, 52 + dx, 758 + dy, 11, CREAM)
    # bell stems, handle, bells
    capsule(185, 545, 152, 492, 18, hx("#8e2f35"))
    capsule(328, 545, 362, 492, 18, hx("#8e2f35"))
    arc(cx, 520, 108, math.pi, 2 * math.pi, 14, hx("#5b3a44"), ry=86)
    ellipse(146, 472, 76, 50, hx("#e8b93e"), rot=-0.62)
    ellipse(132, 458, 44, 24, hx("#f6d06b"), rot=-0.62)
    ellipse(368, 472, 76, 50, hx("#e8b93e"), rot=0.62)
    ellipse(382, 458, 44, 24, hx("#f6d06b"), rot=0.62)
    # snooze button (the cat's paw lands on this; the left half peeks out)
    rrect(238, 480, 60, 24, 18, hx("#ff5964"))
    rrect(238, 471, 60, 12, 10, hx("#ff8a92"))
    # body and face
    circle(cx, cy, 162, hx("#c63b42"))
    arc(cx, cy, 150, 0.55 * math.pi, 1.45 * math.pi, 16, hx("#a52f36"))
    circle(cx, cy, 130, CREAM)
    arc(cx, cy, 130, 0, 2 * math.pi, 7, hx("#8e2f35"))
    for i in range(12):                                      # tick marks
        a = i * math.pi / 6
        r1 = 100 if i % 3 == 0 else 108
        capsule(cx + r1 * math.cos(a), cy + r1 * math.sin(a),
                cx + 120 * math.cos(a), cy + 120 * math.sin(a),
                9 if i % 3 == 0 else 6, INK)
    # short hands near seven, behind the panic
    capsule(cx, cy + 8, cx - 44, cy + 42, 15, INK)
    capsule(cx, cy + 8, cx + 52, cy - 30, 11, INK)
    circle(cx, cy + 8, 13, hx("#c63b42"))
    # panicked eyes, pupils rolled up toward the descending paw
    for ex in (203, 307):
        ellipse(ex, 596, 31, 40, hx("#ffffff"))
        arc(ex, 596, 31, 0, 2 * math.pi, 5, INK, ry=40)
        circle(ex + 13, 578, 12, INK)
        circle(ex + 17, 573, 4, hx("#ffffff"))
    arc(203, 548, 34, 1.15 * math.pi, 1.85 * math.pi, 9, INK, ry=20)
    arc(307, 548, 34, 1.15 * math.pi, 1.85 * math.pi, 9, INK, ry=20)
    # wide-open shouting mouth
    ellipse(cx, 734, 36, 42, hx("#6e1423"))
    ellipse(cx, 758, 24, 17, hx("#ef7d9b"))
    rrect(cx, 704, 24, 9, 7, hx("#ffffff"))
    # right arm stretched up, gripping the megaphone
    capsule(392, 648, 402, 524, 30, hx("#c63b42"))
    # megaphone held high, aimed straight at the cat's ear
    poly([(376, 518), (440, 358), (440, 506)], hx("#e4572e"))
    poly([(400, 494), (440, 392), (440, 472)], hx("#f2762e"))
    ellipse(440, 432, 22, 74, hx("#ffb59d"))
    ellipse(440, 432, 13, 57, hx("#8e2f35"))
    circle(400, 516, 23, CREAM)
    # ringing motion around the bells, sweat flying
    for bx, sgn in ((146, -1), (368, 1)):
        for r in (92, 118):
            a0 = math.pi * (1.05 if sgn < 0 else 1.55)
            arc(bx, 472, r, a0, a0 + 0.42 * math.pi, 9,
                hx("#ffd166"), alpha=0.9, ry=r * 0.72)
    for x, y, s in ((92, 560, 1.0), (428, 420, 0.8), (70, 650, 0.75),
                    (452, 668, 0.65)):
        poly([(x, y - 26 * s), (x - 14 * s, y + 8 * s),
              (x + 14 * s, y + 8 * s)], hx("#7fd4f2"))
        circle(x, y + 8 * s, 14 * s, hx("#7fd4f2"))
        circle(x - 5 * s, y + 2 * s, 4 * s, hx("#dff6ff"))


def cat():
    # tail wrapped around the front of the cushion, striped tip
    curve([(955, 735), (975, 830), (870, 882), (700, 876), (590, 852)],
          56, ORANGE)
    curve([(665, 874), (590, 852)], 56, ORANGE_D)
    # enormous body sunk into the cushion
    ellipse(748, 688, 288, 198, ORANGE)
    arc(748, 688, 276, -0.35 * math.pi, 0.35 * math.pi, 22,
        ORANGE_D, alpha=0.55, ry=186)
    ellipse(765, 762, 188, 102, hx("#ffd9a0"))               # belly
    for x, y, ln in ((905, 560, 62), (945, 635, 68), (920, 725, 56),
                     (838, 522, 52)):                        # back stripes
        capsule(x, y, x - 18, y + ln, 20, ORANGE_D, alpha=0.8)
    ellipse(662, 828, 84, 42, ORANGE)                        # tucked paw
    for dx in (-34, 0, 34):
        capsule(662 + dx, 852, 662 + dx, 834, 7, ORANGE_D)
    # ears: one up, one flopped flat against the noise
    poly([(505, 438), (532, 316), (608, 398)], ORANGE)
    poly([(530, 410), (545, 350), (582, 398)], hx("#f6a8b8"))
    poly([(668, 400), (792, 352), (740, 462)], ORANGE)
    poly([(690, 412), (756, 382), (728, 444)], hx("#f6a8b8"))
    # head held high and clear of the reaching arm
    circle(600, 522, 138, ORANGE)
    arc(600, 522, 128, 0.35 * math.pi, 0.85 * math.pi, 16,
        ORANGE_D, alpha=0.4)
    for dx in (-48, 0, 48):                                  # forehead stripes
        capsule(600 + dx, 402, 600 + dx, 438, 13, ORANGE_D, alpha=0.8)
    ellipse(600, 592, 78, 52, hx("#ffd9a0"))                 # muzzle
    ellipse(508, 584, 32, 21, hx("#f6a8b8"), alpha=0.55)     # cheeks
    ellipse(692, 584, 32, 21, hx("#f6a8b8"), alpha=0.55)
    # blissfully shut eyes
    arc(532, 518, 35, 0.12 * math.pi, 0.88 * math.pi, 10, INK, ry=27)
    arc(668, 518, 35, 0.12 * math.pi, 0.88 * math.pi, 10, INK, ry=27)
    ellipse(600, 572, 21, 14, hx("#e5638c"))                 # nose
    arc(578, 586, 22, 0.05 * math.pi, 0.95 * math.pi, 7, INK, ry=16)
    arc(622, 586, 22, 0.05 * math.pi, 0.95 * math.pi, 7, INK, ry=16)
    for sgn, reach in ((-1, 118), (1, 150)):                 # whiskers
        for dy, tilt in ((-14, -14), (2, 0), (18, 14)):
            capsule(600 + sgn * 58, 580 + dy,
                    600 + sgn * reach, 580 + dy + tilt, 5,
                    hx("#ffffff"), alpha=0.75)
    # sleep bubbles drifting up
    for x, y, r in ((762, 322, 16), (816, 268, 23), (878, 208, 31)):
        circle(x, y, r, hx("#bfe6ff"), alpha=0.38)
        arc(x, y, r, 0, 2 * math.pi, 4, hx("#dff3ff"), alpha=0.7)
        circle(x - r * 0.35, y - r * 0.35, r * 0.22, hx("#ffffff"),
               alpha=0.8)


def snooze_paw_and_sound():
    # the long, lazy arm reaching over in its sleep, routed under the chin
    capsule(655, 748, 478, 652, 64, ORANGE)
    capsule(478, 652, 322, 498, 60, ORANGE)
    for x, y in ((565, 702), (472, 640), (398, 566)):
        capsule(x - 12, y - 24, x + 16, y + 20, 15, ORANGE_D, alpha=0.75)
    # paw squashing the snooze button flat
    ellipse(302, 460, 56, 42, hx("#ffb45e"), rot=-0.45)
    ellipse(278, 446, 32, 21, hx("#ffd9a0"), rot=-0.45)
    for dx, dy in ((-34, 8), (-8, 18), (20, 18)):
        capsule(302 + dx, 460 + dy, 302 + dx - 8, 460 + dy + 20, 7,
                ORANGE_D)
    # sound waves bouncing off the cat's unmoved head
    for r, a in ((42, 0.95), (70, 0.75), (98, 0.5)):
        arc(448, 428, r, -0.6, 0.6, 11, hx("#ffd166"), alpha=a)


def write_png(path):
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        raw += buf[y * W * 3:(y + 1) * W * 3]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    parent = os.path.dirname(os.path.abspath(path))
    os.makedirs(parent, exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)


def main():
    out = (sys.argv[1] if len(sys.argv) > 1
           else os.environ.get("OUTPUT_PATH", "/output/entry.png"))
    background()
    cushion()
    discarded_props()
    clock()
    cat()
    snooze_paw_and_sound()
    write_png(out)
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
