"""Shared helpers for the Ruins of Aster texture generators.

Everything here is pure numpy/scipy/PIL and side-effect free at import time.
Conventions
-----------
* Arrays are (H, W[, C]) float32 in 0..1, row 0 = TOP of the image (= v 1 in Unity/Blender).
* "u, v" helper grids are in 0..1 with v growing DOWN the image (image space); only the
  normal-map encoder cares about the flip (OpenGL: +Y / green = up the image).
* All tiling noise is built from integer periods so every texture wraps seamlessly.
"""
from __future__ import annotations

import json
import os

import numpy as np
from PIL import Image
from scipy import ndimage as nd

OUT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tex")


# ----------------------------------------------------------------------------------- basics
def grid(h, w=None):
    """Pixel-centre coordinates u (across) and v (down) in 0..1."""
    w = w or h
    v, u = np.meshgrid((np.arange(h) + 0.5) / h, (np.arange(w) + 0.5) / w, indexing="ij")
    return u.astype(np.float32), v.astype(np.float32)


def hexc(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)], np.float32)


def lerp(a, b, t):
    return a + (b - a) * t


def clamp01(x):
    return np.clip(x, 0.0, 1.0)


def smoothstep(e0, e1, x):
    t = clamp01((x - e0) / (e1 - e0 + 1e-12))
    return t * t * (3 - 2 * t)


def norm01(x, lo_pct=None, hi_pct=None):
    if lo_pct is None:
        lo, hi = float(x.min()), float(x.max())
    else:
        lo, hi = np.percentile(x, lo_pct), np.percentile(x, hi_pct)
    return clamp01((x - lo) / (hi - lo + 1e-12)).astype(np.float32)


def mix(c0, c1, t):
    """Mix two colours (arrays (...,3) or hex strings) with a scalar field t."""
    if isinstance(c0, str):
        c0 = hexc(c0)
    if isinstance(c1, str):
        c1 = hexc(c1)
    t = np.asarray(t, np.float32)
    if t.ndim and t.shape[-1] != 1:
        t = t[..., None]
    return c0 + (c1 - c0) * t


def ramp(t, stops):
    """Map scalar field t (0..1) through colour stops [(pos, '#hex'), ...]."""
    t = clamp01(np.asarray(t, np.float32))
    pos = np.array([p for p, _ in stops], np.float32)
    cols = np.stack([hexc(c) if isinstance(c, str) else np.asarray(c, np.float32) for _, c in stops])
    out = np.empty(t.shape + (3,), np.float32)
    for ch in range(3):
        out[..., ch] = np.interp(t, pos, cols[:, ch])
    return out


def luminance(rgb):
    return rgb[..., 0] * 0.2126 + rgb[..., 1] * 0.7152 + rgb[..., 2] * 0.0722


def saturate(rgb, amount):
    l = luminance(rgb)[..., None]
    return l + (rgb - l) * amount


def blur(x, sigma, wrap=True):
    mode = "wrap" if wrap else "nearest"
    if x.ndim == 3:
        return nd.gaussian_filter(x, (sigma, sigma, 0), mode=mode)
    return nd.gaussian_filter(x, sigma, mode=mode)


def soft_posterize(x, levels, softness=0.25):
    """Painterly banding: terraces with soft transitions."""
    y = x * levels
    f = np.floor(y)
    fr = y - f
    return ((f + smoothstep(0.5 - softness, 0.5 + softness, fr)) / levels).astype(np.float32)


# ------------------------------------------------------------------------------------ noise
def _fade(t):
    return t * t * t * (t * (t * 6 - 15) + 10)


class Perlin:
    """Periodic 2D gradient noise. Period (px, py) in lattice cells."""

    def __init__(self, px, py, seed):
        rng = np.random.default_rng(seed)
        a = rng.uniform(0, 2 * np.pi, (py, px))
        self.gx = np.cos(a).astype(np.float32)
        self.gy = np.sin(a).astype(np.float32)
        self.px, self.py = px, py

    def __call__(self, x, y):
        x0 = np.floor(x)
        y0 = np.floor(y)
        fx = (x - x0).astype(np.float32)
        fy = (y - y0).astype(np.float32)
        i0 = x0.astype(np.int64) % self.px
        j0 = y0.astype(np.int64) % self.py
        i1 = (i0 + 1) % self.px
        j1 = (j0 + 1) % self.py
        gx, gy = self.gx, self.gy
        n00 = gx[j0, i0] * fx + gy[j0, i0] * fy
        n10 = gx[j0, i1] * (fx - 1) + gy[j0, i1] * fy
        n01 = gx[j1, i0] * fx + gy[j1, i0] * (fy - 1)
        n11 = gx[j1, i1] * (fx - 1) + gy[j1, i1] * (fy - 1)
        uu = _fade(fx)
        vv = _fade(fy)
        return (lerp(lerp(n00, n10, uu), lerp(n01, n11, uu), vv) * 1.41421).astype(np.float32)


