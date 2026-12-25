"""Aster script atlas: T_Glyphs_A (white + alpha mask) / T_Glyphs_N (carved-groove normals), 2048 = 8x8 cells of 256.

Cells (row-major from TOP-LEFT), matching Aster.Core.Lexicon:
  0..23   the 24 ideogram SHAPES (shape i carries word i in a normal game; New Game+ shuffles meanings inside each group).
          Every group shares a radical so a reader can tell the group at a glance:
            0-3   elements    base bar underneath          4-7   actions     staff on the left
            8-11  links       bar on top                   12-15 sky         dome arc on top
            16-19 directions  corner frame (bottom-left)   20-23 people      small figure on the left
  24..31  octal digits 0..7 (ring, dots, bar + dots)
  32..63  pictograms 0..31 (Lexicon.P*; 56..63 are the eight constellations)
Also writes constellations.json: the star patterns of the eight Aster constellations and where they stand in the night sky
(constellation k at azimuth k*45 deg clockwise from north, altitude = armillary notch * 11.25 deg), used by the night sky,
the AR sky and the desk.
"""
from __future__ import annotations

import json
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import symbols as S  # noqa: E402
import texlib as T  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tex')
CELL = 256
GRID = 8
SIZE = CELL * GRID
SC = 112.0                   # pixels per unit: glyphs span about +-0.8 -> ~180 px of the 256 cell
W = 0.13                     # main stroke width of the script (chisel-cut strokes read at small sizes)
ALT_NOTCH = [3, 5, 2, 6, 4, 1, 5, 3]            # Puzzle.ConstellationAltitude
CONST_NAMES = ['Chim', 'Cá', 'Cung', 'Rắn', 'Thuyền', 'Hoa', 'Nai', 'Lửa']


def A(*p):
    return np.array(p, float)


def st(*pts, w=W):
    return ('stroke', A(*pts), w)


def arc(cx, cy, r, a0, a1, w=W, n=48):
    t = np.radians(np.linspace(a0, a1, n))
    return ('stroke', np.stack([cx + r * np.cos(t), cy + r * np.sin(t)], -1), w)


def chev(cx, cy, d, size=0.2, w=W):
    """Chevron (arrow head) pointing along unit vector d."""
    d = np.asarray(d, float)
    n = np.array([-d[1], d[0]])
    tip = np.array([cx, cy])
    return ('stroke', np.array([tip - d * size + n * size, tip, tip - d * size - n * size]), w)


def wave(y, x0=-0.5, x1=0.55, amp=0.09, w=W, periods=1.5):
    x = np.linspace(x0, x1, 60)
    return ('stroke', np.stack([x, y + amp * np.sin(2 * np.pi * periods * (x - x0) / (x1 - x0))], -1), w)


def star4(cx, cy, r, inner=0.32):
    pts = []
    for k in range(8):
        a = math.pi / 2 + k * math.pi / 4
        rr = r if k % 2 == 0 else r * inner
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    return ('fill', np.array(pts))


def spiral_pts():
    tt = np.linspace(0, 1, 160)
    r = 0.06 + 0.44 * tt
    return np.stack([0.12 + r * np.cos(3.3 * np.pi * tt), r * np.sin(3.3 * np.pi * tt)], -1)


def leaf_glyph():
    # pointed leaf (two arcs meeting at tip and base), tilted, with a stem and a midrib that stays inside the outline
    t = np.linspace(0, np.pi, 30)
    half = 0.2 * np.sin(t) ** 0.8
    y = np.linspace(-0.42, 0.42, 30)
    outline = np.concatenate([np.stack([-half, y], -1), np.stack([half[::-1], y[::-1]], -1)], 0)
    rot = np.radians(-38)
    off = np.array([0.02, 0.08])
    return [('loop', S._rot(outline, rot) + off, W * 0.9), ('stroke', S._rot(A((0, -0.42), (0, -0.62)), rot) + off, W * 0.9),
            ('stroke', S._rot(A((0, -0.3), (0, 0.24)), rot) + off, W * 0.55)]


