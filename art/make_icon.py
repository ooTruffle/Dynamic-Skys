"""Generates the Dynamic Skies mod icon (icon.png) and OneConfig sidebar icon (oneconfig_icon.svg).

Matches the style of the NickHider / ClientTag / Clientmetics icons: a dark rounded tile with a
purple-gradient line glyph and lavender accent details, drawn on a 24-unit grid.

    python art/make_icon.py
"""
import math
import os

import numpy as np
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "src", "main", "resources", "assets", "dynamicskies")

SIZE = 640
SS = 4  # supersampling
S = 16.5  # px per grid unit (same as the sibling icons)
OFF = 122.0  # px offset so grid unit 12 lands on the tile centre

# ---- glyph geometry (24-unit grid) ----
DX, DY = -0.3, 1.1
MAIN_W = 2.0  # main outline stroke
ACC_W = 1.3  # accent stroke
GAP = 1.0  # clearance between the cloud and the sun behind it

CLOUD = [  # (cx, cy, r) bumps
    (7.0 + DX, 15.6 + DY, 3.0),
    (11.8 + DX, 12.6 + DY, 4.4),
    (16.6 + DX, 15.0 + DY, 3.6),
]
CLOUD_BOTTOM = 18.6 + DY
SUN = (15.6 + DX, 8.2 + DY, 2.6)
RAY_IN, RAY_OUT = 4.2, 5.4
RAY_ANGLES = [-135, -90, -45, 0]
SPARKLE = (5.5 + DX, 6.5 + DY, 2.1)  # centre, half-size

LIGHT = np.array([0xC0, 0x88, 0xFB], float)
DARK = np.array([0x93, 0x62, 0xF6], float)
LAVENDER = (0xD8, 0xB4, 0xFE)
BG_TOP = np.array([0x1D, 0x17, 0x2B], float)
BG_BOT = np.array([0x10, 0x0D, 0x1A], float)
BORDER = (0x3A, 0x2C, 0x56)


def px(u):
    return (OFF + S * u) * SS


def new_mask():
    return Image.new("L", (SIZE * SS, SIZE * SS), 0)


def circle(d, cx, cy, r, fill):
    d.ellipse([px(cx) - r * S * SS, px(cy) - r * S * SS, px(cx) + r * S * SS, px(cy) + r * S * SS], fill=fill)


def stroke_line(d, pts, w):
    """Polyline with round caps and joins."""
    wpx = w * S * SS
    for a, b in zip(pts, pts[1:]):
        d.line([px(a[0]), px(a[1]), px(b[0]), px(b[1])], fill=255, width=int(round(wpx)))
    for x, y in pts:
        circle(d, x, y, w / 2, 255)


