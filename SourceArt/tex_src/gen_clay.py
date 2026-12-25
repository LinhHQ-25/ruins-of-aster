"""Terracotta, terracotta roof tiles and slate shingles."""
from __future__ import annotations

import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import texlib as T  # noqa: E402


def make_terracotta(n=512, seed=901):
    u, v = T.grid(n)
    wu, wv = T.warp(u, v, 0.03, 3, 3, seed=seed)
    broad = T.fbm(wu, wv, 2, 2, 4, seed=seed + 1)
    # faint wheel-throwing lines running along U
    wob = T.fbm(u, v, 2, 2, 2, seed=seed + 2) * 0.02
    throw = np.sin(2 * np.pi * 26 * (v + wob)) * (0.5 + 0.5 * T.fbm(u, v, 3, 2, 2, seed=seed + 3))
    throw += 0.5 * np.sin(2 * np.pi * 61 * (v + wob * 0.5)) * 0.4
    grit = T.fbm(u, v, 96, 96, 2, seed=seed + 4)
    speck = T.white(n, seed=seed + 5)
    brush = T.brush_field(n, seed + 6, flow_period=2, length=10, noise_blur=1.5, angle_range=0.5)
    h = 0.5 + 0.12 * broad + 0.015 * throw + 0.015 * grit
    h = T.norm01(h, 0.2, 99.8)
    tone = 0.5 + 0.35 * broad + 0.08 * brush + 0.025 * throw + 0.04 * grit
    tone = T.soft_posterize(T.clamp01(tone), 5, 0.35) * 0.5 + T.clamp01(tone) * 0.5
    col = T.ramp(tone, [(0.0, "#8E4A2A"), (0.3, "#A45A34"), (0.55, "#B5653A"), (0.8, "#C27448"),
                        (1.0, "#CD8556")])
    # glaze variation: a few slightly darker, richer, smoother patches
    glaze = T.smoothstep(0.15, 0.45, T.fbm(wu, wv, 3, 3, 3, seed=seed + 7))
    col = T.mix(col, col * np.array([0.88, 0.82, 0.78], np.float32), glaze * 0.5)
    # dusty pale bloom
    bloom = T.smoothstep(0.25, 0.6, T.fbm(u, v, 4, 4, 3, seed=seed + 8))
    col = T.mix(col, "#C98E68", bloom * 0.15)
    col *= (1 + 0.06 * (T.blur(speck, 0.6) - 0.5) * 2)[..., None]
    dark_spk = T.smoothstep(0.985, 1.0, speck)
    col = T.mix(col, "#5A2E1A", T.blur(dark_spk, 0.5) * 0.8)
    col = T.kuwahara(col.astype(np.float32), 2, q=3)
    nrm = T.height_to_normal(h, 2.5, pre_blur=0.6)
    T.save("T_Terracotta_A.png", col)
    T.save_normal("T_Terracotta_N.png", nrm)


def _rows(n, nrows, seed, wobble=0.015):
    """Row band coordinates: t = 0 at the up-slope (top) end of a band, 1 at the lip (bottom)."""
    u, v = T.grid(n)
    lipw = T.fbm(u, v, 8, 1, 2, seed=seed) * wobble
    y = v * nrows + lipw * nrows + 0.5  # +0.5: row boundaries sit inside the texture, not on its edge
    j = np.floor(y).astype(np.int64)
    t = (y - j).astype(np.float32)
    return u, v, j % nrows, t


def make_rooftile(n=1024, seed=1001):
    u, v, j, t = _rows(n, 4, seed)
    ncol = 4
    rng = np.random.default_rng(seed + 1)
    # per tile random properties (4x4)
    jit_x = rng.uniform(-0.035, 0.035, (4, ncol)).astype(np.float32)
    wid = rng.uniform(0.92, 1.0, (4, ncol)).astype(np.float32)
    tint = rng.integers(0, 6, (4, ncol))
    lift = rng.uniform(-0.05, 0.05, (4, ncol)).astype(np.float32)
    x = u * ncol
    i = np.floor(x).astype(np.int64) % ncol
    s = x - np.floor(x)
    jx = jit_x[j, i]
    taper = 0.86 + 0.14 * t  # tiles narrower at the up-slope end
    half = 0.5 * 0.86 * wid[j, i] * taper
    dx = (s - 0.5 - jx) / half
    inside = np.abs(dx) < 1.0
    prof = np.sqrt(np.clip(1 - dx * dx, 0, 1))
    # height: convex barrel, rising toward the lip, pan (channel) lower between barrels
    # heights in pixel units (a barrel ~110 px wide stands ~40 px proud)
    h_tile = 14 + 40 * prof * (0.8 + 0.2 * t) + 22 * t + 30 * lift[j, i]
    h_pan = 4 + 14 * t
    edge_soft = T.smoothstep(1.0, 0.90, np.abs(dx))
    h = np.where(inside, h_pan + (h_tile - h_pan) * edge_soft, h_pan)
    # lip: rounded bottom edge
    lip = T.smoothstep(1.0, 0.95, t)
    h = h * (0.8 + 0.2 * lip)
    surf = T.fbm(u, v, 16, 16, 3, seed=seed + 2)
    h += 1.2 * surf
    h = T.blur(h.astype(np.float32), 2.0)

    pal = [T.hexc(c) for c in ("#9E4F35", "#A85A3C", "#8E4630", "#B0643F", "#96503A", "#A44E32")]
    pal = np.stack(pal)
    base = pal[tint[j, i]]
    # channels between barrels use a neutral colour so tints never switch abruptly at tile borders
    base = T.mix(pal.mean(0), base, (inside * T.smoothstep(1.0, 0.85, np.abs(dx))).astype(np.float32))
    broad = T.fbm(u, v, 3, 3, 3, seed=seed + 3)
    brush = T.brush_field(n, seed + 4, flow_period=3, length=10, noise_blur=2.0, angle_range=0.6)
    tone = 1.0 + 0.10 * broad + 0.05 * brush + 0.04 * surf
    col = base * tone[..., None]
    # light catches the crown of the barrel (painterly, view independent): lighter crown
    col = T.mix(col, "#C47A52", (T.smoothstep(0.55, 1.0, prof) * inside * 0.25))
    # worn lighter lip, darker weathering near the tucked up-slope end
    col = T.mix(col, "#C98A62", (T.smoothstep(0.86, 0.98, t) * inside * 0.3))
    col = T.mix(col, "#6E3424", T.smoothstep(0.25, 0.0, t) * 0.45)
    # channels (pans) are darker
    col = T.mix(col, "#6A3020", (1 - edge_soft) * 0.55)
    col = T.mix(col, "#7E3A26", (T.smoothstep(0.5, 0.95, np.abs(dx)) * inside * 0.35))
    # pale lichen spots
    lich = T.smoothstep(0.62, 0.78, T.fbm(u, v, 20, 20, 3, seed=seed + 5)) * \
        T.smoothstep(0.0, 0.4, T.fbm(u, v, 3, 3, 2, seed=seed + 6))
    col = T.mix(col, "#B8A47A", lich * 0.4)
    col = T.kuwahara(col.astype(np.float32), 3, q=3)
    nrm = T.height_to_normal(h, 0.55, pre_blur=0.6)
    T.save("T_RoofTile_A.png", col)
    T.save_normal("T_RoofTile_N.png", nrm)


