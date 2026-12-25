"""T_Paper_A atlas (1024): journal cover, open book spread, folded survey map, three notes, parchment card.

Regions are listed in tex/T_Paper_atlas.json (u0, v0, u1, v1 with v from the BOTTOM).
Alpha = sheet silhouette (torn/rounded edges), RGB dilated outward.
Handwriting is abstract squiggles (no real text), so it is language-neutral.
"""
from __future__ import annotations

import os
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import symbols as S  # noqa: E402
import texlib as T  # noqa: E402

N = 1024
SS = 2
INK = T.hexc("#3B2A1C")
INK_BLUE = T.hexc("#34495A")
INK_RED = T.hexc("#8A3A24")

# x0, y0, x1, y1 in image px (y down)
REGIONS = {
    "book_spread": (0, 0, 704, 448),
    "journal_cover": (704, 0, 1024, 448),
    "survey_map": (0, 448, 576, 1024),
    "note_1": (576, 448, 800, 736),
    "note_2": (800, 448, 1024, 736),
    "note_3": (576, 736, 800, 1024),
    "parchment_card": (800, 736, 1024, 1024),
}


class Layer:
    """Supersampled RGBA paint layer (straight colour, max-alpha compositing per call)."""

    def __init__(self):
        self.rgb = np.zeros((N * SS, N * SS, 3), np.float32)
        self.a = np.zeros((N * SS, N * SS), np.float32)

    def _mask_poly(self, pts, fill=True, width=1.0, closed=False):
        m = np.zeros((N * SS, N * SS), np.uint8)
        q = np.round(np.asarray(pts, np.float64) * SS * 16).astype(np.int32).reshape(-1, 1, 2)
        if fill:
            cv2.fillPoly(m, [q], 255, cv2.LINE_AA, shift=4)
        else:
            cv2.polylines(m, [q], closed, 255, max(1, int(round(width * SS))), cv2.LINE_AA, shift=4)
        return m.astype(np.float32) / 255.0

    def paint(self, mask, color, opacity=1.0):
        a = mask * opacity
        self.rgb = self.rgb * (1 - a[..., None]) + np.asarray(color, np.float32) * a[..., None]
        self.a = np.maximum(self.a, a)

    def stroke(self, pts, color, width, opacity=1.0, closed=False):
        self.paint(self._mask_poly(pts, False, width, closed), color, opacity)

    def fill(self, pts, color, opacity=1.0):
        self.paint(self._mask_poly(pts, True), color, opacity)

    def symbol(self, ops, center, scale, color, opacity=1.0):
        m = S.rasterize(ops, N * SS, N * SS, (center[0] * SS, center[1] * SS), scale * SS, ss=1)
        self.paint(m, color, opacity)

    def result(self):
        return T.downsample(self.rgb, SS), T.downsample(self.a, SS)


def paper_field(x0, y0, x1, y1, base, seed, stains=0.3, dark_edges=0.25):
    """Painterly paper colour for a region (returns (h, w, 3))."""
    h, w = y1 - y0, x1 - x0
    u, v = T.grid(h, w)
    n1 = T.fbm(u, v, 3, 3, 4, seed=seed)
    n2 = T.fbm(u, v, 12, 12, 3, seed=seed + 1)
    fib = T.fbm(u, v, 48, 48, 2, seed=seed + 2)
    col = np.ones((h, w, 3), np.float32) * T.hexc(base)
    col *= (1 + 0.05 * n1 + 0.025 * n2 + 0.02 * fib)[..., None]
    st = T.smoothstep(0.30, 0.45, T.fbm(u, v, 4, 4, 4, seed=seed + 3))
    col = T.mix(col, col * np.array([0.90, 0.84, 0.74], np.float32), st * stains)
    ed = np.minimum(np.minimum(u, 1 - u) * w, np.minimum(v, 1 - v) * h)
    col = T.mix(col, col * np.array([0.82, 0.72, 0.58], np.float32),
                T.smoothstep(26, 0, ed + 8 * n2) * dark_edges)
    return col


