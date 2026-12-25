"""Ruins of Aster — synthetic hand drawings of the four gate symbols (and of things that are none of them).

Class order = Puzzle.SymbolNames in the game: 0 Lá · 1 Nước · 2 Nắng · 3 Đá, plus 4 "khác" (not a gate symbol).
The shapes follow the icons the player sees on the gate picker (SourceArt/ui_src/icons.py: icon_leaf, icon_water,
icon_sun, icon_mountain) and the many ways a person draws them with a mouse or a finger: one stroke or several,
open or closed outlines, more or fewer rays and waves, tilted, squashed, shaky.
Coordinates: y up, roughly a unit box; the rasterizer re-fits everything anyway.
"""
import math
import numpy as np

CLASSES = ["Lá", "Nước", "Nắng", "Đá", "Khác"]
LEAF, WATER, SUN, MOUNTAIN, OTHER = range(5)


# ----------------------------------------------------------------------------------------------- helpers
def poly(*pts):
    return np.array(pts, dtype=np.float64)


def arc(cx, cy, rx, ry, a0, a1, n=48):
    t = np.linspace(a0, a1, n)
    return np.stack([cx + rx * np.cos(t), cy + ry * np.sin(t)], 1)


def densify(p, step=0.01):
    """Points every ~step along a polyline (so wobble noise bends it smoothly)."""
    p = np.asarray(p, dtype=np.float64)
    if len(p) < 2:
        return p
    seg = np.hypot(*(p[1:] - p[:-1]).T)
    s = np.concatenate([[0], np.cumsum(seg)])
    if s[-1] <= 0:
        return p[:1]
    n = max(2, int(s[-1] / step) + 1)
    u = np.linspace(0, s[-1], n)
    return np.stack([np.interp(u, s, p[:, 0]), np.interp(u, s, p[:, 1])], 1)


def wobble(p, rng, amp):
    """Hand tremor: smooth sideways drift along the stroke plus a little jitter."""
    p = densify(p)
    if len(p) < 3 or amp <= 0:
        return p
    d = np.gradient(p, axis=0)
    nrm = np.stack([-d[:, 1], d[:, 0]], 1)
    nrm /= np.maximum(1e-9, np.linalg.norm(nrm, axis=1, keepdims=True))
    s = np.linspace(0, 1, len(p))
    off = np.zeros(len(p))
    for _ in range(3):
        f = rng.uniform(0.5, 4.0)
        off += rng.uniform(0.3, 1.0) * np.sin(2 * np.pi * f * s + rng.uniform(0, 6.28))
    off *= amp / 2.0
    q = p + nrm * off[:, None]
    q += rng.normal(0, amp * 0.12, q.shape)
    return q


def trim(p, rng, frac):
    """Start or stop a little early (or late: overshoot along the end tangent)."""
    p = densify(p)
    n = len(p)
    if n < 6:
        return p
    a = int(rng.uniform(0, frac) * n)
    b = n - int(rng.uniform(0, frac) * n)
    q = p[a:max(a + 2, b)]
    if rng.random() < 0.35:                       # overshoot
        d = q[-1] - q[-2]
        d /= max(1e-9, np.hypot(*d))
        q = np.vstack([q, q[-1] + d * rng.uniform(0.01, 0.06)])
    return q


def affine(strokes, rng, rot_deg, scale=(0.85, 1.15), shear=0.12):
    a = math.radians(rng.uniform(-rot_deg, rot_deg))
    sx, sy = rng.uniform(*scale), rng.uniform(*scale)
    sh = rng.uniform(-shear, shear)
    M = np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]]) @ np.array([[sx, sh], [0, sy]])
    return [s @ M.T for s in strokes]


def finish(strokes, rng, rot, tremor=(0.004, 0.02), trim_frac=0.05):
    strokes = affine(strokes, rng, rot)
    amp = rng.uniform(*tremor)
    out = []
    for s in strokes:
        s = trim(s, rng, trim_frac) if len(s) > 2 else s
        out.append(wobble(s, rng, amp))
    if rng.random() < 0.5:                        # drawing order does not matter, but keep it varied
        rng.shuffle(out)
    return out


