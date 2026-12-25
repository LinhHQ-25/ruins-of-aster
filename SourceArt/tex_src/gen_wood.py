"""Wood grain textures (grain along U). T_Wood and T_WoodDark, tile 1 m."""
from __future__ import annotations

import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import texlib as T  # noqa: E402


def wood_fields(n=1024, seed=0, rings=22, n_knots=2):
    u, v = T.grid(n)
    # long gentle waviness of the grain + finer wobble
    w1 = T.fbm(u, v, 1, 3, 3, gain=0.5, seed=seed) * 0.05
    w2 = T.fbm(u, v, 3, 12, 2, gain=0.5, seed=seed + 1) * 0.008
    r = (v + w1 + w2) * rings
    rng = np.random.default_rng(seed + 2)
    knot_mask = np.zeros_like(u)
    for k in range(n_knots):
        ku, kv = rng.random(2)
        sx = rng.uniform(0.02, 0.04)
        sy = sx * rng.uniform(0.45, 0.65)
        du = ((u - ku + 0.5) % 1.0) - 0.5
        dv = ((v - kv + 0.5) % 1.0) - 0.5
        d2 = (du / sx) ** 2 + (dv / sy) ** 2
        # flow lines bend around the knot (eye shape) - gaussian bump in ring coordinate
        r = r + rng.uniform(1.6, 2.6) * np.exp(-d2 * 0.25) * rng.choice([-1, 1])
        knot_mask = np.maximum(knot_mask, np.exp(-d2 * 1.6))
    fr = r - np.floor(r)
    # ring line profile: sharp latewood line + soft earlywood gradient
    late = T.smoothstep(0.76, 0.95, fr) * (1 - T.smoothstep(0.95, 1.0, fr)) + T.smoothstep(0.05, 0.0, fr)
    early = fr
    # fibres/pores: LIC of noise along U
    noise = T.blur(T.white(n, seed=seed + 3), 0.6)
    rp = r - v * rings  # periodic part of the ring coordinate
    gy = (np.roll(rp, -1, 0) - np.roll(rp, 1, 0)) * 0.5 + rings / n
    gx = (np.roll(rp, -1, 1) - np.roll(rp, 1, 1)) * 0.5
    # tangent of the iso-lines of r (perpendicular to gradient)
    tl = np.sqrt(gx ** 2 + gy ** 2) + 1e-6
    tx, ty = gy / tl, -gx / tl
    fib = T.lic(noise, tx.astype(np.float32), ty.astype(np.float32), length=18)
    fib = (fib - fib.mean()) / (fib.std() + 1e-6)
    streak = T.fbm(u, v, 3, 48, 3, gain=0.55, seed=seed + 4)  # long colour streaks along U
    # cracks along the grain
    cr_n = T.fbm(u, v, 4, 40, 3, gain=0.5, seed=seed + 5)
    cracks = T.smoothstep(0.42, 0.55, cr_n) * T.smoothstep(0.25, 0.5, T.fbm(u, v, 3, 6, 2, seed=seed + 6))
    cracks = T.blur(cracks, 0.6)
    return dict(u=u, v=v, r=r, fr=fr, late=late, early=early, fib=fib, streak=streak, knot=knot_mask,
                cracks=cracks)


def make_wood(name, stops, seed, weather=0.0, grey="#7A6E62", n=1024, crack_amt=1.0):
    f = wood_fields(n, seed)
    tone = 0.55 + 0.22 * (f["early"] - 0.5) - 0.38 * f["late"] + 0.28 * f["streak"] + 0.05 * f["fib"]
    tone -= 0.45 * f["knot"]
    col = T.ramp(tone, stops)
    # knots get a warm dark centre
    col = T.mix(col, T.hexc(stops[0][1]) * 0.85, T.smoothstep(0.35, 0.8, f["knot"]) * 0.7)
    # weathering: grey lift on the raised (earlywood) areas, broad patches
    wpatch = T.smoothstep(-0.2, 0.5, T.fbm(f["u"], f["v"], 2, 12, 3, seed=seed + 9))
    col = T.mix(col, T.hexc(grey), (weather * wpatch * (0.6 + 0.4 * (1 - f["late"])))[..., None])
    col = T.mix(col, T.hexc(stops[0][1]) * 0.7, (f["cracks"] * 0.8 * crack_amt)[..., None])
    col = T.saturate(T.kuwahara(col.astype(np.float32), 2, q=3), 0.92)
    h = 0.6 - 0.18 * f["late"] + 0.05 * f["fib"] * 0.3 + 0.08 * f["streak"] - 0.45 * f["cracks"] * crack_amt
    h += 0.12 * f["knot"]
    h = T.norm01(h, 0.2, 99.8)
    nrm = T.height_to_normal(h, 3.0, pre_blur=0.6)
    T.save(f"T_{name}_A.png", col)
    T.save_normal(f"T_{name}_N.png", nrm)


def main():
    make_wood("Wood", [(0.0, "#3E2312"), (0.3, "#5A341C"), (0.55, "#6E4224"), (0.8, "#80502C"),
                       (1.0, "#93603A")], seed=101, weather=0.12, grey="#8A7563")
    make_wood("WoodDark", [(0.0, "#2A1D14"), (0.3, "#3E2D20"), (0.55, "#4E3B2C"), (0.8, "#5E4A3A"),
                           (1.0, "#6E5C4C")], seed=202, weather=0.45, grey="#7C746A", crack_amt=1.3)


if __name__ == "__main__":
    main()
