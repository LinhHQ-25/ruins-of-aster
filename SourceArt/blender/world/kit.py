"""kit.py — architecture construction kit for Ruins of Aster (Blender 5.1 / numpy).

Builds propgeo.Part lists (no bpy objects) so callers can merge per chunk.
Coordinates: metres, Z up.  All randomness via random.Random(seed).
"""
import math, random, sys
import numpy as np
sys.path.insert(0, '/home/claude/work/blender/props')
import propgeo as G

TAU = math.tau


def R(seed):
    return random.Random(seed)


# ----------------------------------------------------------------------------- basic transforms
def yaw_matrix(deg):
    return G.rz(math.radians(deg))


def place(part, R3=None, t=None):
    return part.xf(R3, t)


def frame_from_dir(d):
    """3x3 matrix with columns (x=d, y=left, z=up) for a horizontal direction d."""
    d = np.array([d[0], d[1], 0.0], float)
    d /= np.linalg.norm(d)
    y = np.array([-d[1], d[0], 0.0])
    return np.stack([d, y, np.array([0, 0, 1.0])], axis=1)


# ----------------------------------------------------------------------------- stone block
def stone_block(size, rng, bev=0.04, seg=1, chip=0.35, mat='M_Sandstone', wear=1.0):
    """Chamfered block centred at the origin with optional chipped corners and soft bulge."""
    sx, sy, sz = size
    p = G.box((sx, sy, sz), bev=min(bev, 0.3 * min(size)), seg=seg, grain=0, mat=mat, rng=rng, wear=wear)
    co = p.co
    # gentle pillow bulge on faces (hand dressed stone)
    hx, hy, hz = sx / 2, sy / 2, sz / 2
    nx = co[:, 0] / max(hx, 1e-6)
    ny = co[:, 1] / max(hy, 1e-6)
    nz = co[:, 2] / max(hz, 1e-6)
    bulge = 0.012 * min(1.0, min(size) * 2)
    for ax, n, other in ((0, nx, (ny, nz)), (1, ny, (nx, nz)), (2, nz, (nx, ny))):
        w = (1 - np.clip(other[0] ** 2, 0, 1)) * (1 - np.clip(other[1] ** 2, 0, 1))
        co[:, ax] += np.sign(n) * (np.abs(n) > 0.98) * w * bulge
    # chips: pull a random corner region inward
    if chip > 0 and rng.random() < chip:
        corner = np.array([rng.choice((-1, 1)) * hx, rng.choice((-1, 1)) * hy, rng.choice((-1, 1)) * hz])
        d = np.linalg.norm(co - corner, axis=1)
        rad = rng.uniform(0.08, 0.16) * max(0.5, min(size) * 1.5)
        k = np.clip(1 - d / rad, 0, 1) ** 1.6
        co -= (corner / np.linalg.norm(corner)) * k[:, None] * rad * 0.35
    p.co = co
    p.alpha = rng.random()
    return p