def sheet_alpha(x0, y0, x1, y1, seed, torn=0.0, corner=6.0, inset=5):
    """Silhouette of a sheet inside its region; optional torn (wobbly) edges."""
    h, w = y1 - y0, x1 - x0
    u, v = T.grid(h, w)
    wob = T.fbm(u, v, 12, 12, 3, seed=seed) * torn
    dx = np.minimum(u * w, (1 - u) * w) - inset + wob
    dy = np.minimum(v * h, (1 - v) * h) - inset + wob
    # rounded corners
    cx = np.clip(corner - dx, 0, None)
    cy = np.clip(corner - dy, 0, None)
    d = np.where((dx < corner) & (dy < corner), corner - np.sqrt(cx ** 2 + cy ** 2), np.minimum(dx, dy))
    return T.clamp01(d + 0.5)


# ------------------------------------------------------------------------------ handwriting
def squiggle_line(rng, x, y, length, xh=7.0, slant=0.25):
    """Pseudo-cursive: words of connected loops along a baseline.  Returns list of polylines."""
    words = []
    cx = x
    while cx < x + length - 12:
        wl = rng.uniform(18, 60)
        wl = min(wl, x + length - cx)
        n = max(2, int(wl / rng.uniform(4.5, 6.5)))
        t = np.linspace(0, 1, n * 10)
        ph = t * n * 2 * np.pi
        amp = xh * (0.45 + 0.15 * np.sin(ph * 0.37 + rng.uniform(0, 6)))
        yy = y - amp * (0.5 - 0.5 * np.cos(ph))
        # occasional ascender/descender
        for _ in range(rng.integers(0, 3)):
            k = rng.uniform(0.1, 0.9)
            sgn = rng.choice([-1, 1])
            yy = yy + sgn * xh * 1.1 * np.exp(-((t - k) * n * 1.6) ** 2)
        xx = cx + t * wl + 2.2 * np.sin(ph) - slant * (y - yy)
        words.append(np.stack([xx, yy + rng.normal(0, 0.3)], -1))
        cx += wl + rng.uniform(6, 12)
    return words


def handwriting(layer, rng, x0, y0, x1, y1, line_h=15, color=INK, width=1.1, ragged=0.25, opacity=0.9):
    y = y0 + line_h
    while y < y1:
        L = (x1 - x0) * (1 - rng.uniform(0, ragged))
        for wd in squiggle_line(rng, x0, y, L, xh=line_h * 0.42):
            layer.stroke(wd, color, width, opacity * rng.uniform(0.8, 1.0))
        y += line_h * rng.uniform(0.95, 1.1)


# ----------------------------------------------------------------------------- sketches
def sketch_gate(layer, cx, cy, s, color=INK, width=1.2):
    """Ancient gate with two pillars and three dials (matches the journal reference)."""
    def R(x0, y0, x1, y1):
        layer.stroke([(cx + x0 * s, cy + y0 * s), (cx + x1 * s, cy + y0 * s), (cx + x1 * s, cy + y1 * s),
                      (cx + x0 * s, cy + y1 * s)], color, width, closed=True)
    R(-1.0, -0.75, -0.72, 0.75)
    R(0.72, -0.75, 1.0, 0.75)
    R(-1.08, -0.92, -0.64, -0.75)
    R(0.64, -0.92, 1.08, -0.75)
    R(-0.72, -0.62, 0.72, -0.45)
    R(-0.66, -0.45, 0.66, 0.75)
    layer.stroke([(cx, cy - 0.45 * s), (cx, cy + 0.75 * s)], color, width * 0.8)
    for k, sym in zip((-0.4, 0.0, 0.4), (S.spiral, S.eye, S.dots)):
        layer.symbol([("ring", 0, 0, 1.0, 0.12)], (cx + k * s, cy + 0.05 * s), 0.15 * s, color)
        layer.symbol(sym("line", w=0.16), (cx + k * s, cy + 0.05 * s), 0.11 * s, color)
    layer.stroke([(cx - 1.3 * s, cy + 0.75 * s), (cx + 1.3 * s, cy + 0.75 * s)], color, width)
    # rubble blocks
    R(-1.35, 0.45, -1.05, 0.75)
    R(1.05, 0.5, 1.3, 0.75)


