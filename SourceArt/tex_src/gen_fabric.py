"""Canvas, rope, leather and generic cloth tiling textures."""
from __future__ import annotations

import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import texlib as T  # noqa: E402


def weave_height(u, v, k, seed, twill=False, slub=0.25):
    """Plain (or 2/2 twill) weave height field with k threads per repeat in each direction."""
    a = u * k
    b = v * k
    ia = np.floor(a).astype(np.int64)
    ib = np.floor(b).astype(np.int64)
    fa = a - ia
    fb = b - ib
    pw = np.sin(np.pi * fa) ** 0.6  # warp thread cross profile (threads run along V)
    pf = np.sin(np.pi * fb) ** 0.6  # weft thread cross profile (threads run along U)
    if twill:
        ph_w = ((ib - ia) % 4) / 4.0
        warp_up = np.cos(2 * np.pi * (ph_w + fb / 4.0 - 0.125))
    else:
        warp_up = np.cos(np.pi * (b - (ia % 2)))
    wh = pw * (0.55 + 0.45 * warp_up)
    fh = pf * (0.55 - 0.45 * warp_up)
    # slubs: thickness variation along each thread
    rng = np.random.default_rng(seed)
    tw = rng.uniform(1 - slub, 1 + slub * 0.5, k).astype(np.float32)
    tf = rng.uniform(1 - slub, 1 + slub * 0.5, k).astype(np.float32)
    sl_w = 1 + slub * T.fbm(u, v, k, 6, 2, seed=seed + 1) * 0.6
    sl_f = 1 + slub * T.fbm(u, v, 6, k, 2, seed=seed + 2) * 0.6
    wh = wh * tw[ia % k] * sl_w
    fh = fh * tf[ib % k] * sl_f
    on_top_warp = wh > fh
    return np.maximum(wh, fh).astype(np.float32), on_top_warp, tw[ia % k], tf[ib % k]


def make_canvas(n=512, seed=501):
    u, v = T.grid(n)
    h, top_w, tw, tf = weave_height(u, v, 128, seed)
    thread_val = np.where(top_w, tw, tf)
    broad = T.fbm(u, v, 3, 3, 4, seed=seed + 3)
    brush = T.brush_field(n, seed + 4, flow_period=2, length=10, noise_blur=2.0)
    tone = 0.55 + 0.25 * broad + 0.08 * brush + 0.10 * (thread_val - 1.0) + 0.06 * (h - 0.6)
    col = T.ramp(tone, [(0.0, "#C9B48A"), (0.35, "#D8C49C"), (0.6, "#E2CFA6"), (0.85, "#EADAB6"),
                        (1.0, "#F0E4C6")])
    # sun-bleached patches
    bleach = T.smoothstep(0.1, 0.5, T.fbm(u, v, 2, 2, 3, seed=seed + 5))
    col = T.mix(col, "#EFE5CC", bleach * 0.45)
    # stains: soft blotches with a slightly darker tide-mark rim
    sn = T.fbm(*T.warp(u, v, 0.05, 3, 3, seed=seed + 6), 4, 4, 4, seed=seed + 7)
    stain = T.smoothstep(0.28, 0.40, sn)
    rim = T.smoothstep(0.24, 0.30, sn) * (1 - T.smoothstep(0.30, 0.36, sn))
    col = T.mix(col, "#D2BA8E", stain * 0.22)
    col = T.mix(col, "#C0A67A", rim * 0.16)
    dirt = T.smoothstep(0.35, 0.7, T.fbm(u, v, 6, 6, 3, seed=seed + 8))
    col = T.mix(col, "#A89270", dirt * 0.18)
    col = T.kuwahara(col.astype(np.float32), 2, q=3)
    col *= (0.94 + 0.06 * h)[..., None]
    nrm = T.height_to_normal(h * 0.6 + 0.1 * broad, 2.2, pre_blur=0.4)
    T.save("T_Canvas_A.png", col)
    T.save_normal("T_Canvas_N.png", nrm)