def sparkle_points(n=24):
    cx, cy, h = SPARKLE
    k = 0.16 * h  # how far the curves pinch toward the centre
    tips = [(cx, cy - h), (cx + h, cy), (cx, cy + h), (cx - h, cy)]
    ctrls = [(cx + k, cy - k), (cx + k, cy + k), (cx - k, cy + k), (cx - k, cy - k)]
    pts = []
    for i in range(4):
        p0, c, p1 = tips[i], ctrls[i], tips[(i + 1) % 4]
        for j in range(n):
            t = j / n
            pts.append(((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * c[0] + t * t * p1[0],
                        (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * c[1] + t * t * p1[1]))
    pts.append(pts[0])
    return pts, tips, ctrls


def clip_hit(x, y):
    """True when (x, y) falls inside the cloud plus its clearance."""
    g = MAIN_W / 2 + GAP
    for cx, cy, r in CLOUD:
        if math.hypot(x - cx, y - cy) < r + g:
            return True
    return CLOUD[0][0] - g < x < CLOUD[-1][0] + g and max(CLOUD[0][1], CLOUD[-1][1]) < y < CLOUD_BOTTOM + g


def sun_arc():
    """Start/end angles of the part of the sun ring not hidden behind the cloud."""
    sx, sy, sr = SUN
    steps = 720
    vis = [not clip_hit(sx + sr * math.cos(2 * math.pi * i / steps), sy + sr * math.sin(2 * math.pi * i / steps))
           for i in range(steps)]
    start = next(i for i in range(steps) if vis[i] and not vis[i - 1])
    length = 0
    while vis[(start + length) % steps]:
        length += 1
    return 2 * math.pi * start / steps, 2 * math.pi * (start + length - 1) / steps


def cloud_corners():
    """Upper meeting points of left/top and top/right bumps."""
    (x1, y1, r1), (x2, y2, r2), (x3, y3, r3) = CLOUD
    p12 = min(circle_hits(x1, y1, r1, x2, y2, r2), key=lambda p: p[1])
    p23 = min(circle_hits(x2, y2, r2, x3, y3, r3), key=lambda p: p[1])
    return p12, p23


def cloud_outline(n=96):
    """Closed outline: flat bottom, then each bump counter-clockwise (same path as the SVG)."""
    p12, p23 = cloud_corners()
    (x1, _, _), _, (x3, _, _) = CLOUD
    pts = [(x1, CLOUD_BOTTOM), (x3, CLOUD_BOTTOM)]
    for (cx, cy, r), a, b in zip(reversed(CLOUD), [(x3, CLOUD_BOTTOM), p23, p12], [p23, p12, (x1, CLOUD_BOTTOM)]):
        a0, a1 = math.atan2(a[1] - cy, a[0] - cx), math.atan2(b[1] - cy, b[0] - cx)
        while a1 >= a0:
            a1 -= 2 * math.pi
        pts += [(cx + r * math.cos(a0 + (a1 - a0) * i / n), cy + r * math.sin(a0 + (a1 - a0) * i / n))
                for i in range(1, n + 1)]
    return pts


def render_png():
    # main glyph: cloud outline
    main = new_mask()
    stroke_line(ImageDraw.Draw(main), cloud_outline(), MAIN_W)

    # accents: sun ring, rays, sparkle
    acc = new_mask()
    d = ImageDraw.Draw(acc)
    sx, sy, sr = SUN
    a0, a1 = sun_arc()
    stroke_line(d, [(sx + sr * math.cos(a0 + (a1 - a0) * i / 64), sy + sr * math.sin(a0 + (a1 - a0) * i / 64))
                    for i in range(65)], ACC_W)
    for a in RAY_ANGLES:
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        stroke_line(d, [(sx + c * RAY_IN, sy + s * RAY_IN), (sx + c * RAY_OUT, sy + s * RAY_OUT)], ACC_W)
    stroke_line(d, sparkle_points()[0], ACC_W)

    tile = new_mask()
    ImageDraw.Draw(tile).rounded_rectangle([2 * SS, 2 * SS, (SIZE - 2) * SS - 1, (SIZE - 2) * SS - 1], radius=96 * SS, fill=255)
    inner = new_mask()
    ImageDraw.Draw(inner).rounded_rectangle([5 * SS, 5 * SS, (SIZE - 5) * SS - 1, (SIZE - 5) * SS - 1], radius=93 * SS, fill=255)

    def down(m):
        return np.asarray(m.resize((SIZE, SIZE), Image.BOX), float)[..., None] / 255

    main, acc, tile, inner = down(main), down(acc), down(tile), down(inner)

    yy, xx = np.mgrid[0:SIZE, 0:SIZE].astype(float)
    t = np.clip((yy - 10) / 620, 0, 1)[..., None]
    rgb = BG_TOP * (1 - t) + BG_BOT * t
    rgb = rgb * inner + np.array(BORDER, float) * (1 - inner)
    g = np.clip(((xx - yy) + 218) / 436, -0.3, 1.3)[..., None]
    grad = DARK * (1 - g) + LIGHT * g
    rgb = rgb * (1 - main) + grad * main
    rgb = rgb * (1 - acc) + np.array(LAVENDER, float) * acc
    out = np.dstack([np.clip(rgb, 0, 255), tile[..., 0] * 255]).astype(np.uint8)
    Image.fromarray(out, "RGBA").save(os.path.join(OUT, "icon.png"), optimize=True)


def f(v):
    return f"{v:.2f}".rstrip("0").rstrip(".")


def circle_hits(cx, cy, r, ox, oy, orad):
    """Intersection points of two circles."""
    dist = math.hypot(ox - cx, oy - cy)
    a = (r * r - orad * orad + dist * dist) / (2 * dist)
    h = math.sqrt(max(r * r - a * a, 0))
    mx, my = cx + a * (ox - cx) / dist, cy + a * (oy - cy) / dist
    return [(mx + h * (oy - cy) / dist, my - h * (ox - cx) / dist),
            (mx - h * (oy - cy) / dist, my + h * (ox - cx) / dist)]


def render_svg():
    (x1, y1, r1), (x2, y2, r2), (x3, y3, r3) = CLOUD
    p12, p23 = cloud_corners()
    cloud = (f"M{f(x1)} {f(CLOUD_BOTTOM)} L{f(x3)} {f(CLOUD_BOTTOM)} "
             f"A{f(r3)} {f(r3)} 0 0 0 {f(p23[0])} {f(p23[1])} "
             f"A{f(r2)} {f(r2)} 0 0 0 {f(p12[0])} {f(p12[1])} "
             f"A{f(r1)} {f(r1)} 0 0 0 {f(x1)} {f(CLOUD_BOTTOM)} Z")

    sx, sy, sr = SUN
    a0, a1 = sun_arc()
    large = 1 if (a1 - a0) > math.pi else 0
    sun = (f"M{f(sx + sr * math.cos(a0))} {f(sy + sr * math.sin(a0))} "
           f"A{f(sr)} {f(sr)} 0 {large} 1 {f(sx + sr * math.cos(a1))} {f(sy + sr * math.sin(a1))}")

    rays = []
    for a in RAY_ANGLES:
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        rays.append(f"M{f(sx + c * RAY_IN)} {f(sy + s * RAY_IN)} L{f(sx + c * RAY_OUT)} {f(sy + s * RAY_OUT)}")

    _, tips, ctrls = sparkle_points()
    spark = f"M{f(tips[0][0])} {f(tips[0][1])} " + " ".join(
        f"Q{f(ctrls[i][0])} {f(ctrls[i][1])} {f(tips[(i + 1) % 4][0])} {f(tips[(i + 1) % 4][1])}" for i in range(4)) + " Z"

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#FFFFFF" stroke-linecap="round" stroke-linejoin="round">
  <!-- Cloud (generated by art/make_icon.py) -->
  <path d="{cloud}" stroke-width="{f(MAIN_W)}"/>
  <!-- Sun peeking out behind the cloud -->
  <path d="{sun}" stroke-width="{f(ACC_W)}"/>
  <path d="{' '.join(rays)}" stroke-width="{f(ACC_W)}"/>
  <!-- Sparkle -->
  <path d="{spark}" stroke-width="{f(ACC_W)}"/>
</svg>
"""
    with open(os.path.join(OUT, "oneconfig_icon.svg"), "w", newline="\n") as fh:
        fh.write(svg)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for a in RAY_ANGLES:  # make sure no ray runs into the cloud
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        for r in (RAY_IN, RAY_OUT):
            assert not clip_hit(SUN[0] + c * r, SUN[1] + s * r), f"ray {a} hits the cloud"
    render_png()
    render_svg()
    print("wrote", os.path.join(OUT, "icon.png"), "and oneconfig_icon.svg")