# ----------------------------------------------------------------------------- coursed wall
def coursed_wall(p0, p1, z0, z1, thick, seed, course=(0.42, 0.62), length=(0.75, 1.55),
                 bev=0.035, seg=1, gap=0.012, ruin=0.0, top_profile=None, mat='M_Sandstone',
                 jitter=0.012, skip=None, chip=0.3):
    """Ashlar wall between horizontal points p0->p1 (wall centreline), from z0 to z1.
    ruin: 0..1 amount of missing/stepped blocks at the top.
    top_profile(t) -> z top at parameter t (0..1) to override z1 (ruined/stepped tops).
    skip(t0, t1, zb, zt) -> True to omit a block (openings)."""
    rng = R(seed)
    p0 = np.array([p0[0], p0[1], 0.0], float)
    p1 = np.array([p1[0], p1[1], 0.0], float)
    L = float(np.linalg.norm(p1 - p0))
    F = frame_from_dir(p1 - p0)
    parts = []
    z = z0
    row = 0
    while z < z1 - 0.08:
        h = rng.uniform(*course)
        if z1 - (z + h) < course[0] * 0.6:
            h = z1 - z
        s = -rng.uniform(0.1, 0.6) if row % 2 else 0.0
        while s < L - 1e-3:
            bl = rng.uniform(*length)
            a = max(0.0, s)
            b = min(L, s + bl)
            if L - b < length[0] * 0.45:
                b = L
            if b - a < 0.18:
                s = b
                continue
            zt = z + h
            ta, tb = a / L, b / L
            zcap = z1
            if top_profile is not None:
                zcap = top_profile(0.5 * (ta + tb))
            if z >= zcap - 0.1:
                s = b
                continue
            ztop = min(zt, zcap)
            if ruin > 0 and ztop >= z1 - 1e-6 and rng.random() < ruin * 0.5:
                s = b
                continue
            if skip is not None and skip(a, b, z, ztop):
                s = b
                continue
            hh = ztop - z
            if hh < 0.12:
                s = b
                continue
            tt = thick + rng.uniform(-0.03, 0.03)
            # occasionally split a tall block into two stacked thinner stones (broken courses)
            if hh > 0.62 and rng.random() < 0.22 and b - a > 0.6:
                h1 = hh * rng.uniform(0.4, 0.6)
                for (zz0, hhh) in ((z, h1), (z + h1, hh - h1)):
                    bb = stone_block((b - a - gap, tt, hhh - gap), rng, bev=bev * 0.8, seg=seg, chip=chip, mat=mat)
                    bb.xf(F, p0 + F @ np.array([(a + b) / 2, rng.uniform(-jitter, jitter), 0]) + np.array([0, 0, zz0 + hhh / 2]))
                    parts.append(bb)
                s = b
                continue
            blk = stone_block((b - a - gap, tt, hh - gap), rng, bev=bev, seg=seg, chip=chip, mat=mat)
            if jitter:
                blk.rot(G.rz(rng.uniform(-0.008, 0.008)) @ G.rx(rng.uniform(-0.006, 0.006)))
                off = np.array([0, rng.uniform(-jitter, jitter), 0])
            else:
                off = np.zeros(3)
            centre_local = np.array([(a + b) / 2, 0, 0]) + off
            blk.xf(F, p0 + F @ centre_local + np.array([0, 0, z + hh / 2]))
            parts.append(blk)
            s = b
        z += h
        row += 1
    return parts


def wall_mortar_core(p0, p1, z0, z1, thick, mat='M_Sandstone'):
    """Dark recessed core behind the blocks so gaps never show the sky."""
    p0 = np.array([p0[0], p0[1], 0.0], float)
    p1 = np.array([p1[0], p1[1], 0.0], float)
    L = float(np.linalg.norm(p1 - p0))
    F = frame_from_dir(p1 - p0)
    core = G.box((L - 0.02, thick - 0.05, z1 - z0 - 0.02), bev=0.0, mat=mat)
    core.xf(F, (p0 + p1) / 2 + np.array([0, 0, (z0 + z1) / 2]))
    core.alpha = 0.0
    core.wear = 0.0
    return core


