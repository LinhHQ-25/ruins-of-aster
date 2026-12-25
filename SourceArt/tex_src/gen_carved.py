"""Relief-carving atlas for stone and bronze: T_Carved_A / _N / _H (+ _M), 2048 = 4x4 cells of 512.

Height convention (T_Carved_H): 0.5 = untouched surface, lower = carved groove, higher = raised relief.
Cells (row-major from TOP-LEFT):
 0 leaf, 1 water, 2 sun, 3 mountain, 4 mark_spiral, 5 mark_eye, 6 mark_dots, 7 aster,
 8 disc_front, 9 disc_back, 10 sun_lock (bronze), 11 gear_socket_marks,
 12 border_meander, 13 border_scroll, 14 border_vine, 15 sun_moon_lock (bronze: sun half | moon half, the sanctuary doors)
"""
from __future__ import annotations

import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import symbols as S  # noqa: E402
import texlib as T  # noqa: E402

CELL = 512
GRID = 4
SIZE = CELL * GRID
SC = 200.0  # pixels per symbol unit inside a cell (symbols span ~ +-0.9 -> ~360 px)

CELL_NAMES = ["leaf", "water", "sun", "mountain", "mark_spiral", "mark_eye", "mark_dots", "aster",
              "disc_front", "disc_back", "sun_lock", "gear_socket_marks",
              "border_meander", "border_scroll", "border_vine", "sun_moon_lock"]


def _sdf(ops, scale=SC):
    return S.sdf(ops, CELL, CELL, (CELL / 2, CELL / 2), scale, ss=2)


def _mask(ops, scale=SC):
    return S.rasterize(ops, CELL, CELL, (CELL / 2, CELL / 2), scale, ss=4)


def groove(d, depth, bevel):
    """Chiselled groove: straight bevelled walls (linear in inside-distance), flat bottom."""
    g = T.clamp01(-d / bevel)
    return -depth * g ** 0.9


def relief(d, height, bevel, dome=0.0, dome_r=40.0):
    g = T.clamp01(-d / bevel)
    top = T.clamp01(-d / dome_r) if dome else 0
    return height * g + dome * np.sqrt(top) if dome else height * g


def cell_symbol(name):
    """Plain symbol cells (engraved line art; aster/sun use relief)."""
    h = np.zeros((CELL, CELL), np.float32)
    if name == "sun":
        d_ring = _sdf([("ring", 0, 0, 0.34, 0.075)])
        h += groove(d_ring, 0.16, 6.0)
        rays = [op for op in S.sun("solid") if op[0] == "fill"]
        h += groove(_sdf(rays), 0.18, 5.0)
        d_core = _sdf([("disc", 0, 0, 0.29)])
        h += relief(d_core, 0.05, 6.0, dome=0.05, dome_r=55)
        return h
    if name == "aster":
        sol = S.aster("solid", ring=False)
        petals = [op for op in sol if op[0] == "fill"]
        h += relief(_sdf(petals), 0.13, 5.0, dome=0.03, dome_r=10)
        h += groove(_sdf([op for op in sol if op[0] == "cutstroke"]), 0.05, 2.5) * (h > 0.05)
        h += relief(_sdf([("disc", 0, 0, 0.14)]), 0.16, 4.0, dome=0.04, dome_r=20)
        h += groove(_sdf([("ring", 0, 0, 0.86, 0.075)]), 0.17, 6.5)
        return h
    fn = {"leaf": S.leaf, "water": S.water, "mountain": S.mountain, "mark_spiral": S.spiral,
          "mark_eye": S.eye, "mark_dots": S.dots}[name]
    ops = fn("line")
    pits = [op for op in ops if op[0] == "disc"]
    lines = [op for op in ops if op[0] != "disc"]
    if lines:
        h += groove(_sdf(lines), 0.18, 6.5)
    if pits:
        h += groove(_sdf(pits), 0.20, 6.0)
    return h