def perlin(u, v, px, py=None, seed=0):
    py = py or px
    return Perlin(px, py, seed)(u * px, v * py)


def fbm(u, v, px, py=None, octaves=5, gain=0.5, lac=2, seed=0, ridged=False):
    """Periodic fBm in roughly -1..1. u, v may be warped (must stay periodic)."""
    py = py or px
    total = np.zeros_like(u, dtype=np.float32)
    amp, norm = 1.0, 0.0
    for o in range(octaves):
        n = perlin(u, v, px * lac ** o, py * lac ** o, seed + 101 * o)
        if ridged:
            n = 1.0 - np.abs(n) * 2.0
        total += amp * n
        norm += amp
        amp *= gain
    return (total / norm).astype(np.float32)


def warp(u, v, amount, px, py=None, octaves=3, seed=0):
    """Return periodic domain-warped coordinates."""
    py = py or px
    du = fbm(u, v, px, py, octaves, seed=seed)
    dv = fbm(u, v, px, py, octaves, seed=seed + 7)
    return u + du * amount, v + dv * amount


def worley(u, v, cx, cy=None, seed=0, jitter=1.0, size=None, return_delta=False):
    """Periodic cellular noise.

    Returns F1, F2 (distances in pixels if size=(H, W) else in u-units) and the
    integer id of the nearest feature point.  With return_delta=True also returns
    (id2, dx1, dy1, dx2, dy2): second-nearest id and pixel offsets to both points.
    """
    cy = cy or cx
    rng = np.random.default_rng(seed)
    pts = rng.uniform(0.5 - jitter / 2, 0.5 + jitter / 2, (cy, cx, 2)).astype(np.float32)
    x = u * cx
    y = v * cy
    ix = np.floor(x).astype(np.int64)
    iy = np.floor(y).astype(np.int64)
    if size is None:
        sx, sy = 1.0 / cx, 1.0 / cy
    else:
        sx, sy = size[1] / cx, size[0] / cy
    f1 = np.full(u.shape, 1e9, np.float32)
    f2 = np.full(u.shape, 1e9, np.float32)
    cid = np.zeros(u.shape, np.int64)
    cid2 = np.zeros(u.shape, np.int64)
    dx1 = np.zeros(u.shape, np.float32)
    dy1 = np.zeros(u.shape, np.float32)
    dx2 = np.zeros(u.shape, np.float32)
    dy2 = np.zeros(u.shape, np.float32)
    for dj in (-1, 0, 1):
        for di in (-1, 0, 1):
            ci = (ix + di) % cx
            cj = (iy + dj) % cy
            px_ = ix + di + pts[cj, ci, 0]
            py_ = iy + dj + pts[cj, ci, 1]
            ex = ((x - px_) * sx).astype(np.float32)
            ey = ((y - py_) * sy).astype(np.float32)
            d = np.sqrt(ex ** 2 + ey ** 2)
            idn = cj * cx + ci
            closer = d < f1
            second = (~closer) & (d < f2)
            if return_delta:
                dx2 = np.where(closer, dx1, np.where(second, ex, dx2))
                dy2 = np.where(closer, dy1, np.where(second, ey, dy2))
                dx1 = np.where(closer, ex, dx1)
                dy1 = np.where(closer, ey, dy1)
            cid2 = np.where(closer, cid, np.where(second, idn, cid2))
            f2 = np.where(closer, f1, np.where(second, d, f2))
            cid = np.where(closer, idn, cid)
            f1 = np.where(closer, d, f1)
    if return_delta:
        return f1, f2, cid, cid2, dx1, dy1, dx2, dy2
    return f1, f2, cid


