"""props - procedural camp / workshop props for "Ruins of Aster" (Blender 5.1, bpy).

Usage (from another Blender script):
    import sys; sys.path.insert(0, '/home/claude/work/blender/props'); import props
    ob = props.camp_table()                # -> bpy object at the origin, resting on z=0, front = -Y
    parts = props.lantern()                # -> dict {'body': ob, 'flame': ob}  (flame parented to body)

Importing has NO side effects.  Every builder:
  * builds at the world origin, lowest point on z = 0, front facing -Y, identity transforms,
  * uses only contract material names (M_Wood, M_Iron, M_Canvas, ...),
  * writes UVMap (tiling materials in metres, wood grain along U; atlas materials 0..1),
  * writes colour attribute "Col" (R = AO, G = 1-edge wear, B = sway / 1, A = per-part random),
  * stores the triangle count in ob['tris'].
Common keyword args: name=..., seed=..., collection=None (defaults to the scene collection).
See README.md for the full API, pivots and sub-parts.
"""
import math
import random

import numpy as np

try:
    from . import propgeo as G  # package import
except ImportError:  # plain sys.path import
    import propgeo as G

TAU = G.TAU
FULL_RECT = (0.0, 0.0, 1.0, 1.0)

__all__ = [
    'tent_aframe', 'canopy_awning', 'camp_table', 'stool', 'bench_wood', 'crate_small',
    'crate_large', 'crate_open', 'barrel', 'sack', 'bedroll', 'rope_coil', 'bucket', 'lantern',
    'journal_closed', 'journal_open', 'map_sheet', 'note_sheets', 'flashlight', 'pot_amphora',
    'pot_round', 'pot_small', 'vase_tall', 'brazier', 'shelf_unit', 'workbench', 'tool_set',
    'toolbox', 'cloth_sheet', 'rug', 'banner_pole', 'banner_cloth', 'firepit', 'wheelbarrow',
    'ALL_PROPS',
]


# =========================================================================== helpers
def _rng(seed):
    return random.Random(seed)


def _finish(name, parts, collection, seed, **kw):
    return G.finalize(name, parts, collection=collection, seed=seed, **kw)


def _wobble(part, amp, seed, freq=3.0):
    """Smooth low-frequency displacement (hand-made irregularity)."""
    if amp <= 0:
        return part
    nz = G.Noise3(seed, freq=freq, octaves=1)
    part.co = part.co + nz(part.co) * amp
    return part


def _board(size, center, grain=0, rng=None, bev=0.006, mat='M_Wood', cuts=0, wob=0.0015,
           R=None, sag=0.0, seg=1, wear=1.0):
    """Chamfered wooden board / beam, axis aligned (then optional rotation R about its centre)."""
    rng = rng or random
    p = G.box(size, bev=bev, seg=seg, grain=grain, mat=mat, cuts=cuts, rng=rng, wear=wear)
    if sag:
        L = size[grain]
        t = p.co[:, grain] / L  # -0.5..0.5
        p.co[:, 2] -= sag * (1 - (2 * t) ** 2)
    if wob:
        _wobble(p, wob, rng.randrange(1 << 30), freq=2.0 / max(0.15, max(size)) + 1.5)
    if R is not None:
        p.rot(R)
    p.move(center)
    return p


def _beam(p0, p1, w, h, rng, bev=0.007, mat='M_Wood', up=(0, 0, 1), wob=0.0015, cuts=0,
          extend=0.0, wear=1.0):
    p = G.beam(p0, p1, w, h, bev=bev, mat=mat, up=up, rng=rng, cuts=cuts, extend=extend, wear=wear)
    if wob:
        _wobble(p, wob, rng.randrange(1 << 30), freq=2.5)
    return p


def _nails_line(parts, p0, p1, n, normal, rng, r=0.0065, mat='M_Iron'):
    p0 = np.asarray(p0, float)
    p1 = np.asarray(p1, float)
    for i in range(n):
        t = (i + 0.5) / n if n > 1 else 0.5
        parts.append(G.nail(p0 + (p1 - p0) * t, normal, r=r, mat=mat, rng=rng))