def _scroll_band(r_in, r_out, count):
    """Running-wave scroll ('running dog') around a ring: list of stroke ops."""
    ops = []
    rm = 0.5 * (r_in + r_out)
    amp = 0.5 * (r_out - r_in)
    for k in range(count):
        a0 = 2 * np.pi * k / count
        a1 = 2 * np.pi * (k + 1) / count
        # wave from a0 to a1 curling into a small spiral
        t = np.linspace(0, 1, 40)
        a = a0 + (a1 - a0) * t
        r = rm + amp * 0.85 * np.sin(np.pi * t - np.pi / 2) * (1 - 0.3 * t)
        ops.append(("stroke", np.stack([r * np.cos(a), r * np.sin(a)], -1), 0.03))
        # curl
        ac = a0 + (a1 - a0) * 0.98
        cx, cy = (rm + amp * 0.25) * np.cos(ac), (rm + amp * 0.25) * np.sin(ac)
        th = np.linspace(0, 1.6 * np.pi, 30)
        rr = amp * 0.55 * (1 - th / (2.2 * np.pi))
        base = ac + np.pi
        ops.append(("stroke", np.stack([cx + rr * np.cos(base + th), cy + rr * np.sin(base + th)], -1), 0.028))
    return ops


def cell_disc_front():
    h = np.zeros((CELL, CELL), np.float32)
    s = 1.0 / 0.98  # symbol units -> fill most of the cell (radius 0.98 unit = 246 px with SC=250)
    sc = 245.0
    # outer rim raised band
    h += relief(_sdf([("disc", 0, 0, 0.99)], sc), 0.06, 5.0)
    h += groove(_sdf([("ring", 0, 0, 0.90, 0.035)], sc), 0.14, 4.0)
    # border scroll band between rings
    h += groove(_sdf(_scroll_band(0.72, 0.87, 16), sc), 0.12, 3.5)
    h += groove(_sdf([("ring", 0, 0, 0.70, 0.03)], sc), 0.14, 3.5)
    # ring of small triangles pointing outward
    tris = []
    for k in range(16):
        a = 2 * np.pi * k / 16 + np.pi / 16
        d = np.array([np.cos(a), np.sin(a)])
        nrm = np.array([-d[1], d[0]])
        tris.append(("fill", np.array([d * 0.56 + nrm * 0.045, d * 0.66, d * 0.56 - nrm * 0.045])))
    h += groove(_sdf(tris, sc), 0.12, 4.0)
    h += groove(_sdf([("ring", 0, 0, 0.52, 0.025)], sc), 0.12, 3.0)
    # aster centre in relief
    ast = S.transform(S.aster("solid", ring=False), s=0.58)
    petals = [op for op in ast if op[0] == "fill"]
    h += relief(_sdf(petals, sc), 0.13, 4.0, dome=0.03, dome_r=8)
    h += groove(_sdf([op for op in ast if op[0] == "cutstroke"], sc), 0.05, 2.0) * (h > 0.08)
    h += relief(_sdf([("disc", 0, 0, 0.09)], sc), 0.15, 3.0, dome=0.04, dome_r=12)
    h += groove(_sdf([("ring", 0, 0, 0.46, 0.03)], sc), 0.13, 3.5)
    return h


def cell_disc_back(seed=77):
    h = np.zeros((CELL, CELL), np.float32)
    sc = 245.0
    h += relief(_sdf([("disc", 0, 0, 0.99)], sc), 0.06, 5.0)
    h += groove(_sdf([("ring", 0, 0, 0.90, 0.035)], sc), 0.14, 4.0)
    # the field is worn smooth: the Aster words of the clue are cut so shallow that the game draws them at runtime
    # (GlyphPlate on G_DiscBack, seeded per save) and only grazing light shows them; the texture keeps the rim only
    h += groove(_sdf([("ring", 0, 0, 0.62, 0.02)], sc), 0.06, 3.0)
    u = np.linspace(-1, 1, CELL, dtype=np.float32)
    wear = T.norm01(T.fbm(*T.grid(CELL), 6, octaves=4, seed=seed + 3)) * 0.03
    h += wear * (np.sqrt(u[None, :] ** 2 + u[:, None] ** 2) < 0.88)
    # faint chips / weathering dents
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:CELL, 0:CELL].astype(np.float32)
    chips = np.zeros_like(h)
    for _ in range(26):
        a = rng.uniform(0, 2 * np.pi)
        r = np.sqrt(rng.uniform(0.0, 0.85)) * 0.95 * sc
        cx, cy = CELL / 2 + r * np.cos(a), CELL / 2 + r * np.sin(a)
        rad = rng.uniform(3, 9)
        dd = np.sqrt((xx - cx) ** 2 + ((yy - cy) * rng.uniform(0.7, 1.3)) ** 2)
        chips = np.minimum(chips, -rng.uniform(0.02, 0.06) * T.smoothstep(rad, rad * 0.3, dd))
    # a couple of rim chips
    for _ in range(5):
        a = rng.uniform(0, 2 * np.pi)
        cx, cy = CELL / 2 + 0.97 * sc * np.cos(a), CELL / 2 + 0.97 * sc * np.sin(a)
        rad = rng.uniform(8, 16)
        dd = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
        chips = np.minimum(chips, -0.07 * T.smoothstep(rad, rad * 0.4, dd))
    return h + chips


