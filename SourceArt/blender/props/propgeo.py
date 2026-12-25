"""propgeo - small procedural mesh toolkit used by props.py (Ruins of Aster).

No side effects at import time (only imports).  Geometry is assembled as `Part`
objects (numpy vertex arrays + polygon index tuples + per-loop UVs + material
name) and turned into ONE Blender mesh object by `finalize()`, which also

  * computes per-part custom split normals ('weighted' = chamfers carry the light,
    'smooth' = angle weighted, 'flat'),
  * writes the colour attribute "Col" (FLOAT_COLOR, CORNER, linear):
        R = ambient occlusion (BVH ray cast incl. ground plane z=0)
        G = 1 - edge wear (convex dihedral edges + convex corners)
        B = sway weight (1 unless a part supplies its own)
        A = per-part random variation 0..1
  * assigns contract material names.

Conventions: metres, Z up, front = -Y.  UVs of tiling materials are in metres.
"""
import math
import random

import numpy as np

try:  # bpy is only needed when building objects
    import bpy
    import bmesh
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
except ImportError:  # pragma: no cover
    bpy = None

TAU = 2.0 * math.pi

# --------------------------------------------------------------------------- palette
# approximate sRGB palette for viewport colours of the contract materials
PALETTE = {
    'M_Wood': '#7A4A26', 'M_WoodDark': '#3E2312', 'M_Bronze': '#B88A48', 'M_Iron': '#3C3B3A',
    'M_Canvas': '#E2CFA6', 'M_Rope': '#B39364', 'M_Terracotta': '#B5653A', 'M_Leather': '#6E3F22',
    'M_Cloth': '#2F5E62', 'M_Paper': '#EADBB8', 'M_Glass': '#F4E9C8', 'M_Flame': '#FFB547',
    'M_Sandstone': '#D9BC8C', 'M_Banner': '#1E4A4C', 'M_Rock': '#8C877E',
}


def srgb_to_lin(c):
    c = np.asarray(c, float)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def hex_rgb(h):
    h = h.lstrip('#')
    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


def get_material(name):
    """Return the material with this exact name, creating a bare one if needed."""
    m = bpy.data.materials.get(name)
    if m is None:
        m = bpy.data.materials.new(name)
        col = PALETTE.get(name)
        if col:
            lc = srgb_to_lin(hex_rgb(col))
            m.diffuse_color = (lc[0], lc[1], lc[2], 1.0)
    return m


# --------------------------------------------------------------------------- math helpers
def nrm(v):
    v = np.asarray(v, float)
    n = np.linalg.norm(v, axis=-1, keepdims=True)
    return v / np.maximum(n, 1e-12)


def rot_axis(axis, ang):
    a = nrm(axis)
    x, y, z = a
    c, s = math.cos(ang), math.sin(ang)
    C = 1 - c
    return np.array([[c + x * x * C, x * y * C - z * s, x * z * C + y * s],
                     [y * x * C + z * s, c + y * y * C, y * z * C - x * s],
                     [z * x * C - y * s, z * y * C + x * s, c + z * z * C]])


def rx(a):
    return rot_axis((1, 0, 0), a)


def ry(a):
    return rot_axis((0, 1, 0), a)


def rz(a):
    return rot_axis((0, 0, 1), a)


def rot_from_to(a, b):
    a = nrm(a)
    b = nrm(b)
    v = np.cross(a, b)
    c = float(np.dot(a, b))
    if np.linalg.norm(v) < 1e-9:
        if c > 0:
            return np.eye(3)
        p = np.cross(a, (1, 0, 0))
        if np.linalg.norm(p) < 1e-6:
            p = np.cross(a, (0, 1, 0))
        return rot_axis(p, math.pi)
    return rot_axis(v, math.atan2(np.linalg.norm(v), c))


def frame_z(z, xhint=(1, 0, 0)):
    """3x3 rotation whose columns are (x, y, z) with the given z axis."""
    z = nrm(z)
    x = np.asarray(xhint, float)
    x = x - z * np.dot(x, z)
    if np.linalg.norm(x) < 1e-6:
        x = np.array((0, 1, 0)) - z * z[1]
    x = nrm(x)
    y = np.cross(z, x)
    return np.stack([x, y, z], axis=1)


