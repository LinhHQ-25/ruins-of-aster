"""T_Banner_A / T_Banner_N: four hanging banners (256 x 1024 each) side by side in a 1024 atlas.

Banner order (u from left): 0 Aster, 1 Sun, 2 Leaf, 3 Water.  Bottom edge is cut with alpha
(banners 0 and 2 pointed, 1 and 3 swallowtail).  Full banner rects: u in [i/4, (i+1)/4], v in [0, 1].
"""
from __future__ import annotations

import os
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import symbols as S  # noqa: E402
import texlib as T  # noqa: E402

W, H = 256, 1024
EMBLEMS = ["aster", "sun", "leaf", "water"]
SHAPES = ["point", "swallow", "point", "swallow"]


def outline_pts(shape, inset=0.0):
    """Banner silhouette polygon in local px (y down).  inset shrinks it (for trim lines)."""
    top = -50.0
    if shape == "point":
        pts = [(inset, top), (W - inset, top), (W - inset, 905 - inset * 0.4), (W / 2, 1012 - inset * 1.3),
               (inset, 905 - inset * 0.4)]
    else:
        pts = [(inset, top), (W - inset, top), (W - inset, 1012 - inset * 1.3), (W / 2, 912 - inset * 1.3),
               (inset, 1012 - inset * 1.3)]
    return np.array(pts, np.float64)


def poly_mask(pts, closed_fill=True, width=0, ss=4):
    m = np.zeros((H * ss, W * ss), np.uint8)
    q = np.round(np.asarray(pts) * ss * 16).astype(np.int32).reshape(-1, 1, 2)
    if closed_fill:
        cv2.fillPoly(m, [q], 255, cv2.LINE_AA, shift=4)
    else:
        cv2.polylines(m, [q], True, 255, max(1, int(round(width * ss))), cv2.LINE_AA, shift=4)
    return T.downsample(m.astype(np.float32) / 255.0, ss)


def lines_mask(segs, width, ss=4):
    m = np.zeros((H * ss, W * ss), np.uint8)
    for seg in segs:
        q = np.round(np.asarray(seg) * ss * 16).astype(np.int32).reshape(-1, 1, 2)
        cv2.polylines(m, [q], False, 255, max(1, int(round(width * ss))), cv2.LINE_AA, shift=4)
    return T.downsample(m.astype(np.float32) / 255.0, ss)


