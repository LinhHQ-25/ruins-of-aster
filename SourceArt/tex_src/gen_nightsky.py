"""T_NightSky_A: the Aster night sky, equirectangular 2048 x 1024 (AsterSky.shader layout: u = 0.5 + azimuth/360 with the
azimuth measured clockwise from layout north, v = 0.5 + elevation/180).

Deep blue-black gradient with a faint warm glow on the horizon, the Milky Way as a tilted band with dust lanes, ~3600 field
stars of varied brightness and tint, and the eight Aster constellations (constellations.json) drawn as slightly brighter,
whiter stars so a careful eye can find them; the lines between them are only drawn by the AR / desk views. No moon (the
runtime draws it, it moves with the story). The lower half is a dark, faintly lit haze over the forest.
"""
from __future__ import annotations

import json
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import texlib as T  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tex')
W, H = 2048, 1024


def uv_of(az, el):
    return (0.5 + az / 360.0) % 1.0, 0.5 + el / 180.0


def dirs():
    u = (np.arange(W) + 0.5) / W
    v = (np.arange(H) + 0.5) / H
    U, V = np.meshgrid(u, v)
    az = np.radians((U - 0.5) * 360.0)
    el = np.radians((V - 0.5) * 180.0)
    # layout frame: x east, y north, z up
    x = np.cos(el) * np.sin(az)
    y = np.cos(el) * np.cos(az)
    z = np.sin(el)
    return np.stack([x, y, z], -1), np.degrees(el)


def splat(img, cx, cy, r, col, gain):
    """Additive gaussian star (handles the u wrap)."""
    rad = int(math.ceil(r * 3.0)) + 1
    ys = np.arange(int(cy) - rad, int(cy) + rad + 1)
    xs = np.arange(int(cx) - rad, int(cx) + rad + 1)
    ys = ys[(ys >= 0) & (ys < H)]
    if len(ys) == 0:
        return
    X, Y = np.meshgrid(xs, ys)
    g = np.exp(-((X - cx) ** 2 + (Y - cy) ** 2) / (2 * r * r)) * gain
    img[Y, X % W] += g[..., None] * col[None, None, :]


def main(seed=5101):
    rng = np.random.default_rng(seed)
    d, el = dirs()
    img = np.zeros((H, W, 3), np.float32)
    # ---- gradient (image row 0 = v 0 = nadir in this layout; flipped on save so the zenith is at the top)
    t = np.clip(el / 90.0, 0, 1)
    zen, mid, hor = T.hexc('#050A1C'), T.hexc('#0C1834'), T.hexc('#24324F')
    up = el >= 0
    g = t ** 0.5
    col = hor[None, None, :] * (1 - g[..., None]) + mid[None, None, :] * g[..., None]
    col = col * (1 - t[..., None] ** 2) + zen[None, None, :] * t[..., None] ** 2
    glow = np.exp(-np.clip(el, 0, None) / 5.0)[..., None] * T.hexc('#3A3446')[None, None, :] * 0.55
    img[:] = col + glow
    low = np.clip(-el / 90.0, 0, 1)
    img[~up] = (T.hexc('#141C26')[None, :] * (1 - low[~up, None] ** 0.5) + T.hexc('#06090D')[None, :] * low[~up, None] ** 0.5)
    # ---- Milky Way: great circle tilted 62 deg, pole toward azimuth 300
    pole = np.array([math.sin(math.radians(300)) * math.sin(math.radians(62)), math.cos(math.radians(300)) * math.sin(math.radians(62)),
                     math.cos(math.radians(62))])
    band = np.abs(d @ pole)
    u = (np.arange(W) / W)[None, :].repeat(H, 0)
    v = (np.arange(H) / H)[:, None].repeat(W, 1)
    n1 = T.fbm(u, v, 8, 4, octaves=5, seed=seed + 1)
    n2 = T.fbm(u, v, 24, 12, octaves=4, seed=seed + 2)
    lanes = T.fbm(u, v, 14, 7, octaves=4, seed=seed + 3, ridged=True)
    core = np.exp(-(band / 0.16) ** 2) * (0.55 + 0.45 * n1)
    dust = np.clip(lanes - 0.55, 0, 1) * 1.6 * np.exp(-(band / 0.08) ** 2)
    mw = np.clip(core - dust, 0, None) * (0.8 + 0.4 * n2)
    mw *= np.clip(el / 8.0, 0, 1)
    img += mw[..., None] * T.hexc('#3B4A6E')[None, None, :] * 0.9
    img += (mw ** 2)[..., None] * T.hexc('#9A8E86')[None, None, :] * 0.25
    # ---- field stars (denser along the band), magnitude-like brightness distribution
    n = 3600
    zz = rng.uniform(-0.05, 1.0, n * 3)
    phi = rng.uniform(0, 2 * math.pi, n * 3)
    vec = np.stack([np.sqrt(1 - zz ** 2) * np.sin(phi), np.sqrt(1 - zz ** 2) * np.cos(phi), zz], -1)
    keep = rng.random(n * 3) < (0.28 + 0.9 * np.exp(-(np.abs(vec @ pole) / 0.25) ** 2))
    vec = vec[keep][:n]
    tints = [T.hexc('#FFFFFF'), T.hexc('#CFE0FF'), T.hexc('#FFE6C8'), T.hexc('#FFD2A8'), T.hexc('#E4ECFF')]
    for p in vec:
        az = math.degrees(math.atan2(p[0], p[1])) % 360.0
        e = math.degrees(math.asin(max(-1.0, min(1.0, p[2]))))
        uu, vv = uv_of(az, e)
        mag = rng.pareto(2.2)
        gain = min(2.2, 0.16 + 0.22 * mag) * (0.4 + 0.6 * min(1.0, e / 12.0 + 0.2))
        r = 0.55 + min(1.1, 0.25 * mag)
        splat(img, uu * W, vv * H, r, tints[int(rng.integers(0, len(tints)))], gain)
    # ---- the eight constellations: brighter, whiter, a hint of glow
    sky = json.load(open(os.path.join(OUT, 'constellations.json')))
    for c in sky['constellations']:
        for (az, alt, m) in c['stars']:
            uu, vv = uv_of(az, alt)
            gain = (3.2, 2.3, 1.6)[m]
            splat(img, uu * W, vv * H, (1.35, 1.1, 0.95)[m], T.hexc('#FFF8EC'), gain)
            splat(img, uu * W, vv * H, 4.5, T.hexc('#9FB4FF'), 0.08)
    img = np.clip(img, 0, 1)
    # dither against banding, flip so the zenith is the top row of the PNG
    img += (rng.random(img.shape) - 0.5) / 255.0
    img = img[::-1]
    T.save('T_NightSky_A.png', np.clip(img, 0, 1))


if __name__ == '__main__':
    main()