# ----------------------------------------------------------------------------------------------- Lá (leaf)
def leaf(rng):
    hw = rng.uniform(0.17, 0.4)
    p = rng.uniform(0.7, 1.0)
    q = rng.uniform(0.75, 1.1)
    round_base = rng.random() < 0.3
    t = np.linspace(0, 1, 60)
    w = hw * np.sin(np.pi * t ** p) ** q
    if round_base:
        w = hw * np.sin(np.pi * (0.5 * t + 0.5 * t ** 1.6)) ** q
    y = -0.5 + t
    right = np.stack([w, y], 1)
    left = np.stack([-w, y], 1)[::-1]
    strokes = []
    style = rng.random()
    if style < 0.55:
        strokes.append(np.vstack([right, left[1:]]))                       # one closed outline
    elif style < 0.85:
        strokes += [right, left[::-1]]                                     # two sides from the base
    else:
        strokes += [right, left]                                           # right up, left down
    if rng.random() < 0.8:                                                 # midrib
        y0 = rng.uniform(-0.6, -0.4)
        y1 = rng.uniform(0.2, 0.42)
        strokes.append(poly((0, y0), (rng.uniform(-0.02, 0.02), y1)))
    if rng.random() < 0.45:                                                # veins
        n = rng.integers(1, 5)
        for k in range(n):
            ty = -0.3 + 0.55 * (k + 0.5) / n
            for sgn in (-1, 1):
                if rng.random() < 0.9:
                    tt = ty + 0.5
                    wv = hw * np.sin(np.pi * min(0.95, tt + 0.12) ** p) ** q
                    strokes.append(poly((0, ty), (sgn * 0.7 * wv, ty + rng.uniform(0.08, 0.16))))
    if rng.random() < 0.6:                                                 # stem
        L = rng.uniform(0.08, 0.25)
        bend = rng.uniform(-0.08, 0.08)
        strokes.append(poly((0, -0.5), (bend * 0.5, -0.5 - L * 0.6), (bend, -0.5 - L)))
    strokes = [s @ np.array([[1, 0], [0, 1]]) for s in strokes]
    rot = rng.uniform(-75, 75) if rng.random() < 0.85 else rng.uniform(-180, 180)
    a = math.radians(rot)
    R = np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])
    strokes = [s @ R.T for s in strokes]
    return finish(strokes, rng, rot=5)


# ----------------------------------------------------------------------------------------------- Nước (water)
def water(rng):
    n = rng.choice([1, 2, 3, 4], p=[0.2, 0.33, 0.4, 0.07])
    gap = rng.uniform(0.16, 0.32)
    periods = rng.uniform(1.5, 4.2)
    amp = rng.uniform(0.035, 0.13)
    kind = rng.choice(["sin", "sin", "sin", "cusp", "zig"], p=[0.3, 0.25, 0.2, 0.13, 0.12])
    if kind == "zig":
        amp = min(amp, 0.08)
        periods = max(periods, 2.5)
    gap = max(gap, 2.5 * amp + 0.05)            # waves of neighbouring lines must not cross
    strokes = []
    for k in range(n):
        x0 = -0.5 + rng.uniform(-0.06, 0.06)
        x1 = 0.5 + rng.uniform(-0.06, 0.06)
        x = np.linspace(x0, x1, 160)
        ph = rng.uniform(0, 6.28) if rng.random() < 0.3 else 0.0
        u = 2 * np.pi * periods * (x - x0) + ph
        if kind == "sin":
            y = np.sin(u)
        elif kind == "cusp":
            y = 1 - 2 * np.abs(np.sin(u / 2))
        else:
            y = 2 / np.pi * np.arcsin(np.sin(u))
        yc = (k - (n - 1) / 2) * gap
        strokes.append(np.stack([x, yc + amp * y], 1))
    return finish(strokes, rng, rot=12)


