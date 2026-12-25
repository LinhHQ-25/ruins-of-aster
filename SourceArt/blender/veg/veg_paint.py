"""Small numpy 'painter' used to generate the painterly vegetation textures.

All colours are sRGB floats 0..1 (painting happens in display space, which is
what a painter would do).  Shapes are composited premultiplied, together with a
tangent-space normal buffer so albedo and normal map stay in sync.
No bpy dependency; no side effects at import.
"""
import math
import numpy as np
from PIL import Image
from scipy import ndimage


def hexc(h):
    h = h.lstrip('#')
    return np.array([int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)], np.float32)


def mix(a, b, t):
    return a + (b - a) * t


def jitter(col, rng, v=0.06, h=0.04):
    """Random value/hue-ish jitter of an sRGB colour."""
    c = np.array(col, np.float32) * (1.0 + rng.uniform(-v, v))
    # cheap hue shift: move toward yellow-green or blue-green
    s = rng.uniform(-h, h)
    c = c + np.array([s, 0.3 * abs(s), -s], np.float32)
    return np.clip(c, 0, 1)


class Canvas:
    def __init__(self, w, h, bg=None):
        self.w, self.h = w, h
        self.rgb = np.zeros((h, w, 3), np.float32)   # premultiplied
        self.a = np.zeros((h, w), np.float32)
        self.n = np.zeros((h, w, 3), np.float32)     # premultiplied normal (img x right, y down, z out)
        if bg is not None:
            self.rgb[:] = bg
            self.a[:] = 1.0
            self.n[:] = (0, 0, 1)

    # ------------------------------------------------------------------
    def shape(self, base, ang, L, W, hw_fn, col, *, tip_col=None, tip_pow=2.0,
              bend=0.0, light=(-0.35, -1.0), side_amt=0.10, edge_dark=0.14,
              edge_px=2.0, rib=0.10, rib_px=1.0, rib_end=0.85, dome=0.55,
              veins=0, vein_amt=0.08, alpha=1.0, base_dark=0.12, noise=0.0,
              rng=None, lobes=0, lobe_amt=0.0, curl=0.0):
        """Draw a leaf/blade-like shape.

        base  : (x, y) pixel position of the leaf base
        ang   : direction from base to tip (radians, image coordinates, y down)
        L, W  : length and max width in px
        hw_fn : u(0..1) -> relative half width (0..1)
        bend  : lateral bend of the axis (fraction of L at the tip)
        """
        ca, sa = math.cos(ang), math.sin(ang)
        bx, by = base
        tx, ty = bx + ca * L, by + sa * L
        pad = W * 0.6 + abs(bend) * L + 3
        x0 = int(max(0, math.floor(min(bx, tx) - pad)))
        x1 = int(min(self.w, math.ceil(max(bx, tx) + pad)))
        y0 = int(max(0, math.floor(min(by, ty) - pad)))
        y1 = int(min(self.h, math.ceil(max(by, ty) + pad)))
        if x1 <= x0 or y1 <= y0:
            return
        X, Y = np.meshgrid(np.arange(x0, x1, dtype=np.float32) + 0.5,
                           np.arange(y0, y1, dtype=np.float32) + 0.5)
        dx, dy = X - bx, Y - by
        u = (dx * ca + dy * sa) / L
        v = (-dx * sa + dy * ca)
        uc = np.clip(u, 0.0, 1.0)
        v = v - bend * L * uc * uc
        hw = 0.5 * W * np.clip(hw_fn(uc), 0.0, 1.0)
        if lobes:
            hw = hw * (1.0 - lobe_amt * np.abs(np.sin(uc * math.pi * lobes)) ** 0.6)
        d = np.abs(v) - hw
        du = np.maximum(-u, u - 1.0) * L
        d = np.maximum(d, du)
        cov = np.clip(0.5 - d, 0.0, 1.0) * alpha
        if not np.any(cov > 0):
            return
        t = v / np.maximum(hw, 0.5)
        t = np.clip(t, -1, 1)
        # which half faces the light?
        px_, py_ = -sa, ca           # +v direction in image space
        lx, ly = light
        ln = math.hypot(lx, ly)
        upper_sign = 1.0 if (px_ * lx + py_ * ly) / ln > 0 else -1.0
        side = np.tanh(t * upper_sign * 3.0)
        c = np.empty(u.shape + (3,), np.float32)
        col = np.asarray(col, np.float32)
        if tip_col is not None:
            k = (uc ** tip_pow)[..., None]
            c[:] = col * (1 - k) + np.asarray(tip_col, np.float32) * k
        else:
            c[:] = col
        shade = 1.0 + side_amt * side
        shade *= 1.0 - base_dark * (1.0 - uc) ** 2
        shade *= 1.0 - edge_dark * np.clip(1.0 + d / edge_px, 0, 1)
        if rib > 0:
            r = np.exp(-(v / rib_px) ** 2) * (uc > 0.03) * (uc < rib_end)
            shade *= 1.0 + rib * r
        if veins:
            s = uc * veins - np.abs(t) * 0.55
            fr = s - np.round(s)
            vw = 0.9 / max(L / veins, 1.0)
            vv = np.exp(-(fr / max(vw * 1.6, 0.02)) ** 2) * (np.abs(t) < 0.85) * (uc > 0.08) * (uc < 0.9)
            shade *= 1.0 + vein_amt * vv
        if noise > 0 and rng is not None:
            shade *= 1.0 + noise * rng.standard_normal(u.shape).astype(np.float32)
        c *= shade[..., None]
        c = np.clip(c, 0, 1)
        # normal: dome across + slight arch along + curl
        n_perp = dome * t + curl * t * t * np.sign(t)
        n_along = -0.18 * (uc - 0.5)
        nx = n_perp * px_ + n_along * ca
        ny = n_perp * py_ + n_along * sa
        nz = np.ones_like(nx)
        inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz)
        nrm = np.stack([nx * inv, ny * inv, nz * inv], -1)
        a = cov[..., None]
        sl = (slice(y0, y1), slice(x0, x1))
        self.rgb[sl] = self.rgb[sl] * (1 - a) + c * a
        self.n[sl] = self.n[sl] * (1 - a) + nrm * a
        self.a[sl] = self.a[sl] * (1 - cov) + cov

    def line(self, pts, w0, w1, col, col1=None, dome=0.5, alpha=1.0):
        """Tapered polyline stroke (stems, twigs). pts in px."""
        pts = np.asarray(pts, np.float32)
        seg_len = np.linalg.norm(np.diff(pts, axis=0), axis=1)
        total = float(seg_len.sum()) + 1e-6
        acc = 0.0
        for i in range(len(pts) - 1):
            a0 = acc / total
            acc += seg_len[i]
            a1 = acc / total
            p, q = pts[i], pts[i + 1]
            L = float(seg_len[i])
            if L < 0.5:
                continue
            ang = math.atan2(q[1] - p[1], q[0] - p[0])
            wa, wb = mix(w0, w1, a0), mix(w0, w1, a1)
            ca_ = col if col1 is None else mix(np.asarray(col), np.asarray(col1), a0)
            cb_ = col if col1 is None else mix(np.asarray(col), np.asarray(col1), a1)
            Wm = max(wa, wb)
            # extend a bit past both ends for round joints
            ext = Wm * 0.5
            base = (p[0] - math.cos(ang) * ext, p[1] - math.sin(ang) * ext)
            LL = L + 2 * ext
            ra, rb = wa / Wm, wb / Wm
            self.shape(base, ang, LL, Wm,
                       (lambda uu, ra=ra, rb=rb: ra + (rb - ra) * uu),
                       ca_, tip_col=cb_, tip_pow=1.0, rib=0, side_amt=0.12,
                       edge_dark=0.25, edge_px=1.2, base_dark=0, dome=dome, alpha=alpha)

    def blob(self, cx, cy, r, col, alpha=1.0, soft=1.0, dome=0.6, shade_top=0.12, light=(-0.35, -1.0)):
        """Soft disc (flower centres, spots)."""
        x0, x1 = int(max(0, cx - r - 2)), int(min(self.w, cx + r + 3))
        y0, y1 = int(max(0, cy - r - 2)), int(min(self.h, cy + r + 3))
        if x1 <= x0 or y1 <= y0:
            return
        X, Y = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5)
        dx, dy = (X - cx) / r, (Y - cy) / r
        d = np.sqrt(dx * dx + dy * dy)
        cov = np.clip((1 - d) * r / soft + 0.5, 0, 1) * alpha
        lx, ly = light
        ln = math.hypot(lx, ly)
        sh = 1 + shade_top * (-(dx * lx + dy * ly) / ln) * -1
        c = np.clip(np.asarray(col)[None, None, :] * sh[..., None], 0, 1)
        nx, ny = dx * dome, dy * dome
        nz = np.ones_like(nx)
        inv = 1 / np.sqrt(nx * nx + ny * ny + 1)
        nrm = np.stack([nx * inv, ny * inv, nz * inv], -1)
        a = cov[..., None]
        sl = (slice(y0, y1), slice(x0, x1))
        self.rgb[sl] = self.rgb[sl] * (1 - a) + c * a
        self.n[sl] = self.n[sl] * (1 - a) + nrm * a
        self.a[sl] = self.a[sl] * (1 - cov) + cov

    # ------------------------------------------------------------------
    def straight(self, thresh=0.55):
        """Un-premultiply and dilate colours/normals outward from solid pixels."""
        a = self.a
        rgb = np.where(a[..., None] > 1e-4, self.rgb / np.maximum(a[..., None], 1e-4), 0)
        n = self.n.copy()
        solid = a >= thresh
        if solid.any() and not solid.all():
            idx = ndimage.distance_transform_edt(~solid, return_distances=False, return_indices=True)
            iy, ix = idx
            fill = ~solid
            rgb[fill] = rgb[iy[fill], ix[fill]]
            n[fill] = n[iy[fill], ix[fill]]
        nl = np.linalg.norm(n, axis=-1, keepdims=True)
        n = np.where(nl > 1e-4, n / np.maximum(nl, 1e-4), np.array([0, 0, 1], np.float32))
        return np.clip(rgb, 0, 1), np.clip(a, 0, 1), n