# ----------------------------------------------------------------------------- profiles / mouldings
def sweep(path, profile, mat='M_Sandstone', closed=False, cap=True, nmode='weighted', sharp=50):
    """Sweep a 2D profile [(s, z)...] (s = outward offset from path, z = height) along a
    horizontal polyline path [(x, y, z0)].  Outward = right-hand side of travel."""
    P = np.array([(p[0], p[1], p[2] if len(p) > 2 else 0.0) for p in path], float)
    n = len(P)
    prof = np.array(profile, float)
    m = len(prof)
    # miter normals
    T = []
    for i in range(n):
        a = P[max(i - 1, 0)]
        b = P[min(i + 1, n - 1)]
        if closed:
            a = P[(i - 1) % n]
            b = P[(i + 1) % n]
        t = b - a
        t[2] = 0
        T.append(t / np.linalg.norm(t))
    T = np.array(T)
    rows = []
    for i in range(n):
        out = np.array([T[i][1], -T[i][0], 0.0])
        scale = 1.0
        if 0 < i < n - 1 or closed:
            a = P[(i - 1) % n] if closed else P[i - 1]
            t0 = P[i] - a
            t0[2] = 0
            t0 /= np.linalg.norm(t0)
            o0 = np.array([t0[1], -t0[0], 0])
            c = float(np.dot(o0, out))
            scale = 1.0 / max(0.5, c)
        rows.append([P[i] + out * s * scale + np.array([0, 0, z]) for s, z in prof])
    grid = np.array(rows)          # n x m x 3
    if closed:
        grid = np.concatenate([grid, grid[:1]], 0)
    # u along profile arc, v along path
    du = np.linalg.norm(np.diff(prof, axis=0), axis=1)
    U = np.concatenate([[0], np.cumsum(du)])
    dv = np.linalg.norm(np.diff(grid[:, 0, :], axis=0), axis=1)
    V = np.concatenate([[0], np.cumsum(dv)])
    uv = np.stack(np.meshgrid(U, V), -1)          # (n, m, 2)
    uv = uv[:, :, ::-1].copy()                     # u = along path, v = profile
    part = G.grid(grid, uv=uv, mat=mat, nmode=nmode, sharp=sharp, wear=1.0)
    part.flip()
    if np.linalg.norm(prof[0] - prof[-1]) > 1e-6:
        # close the back of the profile (s = 0 side): free-standing lintels and wall tops show it, and Unity culls the
        # inside of an open profile, so you would look straight through the moulding
        bg = grid[:, [m - 1, 0], :]
        buv = uv[:, [m - 1, 0], :].copy()
        back = G.grid(bg, uv=buv, mat=mat, nmode='flat', sharp=sharp, wear=1.0)
        back.flip()
        part = G.merge_parts([part, back])
    if cap and not closed:
        parts = [part]
        for end, idx in ((0, 0), (1, len(grid) - 1)):
            ring = grid[idx]
            co = ring
            faces = [tuple(range(m)) if end else tuple(reversed(range(m)))]
            uvl = [(c[0] + c[1], c[2]) for c in (co[list(faces[0])])]
            parts.append(G.Part(co, faces, uvl, mat, nmode='flat'))
        return G.merge_parts(parts)
    return part


def cornice_profile(depth=0.32, height=0.42):
    d, h = depth, height
    return [(0.0, 0.0), (0.04 * d / 0.32, 0.0), (0.06, 0.05), (0.10, 0.10), (0.16, 0.14), (0.22, 0.22),
            (d, 0.26), (d, h - 0.06), (d - 0.03, h), (0.0, h)]


def plinth_profile(depth=0.12, height=0.38):
    return [(0.0, 0.0), (depth, 0.0), (depth, height * 0.55), (depth * 0.55, height * 0.7),
            (depth * 0.3, height * 0.85), (0.0, height)]


def ring_moulding(cx, cy, z, hx, hy, profile, mat='M_Sandstone'):
    """Moulding around a rectangle (closed loop), profile outward."""
    path = [(cx - hx, cy - hy, z), (cx + hx, cy - hy, z), (cx + hx, cy + hy, z), (cx - hx, cy + hy, z)]
    # path counter-clockwise -> outward is right side? for CCW loop right side is outward
    return sweep(path[::-1], profile, mat, closed=True, cap=False)


