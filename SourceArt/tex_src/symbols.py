"""Shared vector symbol designs (one design language for carvings, banners, paper, UI).

Every symbol is a list of drawing ops in normalised coordinates (x right, y UP, the symbol
fits roughly inside [-0.9, 0.9]).  Ops:
    ("stroke", pts, width)        polyline (round caps/joins)
    ("loop", pts, width)          closed polyline
    ("fill", pts)                 filled polygon
    ("cut", pts)                  polygon removed from the shape
    ("cutstroke", pts, width)     stroke removed from the shape
    ("disc", cx, cy, r)           filled circle
    ("ring", cx, cy, r, width)    circle outline
Symbols follow CONTRACT.md:
  LA leaf - pointed oval leaf tilted ~35 deg, central vein + 3 pairs of side veins, short stem
  NUOC water - three stacked parallel wavy lines
  MAT TROI sun - circle with 8 straight rays (alternating long/short)
  NUI mountain - two overlapping triangular peaks (left bigger) with snow-cap zigzag
  Mark A spiral coil, Mark B almond 'eye' with a dot, Mark C three dots in a triangle inside a ring
  ASTER - 8-petal star flower inside a ring
"""
from __future__ import annotations

import numpy as np
from scipy import ndimage as nd

TILT_LEAF = np.radians(-35.0)  # leaf leans right (clockwise from vertical)


def _rot(pts, a, c=(0.0, 0.0)):
    pts = np.asarray(pts, np.float64)
    ca, sa = np.cos(a), np.sin(a)
    x, y = pts[:, 0] - c[0], pts[:, 1] - c[1]
    return np.stack([x * ca - y * sa + c[0], x * sa + y * ca + c[1]], -1)


def _circle_pts(cx, cy, r, n=96, a0=0.0, a1=2 * np.pi):
    t = np.linspace(a0, a1, n)
    return np.stack([cx + r * np.cos(t), cy + r * np.sin(t)], -1)


# ------------------------------------------------------------------------------- symbols
def leaf(style="line", w=0.075):
    L = 0.80  # half length along the axis
    W = 0.40  # half width
    t = np.linspace(-1, 1, 61)
    half = W * np.clip(1 - t ** 2, 0, 1) ** 0.75 * (1 + 0.18 * (-t))  # fuller toward the base
    left = np.stack([-half, t * L], -1)
    right = np.stack([half[::-1], t[::-1] * L], -1)
    outline = np.concatenate([left, right], 0)
    off = np.array([0.0, 0.08])
    outline = _rot(outline + off, TILT_LEAF)
    mid = _rot(np.array([[0, -L * 0.98], [0, L * 0.80]]) + off, TILT_LEAF)
    stem = _rot(np.array([[0, -L], [0.0, -L - 0.22]]) + off, TILT_LEAF)
    veins = []
    for ty in (-0.50, -0.10, 0.30):
        y0 = ty * L
        reach = W * np.clip(1 - ((ty + 0.32) ** 2), 0, 1) ** 0.75 * 0.78
        for sgn in (-1, 1):
            p = np.array([[0, y0], [sgn * reach * 0.55, y0 + reach * 0.45], [sgn * reach, y0 + reach * 0.85]])
            veins.append(_rot(p + off, TILT_LEAF))
    if style == "line":
        ops = [("loop", outline, w), ("stroke", mid, w * 0.85), ("stroke", stem, w)]
        ops += [("stroke", vv, w * 0.7) for vv in veins]
    else:
        ops = [("fill", outline), ("stroke", stem, w * 1.3), ("cutstroke", mid, w * 0.55)]
        ops += [("cutstroke", vv, w * 0.45) for vv in veins]
    return ops


def water(style="line", w=0.085):
    ops = []
    x = np.linspace(-0.78, 0.78, 80)
    for yo in (0.40, 0.0, -0.40):
        y = yo + 0.11 * np.sin(2 * np.pi * (x + 0.78) / 0.78)
        ops.append(("stroke", np.stack([x, y], -1), w if style == "line" else w * 1.6))
    return ops


def sun(style="line", w=0.075, r=0.34):
    ops = []
    if style == "line":
        ops.append(("ring", 0, 0, r, w))
    else:
        ops.append(("disc", 0, 0, r))
    for k in range(8):
        a = np.pi / 2 + k * np.pi / 4
        r0 = r + 0.13
        r1 = 0.88 if k % 2 == 0 else 0.70
        hw = 0.085 if k % 2 == 0 else 0.07
        d = np.array([np.cos(a), np.sin(a)])
        nrm = np.array([-d[1], d[0]])
        if style == "line":
            ops.append(("stroke", np.array([d * r0, d * r1]), w))
        else:
            tri = np.array([d * r0 + nrm * hw, d * r1, d * r0 - nrm * hw])
            ops.append(("fill", tri))
    return ops


