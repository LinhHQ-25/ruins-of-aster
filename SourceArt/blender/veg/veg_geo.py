"""Geometry helpers for the vegetation module (numpy based mesh builder).

`Geo` accumulates vertices (position, custom normal, RGBA colour) and faces
(per-corner UVs, material name).  `finalize()` turns it into a bpy object with
UV map "UVMap", FLOAT_COLOR point attribute "Col", custom split normals and
material slots.  Nothing happens at import time.
"""
import math
import numpy as np

import bpy
from mathutils.bvhtree import BVHTree


# =============================================================== utilities
def normalize(v, axis=-1):
    v = np.asarray(v, np.float64)
    n = np.linalg.norm(v, axis=axis, keepdims=True)
    return v / np.maximum(n, 1e-12)


def smoothstep(e0, e1, x):
    t = np.clip((np.asarray(x, np.float64) - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def any_perp(v):
    v = np.asarray(v, np.float64)
    a = np.array([0, 0, 1.0]) if abs(v[2]) < 0.9 else np.array([1.0, 0, 0])
    p = np.cross(v, a)
    return p / np.linalg.norm(p)


def rand_unit(rng, n=None):
    if n is None:
        v = rng.normal(size=3)
        return v / np.linalg.norm(v)
    v = rng.normal(size=(n, 3))
    return v / np.linalg.norm(v, axis=1, keepdims=True)


def bezier(p0, p1, p2, p3, n):
    t = np.linspace(0, 1, n)[:, None]
    return ((1 - t) ** 3) * p0 + 3 * ((1 - t) ** 2) * t * p1 + 3 * (1 - t) * t * t * p2 + t ** 3 * p3


def resample(pts, n):
    pts = np.asarray(pts, np.float64)
    seg = np.linalg.norm(np.diff(pts, axis=0), axis=1)
    s = np.concatenate([[0], np.cumsum(seg)])
    t = np.linspace(0, s[-1], n)
    return np.stack([np.interp(t, s, pts[:, k]) for k in range(3)], 1)


def catmull(pts, n):
    """Smooth curve through pts (centripetal-ish uniform Catmull-Rom), n samples."""
    P = np.asarray(pts, np.float64)
    if len(P) < 3:
        return resample(P, n)
    P = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]])
    out = []
    segs = len(P) - 3
    per = max(2, int(math.ceil(n * 3 / segs)))
    for i in range(segs):
        p0, p1, p2, p3 = P[i], P[i + 1], P[i + 2], P[i + 3]
        for t in np.linspace(0, 1, per, endpoint=(i == segs - 1)):
            t2, t3 = t * t, t * t * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2
                              + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    return resample(np.array(out), n)


# =============================================================== icosphere
_ICO_CACHE = {}


def icosphere(subdiv):
    if subdiv in _ICO_CACHE:
        return _ICO_CACHE[subdiv]
    t = (1 + 5 ** 0.5) / 2
    V = [(-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0), (0, -1, t), (0, 1, t), (0, -1, -t), (0, 1, -t),
         (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1)]
    F = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2),
         (10, 7, 6), (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5),
         (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]
    V = [np.array(v, float) / np.linalg.norm(v) for v in V]
    for _ in range(subdiv):
        cache = {}
        NF = []

        def mid(a, b):
            k = (min(a, b), max(a, b))
            if k not in cache:
                m = V[a] + V[b]
                V.append(m / np.linalg.norm(m))
                cache[k] = len(V) - 1
            return cache[k]
        for a, b, c in F:
            ab, bc, ca = mid(a, b), mid(b, c), mid(c, a)
            NF += [(a, ab, ca), (b, bc, ab), (c, ca, bc), (ab, bc, ca)]
        F = NF
    res = (np.array(V), np.array(F, int))
    _ICO_CACHE[subdiv] = res
    return res


def ico_with_count(target_faces):
    """Smallest icosphere-like sphere with roughly the requested face count."""
    for s in range(0, 5):
        if 20 * 4 ** s >= target_faces:
            return icosphere(s)
    return icosphere(4)


