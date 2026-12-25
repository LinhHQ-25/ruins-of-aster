"""Water normals, foam, utility noise and particle sprites."""
from __future__ import annotations

import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import texlib as T  # noqa: E402


def band_noise(n, fmin, fmax, seed, aniso=(1.0, 1.0)):
    """Tileable band-limited noise (integer frequencies only -> perfect wrap).

    aniso=(ax, ay) scales the frequency axes; ay < ax stretches features along V.
    """
    rng = np.random.default_rng(seed)
    fy = np.fft.fftfreq(n)[:, None] * n
    fx = np.fft.fftfreq(n)[None, :] * n
    r = np.sqrt((fx / aniso[0]) ** 2 + (fy / aniso[1]) ** 2)
    amp = np.exp(-((r - (fmin + fmax) / 2) / ((fmax - fmin) / 2 + 1e-6)) ** 2) * (r > 0)
    amp /= np.maximum(r, 1) ** 0.6
    ph = np.exp(2j * np.pi * rng.random((n, n)))
    x = np.real(np.fft.ifft2(amp * ph))
    return (x / (np.abs(x).max() + 1e-9)).astype(np.float32)


def make_water(n=512, seed=1701):
    u, v = T.grid(n)
    # gentle ripples: a few octaves of band-limited noise, slightly domain-warped
    wu, wv = T.warp(u, v, 0.02, 3, 3, seed=seed)
    h = 0.62 * band_noise(n, 3, 7, seed + 1) + 0.30 * band_noise(n, 8, 15, seed + 2) \
        + 0.08 * band_noise(n, 16, 28, seed + 3)
    # soften crests into rounded "painterly" swells
    from scipy import ndimage as nd
    h = nd.map_coordinates(h, [np.mod(wv * n - 0.5, n), np.mod(wu * n - 0.5, n)], order=1, mode="grid-wrap")
    h = T.norm01(h)
    nrm = T.height_to_normal(h, 11.0, pre_blur=1.2)
    T.save_normal("T_Water_N.png", nrm)

    # flowing channel: features elongated along V (flow direction)
    hf = 0.55 * band_noise(n, 4, 9, seed + 4, aniso=(1.0, 0.25)) \
        + 0.30 * band_noise(n, 10, 20, seed + 5, aniso=(1.0, 0.3)) \
        + 0.08 * band_noise(n, 22, 40, seed + 6, aniso=(1.0, 0.45))
    hf = T.norm01(hf)
    nrm_f = T.height_to_normal(hf, 11.0, pre_blur=1.2)
    T.save_normal("T_WaterFlow_N.png", nrm_f)


def make_foam(n=512, seed=1801):
    u, v = T.grid(n)
    wu, wv = T.warp(u, v, 0.03, 4, 4, seed=seed)
    f1, f2, _ = T.worley(wu, wv, 10, 10, seed=seed + 1, jitter=1.0, size=(n, n))
    g1, g2, _ = T.worley(wu, wv, 26, 26, seed=seed + 2, jitter=1.0, size=(n, n))
    lines = T.smoothstep(12.0, 3.0, f2 - f1)  # bubble-network lines
    fine = T.smoothstep(5.0, 1.0, g2 - g1)
    blob = T.fbm(wu, wv, 4, 4, 4, seed=seed + 3)
    dens = T.smoothstep(-0.25, 0.35, blob)
    a = np.maximum(lines * (0.45 + 0.55 * dens), fine * dens * 0.8)
    a = np.maximum(a, T.smoothstep(0.35, 0.6, blob) * 0.9)  # dense foam patches
    holes = T.smoothstep(2.5, 6.0, g1) * 0.0 + 1.0
    a = T.clamp01(a * holes)
    a = T.blur(a, 0.6)
    rgb = np.ones((n, n, 3), np.float32) * T.hexc("#F4FBF7")
    T.save("T_Foam_A.png", np.dstack([rgb, a]))