def make_roofslate(n=1024, seed=1101):
    u, v, j, t = _rows(n, 4, seed, wobble=0.006)
    ncol = 4
    rng = np.random.default_rng(seed + 1)
    x = u * ncol + 0.5 * (j % 2)  # half-slate stagger on alternate rows
    i = np.floor(x).astype(np.int64) % ncol
    s = (x - np.floor(x)).astype(np.float32)
    tint = rng.integers(0, 7, (4, ncol))
    lift = rng.uniform(-0.04, 0.04, (4, ncol)).astype(np.float32)
    tilt = rng.uniform(-0.05, 0.05, (4, ncol)).astype(np.float32)
    gap = 0.012
    # rounded/clipped bottom corners: distance into the slate from its lower corners
    cx = np.minimum(s, 1 - s)
    corner = T.smoothstep(0.0, 0.06, cx + (1 - t) * 0.9 - 0.04)
    inside = (cx > gap) & (corner > 0.02)
    edge = T.smoothstep(gap, gap + 0.012, cx) * corner
    surf = T.fbm(u, v, 6, 24, 4, gain=0.55, seed=seed + 2)  # flaky cleavage along U
    h_sl = 0.3 + 0.55 * t + lift[j, i] + tilt[j, i] * (s - 0.5) + 0.04 * surf
    h = 0.1 + (h_sl - 0.1) * edge
    h = T.blur(h.astype(np.float32), 0.7)
    pal = np.stack([T.hexc(c) for c in ("#6F7F8C", "#657582", "#7A8996", "#5E6B76", "#73808A",
                                        "#6A7784", "#76797E")])
    base = pal[tint[j, i]]
    broad = T.fbm(u, v, 3, 3, 3, seed=seed + 3)
    brush = T.brush_field(n, seed + 4, flow_period=3, length=10, noise_blur=2.0, angle_range=0.6)
    tone = 1.0 + 0.10 * broad + 0.05 * brush + 0.08 * surf
    col = base * tone[..., None]
    col = T.mix(col, "#8E9CA6", T.smoothstep(0.85, 0.98, t) * 0.25 * edge)  # worn lighter lip
    col = T.mix(col, "#3E4850", T.smoothstep(0.22, 0.0, t) * 0.45)  # tucked under the row above
    col = T.mix(col, "#2E363C", (1 - edge) * 0.6)
    # slight moss in a few gaps / along some lips
    gapzone = np.clip((1 - edge) + T.smoothstep(0.15, 0.0, t), 0, 1)
    mn = T.fbm(u, v, 6, 6, 3, seed=seed + 5)
    clump = T.smoothstep(0.55, 0.72, T.fbm(u, v, 40, 40, 2, seed=seed + 6) * 0.5 + 0.5)
    moss = gapzone * T.smoothstep(0.22, 0.40, mn) * (0.5 + 0.5 * clump)
    moss = T.blur(moss, 1.2)
    mcol = T.mix(T.hexc("#5E7A30"), T.hexc("#8BA04A"), clump)
    col = T.mix(col, mcol, np.clip(moss * 1.8, 0, 0.92))
    h = h + 0.05 * moss
    col = T.kuwahara(col.astype(np.float32), 3, q=3)
    nrm = T.height_to_normal(h, 9.0, pre_blur=0.6)
    T.save("T_RoofSlate_A.png", col)
    T.save_normal("T_RoofSlate_N.png", nrm)


def main():
    make_terracotta()
    make_rooftile()
    make_roofslate()


if __name__ == "__main__":
    main()