# =============================================================== SDF helpers
def sdf_spheres(p, centres, radii, k):
    """Smooth union of spheres. p (n,3)."""
    d = np.linalg.norm(p[:, None, :] - centres[None, :, :], axis=2) - radii[None, :]
    m = d.min(axis=1, keepdims=True)
    return (m[:, 0] - k * np.log(np.sum(np.exp(-(d - m) / k), axis=1)))


def smax(a, b, k):
    m = np.maximum(a, b)
    return m + k * np.log(np.exp((a - m) / k) + np.exp((b - m) / k))


def star_surface(sdf, centre, dirs, rmax, steps=48, iters=22):
    """For each direction find the first exit point of sdf (inside at centre)."""
    n = len(dirs)
    ts = np.linspace(0, rmax, steps)
    t_in = np.zeros(n)
    t_out = np.full(n, rmax)
    found = np.zeros(n, bool)
    prev = np.zeros(n)
    for t in ts[1:]:
        p = centre + dirs * t
        v = sdf(p)
        hit = (v > 0) & ~found
        t_out[hit] = t
        t_in[hit] = prev[hit]
        found |= hit
        prev = np.where(found, prev, t)
        if found.all():
            break
    lo, hi = t_in.copy(), t_out.copy()
    for _ in range(iters):
        mid = 0.5 * (lo + hi)
        v = sdf(centre + dirs * mid[:, None])
        inside = v < 0
        lo = np.where(inside, mid, lo)
        hi = np.where(inside, hi, mid)
    return 0.5 * (lo + hi)


# =============================================================== Geo builder
class Geo:
    def __init__(self):
        self.V, self.N, self.C = [], [], []
        self.F, self.FUV, self.FM = [], [], []
        self.occ = []         # per-face: use as AO occluder
        self.vgroup = []      # per-vertex integer tag (asset-defined)
        self.nv = 0
        self.mats = []

    def mat(self, name):
        if name not in self.mats:
            self.mats.append(name)
        return self.mats.index(name)

    def add(self, verts, normals, colors, faces, face_uvs, mat, occluder=True, tag=0):
        """faces: list of tuples of LOCAL vertex indices.
        face_uvs: list (same length) of tuples of (u, v) per corner."""
        verts = np.asarray(verts, np.float64).reshape(-1, 3)
        n = len(verts)
        normals = normalize(np.asarray(normals, np.float64).reshape(-1, 3))
        colors = np.asarray(colors, np.float64).reshape(-1, 4) if colors is not None else np.ones((n, 4))
        if len(colors) == 1 and n > 1:
            colors = np.repeat(colors, n, 0)
        mi = self.mat(mat)
        base = self.nv
        self.V.append(verts)
        self.N.append(normals)
        self.C.append(colors.copy())
        self.vgroup.append(np.full(n, tag, int))
        for f, uv in zip(faces, face_uvs):
            self.F.append(tuple(int(i) + base for i in f))
            self.FUV.append(tuple(uv))
            self.FM.append(mi)
            self.occ.append(occluder)
        self.nv += n
        return base

    def merge(self, other, offset=(0, 0, 0), rot=None, scale=1.0):
        """Append another Geo (optionally transformed: rot = 3x3 matrix)."""
        if other.nv == 0:
            return
        V, N, C = other.arrays()
        if rot is not None:
            V = V @ np.asarray(rot).T
            N = N @ np.asarray(rot).T
        V = V * scale + np.asarray(offset)
        base = self.nv
        remap = [self.mat(m) for m in other.mats]
        self.V.append(V)
        self.N.append(N)
        self.C.append(C)
        self.vgroup.append(np.concatenate(other.vgroup) if other.vgroup else np.zeros(len(V), int))
        for f, uv, m, o in zip(other.F, other.FUV, other.FM, other.occ):
            self.F.append(tuple(i + base for i in f))
            self.FUV.append(uv)
            self.FM.append(remap[m])
            self.occ.append(o)
        self.nv += len(V)

    def arrays(self):
        if not self.V:
            return np.zeros((0, 3)), np.zeros((0, 3)), np.zeros((0, 4))
        return np.concatenate(self.V), np.concatenate(self.N), np.concatenate(self.C)

    def set_arrays(self, V=None, N=None, C=None):
        if V is not None:
            self.V = [np.asarray(V, np.float64)]
        if N is not None:
            self.N = [normalize(N)]
        if C is not None:
            self.C = [np.asarray(C, np.float64)]
        # vgroup kept as list of blocks; flatten for consistency
        if self.vgroup:
            self.vgroup = [np.concatenate(self.vgroup)]

    def tris(self):
        return sum(len(f) - 2 for f in self.F)