def cell_sun_lock():
    h = np.zeros((CELL, CELL), np.float32)
    sc = 245.0
    h += relief(_sdf([("disc", 0, 0, 0.98)], sc), 0.07, 6.0)
    h += groove(_sdf([("ring", 0, 0, 0.90, 0.03)], sc), 0.08, 3.0)
    h += relief(_sdf([("disc", 0, 0, 0.36)], sc), 0.08, 5.0, dome=0.07, dome_r=70)
    h += groove(_sdf([("ring", 0, 0, 0.42, 0.04)], sc), 0.10, 4.0)
    rays = []
    for k in range(8):
        a = np.pi / 2 + k * np.pi / 4
        d = np.array([np.cos(a), np.sin(a)])
        nrm = np.array([-d[1], d[0]])
        r1 = 0.86 if k % 2 == 0 else 0.70
        hw = 0.10 if k % 2 == 0 else 0.08
        rays.append(("fill", np.array([d * 0.48 + nrm * hw, d * r1, d * 0.48 - nrm * hw])))
    dr = _sdf(rays, sc)
    # rays are raised with a ridge along their centre (chiselled facets)
    h += relief(dr, 0.09, 4.0) + 0.04 * T.clamp01(-dr / 12.0)
    # small studs between the rays
    studs = [("disc", 0.66 * np.cos(np.pi / 2 + (k + 0.5) * np.pi / 4),
              0.66 * np.sin(np.pi / 2 + (k + 0.5) * np.pi / 4), 0.035) for k in range(8)]
    h += relief(_sdf(studs, sc), 0.05, 3.0, dome=0.03, dome_r=6)
    return h


def cell_sun_moon_lock():
    """Sanctuary door emblem: the left half is the day (a half sun with rays), the right half the night (a crescent
    moon and stars). Each door leaf carries one half, so the closed doors show the whole disc."""
    h = np.zeros((CELL, CELL), np.float32)
    sc = 245.0
    h += relief(_sdf([("disc", 0, 0, 0.98)], sc), 0.07, 6.0)
    h += groove(_sdf([("ring", 0, 0, 0.90, 0.03)], sc), 0.08, 3.0)
    yy, xx = np.mgrid[0:CELL, 0:CELL]
    left = (xx < CELL / 2 - 3).astype(np.float32)
    right = (xx > CELL / 2 + 3).astype(np.float32)
    # day half: half sun disc + 4 rays (+ two half rays on the split line)
    sun = relief(_sdf([("disc", 0, 0, 0.36)], sc), 0.08, 5.0, dome=0.07, dome_r=70)
    sun += groove(_sdf([("ring", 0, 0, 0.42, 0.04)], sc), 0.10, 4.0)
    rays = []
    for k in range(8):
        a = np.pi / 2 + k * np.pi / 4
        d = np.array([np.cos(a), np.sin(a)])
        nrm = np.array([-d[1], d[0]])
        r1 = 0.86 if k % 2 == 0 else 0.70
        hw = 0.10 if k % 2 == 0 else 0.08
        rays.append(("fill", np.array([d * 0.48 + nrm * hw, d * r1, d * 0.48 - nrm * hw])))
    dr = _sdf(rays, sc)
    sun += relief(dr, 0.09, 4.0) + 0.04 * T.clamp01(-dr / 12.0)
    h += sun * left
    # night half: a crescent (disc minus an offset disc) and three small four-point stars
    moon_d = np.maximum(_sdf([("disc", 0.0, 0.0, 0.62)], sc), -_sdf([("disc", -0.26, 0.10, 0.56)], sc))
    h += relief(moon_d, 0.09, 4.5, dome=0.04, dome_r=30) * right
    stars = []
    for (sx, sy, sr) in ((0.58, 0.50, 0.11), (0.70, -0.30, 0.08), (0.30, -0.66, 0.07)):
        stars.append(("fill", np.array([[sx, sy + sr], [sx + sr * 0.28, sy + sr * 0.28], [sx + sr, sy], [sx + sr * 0.28, sy - sr * 0.28],
                                        [sx, sy - sr], [sx - sr * 0.28, sy - sr * 0.28], [sx - sr, sy], [sx - sr * 0.28, sy + sr * 0.28]])))
    h += relief(_sdf(stars, sc), 0.07, 3.0) * right
    # the split line between the two leaves
    h -= 0.05 * np.exp(-((xx - CELL / 2) / 2.5) ** 2) * (np.sqrt((xx - 256) ** 2 + (yy - 256) ** 2) < 0.9 * 245)
    return h