# ----------------------------------------------------------------------------- columns
def round_column(base, height, r, seed, drums=3, mat='M_Sandstone', capital=True, plinth=True,
                 sides=18):
    rng = R(seed)
    x, y, z = base
    parts = []
    zc = z
    if plinth:
        pl = G.box((r * 2.7, r * 2.7, 0.22), bev=0.03, seg=2, mat=mat, rng=rng)
        pl.move(x, y, zc + 0.11)
        parts.append(pl)
        zc += 0.22
        torus = G.lathe([(0, 0), (r * 1.18, 0), (r * 1.22, 0.05), (r * 1.15, 0.11), (r * 1.02, 0.14), (0, 0.14)],
                        sides, mat, nmode='smooth', sharp=70)
        torus.move(x, y, zc)
        parts.append(torus)
        zc += 0.14
    top = z + height - (0.42 if capital else 0)
    hs = (top - zc) / drums
    for i in range(drums):
        r0 = r * (1.0 - 0.03 * (i / drums))
        r1 = r * (1.0 - 0.03 * ((i + 1) / drums))
        prof = [(0, 0), (r0 * 0.97, 0), (r0, 0.025), (r1, hs - 0.025), (r1 * 0.97, hs), (0, hs)]
        dr = G.lathe(prof, sides, mat, nmode='smooth', sharp=60, phase=rng.uniform(0, 1))
        dr.rot(G.rz(rng.uniform(0, TAU)))
        dr.move(x, y, zc)
        dr.alpha = rng.random()
        parts.append(dr)
        zc += hs
    if capital:
        cap = G.lathe([(0, 0), (r * 1.0, 0), (r * 1.08, 0.06), (r * 1.25, 0.16), (r * 1.32, 0.2), (0, 0.2)],
                      sides, mat, nmode='smooth', sharp=70)
        cap.move(x, y, zc)
        parts.append(cap)
        ab = G.box((r * 2.9, r * 2.9, 0.22), bev=0.03, seg=2, mat=mat, rng=rng)
        ab.move(x, y, zc + 0.2 + 0.11)
        parts.append(ab)
    return parts


def square_pillar(cx, cy, z0, z1, w, d, seed, mat='M_Sandstone', course=(0.5, 0.7), plinth=True,
                  capital=True, bev=0.045):
    """Pillar made of stacked large blocks + plinth and capital mouldings."""
    rng = R(seed)
    parts = []
    zb = z0
    if plinth:
        pl = stone_block((w + 0.22, d + 0.22, 0.34), rng, bev=0.05, seg=2, chip=0.2, mat=mat)
        pl.move(cx, cy, z0 + 0.17)
        parts.append(pl)
        zb += 0.34
    zt = z1 - (0.42 if capital else 0)
    z = zb
    k = 0
    while z < zt - 0.05:
        h = rng.uniform(*course)
        if zt - (z + h) < course[0] * 0.6:
            h = zt - z
        b = stone_block((w - 0.01 * (k % 2), d - 0.01 * ((k + 1) % 2), h - 0.012), rng, bev=bev, seg=2,
                        chip=0.25, mat=mat)
        b.move(cx, cy, z + h / 2)
        parts.append(b)
        z += h
        k += 1
    if capital:
        c1 = stone_block((w + 0.14, d + 0.14, 0.16), rng, bev=0.04, seg=2, chip=0.1, mat=mat)
        c1.move(cx, cy, zt + 0.08)
        c2 = stone_block((w + 0.30, d + 0.30, 0.26), rng, bev=0.05, seg=2, chip=0.15, mat=mat)
        c2.move(cx, cy, zt + 0.16 + 0.13)
        parts += [c1, c2]
    return parts


# ----------------------------------------------------------------------------- floors / steps
def _rect_minus(r, c):
    """Rectangle r = (a, b, ya, yb) minus rectangle c: up to four pieces (left / right full height, then below / above)."""
    a, b, ya, yb = r
    if c[1] <= a or c[0] >= b or c[3] <= ya or c[2] >= yb:
        return [r]
    out = []
    if c[0] > a:
        out.append((a, c[0], ya, yb))
    if c[1] < b:
        out.append((c[1], b, ya, yb))
    ma, mb = max(a, c[0]), min(b, c[1])
    if c[2] > ya:
        out.append((ma, mb, ya, c[2]))
    if c[3] < yb:
        out.append((ma, mb, c[3], yb))
    return out