# =============================================================== primitives
def tube(geo, path, radii, sides, mat, *, u_rep=1, v0=0.0, wind=None, color_a=1.0,
         lobes=None, cap_start=False, cap_end=True, twist=0.0, occluder=True, tag=0, t0=None):
    """Swept tube along path (n,3) with per-ring radius. Returns arc length.

    lobes: optional callable (ring_index, theta_array) -> radius multiplier array.
    wind : optional (n,) per-ring wind weight (B channel).
    UV: U around (0..u_rep, integer for seamless tiling), V = metres along path + v0.
    """
    P = np.asarray(path, np.float64)
    n = len(P)
    R = np.asarray(radii, np.float64)
    T = np.gradient(P, axis=0)
    T = normalize(T)
    if t0 is not None:
        T[0] = normalize(t0)
        if n > 2:
            T[1] = normalize(T[1] + T[0])
    # parallel transport frames
    N0 = any_perp(T[0])
    Ns = [N0]
    for i in range(1, n):
        v = Ns[-1] - T[i] * np.dot(Ns[-1], T[i])
        if np.linalg.norm(v) < 1e-8:
            v = any_perp(T[i])
        Ns.append(v / np.linalg.norm(v))
    Ns = np.array(Ns)
    Bs = np.cross(T, Ns)
    seg = np.linalg.norm(np.diff(P, axis=0), axis=1)
    s = np.concatenate([[0], np.cumsum(seg)])
    th = np.linspace(0, 2 * math.pi, sides + 1)          # seam duplicate
    grid = np.zeros((n, sides + 1, 3))
    for i in range(n):
        thi = th + twist * s[i]
        rr = R[i] * (lobes(i, thi) if lobes is not None else 1.0)
        grid[i] = P[i] + (np.cos(thi)[:, None] * Ns[i] + np.sin(thi)[:, None] * Bs[i]) * np.atleast_1d(rr)[:, None]
    # normals from the wrapped grid
    g = grid[:, :sides]
    dth = np.roll(g, -1, axis=1) - np.roll(g, 1, axis=1)
    ds = np.zeros_like(g)
    ds[1:-1] = g[2:] - g[:-2]
    ds[0] = g[1] - g[0]
    ds[-1] = g[-1] - g[-2]
    nr = normalize(np.cross(dth, ds))
    # orient outward
    out = g - P[:, None, :]
    flip = np.sum(nr * out, axis=2) < 0
    nr[flip] *= -1
    nr = np.concatenate([nr, nr[:, :1]], axis=1)
    if wind is None:
        wind = np.zeros(n)
    verts = grid.reshape(-1, 3)
    norms = nr.reshape(-1, 3)
    cols = np.ones((n, sides + 1, 4))
    cols[..., 2] = np.asarray(wind)[:, None]
    cols[..., 3] = color_a
    cols = cols.reshape(-1, 4)
    uvs = np.zeros((n, sides + 1, 2))
    uvs[..., 0] = (th / (2 * math.pi) * u_rep)[None, :] + (twist * s / (2 * math.pi) * u_rep * 0.0)[:, None]
    uvs[..., 1] = (v0 + s)[:, None]
    uvs = uvs.reshape(-1, 2)
    faces, fuv = [], []
    W = sides + 1
    for i in range(n - 1):
        for j in range(sides):
            a, b, c, d = i * W + j, i * W + j + 1, (i + 1) * W + j + 1, (i + 1) * W + j
            faces.append((a, b, c, d))
            fuv.append((tuple(uvs[a]), tuple(uvs[b]), tuple(uvs[c]), tuple(uvs[d])))
    extra_v, extra_n, extra_c = [], [], []
    nv = len(verts)
    if cap_end:
        tip = P[-1] + T[-1] * max(R[-1] * 1.5, 0.01)
        extra_v.append(tip)
        extra_n.append(T[-1])
        cc = np.ones(4)
        cc[2] = wind[-1]
        cc[3] = color_a
        extra_c.append(cc)
        ti = nv
        for j in range(sides):
            a, b = (n - 1) * W + j, (n - 1) * W + j + 1
            faces.append((a, b, ti))
            fuv.append((tuple(uvs[a]), tuple(uvs[b]), (uvs[a][0] + 0.5 / sides * u_rep, uvs[a][1] + R[-1])))
        nv += 1
    if cap_start:
        # flat fan with its own (downward-ish) vertices
        ring = grid[0, :sides]
        cen = ring.mean(axis=0)
        base_i = nv
        for j in range(sides):
            extra_v.append(ring[j])
            extra_n.append(-T[0])
            cc = np.ones(4)
            cc[2] = wind[0]
            cc[3] = color_a
            extra_c.append(cc)
        extra_v.append(cen)
        extra_n.append(-T[0])
        cc = np.ones(4)
        cc[2] = wind[0]
        cc[3] = color_a
        extra_c.append(cc)
        ci = base_i + sides
        for j in range(sides):
            a, b = base_i + j, base_i + (j + 1) % sides
            faces.append((b, a, ci))
            fuv.append(((ring[(j + 1) % sides][0], ring[(j + 1) % sides][1]), (ring[j][0], ring[j][1]),
                        (cen[0], cen[1])))
        nv += sides + 1
    if extra_v:
        verts = np.vstack([verts, np.array(extra_v)])
        norms = np.vstack([norms, np.array(extra_n)])
        cols = np.vstack([cols, np.array(extra_c)])
    geo.add(verts, norms, cols, faces, fuv, mat, occluder=occluder, tag=tag)
    return float(s[-1])