def _rope_path_lashing(center, axis, radius, turns=3, width=0.04, pts_per_turn=10):
    """Helix around an axis (for lashings/wraps)."""
    axis = G.nrm(axis)
    F = G.frame_z(axis)
    P = []
    N = int(turns * pts_per_turn) + 1
    for i in range(N):
        a = TAU * i / pts_per_turn
        z = -width / 2 + width * i / (N - 1)
        P.append(np.asarray(center) + F @ np.array((radius * math.cos(a), radius * math.sin(a), z)))
    return np.array(P)


def _catenary(a, b, sag, n):
    a = np.asarray(a, float)
    b = np.asarray(b, float)
    t = np.linspace(0, 1, n)
    P = a[None] + (b - a)[None] * t[:, None]
    P[:, 2] -= sag * 4 * t * (1 - t)
    return P


def _scale_uv_rect(uv01, rect):
    u0, v0, u1, v1 = rect
    uv = np.asarray(uv01, float)
    return np.stack([u0 + uv[..., 0] * (u1 - u0), v0 + uv[..., 1] * (v1 - v0)], -1)


def _ground(parts):
    """Translate all parts so the lowest vertex is at z = 0."""
    zmin = min(p.co[:, 2].min() for p in parts)
    for p in parts:
        p.co[:, 2] -= zmin
    return parts


# =========================================================================== furniture
def camp_table(length=1.8, depth=0.9, height=0.78, name='P_CampTable', seed=11, collection=None):
    """Trestle camp table: 4 chunky top planks with gaps + nails, X-braced trestle ends,
    long stretcher, aprons with bolts.  Top surface at `height`."""
    rng = _rng(seed)
    P = []
    th = 0.05
    n_pl = 4
    gap = 0.009
    pw = (depth - gap * (n_pl - 1)) / n_pl
    ztop = height
    for i in range(n_pl):
        y = -depth / 2 + pw / 2 + i * (pw + gap)
        L = length + rng.uniform(-0.012, 0.012)
        b = _board((L, pw - 0.002, th), (rng.uniform(-0.01, 0.01), y, ztop - th / 2 + rng.uniform(-0.002, 0.0)),
                   0, rng, bev=0.008, cuts=3, wob=0.002, sag=0.0)
        b.rot(G.rx(rng.uniform(-0.006, 0.006)), (0, y, ztop))
        P.append(b)
    lx = length / 2 - 0.15  # leg x
    ly = depth / 2 - 0.09   # leg y
    lw = 0.075
    zu = ztop - th          # underside of the top
    for sx in (-1, 1):
        for sy in (-1, 1):
            P.append(_beam((sx * lx, sy * ly, 0.0), (sx * lx + rng.uniform(-.004, .004), sy * ly, zu), lw, lw,
                           rng, bev=0.009, up=(0, 1, 0)))
        # end apron (outer face of legs, along Y)
        P.append(_board((0.035, depth - 0.06, 0.10), (sx * (lx + lw / 2 + 0.0175), 0, zu - 0.05), 1, rng,
                        bev=0.006))
        # X braces in the trestle end (one in front of the other)
        zb0, zb1 = 0.14, zu - 0.12
        for k, s in enumerate((-1, 1)):
            xo = sx * (lx + (lw / 2 + 0.013) * (1 if k == 0 else -1))
            P.append(_beam((xo, s * (ly - 0.02), zb0), (xo, -s * (ly - 0.02), zb1), 0.026, 0.055, rng,
                           bev=0.006, up=(1, 0, 0)))
        # lower foot rail between legs (along Y)
        P.append(_board((0.06, 2 * ly - lw, 0.055), (sx * lx, 0, 0.11), 1, rng, bev=0.007))
        # bolts on apron at the legs
        for sy in (-1, 1):
            P.append(G.bolt((sx * (lx + lw / 2 + 0.035), sy * ly, zu - 0.05), (sx, 0, 0), r=0.011))
        for sy in (-1, 1):
            P.append(G.bolt((sx * (lx + lw / 2 + 0.026), sy * (ly - 0.05), 0.14 + 0.03), (sx, 0, 0), r=0.008))
    # side aprons (along X, under the top, inside the legs)
    for sy in (-1, 1):
        P.append(_board((2 * lx - lw, 0.03, 0.085), (0, sy * (ly - lw / 2 + 0.015 - 0.03), zu - 0.0425), 0, rng,
                        bev=0.006))
    # long centre stretcher resting on the foot rails' inner side
    P.append(_board((2 * lx + 0.06, 0.065, 0.06), (0, 0, 0.11 + 0.0575), 0, rng, bev=0.008, cuts=2))
    # nails on the top over the legs / aprons
    for i in range(n_pl):
        y = -depth / 2 + pw / 2 + i * (pw + gap)
        for sx in (-1, 1):
            for k in (-1, 1):
                P.append(G.nail((sx * (lx + 0.01), y + k * pw * 0.28, ztop), (0, 0, 1), r=0.0075, rng=rng))
    return _finish(name, P, collection, seed)


