"""Terrain splat set (height in albedo alpha) and the moss overlay.

T_GroundGrass, T_GroundDirt, T_GroundLitter, T_GroundMud: 1024, tile 4 m.
T_Moss: 512, tile 1 m.
"""
from __future__ import annotations

import os
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import texlib as T  # noqa: E402


class WrapCanvas:
    """Supersampled colour + height canvas with wrap-around polygon drawing (painter's order)."""

    def __init__(self, n, ss=2, bg=(0, 0, 0), bg_h=0.0):
        self.n, self.ss = n, ss
        N = n * ss
        self.N = N
        self.col = np.zeros((N, N, 3), np.uint8)
        self.col[:] = (np.asarray(bg) * 255).astype(np.uint8)
        self.h = np.full((N, N), int(bg_h * 255), np.uint8)

    def poly(self, pts, color, height):
        pts = np.asarray(pts, np.float64) * self.ss
        N = self.N
        c = tuple(int(x) for x in (np.clip(color, 0, 1) * 255))
        hv = int(np.clip(height, 0, 1) * 255)
        for oy in (-N, 0, N):
            for ox in (-N, 0, N):
                p = pts + (ox, oy)
                if p[:, 0].max() < 0 or p[:, 0].min() > N or p[:, 1].max() < 0 or p[:, 1].min() > N:
                    continue
                q = np.round(p * 16).astype(np.int32).reshape(-1, 1, 2)
                cv2.fillPoly(self.col, [q], c, cv2.LINE_AA, shift=4)
                cv2.fillPoly(self.h, [q], hv, cv2.LINE_8, shift=4)

    def line(self, pts, color, height, width):
        pts = np.asarray(pts, np.float64) * self.ss
        N = self.N
        c = tuple(int(x) for x in (np.clip(color, 0, 1) * 255))
        hv = int(np.clip(height, 0, 1) * 255)
        wpx = max(1, int(round(width * self.ss)))
        for oy in (-N, 0, N):
            for ox in (-N, 0, N):
                p = pts + (ox, oy)
                if p[:, 0].max() < -20 or p[:, 0].min() > N + 20 or p[:, 1].max() < -20 or p[:, 1].min() > N + 20:
                    continue
                q = np.round(p * 16).astype(np.int32).reshape(-1, 1, 2)
                cv2.polylines(self.col, [q], False, c, wpx, cv2.LINE_AA, shift=4)
                cv2.polylines(self.h, [q], False, hv, wpx, cv2.LINE_8, shift=4)

    def result(self):
        col = T.downsample(self.col.astype(np.float32) / 255.0, self.ss)
        h = T.downsample(self.h.astype(np.float32) / 255.0, self.ss)
        return col.astype(np.float32), h.astype(np.float32)


def _blade(x, y, ang, length, width, bend):
    """Tapered blade polygon split into 3 segments (returns list of quads/tri)."""
    segs = []
    t = np.linspace(0, 1, 4)
    a = ang + bend * t
    px = x + np.concatenate([[0], np.cumsum(np.cos(a[:-1]))]) * length / 3
    py = y + np.concatenate([[0], np.cumsum(np.sin(a[:-1]))]) * length / 3
    w = width * (1 - t) ** 0.8 * 0.5 + 0.15
    nx, ny = -np.sin(a), np.cos(a)
    L = [(px[k] + nx[k] * w[k], py[k] + ny[k] * w[k]) for k in range(4)]
    R = [(px[k] - nx[k] * w[k], py[k] - ny[k] * w[k]) for k in range(4)]
    for k in range(3):
        segs.append([L[k], L[k + 1], R[k + 1], R[k]])
    return segs