def paving(x0, x1, y0, y1, z, seed, slab=(0.8, 1.3), gap=0.025, thick=0.12, mat='M_Paving',
           skip=None, missing=0.0, tilt=0.006, bev=0.025, bed=True, cut=()):
    """Running-bond flagstone paving. skip(cx, cy, hx, hy) -> True to omit (holes, pool...).
    cut: rectangles (x0, x1, y0, y1) the flagstones are cut around (fitted stones round a well-head), not dropped whole."""
    rng = R(seed)
    parts = []

    def lay(a, b, ya, yb):
        cx, cy = (a + b) / 2, (ya + yb) / 2
        s = stone_block((b - a - gap, yb - ya - gap, thick), rng, bev=bev, seg=1, chip=0.25, mat=mat)
        s.rot(G.rx(rng.uniform(-tilt, tilt)) @ G.ry(rng.uniform(-tilt, tilt)))
        s.move(cx, cy, z - thick / 2 + rng.uniform(-0.008, 0.006))
        parts.append(s)
        if bed:
            # (bản 8) a dark mortar bed under every flagstone, half a joint wider on each side: where paving had
            # no earth sheet below it (stair landings, shrine rooms, galleries) the joints were see-through
            # slits into the void under the floor
            hx_, hy_ = (b - a) / 2 + gap * 0.75, (yb - ya) / 2 + gap * 0.75
            zb = z - min(0.06, thick * 0.5)
            bco = np.array([(cx - hx_, cy - hy_, zb), (cx + hx_, cy - hy_, zb), (cx + hx_, cy + hy_, zb), (cx - hx_, cy + hy_, zb)])
            parts.append(G.Part(bco, [(0, 1, 2, 3)], [(0, 0), (1, 0), (1, 1), (0, 1)], 'M_Rock', nmode='flat', wear=0, ao=False))

    y = y0
    row = 0
    while y < y1 - 0.05:
        h = rng.uniform(slab[0] * 0.75, slab[0] * 1.05)
        if y1 - (y + h) < 0.35:
            h = y1 - y
        x = x0 - (rng.uniform(0.2, 0.6) if row % 2 else 0)
        while x < x1 - 0.05:
            w = rng.uniform(*slab)
            a, b = max(x, x0), min(x + w, x1)
            if x1 - b < 0.3:
                b = x1
            if b - a > 0.15:
                cx, cy = (a + b) / 2, y + h / 2
                if not (skip and skip(cx, cy, (b - a) / 2, h / 2)) and rng.random() >= missing:
                    pieces = [(a, b, y, y + h)]
                    for c in cut:
                        pieces = [q for p_ in pieces for q in _rect_minus(p_, (c[0] - gap / 2, c[1] + gap / 2, c[2] - gap / 2, c[3] + gap / 2))]
                    for (pa, pb, pya, pyb) in pieces:
                        if pb - pa > 0.12 and pyb - pya > 0.12:
                            lay(pa, pb, pya, pyb)
            x = b
        y += h
        row += 1
    return parts


def stairs(x0, x1, y_front, z_bottom, n, rise, run, direction, seed, mat='M_Sandstone', side_blocks=True,
           pieces=(1.1, 1.8)):
    """Straight stair flight. direction = +1 (climbing toward +y) or -1.  Each step = stones."""
    rng = R(seed)
    parts = []
    for i in range(n):
        zt = z_bottom + rise * (i + 1)
        yb = y_front + direction * run * i
        depth = run * (n - i) + 0.05 if i == n - 1 else run + 0.06
        depth = run + 0.08
        x = x0
        while x < x1 - 0.05:
            w = rng.uniform(*pieces)
            b = min(x1, x + w)
            if x1 - b < 0.4:
                b = x1
            hh = rise + 0.12
            s = stone_block((b - x - 0.01, depth, hh), rng, bev=0.03, seg=2, chip=0.3, mat=mat)
            s.move((x + b) / 2, yb + direction * depth / 2, zt - hh / 2)
            parts.append(s)
            x = b
        # step riser filler below (hidden core)
        core = G.box((x1 - x0 - 0.04, run * 0.98, max(0.05, zt - z_bottom - rise)), bev=0, mat=mat)
        core.move((x0 + x1) / 2, yb + direction * run / 2, z_bottom + (zt - z_bottom - rise) / 2)
        core.wear = 0
        if zt - z_bottom - rise > 0.05:
            parts.append(core)
    return parts