def stool(height=0.46, seat=0.36, name='P_Stool', seed=12, collection=None):
    """Square seat stool with splayed legs and stretchers."""
    rng = _rng(seed)
    P = []
    th = 0.045
    gap = 0.006
    n = 2
    pw = (seat - gap) / n
    for i in range(n):
        y = -seat / 2 + pw / 2 + i * (pw + gap)
        P.append(_board((seat + 0.02, pw, th), (0, y, height - th / 2), 0, rng, bev=0.007))
    a = seat / 2 - 0.06
    splay = 0.05
    zt = height - th
    for sx in (-1, 1):
        for sy in (-1, 1):
            P.append(_beam((sx * (a + splay), sy * (a + splay), 0), (sx * a, sy * a, zt), 0.048, 0.048, rng,
                           bev=0.008, up=(0, 1, 0)))
    # aprons under the seat
    for sy in (-1, 1):
        P.append(_board((2 * a, 0.026, 0.06), (0, sy * a, zt - 0.03), 0, rng, bev=0.005))
    for sx in (-1, 1):
        P.append(_board((0.026, 2 * a, 0.06), (sx * a, 0, zt - 0.03), 1, rng, bev=0.005))
    # low stretchers
    zs = 0.15
    ds = a + splay * (1 - zs / zt)
    P.append(_beam((-ds, -ds + 0.01, zs), (ds, -ds + 0.01, zs), 0.03, 0.03, rng, bev=0.006))
    P.append(_beam((-ds, ds - 0.01, zs), (ds, ds - 0.01, zs), 0.03, 0.03, rng, bev=0.006))
    P.append(_beam((-ds + 0.01, -ds, zs + 0.04), (-ds + 0.01, ds, zs + 0.04), 0.03, 0.03, rng, bev=0.006))
    P.append(_beam((ds - 0.01, -ds, zs + 0.04), (ds - 0.01, ds, zs + 0.04), 0.03, 0.03, rng, bev=0.006))
    for i in range(n):
        y = -seat / 2 + pw / 2 + i * (pw + gap)
        for sx in (-1, 1):
            P.append(G.nail((sx * a, y, height), (0, 0, 1), r=0.006, rng=rng))
    return _finish(name, P, collection, seed)