def facets(u, v, cx, cy, seed, size, slope=1.0, jitter=0.9, crease=6.0, offset=0.35):
    """Continuous chiselled facet field: every Voronoi cell is a gently tilted plane and
    neighbouring planes are blended across the boundary (creases, no steps).

    Returns (height, cell_value 0..1 (hard, per cell), edge=F2-F1 px, cell id).
    """
    f1, f2, c1, c2, dx1, dy1, dx2, dy2 = worley(u, v, cx, cy, seed=seed, jitter=jitter, size=size,
                                                 return_delta=True)
    rng = np.random.default_rng(seed + 77)
    n = cx * cy
    a = rng.normal(0, 1, n).astype(np.float32)
    b = rng.normal(0, 1, n).astype(np.float32)
    off = rng.normal(0, 1, n).astype(np.float32)
    val = rng.random(n).astype(np.float32)
    cell_px = 0.5 * (size[0] / cy + size[1] / cx)
    p1 = (a[c1] * dx1 + b[c1] * dy1) / cell_px + off[c1] * offset
    p2 = (a[c2] * dx2 + b[c2] * dy2) / cell_px + off[c2] * offset
    w = 0.5 + 0.5 * smoothstep(0.0, crease, f2 - f1)
    hgt = (p2 + (p1 - p2) * w) * slope
    return hgt.astype(np.float32), val[c1], (f2 - f1).astype(np.float32), c1


def white(h, w=None, seed=0):
    w = w or h
    return np.random.default_rng(seed).random((h, w), dtype=np.float32)


def blue_noise(n, seed=0, iters=3):
    """Approximate blue noise (rank-uniform, high-pass) via repeated FFT high-pass."""
    rng = np.random.default_rng(seed)
    x = rng.random((n, n))
    fy = np.fft.fftfreq(n)[:, None]
    fx = np.fft.fftfreq(n)[None, :]
    r = np.sqrt(fx ** 2 + fy ** 2)
    hp = 1 - np.exp(-(r / 0.18) ** 4)
    for _ in range(iters):
        x = np.real(np.fft.ifft2(np.fft.fft2(x) * hp))
        x = (np.argsort(np.argsort(x.ravel())).reshape(n, n) + 0.5) / (n * n)
    return x.astype(np.float32)


def spectral_noise(h, w, beta=2.0, seed=0, fmin=1):
    """Tileable 1/f^beta noise via FFT."""
    rng = np.random.default_rng(seed)
    fy = np.fft.fftfreq(h)[:, None] * h
    fx = np.fft.fftfreq(w)[None, :] * w
    r = np.sqrt(fx ** 2 + fy ** 2)
    amp = np.where(r >= fmin, 1.0 / np.maximum(r, 1e-6) ** (beta / 2), 0)
    ph = np.exp(2j * np.pi * rng.random((h, w)))
    x = np.real(np.fft.ifft2(amp * ph))
    return (x / (np.abs(x).max() + 1e-9)).astype(np.float32)


# ------------------------------------------------------------------------- painterly tools
def lic(noise, vx, vy, length=12, step=1.0):
    """Line-integral convolution of `noise` along vector field (vx, vy) (pixels, wrap)."""
    h, w = noise.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    acc = noise.copy().astype(np.float32)
    wsum = np.ones_like(acc)
    for sgn in (1.0, -1.0):
        px, py = xx.copy(), yy.copy()
        for i in range(1, length + 1):
            ix = np.mod(px, w)
            iy = np.mod(py, h)
            fx = nd.map_coordinates(vx, [iy, ix], order=1, mode="grid-wrap")
            fy = nd.map_coordinates(vy, [iy, ix], order=1, mode="grid-wrap")
            px = px + sgn * fx * step
            py = py + sgn * fy * step
            wgt = 1.0 - i / (length + 1)
            acc += wgt * nd.map_coordinates(noise, [np.mod(py, h), np.mod(px, w)], order=1, mode="grid-wrap")
            wsum += wgt
    return (acc / wsum).astype(np.float32)


def kuwahara(img, r=4, q=8.0, wrap=True):
    """Smooth generalised Kuwahara (4 quadrants, variance-weighted) - painterly flattening."""
    mode = "wrap" if wrap else "nearest"
    single = img.ndim == 2
    if single:
        img = img[..., None]
    k = r + 1
    off = r // 2
    lum = img.mean(-1)
    m = nd.uniform_filter(img, (k, k, 1), mode=mode)
    ml = nd.uniform_filter(lum, k, mode=mode)
    ml2 = nd.uniform_filter(lum * lum, k, mode=mode)
    var = np.maximum(ml2 - ml * ml, 0)
    acc = np.zeros_like(img)
    wsum = np.zeros(lum.shape, np.float32)
    for sy in (-off, off):
        for sx in (-off, off):
            mm = np.roll(m, (-sy, -sx), (0, 1))
            vv = np.roll(var, (-sy, -sx), (0, 1))
            wgt = 1.0 / (1.0 + vv * 4000.0) ** q
            acc += mm * wgt[..., None]
            wsum += wgt
    out = acc / wsum[..., None]
    return out[..., 0] if single else out


