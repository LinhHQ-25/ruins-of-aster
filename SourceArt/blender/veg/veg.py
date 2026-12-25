"""veg - procedural stylised vegetation, rocks and cliffs for "Ruins of Aster".

Usage (from another Blender 5.1 script):
    import sys; sys.path.insert(0, '/home/claude/work/blender/veg'); import veg
    t = veg.tree_broadleaf(seed=3, height=8.0, lod=0)     # -> bpy.types.Object

Importing has NO side effects.  Every builder:
  * builds at the world origin, lowest point on z = 0 (origin = base centre), front = -Y,
    identity transforms (nothing to apply),
  * uses only contract material names (M_Foliage, M_Grass, M_Ivy, M_Lily, M_Bark, M_Rock),
  * writes UV map "UVMap" (atlas materials 0..1; M_Bark / M_Rock in metres),
  * writes FLOAT_COLOR point attribute "Col" (linear): R = baked AO, G = 1 - edge wear,
    B = wind sway weight (0 trunk base .. 1 leaf tips), A = per-cluster random,
  * writes custom split normals (foliage normals point away from the clump centres:
    do NOT flip them on back faces in the Unity shader),
  * stores the triangle count in ob['tris'] and the generator name/seed in ob['veg'].
Common keyword args: name=None, collection=None (None -> current context collection).
See README.md for details.  All randomness is seeded (numpy default_rng).
"""
import math
import numpy as np

import bpy

try:  # package-style import
    from . import veg_geo as G
    from . import veg_mat as M
    from . import veg_atlas as A
except ImportError:  # plain sys.path import
    import veg_geo as G
    import veg_mat as M
    import veg_atlas as A

__all__ = ['tree_broadleaf', 'tree_tall', 'tree_ancient', 'tree_young', 'far_tree', 'bush', 'fern', 'leafy_plant',
           'grass_tuft', 'flowers', 'reeds', 'ivy_curtain', 'ivy_strand', 'lily_pads', 'rock',
           'cliff_segment', 'ledge_greenery', 'ASSETS']

UP = np.array([0.0, 0.0, 1.0])
normalize = G.normalize


def _rng(seed, salt=0):
    return np.random.default_rng([int(seed) & 0x7FFFFFFF, int(salt)])


def _uv(tex, reg, inset=3.0):
    u0, v0, u1, v1 = A.uv_rect(tex, reg)
    s = float(A.ATLAS[tex]["size"])
    e = inset / s
    return (u0 + e, v0 + e, u1 - e, v1 - e)


def _finish(geo, name, kind, seed, collection=None, extra=None):
    props = {"veg": "%s:%s" % (kind, seed)}
    if extra:
        props.update(extra)
    ob = G.finalize(geo, name, M.get_material, link=False, props=props)
    coll = collection or bpy.context.collection or bpy.context.scene.collection
    coll.objects.link(ob)
    return ob


def _scale_geo(geo, s, metre_mats=("M_Bark", "M_Rock")):
    V, N, C = geo.arrays()
    geo.set_arrays(V=V * s)
    idx = [geo.mats.index(m) for m in metre_mats if m in geo.mats]
    if idx and abs(s - 1) > 1e-6:
        geo.FUV = [tuple((u * s, v * s) for (u, v) in uv) if fm in idx else uv
                   for uv, fm in zip(geo.FUV, geo.FM)]


def _sub_colors(geo, start_v, fn):
    """Apply fn(V, N, C) -> C to vertices from start_v on."""
    V, N, C = geo.arrays()
    C[start_v:] = fn(V[start_v:], N[start_v:], C[start_v:])
    geo.set_arrays(C=C)


# ====================================================================== canopy
class Clump:
    def __init__(self, c, r, rng, axis_xy, flat=0.55, lumps=6, squash=0.86):
        self.c = np.asarray(c, float)
        self.r = float(r)
        self.sq = float(squash)
        self.a = float(rng.uniform(0, 1))
        out = self.c.copy()
        out[:2] -= axis_xy
        out[2] = 0
        out = normalize(out) if np.linalg.norm(out) > 1e-6 else np.zeros(3)
        cs = [self.c + np.array([0, 0, -0.08 * r])]
        rs = [0.70 * r]
        for i in range(lumps):
            d = normalize(G.rand_unit(rng) + 0.7 * out + 0.55 * UP)
            cs.append(self.c + d * r * rng.uniform(0.42, 0.60))
            rs.append(r * rng.uniform(0.34, 0.52))
        self.cs = np.array(cs)
        self.rs = np.array(rs)
        self.k = 0.16 * r
        self.flat = flat

    def sdf(self, p):
        q = p.copy()
        q[:, 2] = self.c[2] + (p[:, 2] - self.c[2]) / self.sq
        d = G.sdf_spheres(q, self.cs, self.rs, self.k) * self.sq
        floor = (self.c[2] - self.flat * self.r) - p[:, 2]
        return G.smax(d, floor, 0.12 * self.r)

    def surface(self, dirs):
        t = G.star_surface(self.sdf, self.c, dirs, self.r * 2.2)
        return self.c + dirs * t[:, None]


def _blob_mesh(geo, clump_list, centre, subdiv, sdf, rmax, canopy_c, a_val, wind_fn,
               radial_w=0.55, canopy_w=0.2, tex_scale=None, mat="M_Foliage", z_floor=None):
    """Star-shaped blob surface around `centre` (icosphere directions)."""
    D, F = G.icosphere(subdiv)
    t = G.star_surface(sdf, centre, D, rmax)
    P = centre + D * t[:, None]
    if z_floor is not None:
        P[:, 2] = np.maximum(P[:, 2], z_floor)
    # geometric normals
    fn = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    vn = np.zeros_like(P)
    for k in range(3):
        np.add.at(vn, F[:, k], fn)
    vn = normalize(vn)
    rad = normalize(P - centre)
    crad = normalize(P - canopy_c)
    N = normalize(vn * (1 - radial_w) + rad * radial_w + crad * canopy_w + UP * 0.08)
    C = np.ones((len(P), 4))
    C[:, 2] = wind_fn(P)
    C[:, 3] = a_val
    # box-projected UVs into the blobFill region
    u0, v0, u1, v1 = _uv("T_Foliage_A", "blobFill", 4)
    span = (tex_scale or (2.2 * float(np.max(t))))
    faces, fuv = [], []
    for f in F:
        n = fn[f[0]] if False else np.cross(P[f[1]] - P[f[0]], P[f[2]] - P[f[0]])
        ax = int(np.argmax(np.abs(n)))
        a, b = [(1, 2), (0, 2), (0, 1)][ax]
        uvs = []
        for i in f:
            q = (P[i] - centre) / span + 0.5
            uu, vv = np.clip(q[a], 0, 1), np.clip(q[b], 0, 1)
            uvs.append((u0 + (u1 - u0) * uu, v0 + (v1 - v0) * vv))
        faces.append(tuple(f))
        fuv.append(tuple(uvs))
    geo.add(P, N, C, faces, fuv, mat, occluder=True, tag=1)
    return P


def _canopy_cards(geo, rng, clump, clumps, canopy_c, n_cards, size, sprites, wind_in, wind_out,
                  fold=0.0, n_sprigs=0, sprig_len=1.0, under_bias=0.75, size_jit=(0.85, 1.15)):
    """Leaf cards scattered over one clump surface."""
    others = [o for o in clumps if o is not clump]
    names, probs = zip(*sprites)
    probs = np.array(probs) / np.sum(probs)
    made = 0
    tries = 0

    def nfn(pts):
        return normalize(normalize(pts - clump.c) * 0.85 + normalize(pts - canopy_c) * 0.15 + UP * 0.10)

    def cfn_factory(base_wind, tip_wind, a_val):
        def cfn(pts, tu, tv):
            C = np.ones((len(pts), 4))
            d = np.linalg.norm(pts - clump.c, axis=1) / clump.r
            C[:, 2] = np.clip(base_wind + (tip_wind - base_wind) * np.clip((d - 0.6) / 0.7, 0, 1), 0, 1)
            C[:, 3] = a_val
            return C
        return cfn

    while made < n_cards and tries < n_cards * 6:
        tries += 1
        d = G.rand_unit(rng)
        if d[2] < -0.3 and rng.uniform() > under_bias:
            continue
        p = clump.surface(d[None])[0]
        # skip points buried inside neighbouring clumps
        if any(np.linalg.norm(p - o.c) < o.r * 0.82 for o in others):
            continue
        p = clump.c + (p - clump.c) * rng.uniform(0.94, 1.08)
        n = normalize(d + 0.8 * G.rand_unit(rng))
        if np.dot(n, d) < 0.15:
            n = normalize(n + d)
        up_p = UP - n * np.dot(UP, n)
        if np.linalg.norm(up_p) < 1e-3:
            up_p = G.any_perp(n)
        up_p = normalize(up_p)
        side = np.cross(up_p, n)
        roll = rng.normal(0, 0.45)
        av = normalize(up_p * math.cos(roll) + side * math.sin(roll))
        au = normalize(np.cross(av, n))
        s = size * rng.uniform(*size_jit)
        reg = names[rng.choice(len(names), p=probs)]
        a_val = float(np.clip(clump.a + rng.normal(0, 0.06), 0, 1))
        G.quad_card(geo, p, au, av, s, s, _uv("T_Foliage_A", reg), "M_Foliage", normals=nfn,
                    colors=cfn_factory(wind_in, wind_out, a_val), fold=fold, tag=2)
        made += 1
    # sprigs on the rim (break the outline)
    for i in range(n_sprigs):
        for _ in range(10):
            d = G.rand_unit(rng)
            if -0.55 < d[2] < 0.35:
                break
        p_surf = clump.surface(d[None])[0]
        if any(np.linalg.norm(p_surf - o.c) < o.r * 0.9 for o in others):
            continue
        base = clump.c + (p_surf - clump.c) * 0.72
        av = normalize(d + np.array([0, 0, -0.2 + rng.uniform(-0.2, 0.3)]))
        rnd = G.rand_unit(rng)
        n = normalize(np.cross(av, rnd))
        au = normalize(np.cross(av, n))
        L = sprig_len * rng.uniform(0.85, 1.15)
        a_val = float(np.clip(clump.a + rng.normal(0, 0.1), 0, 1))
        G.quad_card(geo, base, au, av, L * 0.5, L, _uv("T_Foliage_A", "sprig"), "M_Foliage", normals=nfn,
                    colors=cfn_factory(wind_in, 1.0, a_val), pivot='bottom', segs_v=2,
                    bend=-0.12, bend_axis=UP, tag=2)