def mountain(style="line", w=0.075):
    base = -0.55
    lp = (-0.22, 0.66)
    rp = (0.40, 0.30)
    big = np.array([[-0.92, base], lp, [0.46, base]])
    small = np.array([[-0.05, base], rp, [0.92, base]])
    # where the big peak's right edge meets the small peak's left edge
    x_join = 0.115
    y_join = lp[1] + (x_join - lp[0]) * (base - lp[1]) / (0.46 - lp[0])
    outline = np.array([[-0.92, base], lp, [x_join, y_join], rp, [0.92, base]])
    yz = 0.24

    def lx(y):
        return -0.92 + (y - base) / (lp[1] - base) * (lp[0] + 0.92)

    def rx(y):
        return lp[0] + (lp[1] - y) / (lp[1] - base) * (0.46 - lp[0])

    xa, xb = lx(yz), rx(yz)
    zx = np.linspace(xa, xb, 7)
    zy = np.array([yz, yz - 0.12, yz, yz - 0.12, yz, yz - 0.12, yz])
    zz = np.stack([zx, zy], -1)
    if style == "line":
        return [("stroke", outline, w), ("stroke", np.array([[-0.95, base], [0.95, base]]), w),
                ("stroke", zz, w * 0.8)]
    return [("fill", big), ("fill", small), ("cutstroke", np.array([[x_join, y_join], rp]) * 1.0, 0.0),
            ("cutstroke", zz, w * 0.6), ("cutstroke", np.array([[x_join, y_join], [0.46, base]]), w * 0.35)]


def spiral(style="line", w=0.085, turns=2.6):
    th = np.linspace(0, turns * 2 * np.pi, 400)
    r = 0.07 + (0.80 - 0.07) * th / th[-1]
    pts = np.stack([r * np.cos(th + np.pi / 2), r * np.sin(th + np.pi / 2)], -1)
    return [("stroke", pts, w if style == "line" else w * 1.4)]


def eye(style="line", w=0.08):
    # vesica: two circular arcs meeting at (+-0.86, 0), half-height 0.42
    a, hh = 0.86, 0.42
    R = (a * a + hh * hh) / (2 * hh)
    c = R - hh
    t1 = np.arcsin(a / R)
    top = np.stack([R * np.sin(np.linspace(-t1, t1, 60)), -c + R * np.cos(np.linspace(-t1, t1, 60))], -1)
    bot = np.stack([R * np.sin(np.linspace(t1, -t1, 60)), c - R * np.cos(np.linspace(t1, -t1, 60))], -1)
    outline = np.concatenate([top, bot], 0)
    if style == "line":
        return [("loop", outline, w), ("disc", 0, 0, 0.17)]
    return [("fill", outline), ("cut", _circle_pts(0, 0, 0.26)), ("disc", 0, 0, 0.15)]


def dots(style="line", w=0.08):
    ops = [("ring", 0, 0, 0.80, w if style == "line" else w * 1.4)]
    for k in range(3):
        a = np.pi / 2 + k * 2 * np.pi / 3
        ops.append(("disc", 0.38 * np.cos(a), 0.38 * np.sin(a) - 0.02, 0.15))
    return ops


def _petal(a, r0, r1, wd):
    t = np.linspace(0, 1, 30)
    half = wd * np.sin(np.pi * t) ** 0.9 * (1 - 0.35 * t)
    rr = r0 + (r1 - r0) * t
    left = np.stack([rr, half], -1)
    right = np.stack([rr[::-1], -half[::-1]], -1)
    return _rot(np.concatenate([left, right], 0), a)


def aster(style="line", w=0.065, ring=True):
    ops = []
    petals = [_petal(np.pi / 2 + k * np.pi / 4, 0.17, 0.70, 0.13) for k in range(8)]
    if style == "line":
        ops += [("loop", p, w) for p in petals]
        ops.append(("ring", 0, 0, 0.13, w))
    else:
        ops += [("fill", p) for p in petals]
        ops.append(("disc", 0, 0, 0.14))
        ops += [("cutstroke", np.array([[0.2 * np.cos(np.pi / 2 + k * np.pi / 4), 0.2 * np.sin(np.pi / 2 + k * np.pi / 4)],
                                         [0.55 * np.cos(np.pi / 2 + k * np.pi / 4), 0.55 * np.sin(np.pi / 2 + k * np.pi / 4)]]),
                 w * 0.45) for k in range(8)]
    if ring:
        ops.append(("ring", 0, 0, 0.86, w * 1.1))
    return ops