def make_grass(n=1024, seed=1201):
    u, v = T.grid(n)
    rng = np.random.default_rng(seed)
    patch = T.fbm(u, v, 3, 3, 4, seed=seed + 1)  # yellow-green vs green patches
    lush = T.fbm(u, v, 6, 6, 3, seed=seed + 2)
    flow = T.fbm(u, v, 2, 2, 3, seed=seed + 3) * np.pi * 1.2 - np.pi / 2  # blade lean direction
    soil = T.ramp(0.5 + 0.5 * T.fbm(u, v, 8, 8, 3, seed=seed + 4),
                  [(0.0, "#2E4418"), (0.5, "#3A5220"), (1.0, "#4A6226")])
    cv = WrapCanvas(n, 2, bg=(0, 0, 0), bg_h=0.0)
    cv.col[:] = (np.repeat(np.repeat(soil, 2, 0), 2, 1) * 255).astype(np.uint8)
    pal_green = [T.hexc(c) for c in ("#3F6A24", "#4F7A2A", "#5E8C2E", "#6E9A35", "#7FA83C")]
    pal_yel = [T.hexc(c) for c in ("#6A8A2C", "#84A23A", "#9DBE4A", "#AFC756", "#C2CF66")]
    count = 42000
    xs = rng.random(count) * n
    ys = rng.random(count) * n
    order = rng.random(count)  # layer (painter's order) -> height
    idx = np.argsort(order)
    for k in idx:
        x, y = xs[k], ys[k]
        ix, iy = int(x) % n, int(y) % n
        layer = order[k]
        ang = flow[iy, ix] + rng.normal(0, 0.7)
        length = rng.uniform(9, 22) * (0.8 + 0.4 * (lush[iy, ix] * 0.5 + 0.5))
        width = rng.uniform(2.6, 4.2)
        bend = rng.normal(0, 0.35)
        yel = np.clip(0.5 + 0.9 * patch[iy, ix] + rng.normal(0, 0.18), 0, 1)
        shade = np.clip(0.15 + 0.85 * layer + rng.normal(0, 0.1), 0, 0.999)
        ci = int(shade * 4.999)
        base_c = pal_green[ci] * (1 - yel) + pal_yel[ci] * yel
        segs = _blade(x, y, ang, length, width, bend)
        for si, sg in enumerate(segs):
            c = base_c * (0.86 + 0.09 * si)  # darker at the root, lighter towards the tip
            hgt = 0.25 + 0.6 * layer + 0.05 * si
            cv.poly(sg, c, hgt)
    col, h = cv.result()
    h = T.blur(h, 0.7)
    col = T.kuwahara(col, 2, q=3)
    h = T.norm01(0.75 * h + 0.25 * (0.5 + 0.5 * lush), 0.5, 99.5)
    nrm = T.height_to_normal(h, 3.0, pre_blur=1.0)
    T.save("T_GroundGrass_A.png", np.dstack([col, h]))
    T.save_normal("T_GroundGrass_N.png", nrm)


def _pebbles(u, v, n, cells, prob, seed, rscale=(0.25, 0.45)):
    """Round-ish pebbles: returns (dome height 0..1, mask, per-pebble id)."""
    wu, wv = T.warp(u, v, 0.35 / cells, cells, cells, seed=seed)
    f1, f2, cid = T.worley(wu, wv, cells, cells, seed=seed + 1, jitter=0.8, size=(n, n))
    rng = np.random.default_rng(seed + 2)
    sel = rng.random(cells * cells) < prob
    r = rng.uniform(*rscale, cells * cells).astype(np.float32) * (n / cells)
    rr = r[cid]
    inside = (f1 < rr) & sel[cid]
    dome = np.where(inside, np.clip(1 - (f1 / rr) ** 2, 0, 1) ** 0.35, 0.0).astype(np.float32)
    mask = T.blur(inside.astype(np.float32), 0.7)
    return dome, mask, cid