class Atlas:
    """Big canvas assembled from region canvases."""

    def __init__(self, size):
        self.size = size
        self.rgba = np.zeros((size, size, 4), np.float32)
        self.nrm = np.zeros((size, size, 3), np.float32)
        self.nrm[..., 2] = 1.0
        # neutral fill colour (dilated later per region anyway)
        self.rgba[..., :3] = hexc('#3E6B2A')

    def put(self, rect, canvas, thresh=0.55):
        x, y, w, h = rect
        assert canvas.w == w and canvas.h == h, (rect, canvas.w, canvas.h)
        rgb, a, n = canvas.straight(thresh)
        self.rgba[y:y + h, x:x + w, :3] = rgb
        self.rgba[y:y + h, x:x + w, 3] = a
        self.nrm[y:y + h, x:x + w] = n

    def save(self, path_a, path_n=None):
        img = (np.clip(self.rgba, 0, 1) * 255 + 0.5).astype(np.uint8)
        Image.fromarray(img, 'RGBA').save(path_a, optimize=True)
        if path_n:
            save_normal(self.nrm, path_n)


def save_normal(n_img, path):
    """n_img: (h,w,3) normals in image space (x right, y DOWN, z out).
    Written as OpenGL normal map (green = up)."""
    out = np.empty_like(n_img)
    out[..., 0] = n_img[..., 0] * 0.5 + 0.5
    out[..., 1] = -n_img[..., 1] * 0.5 + 0.5
    out[..., 2] = n_img[..., 2] * 0.5 + 0.5
    img = (np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8)
    Image.fromarray(img, 'RGB').save(path, optimize=True)


