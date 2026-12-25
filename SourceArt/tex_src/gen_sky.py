"""T_Sky_A: stylized broken-cloud equirectangular sky (light drizzle with the sun breaking through), 2048 x 1024,
seamless horizontally.

Rows 0..511 = upper hemisphere (zenith at the top), row 512 = horizon, lower half = distant forest haze.  Above ~13 deg
a broken stratocumulus deck (grey bellies, pale tops, blue breaks where the sun disc of AsterSky.shader shows) that the
shader drifts slowly; below it soft rain veils, humid haze tuned to the in-game fog colour and three distant forested
ranges wrapped in valley mist.
"""
from __future__ import annotations

import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import texlib as T  # noqa: E402

W, H = 2048, 1024
COVER = 0.40    # cloud threshold: higher = more blue breaks (0.38 was a full overcast)


def sky_gradient():
    yy = (np.arange(H) + 0.5) / H
    elev = (0.5 - yy) * 180.0  # degrees, +90 zenith
    col = np.zeros((H, 3), np.float32)
    up = elev >= 0
    t = np.clip(elev / 90.0, 0, 1)
    # non-linear: horizon colour holds near the horizon then deepens
    g = t ** 0.42
    zen, hor = T.hexc("#4A8AD6"), T.hexc("#A9CDE6")
    col[up] = (hor + (zen - hor) * g[up, None])
    # warm haze right above the horizon
    haze = np.exp(-np.clip(elev, 0, None) / 4.0)
    col[up] = col[up] + (T.hexc("#EDE3CF") - col[up]) * (haze[up, None] * 0.35)
    # lower hemisphere: greenish-blue haze darkening toward the nadir
    tl = np.clip(-elev / 90.0, 0, 1)
    low = T.ramp(tl ** 0.6, [(0.0, "#A8C2BD"), (0.12, "#8DAAA2"), (0.5, "#6F8C80"), (1.0, "#566F64")])
    col[~up] = low[~up]
    # blend across the horizon so there is no hard line (+-4 degrees)
    hz = col[np.argmin(np.abs(elev - 0.6))].copy()
    bl = np.exp(-(np.clip(-elev, 0, None) / 4.0) ** 1.5)[:, None] * (~up)[:, None]
    col = col + (hz - col) * bl
    return np.repeat(col[None], W, 0).transpose(1, 0, 2).copy(), elev


def cloud_field(rng, elev):
    """Summed soft-puff density (periodic in x) for painted cumulus."""
    specs = [(rng.uniform(0, W), rng.uniform(6, 14), rng.uniform(200, 330)) for _ in range(5)]
    specs += [(rng.uniform(0, W), rng.uniform(12, 24), rng.uniform(90, 170)) for _ in range(8)]
    specs += [(rng.uniform(0, W), rng.uniform(22, 32), rng.uniform(80, 130)) for _ in range(4)]
    dens = np.zeros((H, W), np.float32)
    for cx, base_el, width in specs:
        base_y = (0.5 - base_el / 180.0) * H
        height = width * rng.uniform(0.30, 0.45)
        puffs = []
        npuff = max(5, int(width / 16))
        for k in range(npuff):
            t = rng.uniform(0.05, 0.95)
            env = np.sin(np.pi * t) ** 0.7
            r = width * rng.uniform(0.07, 0.12) * (0.6 + 0.7 * env)
            px = cx + (t - 0.5) * width
            py = base_y - r * 0.6 - height * env * rng.uniform(0.2, 0.9)
            puffs.append((px, py, r))
        x0, x1 = int(cx - width) - 80, int(cx + width) + 80
        y0 = max(0, int(min(p[1] - 2 * p[2] for p in puffs)))
        y1 = min(H, int(base_y) + 40)
        xi = np.arange(x0, x1) % W
        xx = np.arange(x0, x1, dtype=np.float32)[None, :]
        yy = np.arange(y0, y1, dtype=np.float32)[:, None]
        d = np.zeros((y1 - y0, x1 - x0), np.float32)
        for px, py, r in puffs:
            d += np.exp(-((xx - px) ** 2 + (yy - py) ** 2) / (r * r))
        d *= T.smoothstep(base_y + 4, base_y - 14, yy)  # flat bottom
        dens[y0:y1, xi] = np.maximum(dens[y0:y1][:, xi], d)
    return dens