def bench_wood(length=1.6, height=0.45, depth=0.42, name='P_Bench', seed=13, collection=None):
    """Chunky bench: two thick seat planks on two block trestles (cross beam + 2 legs)."""
    rng = _rng(seed)
    P = []
    th = 0.075
    gap = 0.012
    pw = (depth - gap) / 2
    for i in range(2):
        y = -depth / 2 + pw / 2 + i * (pw + gap)
        b = _board((length + rng.uniform(-0.02, 0.02), pw, th), (rng.uniform(-0.01, 0.01), y, height - th / 2),
                   0, rng, bev=0.012, cuts=3, wob=0.0025, seg=1)
        P.append(b)
    zt = height - th
    lx = length / 2 - 0.2
    for sx in (-1, 1):
        # cross beam under the seat
        P.append(_board((0.11, depth + 0.04, 0.09), (sx * lx, 0, zt - 0.045), 1, rng, bev=0.012))
        for sy in (-1, 1):
            P.append(_board((0.095, 0.095, zt - 0.09), (sx * lx, sy * (depth / 2 - 0.08), (zt - 0.09) / 2), 2, rng,
                            bev=0.012, wob=0.002))
        # foot stretcher
        P.append(_board((0.06, depth - 0.12, 0.06), (sx * lx, 0, 0.09), 1, rng, bev=0.008))
        # dowels/nails on seat over the cross beam
        for i in range(2):
            y = -depth / 2 + pw / 2 + i * (pw + gap)
            P.append(G.nail((sx * lx + 0.025, y, height), (0, 0, 1), r=0.009, rng=rng))
            P.append(G.nail((sx * lx - 0.025, y + 0.04, height), (0, 0, 1), r=0.009, rng=rng))
    P.append(_board((2 * lx, 0.06, 0.07), (0, 0, 0.16), 0, rng, bev=0.009))
    return _finish(name, P, collection, seed)


# =========================================================================== crates
def _crate(size, n_boards, rng, lid=True, frame=False, diag=False, t=0.02, batten=0.055):
    sx, sy, sz = size
    P = []
    gap = 0.006
    bh = (sz - gap * (n_boards - 1)) / n_boards
    # front/back boards (full width)
    for s in (-1, 1):
        for i in range(n_boards):
            z = bh / 2 + i * (bh + gap)
            P.append(_board((sx, t, bh), (0, s * (sy / 2 - t / 2), z), 0, rng, bev=0.004, wob=0.0008))
    # side boards (between front/back)
    for s in (-1, 1):
        for i in range(n_boards):
            z = bh / 2 + i * (bh + gap)
            P.append(_board((t, sy - 2 * t, bh), (s * (sx / 2 - t / 2), 0, z), 1, rng, bev=0.004, wob=0.0008))
    # bottom
    P.append(_board((sx - 2 * t, sy - 2 * t, t), (0, 0, t / 2 + 0.002), 0, rng, bev=0.003, wob=0))
    # corner battens on front/back faces + nails
    bt = 0.022
    for s in (-1, 1):
        yb = s * (sy / 2 + bt / 2)
        for k in (-1, 1):
            xb = k * (sx / 2 - batten / 2)
            P.append(_board((batten, bt, sz), (xb, yb, sz / 2), 2, rng, bev=0.006, wob=0.001))
            for i in range(n_boards):
                z = bh / 2 + i * (bh + gap)
                P.append(G.nail((xb, s * (sy / 2 + bt), z), (0, s, 0), r=0.0055, rng=rng))
        if frame:
            for zc in (batten / 2, sz - batten / 2):
                P.append(_board((sx - 2 * batten, bt, batten), (0, yb, zc), 0, rng, bev=0.006))
        if diag:
            x0 = sx / 2 - batten
            z0 = batten
            P.append(_beam((-x0 + 0.02, yb, z0 + 0.01), (x0 - 0.02, yb, sz - z0 - 0.01), batten * 0.9, bt, rng,
                           bev=0.005, up=(0, s, 0), extend=-0.015))
    # side battens (vertical, inset) on the X faces
    for s in (-1, 1):
        xb = s * (sx / 2 + bt / 2)
        for k in (-1, 1):
            yb = k * (sy / 2 - t - batten / 2 + 0.01)
            P.append(_board((bt, batten, sz - 0.01), (xb, yb, sz / 2), 2, rng, bev=0.006, wob=0.001))
            P.append(G.nail((s * (sx / 2 + bt), yb, sz * 0.3), (s, 0, 0), r=0.0055, rng=rng))
            P.append(G.nail((s * (sx / 2 + bt), yb, sz * 0.75), (s, 0, 0), r=0.0055, rng=rng))
    if lid:
        nl = max(2, n_boards)
        lw = (sy + 2 * bt - gap * (nl - 1)) / nl
        for i in range(nl):
            y = -(sy / 2 + bt) + lw / 2 + i * (lw + gap)
            P.append(_board((sx + 2 * bt, lw, t), (0, y, sz + t / 2), 0, rng, bev=0.004, wob=0.0008))
            for k in (-1, 1):
                P.append(G.nail((k * (sx / 2 - batten / 2), y, sz + t), (0, 0, 1), r=0.0055, rng=rng))
    return P