def make_dirt(n=1024, seed=1301):
    u, v = T.grid(n)
    wu, wv = T.warp(u, v, 0.03, 4, 4, seed=seed)
    broad = T.fbm(wu, wv, 3, 3, 4, seed=seed + 1)
    mid = T.fbm(wu, wv, 12, 12, 3, seed=seed + 2)
    fine = T.fbm(u, v, 96, 96, 2, seed=seed + 3)
    brush = T.brush_field(n, seed + 4, flow_period=3, length=10, noise_blur=2.0)
    big, bm, bid = _pebbles(u, v, n, 22, 0.16, seed + 5, (0.16, 0.30))
    small, sm, sid = _pebbles(u, v, n, 60, 0.16, seed + 6, (0.14, 0.30))
    grains = T.white(n, seed=seed + 10)
    h = 0.35 + 0.12 * broad + 0.06 * mid + 0.02 * fine + 0.35 * big + 0.18 * small * (1 - bm)
    tone = 0.5 + 0.35 * broad + 0.18 * mid + 0.08 * brush + 0.04 * fine
    tone = T.soft_posterize(T.clamp01(tone), 5, 0.35) * 0.5 + T.clamp01(tone) * 0.5
    col = T.ramp(tone, [(0.0, "#8C6C44"), (0.3, "#A58152"), (0.55, "#B8925E"), (0.8, "#C6A26C"),
                        (1.0, "#D2B27E")])
    # darker compacted / damp patches and pale dusty patches
    col = T.mix(col, "#8A6A46", T.smoothstep(0.2, 0.55, T.fbm(u, v, 4, 4, 3, seed=seed + 7)) * 0.35)
    col = T.mix(col, "#D8BE8E", T.smoothstep(0.3, 0.6, T.fbm(u, v, 5, 5, 3, seed=seed + 8)) * 0.25)
    rng = np.random.default_rng(seed + 9)
    pc = np.stack([T.hexc(c) for c in ("#9C8A6E", "#A8946E", "#8A7A62", "#B09A74", "#968468", "#A48A64")])
    bcol = pc[rng.integers(0, 6, 22 * 22)][bid] * (0.88 + 0.18 * big)[..., None]
    scol = pc[rng.integers(0, 6, 60 * 60)][sid] * (0.88 + 0.18 * small)[..., None]
    col = col * (1 - 0.25 * T.blur(bm, 3) - 0.15 * T.blur(sm, 2))[..., None]  # contact darkening
    # fine grit: tiny darker and lighter grains
    gr = T.blur(grains, 0.5)
    col = T.mix(col, "#7E6444", T.smoothstep(0.80, 0.95, gr) * 0.45)
    col = T.mix(col, "#DCC498", T.smoothstep(0.20, 0.05, gr) * 0.35)
    h = h + 0.03 * (gr - 0.5)
    col = T.mix(col, scol, sm * (1 - bm))
    col = T.mix(col, bcol, bm)
    col = T.kuwahara(col.astype(np.float32), 2, q=3)
    h = T.norm01(T.blur(h, 0.6), 0.3, 99.7)
    nrm = T.height_to_normal(h, 4.0, pre_blur=0.6)
    T.save("T_GroundDirt_A.png", np.dstack([col, h]))
    T.save_normal("T_GroundDirt_N.png", nrm)


def _leaf_poly(x, y, ang, length, width):
    t = np.linspace(-1, 1, 13)
    half = width * 0.5 * np.sin(np.pi * (t + 1) / 2) ** 0.9 * (1 - 0.25 * t)
    pts_l = np.stack([t * length / 2, half], -1)
    pts_r = np.stack([t[::-1] * length / 2, -half[::-1]], -1)
    pts = np.concatenate([pts_l, pts_r], 0)
    ca, sa = np.cos(ang), np.sin(ang)
    rot = np.stack([pts[:, 0] * ca - pts[:, 1] * sa, pts[:, 0] * sa + pts[:, 1] * ca], -1)
    return rot + (x, y)