def make_rope(n=256, seed=601):
    u, v = T.grid(n)
    strands, turns = 3, 3
    phase = strands * v + strands * turns * u
    p = phase - np.floor(phase)
    sid = np.floor(phase).astype(np.int64) % strands
    prof = np.sin(np.pi * p) ** 0.5
    # fibres: LIC along a direction slightly steeper than the strand (counter-twist)
    ang = np.arctan2(-1.0, 3.0 * 0.6)
    noise = T.blur(T.white(n, seed=seed), 0.5)
    fib = T.lic(noise, np.full_like(u, np.cos(ang)), np.full_like(u, np.sin(ang)), length=10)
    fib = (fib - fib.mean()) / (fib.std() + 1e-6)
    hair = T.smoothstep(1.2, 2.2, fib)
    h = 0.75 * prof + 0.06 * fib * prof
    h = T.norm01(h)
    rng = np.random.default_rng(seed + 1)
    s_tone = rng.uniform(-0.06, 0.06, strands).astype(np.float32)
    tone = 0.25 + 0.65 * prof + 0.10 * fib + s_tone[sid] + 0.05 * T.fbm(u, v, 2, 2, 2, seed=seed + 2)
    col = T.ramp(tone, [(0.0, "#4E3C26"), (0.25, "#7A6240"), (0.5, "#9E8458"), (0.75, "#B89A68"),
                        (1.0, "#CDB27E")])
    col = T.mix(col, "#D8C08E", hair * 0.35)
    nrm = T.height_to_normal(h, 3.0, pre_blur=0.4)
    T.save("T_Rope_A.png", col)
    T.save_normal("T_Rope_N.png", nrm)


def make_leather(n=512, seed=701):
    u, v = T.grid(n)
    wu, wv = T.warp(u, v, 0.01, 8, 8, seed=seed)
    f1, f2, cid = T.worley(wu, wv, 80, 80, seed=seed + 1, jitter=1.0, size=(n, n))
    cell = n / 80
    pebble = T.smoothstep(0.0, cell * 0.45, f2 - f1)  # 0 in the grooves between pebbles
    f1b, f2b, _ = T.worley(wu, wv, 18, 18, seed=seed + 2, jitter=1.0, size=(n, n))
    bigcell = T.smoothstep(0.0, n / 18 * 0.25, f2b - f1b)
    creases = T.fbm(*T.warp(u, v, 0.03, 3, 3, seed=seed + 3), 3, 5, 4, ridged=True, seed=seed + 4)
    creases = T.smoothstep(0.72, 0.92, creases)
    broad = T.fbm(u, v, 2, 2, 4, seed=seed + 5)
    h = 0.5 + 0.10 * pebble + 0.08 * bigcell + 0.14 * broad - 0.16 * creases
    h = T.norm01(T.blur(h, 0.6))
    brush = T.brush_field(n, seed + 6, flow_period=2, length=8, noise_blur=2.0)
    tone = 0.5 + 0.35 * broad + 0.10 * brush + 0.12 * (h - 0.5)
    col = T.ramp(tone, [(0.0, "#4A2A18"), (0.3, "#64391F"), (0.55, "#7A4A2C"), (0.8, "#8E5A36"),
                        (1.0, "#A26C44")])
    # worn lighter high points and darker creases
    col = T.mix(col, "#A87850", T.smoothstep(0.7, 0.98, h) * 0.3)
    col = T.mix(col, "#4A2C1A", creases * 0.35)
    col = T.kuwahara(col.astype(np.float32), 2, q=3)
    nrm = T.height_to_normal(h, 2.6, pre_blur=0.5)
    T.save("T_Leather_A.png", col)
    T.save_normal("T_Leather_N.png", nrm)


def make_cloth(n=512, seed=801):
    """Generic neutral fabric (light, low saturation so Unity can tint it)."""
    u, v = T.grid(n)
    h, top_w, tw, tf = weave_height(u, v, 128, seed, twill=True, slub=0.15)
    thread_val = np.where(top_w, tw, tf)
    broad = T.fbm(u, v, 3, 3, 4, seed=seed + 3)
    brush = T.brush_field(n, seed + 4, flow_period=2, length=10, noise_blur=2.0)
    tone = 0.6 + 0.18 * broad + 0.06 * brush + 0.08 * (thread_val - 1.0) + 0.08 * (h - 0.6)
    col = T.ramp(tone, [(0.0, "#BDB8AE"), (0.4, "#CEC9BF"), (0.7, "#DAD5CC"), (1.0, "#E6E2DA")])
    pill = T.smoothstep(0.55, 0.8, T.fbm(u, v, 24, 24, 2, seed=seed + 5))
    col = T.mix(col, "#E9E6DF", pill * 0.25)
    col = T.kuwahara(col.astype(np.float32), 2, q=3)
    col *= (0.95 + 0.05 * h)[..., None]
    nrm = T.height_to_normal(h * 0.6 + 0.08 * broad, 2.0, pre_blur=0.4)
    T.save("T_Cloth_A.png", col)
    T.save_normal("T_Cloth_N.png", nrm)


def main():
    make_canvas()
    make_rope()
    make_leather()
    make_cloth()


if __name__ == "__main__":
    main()