def smoothstep(e0, e1, x):
    t = np.clip((np.asarray(x, float) - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


class Noise3:
    """Cheap smooth 3D vector noise: sum of random sinusoids (deterministic per seed)."""

    def __init__(self, seed=0, freq=4.0, octaves=3):
        r = np.random.default_rng(seed)
        self.k = []
        f = freq
        for _ in range(octaves):
            for _ in range(3):
                d = nrm(r.normal(size=3))
                self.k.append((d * f, r.uniform(0, TAU), 1.0 / (1 + len(self.k) * 0.25)))
            f *= 2.03
        self.amp = r.normal(size=(len(self.k), 3))

    def __call__(self, p):
        p = np.asarray(p, float)
        out = np.zeros(p.shape[:-1] + (3,))
        for (k, ph, w), a in zip(self.k, self.amp):
            out += np.sin(p @ k + ph)[..., None] * a * w
        return out / max(1.0, math.sqrt(len(self.k)) * 0.6)

    def scalar(self, p):
        return self(p)[..., 0]


# --------------------------------------------------------------------------- Part
class Part:
    """A piece of geometry with one material.

    co    : (N,3) float
    faces : list of int tuples (any polygon size >= 3, CCW = outward)
    uv    : (L,2) per-loop UVs, L = sum(len(f))
    nmode : 'weighted' | 'smooth' | 'flat'
    sway  : optional (N,) per-vertex B channel
    wear  : multiplier for edge wear (0 disables)
    alpha : per-part variation (A); random if None
    """

    def __init__(self, co, faces, uv, mat, nmode='smooth', sharp=60.0, wear=1.0, alpha=None,
                 sway=None, ao=True):
        self.co = np.asarray(co, float).reshape(-1, 3).copy()
        self.faces = [tuple(int(i) for i in f) for f in faces]
        L = sum(len(f) for f in self.faces)
        uv = np.asarray(uv, float).reshape(-1, 2)
        assert len(uv) == L, (len(uv), L)
        self.uv = uv.copy()
        self.mat = mat
        self.nmode = nmode
        self.sharp = sharp
        self.wear = wear
        self.alpha = alpha
        self.sway = None if sway is None else np.asarray(sway, float).copy()
        self.ao = ao

    # transforms --------------------------------------------------------
    def xf(self, R=None, t=None):
        if R is not None:
            self.co = self.co @ np.asarray(R, float).T
        if t is not None:
            self.co = self.co + np.asarray(t, float)
        return self

    def move(self, *t):
        if len(t) == 1:
            t = t[0]
        return self.xf(t=t)

    def rot(self, R, pivot=(0, 0, 0)):
        p = np.asarray(pivot, float)
        self.co = (self.co - p) @ np.asarray(R, float).T + p
        return self

    def deform(self, fn):
        self.co = np.asarray(fn(self.co.copy()), float)
        return self

    def copy(self):
        p = Part(self.co, self.faces, self.uv, self.mat, self.nmode, self.sharp, self.wear,
                 self.alpha, self.sway, self.ao)
        return p

    def ntris(self):
        return sum(len(f) - 2 for f in self.faces)

    def uv_move(self, du, dv):
        self.uv = self.uv + (du, dv)
        return self

    def flip(self):
        nf = []
        nuv = []
        k = 0
        for f in self.faces:
            n = len(f)
            nf.append(tuple(reversed(f)))
            nuv.extend(self.uv[k:k + n][::-1])
            k += n
        self.faces = nf
        self.uv = np.asarray(nuv)
        return self

    @property
    def bbox(self):
        return self.co.min(0), self.co.max(0)


def merge_parts(parts, mat=None):
    """Merge several parts (same material) into one part (keeps their nmode of first)."""
    co = []
    faces = []
    uv = []
    off = 0
    for p in parts:
        co.append(p.co)
        faces.extend(tuple(i + off for i in f) for f in p.faces)
        uv.append(p.uv)
        off += len(p.co)
    q = Part(np.concatenate(co), faces, np.concatenate(uv), mat or parts[0].mat,
             parts[0].nmode, parts[0].sharp, parts[0].wear, parts[0].alpha)
    return q


# --------------------------------------------------------------------------- bmesh io
def _bm_to_lists(bm):
    bm.verts.index_update()
    co = np.array([v.co[:] for v in bm.verts], float)
    faces = [tuple(v.index for v in f.verts) for f in bm.faces]
    return co, faces


def _bm_from_lists(co, faces):
    bm = bmesh.new()
    vs = [bm.verts.new(tuple(c)) for c in co]
    for f in faces:
        try:
            bm.faces.new([vs[i] for i in f])
        except ValueError:
            pass
    bm.verts.index_update()
    return bm


def uv_box_loops(co, faces, grain=0, off=(0.0, 0.0)):
    """Per-loop box projection.  U follows the `grain` axis whenever it lies in the
    face plane (wood grain along the board length)."""
    uv = []
    for f in faces:
        p = co[list(f)]
        n = np.cross(p[1] - p[0], p[2] - p[0])
        if len(f) > 3:
            n = np.cross(p, np.roll(p, -1, 0)).sum(0)
        d = int(np.argmax(np.abs(n)))
        inpl = [a for a in (0, 1, 2) if a != d]
        if grain in inpl:
            ua = grain
            va = inpl[0] if inpl[1] == grain else inpl[1]
        else:
            ua, va = inpl
        for q in p:
            uv.append((q[ua] + off[0], q[va] + off[1]))
    return np.array(uv, float)


# --------------------------------------------------------------------------- primitives
def box(size, bev=0.01, seg=1, grain=0, mat='M_Wood', cuts=0, nmode='weighted', rng=None,
        uvoff=None, profile=0.5, wear=1.0):
    """Chamfered box centred at the origin.  size=(sx,sy,sz); grain = axis index (0/1/2)
    that becomes U (board length).  `cuts` adds edge loops along the grain axis so the
    board can be bent/warped later."""
    sx, sy, sz = size
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= sx
        v.co.y *= sy
        v.co.z *= sz
    if cuts > 0:
        es = [e for e in bm.edges if abs((e.verts[0].co - e.verts[1].co)[grain]) > 1e-7]
        bmesh.ops.subdivide_edges(bm, edges=es, cuts=cuts, use_grid_fill=True)
    if bev > 0:
        bev = min(bev, 0.45 * min(size))
        bm.normal_update()
        es = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > 0.6]
        bmesh.ops.bevel(bm, geom=es, offset=bev, segments=seg, affect='EDGES', profile=profile,
                        clamp_overlap=True)
    co, faces = _bm_to_lists(bm)
    bm.free()
    if uvoff is None:
        r = rng or random
        uvoff = (r.uniform(0, 5), r.uniform(0, 5))
    uv = uv_box_loops(co, faces, grain, uvoff)
    return Part(co, faces, uv, mat, nmode=nmode, sharp=75.0, wear=wear)


def beam(p0, p1, w, h, bev=0.008, mat='M_Wood', up=(0, 0, 1), rng=None, cuts=0, seg=1,
         extend=0.0, wear=1.0):
    """Square-section chamfered beam from p0 to p1 (centre line), cross-section w (side) x h (up)."""
    p0 = np.asarray(p0, float)
    p1 = np.asarray(p1, float)
    d = p1 - p0
    L = float(np.linalg.norm(d)) + 2 * extend
    part = box((L, w, h), bev, seg, 0, mat, cuts=cuts, rng=rng, wear=wear)
    x = nrm(d)
    upv = np.asarray(up, float)
    if abs(np.dot(upv, x)) > 0.98:
        upv = np.array((0, 1, 0)) if abs(x[1]) < 0.9 else np.array((1, 0, 0))
    z = nrm(upv - x * np.dot(upv, x))
    y = np.cross(z, x)
    R = np.stack([x, y, z], axis=1)
    part.xf(R, (p0 + p1) / 2)
    return part


def lathe(prof, sides=16, mat='M_Terracotta', uv='around', nmode='smooth', sharp=50.0, phase=0.0,
          uv_r=None, planar_caps=True, wear=1.0, shape=None):
    """Revolve a profile [(r, z), ...] around +Z.  Walk the profile so that the outside of the
    surface is on the right when looking along the profile direction with Z up on the
    outer wall (i.e. bottom-centre -> outer bottom -> up the outside -> lip -> down inside)."""
    prof = [(float(r), float(z)) for r, z in prof]
    if shape is not None:  # closed 2D cross-section (unit 'radius'), CCW
        shape = np.asarray(shape, float)
        sides = len(shape)
        per = np.linalg.norm(np.diff(np.vstack([shape, shape[:1]]), axis=0), axis=1)
        shp_ang = np.concatenate([[0.0], np.cumsum(per)]) / per.sum() * TAU
    S = int(sides)
    co = []
    rings = []
    for r, z in prof:
        if r < 1e-7:
            rings.append(('p', len(co)))
            co.append((0.0, 0.0, z))
        else:
            rings.append(('r', len(co)))
            for j in range(S):
                if shape is not None:
                    co.append((r * shape[j][0], r * shape[j][1], z))
                    continue
                th = phase + TAU * j / S
                co.append((r * math.cos(th), r * math.sin(th), z))
    co = np.array(co, float)
    s = [0.0]
    for i in range(1, len(prof)):
        s.append(s[-1] + math.hypot(prof[i][0] - prof[i - 1][0], prof[i][1] - prof[i - 1][1]))
    faces = []
    uvl = []

    def _uv(i, j):
        r = prof[i][0]
        rr = uv_r if uv_r is not None else r
        th = TAU * j / S
        if shape is not None:
            jj = int(math.floor(j))
            th = shp_ang[jj] + (shp_ang[min(jj + 1, S)] - shp_ang[jj]) * (j - jj)
        if uv == 'around':
            return (th * rr, s[i])
        return (s[i], th * rr)

    for i in range(len(prof) - 1):
        ka, a = rings[i]
        kb, b = rings[i + 1]
        if ka == 'p' and kb == 'p':
            continue
        for j in range(S):
            j1 = (j + 1) % S
            if ka == 'r' and kb == 'r':
                faces.append((a + j, a + j1, b + j1, b + j))
                uvl += [_uv(i, j), _uv(i, j + 1), _uv(i + 1, j + 1), _uv(i + 1, j)]
            elif ka == 'p':
                faces.append((a, b + j1, b + j))
                uvl += [_uv(i, j + 0.5), _uv(i + 1, j + 1), _uv(i + 1, j)]
            else:
                faces.append((a + j, a + j1, b))
                uvl += [_uv(i, j), _uv(i, j + 1), _uv(i + 1, j + 0.5)]
    p = Part(co, faces, uvl, mat, nmode=nmode, sharp=sharp, wear=wear)
    if planar_caps:
        _planar_flat_faces(p)
    return p


def _planar_flat_faces(p, thr=0.92):
    k = 0
    for f in p.faces:
        n = len(f)
        q = p.co[list(f)]
        nn = np.cross(q, np.roll(q, -1, 0)).sum(0)
        ln = np.linalg.norm(nn)
        if ln > 1e-12 and abs(nn[2]) / ln > thr:
            p.uv[k:k + n] = q[:, :2]
        k += n


def tube(path, r, sides=6, mat='M_Rope', closed=False, cap='flat', twist=0.0, nmode='smooth',
         sharp=80.0, uv_scale=1.0, phase=0.0, wear=0.0, up=None, ell=(1.0, 1.0)):
    """Sweep a circle (radius r: scalar or per-point array) along a polyline.
    ell=(a, b) scales the section along the frame normal / binormal (flat straps etc.);
    `up` fixes the first frame normal (e.g. the strap's thickness direction)."""
    P = np.asarray(path, float)
    N = len(P)
    R = np.broadcast_to(np.asarray(r, float), (N,)).astype(float)
    T = np.zeros_like(P)
    for i in range(N):
        if closed:
            T[i] = P[(i + 1) % N] - P[(i - 1) % N]
        else:
            T[i] = P[min(i + 1, N - 1)] - P[max(i - 1, 0)]
    T = nrm(T)
    Nn = np.zeros_like(P)
    if up is not None:
        n0 = np.asarray(up, float)
    else:
        n0 = np.cross(T[0], (0, 0, 1))
        if np.linalg.norm(n0) < 1e-6:
            n0 = np.cross(T[0], (1, 0, 0))
    n0 = nrm(n0 - T[0] * np.dot(n0, T[0]))
    Nn[0] = n0
    for i in range(1, N):
        Rm = rot_from_to(T[i - 1], T[i])
        v = Rm @ Nn[i - 1]
        Nn[i] = nrm(v - T[i] * np.dot(v, T[i]))
    seglen = np.linalg.norm(np.diff(P, axis=0), axis=1)
    s = np.concatenate([[0.0], np.cumsum(seglen)])
    if closed:
        # fix holonomy so the frame closes
        Rm = rot_from_to(T[-1], T[0])
        v = Rm @ Nn[-1]
        b0 = np.cross(T[0], Nn[0])
        ang = math.atan2(np.dot(v, b0), np.dot(v, Nn[0]))
        total = s[-1] + np.linalg.norm(P[0] - P[-1])
        for i in range(N):
            Nn[i] = rot_axis(T[i], -ang * s[i] / total) @ Nn[i]
    B = np.cross(T, Nn)
    S = int(sides)
    co = []
    for i in range(N):
        for j in range(S):
            ph = phase + TAU * j / S + twist * s[i]
            co.append(P[i] + R[i] * (ell[0] * math.cos(ph) * Nn[i] + ell[1] * math.sin(ph) * B[i]))
    faces = []
    uvl = []
    nseg = N if closed else N - 1
    tot = s[-1] + (np.linalg.norm(P[0] - P[-1]) if closed else 0)
    for i in range(nseg):
        i1 = (i + 1) % N
        si = s[i]
        si1 = s[i1] if i1 > 0 else tot
        for j in range(S):
            j1 = (j + 1) % S
            faces.append((i * S + j, i * S + j1, i1 * S + j1, i1 * S + j))
            ra, rb = R[i], R[i1]
            uvl += [(si * uv_scale, TAU * j / S * ra), (si * uv_scale, TAU * (j + 1) / S * ra),
                    (si1 * uv_scale, TAU * (j + 1) / S * rb), (si1 * uv_scale, TAU * j / S * rb)]
    co = list(co)
    if not closed and cap:
        for end in (0, 1):
            i = 0 if end == 0 else N - 1
            t = -T[i] if end == 0 else T[i]
            base = i * S
            if cap == 'round':
                rr = R[i]
                mid0 = len(co)
                for j in range(S):
                    ph = phase + TAU * j / S + twist * s[i]
                    co.append(P[i] + t * rr * 0.55 + 0.72 * rr * (ell[0] * math.cos(ph) * Nn[i] + ell[1] * math.sin(ph) * B[i]))
                c = len(co)
                co.append(P[i] + t * rr * 0.8)
                for j in range(S):
                    j1 = (j + 1) % S
                    if end == 0:
                        faces.append((base + j1, base + j, mid0 + j, mid0 + j1))
                        faces.append((mid0 + j1, mid0 + j, c))
                    else:
                        faces.append((base + j, base + j1, mid0 + j1, mid0 + j))
                        faces.append((mid0 + j, mid0 + j1, c))
                    uvl += [(0, 0), (0, 0.01), (0.01, 0.01), (0.01, 0)]
                    uvl += [(0, 0), (0, 0.01), (0.005, 0.005)]
            else:
                c = len(co)
                co.append(P[i])
                for j in range(S):
                    j1 = (j + 1) % S
                    if end == 0:
                        faces.append((c, base + j1, base + j))
                    else:
                        faces.append((c, base + j, base + j1))
                    uvl += [(0, 0), (0, 0.01), (0.01, 0)]
    return Part(np.array(co), faces, uvl, mat, nmode=nmode, sharp=sharp, wear=wear)


def grid(P, uv=None, mat='M_Canvas', nmode='smooth', sharp=70.0, wrap_u=False, wear=0.3):
    """Quad grid from points P[nv, nu, 3] (rows v, columns u).  Normal = du x dv.
    uv: per-vertex (nv, nu, 2); default = cumulative arc lengths (metres)."""
    P = np.asarray(P, float)
    nv, nu = P.shape[:2]
    if uv is None:
        du = np.linalg.norm(np.diff(P, axis=1), axis=2)
        dv = np.linalg.norm(np.diff(P, axis=0), axis=2)
        U = np.concatenate([np.zeros((nv, 1)), np.cumsum(du, axis=1)], axis=1)
        V = np.concatenate([np.zeros((1, nu)), np.cumsum(dv, axis=0)], axis=0)
        U = np.repeat(U.mean(0, keepdims=True), nv, 0)
        V = np.repeat(V.mean(1, keepdims=True), nu, 1)
        uv = np.stack([U, V], -1)
    uv = np.asarray(uv, float)
    idx = np.arange(nv * nu).reshape(nv, nu)
    faces = []
    uvl = []
    ncol = nu if wrap_u else nu - 1
    for r in range(nv - 1):
        for c in range(ncol):
            c1 = (c + 1) % nu
            faces.append((idx[r, c], idx[r, c1], idx[r + 1, c1], idx[r + 1, c]))
            u1 = uv[r, c1].copy()
            u11 = uv[r + 1, c1].copy()
            uvl += [uv[r, c], u1, u11, uv[r + 1, c]]
    return Part(P.reshape(-1, 3), faces, uvl, mat, nmode=nmode, sharp=sharp, wear=wear)


def vertex_normals(co, faces):
    vn = np.zeros_like(co)
    for f in faces:
        q = co[list(f)]
        n = np.cross(q, np.roll(q, -1, 0)).sum(0)  # area weighted
        for i in f:
            vn[i] += n
    return nrm(vn)


def solidify(part, thick, rim_uv=0.01):
    """Give an open surface thickness (backside offset along -normal) + rim faces."""
    co = part.co
    vn = vertex_normals(co, part.faces)
    t = np.broadcast_to(np.asarray(thick, float), (len(co),))
    back = co - vn * t[:, None]
    n0 = len(co)
    faces = list(part.faces)
    uv = [part.uv]
    # back faces (reversed)
    k = 0
    buv = []
    for f in part.faces:
        n = len(f)
        faces.append(tuple(i + n0 for i in reversed(f)))
        buv.extend(part.uv[k:k + n][::-1])
        k += n
    uv.append(np.asarray(buv))
    # boundary edges
    dirs = {}
    k = 0
    loop_uv = {}
    for f in part.faces:
        n = len(f)
        for j in range(n):
            a, b = f[j], f[(j + 1) % n]
            dirs[(a, b)] = dirs.get((a, b), 0) + 1
            loop_uv[(a, b)] = (part.uv[k + j], part.uv[k + (j + 1) % n])
        k += n
    ruv = []
    for (a, b), c in dirs.items():
        if (b, a) not in dirs:
            faces.append((b, a, a + n0, b + n0))
            ua, ub = loop_uv[(a, b)]
            ruv += [ub, ua, ua + (0, rim_uv), ub + (0, rim_uv)]
    if ruv:
        uv.append(np.asarray(ruv))
    q = Part(np.concatenate([co, back]), faces, np.concatenate(uv), part.mat, part.nmode,
             part.sharp, part.wear, part.alpha)
    if part.sway is not None:
        q.sway = np.concatenate([part.sway, part.sway])
    return q


def prism(outline, h, bev=0.0, seg=1, mat='M_Iron', nmode='weighted', grain=0, uvoff=(0, 0),
          wear=1.0):
    """Extrude a 2D outline (x, y list, any winding) from z=0 to z=h, chamfer edges."""
    pts = np.asarray(outline, float)
    area = 0.5 * np.sum(pts[:, 0] * np.roll(pts[:, 1], -1) - np.roll(pts[:, 0], -1) * pts[:, 1])
    if area < 0:
        pts = pts[::-1]
    n = len(pts)
    co = [(x, y, 0.0) for x, y in pts] + [(x, y, h) for x, y in pts]
    faces = [tuple(range(n))[::-1], tuple(range(n, 2 * n))]
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, n + j, n + i))
    bm = _bm_from_lists(co, faces)
    bm.normal_update()
    if bev > 0:
        es = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > 0.6]
        bmesh.ops.bevel(bm, geom=es, offset=bev, segments=seg, affect='EDGES', profile=0.5,
                        clamp_overlap=True)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4],
                          quad_method='BEAUTY', ngon_method='BEAUTY')
    co, faces = _bm_to_lists(bm)
    bm.free()
    uv = uv_box_loops(co, faces, grain, uvoff)
    return Part(co, faces, uv, mat, nmode=nmode, sharp=75.0, wear=wear)