def crate_small(size=(0.5, 0.38, 0.36), name='P_CrateSmall', seed=21, collection=None):
    """Small lidded crate: horizontal boards, corner battens, nails."""
    rng = _rng(seed)
    P = _crate(size, 3, rng, lid=True)
    return _finish(name, _ground(P), collection, seed)


def crate_large(size=(0.82, 0.6, 0.6), name='P_CrateLarge', seed=22, collection=None):
    """Large lidded crate with batten frame and a diagonal brace on front/back."""
    rng = _rng(seed)
    P = _crate(size, 4, rng, lid=True, frame=True, diag=True, t=0.022, batten=0.065)
    return _finish(name, _ground(P), collection, seed)


def crate_open(size=(0.6, 0.45, 0.38), straw=True, name='P_CrateOpen', seed=23, collection=None):
    """Open crate (no lid) filled with straw (straw uses M_Rope - fibre texture)."""
    rng = _rng(seed)
    sx, sy, sz = size
    P = _crate(size, 3, rng, lid=False)
    if straw:
        t = 0.02
        nx, ny = 14, 11
        nz = G.Noise3(seed + 5, freq=9.0, octaves=2)
        xs = np.linspace(-sx / 2 + t, sx / 2 - t, nx)
        ys = np.linspace(-sy / 2 + t, sy / 2 - t, ny)
        X, Y = np.meshgrid(xs, ys)
        Z = np.full_like(X, sz * 0.86)
        pts = np.stack([X, Y, Z], -1)
        d = nz(pts)
        ex = np.minimum(np.abs(X) / (sx / 2 - t), 1)
        ey = np.minimum(np.abs(Y) / (sy / 2 - t), 1)
        edge = np.maximum(ex, ey)
        Z = Z + 0.03 * d[..., 0] + 0.035 * (1 - edge ** 3) - 0.01 * edge
        pts = np.stack([X + d[..., 1] * 0.004, Y + d[..., 2] * 0.004, Z], -1)
        g = G.grid(pts, mat='M_Rope', nmode='smooth', wear=0)
        g.uv = g.uv * np.array((1.0, 1.0)) + (0.3, 0.1)
        P.append(g)
        # loose straws: thin double-sided ribbons poking out
        for k in range(26):
            a = rng.uniform(0, TAU)
            px = rng.uniform(-sx / 2 + 0.05, sx / 2 - 0.05)
            py = rng.uniform(-sy / 2 + 0.05, sy / 2 - 0.05)
            if k < 10:  # hanging over an edge
                side = rng.choice([(1, 0), (-1, 0), (0, 1), (0, -1)])
                px = side[0] * (sx / 2 - 0.02) if side[0] else px
                py = side[1] * (sy / 2 - 0.02) if side[1] else py
                a = math.atan2(side[1], side[0])
            L = rng.uniform(0.07, 0.15)
            w = 0.006
            z0 = sz * 0.88
            dirv = np.array((math.cos(a), math.sin(a), 0))
            perp = np.array((-dirv[1], dirv[0], 0))
            p0 = np.array((px, py, z0))
            drop = rng.uniform(0.01, 0.05) if k >= 10 else rng.uniform(0.04, 0.09)
            mid = p0 + dirv * L * 0.5 + (0, 0, 0.02)
            p1 = p0 + dirv * L + (0, 0, -drop + 0.02)
            pts = np.array([[p0 - perp * w / 2, mid - perp * w / 2, p1 - perp * w * 0.2],
                            [p0 + perp * w / 2, mid + perp * w / 2, p1 + perp * w * 0.2]])
            r = G.grid(pts, mat='M_Rope', wear=0)
            P.append(r)
            P.append(r.copy().flip())
    return _finish(name, _ground(P), collection, seed)


# =========================================================================== registry
ALL_PROPS = [
    'camp_table', 'stool', 'bench_wood', 'crate_small', 'crate_large', 'crate_open',
]