def quad_card(geo, centre, axis_u, axis_v, w, h, uvrect, mat, normals=None, colors=None,
              segs_v=1, bend=0.0, bend_axis=None, fold=0.0, occluder=False, tag=0, pivot='centre'):
    """A (possibly bent) card. axis_u/axis_v unit vectors spanning the card plane.
    pivot 'centre' -> centre is the card centre; 'bottom' -> centre is the bottom-middle.
    segs_v rows along v; bend displaces rows along bend_axis by bend*(t^2)*h.
    fold: lifts the left/right edges along the card normal (V cross-section) when >0 (adds a middle column).
    normals: callable(points) -> normals, or None (plane normal).
    colors : callable(points, t_u(0..1), t_v(0..1)) -> (n,4)."""
    au = normalize(axis_u)
    av = normalize(axis_v)
    nrm = normalize(np.cross(au, av))
    if bend_axis is None:
        bend_axis = nrm
    cols_u = [0.0, 0.5, 1.0] if fold else [0.0, 1.0]
    rows = np.linspace(0, 1, segs_v + 1)
    u0, v0, u1, v1 = uvrect
    pts, tus, tvs = [], [], []
    for tv in rows:
        for tu in cols_u:
            x = (tu - 0.5) * w
            y = (tv - 0.5) * h if pivot == 'centre' else tv * h
            p = np.asarray(centre) + au * x + av * y + np.asarray(bend_axis) * bend * h * tv * tv
            if fold:
                p = p + nrm * fold * w * abs(tu - 0.5) * 2
            pts.append(p)
            tus.append(tu)
            tvs.append(tv)
    pts = np.array(pts)
    tus, tvs = np.array(tus), np.array(tvs)
    nc = len(cols_u)
    faces, fuv = [], []
    for r in range(segs_v):
        for c in range(nc - 1):
            a = r * nc + c
            b, cc, d = a + 1, a + nc + 1, a + nc
            faces.append((a, b, cc, d))
            fuv.append(tuple((u0 + (u1 - u0) * tus[i], v0 + (v1 - v0) * tvs[i]) for i in (a, b, cc, d)))
    N = normals(pts) if normals is not None else np.repeat(nrm[None], len(pts), 0)
    C = colors(pts, tus, tvs) if colors is not None else None
    geo.add(pts, N, C, faces, fuv, mat, occluder=occluder, tag=tag)
    return pts