def make_litter(n=1024, seed=1401):
    u, v = T.grid(n)
    rng = np.random.default_rng(seed)
    soil_t = 0.5 + 0.5 * T.fbm(u, v, 6, 6, 4, seed=seed + 1)
    soil = T.ramp(soil_t, [(0.0, "#2E2418"), (0.4, "#3E3022"), (0.7, "#4A3A28"), (1.0, "#584630")])
    # moss patches first (leaves fall on top of them)
    mn = T.fbm(*T.warp(u, v, 0.04, 4, 4, seed=seed + 2), 4, 4, 5, gain=0.6, seed=seed + 3)
    moss = T.smoothstep(0.12, 0.38, mn)
    f1, f2, _ = T.worley(u, v, 90, 90, seed=seed + 4, jitter=1.0, size=(n, n))
    puff = T.smoothstep(n / 90 * 0.7, 0.0, f1)
    mcol = T.ramp(0.3 + 0.5 * puff + 0.25 * T.fbm(u, v, 20, 20, 2, seed=seed + 5) + 0.2 * moss,
                  [(0.0, "#34481E"), (0.5, "#556E2C"), (1.0, "#748E3C")])
    soil = T.mix(soil, mcol, moss)
    base_h = np.maximum(soil_t * 0.15, moss * (0.3 + 0.2 * puff))
    cv = WrapCanvas(n, 2)
    cv.col[:] = (np.repeat(np.repeat(soil, 2, 0), 2, 1) * 255).astype(np.uint8)
    cv.h[:] = (np.repeat(np.repeat(base_h, 2, 0), 2, 1) * 255).astype(np.uint8)
    # twigs
    for _ in range(140):
        x, y = rng.random(2) * n
        a = rng.uniform(0, 2 * np.pi)
        L = rng.uniform(20, 70)
        k = np.linspace(0, 1, 6)
        aa = a + rng.normal(0, 0.15, 6).cumsum()
        pts = np.stack([x + np.cumsum(np.cos(aa)) * L / 6, y + np.cumsum(np.sin(aa)) * L / 6], -1)
        cv.line(pts, T.hexc("#5A4028") * rng.uniform(0.8, 1.1), 0.3, rng.uniform(1.2, 2.5))
    pal = [T.hexc(c) for c in ("#7A5232", "#8E5A30", "#6E6E36", "#9E7E3C", "#5A3A22", "#7E5028",
                              "#8E6A3E", "#62623A")]
    count = 5600
    order = np.sort(rng.random(count))
    for k in range(count):
        x, y = rng.random(2) * n
        if moss[int(y) % n, int(x) % n] > rng.uniform(0.25, 1.2):
            continue  # fewer leaves on the moss
        a = rng.uniform(0, 2 * np.pi)
        L = rng.uniform(16, 34)
        W = L * rng.uniform(0.38, 0.55)
        c = pal[rng.integers(0, len(pal))] * rng.uniform(0.8, 1.12)
        layer = order[k]
        c = c * (0.75 + 0.3 * layer)
        poly = _leaf_poly(x, y, a, L, W)
        cv.poly(poly, c, 0.25 + 0.6 * layer)
        # midrib
        ca, sa = np.cos(a), np.sin(a)
        cv.line([(x - ca * L * 0.45, y - sa * L * 0.45), (x + ca * L * 0.42, y + sa * L * 0.42)],
                c * 0.72, 0.27 + 0.6 * layer, 0.9)
    col, h = cv.result()
    col = T.kuwahara(col.astype(np.float32), 2, q=3)
    h = T.norm01(T.blur(h, 0.7), 0.5, 99.5)
    nrm = T.height_to_normal(h, 3.5, pre_blur=0.8)
    T.save("T_GroundLitter_A.png", np.dstack([col, h]))
    T.save_normal("T_GroundLitter_N.png", nrm)