def disc_fan(r, sides, z=0.0, mat='M_Wood', up=True):
    co = [(0, 0, z)] + [(r * math.cos(TAU * j / sides), r * math.sin(TAU * j / sides), z) for j in range(sides)]
    faces = []
    for j in range(sides):
        a, b = 1 + j, 1 + (j + 1) % sides
        faces.append((0, a, b) if up else (0, b, a))
    co = np.array(co)
    uv = []
    for f in faces:
        uv += [co[i][:2] for i in f]
    return Part(co, faces, uv, mat, nmode='flat')


def nail(pos, normal=(0, 0, 1), r=0.007, h=0.003, mat='M_Iron', sides=6, rng=None):
    """Low dome nail head (6 tris), base slightly sunk into the surface."""
    rr = rng or random
    co = [(0, 0, h)]
    ph = rr.uniform(0, TAU)
    for j in range(sides):
        a = ph + TAU * j / sides
        co.append((r * math.cos(a), r * math.sin(a), -0.0015))
    faces = [(0, 1 + j, 1 + (j + 1) % sides) for j in range(sides)]
    co = np.array(co)
    uv = []
    for f in faces:
        uv += [co[i][:2] * 4 + (rr.random(), rr.random()) for i in f]
    p = Part(co, faces, uv, mat, nmode='smooth', sharp=89.0, wear=0.6)
    p.xf(frame_z(normal), pos)
    return p


