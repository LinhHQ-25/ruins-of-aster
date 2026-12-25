"""T_MaiPaint_A (RGBA, sRGB, 1024^2, 2 x 2 cells): Mai's fluorescent paint marks, seen only under the violet lens
(Aster/Ink with _UseAlpha 0). Cell order matches Expedition.BuildPaintDecals: 0 top-left (west garden: five stones and the
high one), 1 top-right (the circle round the loose slab at the reservoir), 2 bottom-left (second forest junction: moon and
arrow), 3 bottom-right (the last drawing: three people at the forest edge at sunrise).
Strokes are hand-jittered polylines at 2x, with drips and spatter, then softened.
"""
from __future__ import annotations

import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import texlib as T  # noqa: E402

S = 2048          # drawn at 2x, saved at 1024
C = S // 2        # one cell
rng = np.random.default_rng(4417)
GREEN = (190, 255, 90)
CYAN = (110, 255, 240)
PINK = (255, 120, 220)
AMBER = (255, 210, 90)


def jitter(pts, amt):
    return [(x + rng.normal(0, amt), y + rng.normal(0, amt)) for x, y in pts]


def stroke(d, pts, col, w, drips=True):
    pts = jitter(pts, w * 0.08)
    for i in range(len(pts) - 1):
        a, b = pts[i], pts[i + 1]
        ww = max(2, int(w * (0.75 + 0.5 * rng.random())))
        d.line([a, b], fill=col + (255,), width=ww)
        d.ellipse([b[0] - ww / 2, b[1] - ww / 2, b[0] + ww / 2, b[1] + ww / 2], fill=col + (255,))
    if drips:
        for _ in range(max(1, len(pts) // 6)):
            x, y = pts[rng.integers(0, len(pts))]
            L = rng.uniform(w * 1.5, w * 5)
            d.line([(x, y), (x + rng.normal(0, 1.5), y + L)], fill=col + (230,), width=max(2, int(w * 0.35)))
            d.ellipse([x - w * 0.3, y + L - w * 0.3, x + w * 0.3, y + L + w * 0.3], fill=col + (230,))


def spatter(d, cx, cy, r, col, n=40):
    for _ in range(n):
        a = rng.uniform(0, 2 * math.pi)
        rr = abs(rng.normal(0, r))
        s = rng.uniform(2, 7)
        x, y = cx + math.cos(a) * rr, cy + math.sin(a) * rr
        d.ellipse([x - s, y - s, x + s, y + s], fill=col + (int(rng.uniform(140, 255)),))


def circle_pts(cx, cy, r, a0=0.0, a1=2 * math.pi, n=48, wobble=0.04):
    return [(cx + math.cos(a0 + (a1 - a0) * i / n) * r * (1 + rng.normal(0, wobble)),
             cy + math.sin(a0 + (a1 - a0) * i / n) * r * (1 + rng.normal(0, wobble))) for i in range(n + 1)]


def scribble(d, x, y, w, col, lines=2):
    # hand lettering stand-in: loops and ticks along a baseline
    for l in range(lines):
        yy = y + l * 70
        pts = []
        xx = x
        while xx < x + w:
            pts.append((xx, yy + rng.uniform(-14, 14)))
            xx += rng.uniform(14, 30)
            if rng.random() < 0.12:
                stroke(d, pts, col, 10, drips=False)
                pts = []
                xx += 26
        if len(pts) > 1:
            stroke(d, pts, col, 10, drips=False)


def cell0(d, ox, oy):
    # five stones (one high) with rays, an arrow toward the high one, a line of writing
    stones = [(260, 700), (420, 760), (600, 720), (760, 770), (560, 300)]
    for i, (x, y) in enumerate(stones):
        stroke(d, circle_pts(ox + x, oy + y, 46 if i < 4 else 56, n=24), GREEN, 16, drips=i == 4)
        for k in range(8):
            a = k * math.pi / 4 + rng.normal(0, 0.1)
            stroke(d, [(ox + x + math.cos(a) * 70, oy + y + math.sin(a) * 70), (ox + x + math.cos(a) * 100, oy + y + math.sin(a) * 100)], GREEN, 9, drips=False)
    stroke(d, [(ox + 330, oy + 600), (ox + 420, oy + 470), (ox + 500, oy + 370)], CYAN, 18)
    stroke(d, [(ox + 470, oy + 360), (ox + 505, oy + 362), (ox + 498, oy + 398)], CYAN, 16, drips=False)
    scribble(d, ox + 160, oy + 880, 680, CYAN, lines=1)
    spatter(d, ox + 560, oy + 300, 60, GREEN, 30)


def cell1(d, ox, oy):
    # the loose slab: a bold double circle, a cross and an arrow pointing down at it
    stroke(d, circle_pts(ox + 512, oy + 560, 300, n=60, wobble=0.03), PINK, 34)
    stroke(d, circle_pts(ox + 512, oy + 560, 250, -0.4, 4.6, n=50, wobble=0.04), PINK, 18)
    stroke(d, [(ox + 420, oy + 470), (ox + 604, oy + 650)], AMBER, 26)
    stroke(d, [(ox + 604, oy + 470), (ox + 420, oy + 650)], AMBER, 26)
    stroke(d, [(ox + 512, oy + 70), (ox + 512, oy + 230)], PINK, 26)
    stroke(d, [(ox + 450, oy + 170), (ox + 512, oy + 240), (ox + 574, oy + 170)], PINK, 24, drips=False)
    spatter(d, ox + 512, oy + 560, 340, PINK, 50)


def cell2(d, ox, oy):
    # crescent moon over a curving arrow and a small cross with B for north
    outer = circle_pts(ox + 300, oy + 300, 150, 0.9, 5.4, n=36)
    inner = circle_pts(ox + 360, oy + 290, 120, 5.0, 1.3, n=30)
    stroke(d, outer, AMBER, 22)
    stroke(d, inner, AMBER, 14, drips=False)
    arc = circle_pts(ox + 560, oy + 760, 300, 3.5, 5.3, n=30, wobble=0.02)
    stroke(d, arc, GREEN, 28)
    tip = arc[-1]
    stroke(d, [(tip[0] - 60, tip[1] - 10), tip, (tip[0] - 10, tip[1] + 60)], GREEN, 24, drips=False)
    cx, cy = ox + 790, oy + 250
    stroke(d, [(cx, cy - 110), (cx, cy + 110)], CYAN, 14, drips=False)
    stroke(d, [(cx - 110, cy), (cx + 110, cy)], CYAN, 14, drips=False)
    stroke(d, [(cx - 30, cy - 200), (cx - 30, cy - 130), (cx + 15, cy - 140), (cx + 20, cy - 165), (cx - 30, cy - 165),
               (cx + 22, cy - 185), (cx + 10, cy - 200), (cx - 30, cy - 200)], CYAN, 10, drips=False)


def cell3(d, ox, oy):
    # three figures at the forest edge, the sun half up behind them
    ground = oy + 760
    stroke(d, [(ox + 60, ground), (ox + 960, ground + 10)], GREEN, 16)
    stroke(d, circle_pts(ox + 512, ground, 180, math.pi, 2 * math.pi, n=30), AMBER, 22, drips=False)
    for k in range(9):
        a = math.pi + k * math.pi / 8
        stroke(d, [(ox + 512 + math.cos(a) * 220, ground + math.sin(a) * 220), (ox + 512 + math.cos(a) * 300, ground + math.sin(a) * 300)], AMBER, 10, drips=False)
    for i, x in enumerate((360, 500, 640)):
        h = 250 - abs(i - 1) * 20
        top = ground - h
        stroke(d, circle_pts(ox + x, top, 30, n=14), PINK, 12, drips=False)
        stroke(d, [(ox + x, top + 30), (ox + x, ground - 90)], PINK, 14, drips=False)
        stroke(d, [(ox + x, ground - 90), (ox + x - 35, ground)], PINK, 12, drips=False)
        stroke(d, [(ox + x, ground - 90), (ox + x + 35, ground)], PINK, 12, drips=False)
        stroke(d, [(ox + x - 55, top + 60), (ox + x, top + 80), (ox + x + 55, top + 60 - (40 if i == 1 else 0))], PINK, 11, drips=False)
    for x in (110, 200, 860, 930):
        stroke(d, [(ox + x, ground), (ox + x, ground - 380)], GREEN, 14, drips=False)
        for k in range(5):
            y = ground - 140 - k * 50
            stroke(d, [(ox + x, y), (ox + x - 60 + k * 8, y + 40)], GREEN, 9, drips=False)
            stroke(d, [(ox + x, y), (ox + x + 60 - k * 8, y + 40)], GREEN, 9, drips=False)


def main():
    img = Image.new('RGBA', (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cell0(d, 0, 0)
    cell1(d, C, 0)
    cell2(d, 0, C)
    cell3(d, C, C)
    img = img.filter(ImageFilter.GaussianBlur(1.6)).resize((S // 2, S // 2), Image.LANCZOS)
    a = np.asarray(img).astype(np.float32) / 255.0
    # paint is thin in places: modulate alpha with a dry-brush noise, keep colour where alpha survives
    u, v = T.grid(S // 2)
    dry = np.clip(0.75 + 0.45 * T.fbm(u, v, 48, octaves=3, seed=4418), 0, 1)
    a[..., 3] *= dry
    rgb = T.dilate_rgb(a[..., :3], a[..., 3], 0.05)
    out = np.dstack([rgb, a[..., 3]])
    print(T.save('T_MaiPaint_A.png', out))


if __name__ == '__main__':
    main()