def stairs_x(y0, y1, x_front, z_bottom, n, rise, run, direction, seed, mat='M_Sandstone'):
    """Stair flight climbing along x."""
    parts = stairs(-y1, -y0, x_front, z_bottom, n, rise, run, direction, seed, mat)
    # rotate: (x, y) -> (y', ...) : map local x (across) to world y, local y (climb) to world x
    M = np.array([[0, 1, 0], [-1, 0, 0], [0, 0, 1.0]])
    out = []
    for p in parts:
        # local coords were (x=-y_world, y=x_world); rotate -90 deg about z: (x,y)->(y,-x)
        co = p.co.copy()
        new = np.stack([co[:, 1], -co[:, 0], co[:, 2]], 1)
        p.co = new
        out.append(p)
    return out


# ----------------------------------------------------------------------------- timber
def timber(p0, p1, w, h, seed, mat='M_Wood', bev=0.012, up=(0, 0, 1)):
    rng = R(seed)
    b = G.beam(p0, p1, w, h, bev=bev, mat=mat, up=up, rng=rng, seg=1)
    b.alpha = rng.random()
    return b


def plank_floor(x0, x1, y0, y1, z, along='x', w=(0.22, 0.3), t=0.05, seed=0, mat='M_Wood'):
    rng = R(seed)
    parts = []
    if along == 'x':
        y = y0
        while y < y1 - 0.02:
            ww = rng.uniform(*w)
            b = min(y1, y + ww)
            parts.append(G.box((x1 - x0, b - y - 0.008, t), bev=0.006, mat=mat, grain=0, rng=rng).move((x0 + x1) / 2, (y + b) / 2, z - t / 2))
            y = b
    else:
        x = x0
        while x < x1 - 0.02:
            ww = rng.uniform(*w)
            b = min(x1, x + ww)
            parts.append(G.box((b - x - 0.008, y1 - y0, t), bev=0.006, mat=mat, grain=1, rng=rng).move((x + b) / 2, (y0 + y1) / 2, z - t / 2))
            x = b
    return parts


# ----------------------------------------------------------------------------- roofs
def roof_slab(corners, thick, mat, uv_axis_u, eave_drop=0.0):
    """Sloped quad slab given 4 top corners (counter-clockwise seen from above): uv in metres,
    U along uv_axis_u (unit vector in the slab plane), V up the slope."""
    c = np.array(corners, float)
    n = np.cross(c[1] - c[0], c[3] - c[0])
    n /= np.linalg.norm(n)
    if n[2] < 0:
        c = c[::-1]
        n = -n
    top = c
    bot = c - n * thick
    co = np.concatenate([top, bot])
    faces = [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]
    u = np.array(uv_axis_u, float)
    u -= n * np.dot(u, n)
    u /= np.linalg.norm(u)
    v = np.cross(n, u)
    uv = []
    for f in faces:
        for i in f:
            p = co[i]
            uv.append((float(np.dot(p, u)), float(np.dot(p, v))))
    return G.Part(co, faces, uv, mat, nmode='weighted', sharp=40, wear=0.6)