# ====================================================================== trees
TREE_KINDS = {
    #             fork frac   trunk r0  canopy ctr  canopy rx, rz  clumps    clump r  limbs  lean  flare
    'broadleaf': dict(fork=(0.34, 0.42), r0=0.034, cz=0.66, rx=0.38, rz=0.30, n=(8, 10), rc=0.18,
                      limbs=(2, 3), lean=0.07, flare=0.55, low_branches=(0, 0), top=1.08),
    'tall':      dict(fork=(0.56, 0.64), r0=0.025, cz=0.82, rx=0.27, rz=0.13, n=(6, 8), rc=0.135,
                      limbs=(2, 3), lean=0.04, flare=0.5, low_branches=(0, 1), top=1.0),
    'young':     dict(fork=(0.40, 0.50), r0=0.030, cz=0.70, rx=0.32, rz=0.22, n=(4, 6), rc=0.20,
                      limbs=(2, 3), lean=0.05, flare=0.35, low_branches=(0, 0), top=1.05),
    # old-growth emergent giant: buttress roots, long clear bole, broad layered umbrella crown, hanging lianas
    'ancient':   dict(fork=(0.58, 0.64), r0=0.043, cz=0.82, rx=0.43, rz=0.10, n=(15, 18), rc=0.098,
                      limbs=(4, 5), lean=0.02, flare=2.6, low_branches=(0, 1), top=0.95, budget=1.7, lianas=(14, 20)),
    # the two giants that carry the spiral stair and the canopy decks: same family, but a compact root flare (the stair
    # winds 3-4 m from the axis), a much higher fork (no limb at head height over the decks), no low side branches and a
    # smooth, finely fluted bole
    'stairgiant': dict(fork=(0.74, 0.78), r0=0.04, cz=0.9, rx=0.40, rz=0.10, n=(15, 18), rc=0.095,
                      limbs=(4, 5), lean=0.0, flare=0.75, low_branches=(0, 0), top=0.95, budget=1.7, lianas=(6, 8)),
}

TREE_BUDGET = {0: 5950, 1: 1490, 2: 298}

LOD_CFG = {
    #   trunk sides, limb sides, twig sides, ring step(m), blob subdiv, cards/clump scale, fold, sprigs
    0: dict(ts=12, ls=8, ss=6, step=0.42, sub=2, cards=1.0, fold=0.10, sprigs=3, merged=False),
    1: dict(ts=8, ls=6, ss=4, step=0.9, sub=1, cards=0.55, fold=0.0, sprigs=1, merged=False),
    2: dict(ts=5, ls=4, ss=3, step=2.5, sub=1, cards=0.0, fold=0.0, sprigs=0, merged=True),
}


