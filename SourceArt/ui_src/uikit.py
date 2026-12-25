"""Ruins of Aster - tiny supersampled vector/SDF drawing kit used by the UI generators.

Everything is drawn at SS x the final resolution (default 4x) as signed-distance fields that are
turned into coverage, composited in premultiplied float RGBA, then downsampled with LANCZOS
(on premultiplied channels, so no dark fringes), un-premultiplied and colour-dilated into the
fully transparent area (no halos when Unity builds mip-maps / bilinear-filters).

Coordinates are always given in FINAL pixel units (float), origin top-left, y down.
Importing this module has no side effects.
"""
import numpy as np
from PIL import Image
from scipy import ndimage
from scipy.spatial import cKDTree

SS = 4


# ----------------------------------------------------------------------------- colours
def hexc(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)], np.float32)


def mix(a, b, t):
    t = np.asarray(t, np.float32)
    return a * (1 - t)[..., None] + b * t[..., None] if t.ndim else a * (1 - t) + b * t


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


# ----------------------------------------------------------------------------- geometry helpers
def resample(pts, step=0.08, closed=False):
    """Densely resample a polyline (N,2) so consecutive points are <= step apart."""
    p = np.asarray(pts, np.float64)
    if closed:
        p = np.vstack([p, p[:1]])
    if len(p) == 1:
        return p
    seg = np.diff(p, axis=0)
    L = np.hypot(seg[:, 0], seg[:, 1])
    out = [p[:1]]
    for a, s, l in zip(p[:-1], seg, L):
        n = max(1, int(np.ceil(l / step)))
        t = (np.arange(1, n + 1) / n)[:, None]
        out.append(a + s * t)
    return np.vstack(out)


def arc_pts(cx, cy, r, a0, a1, n=None):
    """Arc points; angles in degrees, y-down screen space (positive = clockwise on screen)."""
    if n is None:
        n = max(8, int(abs(a1 - a0) / 2))
    a = np.radians(np.linspace(a0, a1, n))
    return np.stack([cx + r * np.cos(a), cy + r * np.sin(a)], 1)


def bezier(p0, p1, p2, p3=None, n=64):
    t = np.linspace(0, 1, n)[:, None]
    p0, p1, p2 = map(np.asarray, (p0, p1, p2))
    if p3 is None:
        return (1 - t) ** 2 * p0 + 2 * (1 - t) * t * p1 + t ** 2 * p2
    p3 = np.asarray(p3)
    return (1 - t) ** 3 * p0 + 3 * (1 - t) ** 2 * t * p1 + 3 * (1 - t) * t ** 2 * p2 + t ** 3 * p3


def rrect_pts(x0, y0, x1, y1, r, n=24):
    r = min(r, (x1 - x0) / 2, (y1 - y0) / 2)
    pts = []
    for cx, cy, a0 in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90),
                       (x0 + r, y0 + r, 180)):
        pts.append(arc_pts(cx, cy, r, a0, a0 + 90, n))
    return np.vstack(pts)


def rotate(pts, deg, about=(0.0, 0.0)):
    a = np.radians(deg)
    c, s = np.cos(a), np.sin(a)
    p = np.asarray(pts, np.float64) - about
    return np.stack([p[:, 0] * c - p[:, 1] * s, p[:, 0] * s + p[:, 1] * c], 1) + about


def translate(pts, dx, dy):
    return np.asarray(pts, np.float64) + (dx, dy)