def cell_gear_marks():
    """Small engraved ticks and size marks.  Sub-regions are listed in the atlas json."""
    h = np.zeros((CELL, CELL), np.float32)
    sc = 256.0  # 1 unit = half the cell
    ops = []
    # top row: three size marks (notched squares with 1, 2, 3 notches) of increasing size
    for k, (x, s) in enumerate(zip((-0.62, 0.0, 0.62), (0.16, 0.21, 0.26))):
        y = 0.52
        sq = np.array([[x - s, y - s], [x + s, y - s], [x + s, y + s], [x - s, y + s]])
        ops.append(("loop", sq, 0.035))
        for j in range(k + 1):
            xx = x - s + 2 * s * (j + 1) / (k + 2)
            ops.append(("stroke", np.array([[xx, y + s], [xx, y + s * 0.45]]), 0.035))
            ops.append(("stroke", np.array([[xx, y - s], [xx, y - s * 0.45]]), 0.035))
    # middle: tick ruler (long tick every 5th)
    for k in range(21):
        x = -0.85 + 1.7 * k / 20
        L = 0.16 if k % 5 == 0 else 0.08
        ops.append(("stroke", np.array([[x, -0.02], [x, -0.02 - L]]), 0.022))
    ops.append(("stroke", np.array([[-0.85, -0.02], [0.85, -0.02]]), 0.022))
    # bottom: a ring of 24 ticks (socket alignment marks) + 1/2/3 dot counts
    for k in range(24):
        a = 2 * np.pi * k / 24
        L = 0.08 if k % 6 else 0.13
        r0 = 0.24
        ops.append(("stroke", np.array([[-0.45 + r0 * np.cos(a), -0.58 + r0 * np.sin(a)],
                                        [-0.45 + (r0 + L) * np.cos(a), -0.58 + (r0 + L) * np.sin(a)]]), 0.02))
    dots = []
    for row, cnt in enumerate((1, 2, 3)):
        for j in range(cnt):
            dots.append(("disc", 0.25 + 0.11 * j, -0.38 - 0.16 * row, 0.035))
    h += groove(_sdf(ops, sc), 0.14, 3.0)
    h += groove(_sdf(dots, sc), 0.15, 3.0)
    return h


def _band_wrap(ops):
    """Duplicate ops shifted by +-2 units so a horizontal band wraps inside the cell."""
    return ops + S.transform(ops, cx=-2.0) + S.transform(ops, cx=2.0)