def figure(cx, cy, s=1.0, w=W):
    """Little standing person: head + body + arms + legs."""
    return [('disc', cx, cy + 0.42 * s, 0.11 * s), st((cx, cy + 0.28 * s), (cx, cy - 0.18 * s), w=w),
            st((cx - 0.2 * s, cy + 0.12 * s), (cx, cy + 0.2 * s), (cx + 0.2 * s, cy + 0.12 * s), w=w * 0.85),
            st((cx - 0.17 * s, cy - 0.6 * s), (cx, cy - 0.18 * s), (cx + 0.17 * s, cy - 0.6 * s), w=w * 0.9)]


# ------------------------------------------------------------------------------- the 24 ideograms
RAD = {
    0: [st((-0.62, -0.72), (0.62, -0.72))],
    1: [st((-0.66, -0.72), (-0.66, 0.72)), st((-0.66, 0.72), (-0.5, 0.82), w=W * 0.8)],
    2: [st((-0.62, 0.72), (0.62, 0.72)), st((0.0, 0.72), (0.0, 0.84), w=W * 0.8)],
    3: [arc(0, 0.02, 0.72, 25, 155)],
    4: [st((-0.66, 0.66), (-0.66, -0.66), (0.66, -0.66))],
    5: figure(-0.5, 0.05, 0.95),
}


def ideogram(g):
    grp = g // 4
    k = g % 4
    ops = list(RAD[grp])
    if grp == 0:
        ops += [[arc(0, 0.12, 0.25, 0, 360), st((0, 0.44), (0, 0.66)), st((-0.27, 0.36), (-0.42, 0.52)), st((0.27, 0.36), (0.42, 0.52))],
                [wave(0.28), wave(-0.12), st((-0.2, -0.45), (0.2, -0.45), w=W * 0.8)],
                leaf_glyph(),
                [('loop', A((-0.48, -0.55), (0.48, -0.55), (0.4, -0.05), (-0.4, -0.05)), W), ('loop', A((-0.22, -0.05), (0.26, -0.05), (0.18, 0.42), (-0.16, 0.42)), W)]][k]
    elif grp == 1:
        ops += [[st((0.05, 0.5), (-0.25, 0.0), (0.05, -0.5)), st((0.28, 0.5), (0.58, 0.0), (0.28, -0.5))],
                [st((-0.28, 0.5), (0.02, 0.0), (-0.28, -0.5)), st((0.6, 0.5), (0.3, 0.0), (0.6, -0.5))],
                [('stroke', spiral_pts(), W)],
                [st((-0.3, 0.62), (0.52, 0.3), (-0.12, 0.0), (0.55, -0.3), (0.08, -0.62))]][k]
    elif grp == 2:
        ops += [[st((-0.5, 0.0), (0.45, 0.0)), chev(0.5, 0.0, (1, 0), 0.24), ('disc', -0.45, -0.38, 0.1)],
                [st((0.5, 0.0), (-0.45, 0.0)), chev(-0.5, 0.0, (-1, 0), 0.24), ('disc', 0.45, -0.38, 0.1)],
                [st((-0.52, 0.42), (0.0, -0.3)), st((0.52, 0.42), (0.0, -0.3)), ('disc', 0.0, -0.52, 0.12)],
                [arc(0, -0.08, 0.36, 0, 360), st((-0.48, -0.56), (0.48, 0.4))]][k]
    elif grp == 3:
        moon = ('fill', np.concatenate([S._circle_pts(0, -0.12, 0.38, 60, math.radians(60), math.radians(300)),
                                        S._circle_pts(0.2, -0.12, 0.3, 60, math.radians(250), math.radians(110))], 0))
        ops += [[moon],
                [star4(0, -0.12, 0.46)],
                [arc(0, -0.12, 0.34, 0, 360), ('disc', 0, -0.12, 0.1)],
                [arc(0, -0.12, 0.36, 0, 360), ('fill', np.concatenate([S._circle_pts(0, -0.12, 0.36, 40, math.radians(90), math.radians(270)), A((0, -0.48), (0, 0.24))], 0))]][k]
    elif grp == 4:
        ops += [[st((0.1, -0.42), (0.1, 0.55)), st((-0.22, 0.55), (0.42, 0.55))],
                [st((0.1, 0.55), (0.1, -0.38)), st((-0.22, -0.38), (0.42, -0.38))],
                [st((-0.38, 0.1), (0.5, 0.1)), st((0.5, -0.22), (0.5, 0.42))],
                [st((0.55, 0.1), (-0.32, 0.1)), st((-0.32, -0.22), (-0.32, 0.42))]][k]
    else:
        ops += [[st((0.25, -0.65), (0.25, 0.42)), arc(0.25, 0.56, 0.13, 0, 360, w=W * 0.85), st((0.25, -0.1), (0.48, -0.1), w=W * 0.8)],
                [chev(0.05, 0.42, (0, 1), 0.2), chev(0.42, 0.42, (0, 1), 0.2), chev(0.24, 0.0, (0, 1), 0.22), st((0.24, -0.22), (0.24, -0.62))],
                [('disc', 0.38, 0.32, 0.09), st((0.38, 0.2), (0.38, -0.62), w=W * 0.9), ('disc', -0.15, -0.25, 0.05), ('disc', 0.0, -0.25, 0.05), ('disc', 0.15, -0.25, 0.05)],
                [st((-0.05, 0.17), (0.6, 0.17)), st((-0.05, -0.17), (0.6, -0.17)), ('disc', 0.28, 0.48, 0.08)]][k]
    return ops