def bolt(pos, normal=(0, 0, 1), r=0.012, h=0.008, mat='M_Iron', sides=8):
    """Round-head bolt: small chamfered dome (more visible than a nail)."""
    prof = [(0, h), (r * 0.6, h * 0.92), (r, h * 0.45), (r * 1.02, -0.002), (0.0, -0.002)]
    p = lathe(prof, sides, mat, uv='around', sharp=70.0)
    p.faces = p.faces[:-sides]  # drop hidden bottom
    k = sum(len(f) for f in p.faces)
    p.uv = p.uv[:k]
    p.xf(frame_z(normal), pos)
    p.wear = 0.8
    return p


# --------------------------------------------------------------------------- loop topology helpers
def _loop_arrays(faces):
    lens = np.fromiter((len(f) for f in faces), int, len(faces))
    starts = np.concatenate([[0], np.cumsum(lens)[:-1]])
    lv = np.fromiter((i for f in faces for i in f), int, int(lens.sum()))
    lf = np.repeat(np.arange(len(faces)), lens)
    pos = np.arange(len(lv)) - np.repeat(starts, lens)
    nxt = np.repeat(starts, lens) + (pos + 1) % np.repeat(lens, lens)
    prv = np.repeat(starts, lens) + (pos - 1) % np.repeat(lens, lens)
    return lens, starts, lv, lf, nxt, prv