def banner(idx, seed):
    shape = SHAPES[idx]
    u, v = T.grid(H, W)
    rng = np.random.default_rng(seed)
    alpha = poly_mask(outline_pts(shape))
    # ---- gold embroidery masks
    trim_outer = poly_mask(outline_pts(shape, 9.0), False, 7.0)
    trim_inner = poly_mask(outline_pts(shape, 21.0), False, 2.5)
    top_band = lines_mask([[(9, 40), (W - 9, 40)]], 7.0) + lines_mask([[(21, 54), (W - 21, 54)]], 2.5)
    # sawtooth teeth hanging along the bottom edge (like the reference door banners)
    ol = outline_pts(shape, 9.0)
    teeth = []
    bottom = ol[2:] if shape == "point" else ol[2:]
    edge = [ol[4], ol[3], ol[2]] if shape == "point" else [ol[4], ol[3], ol[2]]
    for a, b in zip(edge[:-1], edge[1:]):
        a, b = np.array(a), np.array(b)
        L = np.linalg.norm(b - a)
        nseg = max(1, int(L / 26))
        d = (b - a) / L
        nrm = np.array([d[1], -d[0]])  # points up/inward
        if nrm[1] > 0:
            nrm = -nrm
        for k in range(nseg):
            p0 = a + d * L * k / nseg
            p1 = a + d * L * (k + 1) / nseg
            pm = (p0 + p1) / 2 + nrm * 13
            teeth.append(np.array([p0, pm, p1]))
    teeth_m = np.zeros_like(alpha)
    for tri in teeth:
        teeth_m = np.maximum(teeth_m, poly_mask(tri))
    # diamonds row under the top band
    diam = np.zeros_like(alpha)
    for k in range(5):
        cx = 36 + k * (W - 72) / 4
        cy = 78
        diam = np.maximum(diam, poly_mask([(cx, cy - 8), (cx + 8, cy), (cx, cy + 8), (cx - 8, cy)]))
    # emblem medallion
    ec = (W / 2, 380)
    sc = 82.0
    ring = S.rasterize([("ring", 0, 0, 1.12, 0.07)], H, W, ec, sc)
    ring2 = S.rasterize([("ring", 0, 0, 1.25, 0.025)], H, W, ec, sc)
    style_ops = {"aster": S.aster("solid", ring=False), "sun": S.sun("solid"),
                 "leaf": S.leaf("solid", w=0.09), "water": S.water("line", w=0.13)}[EMBLEMS[idx]]
    emb = S.rasterize(style_ops, H, W, ec, sc * (0.95 if EMBLEMS[idx] != "aster" else 1.15))
    # small ornament below: three dots + short bar
    orn = np.zeros_like(alpha)
    for k, dx in enumerate((-22, 0, 22)):
        orn = np.maximum(orn, S.rasterize([("disc", 0, 0, 1.0)], H, W, (W / 2 + dx, 600), 5.5))
    orn = np.maximum(orn, lines_mask([[(W / 2 - 50, 625), (W / 2 + 50, 625)]], 2.5))
    orn = np.maximum(orn, lines_mask([[(W / 2 - 50, 575), (W / 2 + 50, 575)]], 2.5))
    gold = T.clamp01(trim_outer + trim_inner + top_band + teeth_m + diam + ring + ring2 + emb + orn)
    gold *= alpha
    # ---- cloth
    broad = T.fbm(u, v * 4, 2, 2, 3, seed=seed + 1)
    folds = 0.5 * np.sin(2 * np.pi * (u * 3 + 0.3 * T.fbm(u, v, 2, 2, 2, seed=seed + 2)))
    fade = T.smoothstep(0.0, 0.9, 1 - v) * 0.0 + T.fbm(u, v, 3, 6, 3, seed=seed + 3)
    tone = 0.5 + 0.18 * broad + 0.10 * folds + 0.12 * fade
    cloth = T.ramp(tone, [(0.0, "#143638"), (0.35, "#1A4244"), (0.55, "#1E4A4C"), (0.8, "#26575A"),
                          (1.0, "#2F6466")])
    # sun-faded upper area & worn edges
    cloth = T.mix(cloth, "#33686A", T.smoothstep(0.35, 0.0, v)[..., None] * 0.25)
    edge_d = np.minimum(u * W, (1 - u) * W)
    cloth = T.mix(cloth, "#2C5F60", T.smoothstep(14, 2, edge_d)[..., None] * 0.35)
    # inner panel slightly richer
    panel = poly_mask(outline_pts(shape, 21.0)) * (v > 54 / H)
    cloth = T.mix(cloth, cloth * np.array([0.92, 1.02, 1.03], np.float32), panel * 0.5)
    # ---- gold thread colour with satin-stitch texture
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    stitch = 0.5 + 0.5 * np.sin((xx + yy) * 2 * np.pi / 3.2)
    gt = 0.55 + 0.25 * T.fbm(u, v, 4, 16, 3, seed=seed + 4) + 0.15 * (stitch - 0.5)
    goldc = T.ramp(gt, [(0.0, "#8E6A2E"), (0.4, "#B48C42"), (0.65, "#C9A04E"), (1.0, "#E3C070")])
    col = T.mix(cloth, goldc, gold)
    # thin dark outline around embroidery (shadow of the raised thread, not directional)
    halo = T.clamp01(T.blur(gold, 1.5, wrap=False) - gold)
    col = T.mix(col, "#0E2828", halo * 0.6)
    # ---- height: weave + raised embroidery
    k = 64
    a = u * k
    b = v * (k * 4)
    weave = 0.5 + 0.25 * np.sin(np.pi * 2 * a) * np.sin(np.pi * 2 * b) + 0.25 * np.sin(np.pi * 2 * (a + b) * 0.5) * 0
    weave = 0.5 + 0.5 * (np.abs(np.sin(np.pi * a)) * 0.5 + np.abs(np.sin(np.pi * b)) * 0.5) - 0.5
    hgt = 0.35 + 0.05 * weave + 0.04 * folds + 0.4 * T.blur(gold, 0.8, wrap=False) * (0.85 + 0.15 * stitch)
    col, alpha, hgt = age(col, alpha, hgt, gold, u, v, seed)
    return col.astype(np.float32), alpha, hgt.astype(np.float32)