# ----------------------------------------------------------------------------- canvas
class Canvas:
    """Supersampled canvas. sd* methods return signed distances (final px, negative inside)."""

    def __init__(self, w, h, ss=SS):
        self.w, self.h, self.ss = int(w), int(h), int(ss)
        self.W, self.H = self.w * self.ss, self.h * self.ss
        xs = ((np.arange(self.W) + 0.5) / self.ss).astype(np.float32)
        ys = ((np.arange(self.H) + 0.5) / self.ss).astype(np.float32)
        self.X, self.Y = np.meshgrid(xs, ys)
        self.px = np.zeros((self.H, self.W, 4), np.float32)  # premultiplied RGBA

    # -- SDFs -------------------------------------------------------------------
    def sd_circle(self, cx, cy, r):
        return np.hypot(self.X - cx, self.Y - cy) - r

    def sd_ellipse(self, cx, cy, rx, ry):
        # cheap approximation, exact on axes; fine for soft shapes
        k = np.hypot((self.X - cx) / rx, (self.Y - cy) / ry)
        return (k - 1.0) * min(rx, ry)

    def sd_rrect(self, x0, y0, x1, y1, r):
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        hx, hy = (x1 - x0) / 2, (y1 - y0) / 2
        r = min(r, hx, hy)
        qx = np.abs(self.X - cx) - (hx - r)
        qy = np.abs(self.Y - cy) - (hy - r)
        return np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - r

    def dist_pts(self, samples, maxd=None):
        """Unsigned distance from every grid point to a dense point set (a sampled curve)."""
        tree = cKDTree(np.asarray(samples, np.float64))
        q = np.stack([self.X.ravel(), self.Y.ravel()], 1)
        if maxd is None:
            d, _ = tree.query(q)
        else:
            d, _ = tree.query(q, distance_upper_bound=maxd)
            d = np.minimum(d, maxd)
        return d.reshape(self.X.shape).astype(np.float32)

    def dist_path(self, pts, closed=False, maxd=None):
        return self.dist_pts(resample(pts, 0.25 / self.ss, closed), maxd)

    def inside_poly(self, pts):
        p = np.asarray(pts, np.float64)
        X, Y = self.X, self.Y
        inside = np.zeros(X.shape, bool)
        x0, y0 = p[:, 0].min(), p[:, 1].min()
        x1, y1 = p[:, 0].max(), p[:, 1].max()
        m = (X >= x0 - 1) & (X <= x1 + 1) & (Y >= y0 - 1) & (Y <= y1 + 1)
        iy, ix = np.nonzero(m)
        xs, ys = X[iy, ix].astype(np.float64), Y[iy, ix].astype(np.float64)
        res = np.zeros(xs.shape, bool)
        n = len(p)
        j = n - 1
        for i in range(n):
            xi, yi = p[i]
            xj, yj = p[j]
            cond = (yi > ys) != (yj > ys)
            if cond.any():
                xint = (xj - xi) * (ys - yi) / ((yj - yi) if yj != yi else 1e-12) + xi
                res ^= cond & (xs < xint)
            j = i
        inside[iy, ix] = res
        return inside

    def sd_poly(self, pts, maxd=None):
        d = self.dist_path(pts, closed=True, maxd=maxd)
        return np.where(self.inside_poly(pts), -d, d)

    # -- coverage ----------------------------------------------------------------
    def cov(self, sd, soft=0.0):
        """Coverage of sd<0. soft>0 widens the AA ramp (final px) for blurry shapes."""
        width = max(1.0 / self.ss, soft)
        return np.clip(0.5 - sd / width, 0.0, 1.0).astype(np.float32)

    @staticmethod
    def band(sd, a, b):
        """SDF of the region a <= sd <= b (e.g. an inset line following a shape)."""
        mid, half = (a + b) / 2, (b - a) / 2
        return np.abs(sd - mid) - half

    # -- painting ----------------------------------------------------------------
    def paint(self, cov, color, alpha=1.0):
        a = (cov * alpha).astype(np.float32)
        col = np.asarray(color, np.float32)
        if col.ndim == 1:
            col = col[None, None, :]
        self.px[..., :3] = col * a[..., None] + self.px[..., :3] * (1 - a[..., None])
        self.px[..., 3] = a + self.px[..., 3] * (1 - a)

    def erase(self, cov):
        self.px *= (1 - cov)[..., None]

    def vgrad(self, c0, c1, y0=0, y1=None, ease=None):
        y1 = self.h if y1 is None else y1
        t = np.clip((self.Y - y0) / (y1 - y0), 0, 1)
        if ease:
            t = ease(t)
        return c0[None, None, :] * (1 - t)[..., None] + c1[None, None, :] * t[..., None]

    def radial(self, c0, c1, cx, cy, r):
        t = np.clip(np.hypot(self.X - cx, self.Y - cy) / r, 0, 1)
        return c0[None, None, :] * (1 - t)[..., None] + c1[None, None, :] * t[..., None]

    # -- output ------------------------------------------------------------------
    def downsample(self):
        """-> float premultiplied RGBA (h,w,4) in 0..1"""
        if self.ss == 1:
            return self.px.copy()
        out = np.zeros((self.h, self.w, 4), np.float32)
        for c in range(4):
            im = Image.fromarray(self.px[..., c], "F").resize((self.w, self.h), Image.LANCZOS)
            out[..., c] = np.asarray(im)
        out = np.clip(out, 0, 1)
        out[..., :3] = np.minimum(out[..., :3], out[..., 3:4])
        return out