def digit(n):
    """Octal digit: 0 a ring, 1-3 dots, 4 a bar, 5-7 a bar with 1-3 dots over it."""
    ops = []
    if n == 0:
        return [arc(0, 0, 0.3, 0, 360, w=W * 1.1)]
    dots = n if n < 4 else n - 4
    if n >= 4:
        ops.append(st((-0.5, -0.2), (0.5, -0.2), w=W * 1.3))
    yd = 0.0 if n < 4 else 0.22
    for i in range(dots):
        ops.append(('disc', (i - (dots - 1) / 2) * 0.34, yd, 0.13))
    return ops


# ------------------------------------------------------------------------------- pictograms (filled, picture-like)
def wheel(c=(0, 0), r=0.55, paddles=8, w=0.09):
    ops = [arc(c[0], c[1], r, 0, 360, w=w), ('disc', c[0], c[1], 0.1)]
    for k in range(paddles):
        a = 2 * math.pi * k / paddles
        d = np.array([math.cos(a), math.sin(a)])
        ops.append(('stroke', np.array([np.array(c) + d * 0.1, np.array(c) + d * (r + 0.18)]), w))
    return ops


def gear(c=(0, 0), r=0.5, teeth=10):
    pts = []
    for k in range(teeth * 4):
        a = 2 * math.pi * k / (teeth * 4)
        rr = r + (0.14 if (k % 4) in (1, 2) else 0.0)
        pts.append((c[0] + rr * math.cos(a), c[1] + rr * math.sin(a)))
    return [('fill', np.array(pts)), ('cut', S._circle_pts(c[0], c[1], 0.2))]