def sketch_mirror(layer, cx, cy, s, color=INK, width=1.2):
    layer.symbol([("ring", 0, 0, 1.0, 0.08)], (cx, cy), 0.35 * s, color)
    layer.stroke([(cx - 0.12 * s, cy + 0.35 * s), (cx - 0.25 * s, cy + 0.85 * s), (cx + 0.25 * s, cy + 0.85 * s),
                  (cx + 0.12 * s, cy + 0.35 * s)], color, width)
    # light ray hitting the mirror and bouncing
    layer.stroke([(cx - 1.1 * s, cy - 0.8 * s), (cx - 0.05 * s, cy)], color, width * 0.9)
    layer.stroke([(cx - 0.05 * s, cy), (cx + 1.0 * s, cy - 0.55 * s)], color, width * 0.9)
    for p, q in (((cx - 0.55 * s, cy - 0.41 * s), (-0.7, -0.6)), ((cx + 0.55 * s, cy - 0.29 * s), (1, -0.5))):
        pass
    layer.symbol(S.sun("line", w=0.12), (cx - 1.15 * s, cy - 0.85 * s), 0.22 * s, color)


def sketch_wheel(layer, cx, cy, s, color=INK, width=1.2):
    layer.symbol([("ring", 0, 0, 1.0, 0.05), ("ring", 0, 0, 0.18, 0.06)], (cx, cy), 0.75 * s, color)
    for k in range(8):
        a = k * np.pi / 4
        layer.stroke([(cx + 0.14 * s * np.cos(a), cy + 0.14 * s * np.sin(a)),
                      (cx + 0.75 * s * np.cos(a), cy + 0.75 * s * np.sin(a))], color, width * 0.9)
        b = a + np.pi / 8
        layer.stroke([(cx + 0.72 * s * np.cos(b), cy + 0.72 * s * np.sin(b)),
                      (cx + 0.92 * s * np.cos(b), cy + 0.92 * s * np.sin(b))], color, width * 1.4)
    for k in range(3):
        y = cy + (0.85 + 0.12 * k) * s
        xx = np.linspace(cx - 1.1 * s, cx + 1.1 * s, 60)
        layer.stroke(np.stack([xx, y + 0.04 * s * np.sin((xx - cx) / s * 8)], -1), color, width * 0.8)


def compass_rose(layer, cx, cy, r, color):
    for k in range(8):
        a = -np.pi / 2 + k * np.pi / 4
        L = r if k % 2 == 0 else r * 0.55
        d = np.array([np.cos(a), np.sin(a)])
        nrm = np.array([-d[1], d[0]])
        tip = np.array([cx, cy]) + d * L
        sideA = np.array([cx, cy]) + nrm * r * 0.13
        sideB = np.array([cx, cy]) - nrm * r * 0.13
        layer.fill([sideA, tip, (cx, cy)], color, 0.95)
        layer.stroke([sideA, tip, sideB], color, 1.0, 0.9)
    layer.symbol([("ring", 0, 0, 1.0, 0.04), ("ring", 0, 0, 0.72, 0.03)], (cx, cy), r * 0.85, color, 0.9)
    # "N" glyph drawn as strokes above the north point
    nx, ny, s = cx, cy - r - 9, 5.0
    layer.stroke([(nx - s * 0.6, ny + s), (nx - s * 0.6, ny - s), (nx + s * 0.6, ny + s), (nx + s * 0.6, ny - s)],
                 color, 1.4)