def make_noise(n=256, seed=1901):
    u, v = T.grid(n)
    r = T.norm01(T.fbm(u, v, 4, 4, 3, gain=0.5, seed=seed), 0.5, 99.5)
    g = T.norm01(T.fbm(u, v, 16, 16, 4, gain=0.5, seed=seed + 1), 0.5, 99.5)
    f1, _, _ = T.worley(u, v, 8, 8, seed=seed + 2, jitter=1.0, size=(n, n))
    b = T.norm01(f1)
    a = T.blue_noise(n, seed=seed + 3)
    T.save("T_Noise_A.png", np.dstack([r, g, b, a]))


def make_particles():
    # soft round dust mote
    n = 64
    y, x = (np.mgrid[0:n, 0:n] + 0.5) / n * 2 - 1
    rr = np.sqrt(x * x + y * y)
    a = np.clip(1 - rr, 0, 1) ** 2.2
    T.save("T_Dust_A.png", np.dstack([np.ones((n, n, 3)), a]))
    # soft 4-point star sparkle
    core = np.exp(-(rr / 0.16) ** 2)
    glow = np.exp(-(rr / 0.42) ** 2) * 0.35
    ray_w = 0.05
    rays = np.maximum(np.exp(-np.abs(y) / ray_w) * np.clip(1 - np.abs(x), 0, 1) ** 2.0,
                      np.exp(-np.abs(x) / ray_w) * np.clip(1 - np.abs(y), 0, 1) ** 2.0)
    diag = np.maximum(np.exp(-np.abs(x - y) / 0.06) , np.exp(-np.abs(x + y) / 0.06)) * \
        np.clip(1 - rr / 0.6, 0, 1) ** 2 * 0.25
    a = np.clip(core + glow + rays * 0.9 + diag, 0, 1)
    a *= np.clip(1 - rr, 0, 1) ** 0.3  # ensure zero at the border
    T.save("T_Sparkle_A.png", np.dstack([np.ones((n, n, 3)), a]))
    # light-shaft card: soft vertical gradient with faint streaks
    n = 256
    u, v = T.grid(n)
    across = np.sin(np.pi * u) ** 1.6
    along = T.smoothstep(0.0, 0.12, v) * (1 - 0.65 * v) * T.smoothstep(1.0, 0.75, v)
    streak = 0.75 + 0.25 * T.fbm(u, v, 24, 1, 3, seed=11) + 0.12 * T.fbm(u, v, 7, 2, 2, seed=12)
    a = T.clamp01(across * along * streak)
    T.save("T_Beam_A.png", np.dstack([np.ones((n, n, 3)), a]))


def make_rain():
    """T_Rain_A: a round soft drop; the stretched billboard pulls it into a thin streak along the velocity, so the
    texture is radially symmetric and does not depend on which texture axis the renderer stretches.
    T_Splash_A: a tiny ring for drops hitting the ground."""
    n = 32
    y, x = (np.mgrid[0:n, 0:n] + 0.5) / n * 2 - 1
    rr = np.sqrt(x * x + y * y)
    a = np.exp(-(rr / 0.42) ** 2) * np.clip(1 - rr, 0, 1) ** 0.5
    T.save("T_Rain_A.png", np.dstack([np.ones((n, n, 3)), np.clip(a, 0, 1)]))
    n = 64
    y, x = (np.mgrid[0:n, 0:n] + 0.5) / n * 2 - 1
    rr = np.sqrt(x * x + y * y)
    ring = np.exp(-((rr - 0.62) / 0.12) ** 2) + 0.35 * np.exp(-(rr / 0.18) ** 2)
    ring *= np.clip(1 - rr, 0, 1) ** 0.4
    T.save("T_Splash_A.png", np.dstack([np.ones((n, n, 3)), np.clip(ring, 0, 1)]))


def main():
    make_water()
    make_foam()
    make_noise()
    make_particles()
    make_rain()


if __name__ == "__main__":
    main()