def curvature(h, sigma=1.5, wrap=True):
    """Positive on convex ridges, negative in cavities."""
    mode = "wrap" if wrap else "nearest"
    return (-nd.laplace(nd.gaussian_filter(h, sigma, mode=mode), mode=mode)).astype(np.float32)


def cavity(h, sigma=6, wrap=True):
    """0..1 cavity term: how far a pixel sits below its blurred neighbourhood."""
    mode = "wrap" if wrap else "nearest"
    return (nd.gaussian_filter(h, sigma, mode=mode) - h).astype(np.float32)


# --------------------------------------------------------------------------------- normals
def height_to_normal(h, strength=4.0, wrap=True, pre_blur=0.0):
    """OpenGL normal map (green = +Y = up the image) from height field h.

    strength multiplies the per-pixel slope; height is in arbitrary 0..1 units.
    """
    mode = "wrap" if wrap else "nearest"
    if pre_blur > 0:
        h = nd.gaussian_filter(h, pre_blur, mode=mode)
    if wrap:
        dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5
        dyr = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 0.5
    else:
        dyr, dx = np.gradient(h)
    nx = -dx * strength
    ny = dyr * strength  # rows grow downward, v grows upward
    nz = np.ones_like(h)
    l = np.sqrt(nx * nx + ny * ny + nz * nz)
    return np.stack([nx / l, ny / l, nz / l], -1).astype(np.float32)


def encode_normal(n):
    return clamp01(n * 0.5 + 0.5)


def decode_normal(rgb):
    n = rgb * 2 - 1
    return n / np.linalg.norm(n, axis=-1, keepdims=True)


def blend_normals(n1, n2):
    """Whiteout blend of two tangent normals."""
    n = np.stack([n1[..., 0] + n2[..., 0], n1[..., 1] + n2[..., 1], n1[..., 2] * n2[..., 2]], -1)
    return n / np.linalg.norm(n, axis=-1, keepdims=True)


# ------------------------------------------------------------------------------------- I/O
def out_path(name):
    os.makedirs(OUT_DIR, exist_ok=True)
    return os.path.join(OUT_DIR, name)


def to8(x):
    return (clamp01(x) * 255.0 + 0.5).astype(np.uint8)


def save(name, arr):
    """Save float array (H,W), (H,W,3) or (H,W,4) to tex/<name>."""
    a = to8(arr)
    if a.ndim == 2:
        mode = "L"
    else:
        mode = "RGB" if a.shape[2] == 3 else "RGBA"
    Image.fromarray(a, mode).save(out_path(name), optimize=True)
    return out_path(name)


def save_normal(name, n):
    return save(name, encode_normal(n))


def save_json(name, obj):
    with open(out_path(name), "w") as f:
        json.dump(obj, f, indent=2)


def load(name):
    return np.asarray(Image.open(out_path(name))).astype(np.float32) / 255.0


def dilate_rgb(rgb, alpha, thresh=0.5, iters=None):
    """Push colours of opaque pixels outward into transparent ones (mip-halo protection)."""
    mask = alpha > thresh
    if mask.all():
        return rgb
    idx = nd.distance_transform_edt(~mask, return_distances=False, return_indices=True)
    out = rgb[idx[0], idx[1]]
    # keep original colour where partially transparent edges already have colour
    return np.where(mask[..., None], rgb, out)