def arrow(w=0.08):
    return [("stroke", np.array([[-0.6, 0], [0.45, 0]]), w),
            ("stroke", np.array([[0.15, 0.3], [0.55, 0], [0.15, -0.3]]), w)]


SYMBOLS = {"leaf": leaf, "water": water, "sun": sun, "mountain": mountain,
           "spiral": spiral, "eye": eye, "dots": dots, "aster": aster}


# ---------------------------------------------------------------------------- rendering
def transform(ops, cx=0.0, cy=0.0, s=1.0, rot=0.0):
    """Return ops moved/scaled in normalised space (for composing symbols)."""
    out = []
    for op in ops:
        k = op[0]
        if k in ("stroke", "loop", "cutstroke"):
            out.append((k, _rot(op[1], rot) * s + (cx, cy), op[2] * s))
        elif k in ("fill", "cut"):
            out.append((k, _rot(op[1], rot) * s + (cx, cy)))
        elif k == "disc":
            p = _rot(np.array([[op[1], op[2]]]), rot)[0] * s + (cx, cy)
            out.append(("disc", p[0], p[1], op[3] * s))
        elif k == "ring":
            p = _rot(np.array([[op[1], op[2]]]), rot)[0] * s + (cx, cy)
            out.append(("ring", p[0], p[1], op[3] * s, op[4] * s))
    return out


def rasterize(ops, H, W, center, scale, ss=4, aa=True):
    """Rasterise ops to a float mask (H, W).  center=(px, py) image pixels, scale = px per unit."""
    import cv2
    Hs, Ws = H * ss, W * ss
    canvas = np.zeros((Hs, Ws), np.uint8)
    lt = cv2.LINE_AA if aa else cv2.LINE_8
    cxp, cyp = center[0] * ss, center[1] * ss
    sc = scale * ss

    def P(pts):
        pts = np.asarray(pts, np.float64)
        q = np.stack([cxp + pts[:, 0] * sc, cyp - pts[:, 1] * sc], -1)
        return np.round(q * 16).astype(np.int32).reshape(-1, 1, 2)

    def thick(wd):
        return max(1, int(round(wd * sc)))

    for op in ops:
        k = op[0]
        if k in ("stroke", "loop", "cutstroke"):
            if op[2] <= 0:
                continue
            val = 0 if k == "cutstroke" else 255
            q = P(op[1])
            cv2.polylines(canvas, [q], k == "loop", val, thick(op[2]), lt, shift=4)
            # round caps
            if k != "loop":
                for end in (op[1][0], op[1][-1]):
                    e = P(np.array([end]))[0, 0]
                    cv2.circle(canvas, (int(e[0]), int(e[1])), int(thick(op[2]) * 16 / 2), val, -1, lt, shift=4)
        elif k in ("fill", "cut"):
            cv2.fillPoly(canvas, [P(op[1])], 0 if k == "cut" else 255, lt, shift=4)
        elif k == "disc":
            c = P(np.array([[op[1], op[2]]]))[0, 0]
            cv2.circle(canvas, (int(c[0]), int(c[1])), int(op[3] * sc * 16), 255, -1, lt, shift=4)
        elif k == "ring":
            c = P(np.array([[op[1], op[2]]]))[0, 0]
            cv2.circle(canvas, (int(c[0]), int(c[1])), int(op[3] * sc * 16), 255, thick(op[4]), lt, shift=4)
    m = canvas.astype(np.float32) / 255.0
    return m.reshape(H, ss, W, ss).mean((1, 3))


def sdf(ops, H, W, center, scale, ss=2):
    """Signed distance (pixels, negative inside) of the rasterised shape."""
    Hs, Ws = H * ss, W * ss
    mm = rasterize(ops, Hs, Ws, (center[0] * ss, center[1] * ss), scale * ss, ss=1, aa=False) > 0.5
    din = nd.distance_transform_edt(mm)
    dout = nd.distance_transform_edt(~mm)
    d = (dout - din + np.where(mm, 0.5, -0.5)) / ss
    return d.reshape(H, ss, W, ss).mean((1, 3)).astype(np.float32)