def strip(geo, spine, widths, side_dirs, uvrect, mat, normals=None, colors=None, occluder=False,
          cols=2, fold=0.0, fold_dirs=None, tag=0, u_flip=False):
    """Ribbon along a spine (n,3); side_dirs (n,3) give the width direction.
    UV: u across (0..1), v along spine (0 at first point .. 1 at last)."""
    spine = np.asarray(spine, np.float64)
    n = len(spine)
    sd = normalize(side_dirs)
    u0, v0, u1, v1 = uvrect
    tus = np.linspace(0, 1, cols)
    pts, tu_l, tv_l = [], [], []
    for i in range(n):
        tv = i / (n - 1)
        for tu in tus:
            p = spine[i] + sd[i] * (tu - 0.5) * widths[i]
            if fold and fold_dirs is not None:
                p = p + fold_dirs[i] * fold * widths[i] * abs(tu - 0.5) * 2
            pts.append(p)
            tu_l.append(tu)
            tv_l.append(tv)
    pts = np.array(pts)
    tu_a, tv_a = np.array(tu_l), np.array(tv_l)
    faces, fuv = [], []
    for i in range(n - 1):
        for c in range(cols - 1):
            a = i * cols + c
            b, cc, d = a + 1, a + cols + 1, a + cols
            faces.append((a, b, cc, d))
            fuv.append(tuple((u0 + (u1 - u0) * ((1 - tu_a[k]) if u_flip else tu_a[k]),
                              v0 + (v1 - v0) * tv_a[k]) for k in (a, b, cc, d)))
    if normals is None:
        T = normalize(np.gradient(spine, axis=0))
        nn = normalize(np.cross(sd, T))
        N = np.repeat(nn, cols, 0)
    else:
        N = normals(pts, tu_a, tv_a)
    C = colors(pts, tu_a, tv_a) if colors is not None else None
    geo.add(pts, N, C, faces, fuv, mat, occluder=occluder, tag=tag)
    return pts


# =============================================================== vertex colour bakes
_HEMI = {}


def _hemi_dirs(n):
    if n in _HEMI:
        return _HEMI[n]
    i = np.arange(n) + 0.5
    # cosine-weighted Fibonacci hemisphere
    r = np.sqrt(i / n)
    phi = i * math.pi * (3 - 5 ** 0.5)
    d = np.stack([r * np.cos(phi), r * np.sin(phi), np.sqrt(np.maximum(0, 1 - r * r))], 1)
    _HEMI[n] = d
    return d


def bake_ao(geo, rays=20, max_dist=2.0, ground=True, ground_weight=0.8, eps=0.015,
            receivers=None, extra_occluders=None, strength=1.0, skip=0.0, floor=0.0):
    """Ray-traced ambient occlusion into R (1 open .. 0 occluded).
    Occluders: faces flagged occluder (+ optional extra Geo) + ground plane z=0."""
    V, N, C = geo.arrays()
    occ_faces = [f for f, o in zip(geo.F, geo.occ) if o]
    verts = [tuple(v) for v in V]
    polys = list(occ_faces)
    if extra_occluders is not None:
        EV, _, _ = extra_occluders.arrays()
        base = len(verts)
        verts += [tuple(v) for v in EV]
        polys += [tuple(i + base for i in f) for f, o in zip(extra_occluders.F, extra_occluders.occ) if o]
    bvh = BVHTree.FromPolygons(verts, polys, all_triangles=False) if polys else None
    H = _hemi_dirs(rays)
    ao = np.ones(len(V))
    idx = range(len(V)) if receivers is None else np.nonzero(receivers)[0]
    for i in idx:
        n = N[i]
        t1 = any_perp(n)
        t2 = np.cross(n, t1)
        dirs = H[:, 0:1] * t1 + H[:, 1:2] * t2 + H[:, 2:3] * n
        o = V[i] + n * eps
        hit = 0.0
        for d in dirs:
            blocked = 0.0
            if bvh is not None:
                loc, nn, fi, dist = bvh.ray_cast(o + d * skip, d, max_dist - skip)
                if loc is not None:
                    blocked = 1.0
            if not blocked and ground and d[2] < -1e-3:
                tg = -(o[2] + 0.0) / d[2]
                if 0 <= tg < max_dist:
                    blocked = ground_weight
            hit += blocked
        ao[i] = max(floor, 1.0 - strength * hit / len(dirs))
    C[:, 0] = np.clip(C[:, 0] * ao, 0, 1)
    geo.set_arrays(C=C)
    return ao