def _tree_geo(seed, H, kind, lod, far=False):
    P = TREE_KINDS[kind]
    rng = _rng(seed, {'broadleaf': 1, 'tall': 2, 'young': 3, 'ancient': 5, 'stairgiant': 6}[kind])
    cfg = dict(LOD_CFG[min(lod, 2)])
    if kind == 'stairgiant':                    # seen up close from the stair: rounder, smoother bole
        cfg['ts'] = {0: 20, 1: 12, 2: 6}[min(lod, 2)]
        cfg['step'] = {0: 0.3, 1: 0.7, 2: 2.5}[min(lod, 2)]
    geo = G.Geo()
    # ---------------------------------------------------------- canopy layout
    lean_dir = rng.uniform(0, 2 * math.pi)
    lean = H * P['lean'] * rng.uniform(0.4, 1.0)
    lx, ly = math.cos(lean_dir) * lean, math.sin(lean_dir) * lean
    Cz = H * P['cz']
    C = np.array([lx, ly, Cz])
    rx, rz = H * P['rx'], H * P['rz']
    rc = H * P['rc']
    n = int(rng.integers(P['n'][0], P['n'][1] + 1))
    axis_xy = np.array([lx, ly])
    centres, radii = [], []
    centres.append(C + np.array([rng.normal(0, 0.05 * rx), rng.normal(0, 0.05 * rx), 0.72 * rz]))
    radii.append(rc * P['top'] * rng.uniform(1.0, 1.12))
    n_low = int(round((n - 1) * 0.6))
    n_up = n - 1 - n_low
    az0 = rng.uniform(0, 2 * math.pi)
    for i in range(n_low):
        az = az0 + 2 * math.pi * i / n_low + rng.normal(0, 0.22)
        rr = rx * rng.uniform(0.70, 0.88)
        centres.append(C + np.array([rr * math.cos(az), rr * math.sin(az), -0.22 * rz + rng.normal(0, 0.12 * rz)]))
        radii.append(rc * rng.uniform(0.86, 1.08))
    az1 = az0 + math.pi / max(n_low, 1)
    for i in range(n_up):
        az = az1 + 2 * math.pi * i / n_up + rng.normal(0, 0.3)
        rr = rx * rng.uniform(0.38, 0.52)
        centres.append(C + np.array([rr * math.cos(az), rr * math.sin(az), 0.30 * rz + rng.normal(0, 0.08 * rz)]))
        radii.append(rc * rng.uniform(0.92, 1.1))
    # optional low side branches with small clumps (tall trees)
    lowb = int(rng.integers(P['low_branches'][0], P['low_branches'][1] + 1))
    fork_t = rng.uniform(*P['fork'])
    F = np.array([lx * 0.8, ly * 0.8, H * fork_t])
    low_specs = []
    for i in range(lowb):
        az = rng.uniform(0, 2 * math.pi)
        zt = H * fork_t * rng.uniform(0.55, 0.7)
        rr = rx * rng.uniform(0.75, 0.95)
        cc = np.array([math.cos(az) * rr + lx * 0.5, math.sin(az) * rr + ly * 0.5, zt + rc * 0.9])
        centres.append(cc)
        radii.append(rc * rng.uniform(0.55, 0.68))
        low_specs.append((len(centres) - 1, zt))
    clumps = [Clump(c, r, rng, axis_xy, lumps=6 if lod == 0 else 4) for c, r in zip(centres, radii)]

    # ---------------------------------------------------------- skeleton
    r0 = H * P['r0'] * rng.uniform(0.92, 1.08)
    trunk_ctrl = [np.array([0, 0, 0.0]),
                  np.array([lx * 0.15 + rng.normal(0, 0.03 * H), ly * 0.15 + rng.normal(0, 0.03 * H), F[2] * 0.33]),
                  np.array([lx * 0.55 + rng.normal(0, 0.025 * H), ly * 0.55 + rng.normal(0, 0.025 * H), F[2] * 0.68]),
                  F, F + np.array([0, 0, 0.08 * H])]
    tpath = G.catmull(trunk_ctrl, 120)
    seg = np.linalg.norm(np.diff(tpath, axis=0), axis=1)
    s_all = np.concatenate([[0], np.cumsum(seg)])
    Lt = s_all[-1]
    nring = max(4, int(Lt / cfg['step']) + 1) + (3 if lod == 0 else (1 if lod == 1 else 0))
    sk = Lt * (np.linspace(0, 1, nring) ** 1.45)
    ring_pts = np.stack([np.interp(sk, s_all, tpath[:, k]) for k in range(3)], 1)
    zt = ring_pts[:, 2]
    tt = sk / Lt
    rad = r0 * (1.0 - 0.38 * tt) * (1 + 0.55 * np.exp(-zt / (0.05 * H)))
    rad[-1] *= 0.75
    n_roots = int(rng.integers(4, 7))
    ph = rng.uniform(0, 2 * math.pi) + np.arange(n_roots) * 2 * math.pi / n_roots + rng.normal(0, 0.25, n_roots)
    amp = rng.uniform(0.6, 1.0, n_roots)
    zf = 0.06 * H
    flare = P['flare']

    def lobes(i, th):
        e = math.exp(-zt[i] / zf)
        L = np.zeros_like(th)
        for k in range(n_roots):
            L += amp[k] * np.maximum(0.0, np.cos(th - ph[k])) ** 6
        # gentle fluting all the way up (stylised twisted trunk)
        fl = 0.035 * np.cos(n_roots * th + 1.3) * (1 - e)
        return 1.0 + flare * e * L + fl
    twist = 0.35 / max(H * 0.3, 1.0)
    u_rep = max(1, int(round(2 * math.pi * r0 * 1.15)))
    trunk_w = 0.10 * tt ** 2
    G.tube(geo, ring_pts, rad, cfg['ts'], "M_Bark", u_rep=u_rep, wind=trunk_w, lobes=lobes,
           cap_start=True, cap_end=True, twist=twist, tag=0, t0=UP)
    trunk_dir = normalize(F - ring_pts[-4 if len(ring_pts) > 4 else 0])

    # assign clumps (excluding low ones) to limbs
    main_ids = [i for i in range(len(clumps)) if i not in [s[0] for s in low_specs]]
    n_limbs = int(rng.integers(P['limbs'][0], P['limbs'][1] + 1))
    n_limbs = min(n_limbs, len(main_ids))
    la0 = rng.uniform(0, 2 * math.pi)
    limb_az = [la0 + 2 * math.pi * k / n_limbs for k in range(n_limbs)]
    groups = [[] for _ in range(n_limbs)]
    for i in main_ids:
        d = clumps[i].c - F
        if np.hypot(d[0], d[1]) < 0.25 * rx:      # central/top clump: smallest group
            groups[int(np.argmin([len(g) for g in groups]))].append(i)
            continue
        az = math.atan2(d[1], d[0])
        k = int(np.argmin([abs((az - a + math.pi) % (2 * math.pi) - math.pi) for a in limb_az]))
        groups[k].append(i)
    for k in range(n_limbs):  # ensure non-empty
        if not groups[k]:
            big = int(np.argmax([len(g) for g in groups]))
            groups[k].append(groups[big].pop())
    r_fork = rad[-2] * 1.0
    total = sum(len(g) for g in groups)
    v_fork = Lt
    for k, g in enumerate(groups):
        cen = np.mean([clumps[i].c for i in g], axis=0)
        E = F + (cen - F) * np.array([0.5, 0.5, 0.42])
        rl0 = r_fork * math.sqrt(len(g) / total) * 1.05
        rl1 = rl0 * 0.62
        d0 = normalize(trunk_dir * 0.6 + normalize(E - F) * 0.4)
        Ld = np.linalg.norm(E - F)
        p0 = F - trunk_dir * rl0 * 1.2
        lpath = G.bezier(p0, F + d0 * Ld * 0.45, E - normalize(cen - E) * Ld * 0.25, E,
                         max(3, int(Ld / cfg['step']) + 2))
        nn = len(lpath)
        lr = np.linspace(rl0, rl1, nn)
        lw = np.linspace(0.10, 0.32, nn)
        G.tube(geo, lpath, lr, cfg['ls'], "M_Bark", u_rep=1, v0=v_fork, wind=lw, cap_end=True, tag=0)
        if lod >= 2:
            continue
        ldir = normalize(lpath[-1] - lpath[-2])
        for i in g:
            cl = clumps[i]
            tgt = cl.c + np.array([0, 0, -0.15 * cl.r])
            Ls = np.linalg.norm(tgt - E)
            if Ls < 0.3:
                continue
            rs0 = rl1 * math.sqrt(1.0 / len(g)) * 1.1
            p0 = E - ldir * rs0
            ctrl1 = E + ldir * Ls * 0.35
            ctrl2 = tgt - normalize(tgt - E) * Ls * 0.35 + np.array([0, 0, -0.1 * Ls])
            spath = G.bezier(p0, ctrl1, ctrl2, tgt, max(3, int(Ls / cfg['step']) + 2))
            sr = np.linspace(rs0, max(0.02, rs0 * 0.3), len(spath))
            G.tube(geo, spath, sr, cfg['ss'], "M_Bark", u_rep=1, wind=np.linspace(0.32, 0.5, len(spath)),
                   cap_end=True, tag=0)
    # low side branches
    for ci, zb in low_specs:
        cl = clumps[ci]
        idx = int(np.argmin(np.abs(ring_pts[:, 2] - zb)))
        b0 = ring_pts[idx]
        tgt = cl.c + np.array([0, 0, -0.2 * cl.r])
        Ls = np.linalg.norm(tgt - b0)
        rb = rad[idx] * 0.42
        dir0 = normalize(normalize(tgt - b0) + UP * 0.6)
        bpath = G.bezier(b0, b0 + dir0 * Ls * 0.4, tgt - np.array([0, 0, 0.25 * Ls]), tgt,
                         max(3, int(Ls / cfg['step']) + 2))
        G.tube(geo, bpath, np.linspace(rb, rb * 0.3, len(bpath)), cfg['ls'] if lod < 2 else 3, "M_Bark",
               u_rep=1, wind=np.linspace(0.08, 0.4, len(bpath)), cap_end=True, tag=0)

    # ---------------------------------------------------------- foliage volumes
    zs = np.array([c.c[2] for c in clumps])
    zlo, zhi = (zs - np.array([c.r for c in clumps])).min(), (zs + np.array([c.r for c in clumps])).max()

    def wind_blob(Pp):
        return np.clip(0.45 + 0.35 * G.smoothstep(zlo, zhi, Pp[:, 2])
                       + 0.2 * np.clip(np.hypot(Pp[:, 0] - lx, Pp[:, 1] - ly) / (rx + rc), 0, 1), 0, 1)
    v_blob0 = geo.nv
    if not cfg['merged']:
        for cl in clumps:
            _blob_mesh(geo, clumps, cl.c, cfg['sub'], cl.sdf, cl.r * 2.2, C, cl.a, wind_blob, radial_w=0.72,
                       canopy_w=0.15)
    else:
        cs = np.array([c.c for c in clumps])
        rs = np.array([c.r for c in clumps]) * 0.98
        core_c = C + np.array([0, 0, 0.1 * rz])
        cs2 = np.vstack([cs, core_c[None]])
        rs2 = np.concatenate([rs, [min(rx, rz) * 0.9]])
        k = rc * 0.25

        def msdf(p):
            d = G.sdf_spheres(p, cs2, rs2, k)
            return G.smax(d, (zlo + 0.25 * rc) - p[:, 2], 0.2 * rc)
        _blob_mesh(geo, clumps, core_c, 1, msdf, (rx + rc) * 2.5, C, 0.5, wind_blob, radial_w=0.75,
                   canopy_w=0.0)
    v_cards0 = geo.nv
    # ---------------------------------------------------------- leaf cards
    card = rc * (0.92 if kind != 'young' else 0.95)
    sprites = [("clusterA", 0.45), ("clusterB", 0.40), ("clusterSmall", 0.15)]
    if not cfg['merged']:
        budget = TREE_BUDGET[min(lod, 2)] * P.get('budget', 1.0) - geo.tris()
        tpc = 4 if cfg['fold'] else 2
        sz = card * (1.0 if lod == 0 else 1.3)
        want = []
        for cl in clumps:
            area = 4 * math.pi * cl.r ** 2
            want.append(cfg['cards'] * 2.0 * area / (sz * sz))
        sprig_tris = len(clumps) * cfg['sprigs'] * 4
        scale = min(1.0, (budget - sprig_tris - 20) / max(1.0, tpc * sum(want)))
        for cl, w in zip(clumps, want):
            _canopy_cards(geo, rng, cl, clumps, C, int(w * scale), sz, sprites, 0.55, 1.0, fold=cfg['fold'],
                          n_sprigs=cfg['sprigs'], sprig_len=cl.r * 0.7)
    else:
        # LOD2 / far: a few big cards around the merged hull
        n_big = 34 if not far else 26
        big = Clump(C, (rx + rz) * 0.5, rng, axis_xy)
        # use merged surface by raymarching the clump union
        cs = np.array([c.c for c in clumps])
        rs = np.array([c.r for c in clumps])

        class _Hull:
            pass
        hull = _Hull()
        hull.c = C + np.array([0, 0, 0.1 * rz])
        hull.r = (rx + rc)
        hull.a = 0.5
        hull.surface = lambda dirs: hull.c + dirs * G.star_surface(
            lambda p: G.sdf_spheres(p, np.vstack([cs, hull.c[None]]), np.concatenate([rs, [min(rx, rz) * 0.9]]),
                                    rc * 0.25), hull.c, dirs, (rx + rc) * 2.5)[:, None]
        _canopy_cards(geo, rng, hull, [hull], C, n_big, rc * 1.25, sprites, 0.55, 1.0, fold=0.0,
                      size_jit=(0.9, 1.15))
    # ---------------------------------------------------------- lianas hanging from the crown (old-growth trees)
    if 'lianas' in P and lod <= 1:
        n_l = int(rng.integers(P['lianas'][0], P['lianas'][1] + 1)) // (1 if lod == 0 else 2)
        for k in range(n_l):
            cl = clumps[int(rng.integers(0, len(clumps)))]
            ang = rng.uniform(0, 2 * math.pi)
            off = np.array([math.cos(ang), math.sin(ang), 0.0]) * cl.r * rng.uniform(0.35, 0.8)
            top = cl.c + off + np.array([0, 0, -0.55 * cl.r])
            length = float(min(top[2] - 0.12 * H, H * rng.uniform(0.16, 0.34)))
            if length < 1.5:
                continue
            _hanging_strand(geo, rng, top, length, np.array([math.cos(ang), math.sin(ang), 0.0]),
                            width=rng.uniform(0.4, 0.62), sway=0.25, wind_top=0.35, a_val=rng.uniform(0.3, 0.7), bulge=0.12)
    # ---------------------------------------------------------- normalise height, bake
    V, N, Cc = geo.arrays()
    V[:, 2] = np.maximum(V[:, 2], 0.0)
    geo.set_arrays(V=V)
    zmax = V[:, 2].max()
    _scale_geo(geo, H / zmax)
    G.bake_ao(geo, rays=16 if lod == 0 else 10, max_dist=0.16 * H, ground=True, ground_weight=0.5, strength=0.7)
    # canopy depth darkening (underside / inner leaves), keeps trunk untouched
    V, N, Cc = geo.arrays()
    s = H / zmax
    fol = np.arange(len(V)) >= v_blob0
    h01 = G.smoothstep(zlo * s, zhi * s, V[:, 2])
    inner = np.clip(np.einsum('ij,ij->i', N, normalize(V - C * s)) * 0.5 + 0.5, 0, 1)
    dark = (0.70 + 0.30 * h01) * (0.85 + 0.15 * inner)
    Cc[fol, 0] = Cc[fol, 0] * dark[fol]
    geo.set_arrays(C=Cc)
    return geo