CONST = {   # star patterns (normalised, y up) and the lines between them; magnitude 0 = brightest
    0: dict(stars=[(-0.72, 0.32, 1), (-0.36, 0.06, 1), (0.0, 0.16, 0), (0.36, 0.06, 1), (0.72, 0.32, 1), (0.0, -0.46, 1), (0.02, 0.48, 2)],
            lines=[(0, 1), (1, 2), (2, 3), (3, 4), (2, 5), (2, 6)]),                                  # Chim: wings, body, head
    1: dict(stars=[(-0.62, 0.0, 1), (-0.22, 0.26, 1), (0.28, 0.18, 0), (0.52, 0.0, 1), (0.28, -0.18, 2), (-0.22, -0.26, 1), (0.78, 0.26, 2), (0.78, -0.26, 2)],
            lines=[(0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (5, 0), (3, 6), (3, 7)]),                  # Cá: oval body and tail
    2: dict(stars=[(-0.3, 0.72, 1), (0.12, 0.48, 1), (0.28, 0.0, 0), (0.12, -0.48, 1), (-0.3, -0.72, 1), (-0.62, 0.0, 2)],
            lines=[(0, 1), (1, 2), (2, 3), (3, 4), (0, 4), (5, 2)]),                                  # Cung: bow, string, arrow
    3: dict(stars=[(-0.74, -0.3, 1), (-0.42, 0.06, 1), (-0.1, -0.18, 2), (0.18, 0.18, 0), (0.46, -0.06, 1), (0.72, 0.28, 1)],
            lines=[(0, 1), (1, 2), (2, 3), (3, 4), (4, 5)]),                                          # Rắn: sinuous line
    4: dict(stars=[(-0.66, -0.16, 1), (-0.32, -0.42, 1), (0.32, -0.42, 1), (0.66, -0.16, 1), (0.0, 0.62, 0), (0.0, -0.42, 2), (0.36, 0.12, 2)],
            lines=[(0, 1), (1, 5), (5, 2), (2, 3), (5, 4), (4, 6), (6, 5)]),                          # Thuyền: hull, mast, sail
    5: dict(stars=[(0.0, 0.0, 0)] + [(0.5 * math.cos(math.pi / 2 + k * 2 * math.pi / 5), 0.5 * math.sin(math.pi / 2 + k * 2 * math.pi / 5), 1) for k in range(5)],
            lines=[(0, 1), (0, 2), (0, 3), (0, 4), (0, 5), (1, 2), (2, 3), (3, 4), (4, 5), (5, 1)]),  # Hoa: centre and five petals
    6: dict(stars=[(-0.5, -0.1, 1), (0.3, -0.1, 1), (-0.45, -0.62, 2), (0.3, -0.62, 2), (0.52, 0.22, 0), (0.42, 0.62, 1), (0.74, 0.58, 2)],
            lines=[(0, 1), (0, 2), (1, 3), (1, 4), (4, 5), (4, 6)]),                                  # Nai: body, legs, head, antlers
    7: dict(stars=[(-0.36, -0.64, 1), (0.36, -0.64, 1), (0.56, -0.1, 1), (0.26, 0.2, 2), (0.36, 0.5, 2), (0.0, 0.84, 0), (-0.2, 0.3, 2),
                   (-0.52, 0.04, 1), (0.02, -0.22, 2)],
            lines=[(0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (5, 6), (6, 7), (7, 0), (8, 3), (8, 6)]),  # Lửa: flame with an inner tongue
}


def constellation_ops(k):
    c = CONST[k]
    ops = []
    for a, b in c['lines']:
        ops.append(st(c['stars'][a][:2], c['stars'][b][:2], w=0.035))
    for (x, y, m) in c['stars']:
        ops.append(star4(x, y, (0.16, 0.12, 0.09)[m], 0.38))
    return ops


def pict(p):
    if p >= 24:
        return constellation_ops(p - 24)
    fig = figure
    table = {
        0: S.transform(S.sun('solid'), s=0.85),
        1: S.transform(S.water('line'), s=0.9),
        2: S.transform(S.leaf('solid'), s=0.85),
        3: S.transform(S.mountain('solid'), s=0.9),
        4: fig(-0.15, 0.05, 1.0) + [st((0.25, -0.05), (0.7, -0.05), w=0.08), chev(0.74, -0.05, (1, 0), 0.16, w=0.08)],
        5: fig(0.15, 0.05, 1.0) + [st((-0.25, -0.05), (-0.7, -0.05), w=0.08), chev(-0.74, -0.05, (-1, 0), 0.16, w=0.08)],
        6: [('loop', np.array([(0.5 * math.cos(math.pi / 6 + k * math.pi / 3), 0.5 * math.sin(math.pi / 6 + k * math.pi / 3)) for k in range(6)]), 0.09),
            ('fill', np.array([(0.26 * math.cos(math.pi / 6 + k * math.pi / 3), 0.26 * math.sin(math.pi / 6 + k * math.pi / 3)) for k in range(6)])),
            st((0.0, -0.5), (0.0, -0.78), w=0.08)],
        7: wheel(),
        8: [st((-0.7, 0.2), (-0.6, -0.5), (0.6, -0.5), (0.7, 0.2), w=0.1), wave(0.0, -0.5, 0.5, 0.06, 0.07, 2), wave(-0.25, -0.45, 0.45, 0.05, 0.07, 2)],
        9: gear(),
        10: [st((-0.55, -0.7), (-0.55, 0.65), w=0.1), st((0.55, -0.7), (0.55, 0.65), w=0.1), ('fill', A((-0.45, -0.2), (0.45, -0.2), (0.45, 0.4), (-0.45, 0.4))),
             wave(-0.48, -0.45, 0.45, 0.05, 0.06, 2)],
        11: [('fill', np.concatenate([S._circle_pts(0, 0.32, 0.3, 40, math.radians(60), math.radians(300)), S._circle_pts(0.16, 0.32, 0.24, 40, math.radians(250), math.radians(110))], 0)),
             wave(-0.32, -0.7, 0.7, 0.07, 0.08, 2.5), wave(-0.6, -0.55, 0.55, 0.05, 0.06, 2.0)],
        12: [star4(-0.42, -0.2, 0.26), star4(0.1, 0.38, 0.32), star4(0.48, -0.3, 0.2)],
        13: fig(-0.15, 0.05, 1.15) + [st((0.32, -0.75), (0.32, 0.72), w=0.08), arc(0.32, 0.78, 0.1, 0, 360, w=0.06)],
        14: [('fill', A((-0.08, -0.75), (0.08, -0.75), (0.08, -0.1), (-0.08, -0.1))), ('disc', 0.0, 0.25, 0.42), ('disc', -0.3, 0.05, 0.25), ('disc', 0.3, 0.05, 0.25)],
        15: S.transform(S.arrow(0.1), s=1.1),
        16: [st((0, -0.7), (0, 0.4), w=0.07), st((-0.7, 0), (0.7, 0), w=0.07), ('fill', A((0, 0.78), (0.14, 0.38), (-0.14, 0.38))), arc(0, 0, 0.5, 0, 360, w=0.05)],
        17: fig(-0.35, 0.0, 0.95) + [st((0.25, -0.7), (0.25, 0.6), (0.75, 0.6), (0.75, -0.7), w=0.08)],
        18: [st((-0.45, -0.7), (-0.45, 0.65), (0.45, 0.65), (0.45, -0.7), w=0.08), ('fill', A((-0.45, -0.7), (0.05, -0.55), (0.05, 0.5), (-0.45, 0.65)))],
        19: [st((-0.75, -0.1), (-0.3, 0.05), (-0.05, 0.25), w=0.11), st((0.75, -0.1), (0.3, 0.05), (0.05, 0.25), w=0.11), ('disc', 0.0, 0.32, 0.09),
             st((-0.75, -0.3), (-0.35, -0.2), w=0.08), st((0.75, -0.3), (0.35, -0.2), w=0.08)],
        20: wheel(r=0.42, paddles=4) + [arc(0, 0, 0.68, 30, 150, w=0.07), chev(-0.59, 0.34, (-0.5, -0.87), 0.14, w=0.07)],
        21: wheel(r=0.42, paddles=4) + [st((-0.75, -0.75), (0.75, 0.75), w=0.1)],
        22: [arc(0, 0.22, 0.42, 0, 360, w=0.1), ('fill', S._circle_pts(0.06, 0.28, 0.26, 30, math.radians(100), math.radians(190))), st((0, -0.2), (0, -0.62), w=0.1),
             st((-0.32, -0.66), (0.32, -0.66), w=0.1)],
        23: [st((-0.7, -0.1), (-0.5, -0.6), (0.5, -0.6), (0.7, -0.1), w=0.09)] +
            [('fill', np.array([((0.48 if k % 2 == 0 else 0.2) * math.cos(math.pi / 2 + k * math.pi / 8), 0.12 + (0.48 if k % 2 == 0 else 0.2) * math.sin(math.pi / 2 + k * math.pi / 8)) for k in range(16)]))],
    }
    return table[p]


def cell_ops(i):
    if i < 24:
        return ideogram(i)
    if i < 32:
        return digit(i - 24)
    return pict(i - 32)


def cell_rect(i):
    col, row = i % GRID, i // GRID
    u0, u1 = col / GRID, (col + 1) / GRID
    v1 = 1.0 - row / GRID
    return [round(u0, 6), round(v1 - 1.0 / GRID, 6), round(u1, 6), round(v1, 6)]


def sky_stars():
    """Constellation stars in the sky: (azimuth deg clockwise from north, altitude deg, magnitude)."""
    out = []
    span = 13.0                                   # degrees covered by a pattern unit (-1..1 -> 26 deg)
    for k in range(8):
        az0, alt0 = 45.0 * k, ALT_NOTCH[k] * 11.25
        stars = []
        for (x, y, m) in CONST[k]['stars']:
            alt = alt0 + y * span
            az = az0 + x * span / max(0.25, math.cos(math.radians(alt0)))
            stars.append([round(az % 360.0, 3), round(alt, 3), m])
        out.append(dict(index=k, name=CONST_NAMES[k], azimuth=az0, altitude=alt0, notch_az=k, notch_alt=ALT_NOTCH[k], stars=stars,
                        lines=[list(l) for l in CONST[k]['lines']]))
    return out


def main():
    os.makedirs(OUT, exist_ok=True)
    mask = np.zeros((SIZE, SIZE), np.float32)
    height = np.zeros((SIZE, SIZE), np.float32)
    for i in range(64):
        ops = cell_ops(i)
        col, row = i % GRID, i // GRID
        m = S.rasterize(ops, CELL, CELL, (CELL / 2, CELL / 2), SC, ss=4)
        d = S.sdf(ops, CELL, CELL, (CELL / 2, CELL / 2), SC, ss=2)
        # chiselled groove: V-ish walls (5 px) with a slightly rounded floor
        g = T.clamp01(-d / 5.0) ** 0.85
        mask[row * CELL:(row + 1) * CELL, col * CELL:(col + 1) * CELL] = m
        height[row * CELL:(row + 1) * CELL, col * CELL:(col + 1) * CELL] = 0.5 - 0.42 * g
    rgba = np.zeros((SIZE, SIZE, 4), np.float32)
    rgba[..., :3] = 1.0
    rgba[..., 3] = mask
    _save(os.path.join(OUT, 'T_Glyphs_A.png'), rgba)
    nrm = _normal_from_height(height, strength=5.0)
    _save(os.path.join(OUT, 'T_Glyphs_N.png'), np.concatenate([nrm, np.ones((SIZE, SIZE, 1), np.float32)], -1))
    meta = dict(size=SIZE, grid=GRID, cell=CELL,
                cells={**{f'glyph{i}': cell_rect(i) for i in range(24)}, **{f'digit{n}': cell_rect(24 + n) for n in range(8)},
                       **{f'pict{p}': cell_rect(32 + p) for p in range(32)}},
                note='u0, v0, u1, v1 with v from the bottom; glyph shape i -> cell i, digit n -> cell 24 + n, pictogram p -> cell 32 + p')
    json.dump(meta, open(os.path.join(OUT, 'T_Glyphs_atlas.json'), 'w'), indent=1)
    sky = dict(convention='azimuth in degrees clockwise from layout north (Blender +Y) toward east (+X); altitude above the horizon. '
                          'Constellation k stands at azimuth k*45 and altitude notch*11.25 (armillary notches).',
               constellations=sky_stars())
    json.dump(sky, open(os.path.join(OUT, 'constellations.json'), 'w'), indent=1, ensure_ascii=False)
    _check_sheet(mask)


def _normal_from_height(h, strength=4.0):
    gy, gx = np.gradient(h)
    nx, ny = -gx * strength, gy * strength          # OpenGL: green up (image rows go down)
    nz = np.ones_like(h)
    n = np.stack([nx, ny, nz], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return n * 0.5 + 0.5


def _save(path, rgba):
    from PIL import Image
    Image.fromarray((np.clip(rgba, 0, 1) * 255 + 0.5).astype(np.uint8), 'RGBA').save(path, optimize=True)


def _check_sheet(mask):
    from PIL import Image, ImageDraw
    sz = 1024
    m = np.array(Image.fromarray((mask * 255).astype(np.uint8)).resize((sz, sz), Image.LANCZOS)).astype(np.float32) / 255
    bg = np.ones((sz, sz, 3), np.float32) * np.array([0.83, 0.74, 0.58])
    ink = np.array([0.22, 0.15, 0.1])
    img = bg * (1 - m[..., None]) + ink * m[..., None]
    im = Image.fromarray((img * 255).astype(np.uint8))
    dr = ImageDraw.Draw(im)
    c = sz // GRID
    for k in range(1, GRID):
        dr.line([(k * c, 0), (k * c, sz)], fill=(150, 130, 100))
        dr.line([(0, k * c), (sz, k * c)], fill=(150, 130, 100))
    for i in range(64):
        dr.text(((i % GRID) * c + 3, (i // GRID) * c + 2), str(i), fill=(120, 60, 40))
    os.makedirs('/home/claude/work/out', exist_ok=True)
    im.save('/home/claude/work/out/glyphs_check.png')


if __name__ == '__main__':
    main()
