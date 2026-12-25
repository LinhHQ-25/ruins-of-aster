"""Sandstone, paving and rock tiling textures (painterly, softly chiselled)."""
from __future__ import annotations

import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import texlib as T  # noqa: E402


def _pits(u, v, n_cells, prob, rmin, rmax, seed, size):
    """Sparse soft round pits: returns depth 0..1 field."""
    f1, _, cid = T.worley(u, v, n_cells, n_cells, seed=seed, jitter=0.8, size=size)
    rng = np.random.default_rng(seed + 1)
    sel = rng.random(n_cells * n_cells) < prob
    rad = rng.uniform(rmin, rmax, n_cells * n_cells).astype(np.float32)
    r = rad[cid]
    d = np.where(sel[cid], T.smoothstep(r, r * 0.2, f1), 0.0)
    return d.astype(np.float32)


def _chips(u, v, n_cells, prob, seed, size):
    """Small angular chips (shallow flat-bottomed scoops)."""
    f1, f2, cid = T.worley(u, v, n_cells, n_cells, seed=seed, jitter=0.9, size=size)
    rng = np.random.default_rng(seed + 3)
    sel = rng.random(n_cells * n_cells) < prob
    cell_px = size[0] / n_cells
    d = np.where(sel[cid], T.smoothstep(cell_px * 0.05, cell_px * 0.18, f2 - f1), 0.0)
    return T.blur(d.astype(np.float32), 1.0)


def stone_base(n, seed, facet_cells=(5, 5), facet_slope=1.0, warp_amt=0.035, flow=3, brush_len=10):
    """Common painterly stone fields."""
    u, v = T.grid(n)
    wu, wv = T.warp(u, v, warp_amt, 4, 4, seed=seed)
    fh, fval, fedge, _ = T.facets(wu, wv, facet_cells[0], facet_cells[1], seed + 1, (n, n), slope=facet_slope,
                                  crease=20.0)
    fh2, fval2, _, _ = T.facets(wu, wv, facet_cells[0] * 3, facet_cells[1] * 3, seed + 2, (n, n), slope=0.5,
                                crease=5.0)
    fh = T.blur(fh, 1.5)
    fh2 = T.blur(fh2, 1.0)
    broad = T.fbm(wu, wv, 3, 3, 4, gain=0.5, seed=seed + 3)
    grain = T.fbm(u, v, 128, 128, 2, gain=0.5, seed=seed + 4)
    speck = T.white(n, seed=seed + 5)
    brush = T.brush_field(n, seed + 6, flow_period=flow, length=brush_len, noise_blur=2.0)
    return dict(u=u, v=v, wu=wu, wv=wv, fh=fh, fval=fval, fedge=fedge, fh2=fh2, fval2=fval2,
                broad=broad, grain=grain, speck=speck, brush=brush)


def painterly_tone(f, w_broad=0.5, w_patch=0.25, levels=4, soft=0.38):
    patch = T.blur(f["fval"], 10)
    t = 0.5 + w_broad * f["broad"] + w_patch * (patch - 0.5)
    t = T.soft_posterize(T.clamp01(t), levels, soft) * 0.6 + T.clamp01(t) * 0.4
    return t


def mottling(u, v, seed, period=12, lo=0.05, hi=0.45):
    m = T.fbm(u, v, period, period, 3, gain=0.55, seed=seed)
    return T.smoothstep(lo, hi, m)