def cell_borders(kind):
    sc = 256.0  # 1 unit = 256 px: x in -1..1 covers the cell, top band y in 0..1, bottom band -1..0
    h = np.zeros((CELL, CELL), np.float32)
    edges = []
    for yc in (0.5, -0.5):
        for e in (0.36, -0.36):
            edges.append(("stroke", np.array([[-3, yc + e], [3, yc + e]]), 0.03))
    h += groove(_sdf(edges, sc), 0.12, 3.0)
    top, bot = [], []
    if kind == "border_meander":
        # Greek key, period 0.5 unit (4 per cell width)
        for k in range(4):
            x0 = -1 + 0.5 * k
            p = np.array([[x0, 0.24], [x0, 0.76], [x0 + 0.4, 0.76], [x0 + 0.4, 0.36], [x0 + 0.14, 0.36],
                          [x0 + 0.14, 0.62], [x0 + 0.27, 0.62], [x0 + 0.27, 0.5]])
            top.append(("stroke", p, 0.05))
            top.append(("stroke", np.array([[x0, 0.24], [x0 + 0.5, 0.24]]), 0.05))
        # chevron zigzag
        zx = np.linspace(-1, 1, 17)
        zy = np.where(np.arange(17) % 2 == 0, -0.68, -0.32)
        bot.append(("stroke", np.stack([zx, zy], -1), 0.06))
        bot.append(("stroke", np.stack([zx, zy - 0.0], -1) * 0 + np.stack([zx, np.where(np.arange(17) % 2 == 0, -0.32, -0.68)], -1), 0.0))
    elif kind == "border_scroll":
        # running-dog wave scroll, period 0.5 unit
        for k in range(4):
            x0 = -1 + 0.5 * k
            t = np.linspace(0, 1, 40)
            x = x0 + 0.5 * t
            y = 0.5 + 0.2 * np.sin(2 * np.pi * t - np.pi / 2)
            top.append(("stroke", np.stack([x, y], -1), 0.045))
            th = np.linspace(0, 1.7 * np.pi, 40)
            rr = 0.12 * (1 - th / (2.4 * np.pi))
            cx, cy = x0 + 0.42, 0.6
            top.append(("stroke", np.stack([cx + rr * np.cos(np.pi + th), cy + rr * np.sin(np.pi + th)], -1), 0.04))
        # bead and reel
        for k in range(8):
            x0 = -1 + 0.25 * k
            bot.append(("disc", x0 + 0.08, -0.5, 0.075))
            bot.append(("fill", np.array([[x0 + 0.18, -0.6], [x0 + 0.22, -0.6], [x0 + 0.22, -0.4], [x0 + 0.18, -0.4]])))
    elif kind == "border_vine":
        x = np.linspace(-1, 1, 200)
        y = 0.5 + 0.12 * np.sin(2 * np.pi * x * 2)
        top.append(("stroke", np.stack([x, y], -1), 0.04))
        for k in range(8):
            xk = -1 + 0.25 * k + 0.125
            up = 1 if k % 2 == 0 else -1
            yk = 0.5 + 0.12 * np.sin(2 * np.pi * xk * 2)
            lf = S.transform(S.leaf("solid", w=0.07), cx=xk, cy=yk + up * 0.14, s=0.17,
                             rot=(0.0 if up > 0 else np.pi))
            top += [op for op in lf if op[0] in ("fill", "stroke")]
        # three-line water band
        for yo in (-0.38, -0.5, -0.62):
            xx = np.linspace(-1, 1, 200)
            bot.append(("stroke", np.stack([xx, yo + 0.035 * np.sin(2 * np.pi * xx * 4)], -1), 0.035))
    elif kind == "border_rosette":
        for k in range(4):
            xk = -1 + 0.5 * k + 0.25
            top += S.transform(S.aster("line", w=0.08, ring=True), cx=xk, cy=0.5, s=0.2)
            top.append(("disc", xk - 0.25, 0.5, 0.03))
        # dentils
        for k in range(8):
            x0 = -1 + 0.25 * k + 0.04
            bot.append(("fill", np.array([[x0, -0.68], [x0 + 0.17, -0.68], [x0 + 0.17, -0.3], [x0, -0.3]])))
    top = _band_wrap([op for op in top if not (op[0] in ("stroke", "loop", "cutstroke") and op[2] <= 0)])
    bot = _band_wrap([op for op in bot if not (op[0] in ("stroke", "loop", "cutstroke") and op[2] <= 0)])
    if kind in ("border_scroll", "border_rosette") and bot:
        h += relief(_sdf([op for op in bot if op[0] in ("fill", "disc")], sc), 0.09, 4.0, dome=0.03, dome_r=10)
    elif bot:
        h += groove(_sdf(bot, sc), 0.14, 4.0)
    if kind == "border_vine":
        h += relief(_sdf(top, sc), 0.09, 3.0, dome=0.02, dome_r=6)
    else:
        h += groove(_sdf(top, sc), 0.14, 4.0)
    return h