def bake_edge_wear(geo, amount=6.0, mat=None):
    """G = 1 - convexity (convex edges get lower values)."""
    V, N, C = geo.arrays()
    nv = len(V)
    acc = np.zeros(nv)
    cnt = np.zeros(nv)
    for f in geo.F:
        k = len(f)
        for a in range(k):
            i, j = f[a], f[(a + 1) % k]
            e = V[j] - V[i]
            L = np.linalg.norm(e) + 1e-9
            acc[i] += -np.dot(N[i], e) / L
            acc[j] += np.dot(N[j], e) / L
            cnt[i] += 1
            cnt[j] += 1
    conv = acc / np.maximum(cnt, 1)
    g = 1.0 - np.clip(conv * amount, 0, 1)
    C[:, 1] = np.clip(g, 0, 1)
    geo.set_arrays(C=C)
    return conv


# =============================================================== finalize
def drop_to_ground(geo, z0=None):
    V, N, C = geo.arrays()
    if len(V) == 0:
        return 0.0
    m = V[:, 2].min() if z0 is None else z0
    V = V.copy()
    V[:, 2] -= m
    geo.set_arrays(V=V)
    return m


def orient_faces(geo):
    """Reverse faces whose winding disagrees with their (custom) vertex normals, so the
    geometric front side is the side the authored normals point to."""
    V, N, C = geo.arrays()
    F2, UV2 = [], []
    for f, uv in zip(geo.F, geo.FUV):
        p = V[list(f)]
        ng = np.zeros(3)
        for k in range(len(f)):
            a, b = p[k], p[(k + 1) % len(f)]
            ng += np.array([(a[1] - b[1]) * (a[2] + b[2]), (a[2] - b[2]) * (a[0] + b[0]), (a[0] - b[0]) * (a[1] + b[1])])
        if np.dot(ng, N[list(f)].sum(axis=0)) < 0:
            f = tuple(reversed(f))
            uv = tuple(reversed(uv))
        F2.append(f)
        UV2.append(uv)
    geo.F, geo.FUV = F2, UV2


def finalize(geo, name, materials_fn, link=True, props=None):
    """Create a mesh object from geo. materials_fn(name) -> bpy material."""
    orient_faces(geo)
    V, N, C = geo.arrays()
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in V], [], [tuple(f) for f in geo.F])
    # UVs (loop order == face order of from_pydata)
    uv = me.uv_layers.new(name="UVMap")
    flat = np.array([c for f in geo.FUV for c in f], np.float32).reshape(-1)
    uv.data.foreach_set("uv", flat)
    # colours
    ca = me.color_attributes.new("Col", 'FLOAT_COLOR', 'POINT')
    ca.data.foreach_set("color", np.clip(C, 0, 1).astype(np.float32).reshape(-1))
    me.color_attributes.active_color = ca
    try:
        me.color_attributes.render_color_index = me.color_attributes.active_color_index
    except Exception:
        pass
    # materials
    for m in geo.mats:
        me.materials.append(materials_fn(m))
    me.polygons.foreach_set("material_index", np.array(geo.FM, np.int32))
    me.polygons.foreach_set("use_smooth", np.ones(len(geo.F), bool))
    me.update()
    me.normals_split_custom_set_from_vertices([tuple(n) for n in normalize(N)])
    me.update()
    ob = bpy.data.objects.new(name, me)
    if link:
        coll = bpy.context.collection or bpy.context.scene.collection
        coll.objects.link(ob)
    ob["tris"] = geo.tris()
    if props:
        for k, v in props.items():
            ob[k] = v
    return ob