def make_mud(n=1024, seed=1501):
    u, v = T.grid(n)
    wu, wv = T.warp(u, v, 0.05, 3, 3, seed=seed)
    broad = T.fbm(wu, wv, 3, 3, 5, gain=0.55, seed=seed + 1)
    ridges = T.fbm(*T.warp(u, v, 0.03, 6, 6, seed=seed + 2), 6, 6, 4, ridged=True, seed=seed + 3)
    fine = T.fbm(u, v, 64, 64, 2, seed=seed + 4)
    h = 0.5 + 0.25 * broad + 0.10 * ridges + 0.01 * fine
    puddle_level = np.percentile(h, 10)
    puddle = T.smoothstep(puddle_level + 0.01, puddle_level - 0.02, h)
    h = np.maximum(h, puddle_level - 0.01)  # puddles are flat
    brush = T.brush_field(n, seed + 5, flow_period=3, length=12, noise_blur=2.0)
    tone = 0.5 + 0.4 * broad + 0.15 * ridges + 0.08 * brush
    col = T.ramp(tone, [(0.0, "#2E2C1E"), (0.3, "#3C3A26"), (0.55, "#4E4A30"), (0.8, "#5E5A3C"),
                        (1.0, "#6E6A48")])
    # wet sheen painted as soft light smears on ridges
    sheen = T.smoothstep(0.55, 0.85, ridges) * T.smoothstep(-0.1, 0.4, T.fbm(u, v, 5, 5, 3, seed=seed + 6))
    col = T.mix(col, "#86846A", sheen * 0.4)
    squish = T.smoothstep(0.6, 0.8, T.fbm(*T.warp(u, v, 0.02, 12, 12, seed=seed + 8), 14, 14, 3,
                                            ridged=True, seed=seed + 9))
    col = T.mix(col, "#34321F", T.blur(squish, 1.5) * 0.2)
    h = h - 0.02 * squish
    # puddles: darker, slightly bluish-green, soft edges, with a pale rim highlight
    puddle = T.blur(puddle, 2.0)
    col = T.mix(col, "#323A30", puddle * 0.7)
    rim = T.smoothstep(0.0, 0.5, puddle) * (1 - T.smoothstep(0.5, 1.0, puddle))
    col = T.mix(col, "#7E8670", rim * 0.4)
    col = T.mix(col, "#56645E", T.smoothstep(0.35, 0.7, T.fbm(u, v, 8, 8, 2, seed=seed + 7)) * puddle * 0.35)
    col = T.kuwahara(col.astype(np.float32), 3, q=3)
    h = T.norm01(h, 0.3, 99.7)
    nrm = T.height_to_normal(h, 5.0, pre_blur=1.0)
    T.save("T_GroundMud_A.png", np.dstack([col, h]))
    T.save_normal("T_GroundMud_N.png", nrm)


def make_moss(n=512, seed=1601):
    """Cushion moss overlay, tile 1 m. Alpha = height (for height-blend onto stone tops)."""
    u, v = T.grid(n)
    wu, wv = T.warp(u, v, 0.02, 6, 6, seed=seed)
    f1, f2, cid = T.worley(wu, wv, 14, 14, seed=seed + 1, jitter=1.0, size=(n, n))
    clump = np.sqrt(np.clip(1 - (f1 / (n / 14 * 0.85)) ** 2, 0, 1))
    g1, g2, gid = T.worley(u, v, 56, 56, seed=seed + 2, jitter=1.0, size=(n, n))
    tuft = np.sqrt(np.clip(1 - (g1 / (n / 56 * 0.8)) ** 2, 0, 1))
    star = T.fbm(u, v, 128, 128, 2, seed=seed + 3)
    broad = T.fbm(u, v, 3, 3, 3, seed=seed + 4)
    h = 0.45 * clump + 0.25 * tuft + 0.06 * star + 0.15 * broad
    h = T.norm01(T.blur(h, 0.6), 0.5, 99.5)
    rng = np.random.default_rng(seed + 5)
    ctone = rng.uniform(-0.12, 0.12, 14 * 14).astype(np.float32)[cid]
    tone = 0.2 + 0.8 * h + ctone + 0.08 * star
    col = T.ramp(tone, [(0.0, "#2F4618"), (0.3, "#45602A"), (0.55, "#6E8A3A"), (0.8, "#8BA04A"),
                        (1.0, "#A8B85A")])
    col = T.kuwahara(col.astype(np.float32), 2, q=3)
    nrm = T.height_to_normal(h, 3.0, pre_blur=0.6)
    T.save("T_Moss_A.png", np.dstack([col, h]))
    T.save_normal("T_Moss_N.png", nrm)


def main():
    make_grass()
    make_dirt()
    make_litter()
    make_mud()
    make_moss()


if __name__ == "__main__":
    main()