def build_heights():
    H = np.zeros((SIZE, SIZE), np.float32)
    for idx, name in enumerate(CELL_NAMES):
        r, c = divmod(idx, GRID)
        if idx <= 7:
            hc = cell_symbol(name)
        elif name == "disc_front":
            hc = cell_disc_front()
        elif name == "disc_back":
            hc = cell_disc_back()
        elif name == "sun_lock":
            hc = cell_sun_lock()
        elif name == "sun_moon_lock":
            hc = cell_sun_moon_lock()
        elif name == "gear_socket_marks":
            hc = cell_gear_marks()
        else:
            hc = cell_borders(name)
        H[r * CELL:(r + 1) * CELL, c * CELL:(c + 1) * CELL] = hc
    return H


def stone_base(n, seed=2001):
    """Non-tiling painterly sandstone surface for the atlas background."""
    u, v = T.grid(n)
    wu, wv = T.warp(u, v, 0.02, 8, 8, seed=seed)
    broad = T.fbm(wu, wv, 6, 6, 4, seed=seed + 1)
    mott = T.smoothstep(0.05, 0.45, T.fbm(u, v, 40, 40, 3, seed=seed + 2))
    grain = T.fbm(u, v, 256, 256, 2, seed=seed + 3)
    speck = T.blur(T.white(n, seed=seed + 4), 0.7)
    tone = 0.55 + 0.30 * broad - 0.10 * mott + 0.03 * grain
    col = T.ramp(tone, [(0.0, "#AA8F6E"), (0.3, "#BDA380"), (0.55, "#CAB18C"), (0.8, "#D6C09A"),
                        (1.0, "#E1CEA8")])
    col *= (1 + 0.05 * (speck - 0.5) * 2)[..., None]
    return col.astype(np.float32), grain


