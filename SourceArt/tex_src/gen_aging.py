"""Aging overlays for the 'older' look (WP7 shaders), all tiling 1024^2, linear data unless noted.

T_Weather_A (RGBA, linear): world-projected by AsterStone / AsterLit so every wall and block weathers
             continuously across seams.
    R  rain streaks / lime leaching: long vertical smudges (use with world Y up on walls, fade on floors)
    G  lichen and moss blotches: cellular patches with soft, spotty edges
    B  hairline cracks: a sparse network of thin dark lines
    A  grime: low-frequency dirt that settles in the lower parts (multiply by AO/cavity)
T_Plaster_A / _N (sRGB / normal): worn lime plaster, warm off-white, mottled, with stains and fine crazing, tile 2 m.
"""
from __future__ import annotations

import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import texlib as T  # noqa: E402

N = 1024


def weather(seed=7301):
    u, v = T.grid(N)
    # R: streaks - vertical stretch: low x-frequency noise, high y-frequency smear, then line integral down the texture
    base = T.fbm(u, v, 24, 3, octaves=4, seed=seed)
    drops = np.clip((T.fbm(u, v, 40, 6, octaves=3, seed=seed + 1) - 0.25) * 2.0, 0, 1)
    streak = T.norm01(base) * drops
    # smear downward (rows increase downward): exponential accumulation with wrap
    acc = np.zeros_like(streak)
    run = np.zeros(N, np.float32)
    for _ in range(2):
        for r in range(N):
            run = run * 0.985 + streak[r] * 0.05
            acc[r] = run
    R = T.norm01(T.blur(acc, 1.2), 2, 99.5)
    # G: lichen - worley cells, keep a random third, fuzzy spotty edges
    f1, _, _ = T.worley(u, v, 9, seed=seed + 2)
    spots = T.fbm(u, v, 64, octaves=3, seed=seed + 3)
    patch = T.norm01(T.fbm(u, v, 5, octaves=4, seed=seed + 4))
    G = np.clip((patch - 0.48) * 3.2 + spots * 0.35, 0, 1) * np.clip(1.2 - f1 * 1.6, 0, 1)
    G = T.blur(G, 0.8)
    # B: cracks - thin worley borders of a warped domain, broken up
    wu, wv = T.warp(u, v, 0.03, 6, octaves=3, seed=seed + 5)
    a1, a2, _ = T.worley(wu, wv, 7, seed=seed + 6)
    lines = np.clip(1.0 - (a2 - a1) / 0.012, 0, 1) ** 1.5
    keep = np.clip((T.fbm(u, v, 6, octaves=3, seed=seed + 7) + 0.05) * 3.0, 0, 1)
    B = lines * keep
    # A: grime
    A = T.norm01(T.fbm(u, v, 3, octaves=5, seed=seed + 8) * 0.7 + T.fbm(u, v, 16, octaves=3, seed=seed + 9) * 0.3)
    img = np.stack([R, G, B, A], -1).astype(np.float32)
    T.save('T_Weather_A.png', img)


def plaster(seed=7401):
    u, v = T.grid(N)
    mott = T.fbm(u, v, 6, octaves=5, seed=seed)
    fine = T.fbm(u, v, 48, octaves=3, seed=seed + 1)
    h = 0.5 + 0.12 * mott + 0.05 * fine
    # crazing
    b1, b2, _ = T.worley(*T.warp(u, v, 0.02, 10, seed=seed + 2), 18, seed=seed + 3)
    craze = np.clip(1.0 - (b2 - b1) / 0.006, 0, 1) * np.clip(T.fbm(u, v, 5, octaves=2, seed=seed + 4) * 2.5 + 0.3, 0, 1)
    h -= craze * 0.06
    # a few flaked patches where the plaster fell off (shows a darker, rougher base coat)
    flake = np.clip((T.fbm(u, v, 4, octaves=4, seed=seed + 5) - 0.42) * 6.0, 0, 1)
    h -= flake * 0.12
    col = T.ramp(T.norm01(mott), [(0.0, '#D9CFBC'), (0.5, '#E6DDCB'), (1.0, '#EFE8D8')])
    col = T.mix(col, T.hexc('#B8A88C'), flake[..., None] * 0.8)
    stains = np.clip((T.fbm(u, v, 3, octaves=4, seed=seed + 6) - 0.2) * 1.5, 0, 1)
    col = T.mix(col, T.hexc('#9C8B6D'), (stains * 0.35)[..., None])
    col = col * (1.0 - craze[..., None] * 0.35)
    T.save('T_Plaster_A.png', np.clip(col, 0, 1))
    T.save_normal('T_Plaster_N.png', T.height_to_normal(h, strength=3.0))


def main():
    weather()
    plaster()


if __name__ == '__main__':
    main()