def ridge_profile(rng, n_peaks, lo, hi, sharp, crowns, wavy):
    """Periodic silhouette elevation (degrees) per texture column."""
    x = (np.arange(W) + 0.5) / W
    h = np.zeros(W)
    for k in range(1, 5):   # broad swells (integer frequencies keep the seam invisible)
        h += rng.uniform(0.4, 1.0) / k * np.sin(2 * np.pi * (k * x + rng.uniform(0, 1)))
    h = (h - h.min()) / (h.max() - h.min() + 1e-6) * wavy
    for _ in range(n_peaks):  # individual peaks and ridgelines (|sin| gives sharp crests)
        c, w, a = rng.uniform(0, 1), rng.uniform(0.012, 0.05), rng.uniform(0.35, 1.0)
        d = (x - c + 0.5) % 1.0 - 0.5
        h += a * np.exp(-np.abs(d / w) ** sharp)
    h = lo + (h - h.min()) / (h.max() - h.min() + 1e-6) * (hi - lo)
    # fine rocky / forested detail along the crest
    f = 0.0
    for k, amp in ((60, 0.35), (140, 0.18), (330, 0.09)):
        f += amp * np.abs(np.sin(2 * np.pi * (k * x + rng.uniform(0, 1)) + 1.7 * np.sin(2 * np.pi * (k // 7) * x)))
    return h + crowns * f


def paint_ranges(col, elev, rng, mist_boost=1.0):
    """Three distant forested ranges on the horizon, aerial perspective + valley mist (seamless in x)."""
    el = elev[:, None]
    layers = [  # (lo, hi deg, peaks, sharpness, crowns, colour top, colour base, mist)
        (2.5, 13.0, 9, 1.3, 0.35, "#93A6AB", "#AAB9B9", 0.85),    # farthest: pale blue-grey, barely there
        (1.6, 9.0, 12, 1.6, 0.55, "#78908F", "#A0B2AF", 0.70),
        (0.8, 5.2, 16, 2.0, 0.9, "#5A7169", "#94A8A2", 0.55),     # nearest: forested hills, dark blue-green
    ]
    u, v = T.grid(H, W)
    for i, (lo, hi, n, sharp, crowns, ctop, cbase, mist) in enumerate(layers):
        prof = ridge_profile(rng, n, lo, hi, sharp, crowns, 0.6)[None, :]
        cover = T.smoothstep(prof + 0.06, prof - 0.10, el)          # 1 inside the silhouette, soft 1 px rim
        depth = np.clip((prof - el) / np.maximum(prof, 0.5), 0, 1)  # 0 at the crest .. 1 at the horizon
        tex = T.fbm(u, v, 320, 160, 3, seed=900 + i) * 0.5 + 0.5     # forest / rock mottling
        shade = T.mix(ctop, cbase, depth ** 0.7)
        shade = shade * (0.94 + 0.10 * tex[..., None])
        # mist pooling in the valleys: stronger toward the horizon line
        m = mist * T.smoothstep(0.55, 1.0, depth) + 0.25 * mist * np.exp(-np.clip(el, 0, None) / 1.2)
        shade = T.mix(shade, "#AFBFBE", np.clip(m * mist_boost, 0, 1))
        col = T.mix(col, shade, cover * (el > -0.5))
    return col


def overcast(u, v, elev, seed):
    """Soft, low overcast: a broken stratocumulus deck with darker bellies and pale breaks (seamless in x).
    Clouds live above ~13 deg only; below that the sky is haze + distant ranges, so the shader can drift the clouds
    without moving the mountains."""
    el = elev[:, None]
    warp_u = u + 0.035 * T.fbm(u, v, 3, 2, 3, seed=seed + 11)
    base = T.fbm(warp_u, v, 5, 4, 5, gain=0.55, seed=seed + 12) * 0.5 + 0.5          # big cloud masses
    billow = T.fbm(warp_u, v, 22, 14, 4, gain=0.5, seed=seed + 13, ridged=True)       # lumpy undersides
    fine = T.fbm(u, v, 90, 50, 3, seed=seed + 14)
    cover = T.smoothstep(13.0, 24.0, el) * 0.9
    dens = np.clip((base - COVER) * 2.2 + 0.18 * billow + 0.05 * fine, 0, 1) * cover
    dens = T.blur(dens, 1.2, wrap=True)
    # lighting: lit from above, darker bellies; posterized softly for the stylized look
    above = np.roll(dens, 8, axis=0)
    rim = T.clamp01((dens - above) * 3.0)
    shade = 0.62 + 0.3 * rim - 0.22 * T.smoothstep(0.35, 0.9, dens) + 0.06 * fine
    shade = T.soft_posterize(T.clamp01(shade), 5, 0.35) * 0.55 + T.clamp01(shade) * 0.45
    ccol = T.ramp(shade, [(0.0, "#62717C"), (0.35, "#87939E"), (0.65, "#B2BCC2"), (1.0, "#E4E9EB")])
    return ccol, T.smoothstep(0.05, 0.55, dens)


def main(seed=4001):
    rng = np.random.default_rng(seed)
    u, v = T.grid(H, W)
    yy = (np.arange(H) + 0.5) / H
    elev = (0.5 - yy) * 180.0
    el = elev[:, None]
    t = np.clip(elev / 90.0, 0, 1) ** 0.5
    sky = T.mix(np.broadcast_to(T.hexc("#B7C8CC"), (H, W, 3)), "#6788A8", np.broadcast_to(t[:, None], (H, W)))
    low = T.ramp(np.broadcast_to(np.clip(-el / 90.0, 0, 1) ** 0.6, (H, W)),
                 [(0.0, "#A3B5B3"), (0.12, "#869C97"), (0.5, "#687E75"), (1.0, "#4F6259")])
    col = np.where((el >= 0)[..., None], sky, low)
    ccol, d = overcast(u, v, elev, seed)
    col = T.mix(col, ccol, d)
    # drifting rain veils under the deck (very soft vertical streaks)
    veil = T.smoothstep(0.2, 0.8, T.fbm(u, v * 0.15, 16, 2, 3, seed=seed + 20) * 0.5 + 0.5)
    col = T.mix(col, "#9AA8AD", veil * np.exp(-((el - 10.0) / 7.0) ** 2) * 0.16)
    # humid haze: the lowest degrees fade to the in-game fog colour (#A8C2BD at 0.66, 0.76, 0.74 sRGB, a bit greyer now)
    hz = np.exp(-np.clip(el, 0, None) / 6.5) * (el >= 0)
    col = T.mix(col, "#A4B6B3", np.broadcast_to(hz * 0.8, (H, W)))
    col = paint_ranges(col, elev, rng, mist_boost=1.25)
    # the zenith row collapses to one point in the equirect projection: fade the top rows to their mean (no pole dot)
    n = int(H * 0.06)
    w_ = (1.0 - np.arange(n) / n) ** 2
    col[:n] = col[:n] * (1 - w_[:, None, None]) + col[:n].mean(axis=1, keepdims=True) * w_[:, None, None]
    col = col + ((T.white(H, W, seed=seed + 9) + T.white(H, W, seed=seed + 10)) - 1.0)[..., None] / 255.0
    T.save("T_Sky_A.png", col)


if __name__ == "__main__":
    main()