def compute_normals_and_wear(part):
    """Per-loop normals (by part.nmode) + per-vertex wear 0..1 + per-vertex smooth normal."""
    co = part.co
    faces = part.faces
    lens, starts, lv, lf, nxt, prv = _loop_arrays(faces)
    F = len(faces)
    # Newell face normals
    cr = np.cross(co[lv], co[lv[nxt]])
    fnv = np.zeros((F, 3))
    np.add.at(fnv, lf, cr)
    farea = 0.5 * np.linalg.norm(fnv, axis=1)
    fn = nrm(fnv)
    # corner angles
    e1 = nrm(co[lv[nxt]] - co[lv])
    e2 = nrm(co[lv[prv]] - co[lv])
    cang = np.arccos(np.clip((e1 * e2).sum(1), -1, 1))
    V = len(co)
    # incidence lists
    order = np.argsort(lv, kind='stable')
    lv_sorted = lv[order]
    bounds = np.searchsorted(lv_sorted, np.arange(V + 1))
    # smooth vertex normal (angle weighted, all faces)
    vsm = np.zeros((V, 3))
    np.add.at(vsm, lv, fn[lf] * cang[:, None])
    vsm = nrm(vsm)
    L = len(lv)
    ln = np.zeros((L, 3))
    if part.nmode == 'flat':
        ln = fn[lf]
    else:
        cthr = math.cos(math.radians(part.sharp))
        if part.nmode == 'weighted':
            w = (farea[lf] ** 2) * cang
        else:
            w = cang * 1.0
        wn = fn[lf] * w[:, None]
        for v in range(V):
            ls = order[bounds[v]:bounds[v + 1]]
            if len(ls) == 0:
                continue
            if len(ls) == 1:
                ln[ls[0]] = fn[lf[ls[0]]]
                continue
            fns = fn[lf[ls]]
            dots = fns @ fns.T
            mask = dots >= cthr
            acc = mask.astype(float) @ wn[ls]
            ln[ls] = acc
        bad = np.linalg.norm(ln, axis=1) < 1e-12
        ln[bad] = fn[lf[bad]]
        ln = nrm(ln)
    # --- wear: convex dihedral edges + convex corners (angle deficit)
    wear = np.zeros(V)
    if part.wear > 0:
        a = lv
        b = lv[nxt]
        key_min = np.minimum(a, b)
        key_max = np.maximum(a, b)
        keys = key_min * (V + 1) + key_max
        o = np.argsort(keys, kind='stable')
        ks = keys[o]
        same = np.nonzero(ks[1:] == ks[:-1])[0]
        cent = np.zeros((F, 3))
        np.add.at(cent, lf, co[lv])
        cent /= lens[:, None]
        boundary = np.ones(V, bool)
        if len(same):
            l1 = o[same]
            l2 = o[same + 1]
            f1 = lf[l1]
            f2 = lf[l2]
            dih = np.degrees(np.arccos(np.clip((fn[f1] * fn[f2]).sum(1), -1, 1)))
            convex = (fn[f1] * (cent[f2] - cent[f1])).sum(1) < 1e-9
            ew = smoothstep(18.0, 62.0, dih) * convex * 0.24
            va = a[l1]
            vb = b[l1]
            np.maximum.at(wear, va, ew)
            np.maximum.at(wear, vb, ew)
        # boundary vertices (open edges)
        cnt = np.zeros(len(ks), int)
        # edges that appear once are boundary
        uniq, counts = np.unique(ks, return_counts=True)
        bkeys = uniq[counts == 1]
        isb = np.zeros(V, bool)
        if len(bkeys):
            bmin = bkeys // (V + 1)
            bmax = bkeys % (V + 1)
            isb[bmin] = True
            isb[bmax] = True
        angsum = np.zeros(V)
        np.add.at(angsum, lv, cang)
        deficit = np.degrees(TAU - angsum)
        # convexity sign: vertex above mean of neighbours along its normal
        nb = np.zeros((V, 3))
        nbc = np.zeros(V)
        np.add.at(nb, lv, co[lv[nxt]])
        np.add.at(nbc, lv, 1)
        nb /= np.maximum(nbc, 1)[:, None]
        conv = ((co - nb) * vsm).sum(1) > 0
        cw = smoothstep(10.0, 60.0, deficit) * conv * (~isb) * 0.22
        wear = np.clip(wear + cw, 0, 1) * part.wear
    return ln, wear, vsm, farea