# ----------------------------------------------------------------------------------------------- Nắng (sun)
def sun(rng):
    r = rng.uniform(0.16, 0.34)
    ex = rng.uniform(0.85, 1.15)
    a0 = rng.uniform(0, 6.28)
    span = 2 * np.pi * rng.uniform(0.88, 1.12)
    strokes = [arc(0, 0, r * ex, r / ex, a0, a0 + span, 70)]
    n = rng.choice([0, 4, 5, 6, 7, 8, 8, 9, 10, 12], p=[0.08, 0.1, 0.07, 0.12, 0.07, 0.2, 0.12, 0.06, 0.1, 0.08])
    if n:
        base = rng.uniform(0, 6.28)
        r0 = r * rng.uniform(1.12, 1.45)
        r1 = r * rng.uniform(1.6, 2.5)
        tri = rng.random() < 0.12
        for k in range(n):
            a = base + 2 * np.pi * k / n + rng.normal(0, 0.06)
            rr1 = r1 * (rng.uniform(0.75, 1.0) if k % 2 and rng.random() < 0.5 else 1.0)
            if tri:
                da = rng.uniform(0.12, 0.25)
                strokes.append(poly((r0 * math.cos(a - da), r0 * math.sin(a - da)), (rr1 * math.cos(a), rr1 * math.sin(a)),
                                    (r0 * math.cos(a + da), r0 * math.sin(a + da))))
            else:
                strokes.append(poly((r0 * math.cos(a), r0 * math.sin(a)), (rr1 * math.cos(a), rr1 * math.sin(a))))
    if rng.random() < 0.15:                                                 # filled / inner ring
        rr = r * rng.uniform(0.3, 0.6)
        strokes.append(arc(0, 0, rr, rr, 0, 2 * np.pi * rng.uniform(0.9, 2.5), 50))
    return finish(strokes, rng, rot=15)


# ----------------------------------------------------------------------------------------------- Đá (mountain)
def mountain(rng):
    peaks = rng.choice([1, 2, 3], p=[0.4, 0.45, 0.15])
    strokes = []
    style = rng.random()
    if peaks == 1 or style < 0.6:
        # one zigzag from the left foot to the right foot
        xs = np.sort(rng.uniform(-0.5, 0.5, peaks * 2 - 1))
        xs = np.linspace(-0.5, 0.5, peaks * 2 + 1)
        xs[1:-1] += rng.uniform(-0.06, 0.06, peaks * 2 - 1)
        ys = np.zeros(peaks * 2 + 1)
        for k in range(peaks):
            ys[2 * k + 1] = rng.uniform(0.45, 1.0) * (1.0 if k == 0 or rng.random() < 0.5 else rng.uniform(0.55, 0.9))
        for k in range(1, peaks):
            ys[2 * k] = rng.uniform(0.1, 0.45) * min(ys[2 * k - 1], ys[2 * k + 1])
        if peaks > 1 and rng.random() < 0.5:
            ys[1::2] = ys[1::2][rng.permutation(peaks)]
        strokes.append(np.stack([xs, ys - 0.4], 1))
    else:
        # overlapping triangles (the icon: a big peak with a smaller one behind it)
        h0 = rng.uniform(0.7, 1.0)
        strokes.append(poly((-0.5, -0.4), (-0.12, -0.4 + h0), (0.25, -0.4)))
        for k in range(peaks - 1):
            xa = rng.uniform(0.0, 0.2) + 0.15 * k
            xb = xa + rng.uniform(0.35, 0.55)
            h = h0 * rng.uniform(0.45, 0.8)
            xm = (xa + xb) / 2
            # the part hidden behind the big peak is usually not drawn
            strokes.append(poly((xm - (xb - xm) * rng.uniform(0.3, 1.0), -0.4 + h * rng.uniform(0.3, 0.9)), (xm, -0.4 + h), (xb, -0.4)))
    if rng.random() < 0.5:                                                 # ground line
        strokes.append(poly((-0.55 - rng.uniform(0, 0.1), -0.4), (0.55 + rng.uniform(0, 0.15), -0.4)))
    elif rng.random() < 0.25 and peaks == 1:                               # closed triangle
        strokes[0] = np.vstack([strokes[0], strokes[0][:1]])
    if rng.random() < 0.25:                                                # snow cap zigzag on the first peak
        p0 = strokes[0]
        k = int(np.argmax(p0[:, 1]))
        top = p0[k]
        yz = top[1] - rng.uniform(0.15, 0.3)
        def x_at(side):
            a, b = (p0[k - 1], top) if side < 0 else (top, p0[min(k + 1, len(p0) - 1)])
            if abs(b[1] - a[1]) < 1e-6:
                return top[0]
            return a[0] + (yz - a[1]) * (b[0] - a[0]) / (b[1] - a[1])
        if k > 0 and k < len(p0) - 1:
            xl, xr = x_at(-1), x_at(1)
            m = (xr - xl) / 4
            strokes.append(poly((xl, yz), (xl + m, yz - 0.07), (xl + 2 * m, yz), (xl + 3 * m, yz - 0.07), (xr, yz)))
    return finish(strokes, rng, rot=10)