def downsample(img, f):
    """Box downsample by integer factor f (antialiasing for supersampled drawings)."""
    h, w = img.shape[:2]
    if img.ndim == 2:
        return img.reshape(h // f, f, w // f, f).mean((1, 3))
    return img.reshape(h // f, f, w // f, f, img.shape[2]).mean((1, 3))


# --------------------------------------------------------------------------- stamping
def stamp(canvas, patch, cx, cy, op="over", alpha=None):
    """Composite a small patch onto a tiling canvas centred at (cx, cy) with wrap.

    canvas: (H,W) or (H,W,C).  patch same channel count.  alpha: (h,w) weights for 'over'.
    op: 'over' | 'max' | 'add'.
    """
    H, W = canvas.shape[:2]
    ph, pw = patch.shape[:2]
    x0 = int(round(cx - pw / 2))
    y0 = int(round(cy - ph / 2))
    ys = (np.arange(ph) + y0) % H
    xs = (np.arange(pw) + x0) % W
    ix = np.ix_(ys, xs)
    region = canvas[ix]
    if op == "over":
        a = alpha if patch.ndim == 2 else alpha[..., None]
        canvas[ix] = region * (1 - a) + patch * a
    elif op == "max":
        canvas[ix] = np.maximum(region, patch)
    elif op == "add":
        canvas[ix] = region + patch
    return canvas


def brush_field(n, seed, flow_period=3, length=10, noise_blur=1.2, angle_bias=0.0, angle_range=np.pi,
                aniso=None):
    """Painterly brush-stroke modulation: LIC of blurred white noise along a smooth periodic flow.

    Returns zero-mean field roughly in -1..1.
    """
    u, v = grid(n)
    ang = fbm(u, v, flow_period, flow_period, 3, seed=seed) * angle_range + angle_bias
    vx = np.cos(ang).astype(np.float32)
    vy = np.sin(ang).astype(np.float32)
    wn = nd.gaussian_filter(white(n, seed=seed + 1), noise_blur, mode="wrap")
    out = lic(wn, vx, vy, length=length)
    out = out - out.mean()
    return (out / (np.abs(out).max() + 1e-9)).astype(np.float32)


def draw_wrap(n, items, ss=2, h=None):
    """Rasterise antialiased strokes/polygons on a tiling canvas (wraps across edges).

    items: list of dicts {'pts': [(x,y)...] in pixels, 'w': width px, 'v': value 0..1,
                          'closed': bool, 'fill': bool}
    Returns float canvas (max-composited).
    """
    import cv2
    h = h or n
    W, H = n * ss, h * ss
    out = np.zeros((h, n), np.float32)
    for it in items:
        layer = np.zeros((H, W), np.uint8)
        pts = np.asarray(it["pts"], np.float64) * ss
        val = int(round(255 * it.get("v", 1.0)))
        for oy in (-H, 0, H):
            for ox in (-W, 0, W):
                p = pts + np.array([ox, oy])
                if p[:, 0].max() < -4 * ss or p[:, 0].min() > W + 4 * ss or p[:, 1].max() < -4 * ss \
                        or p[:, 1].min() > H + 4 * ss:
                    continue
                q = np.round(p * 16).astype(np.int32).reshape(-1, 1, 2)
                if it.get("fill"):
                    cv2.fillPoly(layer, [q], val, cv2.LINE_AA, shift=4)
                else:
                    cv2.polylines(layer, [q], bool(it.get("closed")), val,
                                  max(1, int(round(it.get("w", 1) * ss))), cv2.LINE_AA, shift=4)
        out = np.maximum(out, downsample(layer.astype(np.float32) / 255.0, ss))
    return out


def random_scratches(n, count, seed, len_px=(20, 120), width=(0.6, 1.4), main_angle=None, spread=np.pi,
                     curve=0.15, val=(0.4, 1.0)):
    """Fine scratch lines on a tiling canvas, returns 0..1 depth."""
    rng = np.random.default_rng(seed)
    items = []
    for _ in range(count):
        x, y = rng.random(2) * n
        L = rng.uniform(*len_px)
        a = (main_angle if main_angle is not None else 0.0) + rng.uniform(-spread / 2, spread / 2)
        c = rng.uniform(-curve, curve)
        t = np.linspace(0, 1, 8)
        ang = a + c * (t - 0.5) * 2
        xs = x + np.cumsum(np.cos(ang)) * L / 8
        ys = y + np.cumsum(np.sin(ang)) * L / 8
        items.append(dict(pts=list(zip(xs, ys)), w=rng.uniform(*width), v=rng.uniform(*val)))
    # batch: draw all into one layer per value group for speed
    return draw_wrap_batch(n, items)


def draw_wrap_batch(n, items, ss=2):
    """Like draw_wrap but composites everything in one uint8 layer (max of values)."""
    import cv2
    W = H = n * ss
    layer = np.zeros((H, W), np.uint8)
    for it in items:
        pts = np.asarray(it["pts"], np.float64) * ss
        val = int(round(255 * it.get("v", 1.0)))
        tmp = None
        for oy in (-H, 0, H):
            for ox in (-W, 0, W):
                p = pts + np.array([ox, oy])
                if p[:, 0].max() < -8 * ss or p[:, 0].min() > W + 8 * ss or p[:, 1].max() < -8 * ss \
                        or p[:, 1].min() > H + 8 * ss:
                    continue
                q = np.round(p * 16).astype(np.int32).reshape(-1, 1, 2)
                if tmp is None:
                    tmp = np.zeros_like(layer)
                if it.get("fill"):
                    cv2.fillPoly(tmp, [q], val, cv2.LINE_AA, shift=4)
                else:
                    cv2.polylines(tmp, [q], bool(it.get("closed")), val,
                                  max(1, int(round(it.get("w", 1) * ss))), cv2.LINE_AA, shift=4)
        if tmp is not None:
            np.maximum(layer, tmp, out=layer)
    return downsample(layer.astype(np.float32) / 255.0, ss)