# --------------------------------------------------------------------------- AO
def _hemi_dirs(n):
    out = []
    for i in range(n):
        u = (i + 0.5) / n
        # van der Corput
        b = 0
        f = 0.5
        k = i + 1
        while k:
            b += f * (k & 1)
            k >>= 1
            f *= 0.5
        r = math.sqrt(u)
        phi = TAU * b
        out.append((r * math.cos(phi), r * math.sin(phi), math.sqrt(max(0.0, 1 - u))))
    return np.array(out)


def bake_ao(co, faces, vnorm, dist, rays=24, ground=True, seed=0, extra=None):
    """Ray-cast AO per vertex (1 open .. 0 occluded).  extra: optional list of (co, faces)
    additional occluders."""
    allco = co
    allf = list(faces)
    if extra:
        allco = [co]
        off = len(co)
        for eco, ef in extra:
            allco.append(eco)
            allf += [tuple(i + off for i in f) for f in ef]
            off += len(eco)
        allco = np.concatenate(allco)
    bvh = BVHTree.FromPolygons([tuple(c) for c in allco], allf, all_triangles=False, epsilon=0.0)
    H = _hemi_dirs(rays)
    rng = np.random.default_rng(seed)
    ao = np.ones(len(co))
    eps = max(1e-4, dist * 2e-3)
    for v in range(len(co)):
        n = vnorm[v]
        Fm = frame_z(n, rng.normal(size=3))
        D = H @ Fm.T
        p = co[v]
        o = Vector(tuple(p + n * eps))
        occ = 0.0
        for d in D:
            hit_t = None
            if ground and d[2] < -1e-4:
                tg = (p[2] + 1e-5) / (-d[2])
                if tg < dist:
                    hit_t = tg
            loc, nn, idx, t = bvh.ray_cast(o, Vector(tuple(d)), dist)
            if loc is not None and (hit_t is None or t < hit_t):
                hit_t = t
            if hit_t is not None:
                x = hit_t / dist
                occ += 1.0 - x * x
        ao[v] = 1.0 - occ / len(D)
    return ao