# --------------------------------------------------------------------------------- pieces
def leather_field(h, w, seed):
    u, v = T.grid(h, w)
    f1, f2, _ = T.worley(u, v, w // 6, h // 6, seed=seed, jitter=1.0, size=(h, w))
    peb = T.smoothstep(0, 4, f2 - f1)
    broad = T.fbm(u, v, 3, 3, 4, seed=seed + 1)
    tone = 0.5 + 0.35 * broad + 0.08 * peb
    col = T.ramp(tone, [(0.0, "#3E2214"), (0.35, "#56301C"), (0.6, "#6C3E24"), (0.85, "#82502E"),
                        (1.0, "#965F38")])
    ed = np.minimum(np.minimum(u, 1 - u) * w, np.minimum(v, 1 - v) * h)
    col = T.mix(col, "#A06C44", T.smoothstep(14, 2, ed) * 0.45)  # worn lighter edges
    return col


def make():
    rng = np.random.default_rng(3001)
    base_rgb = np.zeros((N, N, 3), np.float32)
    base_a = np.zeros((N, N), np.float32)
    L = Layer()

    def put(region, rgb, a):
        x0, y0, x1, y1 = REGIONS[region]
        base_rgb[y0:y1, x0:x1] = rgb
        base_a[y0:y1, x0:x1] = a

    # ---------------- journal cover
    x0, y0, x1, y1 = REGIONS["journal_cover"]
    h, w = y1 - y0, x1 - x0
    col = leather_field(h, w, 3101)
    a = sheet_alpha(x0, y0, x1, y1, 3102, torn=0.0, corner=14, inset=6)
    # spine band on the left
    u, v = T.grid(h, w)
    col = T.mix(col, col * 0.78, T.smoothstep(40, 34, u * w))
    for yy in (0.12, 0.88):
        col = T.mix(col, col * 0.7, T.smoothstep(4, 0, np.abs(v - yy) * h) * (u * w < 38))
    put("journal_cover", col, a)
    cx, cy = (x0 + 38 + x1) / 2, (y0 + y1) / 2
    # embossed leaf medallion: dark groove + light lower-rim (soft emboss, no strong light)
    emb_ops = S.leaf("line", w=0.10)
    ring_ops = [("ring", 0, 0, 1.0, 0.05), ("ring", 0, 0, 1.12, 0.025)]
    for ops, sc in ((emb_ops, 62), (ring_ops, 78)):
        L.symbol(S.transform(ops, cx=0.012, cy=-0.012), (cx, cy), sc, T.hexc("#B07A4C"), 0.55)
        L.symbol(ops, (cx, cy), sc, T.hexc("#2E180C"), 0.75)
    # corner ornaments + stitched border
    for sx, sy in ((x0 + 50, y0 + 16), (x1 - 18, y0 + 16), (x0 + 50, y1 - 16), (x1 - 18, y1 - 16)):
        ddx = 1 if sx < cx else -1
        ddy = 1 if sy < cy else -1
        L.stroke([(sx, sy + ddy * 34), (sx, sy), (sx + ddx * 34, sy)], T.hexc("#2E180C"), 2.0, 0.7)
    for k in range(60):
        t0 = k / 60
        per = 2 * ((x1 - 14) - (x0 + 46)) + 2 * ((y1 - 14) - (y0 + 14))
        pass
    for (ax, ay, bx, by) in ((x0 + 46, y0 + 14, x1 - 14, y0 + 14), (x1 - 14, y0 + 14, x1 - 14, y1 - 14),
                             (x1 - 14, y1 - 14, x0 + 46, y1 - 14), (x0 + 46, y1 - 14, x0 + 46, y0 + 14)):
        Ls = np.hypot(bx - ax, by - ay)
        nst = int(Ls / 9)
        for k in range(nst):
            t0, t1 = k / nst, (k + 0.55) / nst
            L.stroke([(ax + (bx - ax) * t0, ay + (by - ay) * t0), (ax + (bx - ax) * t1, ay + (by - ay) * t1)],
                     T.hexc("#C8A878"), 1.6, 0.75)

    # ---------------- book spread
    x0, y0, x1, y1 = REGIONS["book_spread"]
    h, w = y1 - y0, x1 - x0
    col = leather_field(h, w, 3201) * np.array([1.0, 0.85, 0.8], np.float32)  # red-brown boards
    a = sheet_alpha(x0, y0, x1, y1, 3202, corner=12, inset=4)
    pg = paper_field(x0, y0, x1, y1, "#EFE2C2", 3203, stains=0.25, dark_edges=0.0)
    u, v = T.grid(h, w)
    px, py = u * w, v * h
    pages = (px > 14) & (px < w - 14) & (py > 12) & (py < h - 12)
    pages = T.blur(pages.astype(np.float32), 0.7, wrap=False)
    # gutter shading + page-stack edge lines
    mid = w / 2
    gut = T.smoothstep(40, 0, np.abs(px - mid))
    pg = T.mix(pg, pg * np.array([0.78, 0.70, 0.58], np.float32), gut * 0.6)
    stack = (np.sin(px * 2 * np.pi / 2.2) * 0.5 + 0.5) * (T.smoothstep(26, 14, px) + T.smoothstep(w - 26, w - 14, px))
    pg = pg * (1 - 0.12 * stack)[..., None]
    edge_d = np.minimum(np.minimum(px - 14, w - 14 - px), np.minimum(py - 12, h - 12 - py))
    pg = T.mix(pg, pg * np.array([0.88, 0.8, 0.68], np.float32), T.smoothstep(18, 0, edge_d) * 0.4)
    col = T.mix(col, pg, pages)
    put("book_spread", col, a)
    handwriting(L, rng, x0 + 44, y0 + 34, x0 + mid - 40, y1 - 40, line_h=17)
    handwriting(L, rng, x0 + mid + 34, y0 + 30, x1 - 40, y0 + 92, line_h=17)
    sketch_gate(L, x0 + mid + (w / 2) / 2 + 2, y0 + 210, 92)
    handwriting(L, rng, x0 + mid + 34, y0 + 330, x1 - 40, y1 - 36, line_h=17, ragged=0.4)
    # ribbon bookmark
    L.fill([(x0 + mid + 6, y0 + 4), (x0 + mid + 18, y0 + 4), (x0 + mid + 16, y1 - 2), (x0 + mid + 11, y1 - 10),
            (x0 + mid + 6, y1 - 2)], T.hexc("#9A3A26"), 0.95)

    # ---------------- survey map
    x0, y0, x1, y1 = REGIONS["survey_map"]
    h, w = y1 - y0, x1 - x0
    col = paper_field(x0, y0, x1, y1, "#E6D3A6", 3301, stains=0.45, dark_edges=0.35)
    u, v = T.grid(h, w)
    px, py = u * w, v * h
    # fold creases (3 x 2 panels): dark valley line + light ridge beside it
    for fx in (w / 3, 2 * w / 3):
        col = T.mix(col, col * 0.84, T.smoothstep(2.0, 0.0, np.abs(px - fx))[..., None] * 1.0)
        col = T.mix(col, col * 1.06, T.smoothstep(6.0, 2.0, np.abs(px - fx - 3))[..., None] * 0.6)
    col = T.mix(col, col * 0.84, T.smoothstep(2.0, 0.0, np.abs(py - h / 2))[..., None])
    col = T.mix(col, col * 1.06, T.smoothstep(6.0, 2.0, np.abs(py - h / 2 - 3))[..., None] * 0.6)
    # panel tone shifts (sun exposure differs per panel)
    pan = (np.floor(px / (w / 3)) + 3 * np.floor(py / (h / 2))).astype(int)
    shift = np.random.default_rng(3302).uniform(-0.035, 0.035, 6)[pan]
    col *= (1 + shift)[..., None]
    a = sheet_alpha(x0, y0, x1, y1, 3303, torn=1.5, corner=4, inset=6)
    put("survey_map", col, a)
    ox, oy = x0, y0
    # river (blue ink, wavy double line) from the top-right corner down the right side
    t = np.linspace(0, 1, 120)
    rx = ox + w * (0.86 - 0.30 * t) + 18 * np.sin(t * 9)
    ry = oy + h * (0.02 + 0.70 * t) + 10 * np.sin(t * 5)
    L.stroke(np.stack([rx, ry], -1), INK_BLUE, 1.6, 0.8)
    L.stroke(np.stack([rx + 9, ry + 7], -1), INK_BLUE, 1.6, 0.8)
    for k in range(10):
        tt = 0.08 + 0.09 * k
        i = int(tt * 119)
        L.stroke([(rx[i] + 1, ry[i] + 4), (rx[i] + 6, ry[i] + 2), (rx[i] + 10, ry[i] + 4)], INK_BLUE, 1.0, 0.7)
    # site plan anchor points (fractions of the map)
    ruins = (0.30, 0.27)
    gate = (0.31, 0.50)
    camp = (0.16, 0.80)
    wheel = (0.74, 0.33)

    def P(fx, fy):
        return ox + w * fx, oy + h * fy

    def curve(a, b, bend, n=80):
        t = np.linspace(0, 1, n)[:, None]
        a, b = np.array(P(*a)), np.array(P(*b))
        d = b - a
        nrm = np.array([-d[1], d[0]]) / (np.linalg.norm(d) + 1e-6)
        return a + d * t + nrm * bend * np.sin(np.pi * t)

    # dashed paths (red-brown)
    paths = [curve(camp, gate, 25), curve(gate, (ruins[0], ruins[1] + 0.09), -8),
             curve(gate, (wheel[0] - 0.08, wheel[1] + 0.03), 30)]
    for pth in paths:
        seg = np.cumsum(np.r_[0, np.hypot(*np.diff(pth, axis=0).T)])
        k = 0
        while k < len(pth) - 1:
            j = k
            while j < len(pth) - 1 and seg[j] - seg[k] < 7:
                j += 1
            L.stroke(pth[k:j + 1], INK_RED, 1.8, 0.85)
            k2 = j
            while k2 < len(pth) - 1 and seg[k2] - seg[j] < 5:
                k2 += 1
            k = k2

    def rect(cx, cy, rw, rh, colr=INK, wd=1.3):
        L.stroke([(cx - rw, cy - rh), (cx + rw, cy - rh), (cx + rw, cy + rh), (cx - rw, cy + rh)], colr, wd, 0.9,
                 closed=True)
    sx, sy = P(*ruins)
    rect(sx, sy, 58, 40)
    rect(sx, sy, 32, 21)
    rect(sx - 76, sy + 30, 14, 14)
    rect(sx + 70, sy - 30, 11, 16)
    L.symbol(S.aster("line", w=0.1), (sx, sy), 13, INK, 0.9)
    gx, gy = P(*gate)
    rect(gx - 18, gy, 6, 10)
    rect(gx + 18, gy, 6, 10)
    L.stroke([(gx - 12, gy - 6), (gx + 12, gy - 6)], INK, 2.0, 0.9)
    for k in (-1, 0, 1):
        L.symbol([("disc", 0, 0, 1)], (gx + 7 * k, gy + 2), 2.0, INK)
    cxp, cyp = P(*camp)
    for dx, dy in ((0, 0), (26, 14), (-6, 30)):
        L.stroke([(cxp + dx - 10, cyp + dy + 7), (cxp + dx, cyp + dy - 9), (cxp + dx + 10, cyp + dy + 7),
                  (cxp + dx - 10, cyp + dy + 7)], INK, 1.3, 0.9)
    wx, wy = P(*wheel)
    L.symbol([("ring", 0, 0, 1.0, 0.1), ("disc", 0, 0, 0.2)], (wx, wy), 13, INK, 0.9)
    for k in range(4):
        a_ = k * np.pi / 4
        L.stroke([(wx - 13 * np.cos(a_), wy - 13 * np.sin(a_)), (wx + 13 * np.cos(a_), wy + 13 * np.sin(a_))],
                 INK, 1.0, 0.9)
    rect(wx - 30, wy + 4, 11, 9)
    keep_out = [ruins, gate, camp, wheel]
    trng = np.random.default_rng(3304)
    for _ in range(75):
        tx, ty = trng.uniform(0.05, 0.95), trng.uniform(0.06, 0.95)
        if any(abs(tx - kx) < 0.15 and abs(ty - ky) < 0.11 for kx, ky in keep_out):
            continue
        if tx > 0.70 and ty > 0.72:  # compass corner
            continue
        cxp, cyp = ox + w * tx, oy + h * ty
        r = trng.uniform(4, 7)
        th = np.linspace(0, 2 * np.pi, 13)
        rr = r * (1 + 0.15 * np.sin(th * 3 + trng.uniform(0, 6)))
        L.stroke(np.stack([cxp + rr * np.cos(th), cyp + rr * np.sin(th)], -1), T.hexc("#4E5A30"), 1.1, 0.75)
    # mountain glyphs at the top-left
    for k in range(3):
        L.symbol(S.mountain("line", w=0.09), (ox + 60 + 46 * k, oy + 60 + 10 * (k % 2)), 22, INK, 0.85)
    compass_rose(L, ox + w - 70, oy + h - 78, 42, INK)
    handwriting(L, rng, ox + 30, oy + h - 60, ox + 200, oy + h - 22, line_h=14, width=1.0)
    handwriting(L, rng, sx - 50, sy + 46, sx + 60, sy + 64, line_h=12, width=1.0)
    handwriting(L, rng, wx - 10, wy + 22, wx + 80, wy + 40, line_h=12, width=1.0)

    # ---------------- three notes
    tints = ("#ECDDB8", "#E4D0A4", "#EFE6CC")
    for i, nm in enumerate(("note_1", "note_2", "note_3")):
        x0, y0, x1, y1 = REGIONS[nm]
        h, w = y1 - y0, x1 - x0
        col = paper_field(x0, y0, x1, y1, tints[i], 3400 + 10 * i, stains=0.35, dark_edges=0.4)
        a = sheet_alpha(x0, y0, x1, y1, 3401 + 10 * i, torn=[3.0, 0.5, 2.0][i], corner=[3, 8, 2][i], inset=7)
        u, v = T.grid(h, w)
        if i == 1:  # ruled lines
            ly = (v * h - 40) % 16
            col = T.mix(col, "#A8B4B8", (T.smoothstep(1.2, 0.0, np.abs(ly - 8)) * (v * h > 30))[..., None] * 0.35)
        if i == 2:  # folded corner (top-right)
            fold = (u * w - (w - 40)) + (40 - v * h) > 0
            col = np.where(fold[..., None], col * 0.82, col)
            a = a * (1 - T.smoothstep(-0.5, 0.5, (u * w - (w - 7)) + (47 - v * h) - 40))
        put(nm, col, a)
        rng_i = np.random.default_rng(3500 + i)
        handwriting(L, rng_i, x0 + 22, y0 + 18, x1 - 20, y0 + 120, line_h=15)
        cxs, cys = (x0 + x1) / 2, y0 + 185
        [sketch_gate, sketch_mirror, sketch_wheel][i](L, cxs, cys, [62, 46, 44][i])
        handwriting(L, rng_i, x0 + 22, y1 - 62, x1 - 30, y1 - 18, line_h=15, ragged=0.5)

    # ---------------- parchment card
    x0, y0, x1, y1 = REGIONS["parchment_card"]
    h, w = y1 - y0, x1 - x0
    col = paper_field(x0, y0, x1, y1, "#E2C994", 3601, stains=0.5, dark_edges=0.55)
    a = sheet_alpha(x0, y0, x1, y1, 3602, torn=2.5, corner=10, inset=8)
    put("parchment_card", col, a)
    gold = T.hexc("#A07A34")
    for ins, wd in ((18, 1.8), (24, 1.0)):
        L.stroke([(x0 + ins, y0 + ins), (x1 - ins, y0 + ins), (x1 - ins, y1 - ins), (x0 + ins, y1 - ins)], gold, wd,
                 0.9, closed=True)
    L.symbol(S.aster("line", w=0.08), ((x0 + x1) / 2, y0 + 72), 34, gold, 0.95)
    handwriting(L, np.random.default_rng(3603), x0 + 40, y0 + 120, x1 - 40, y1 - 40, line_h=16, ragged=0.3)
    L.symbol(S.leaf("solid", w=0.08), ((x0 + x1) / 2, y1 - 40), 10, gold, 0.9)

    # ---------------- composite
    ink_rgb, ink_a = L.result()
    rgb = base_rgb * (1 - ink_a[..., None]) + ink_rgb * ink_a[..., None]
    # ink slightly bleeds/feathers on paper
    alpha = base_a
    rgb = T.dilate_rgb(rgb, alpha, 0.5)
    T.save("T_Paper_A.png", np.dstack([rgb, alpha]))
    regions = {}
    for nm, (x0, y0, x1, y1) in REGIONS.items():
        regions[nm] = {"uv": [x0 / N, 1 - y1 / N, x1 / N, 1 - y0 / N], "px_top_left": [x0, y0, x1, y1]}
    regions["book_spread"]["note"] = "left page u in first half, right page in second half; gutter at the centre"
    regions["journal_cover"]["note"] = "front cover; spine band along the left 38 px"
    regions["survey_map"]["note"] = "folded 3x2 panels (crease lines at thirds / half)"
    T.save_json("T_Paper_atlas.json", {
        "texture": "T_Paper_A.png", "size": [N, N],
        "uv_convention": "u0,v0,u1,v1 with v measured from the BOTTOM (Unity/Blender)",
        "alpha": "sheet silhouette (use cutout ~0.5)", "regions": regions})


if __name__ == "__main__":
    make()