def make_sandstone(n=1024, seed=10):
    f = stone_base(n, seed, (5, 5), 1.2)
    u, v = f["u"], f["v"]
    sw = T.fbm(u, v, 2, 2, 2, seed=seed + 11) * 0.05
    strata = 0.55 * T.fbm(u, v + sw, 2, 24, 3, gain=0.5, seed=seed + 12)
    strata += 0.45 * np.sin(2 * np.pi * 8 * (v + sw)) * (0.5 + 0.5 * T.fbm(u, v, 3, 3, 2, seed=seed + 13))
    pits = _pits(u, v, 28, 0.04, 3.0, 6.5, seed + 14, (n, n))
    pits = np.clip(pits + 0.7 * _pits(u, v, 90, 0.06, 1.2, 2.6, seed + 15, (n, n)), 0, 1)

    h = 0.5 + 0.12 * f["fh"] + 0.04 * f["fh2"] + 0.10 * f["broad"] + 0.03 * strata + 0.012 * f["grain"]
    h += 0.01 * f["brush"]
    h -= 0.10 * pits
    h = T.norm01(h, 0.2, 99.8)

    tone = painterly_tone(f, 0.45, 0.30)
    tone += 0.08 * f["brush"] + 0.035 * strata + 0.05 * f["fh"]
    dark_spots = mottling(u, v, seed + 30, 10)
    light_spots = mottling(u, v, seed + 31, 20, 0.15, 0.5)
    tone += -0.16 * dark_spots + 0.07 * light_spots
    col = T.ramp(tone, [(0.0, "#AA8F6E"), (0.30, "#BDA380"), (0.55, "#CAB18C"),
                        (0.80, "#D6C09A"), (1.0, "#E1CEA8")])
    hue = T.fbm(u, v, 2, 2, 3, seed=seed + 20)
    col = T.mix(col, col * np.array([0.97, 0.99, 1.04], np.float32), T.smoothstep(0.05, 0.5, hue) * 0.8)
    col = T.mix(col, col * np.array([1.03, 0.98, 0.93], np.float32), T.smoothstep(0.05, 0.5, -hue) * 0.8)
    # soft weathering stains: greyer-brown blotches (as on the reference blocks)
    stain = T.smoothstep(0.05, 0.4, T.fbm(*T.warp(u, v, 0.04, 4, 4, seed=seed + 40), 5, 5, 4, gain=0.6,
                                          seed=seed + 41))
    col = T.mix(col, col * np.array([0.84, 0.82, 0.80], np.float32), stain * 0.55)
    col = T.kuwahara(col.astype(np.float32), 3, q=4)
    # crisp details after the painterly pass
    cav = T.clamp01(T.cavity(h, 5) * 5)
    col *= (1.0 + 0.05 * (T.blur(f["speck"], 0.7) - 0.5) * 2 + 0.02 * f["grain"])[..., None]
    col = T.mix(col, "#9E8A6A", T.clamp01(pits * 0.5 + cav * 0.3))
    col = T.mix(col, "#E8D3A8", T.smoothstep(0.72, 0.95, h) * 0.3)
    nrm = T.height_to_normal(h, 5.0, pre_blur=0.6)
    smooth = 0.15 + 0.12 * T.smoothstep(0.5, 0.9, h) - 0.08 * pits
    m = np.stack([np.zeros_like(h), T.clamp01(smooth), h], -1)
    T.save("T_Sandstone_A.png", col)
    T.save_normal("T_Sandstone_N.png", nrm)
    T.save("T_Sandstone_M.png", m)


def make_paving(n=1024, seed=30):
    f = stone_base(n, seed, (3, 3), 0.6, brush_len=14)
    u, v = f["u"], f["v"]
    pits = _pits(u, v, 30, 0.02, 2.5, 6.0, seed + 14, (n, n))
    h = 0.5 + 0.07 * f["fh"] + 0.025 * f["fh2"] + 0.12 * f["broad"] + 0.008 * f["grain"]
    h = np.where(h > 0.56, 0.56 + (h - 0.56) * 0.4, h)  # foot-worn flat tops
    h -= 0.10 * pits
    h = T.norm01(h, 0.2, 99.8)
    tone = painterly_tone(f, 0.45, 0.15, levels=3, soft=0.42)
    tone += 0.04 * f["brush"] + 0.015 * f["grain"] + 0.01 * (f["speck"] - 0.5)
    col = T.ramp(tone, [(0.0, "#BDA683"), (0.35, "#CBB590"), (0.6, "#D5C19C"),
                        (0.85, "#DECBA8"), (1.0, "#E6D6B6")])
    dirt_n = T.fbm(f["wu"], f["wv"], 4, 4, 4, seed=seed + 40)
    dirt = T.smoothstep(0.4, 0.12, h) * 0.5 + T.smoothstep(0.25, 0.65, dirt_n) * 0.35
    col = T.mix(col, "#A69072", T.clamp01(dirt) * 0.45)
    col = T.mix(col, "#ECDFC4", T.smoothstep(0.62, 0.9, h) * 0.2)
    col = T.mix(col, col * 0.93, mottling(u, v, seed + 30, 9) * 0.8)
    col = T.kuwahara(col.astype(np.float32), 3, q=4)
    col *= (1.0 + 0.04 * (T.blur(f["speck"], 0.7) - 0.5) * 2)[..., None]
    col = T.mix(col, "#A08A6C", pits * 0.6)
    nrm = T.height_to_normal(h, 3.5, pre_blur=0.8)
    T.save("T_Paving_A.png", col)
    T.save_normal("T_Paving_N.png", nrm)