def _tree(kind, seed, height, lod, name, collection, far=False):
    geo = _tree_geo(seed, height, kind, lod, far=far)
    nm = name or "VEG_%s_s%d_LOD%d" % (kind.capitalize(), seed, lod)
    return _finish(geo, nm, "tree_" + kind, seed, collection, {"lod": lod})


def tree_broadleaf(seed=0, height=8.0, lod=0, name=None, collection=None):
    """Hero broadleaf tree (LOD0 <= 6000 tris, LOD1 <= 1500, LOD2 <= 300). Materials M_Bark, M_Foliage."""
    return _tree('broadleaf', seed, height, lod, name, collection)


def tree_tall(seed=0, height=14.0, lod=0, name=None, collection=None):
    """Tall emergent background tree, long bare trunk and high flat canopy."""
    return _tree('tall', seed, height, lod, name, collection)


def tree_young(seed=0, height=4.5, lod=0, name=None, collection=None):
    """Small young tree for courtyard planters."""
    return _tree('young', seed, height, lod, name, collection)


def tree_ancient(seed=0, height=30.0, lod=0, name=None, collection=None):
    """Old-growth emergent giant (25-35 m): buttress roots, clear bole, umbrella crown, lianas (M_Ivy)."""
    return _tree('ancient', seed, height, lod, name, collection)


def tree_stairgiant(seed=0, height=27.0, lod=0, name=None, collection=None):
    """Giant carrying the forest spiral stair / canopy deck: compact flare, high fork, smooth bole."""
    return _tree('stairgiant', seed, height, lod, name, collection)


def far_tree(seed=0, height=12.0, name=None, collection=None, kind='tall'):
    """<= 200 tris silhouette tree for distant forest rings (merged hull + a few big cards)."""
    geo = _far_tree_geo(seed, height, kind)
    nm = name or "VEG_FarTree_s%d" % seed
    return _finish(geo, nm, "far_tree", seed, collection)


def _far_tree_geo(seed, H, kind):
    geo = _tree_geo(seed, H, kind, 2, far=True)
    # trim cards until within budget
    while geo.tris() > 200:
        # remove last card (cards are quads at the end; 4 verts)
        last = geo.F[-1]
        if len(last) != 4:
            break
        geo.F.pop()
        geo.FUV.pop()
        geo.FM.pop()
        geo.occ.pop()
    return geo


# ====================================================================== bush
def _bush_geo(seed, size, lod):
    rng = _rng(seed, 10)
    geo = G.Geo()
    S = size
    n = int(rng.integers(3, 6))
    cs, rs = [], []
    for i in range(n):
        a = rng.uniform(0, 2 * math.pi)
        r = rng.uniform(0.1, 0.38) * S
        cs.append([math.cos(a) * r, math.sin(a) * r, S * rng.uniform(0.42, 0.62)])
        rs.append(S * rng.uniform(0.30, 0.42))
    cs = np.array(cs)
    rs = np.array(rs)
    centre = np.array([0, 0, S * 0.42])
    cs2 = np.vstack([cs, centre[None]])
    rs2 = np.concatenate([rs, [S * 0.36]])

    def sdf(p):
        d = G.sdf_spheres(p, cs2, rs2, 0.12 * S)
        return G.smax(d, 0.03 * S - p[:, 2], 0.05 * S)
    a_bush = float(rng.uniform(0, 1))

    def wind(Pp):
        return np.clip(0.15 + 0.6 * Pp[:, 2] / (S * 1.1), 0, 1)
    _blob_mesh(geo, None, centre, 2 if lod == 0 else 1, sdf, S * 2.0, centre, a_bush, wind, radial_w=0.6,
               canopy_w=0.0, z_floor=0.0)
    hull = type("H", (), {})()
    hull.c = centre
    hull.r = S * 0.7
    hull.a = a_bush
    hull.surface = lambda dirs: centre + dirs * G.star_surface(sdf, centre, dirs, S * 2.0)[:, None]
    nc = 95 if lod == 0 else 34
    sprites = [("clusterSmall", 0.5), ("clusterA", 0.25), ("clusterB", 0.25)]
    _canopy_cards(geo, rng, hull, [hull], centre, nc, S * (0.42 if lod == 0 else 0.55), sprites, 0.35, 1.0,
                  fold=0.0, n_sprigs=10 if lod == 0 else 3, sprig_len=S * 0.55, under_bias=0.25)
    V, N, C = geo.arrays()
    V[:, 2] = np.maximum(V[:, 2], 0.0)
    geo.set_arrays(V=V)
    G.drop_to_ground(geo)
    G.bake_ao(geo, rays=14, max_dist=S * 0.9, ground=True, ground_weight=0.7)
    return geo


def bush(seed=0, size=1.2, lod=0, name=None, collection=None):
    """Rounded leafy bush (blob volume + leaf cards). LOD0 <= 900 tris, LOD1 ~ 220."""
    geo = _bush_geo(seed, size, lod)
    return _finish(geo, name or "VEG_Bush_s%d_LOD%d" % (seed, lod), "bush", seed, collection, {"lod": lod})


# ====================================================================== ground plants
def _radial_leaves(geo, rng, n, length, region, tex, mat, *, aspect, segs=4, rise=(0.5, 0.9), droop=(0.4, 0.8),
                   fold=0.18, base_r=0.03, lean=(0.15, 0.45), wind0=0.0, a_jit=0.15, len_jit=(0.75, 1.1),
                   origin=(0, 0, 0)):
    a0 = rng.uniform(0, 2 * math.pi)
    a_base = float(rng.uniform(0, 1))
    origin = np.asarray(origin, float)
    for i in range(n):
        az = a0 + 2 * math.pi * i / n + rng.normal(0, 0.25)
        L = length * rng.uniform(*len_jit)
        hd = np.array([math.cos(az), math.sin(az), 0])
        el = rng.uniform(*rise)                       # initial elevation (rad)
        dr = rng.uniform(*droop)
        t = np.linspace(0, 1, segs + 1)
        # arc: start going up/out, droop toward tip
        ang = el - (el + dr * 0.6) * t ** 1.3
        dx = np.cos(ang)
        dz = np.sin(ang)
        step = L / segs
        pts = [origin + hd * base_r * rng.uniform(0.3, 1.0)]
        for k in range(segs):
            a_ = 0.5 * (ang[k] + ang[k + 1])
            pts.append(pts[-1] + (hd * math.cos(a_) + UP * math.sin(a_)) * step)
        pts = np.array(pts)
        side = np.cross(UP, hd)
        twist = rng.normal(0, 0.25)
        side = normalize(side * math.cos(twist) + UP * math.sin(twist))
        sides = np.repeat(side[None], len(pts), 0)
        T = normalize(np.gradient(pts, axis=0))
        nrm = normalize(np.cross(sides, T))
        nrm[nrm[:, 2] < 0] *= -1
        W = L * aspect
        widths = np.full(len(pts), W)
        a_val = float(np.clip(a_base + rng.normal(0, a_jit), 0, 1))

        def nf(P_, tu, tv, nrm=nrm, segs=segs):
            k = np.clip(np.round(tv * segs).astype(int), 0, segs)
            nn = nrm[k] * 0.6 + UP * 0.55
            return normalize(nn)

        def cf(P_, tu, tv, a_val=a_val):
            Cc = np.ones((len(P_), 4))
            Cc[:, 2] = np.clip(wind0 + (1 - wind0) * tv ** 1.2, 0, 1)
            Cc[:, 3] = a_val
            return Cc
        G.strip(geo, pts, widths, sides, _uv(tex, region), mat, normals=nf, colors=cf, cols=3,
                fold=fold, fold_dirs=nrm, tag=3)


def _fern_geo(seed, size):
    rng = _rng(seed, 20)
    geo = G.Geo()
    n = int(rng.integers(8, 12))
    for k, reg in enumerate(("fernFrondA", "fernFrondB")):
        sub = _rng(seed, 21 + k)
        _radial_leaves(geo, sub, n // 2 + (k == 0) * (n % 2), size * 1.05, reg, "T_Grass_A", "M_Grass",
                       aspect=384 / 1024, segs=4, rise=(0.75, 1.15), droop=(0.6, 1.0), fold=0.12, len_jit=(0.7, 1.05))
    V, N, C = geo.arrays()
    V[:, 2] = np.maximum(V[:, 2], 0.0)
    geo.set_arrays(V=V)
    G.drop_to_ground(geo)
    G.bake_ao(geo, rays=10, max_dist=size * 0.6, ground=True, ground_weight=0.6, extra_occluders=_cardproxy(geo),
              strength=0.6, skip=0.06, floor=0.35)
    return geo


def _cardproxy(geo):
    """Cards are not occluders by default; for small plants use them as weak occluders."""
    pg = G.Geo()
    V, N, C = geo.arrays()
    pg.V, pg.N, pg.C = [V], [N], [C]
    pg.nv = len(V)
    pg.F = list(geo.F)
    pg.occ = [True] * len(geo.F)
    pg.FUV = list(geo.FUV)
    pg.FM = list(geo.FM)
    pg.mats = list(geo.mats)
    return pg


def fern(seed=0, size=0.8, name=None, collection=None):
    """Fern: 8-11 arching fronds (M_Grass), <= 300 tris."""
    geo = _fern_geo(seed, size)
    return _finish(geo, name or "VEG_Fern_s%d" % seed, "fern", seed, collection)