def age(col, alpha, hgt, gold, u, v, seed):
    """(bản 9b) Centuries in an abandoned temple: the dye bleached by sun and rain to a dull grey-green (most at the top,
    where the sleeve took the weather), the gold thread dulled to brown ochre and worn off in patches, rain streaks run down
    from the sleeve, mildew blotches, earth and damp wicked up from the hem, the hem frayed and torn into ragged tongues,
    moth holes, threads loose at the side edges. Deterministic per banner."""
    rng = np.random.default_rng(seed + 77)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    n1 = T.fbm(u, v, 3, 6, 4, seed=seed + 11)
    n2 = T.fbm(u, v, 12, 24, 3, seed=seed + 12)
    lum = col.mean(-1, keepdims=True)
    # bleaching: towards a pale grey-olive, strongest under the sleeve and in broad sun patches
    sun = T.clamp01(0.6 + 0.3 * T.smoothstep(0.65, 0.0, v) + 0.2 * n1)
    bleached = T.mix(np.repeat(lum, 3, -1) * 1.2 + 0.05, "#727866", 0.55)
    col = T.mix(col, bleached, sun[..., None] * 0.9)
    col = col * (0.82 + 0.1 * n1[..., None])                     # grime
    # gold: dulled to brown ochre, rubbed away in patches (the cloth shows through, a little darker where thread was)
    worn = T.clamp01(T.smoothstep(0.05, 0.4, n2 + 0.25 * n1 + 0.1))
    dull = T.mix(col, "#7E6B45", 0.55)
    col = T.mix(col, dull, gold[..., None] * 0.7)
    col = T.mix(col, col * 0.82, (gold * (1 - worn))[..., None] * 0.6)
    col = T.mix(col, T.mix(col, "#5B6356", 0.6), (gold * (1 - worn))[..., None] * 0.55)
    # rain streaks running down from the sleeve
    streak = T.clamp01(T.fbm(u * 1.0, v * 0.12, 24, 2, 3, seed=seed + 13) * 1.6 - 0.15)
    streak *= T.smoothstep(1.0, 0.25, v)
    col = col * (1 - 0.28 * streak[..., None]) + np.array([0.03, 0.025, 0.015], np.float32) * streak[..., None]
    # mildew blotches
    mil = T.clamp01((T.fbm(u, v, 5, 20, 4, seed=seed + 14) - 0.28) * 3.0)
    col = T.mix(col, "#1E2A20", mil[..., None] * 0.55)
    # earth and damp wicked up from the hem (a tide line)
    tide = T.smoothstep(0.62, 0.9, v + 0.05 * n1)
    col = T.mix(col, "#3B3426", tide[..., None] * 0.55)
    line = np.exp(-((v + 0.04 * n1 - 0.66) / 0.006) ** 2)
    col = T.mix(col, "#2B271E", line[..., None] * 0.35)
    # ---- the cloth itself giving way
    a = alpha.copy()
    # hem: ragged tongues and frayed threads eaten upward from the bottom edge
    edge_up = np.zeros_like(a)
    for x in range(W):
        col_a = a[:, x]
        idx = np.where(col_a > 0.5)[0]
        if len(idx):
            edge_up[:, x] = (idx.max() - yy[:, x])          # px above the hem in this column
    rag = 34 * (0.5 + 0.5 * T.fbm(u, v * 0.05, 9, 1, 3, seed=seed + 15)) + 10 * (0.5 + 0.5 * T.fbm(u, v * 0.05, 40, 1, 2, seed=seed + 16))
    fray = (edge_up < rag) & (rng.random((H, W)) < 0.97)
    threads = (np.sin(xx * 2.1) > 0.55) & (edge_up < rag + 14) & (edge_up > rag - 4)
    a = np.where(fray & ~threads, 0.0, a)
    # a long tear up from the hem on some banners
    if seed % 3 != 1:
        tx = W * (0.3 + 0.4 * rng.random())
        tear_len = 140 + 90 * rng.random()
        hem = np.array([edge_up[:, int(tx)].argmax()])
        top_y = H * 0.86 - tear_len
        wob = 3 * T.fbm(u, v, 2, 12, 2, seed=seed + 17)
        width = np.clip((yy - top_y) / tear_len, 0, 1) * 9
        a = np.where((np.abs(xx - tx - wob * 2 - (yy - top_y) * 0.06) < width) & (yy > top_y), 0.0, a)
    # moth holes and wear holes
    for k in range(int(3 + rng.integers(0, 4))):
        hx_, hy_ = W * (0.15 + 0.7 * rng.random()), H * (0.15 + 0.7 * rng.random())
        r = 2.5 + 7 * rng.random() ** 2
        d = np.hypot(xx - hx_, yy - hy_) + 3 * T.fbm(u, v, 30, 120, 2, seed=seed + 20 + k)
        a = np.where(d < r, 0.0, a)
        col = T.mix(col, col * 0.7, (T.smoothstep(r + 4, r, d))[..., None] * 0.6)
    # loose threads at the side edges
    side = np.minimum(xx, W - 1 - xx)
    a = np.where((side < 4) & (T.fbm(u, v, 2, 160, 2, seed=seed + 21) > 0.15), 0.0, a)
    col = T.mix(col, col * 0.75, T.smoothstep(14, 3, side)[..., None] * 0.5)
    hgt = hgt + 0.03 * n2
    return T.clamp01(col), a.astype(np.float32), hgt


def main():
    cols, alphas, hs = [], [], []
    for i in range(4):
        c, a, h = banner(i, 2100 + 17 * i)
        cols.append(c)
        alphas.append(a)
        hs.append(h)
    col = np.concatenate(cols, 1)
    alpha = np.concatenate(alphas, 1)
    hgt = np.concatenate(hs, 1)
    col = T.dilate_rgb(col, alpha, 0.5)
    nrm = T.height_to_normal(hgt, 3.0, wrap=False, pre_blur=0.5)
    T.save("T_Banner_A.png", np.dstack([col, alpha]))
    T.save_normal("T_Banner_N.png", nrm)
    T.save_json("T_Banner_atlas.json", {
        "texture": "T_Banner_A/N.png", "size": [1024, 1024],
        "uv_convention": "u0,v0,u1,v1 with v measured from the BOTTOM",
        "banners": {name: {"index": i, "uv": [i / 4, 0.0, (i + 1) / 4, 1.0], "bottom": SHAPES[i]}
                    for i, name in enumerate(EMBLEMS)},
        "note": "alpha-cutout bottom edge; top 5% is the hanging sleeve band (gold line at v~0.96)"})


if __name__ == "__main__":
    main()