def fft_noise(h, w, beta=2.0, seed=0, sx=1.0, sy=1.0, lo=0.0, hi=0.0):
    """Periodic (seamless) 1/f^beta noise, normalised to -1..1.
    sx, sy scale the frequency axes (sy<1 -> features elongated in y)."""
    rng = np.random.default_rng(seed)
    fy = np.fft.fftfreq(h)[:, None] * h / sy
    fx = np.fft.fftfreq(w)[None, :] * w / sx
    f = np.sqrt(fx * fx + fy * fy)
    f[0, 0] = 1.0
    amp = 1.0 / f ** (beta * 0.5)
    if lo > 0:
        amp *= np.clip((f - lo * 0.7) / (lo * 0.3), 0, 1)
    if hi > 0:
        amp *= np.clip((hi * 1.3 - f) / (hi * 0.3), 0, 1)
    amp[0, 0] = 0.0
    ph = rng.uniform(0, 2 * math.pi, (h, w))
    spec = amp * np.exp(1j * ph)
    n = np.real(np.fft.ifft2(spec))
    n -= n.min()
    n /= max(n.max(), 1e-9)
    return (n * 2 - 1).astype(np.float32)


def height_to_normal(hgt, strength=2.0, wrap=True):
    """Height (h,w) -> normals in image space (x right, y down, z out)."""
    if wrap:
        gx = (np.roll(hgt, -1, 1) - np.roll(hgt, 1, 1)) * 0.5
        gy = (np.roll(hgt, -1, 0) - np.roll(hgt, 1, 0)) * 0.5
    else:
        gy, gx = np.gradient(hgt)
    nx, ny = -gx * strength, -gy * strength
    nz = np.ones_like(nx)
    inv = 1 / np.sqrt(nx * nx + ny * ny + 1)
    return np.stack([nx * inv, ny * inv, nz * inv], -1)


# ---------------------------------------------------------------- leaf shapes
def hw_leaf(p=0.8, q=0.9):
    """Pointed oval (the LÁ leaf): rounded base, pointed tip."""
    return lambda u: np.clip(np.sin(math.pi * np.clip(u, 0, 1) ** p), 0, 1) ** q


def hw_ivy():
    """Broad base, pointed tip (ivy / heart-ish)."""
    return lambda u: np.clip(np.sin(math.pi * np.clip(u, 0, 1) ** 0.55), 0, 1) ** 0.75


def hw_blade(p=0.9):
    return lambda u: (1.0 - np.clip(u, 0, 1)) ** p * np.clip(u * 12.0, 0, 1) ** 0.5


def hw_round():
    return lambda u: np.sqrt(np.clip(1 - (2 * u - 1) ** 2, 0, 1))


def hw_petal():
    return lambda u: np.clip(np.sin(math.pi * np.clip(u, 0, 1) ** 0.65), 0, 1) ** 0.7