def _leafy_geo(seed, size):
    rng = _rng(seed, 30)
    geo = G.Geo()
    n = int(rng.integers(6, 10))
    reg = "broadLeafA" if rng.uniform() < 0.5 else "broadLeafB"
    _radial_leaves(geo, rng, n, size, reg, "T_Grass_A", "M_Grass", aspect=0.5, segs=3, rise=(0.8, 1.2),
                   droop=(0.5, 1.0), fold=0.16, len_jit=(0.7, 1.05))
    V, N, C = geo.arrays()
    V[:, 2] = np.maximum(V[:, 2], 0.0)
    geo.set_arrays(V=V)
    G.drop_to_ground(geo)
    G.bake_ao(geo, rays=10, max_dist=size * 0.6, ground=True, ground_weight=0.6, extra_occluders=_cardproxy(geo),
              strength=0.6, skip=0.06, floor=0.35)
    return geo


def leafy_plant(seed=0, size=0.7, name=None, collection=None):
    """Broad-leaved ground plant (the big pointed leaves at wall bases), <= 150 tris."""
    geo = _leafy_geo(seed, size)
    return _finish(geo, name or "VEG_LeafyPlant_s%d" % seed, "leafy_plant", seed, collection)


def _crossed_cards(geo, rng, n, w, h, region, tex, mat, segs=2, lean=0.15, bend=0.1, origin=(0, 0, 0),
                   a_val=None, wind0=0.0, rot0=None):
    rot0 = rng.uniform(0, math.pi) if rot0 is None else rot0
    origin = np.asarray(origin, float)
    a_base = float(rng.uniform(0, 1)) if a_val is None else a_val
    for i in range(n):
        az = rot0 + math.pi * i / n + rng.normal(0, 0.12)
        au = np.array([math.cos(az), math.sin(az), 0])
        nrm = np.cross(UP, au)
        tilt = rng.normal(0, lean)
        av = normalize(UP + nrm * tilt)
        a_v = float(np.clip(a_base + rng.normal(0, 0.12), 0, 1))

        def nf(P_):
            return normalize(np.repeat(UP[None], len(P_), 0) * 0.8 + normalize(P_ - origin - UP * h * 0.0) * 0.4)

        def cf(P_, tu, tv, a_v=a_v):
            Cc = np.ones((len(P_), 4))
            Cc[:, 2] = np.clip(wind0 + (1 - wind0) * tv ** 1.5, 0, 1)
            Cc[:, 3] = a_v
            return Cc
        off = origin + nrm * rng.normal(0, w * 0.04)
        G.quad_card(geo, off, au, av, w, h, _uv(tex, region), mat, normals=nf, colors=cf, segs_v=segs,
                    bend=bend * (1 if rng.uniform() < 0.5 else -1), bend_axis=nrm, pivot='bottom', tag=3)


def _grass_geo(seed, size):
    rng = _rng(seed, 40)
    geo = G.Geo()
    reg = ["grassTuftA", "grassTuftB", "grassTuftC"][int(rng.integers(0, 3))]
    aspect = 2.0 if reg != "grassTuftC" else 1.0
    n = int(rng.integers(3, 5))
    _crossed_cards(geo, rng, n, size * aspect * 0.9, size, reg, "T_Grass_A", "M_Grass", segs=2, lean=0.12, bend=0.08)
    G.drop_to_ground(geo)
    G.bake_ao(geo, rays=8, max_dist=size * 0.5, ground=True, ground_weight=0.6, extra_occluders=_cardproxy(geo),
              strength=0.5, skip=0.05, floor=0.4)
    return geo


def grass_tuft(seed=0, size=0.4, name=None, collection=None):
    """Grass tuft: 3-4 crossed bent cards (M_Grass), <= 80 tris. size = height (m)."""
    geo = _grass_geo(seed, size)
    return _finish(geo, name or "VEG_Grass_s%d" % seed, "grass_tuft", seed, collection)


def _flowers_geo(seed, size=0.35):
    rng = _rng(seed, 50)
    geo = G.Geo()
    kind = int(rng.integers(0, 3))
    side_reg = ["flowersWhite", "flowersYellow", "flowersWhite"][kind]
    head_reg = ["headWhite", "headYellow", "headPink"][kind]
    _crossed_cards(geo, rng, 2, size, size, side_reg, "T_Grass_A", "M_Grass", segs=1, lean=0.1, bend=0.0)
    _crossed_cards(geo, rng, 2, size * 1.1, size * 0.55, "grassTuftC", "T_Grass_A", "M_Grass", segs=1, lean=0.15,
                   bend=0.0)
    # a few top-view heads so the flowers read from the player's (downward) view
    for i in range(int(rng.integers(3, 6))):
        a = rng.uniform(0, 2 * math.pi)
        r = rng.uniform(0.02, 0.32) * size
        z = size * rng.uniform(0.55, 0.82)
        hs = size * rng.uniform(0.16, 0.22)
        n = normalize(UP + G.rand_unit(rng) * 0.35)
        au = G.any_perp(n)
        av = np.cross(n, au)
        rot = rng.uniform(0, 2 * math.pi)
        au, av = au * math.cos(rot) + av * math.sin(rot), -au * math.sin(rot) + av * math.cos(rot)

        def cf(P_, tu, tv):
            Cc = np.ones((len(P_), 4))
            Cc[:, 2] = 0.9
            Cc[:, 3] = 0.5
            return Cc
        G.quad_card(geo, np.array([math.cos(a) * r, math.sin(a) * r, z]), au, av, hs, hs,
                    _uv("T_Grass_A", head_reg), "M_Grass", normals=lambda P_: np.repeat(UP[None], len(P_), 0),
                    colors=cf, tag=3)
    G.drop_to_ground(geo)
    G.bake_ao(geo, rays=8, max_dist=size * 0.4, ground=True, ground_weight=0.5, strength=0.6)
    return geo


def flowers(seed=0, size=0.35, name=None, collection=None):
    """Small wild flowers (white daisy / yellow buttercup / pink), <= 120 tris."""
    geo = _flowers_geo(seed, size)
    return _finish(geo, name or "VEG_Flowers_s%d" % seed, "flowers", seed, collection)


def _reeds_geo(seed, size=1.3):
    rng = _rng(seed, 60)
    geo = G.Geo()
    n_groups = int(rng.integers(2, 4))
    for gi in range(n_groups):
        a = rng.uniform(0, 2 * math.pi)
        r = rng.uniform(0.0, 0.25) * size
        o = np.array([math.cos(a) * r, math.sin(a) * r, 0])
        h = size * rng.uniform(0.75, 1.05)
        _crossed_cards(geo, rng, 3, h * 0.25 * 1.2, h, "reeds", "T_Grass_A", "M_Grass", segs=3, lean=0.1,
                       bend=0.06, origin=o)
    _crossed_cards(geo, rng, 2, size * 0.7, size * 0.35, "grassTuftB", "T_Grass_A", "M_Grass", segs=1)
    G.drop_to_ground(geo)
    G.bake_ao(geo, rays=8, max_dist=size * 0.3, ground=True, ground_weight=0.5, strength=0.5)
    return geo


def reeds(seed=0, size=1.3, name=None, collection=None):
    """Reed/cattail clump for wet ground and pond edges, <= 200 tris."""
    geo = _reeds_geo(seed, size)
    return _finish(geo, name or "VEG_Reeds_s%d" % seed, "reeds", seed, collection)


# ====================================================================== ivy
STRAND_LEN = 2.4     # metres covered by one full strand texture


def _hanging_strand(geo, rng, top, length, facing, width=None, sway=0.12, region=None, wind_top=0.0, a_val=0.5,
                    bulge=0.06):
    region = region or "strand" + "ABCD"[int(rng.integers(0, 4))]
    width = width or 192 / 1024 * STRAND_LEN * rng.uniform(0.85, 1.0)
    segs = max(2, int(math.ceil(length / 0.45)))
    t = np.linspace(0, 1, segs + 1)
    facing = normalize(facing)
    side = normalize(np.cross(UP, facing)) if abs(facing[2]) < 0.95 else np.array([1.0, 0, 0])
    ph = rng.uniform(0, 6.28)
    pts = (np.asarray(top)[None] - UP[None] * (t * length)[:, None]
           + side[None] * (np.sin(ph + t * 2.5) * sway * t)[:, None]
           + facing[None] * (np.sin(np.pi * t) * bulge + t * 0.04)[:, None])
    sides = np.repeat(side[None], len(pts), 0)
    widths = np.full(len(pts), width) * (1.0 - 0.15 * t)
    u0, v0, u1, v1 = _uv("T_Ivy_A", region, 2)
    # map: top of strand -> v = vtop, tip -> v0  (uses the tip end of the texture)
    frac = min(1.0, length / STRAND_LEN)
    vtop = v0 + (v1 - v0) * frac
    rect = (u0, vtop, u1, v0)        # strip maps tv=0 (top) -> vtop, tv=1 (tip) -> v0

    def nf(P_, tu, tv):
        return normalize(np.repeat(facing[None], len(P_), 0) + side[None] * (tu[:, None] - 0.5) * 0.6 + UP * 0.15)

    def cf(P_, tu, tv):
        Cc = np.ones((len(P_), 4))
        Cc[:, 2] = np.clip(wind_top + (1 - wind_top) * tv, 0, 1)
        Cc[:, 3] = a_val
        return Cc
    G.strip(geo, pts, widths, sides, rect, "M_Ivy", normals=nf, colors=cf, cols=2, tag=4)
    return pts