# ----------------------------------------------------------------------------------------------- Khác (none of them)
def other(rng):
    kind = rng.choice(["spiral", "line", "cross", "plus", "square", "scribble", "zletter", "check", "star", "hash", "arrow", "hook",
                       "double_line"],
                      p=[0.16, 0.07, 0.08, 0.06, 0.09, 0.15, 0.09, 0.06, 0.06, 0.05, 0.05, 0.05, 0.03])
    s = []
    if kind == "spiral":                                                    # the "Ấn cổ" mark the rings start on
        turns = rng.uniform(1.6, 3.2)
        th = np.linspace(0, turns * 2 * np.pi, 200)
        r = 0.04 + 0.45 * th / th[-1]
        s.append(np.stack([r * np.cos(th), r * np.sin(th)], 1))
    elif kind == "line":
        a = rng.uniform(0, np.pi)
        s.append(poly((-0.5 * math.cos(a), -0.5 * math.sin(a)), (0.5 * math.cos(a), 0.5 * math.sin(a))))
    elif kind == "double_line":
        a = rng.uniform(0, np.pi)
        d = np.array([math.cos(a), math.sin(a)])
        n = np.array([-d[1], d[0]]) * rng.uniform(0.12, 0.3)
        s += [poly(-0.5 * d + n, 0.5 * d + n), poly(-0.5 * d - n, 0.5 * d - n)]
    elif kind == "cross":
        s += [poly((-0.4, -0.4), (0.4, 0.4)), poly((-0.4, 0.4), (0.4, -0.4))]
    elif kind == "plus":
        s += [poly((-0.45, 0), (0.45, 0)), poly((0, -0.45), (0, 0.45))]
    elif kind == "hash":
        s += [poly((-0.45, 0.15), (0.45, 0.15)), poly((-0.45, -0.15), (0.45, -0.15)), poly((-0.15, -0.45), (-0.15, 0.45)), poly((0.15, -0.45), (0.15, 0.45))]
    elif kind == "square":
        w, h = rng.uniform(0.5, 1.0), rng.uniform(0.5, 1.0)
        s.append(poly((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2), (-w / 2, -h / 2)))
    elif kind == "scribble":
        n = rng.integers(5, 14)
        pts = rng.uniform(-0.5, 0.5, (n, 2))
        t = np.linspace(0, 1, n)
        u = np.linspace(0, 1, 120)
        s.append(np.stack([np.interp(u, t, pts[:, 0]), np.interp(u, t, pts[:, 1])], 1))
    elif kind == "zletter":
        L = rng.choice(["Z", "N", "S", "L", "U", "V"])
        if L == "Z":
            s.append(poly((-0.4, 0.4), (0.4, 0.4), (-0.4, -0.4), (0.4, -0.4)))
        elif L == "N":
            s.append(poly((-0.4, -0.4), (-0.4, 0.4), (0.4, -0.4), (0.4, 0.4)))
        elif L == "S":
            top = arc(0, 0.2, 0.25, 0.2, 0.2, np.pi * 1.5, 30)
            bot = arc(0, -0.2, 0.25, 0.2, np.pi * 0.5, -np.pi * 0.8, 30)
            s.append(np.vstack([top, bot]))
        elif L == "L":
            s.append(poly((-0.3, 0.5), (-0.3, -0.4), (0.35, -0.4)))
        elif L == "U":
            s.append(np.vstack([poly((-0.3, 0.5)), arc(0, -0.15, 0.3, 0.3, np.pi, 2 * np.pi, 30), poly((0.3, 0.5))]))
        else:
            s.append(poly((-0.4, 0.4), (0, -0.4), (0.4, 0.4)))               # V = an upside-down peak
    elif kind == "check":
        s.append(poly((-0.4, 0.0), (-0.1, -0.35), (0.45, 0.45)))
    elif kind == "star":
        pts = []
        for k in range(6):
            a = np.pi / 2 + k * 4 * np.pi / 5
            pts.append((0.5 * math.cos(a), 0.5 * math.sin(a)))
        s.append(poly(*pts))
    elif kind == "arrow":
        s += [poly((-0.5, 0), (0.5, 0)), poly((0.25, 0.22), (0.5, 0), (0.25, -0.22))]
    else:
        s.append(np.vstack([poly((0, 0.5), (0, -0.2)), arc(-0.15, -0.2, 0.15, 0.2, 0, -np.pi, 20)]))
    return finish(s, rng, rot=180 if kind in ("spiral", "scribble", "line", "star") else 20)


GEN = [leaf, water, sun, mountain, other]