def main():
    rel = build_heights()
    hgt = T.clamp01(0.5 + rel)
    # micro surface texture so flat areas are not dead (kept tiny: 0.5 stays the surface level)
    col, grain = stone_base(SIZE)
    hgt_out = T.clamp01(hgt + 0.006 * grain)
    hgt_s = T.blur(hgt_out, 0.6, wrap=False)
    # albedo: darken grooves by depth, lighten convex worn edges
    depth = T.clamp01((0.5 - hgt) / 0.12)
    raised = T.clamp01((hgt - 0.5) / 0.12)
    curv = T.curvature(hgt, 1.0, wrap=False)
    cav = T.clamp01(T.cavity(hgt, 3.0, wrap=False) * 14)
    col = T.mix(col, "#857360", T.clamp01(depth ** 0.6 * 0.85 + cav * 0.4))
    col = T.mix(col, "#5E4E3C", T.smoothstep(0.45, 1.0, depth) * 0.6)
    col = T.mix(col, "#EAD6AC", T.clamp01(curv * 30) * 0.6)
    col = T.mix(col, col * np.array([1.05, 1.04, 1.02], np.float32), raised)
    metal = np.zeros((SIZE, SIZE), np.float32)
    smooth = np.full((SIZE, SIZE), 0.18, np.float32) + 0.08 * raised
    for bronze_cell, night_tint in (("sun_lock", False), ("sun_moon_lock", True)):
        # bronze cell: metal colour, teal patina in the grooves (the night half is a cooler, silvered bronze)
        r, c = divmod(CELL_NAMES.index(bronze_cell), GRID)
        sl = (slice(r * CELL, (r + 1) * CELL), slice(c * CELL, (c + 1) * CELL))
        yy, xx = np.mgrid[0:CELL, 0:CELL]
        disc = T.smoothstep(0.985 * 245, 0.96 * 245, np.sqrt((xx - 256) ** 2 + (yy - 256) ** 2))
        u, v = T.grid(CELL)
        br = T.fbm(u, v, 4, 4, 4, seed=5) * 0.5 + 0.5
        hc = hgt[sl]
        tb = T.clamp01(0.35 + 0.5 * br + 2.5 * (hc - 0.5))
        bronze = T.ramp(tb, [(0.0, "#7A5528"), (0.35, "#9C7238"), (0.7, "#C49A50"), (1.0, "#D9AE5E")])
        if night_tint:
            silver = T.ramp(tb, [(0.0, "#3E4A5A"), (0.35, "#5F6F82"), (0.7, "#9AA9B8"), (1.0, "#CBD6DE")])
            bronze = T.mix(bronze, silver, T.smoothstep(CELL / 2 - 2, CELL / 2 + 2, xx.astype(np.float32)))
        cav = T.clamp01((0.5 - hc) / 0.08) + T.clamp01(T.cavity(hc, 6, wrap=False) * 25)
        pat = T.clamp01(cav) * T.smoothstep(0.35, 0.6, T.fbm(u, v, 8, 8, 3, seed=6) * 0.5 + 0.5 + 0.3 * T.clamp01(cav))
        bronze = T.mix(bronze, "#4F7A68", pat * 0.85)
        col[sl] = T.mix(col[sl], bronze, disc)
        # mask: R metallic (bronze cells only), G smoothness, B height
        metal[sl] = disc * T.lerp(0.85, 0.2, pat)
        smooth[sl] = T.lerp(smooth[sl], T.lerp(0.55, 0.25, pat), disc)
    nrm = T.height_to_normal(hgt_s, 6.0, wrap=False)
    T.save("T_Carved_A.png", col)
    T.save_normal("T_Carved_N.png", nrm)
    T.save("T_Carved_H.png", hgt_out)
    T.save("T_Carved_M.png", np.stack([metal, T.clamp01(smooth), hgt_out], -1))
    # atlas json (v measured from the BOTTOM)
    cells = {}
    for idx, name in enumerate(CELL_NAMES):
        r, c = divmod(idx, GRID)
        u0, u1 = c / GRID, (c + 1) / GRID
        v1 = 1 - r / GRID
        v0 = 1 - (r + 1) / GRID
        cells[name] = {"index": idx, "uv": [u0, v0, u1, v1]}
    # gear-mark sub-regions (inside cell 11)
    r, c = divmod(11, GRID)

    def sub(x0, y0, x1, y1):  # x/y in cell pixels from the cell's top-left
        return [(c * CELL + x0) / SIZE, 1 - (r * CELL + y1) / SIZE, (c * CELL + x1) / SIZE, 1 - (r * CELL + y0) / SIZE]

    cells["gear_socket_marks"]["sub"] = {
        "size_mark_small": sub(56, 80, 136, 160), "size_mark_medium": sub(188, 64, 324, 200),
        "size_mark_large": sub(318, 58, 482, 206), "tick_ruler": sub(30, 240, 482, 312),
        "tick_ring": sub(48, 312, 232, 496), "dot_counts": sub(300, 330, 420, 460)}
    for nm in CELL_NAMES[12:15]:
        r, c = divmod(CELL_NAMES.index(nm), GRID)
        cells[nm]["bands"] = {
            "top": [c / GRID, 1 - (r * CELL + 256) / SIZE, (c + 1) / GRID, 1 - (r * CELL) / SIZE],
            "bottom": [c / GRID, 1 - (r + 1) / GRID, (c + 1) / GRID, 1 - (r * CELL + 256) / SIZE]}
        cells[nm]["note"] = "each band repeats horizontally with a period of 1/4 of the cell width"
    T.save_json("T_Carved_atlas.json", {
        "texture": "T_Carved_A/N/H/M.png", "size": [SIZE, SIZE], "grid": [GRID, GRID], "cell_px": CELL,
        "uv_convention": "u0,v0,u1,v1 with v measured from the BOTTOM (Unity/Blender)",
        "height_convention": "T_Carved_H: 0.5 = surface, lower = carved groove, higher = raised relief",
        "cells": cells})


if __name__ == "__main__":
    main()