def gable_roof(x0, x1, y0, y1, z_eave, z_ridge, overhang, ridge_axis, seed, mat='M_RoofTile',
               thick=0.12, ridge_tiles=True, fascia=True):
    """Two-slope roof over a rectangle. ridge_axis 'x' or 'y'."""
    rng = R(seed)
    parts = []
    o = overhang
    if ridge_axis == 'x':
        ym = (y0 + y1) / 2
        A = [(x0 - o, y0 - o, z_eave - o * (z_ridge - z_eave) / ((y1 - y0) / 2)), (x1 + o, y0 - o, None),
             (x1 + o, ym, z_ridge), (x0 - o, ym, z_ridge)]
        ze = A[0][2]
        s1 = [(x0 - o, y0 - o, ze), (x1 + o, y0 - o, ze), (x1 + o, ym, z_ridge), (x0 - o, ym, z_ridge)]
        s2 = [(x1 + o, y1 + o, ze), (x0 - o, y1 + o, ze), (x0 - o, ym, z_ridge), (x1 + o, ym, z_ridge)]
        parts.append(roof_slab(s1, thick, mat, (1, 0, 0)))
        parts.append(roof_slab(s2, thick, mat, (-1, 0, 0)))
        if ridge_tiles:
            parts.append(G.tube([(x0 - o - 0.05, ym, z_ridge + 0.02), (x1 + o + 0.05, ym, z_ridge + 0.02)], 0.11,
                                sides=10, mat=mat, cap='flat', nmode='smooth'))
        if fascia:
            for yy in (y0 - o, y1 + o):
                parts.append(G.box((x1 - x0 + 2 * o + 0.04, 0.05, 0.2), bev=0.01, mat='M_WoodDark', grain=0, rng=rng)
                             .move((x0 + x1) / 2, yy - 0.02 * np.sign(yy - ym), ze - 0.12))
    else:
        xm = (x0 + x1) / 2
        ze = z_eave - o * (z_ridge - z_eave) / ((x1 - x0) / 2)
        s1 = [(x0 - o, y1 + o, ze), (x0 - o, y0 - o, ze), (xm, y0 - o, z_ridge), (xm, y1 + o, z_ridge)]
        s2 = [(x1 + o, y0 - o, ze), (x1 + o, y1 + o, ze), (xm, y1 + o, z_ridge), (xm, y0 - o, z_ridge)]
        parts.append(roof_slab(s1, thick, mat, (0, -1, 0)))
        parts.append(roof_slab(s2, thick, mat, (0, 1, 0)))
        if ridge_tiles:
            parts.append(G.tube([(xm, y0 - o - 0.05, z_ridge + 0.02), (xm, y1 + o + 0.05, z_ridge + 0.02)], 0.11,
                                sides=10, mat=mat, cap='flat', nmode='smooth'))
        if fascia:
            for xx in (x0 - o, x1 + o):
                parts.append(G.box((0.05, y1 - y0 + 2 * o + 0.04, 0.2), bev=0.01, mat='M_WoodDark', grain=1, rng=rng)
                             .move(xx - 0.02 * np.sign(xx - xm), (y0 + y1) / 2, ze - 0.12))
    return parts


# ----------------------------------------------------------------------------- misc
def disc_y(cx, cz, y, r, thick, sides=32, mat='M_Bronze', facing=-1):
    """Cylinder whose axis is along Y (faces toward facing*Y)."""
    p = G.lathe([(0, 0), (r, 0), (r, thick), (0, thick)], sides, mat, nmode='weighted')
    p.rot(G.rx(-math.pi / 2 * facing))
    p.move(cx, y, cz)
    return p


def cylinder(a, b, r, sides=12, mat='M_Bronze', caps=True, nmode='smooth'):
    a = np.array(a, float)
    b = np.array(b, float)
    L = float(np.linalg.norm(b - a))
    prof = [(0, 0), (r, 0), (r, L), (0, L)] if caps else [(r, 0), (r, L)]
    p = G.lathe(prof, sides, mat, nmode='weighted' if caps else nmode)
    Rm = G.rot_from_to((0, 0, 1), (b - a) / L)
    p.xf(Rm, a)
    return p


def torus(c, axis, R_, r, seg=24, sides=8, mat='M_Bronze'):
    pts = [(R_ * math.cos(TAU * i / seg), R_ * math.sin(TAU * i / seg), 0) for i in range(seg)]
    t = G.tube(pts, r, sides=sides, mat=mat, closed=True, nmode='smooth')
    t.xf(G.rot_from_to((0, 0, 1), axis), c)
    return t


# ----------------------------------------------------------------------------- drains (bản 9b)
DRAIN_WATER = []          # (x0, x1, y0, y1, z) of the still water at the bottom of each drain pit (build_world makes them)