# --------------------------------------------------------------------------- finalize
def orient_outward(p, tol=0.06):
    """Unity culls back faces, so a closed piece whose faces point inward is invisible from outside (you see through it).
    For every closed (or nearly closed) linked component of part p: if its signed volume is negative, reverse its faces.
    Vertices are welded by position first (flat-shaded parts do not share vertices between faces). Returns flips made."""
    if not p.faces or len(p.faces) < 4 or p.mat == 'M_Collision':
        return 0
    co = np.asarray(p.co, float)
    key = np.round(co / 1e-4).astype(np.int64)
    _, wid = np.unique(key, axis=0, return_inverse=True)
    wid = wid.ravel()
    nf = len(p.faces)
    # union-find over faces through welded vertices
    parent = list(range(len(_)))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    fw = [[int(wid[i]) for i in f] for f in p.faces]
    for f in fw:
        r0 = find(f[0])
        for v in f[1:]:
            r = find(v)
            if r != r0:
                parent[r] = r0
    comp = {}
    for fi, f in enumerate(fw):
        comp.setdefault(find(f[0]), []).append(fi)
    if len(comp) == 0:
        return 0
    flips = 0
    starts = np.cumsum([0] + [len(f) for f in p.faces])
    uv = np.asarray(p.uv)
    new_faces = list(p.faces)
    new_uv = uv.copy() if len(uv) == starts[-1] else None
    for fl in comp.values():
        if len(fl) < 4:
            continue
        ec = {}
        for fi in fl:
            f = fw[fi]
            for i in range(len(f)):
                a, b = f[i], f[(i + 1) % len(f)]
                if a == b:
                    continue
                e = (a, b) if a < b else (b, a)
                ec[e] = ec.get(e, 0) + 1
        if not ec:
            continue
        open_e = sum(1 for c in ec.values() if c != 2)
        if open_e > tol * len(ec):
            continue
        vol = 0.0
        area = 0.0
        for fi in fl:
            c = co[list(p.faces[fi])]
            for i in range(1, len(c) - 1):
                cr = np.cross(c[i] - c[0], c[i + 1] - c[0])
                vol += float(np.dot(c[0], np.cross(c[i], c[i + 1]))) / 6.0
                area += 0.5 * float(np.linalg.norm(cr))
        # an open sheet (terrain collider, ground patch) can look "almost closed" by edge count; its volume then depends on
        # where the origin is. Only a truly closed piece gives the same volume from a shifted origin.
        sh = np.array([13.7, -9.1, 7.3])
        vol2 = 0.0
        for fi in fl:
            c = co[list(p.faces[fi])] - sh
            for i in range(1, len(c) - 1):
                vol2 += float(np.dot(c[0], np.cross(c[i], c[i + 1]))) / 6.0
        if abs(vol - vol2) > 0.02 * max(abs(vol), 1e-9):
            continue
        if vol < -1e-9 and abs(vol) > 1e-4 * max(area, 1e-6) ** 1.5:
            for fi in fl:
                new_faces[fi] = tuple(reversed(p.faces[fi]))
                if new_uv is not None:
                    a, b = starts[fi], starts[fi + 1]
                    new_uv[a:b] = uv[a:b][::-1]
            flips += 1
    if flips:
        p.faces = new_faces
        if new_uv is not None:
            p.uv = new_uv
    return flips