def finalize(premul, path=None, dilate=True):
    """premultiplied float RGBA -> straight-alpha uint8 RGBA, colour-dilated; optionally saved."""
    a = premul[..., 3]
    rgb = np.where(a[..., None] > 1e-6, premul[..., :3] / np.maximum(a[..., None], 1e-6), 0)
    rgb = np.clip(rgb, 0, 1)
    a8 = np.round(a * 255).astype(np.uint8)
    rgb8 = np.round(rgb * 255).astype(np.uint8)
    if dilate:
        # colour of near-transparent pixels is unreliable (alpha < 8/255 after LANCZOS can
        # un-premultiply to black): give every such pixel the colour of the nearest solid-enough
        # pixel, which also dilates edge colours into the fully transparent area (no dark halos
        # with bilinear filtering / mip-maps).
        weak = a8 < 8
        if weak.any() and (~weak).any():
            idx = ndimage.distance_transform_edt(weak, return_distances=False, return_indices=True)
            rgb8 = np.where(weak[..., None], rgb8[idx[0], idx[1]], rgb8)
    out = np.dstack([rgb8, a8])
    img = Image.fromarray(out, "RGBA")
    if path:
        img.save(path, optimize=True)
    return img


def save_mask(mask_ss, w, h, path, color=(1.0, 1.0, 1.0)):
    """Coverage mask at SS resolution -> single-colour icon PNG (straight alpha)."""
    im = Image.fromarray(mask_ss.astype(np.float32), "F").resize((w, h), Image.LANCZOS)
    a = np.clip(np.asarray(im), 0, 1)
    a8 = np.round(a * 255).astype(np.uint8)
    rgb = np.empty((h, w, 3), np.uint8)
    rgb[...] = np.round(np.asarray(color) * 255).astype(np.uint8)
    img = Image.fromarray(np.dstack([rgb, a8]), "RGBA")
    img.save(path, optimize=True)
    return img


# ----------------------------------------------------------------------------- noise
def value_noise(h, w, cell, seed=0, octaves=3):
    """Smooth value noise in [-1,1] of size (h,w); 'cell' = feature size in px."""
    rng = np.random.default_rng(seed)
    acc = np.zeros((h, w), np.float32)
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        c = max(1.0, cell / (2 ** o))
        gh, gw = int(np.ceil(h / c)) + 3, int(np.ceil(w / c)) + 3
        g = rng.uniform(-1, 1, (gh, gw)).astype(np.float32)
        z = ndimage.zoom(g, (c, c), order=3, mode="wrap")[:h, :w]
        acc += amp * z
        tot += amp
        amp *= 0.5
    return acc / tot


# ----------------------------------------------------------------------------- 9-slice preview
def nine_slice(img, border_lbrt, size, scale=1.0):
    """Render a sprite as Unity's Image.Type.Sliced would (border = l,b,r,t in sprite px).
    'scale' scales the borders (canvas scale / pixelsPerUnitMultiplier)."""
    l, b, r, t = border_lbrt
    W, H = img.size
    tw, th = int(round(size[0])), int(round(size[1]))
    sl, sr, st, sb = [int(round(v * scale)) for v in (l, r, t, b)]
    if sl + sr > tw:  # Unity shrinks borders proportionally
        k = tw / max(1, sl + sr)
        sl, sr = int(sl * k), tw - int(sl * k)
    if st + sb > th:
        k = th / max(1, st + sb)
        st, sb = int(st * k), th - int(st * k)
    xs_src = [0, l, W - r, W]
    ys_src = [0, t, H - b, H]
    xs_dst = [0, sl, tw - sr, tw]
    ys_dst = [0, st, th - sb, th]
    out = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
    for i in range(3):
        for j in range(3):
            sx0, sx1 = xs_src[i], xs_src[i + 1]
            sy0, sy1 = ys_src[j], ys_src[j + 1]
            dx0, dx1 = xs_dst[i], xs_dst[i + 1]
            dy0, dy1 = ys_dst[j], ys_dst[j + 1]
            if dx1 <= dx0 or dy1 <= dy0:
                continue
            if sx1 <= sx0:  # zero-width source strip: sample the boundary column
                sx0, sx1 = max(0, sx0 - 1), min(W, sx0 + 1)
            if sy1 <= sy0:
                sy0, sy1 = max(0, sy0 - 1), min(H, sy0 + 1)
            piece = img.crop((sx0, sy0, sx1, sy1)).resize((dx1 - dx0, dy1 - dy0), Image.BICUBIC)
            out.paste(piece, (dx0, dy0))
    return out


def tint(img, color, alpha=1.0):
    """White icon -> coloured icon (multiplies like a Unity Image colour)."""
    a = np.asarray(img.convert("RGBA")).astype(np.float32) / 255.0
    c = np.asarray(color, np.float32)
    rgb = a[..., :3] * c
    out = np.dstack([rgb, a[..., 3:4] * alpha])
    return Image.fromarray(np.round(np.clip(out, 0, 1) * 255).astype(np.uint8), "RGBA")
