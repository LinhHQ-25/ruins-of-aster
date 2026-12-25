"""Ruins of Aster — the drawing → 28×28 image step shared by training (here) and the game (Assets/Scripts/Core/GlyphNet.cs).

Both sides MUST stay identical, step for step:
  1. strokes are lists of (x, y) points, y up, any unit;
  2. the bounding box of all points is fitted, aspect kept, into a 20×20 px box centred in the 28×28 image
     (pixel space: x right, y down, the centre of the image is (14, 14));
  3. every stroke is resampled along its length every RESAMPLE px (first point kept, last point appended);
  4. a pixel (centre at i+0.5, j+0.5) takes v = clamp(RADIUS + 0.5 - d, 0, 1), d = distance to the nearest segment
     (a one-point stroke is a segment of length 0).
The C# test (SourceArt/tests) checks the game's version against vectors written by train_glyphnet.py.
"""
import numpy as np

SIZE = 28
BOX = 20.0
RESAMPLE = 1.0
RADIUS = 1.2          # the game always uses this; training varies it a little


def to_pixels(strokes):
    pts = [np.asarray(s, dtype=np.float64).reshape(-1, 2) for s in strokes if len(s) > 0]
    if not pts:
        return []
    allp = np.vstack(pts)
    mn, mx = allp.min(0), allp.max(0)
    size = max(mx[0] - mn[0], mx[1] - mn[1])
    if size < 1e-9:
        size = 1.0
    c = (mn + mx) / 2.0
    out = []
    for p in pts:
        q = np.empty_like(p)
        q[:, 0] = SIZE / 2.0 + (p[:, 0] - c[0]) / size * BOX
        q[:, 1] = SIZE / 2.0 - (p[:, 1] - c[1]) / size * BOX
        out.append(q)
    return out


def resample(p, step=RESAMPLE):
    """Points every `step` along the polyline: walk the segments, emit a point each time the travelled length reaches
    the next multiple of `step`; the last input point is appended if it is not already the last output point."""
    if len(p) == 1:
        return p.copy()
    out = [p[0]]
    acc = 0.0              # length walked since the last emitted point
    for k in range(1, len(p)):
        a, b = p[k - 1], p[k]
        seg = float(np.hypot(b[0] - a[0], b[1] - a[1]))
        if seg <= 0.0:
            continue
        t0 = 0.0           # position along this segment already consumed
        while acc + (seg - t0) >= step:
            t0 += step - acc
            u = t0 / seg
            out.append(np.array([a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u]))
            acc = 0.0
        acc += seg - t0
    last = p[-1]
    if np.hypot(out[-1][0] - last[0], out[-1][1] - last[1]) > 1e-9:
        out.append(last)
    return np.array(out)


_I, _J = np.meshgrid(np.arange(SIZE) + 0.5, np.arange(SIZE) + 0.5)   # _I: x (column), _J: y (row)
_PX = np.stack([_I.ravel(), _J.ravel()], 1)                          # (784, 2), row-major (y, x)


def rasterize(strokes, radius=RADIUS):
    pix = to_pixels(strokes)
    if not pix:
        return np.zeros((SIZE, SIZE), np.float32)
    A, B = [], []
    for p in pix:
        r = resample(p)
        if len(r) == 1:
            A.append(r[0]); B.append(r[0])
        else:
            A.extend(r[:-1]); B.extend(r[1:])
    A = np.array(A); B = np.array(B)
    AB = B - A                                      # (M, 2)
    L2 = (AB ** 2).sum(1)                           # (M,)
    AP = _PX[:, None, :] - A[None, :, :]            # (784, M, 2)
    t = np.where(L2 > 0, (AP * AB[None]).sum(2) / np.where(L2 > 0, L2, 1.0), 0.0)
    t = np.clip(t, 0.0, 1.0)
    closest = A[None] + t[..., None] * AB[None]
    d = np.sqrt(((_PX[:, None, :] - closest) ** 2).sum(2)).min(1)
    v = np.clip(radius + 0.5 - d, 0.0, 1.0)
    return v.reshape(SIZE, SIZE).astype(np.float32)