def drain_pit(cx, cy, top, rng, half=0.3, depth=0.85, out=(1, 0), frame=0.13, bars='x', mat='M_Paving'):
    """A built drain, not a grid laid on the ground: a flush stone frame with a rebate, a rusted iron grille lying in it
    (flat bars on two cross bearers), a stone-lined pit under it with a little dark water at the bottom, and a terracotta
    outlet pipe low in one wall that carries the water away underground. top: the floor level the frame is flush with.
    Returns (parts, opening rect) — the caller cuts the paving / earth sheet with the rect (frame included)."""
    parts = []
    ho = half + frame
    # frame: four dressed stones, worn on the top edges
    for (sx, sy, mx, my) in ((2 * ho, frame, 0, -(half + frame / 2)), (2 * ho, frame, 0, half + frame / 2),
                             (frame, 2 * half, -(half + frame / 2), 0), (frame, 2 * half, half + frame / 2, 0)):
        parts.append(stone_block((sx, sy, 0.24), rng, bev=0.02, seg=1, chip=0.45, mat=mat).move(cx + mx, cy + my, top - 0.12 + 0.004))
    # pit lining: small dark stones in courses, from under the frame down to the floor of the pit
    zb = top - depth
    t = 0.12
    for side in range(4):
        horiz = side < 2
        sgn = -1 if side % 2 == 0 else 1
        L_ = 2 * (half + (t if horiz else 0))
        z = top - 0.24
        while z > zb + 0.02:
            ch = min(rng.uniform(0.15, 0.22), z - zb)
            a = -L_ / 2
            while a < L_ / 2 - 0.02:
                ln = min(rng.uniform(0.2, 0.34), L_ / 2 - a)
                c_ = a + ln / 2
                if horiz:
                    blk = stone_block((ln - 0.008, t, ch - 0.008), rng, bev=0.012, seg=1, chip=0.3, mat='M_Rock')
                    parts.append(blk.move(cx + c_, cy + sgn * (half + t / 2), z - ch / 2))
                else:
                    blk = stone_block((t, ln - 0.008, ch - 0.008), rng, bev=0.012, seg=1, chip=0.3, mat='M_Rock')
                    parts.append(blk.move(cx + sgn * (half + t / 2), cy + c_, z - ch / 2))
                a += ln
            z -= ch
    parts.append(stone_block((2 * half + 0.1, 2 * half + 0.1, 0.1), rng, bev=0.01, seg=1, chip=0.2, mat='M_Rock').move(cx, cy, zb - 0.05))
    # the outlet: a terracotta pipe mouth low in the downstream wall, dark inside
    ox, oy = out
    zp = zb + 0.17
    wall_c = np.array([cx + ox * half, cy + oy * half, zp])
    axis = (-ox, -oy, 0)
    parts.append(torus(tuple(wall_c - np.array([ox, oy, 0]) * 0.02), axis, 0.085, 0.028, seg=14, sides=6, mat='M_Terracotta'))
    disc = cylinder(tuple(wall_c + np.array([ox, oy, 0]) * 0.02), tuple(wall_c - np.array([ox, oy, 0]) * 0.006), 0.075, sides=12, mat='M_Iron')
    parts.append(disc)
    # the grille: two cross bearers in the rebate, flat bars on them (top just under the frame's top)
    nb = max(4, int(round(2 * half / 0.1)))
    for k in (-1, 1):
        o = k * half * 0.55
        if bars == 'x':
            parts.append(G.box((0.03, 2 * half + 0.08, 0.028), bev=0.004, mat='M_Iron').move(cx + o, cy, top - 0.052))
        else:
            parts.append(G.box((2 * half + 0.08, 0.03, 0.028), bev=0.004, mat='M_Iron').move(cx, cy + o, top - 0.052))
    for k in range(nb):
        o = -half + (k + 0.5) * (2 * half) / nb
        if bars == 'x':
            parts.append(G.box((2 * half + 0.08, 0.024, 0.03), bev=0.004, mat='M_Iron').move(cx, cy + o, top - 0.022))
        else:
            parts.append(G.box((0.024, 2 * half + 0.08, 0.03), bev=0.004, mat='M_Iron').move(cx + o, cy, top - 0.022))
    DRAIN_WATER.append((cx - half + 0.01, cx + half - 0.01, cy - half + 0.01, cy + half - 0.01, zb + 0.09))
    return parts, (cx - ho, cx + ho, cy - ho, cy + ho)