def make_rock(n=1024, seed=50):
    """Natural sandstone cliff/boulder, tile 4 m: strata ledges, a few cracks, iron staining."""
    u, v = T.grid(n)
    f = stone_base(n, seed, (4, 8), 1.6, warp_amt=0.025, flow=2, brush_len=12)
    # strata coordinate: irregular horizontal layers (monotonic periodic remap of v)
    wob = T.fbm(u, v, 3, 2, 3, seed=seed + 1) * 0.035
    vv = v + wob
    nl = 8
    remap = vv + 0.035 * np.sin(2 * np.pi * vv * 1 + 1.3) + 0.02 * np.sin(2 * np.pi * vv * 3 + 0.4)
    sc = remap * nl + 0.5
    layer = np.floor(sc)
    fr = (sc - layer).astype(np.float32)
    lid = layer.astype(np.int64) % nl
    rng = np.random.default_rng(seed + 2)
    lay_off = rng.uniform(-1, 1, nl).astype(np.float32)
    lay_depth = rng.uniform(0.4, 1.0, nl).astype(np.float32)
    # ledge: rounded lip at the top of each layer, slope back into a bedding recess below
    ledge = T.smoothstep(0.0, 0.10, fr) * (1.0 - 0.45 * T.smoothstep(0.3, 1.0, fr))
    ledge = T.blur(ledge * lay_depth[lid] + (1 - lay_depth[lid]) * 0.6, 2.0)
    # a few long vertical joints
    f1, f2, cid = T.worley(f["wu"], f["wv"], 4, 2, seed=seed + 4, jitter=0.9, size=(n, n))
    keep = np.random.default_rng(seed + 5).random(8) < 0.6
    joint = T.smoothstep(7.0, 1.0, f2 - f1) * keep[cid]
    joint *= T.smoothstep(-0.2, 0.15, T.fbm(u, v, 3, 3, 2, seed=seed + 6))
    joint = T.blur(joint, 1.2)
    h = 0.45 * ledge + 0.12 * f["fh"] + 0.04 * f["fh2"] + 0.12 * f["broad"] + 0.01 * f["grain"]
    h += 0.01 * f["brush"]
    h -= 0.22 * joint
    h = T.norm01(h, 0.3, 99.7)

    tone = painterly_tone(f, 0.45, 0.30)
    tone += 0.08 * lay_off[lid] + 0.20 * (ledge - 0.5) + 0.06 * f["brush"] + 0.05 * f["fh"]
    tone += 0.025 * f["grain"] + 0.012 * (f["speck"] - 0.5)
    col = T.ramp(tone, [(0.0, "#968470"), (0.3, "#AA977E"), (0.55, "#B9A588"),
                        (0.8, "#C7B495"), (1.0, "#D4C2A2")])
    hue = lay_off[(lid + 3) % nl]
    hue = hue * (0.5 + 0.5 * T.fbm(u, v, 3, 3, 2, seed=seed + 14))
    col = T.mix(col, col * np.array([0.96, 0.99, 1.05], np.float32), T.clamp01(hue)[..., None] * 0.45)
    col = T.mix(col, col * np.array([1.05, 0.98, 0.92], np.float32), T.clamp01(-hue)[..., None] * 0.45)
    st = T.fbm(u, v, 10, 2, 3, seed=seed + 12)
    stain = T.smoothstep(0.2, 0.55, st) * T.smoothstep(0.0, 0.45, T.fbm(u, v, 3, 3, 2, seed=seed + 13))
    stain *= (0.3 + 0.7 * (1 - fr))
    col = T.mix(col, "#B07A50", T.clamp01(stain) * 0.38)
    cav = T.clamp01(T.cavity(h, 6) * 4)
    col = T.mix(col, "#7A6A56", T.clamp01(joint * 0.6 + cav * 0.35))
    col = T.mix(col, "#DCCAA6", T.smoothstep(0.72, 0.95, h) * 0.3)
    col = T.mix(col, col * 0.92, mottling(u, v, seed + 30, 14) * 0.8)
    col = T.kuwahara(col.astype(np.float32), 4, q=4)
    col *= (1.0 + 0.05 * (T.blur(f["speck"], 0.7) - 0.5) * 2)[..., None]
    nrm = T.height_to_normal(h, 7.0, pre_blur=0.8)
    T.save("T_Rock_A.png", col)
    T.save_normal("T_Rock_N.png", nrm)


def main():
    make_sandstone()
    make_paving()
    make_rock()


if __name__ == "__main__":
    main()