ORIENT_FLIPS = [0]
ORIENT_LOG = {}
DOUBLE_MATS = ('M_Canvas', 'M_Cloth', 'M_Leather')


def double_open_sheet(p):
    """Open cloth/canvas sheets (tents, awnings, flaps) are seen from both sides; Unity culls back faces, so add the reversed
    copy of every face. Closed cloth pieces (bedrolls, sacks) are left alone."""
    if not isinstance(p.mat, str) or not p.mat.startswith(DOUBLE_MATS) or not p.faces:
        return False
    co = np.asarray(p.co, float)
    key = np.round(co / 1e-4).astype(np.int64)
    _, wid = np.unique(key, axis=0, return_inverse=True)
    wid = wid.ravel()
    ec = {}
    for f in p.faces:
        for i in range(len(f)):
            a, b = int(wid[f[i]]), int(wid[f[(i + 1) % len(f)]])
            if a != b:
                e = (a, b) if a < b else (b, a)
                ec[e] = ec.get(e, 0) + 1
    if ec and sum(1 for c in ec.values() if c != 2) <= 0.02 * len(ec):
        return False
    n = len(co)
    p.co = np.concatenate([co, co])
    uv = np.asarray(p.uv)
    starts = np.cumsum([0] + [len(f) for f in p.faces])
    back_uv = [uv[starts[i]:starts[i + 1]][::-1] for i in range(len(p.faces))]
    p.faces = list(p.faces) + [tuple(n + i for i in reversed(f)) for f in p.faces]
    p.uv = np.concatenate([uv] + back_uv) if back_uv else uv
    for attr in ('sway',):
        v = getattr(p, attr, None)
        if v is not None and len(v) == n:
            setattr(p, attr, np.concatenate([v, v]))
    return True


def finalize(name, parts, collection=None, ao=True, ao_dist=None, ao_rays=24, ground=True, seed=0,
             ao_extra=None):
    """Join parts into one mesh object with custom normals, UVMap and 'Col'."""
    rng = random.Random(seed * 7919 + 13)
    cos = []
    faces = []
    uvs = []
    lns = []
    wears = []
    sways = []
    alphas = []
    vnorms = []
    fmats = []
    aoflag = []
    mats = []
    off = 0
    for p in parts:
        if not p.faces:
            continue
        _nf = orient_outward(p)
        ORIENT_FLIPS[0] += _nf
        if _nf:
            ORIENT_LOG[name] = ORIENT_LOG.get(name, 0) + _nf
        double_open_sheet(p)
        ln, wear, vsm, _ = compute_normals_and_wear(p)
        cos.append(p.co)
        faces.extend(tuple(i + off for i in f) for f in p.faces)
        uvs.append(p.uv)
        lns.append(ln)
        wears.append(wear)
        vnorms.append(vsm)
        sways.append(p.sway if p.sway is not None else np.ones(len(p.co)))
        a = p.alpha if p.alpha is not None else rng.random()
        alphas.append(np.full(len(p.co), a))
        aoflag.append(np.full(len(p.co), bool(p.ao)))
        if isinstance(p.mat, str):
            ml = [p.mat] * len(p.faces)
        else:
            ml = list(p.mat)
        for m in ml:
            if m not in mats:
                mats.append(m)
        fmats.extend(mats.index(m) for m in ml)
        off += len(p.co)
    co = np.concatenate(cos)
    uv = np.concatenate(uvs)
    ln = np.concatenate(lns)
    wear = np.concatenate(wears)
    sway = np.concatenate(sways)
    alpha = np.concatenate(alphas)
    vnorm = np.concatenate(vnorms)
    aof = np.concatenate(aoflag)
    # AO
    if ao:
        if ao_dist is None:
            diag = float(np.linalg.norm(co.max(0) - co.min(0)))
            ao_dist = min(0.8, max(0.04, 0.3 * diag))
        aov = bake_ao(co, faces, vnorm, ao_dist, ao_rays, ground, seed, ao_extra)
        aov = np.where(aof, aov, 1.0)
    else:
        aov = np.ones(len(co))
    G = 1.0 - wear * np.sqrt(np.clip(aov, 0, 1))
    lens = [len(f) for f in faces]
    lv = np.fromiter((i for f in faces for i in f), int, sum(lens))
    col = np.stack([aov[lv], G[lv], sway[lv], alpha[lv]], 1).astype(np.float32)
    # mesh
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(c) for c in co], [], faces)
    assert len(me.loops) == len(lv), 'loop mismatch'
    uvl = me.uv_layers.new(name='UVMap')
    uvl.data.foreach_set('uv', uv.astype(np.float32).ravel())
    ca = me.color_attributes.new('Col', 'FLOAT_COLOR', 'CORNER')
    ca.data.foreach_set('color', col.ravel())
    me.color_attributes.active_color_name = 'Col'
    me.color_attributes.render_color_index = me.color_attributes.active_color_index
    for m in mats:
        me.materials.append(get_material(m))
    me.polygons.foreach_set('material_index', np.asarray(fmats, np.int32))
    me.polygons.foreach_set('use_smooth', np.ones(len(faces), bool))
    me.normals_split_custom_set([tuple(n) for n in ln])
    me.update()
    ob = bpy.data.objects.new(name, me)
    (collection or bpy.context.scene.collection).objects.link(ob)
    ob['tris'] = int(sum(l - 2 for l in lens))
    return ob


def tri_count(ob):
    return sum(len(p.vertices) - 2 for p in ob.data.polygons)