def _ivy_curtain_geo(width, height, seed):
    rng = _rng(seed, 70)
    geo = G.Geo()
    facing = np.array([0, -1.0, 0])
    # length profile along x (smooth random), longest strand reaches z=0
    nx = max(3, int(width / 0.17))
    xs = np.sort(rng.uniform(-width / 2 + 0.08, width / 2 - 0.08, nx))
    prof_k = rng.uniform(0, 6.28, 3)
    prof = (0.55 + 0.25 * np.sin(xs / max(width, 1) * 5.0 + prof_k[0]) + 0.15 * np.sin(xs * 2.3 + prof_k[1]))
    prof = np.clip(prof + rng.normal(0, 0.12, nx), 0.18, 1.0)
    prof[int(np.argmax(prof))] = 1.0
    a_curt = float(rng.uniform(0, 1))
    for i, x in enumerate(xs):
        L = height * prof[i]
        y = -rng.uniform(0.02, 0.10)
        _hanging_strand(geo, rng, np.array([x, y, height + 0.05]), L, facing, a_val=float(np.clip(a_curt + rng.normal(0, 0.15), 0, 1)))
    # front layer (sparser, shorter)
    for i in range(max(1, nx // 3)):
        x = rng.uniform(-width / 2 + 0.1, width / 2 - 0.1)
        L = height * rng.uniform(0.2, 0.6)
        _hanging_strand(geo, rng, np.array([x, -rng.uniform(0.12, 0.2), height + 0.02]), L, facing,
                        a_val=float(rng.uniform(0, 1)), bulge=0.1)
    # dense clump band along the top edge (half draped over the wall top)
    nb = max(2, int(width / 0.32))
    for i in range(nb):
        x = -width / 2 + (i + 0.5) * width / nb + rng.normal(0, 0.06)
        s = rng.uniform(0.45, 0.65)
        tilt = rng.uniform(0.2, 0.9)                 # 0 = vertical, 1 = lying on top
        n = normalize(facing * (1 - tilt) + UP * tilt + G.rand_unit(rng) * 0.2)
        au = normalize(np.cross(n, UP)) if abs(n[2]) < 0.98 else np.array([1.0, 0, 0])
        av = normalize(np.cross(au, n))
        roll = rng.normal(0, 0.5)
        au, av = au * math.cos(roll) + av * math.sin(roll), -au * math.sin(roll) + av * math.cos(roll)
        p = np.array([x, -0.06 + tilt * 0.12, height - 0.05 + tilt * 0.06])
        reg = "clump" + "ABC"[int(rng.integers(0, 3))]
        a_v = float(np.clip(a_curt + rng.normal(0, 0.15), 0, 1))

        def cf(P_, tu, tv, a_v=a_v):
            Cc = np.ones((len(P_), 4))
            Cc[:, 2] = 0.15
            Cc[:, 3] = a_v
            return Cc
        G.quad_card(geo, p, au, av, s, s, _uv("T_Ivy_A", reg), "M_Ivy",
                    normals=lambda P_, n=n: np.repeat(normalize(n + facing * 0.5)[None], len(P_), 0),
                    colors=cf, tag=4)
    # wall as AO occluder (y = 0 plane behind, plus top slab)
    wall = G.Geo()
    w2 = width / 2 + 0.5
    wall.add([(-w2, 0.0, 0), (w2, 0.0, 0), (w2, 0.0, height), (-w2, 0.0, height),
              (-w2, 0.6, height), (w2, 0.6, height)],
             np.tile([0, -1, 0], (6, 1)), None, [(0, 1, 2, 3), (3, 2, 5, 4)], [((0, 0),) * 4, ((0, 0),) * 4],
             "M_Rock", occluder=True)
    G.bake_ao(geo, rays=12, max_dist=0.6, ground=True, ground_weight=0.4, extra_occluders=wall, eps=0.01)
    V, N, C = geo.arrays()
    # deeper strands (closer to the wall) a bit darker
    C[:, 0] *= np.clip(0.75 + 2.0 * (-V[:, 1]), 0.75, 1.0)
    geo.set_arrays(C=C)
    G.drop_to_ground(geo)
    return geo


def ivy_curtain(width=3.0, height=4.0, seed=0, name=None, collection=None):
    """Hanging ivy sheet in the XZ plane facing -Y. Top edge at z=height (draped over the
    wall top, y in [-0.2, 0.1]), longest strand reaches z=0, x centred on 0. Wall face at y=0."""
    geo = _ivy_curtain_geo(width, height, seed)
    return _finish(geo, name or "VEG_IvyCurtain_s%d" % seed, "ivy_curtain", seed, collection,
                   {"width": width, "height": height})


def _ivy_strand_geo(points, seed, facing=(0, -1, 0), hang=True, density=1.0):
    rng = _rng(seed, 80)
    geo = G.Geo()
    P = np.asarray(points, float)
    if len(P) < 2:
        raise ValueError("ivy_strand needs at least two points")
    L = float(np.sum(np.linalg.norm(np.diff(P, axis=0), axis=1)))
    spine = G.catmull(P, max(4, int(L / 0.15)))
    facing = normalize(np.asarray(facing, float))
    T = normalize(np.gradient(spine, axis=0))
    seg = np.linalg.norm(np.diff(spine, axis=0), axis=1)
    s = np.concatenate([[0], np.cumsum(seg)])
    a_base = float(rng.uniform(0, 1))
    # clump cards along the spine
    step = 0.26 / density
    pos = rng.uniform(0, step)
    while pos < L:
        i = int(np.searchsorted(s, pos))
        i = min(i, len(spine) - 1)
        p = spine[i]
        f = normalize(facing - T[i] * np.dot(facing, T[i]) + G.rand_unit(rng) * 0.35)
        au = T[i]
        av = normalize(np.cross(f, au))
        roll = rng.uniform(0, 2 * math.pi)
        au, av = au * math.cos(roll) + av * math.sin(roll), -au * math.sin(roll) + av * math.cos(roll)
        sz = rng.uniform(0.32, 0.46)
        reg = "clump" + "ABC"[int(rng.integers(0, 3))]
        a_v = float(np.clip(a_base + rng.normal(0, 0.15), 0, 1))

        def cf(P_, tu, tv, a_v=a_v):
            Cc = np.ones((len(P_), 4))
            Cc[:, 2] = 0.25
            Cc[:, 3] = a_v
            return Cc
        G.quad_card(geo, p + f * 0.03, au, av, sz, sz, _uv("T_Ivy_A", reg), "M_Ivy",
                    normals=lambda P_, f=f: np.repeat(normalize(f + UP * 0.2)[None], len(P_), 0), colors=cf, tag=4)
        pos += step * rng.uniform(0.75, 1.25)
    # dangling strands
    if hang:
        pos = rng.uniform(0.1, 0.4)
        while pos < L:
            i = min(int(np.searchsorted(s, pos)), len(spine) - 1)
            ln = rng.uniform(0.35, 1.3)
            _hanging_strand(geo, rng, spine[i] + facing * 0.04, ln, facing, wind_top=0.25,
                            a_val=float(np.clip(a_base + rng.normal(0, 0.15), 0, 1)), sway=0.06, bulge=0.03)
            pos += rng.uniform(0.35, 0.8) / density
    G.bake_ao(geo, rays=8, max_dist=0.4, ground=False, strength=0.5, extra_occluders=_cardproxy(geo), skip=0.05,
              floor=0.4)
    return geo


def ivy_strand(points, seed=0, facing=(0, -1, 0), hang=True, density=1.0, name=None, collection=None):
    """Ivy garland following a polyline `points` [(x,y,z), ...] (kept in the given coordinates,
    NOT re-centred), with ivy clump cards along it and dangling strands. `facing` = outward
    direction of the surface it drapes over (default -Y)."""
    geo = _ivy_strand_geo(points, seed, facing, hang, density)
    return _finish(geo, name or "VEG_IvyStrand_s%d" % seed, "ivy_strand", seed, collection)


# ====================================================================== lily pads
def _lily_geo(seed, radius, count):
    rng = _rng(seed, 90)
    geo = G.Geo()
    pads = []
    tries = 0
    while len(pads) < count and tries < count * 40:
        tries += 1
        r = rng.uniform(0.16, 0.30)
        a = rng.uniform(0, 2 * math.pi)
        d = radius * math.sqrt(rng.uniform(0, 1))
        c = np.array([math.cos(a) * d, math.sin(a) * d])
        if all(np.linalg.norm(c - q[0]) > (r + q[1]) * 0.95 for q in pads):
            pads.append((c, r))
    for (c, r) in pads:
        rot = rng.uniform(0, 2 * math.pi)
        reg = ["padA", "padB", "padSmall"][int(rng.integers(0, 3))]
        notch = math.radians({"padA": 16, "padB": 20, "padSmall": 22}[reg]) * 0.5
        segs = 12
        u0, v0, u1, v1 = _uv("T_Lily_A", reg, 0)
        cu, cv = (u0 + u1) / 2, (v0 + v1) / 2
        ru = (u1 - u0) / 2 * (1 - 20 / 512.0)
        rv = (v1 - v0) / 2 * (1 - 20 / 512.0)
        verts = [np.array([c[0], c[1], 0.0])]
        uvs = [(cu, cv)]
        angs = np.linspace(notch, 2 * math.pi - notch, segs + 1)
        for th in angs:
            w = th + rot
            verts.append(np.array([c[0] + math.cos(w) * r, c[1] + math.sin(w) * r, 0.012]))
            uvs.append((cu + math.cos(th) * ru, cv + math.sin(th) * rv))
        verts.append(np.array([c[0] + math.cos(rot) * r * 0.05, c[1] + math.sin(rot) * r * 0.05, 0.0]))
        uvs.append((cu + ru * 0.05, cv))
        nv = len(verts)
        faces, fuv = [], []
        for k in range(segs):
            faces.append((0, 1 + k, 2 + k))
            fuv.append((uvs[0], uvs[1 + k], uvs[2 + k]))
        a_v = float(rng.uniform(0, 1))
        Cc = np.ones((nv, 4))
        Cc[:, 2] = 0.2
        Cc[1:-1, 2] = 0.5
        Cc[:, 3] = a_v
        geo.add(np.array(verts), np.tile(UP, (nv, 1)), Cc, faces, fuv, "M_Lily", occluder=True, tag=5)
    # flowers
    nfl = int(rng.integers(1, 3)) if count >= 3 else 1
    for fi in range(nfl):
        c, r = pads[int(rng.integers(0, len(pads)))]
        fc = np.array([c[0] + rng.normal(0, r * 0.2), c[1] + rng.normal(0, r * 0.2), 0.02])
        petal = "petalWhite" if rng.uniform() < 0.5 else "petalPink"
        size = rng.uniform(0.07, 0.10)
        rot = rng.uniform(0, 2 * math.pi)
        for ring, (npet, tilt, ln) in enumerate(((8, 0.35, 1.0), (6, 0.85, 0.8))):
            for k in range(npet):
                az = rot + 2 * math.pi * (k + 0.5 * ring) / npet
                hd = np.array([math.cos(az), math.sin(az), 0])
                av = normalize(hd * math.cos(tilt) + UP * math.sin(tilt))
                au = normalize(np.cross(UP, hd))
                L = size * ln * 1.6

                def cf(P_, tu, tv):
                    Cc = np.ones((len(P_), 4))
                    Cc[:, 2] = 0.5 + 0.4 * tv
                    Cc[:, 3] = 0.5
                    return Cc
                G.quad_card(geo, fc + UP * 0.005 * ring, au, av, L * 0.55, L, _uv("T_Lily_A", petal), "M_Lily",
                            normals=lambda P_: normalize(np.repeat(UP[None], len(P_), 0) + (P_ - fc) * 3),
                            colors=cf, pivot='bottom', segs_v=1, tag=5)
        cs = size * 0.6
        G.quad_card(geo, fc + UP * 0.03, np.array([1.0, 0, 0]), np.array([0, 1.0, 0]), cs, cs,
                    _uv("T_Lily_A", "flowerCentre"), "M_Lily", normals=lambda P_: np.repeat(UP[None], len(P_), 0),
                    tag=5)
    G.bake_ao(geo, rays=8, max_dist=0.15, ground=False, strength=0.4, extra_occluders=_cardproxy(geo), skip=0.02,
              floor=0.5)
    G.drop_to_ground(geo)
    return geo


def lily_pads(seed=0, radius=1.0, count=7, name=None, collection=None):
    """Floating lily pads (flat at z=0) + 1-2 flowers within `radius` of the origin (M_Lily)."""
    geo = _lily_geo(seed, radius, count)
    return _finish(geo, name or "VEG_LilyPads_s%d" % seed, "lily_pads", seed, collection)


# ====================================================================== rocks
def _cube_sphere_dirs(n):
    """Directions of a subdivided cube (quads), returns dirs (m,3), quads (k,4)."""
    verts = {}
    V, Q = [], []

    def vid(p):
        key = tuple(np.round(p, 6))
        if key not in verts:
            verts[key] = len(V)
            V.append(p)
        return verts[key]
    g = np.linspace(-1, 1, n + 1)
    for ax in range(3):
        for sgn in (-1, 1):
            for i in range(n):
                for j in range(n):
                    def P(a, b):
                        p = np.zeros(3)
                        p[ax] = sgn
                        p[(ax + 1) % 3] = a
                        p[(ax + 2) % 3] = b
                        return p
                    q = [vid(P(g[i], g[j])), vid(P(g[i + 1], g[j])), vid(P(g[i + 1], g[j + 1])), vid(P(g[i], g[j + 1]))]
                    if sgn < 0:
                        q = q[::-1]
                    Q.append(q)
    V = np.array(V)
    # equal-angle warp for more uniform spacing
    V = np.tan(V * math.pi / 4)
    return normalize(V), np.array(Q)


def _vertex_normals(V, F):
    vn = np.zeros_like(V)
    for f in F:
        f = list(f)
        for k in range(1, len(f) - 1):
            n = np.cross(V[f[k]] - V[f[0]], V[f[k + 1]] - V[f[0]])
            for i in (f[0], f[k], f[k + 1]):
                vn[i] += n
    return normalize(vn)


def _decimate(V, F, ratio):
    """Collapse-decimate with Blender (temporary datablocks are removed)."""
    me = bpy.data.meshes.new("_veg_tmp")
    me.from_pydata([tuple(v) for v in V], [], [tuple(int(i) for i in f) for f in F])
    ob = bpy.data.objects.new("_veg_tmp", me)
    bpy.context.scene.collection.objects.link(ob)
    md = ob.modifiers.new("dec", 'DECIMATE')
    md.ratio = ratio
    md.use_collapse_triangulate = True
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    m2 = ev.to_mesh()
    V2 = np.array([v.co[:] for v in m2.vertices])
    F2 = [tuple(p.vertices) for p in m2.polygons]
    ev.to_mesh_clear()
    bpy.data.objects.remove(ob)
    bpy.data.meshes.remove(me)
    return V2, F2


def _box_uv_faces(V, F, N=None, scale=1.0, offset=(0, 0, 0)):
    """Per-face box projection in metres. Side faces: u = horizontal, v = z."""
    fuv = []
    off = np.asarray(offset)
    for f in F:
        p = V[list(f)] + off
        n = np.cross(p[1] - p[0], p[2] - p[0])
        ax = int(np.argmax(np.abs(n)))
        if ax == 0:
            uv = [(q[1] * np.sign(n[0]) * -1 * scale, q[2] * scale) for q in p]
        elif ax == 1:
            uv = [(q[0] * np.sign(n[1]) * scale, q[2] * scale) for q in p]
        else:
            uv = [(q[0] * scale, q[1] * scale) for q in p]
        fuv.append(tuple(uv))
    return fuv


ROCK_KINDS = {
    'boulder': dict(dims=(1.0, 0.85, 0.78), cuts=(5, 8), round=0.10, strata=(2, 3), sink=0.0),
    'flat':    dict(dims=(1.35, 1.1, 0.42), cuts=(4, 7), round=0.08, strata=(1, 2), sink=0.0),
    'slab':    dict(dims=(1.7, 0.75, 0.6), cuts=(4, 6), round=0.07, strata=(2, 3), sink=0.0),
}


def _rock_geo(seed, size, kind, lod=0):
    P = ROCK_KINDS[kind]
    rng = _rng(seed, 100 + list(ROCK_KINDS).index(kind))
    dims = np.array(P['dims']) * size * rng.uniform(0.85, 1.15, 3)
    half = dims / 2
    planes = []
    for ax in range(3):
        for sgn in (-1, 1):
            n = np.zeros(3)
            n[ax] = sgn
            n = normalize(n + G.rand_unit(rng) * 0.12)
            planes.append((n, half[ax] * rng.uniform(0.92, 1.0)))
    for i in range(int(rng.integers(*P['cuts']))):
        n = G.rand_unit(rng)
        n[2] = abs(n[2]) * 0.8 if rng.uniform() < 0.7 else n[2]
        n = normalize(n)
        sup = np.sum(np.abs(n) * half)
        planes.append((n, sup * rng.uniform(0.70, 0.86)))
    Ns = np.array([p[0] for p in planes])
    Ds = np.array([p[1] for p in planes])
    k = P['round'] * size
    zs = np.sort(rng.uniform(-half[2] * 0.6, half[2] * 0.7, int(rng.integers(*P['strata']))))
    gdep = 0.035 * size
    nseed = rng.uniform(0, 100, 3)

    def sdf(p):
        v = p @ Ns.T - Ds[None]
        m = v.max(axis=1, keepdims=True)
        d = m[:, 0] + k * np.log(np.sum(np.exp((v - m) / k), axis=1))
        for z in zs:
            d = d + gdep * np.exp(-((p[:, 2] - z) / (0.03 * size)) ** 2)
        d = d + 0.025 * size * (np.sin(p[:, 0] * 3.1 / size + nseed[0]) * np.sin(p[:, 1] * 2.7 / size + nseed[1])
                                + 0.5 * np.sin(p[:, 2] * 5.3 / size + nseed[2]))
        return d
    res = {0: 12, 1: 6, 2: 3}[lod]
    D, Q = _cube_sphere_dirs(res)
    t = G.star_surface(sdf, np.zeros(3), D, float(np.linalg.norm(dims)) * 1.2, steps=40)
    V = D * t[:, None]
    F = [tuple(q) for q in Q]
    if lod == 0:
        V, F = _decimate(V, F, 0.42)
    N = _vertex_normals(V, F)
    V[:, 2] -= V[:, 2].min()
    geo = G.Geo()
    a_v = float(rng.uniform(0, 1))
    Cc = np.ones((len(V), 4))
    Cc[:, 3] = a_v
    geo.add(V, N, Cc, F, _box_uv_faces(V, F), "M_Rock", occluder=True)
    G.bake_edge_wear(geo, amount=5.0)
    G.bake_ao(geo, rays=16, max_dist=size * 0.8, ground=True, ground_weight=0.8)
    return geo


def rock(seed=0, size=1.0, kind='boulder', lod=0, name=None, collection=None):
    """Sandstone rock (M_Rock, UV in metres, G = edge wear). kind: 'boulder' | 'flat' | 'slab'.
    LOD0 ~ 500-800 tris, LOD1 ~ 300, LOD2 ~ 100."""
    geo = _rock_geo(seed, size, kind, lod)
    return _finish(geo, name or "VEG_Rock_%s_s%d" % (kind, seed), "rock_" + kind, seed, collection, {"lod": lod})


# ====================================================================== cliffs
def _cliff_geo(length, height, seed, depth=None, col_step=0.36):
    rng = _rng(seed, 200)
    L = float(length)
    H = float(height)
    nb = max(2, int(round(H / 1.75)))
    z_std = np.linspace(0, H, nb + 1)
    z_seed = z_std.copy()
    z_seed[1:-1] += rng.uniform(-0.3, 0.3, nb - 1) * (H / nb)
    # standard recess per band boundary (seed independent): cliff leans back slightly
    lean = 0.11
    r_std = np.array([lean * z_std[b] + (0.25 if b % 2 else 0.0) for b in range(nb)])
    ncol = int(math.ceil(L / col_step)) + 1
    xs = np.linspace(-L / 2, L / 2, ncol)
    wend = G.smoothstep(0.0, 1.6, np.minimum(xs + L / 2, L / 2 - xs))     # 0 at ends -> 1 inside
    # per band recess profile with blocky joints
    r_band = np.zeros((nb, ncol))
    for b in range(nb):
        base = r_std[b] + rng.uniform(-0.25, 0.35)
        prof = np.full(ncol, base)
        x = -L / 2 + rng.uniform(0.5, 2.5)
        while x < L / 2:
            w = rng.uniform(0.18, 0.4)
            prof += rng.uniform(-0.45, 0.45) * G.smoothstep(x - w, x + w, xs)
            x += rng.uniform(1.4, 3.6)
        prof += 0.06 * np.sin(xs * rng.uniform(0.8, 1.6) + rng.uniform(0, 6))
        r_band[b] = r_std[b] + (prof - r_std[b]) * wend
    zb = z_std[:, None] + (z_seed - z_std)[:, None] * wend[None]      # (nb+1, ncol)
    # profile rows per band (fraction of band, recess offset relative to band recess, normalised)
    ch = 0.16          # chamfer
    rows = []          # list of arrays (ncol,3)
    tags = []          # row type for UVs / greenery
    ledges = []
    for b in range(nb):
        z0, z1 = zb[b], zb[b + 1]
        th = z1 - z0
        rb = r_band[b]
        bulge = 0.10 + 0.04 * np.sin(xs * 0.7 + b)
        prof_pts = [(0.0, ch * 0.6 + 0.0), (0.12, 0.0), (0.5, -bulge), (0.86, -bulge * 0.4)]
        if b == 0:
            prof_pts = [(0.0, 0.05), (0.12, 0.0), (0.5, -bulge), (0.86, -bulge * 0.4)]
        for fz, dr in prof_pts:
            z = z0 + th * fz if fz > 0 else z0 + (0.0 if b == 0 else 0.02)
            y = rb + dr
            rows.append(np.stack([xs, y, z], 1))
            tags.append('face')
        # rounded top edge
        rows.append(np.stack([xs, rb + 0.02, z1 - ch * 0.35], 1))
        tags.append('edge')
        rows.append(np.stack([xs, rb + ch * 0.9, z1 - 0.01], 1))
        tags.append('top')
        if b < nb - 1:
            nxt = r_band[b + 1]
            # ledge: from band top back to the next band's foot
            ledge_mid = np.maximum(rb + ch * 0.9 + 0.02, (rb + nxt) * 0.5)
            # never step forward of the next band's foot (that left a thin backward-facing sliver under every overhang,
            # a see-through seam in Unity)
            rows.append(np.stack([xs, np.minimum(ledge_mid, nxt + ch * 0.6), z1 + 0.0], 1))
            tags.append('ledge')
            for i in range(ncol):
                wdt = nxt[i] - rb[i]
                if wdt > 0.35:
                    ledges.append((xs[i], rb[i] + ch + 0.05, nxt[i] - 0.05, z1[i]))
    R = np.array(rows)                      # (nrows, ncol, 3)
    # irregularity noise (keep ends untouched)
    nz = np.zeros(R.shape[:2])
    k1, k2 = rng.uniform(0, 6, 2)
    for j in range(R.shape[0]):
        # a smooth function of (x, z) only: rows that sit close together move together, so the sheet never folds over
        nz[j] = 0.05 * np.sin(xs * 1.7 + k1 + R[j, :, 2] * 0.55) * np.sin(R[j, :, 2] * 1.3 + k2)
    R[:, :, 1] += nz * wend[None]
    # back top: cap
    depth = depth or (float(R[:, :, 1].max()) + 2.0)
    top_front = R[-1]
    cap_back = top_front.copy()
    cap_back[:, 1] = depth
    cap_back[:, 2] = H
    # closed piece: a skirt 0.8 m below the front foot (no gap where the terrain dips) and a back wall from the cap down,
    # so a segment seen from behind or from its end is rock, not a hole
    skirt = R[0].copy()
    skirt[:, 2] = -0.8
    back_bot = cap_back.copy()
    back_bot[:, 2] = -0.8
    R = np.concatenate([skirt[None], R, cap_back[None], back_bot[None]], 0)
    tags = ['skirt'] + tags + ['cap', 'back']
    nrow = R.shape[0]
    V = R.reshape(-1, 3)
    F = []
    for j in range(nrow - 1):
        for i in range(ncol - 1):
            a = j * ncol + i
            F.append((a, a + 1, a + ncol + 1, a + ncol))
    # side caps (x ends): profile + back down to ground
    extra = []
    for end, i in (("L", 0), ("R", ncol - 1)):
        prof = R[:, i, :]
        base_back = np.array([prof[0, 0], depth, -0.8])
        idx0 = len(V) + len(extra)
        extra.append(base_back)
        ids = [j * ncol + i for j in range(nrow - 1)]          # the last row (back bottom) sits on base_back
        for j in range(len(ids) - 1):
            tri = (idx0, ids[j], ids[j + 1]) if end == "L" else (idx0, ids[j + 1], ids[j])
            F.append(tri)
        # bottom edge between front foot and back foot is on the ground; fine (hidden)
    V = np.vstack([V, np.array(extra)])
    N = _vertex_normals(V, F)
    geo = G.Geo()
    Cc = np.ones((len(V), 4))
    # per-band random tint
    band_of_row = np.repeat(np.arange(nrow), ncol)
    rnd = rng.uniform(0, 1, nrow + 2)
    Cc[: nrow * ncol, 3] = 0.35 + 0.3 * rnd[np.minimum(band_of_row // 7, nrow)]
    geo.add(V, N, Cc, F, _box_uv_faces(V, F, offset=(L / 2, 0, 0)), "M_Rock", occluder=True)
    G.bake_edge_wear(geo, amount=3.0)
    G.bake_ao(geo, rays=14, max_dist=1.6, ground=True, ground_weight=0.6)
    return geo, ledges, depth


def cliff_segment(length=12.0, height=10.0, seed=0, name=None, collection=None):
    """Sandstone cliff wall piece: front face toward -Y (front foot at y~0), base at z=0,
    x in [-length/2, length/2], top cap runs back to y=depth.  Ends use a seed-independent
    profile, so segments of the same height tile side by side.  <= 3000 tris for 12 m.
    ob['ledges'] stores ledge strips (x, y_front, y_back, z) for ledge_greenery()."""
    geo, ledges, depth = _cliff_geo(length, height, seed)
    flat = [float(v) for l in ledges for v in l]
    return _finish(geo, name or "VEG_Cliff_s%d" % seed, "cliff_segment", seed, collection,
                   {"ledges": flat, "depth": depth, "length": length, "height": height})


def ledge_greenery(cliff_obj, seed=0, density=1.0, name=None, collection=None):
    """Grass tufts / ferns / leafy plants on the ledges of a cliff_segment object (separate
    object, same origin/coordinates as the cliff, materials M_Grass)."""
    rng = _rng(seed, 300)
    flat = list(cliff_obj.get("ledges", []))
    led = np.array(flat).reshape(-1, 4) if flat else np.zeros((0, 4))
    geo = G.Geo()
    if len(led):
        order = rng.permutation(len(led))
        used = []
        for i in order:
            x, y0, y1, z = led[i]
            if any(abs(x - u) < 0.7 / density for u in used):
                continue
            used.append(x)
            y = rng.uniform(y0, max(y0, y1))
            r = rng.uniform()
            ss = int(rng.integers(0, 10000))
            if r < 0.45:
                sub = _grass_geo(ss, rng.uniform(0.3, 0.5))
            elif r < 0.8:
                sub = _fern_geo(ss, rng.uniform(0.5, 0.8))
            else:
                sub = _leafy_geo(ss, rng.uniform(0.4, 0.6))
            az = rng.uniform(0, 2 * math.pi)
            Rz = np.array([[math.cos(az), -math.sin(az), 0], [math.sin(az), math.cos(az), 0], [0, 0, 1]])
            geo.merge(sub, offset=(x, y, z - 0.03), rot=Rz)
    nm = name or (cliff_obj.name + "_Greenery")
    return _finish(geo, nm, "ledge_greenery", seed, collection)


# ====================================================================== registry
ASSETS = {
    'tree_broadleaf': tree_broadleaf, 'tree_tall': tree_tall, 'tree_young': tree_young, 'far_tree': far_tree,
    'bush': bush, 'fern': fern, 'leafy_plant': leafy_plant, 'grass_tuft': grass_tuft, 'flowers': flowers,
    'reeds': reeds, 'ivy_curtain': ivy_curtain, 'ivy_strand': ivy_strand, 'lily_pads': lily_pads,
    'rock': rock, 'cliff_segment': cliff_segment, 'ledge_greenery': ledge_greenery,
}
