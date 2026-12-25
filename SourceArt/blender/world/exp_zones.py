"""exp_zones.py — architecture of the three-chapter expansion (static chunks + colliders + anchors).

  cistern()        four vaulted chambers under the court, flood corridors, the survey team's camp, the stele room, the collapsed east
                   chamber, the pool stair, the shortcut stair to the court and the dog-leg stair up to the sanctuary altar
  fall_and_obs()   the rock-cut alcove behind the waterfall, the spiral shaft and the observatory platform on the cliff top
  garden()         the vantage planter and the brackets of the lumen stones
  shrine_rooms()   the mirror-maze room, the shadow room, the water-lock basin
  forest()         stair tree, canopy decks, rope bridge, dry stream bed, invisible boundary, junction triggers
Everything uses zones.col / zones.ramp so check_reach and the game see the same colliders.
"""
import math, random, sys
import numpy as np
sys.path.insert(0, '/home/claude/work/blender/props')
sys.path.insert(0, '/home/claude/work/blender/world')
import propgeo as G
import kit
import layout as L
import zones as Z
from objspec import Spec

TAU = math.tau
TRIGS = []        # (name, centre, size)   gameplay trigger volumes (TRIG_*)
COLX = []         # (name, centre, size)   colliders switched by the runtime (COLX_*)
ANCHORS = []      # (name, pos)
LIGHTS = []       # (name, pos, kind)
TORCHES = []      # (name, wall point (x, y), inward normal (x, y), flame z)   bản 8: wall torches you can see
WATER = []        # Spec list for water surfaces (W_*)
EXTRA_TREES = []  # (proto, (x, y, z), yaw, scale, collide)  giants the structures are built around


def V(*a):
    return np.array(a, float)


def ground(x, y):
    import dress as D
    return float(D.terrain_height(np.array([x]), np.array([y]))[0])


# ============================================================================ generic pieces
def vault(x0, x1, y0, y1, spring, crown, axis='y', seed=0, mat='M_Sandstone', n=10, ribs=True, holes=()):
    """Barrel vault seen from below. axis 'y': the arch spans x0..x1 and runs along y; axis 'x': spans y0..y1, runs along x.
    holes: square openings (x0, x1, y0, y1) through the vault (light wells): the grid gets a line on every hole edge and the
    faces inside are left out, so the opening is cut exactly."""
    if axis == 'y':
        a0, a1, b0, b1 = x0, x1, y0, y1
    else:
        a0, a1, b0, b1 = y0, y1, x0, x1
    nb = max(2, int((b1 - b0) / 0.8))
    av = [(a0 + (a1 - a0) * i / n) for i in range(n + 1)]
    bv = [(b0 + (b1 - b0) * j / nb) for j in range(nb + 1)]
    for h in holes:
        ha = (h[0], h[1]) if axis == 'y' else (h[2], h[3])
        hb = (h[2], h[3]) if axis == 'y' else (h[0], h[1])
        av += [v for v in ha if a0 < v < a1]
        bv += [v for v in hb if b0 < v < b1]
    av = sorted(set(round(v, 5) for v in av))
    bv = sorted(set(round(v, 5) for v in bv))
    P = np.zeros((len(bv), len(av), 3))
    for j, b in enumerate(bv):
        for i, a in enumerate(av):
            t = (a - a0) / (a1 - a0)
            z = spring + (crown - spring) * math.sin(math.pi * t)
            P[j, i] = (a, b, z) if axis == 'y' else (b, a, z)
    part = G.grid(P, mat=mat, nmode='smooth', wear=0.3)
    if holes:
        keep, kuv, k = [], [], 0
        for f in part.faces:
            c = part.co[list(f)].mean(0)
            if not any(h[0] < c[0] < h[1] and h[2] < c[1] < h[3] for h in holes):
                keep.append(f)
                kuv.extend(part.uv[k:k + len(f)])
            k += len(f)
        part = G.Part(part.co, keep, kuv, mat, nmode='smooth', wear=0.3)
    f = part.faces[0]
    nrm = np.cross(part.co[f[1]] - part.co[f[0]], part.co[f[2]] - part.co[f[0]])
    if nrm[2] > 0:
        part.flip()
    out = [part]
    if ribs:
        nr = int((b1 - b0) / 2.4)
        for k in range(1, nr + 1):
            b = b0 + (b1 - b0) * k / (nr + 1)
            # no transverse rib across a well opening
            if any(((h[2] if axis == 'y' else h[0]) - 0.25 < b < (h[3] if axis == 'y' else h[1]) + 0.25) and
                   ((h[0] if axis == 'y' else h[2]) < (a0 + a1) / 2 < (h[1] if axis == 'y' else h[3])) for h in holes):
                continue
            pts = []
            for i in range(n + 1):
                t = i / n
                a = a0 + (a1 - a0) * t
                z = spring + (crown - spring) * math.sin(math.pi * t) - 0.05
                pts.append((a, b, z) if axis == 'y' else (b, a, z))
            out.append(G.tube(pts, 0.11, sides=4, mat=mat, cap='flat', nmode='weighted', phase=math.pi / 4))
    return out


def room(chunk, x0, x1, y0, y1, floor, wall_top, crown, openings, seed, axis=None, thick=0.6, paving=True, skip=(), mat_floor='M_Paving',
         ruin=0.0, holes=()):
    """Underground room: coursed walls OUTSIDE the interior rectangle (corners filled by the E/W walls), paving, a barrel vault and
    colliders. The two end walls of the vault rise to the crown so the lunettes are closed.
    openings: side -> list of (a0, a1, z0, z1) in world coordinates along that side (x for N/S, y for E/W)."""
    rng = random.Random(seed)
    ax = axis or ('y' if (x1 - x0) <= (y1 - y0) else 'x')
    ends = ('N', 'S') if ax == 'y' else ('E', 'W')
    sides = {'S': ((x0, y0 - thick / 2), (x1, y0 - thick / 2), 'x', x0, x1), 'N': ((x0, y1 + thick / 2), (x1, y1 + thick / 2), 'x', x0, x1),
             'W': ((x0 - thick / 2, y0 - thick), (x0 - thick / 2, y1 + thick), 'y', y0 - thick, y1 + thick),
             'E': ((x1 + thick / 2, y0 - thick), (x1 + thick / 2, y1 + thick), 'y', y0 - thick, y1 + thick)}
    for sd, (p0, p1, along, a_start, a_end) in sides.items():
        if sd in skip:
            continue
        top = crown + 0.15 if sd in ends else wall_top
        kw = dict(course=(0.35, 0.55), length=(0.7, 1.3), bev=0.04, ruin=ruin)

        def pt(a):
            return (a, p0[1]) if along == 'x' else (p0[0], a)
        # (bản 9b) walls go 0.6 m below the floor (was 0.3, exactly the corridor floor): under a doorway the sill and the
        # corridor paving met edge to edge and light showed through the slit beneath the room's floor
        wb = floor - 0.6
        cur = a_start
        for k, (a0, a1, z0, z1) in enumerate(sorted(openings.get(sd, []))):
            if a0 - cur > 0.12:
                Z.wall(chunk, pt(cur), pt(a0), wb, top, thick, seed + ord(sd) + 7 * k, **kw)
            if top - z1 > 0.12:
                Z.wall(chunk, pt(a0), pt(a1), z1, top, thick, seed + ord(sd) + 11 * k + 3, **dict(kw, course=(0.3, 0.45)))
            if z0 - (wb) > 0.12:
                Z.wall(chunk, pt(a0), pt(a1), wb, z0, thick, seed + ord(sd) + 13 * k + 5, **dict(kw, course=(0.15, 0.3)))
            mid = pt((a0 + a1) / 2)
            ln = a1 - a0 + 0.5
            blk = kit.stone_block((ln, thick + 0.08, 0.32) if along == 'x' else (thick + 0.08, ln, 0.32), rng, bev=0.03, seg=2, chip=0.3)
            chunk.append(blk.move(mid[0], mid[1], z1 + 0.16))
            cur = a1
        if a_end - cur > 0.12:
            Z.wall(chunk, pt(cur), pt(a_end), wb, top, thick, seed + ord(sd) + 97, **kw)
    if paving:
        chunk.extend(kit.paving(x0, x1, y0, y1, floor, seed + 500, slab=(0.6, 1.0), missing=0.03, mat=mat_floor))
    Z.col('Stone', ((x0 + x1) / 2, (y0 + y1) / 2, floor - 0.2), (x1 - x0, y1 - y0, 0.4))
    chunk.extend(vault(x0 - 0.02, x1 + 0.02, y0 - 0.02, y1 + 0.02, wall_top, crown, ax, seed + 900, holes=holes))
    if holes:
        Z.col_holes('Stone', x0 - 0.6, x1 + 0.6, y0 - 0.6, y1 + 0.6, crown + 0.6, 0.6, list(holes))
    else:
        Z.col('Stone', ((x0 + x1) / 2, (y0 + y1) / 2, crown + 0.3), (x1 - x0 + 1.2, y1 - y0 + 1.2, 0.6))


def well_hole(w):
    """The square opening a light well cuts through the vault crown."""
    h = L.WELL['inner']
    return (w['c'][0] - h, w['c'][0] + h, w['c'][1] - h, w['c'][1] + h)


def light_well(chunk, w, crown, floor, seed):
    """(bản 9) A light well over a flood chamber: an opening in the crown of the vault framed by a projecting stone collar, a
    square shaft lined with small coursed stones up through the fill, and at the top an old well-head: four worn stone slabs
    standing 0.42 m out of the paving (or the garden soil), an iron grille resting in their rebate — rusted, one bar bowed.
    The sky shows through the grille from below; the shaft is too deep and narrow for direct sun to reach the floor, so the
    beam under it is soft sky light, set by the hour and the weather in Atmosphere."""
    rng = random.Random(seed)
    cx, cy = w['c']
    surf = w['surf']
    hi, t, ch_ = L.WELL['inner'], L.WELL['wall'], L.WELL['curb']
    kw = dict(course=(0.17, 0.27), length=(0.28, 0.5), bev=0.025)
    z0, z1 = crown - 0.14, surf - 0.03
    # shaft lining (the walls run past each other at the corners: no slit at a corner)
    Z.wall(chunk, (cx - hi - t, cy - hi - t / 2), (cx + hi + t, cy - hi - t / 2), z0, z1, t, seed + 1, **kw)
    Z.wall(chunk, (cx - hi - t, cy + hi + t / 2), (cx + hi + t, cy + hi + t / 2), z0, z1, t, seed + 2, **kw)
    Z.wall(chunk, (cx - hi - t / 2, cy - hi), (cx - hi - t / 2, cy + hi), z0, z1, t, seed + 3, **kw)
    Z.wall(chunk, (cx + hi + t / 2, cy - hi), (cx + hi + t / 2, cy + hi), z0, z1, t, seed + 4, **kw)
    # collar round the opening on the underside of the vault (the oculus reads as built, not broken through)
    cw = 0.15
    for (sx, sy, mx, my) in ((2 * (hi + cw), cw, 0, -(hi + cw / 2)), (2 * (hi + cw), cw, 0, hi + cw / 2),
                             (cw, 2 * hi, -(hi + cw / 2), 0), (cw, 2 * hi, hi + cw / 2, 0)):
        blk = kit.stone_block((sx, sy, 0.13), rng, bev=0.02, seg=2, chip=0.35)
        chunk.append(blk.move(cx + mx, cy + my, crown - 0.045))
    # the well-head: four slabs, the long ones on north and south, set a little out of true by the years
    hh = ch_ + 0.3
    zc = surf + ch_ - hh / 2
    slabs = (((2 * (hi + t), t, hh), (0, -(hi + t / 2))), ((2 * (hi + t), t, hh), (0, hi + t / 2)),
             ((t, 2 * hi, hh), (-(hi + t / 2), 0)), ((t, 2 * hi, hh), (hi + t / 2, 0)))
    for k, (size, (mx, my)) in enumerate(slabs):
        blk = kit.stone_block(size, rng, bev=0.045, seg=2, chip=0.75, mat='M_Sandstone')
        blk.rot(G.rx(rng.uniform(-0.012, 0.012)) @ G.ry(rng.uniform(-0.012, 0.012)) @ G.rz(rng.uniform(-0.01, 0.01)))
        chunk.append(blk.move(cx + mx, cy + my, zc - rng.uniform(0.0, 0.025) * (k % 2)))
    Z.col('Stone', (cx, cy, surf + (ch_ - 0.4) / 2), (2 * (hi + t), 2 * (hi + t), ch_ + 0.4))
    # the grille: a flat-bar frame lying in the rebate on the slabs, five bars each way riveted where they cross
    zg = surf + ch_ - 0.012
    fr = hi + 0.07
    grille = []
    for sgn in (-1, 1):
        grille.append(G.box((2 * fr + 0.04, 0.04, 0.022), bev=0.004, mat='M_Iron').move(cx, cy + sgn * fr, zg))
        grille.append(G.box((0.04, 2 * fr, 0.022), bev=0.004, mat='M_Iron').move(cx + sgn * fr, cy, zg))
    bent = rng.randrange(5)
    for k in range(5):
        o = -hi + (k + 1) * (2 * hi) / 6
        bar = G.box((2 * fr, 0.026, 0.02), bev=0.003, grain=0, cuts=8, mat="M_Iron").move(cx, cy + o, zg - 0.004)
        if k == bent:
            # one bar bowed down in the middle (something heavy fell on it once)
            bar.deform(lambda co, cx=cx, fr=fr: co - np.outer(np.clip(1.0 - ((co[:, 0] - cx) / fr) ** 2, 0, 1) * 0.035, (0, 0, 1)))
        grille.append(bar)
        grille.append(G.box((0.026, 2 * fr, 0.02), bev=0.003, mat='M_Iron').move(cx + o, cy, zg + 0.012))
    # lead-set iron staples at the corners hold the grille to the stone
    for sx_ in (-1, 1):
        for sy_ in (-1, 1):
            grille.append(G.box((0.06, 0.06, 0.03), bev=0.006, mat='M_Iron').move(cx + sx_ * (fr + 0.01), cy + sy_ * (fr + 0.01), zg + 0.006))
    chunk.extend(grille)
    # a few stones and grit fallen through the bars onto the floor below, under the opening
    for k in range(5):
        r_ = rng.uniform(0.04, 0.09)
        blk = kit.stone_block((r_ * 1.4, r_, r_ * 0.7), rng, bev=0.02, seg=1, chip=0.8)
        blk.rot(G.rz(rng.uniform(0, TAU)))
        chunk.append(blk.move(cx + rng.uniform(-0.45, 0.45), cy + rng.uniform(-0.45, 0.45), floor + r_ * 0.3))
    # the soft column of sky light: from inside the shaft down to the floor, widening a little
    Z.BEAMS.append((f'FX_BeamGrate{w["name"]}', (cx, cy, surf - 0.2), (cx, cy, floor + 0.02), 0.95))


def corridor(chunk, x0, x1, y0, y1, floor, top, seed, along='x', crown=None):
    """Narrow vaulted passage with walls on its two long sides (its ends open into room-wall openings)."""
    t = 0.5
    kw = dict(course=(0.3, 0.45), length=(0.6, 1.1), bev=0.035)
    # the side walls stop 2 cm inside the rooms' 0.6 m walls: run to the rooms' inner faces, their end caps lay in the same
    # plane as those faces (flickering patches either side of every doorway) and their faces doubled the opening reveals
    ins = 0.58
    if along == 'x':
        for yy in (y0 - t / 2, y1 + t / 2):
            Z.wall(chunk, (x0 + ins, yy), (x1 - ins, yy), floor - 0.3, top, t, seed + int(yy * 10), **kw)
    else:
        for xx in (x0 - t / 2, x1 + t / 2):
            Z.wall(chunk, (xx, y0 + ins), (xx, y1 - ins), floor - 0.3, top, t, seed + int(xx * 10), **kw)
    chunk.extend(kit.paving(x0, x1, y0, y1, floor, seed + 50, slab=(0.5, 0.8), missing=0.02))
    Z.col('Stone', ((x0 + x1) / 2, (y0 + y1) / 2, floor - 0.2), (x1 - x0 + 0.02, y1 - y0, 0.4))
    cr = crown if crown is not None else top + 0.7
    chunk.extend(vault(x0, x1, y0, y1, top, cr, 'x' if along == 'x' else 'y', seed + 60, n=8, ribs=False))
    Z.col('Stone', ((x0 + x1) / 2, (y0 + y1) / 2, cr + 0.3), (x1 - x0 + 0.6, y1 - y0 + 1.2, 0.6))


def slab_ceiling(chunk, x0, x1, y0, y1, z_under, thick, seed, holes=()):
    """Flat stone ceiling (big lintel slabs seen from below) covering the rectangle minus holes."""
    rng = random.Random(seed)
    x = x0
    while x < x1 - 0.05:
        w = min(x1, x + rng.uniform(0.7, 1.1))
        if x1 - w < 0.35:
            w = x1
        ys = sorted({y0, y1} | {min(max(h[i], y0), y1) for h in holes for i in (2, 3)})
        for j in range(len(ys) - 1):
            ya, yb = ys[j], ys[j + 1]
            mx, my = (x + w) / 2, (ya + yb) / 2
            if any(h[0] <= mx <= h[1] and h[2] <= my <= h[3] for h in holes) or yb - ya < 0.05:
                continue
            blk = kit.stone_block((w - x - 0.012, yb - ya - 0.012, thick), rng, bev=0.025, seg=1, chip=0.25)
            chunk.append(blk.move(mx, my, z_under + thick / 2))
        x = w


def ring_wall(chunk, c, r, z0, z1, thick, seed, gaps=(), nseg=16, mat='M_Sandstone', a_range=(0.0, 360.0)):
    """Polygonal ring wall, centre line radius r. gaps: (angle_deg, half_width_m, z_open_top): open from z0 to z_open_top over
    +-half_width (measured along the wall), wall above. a_range limits the ring to an arc (degrees, counter-clockwise)."""
    cx, cy = c
    brk = set(np.linspace(a_range[0], a_range[1], nseg + 1))
    gl = []
    for (ang, hw, zt) in gaps:
        da = math.degrees(math.asin(min(0.99, hw / r)))
        gl.append(((ang - da) % 360.0, 2 * da, zt))
        brk |= {(ang - da) % 360.0, (ang + da) % 360.0}
    brk = sorted(b for b in brk if a_range[0] - 1e-6 <= b <= a_range[1] + 1e-6)
    kw = dict(course=(0.35, 0.5), length=(0.45, 0.85), bev=0.03, mat=mat)
    for k in range(len(brk) - 1):
        a, b = brk[k], brk[k + 1]
        if b - a < 0.5:
            continue
        mid = (a + b) / 2
        p0 = (cx + math.cos(math.radians(a)) * r, cy + math.sin(math.radians(a)) * r)
        p1 = (cx + math.cos(math.radians(b)) * r, cy + math.sin(math.radians(b)) * r)
        gap = next((g for g in gl if (mid - g[0]) % 360.0 <= g[1] + 1e-6), None)
        if gap is None:
            Z.wall(chunk, p0, p1, z0, z1, thick, seed + 31 * k, **kw)
        elif z1 - gap[2] > 0.12:
            Z.wall(chunk, p0, p1, gap[2], z1, thick, seed + 31 * k + 7, **kw)


def spiral_steps(chunk, cx, cy, r_in, r_out, z0, z1, ang0, turns, seed, mat='M_Sandstone', step_h=0.18, kind='Stone', solid=True):
    """Spiral stair turning counter-clockwise as it climbs from z0 (first step starts at angle ang0, degrees) to z1 (top of the last
    step). Colliders: one chord ramp per step through the middle of the treads. Returns (n, da_deg, rise, top_angle_deg)."""
    n = max(8, int(math.ceil((z1 - z0) / step_h)))
    da = turns * 360.0 / n
    rise = (z1 - z0) / n
    rm = (r_in + r_out) / 2
    thick = 0.16 if not solid else None
    for i in range(n):
        a0 = math.radians(ang0 + i * da)
        a1 = math.radians(ang0 + (i + 1) * da + da * 0.06)
        zt = z0 + rise * (i + 1)
        zb = zt - (thick if thick else min(0.4, rise + 0.22))
        ring = []
        for a in (a0, a1):
            ring.append((cx + math.cos(a) * r_in, cy + math.sin(a) * r_in))
            ring.append((cx + math.cos(a) * r_out, cy + math.sin(a) * r_out))
        (ix0, iy0), (ox0, oy0), (ix1, iy1), (ox1, oy1) = ring
        top = [(ix0, iy0, zt), (ox0, oy0, zt), (ox1, oy1, zt), (ix1, iy1, zt)]
        co = np.array(top + [(x, y, zb) for (x, y, _) in top])
        faces = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
        # orientation: top face normal must point up
        n_ = np.cross(co[3] - co[0], co[1] - co[0])
        if n_[2] < 0:
            faces = [tuple(reversed(f)) for f in faces]
        uv = [((c[0] + c[1]) * 0.8, c[2] * 0.8) for f in faces for c in co[list(f)]]
        chunk.append(G.Part(co, faces, uv, mat, nmode='weighted', sharp=40, wear=0.8))
        am, an = math.radians(ang0 + (i + 0.5) * da), math.radians(ang0 + (i + 1.5) * da)
        p0 = (cx + math.cos(am) * rm, cy + math.sin(am) * rm, zt)
        if i < n - 1:
            p1 = (cx + math.cos(an) * rm, cy + math.sin(an) * rm, zt + rise)
            Z.ramp(kind, p0, p1, r_out - r_in, 0.3)
        else:
            p1 = (cx + math.cos(math.radians(ang0 + n * da)) * rm, cy + math.sin(math.radians(ang0 + n * da)) * rm, zt)
            Z.ramp(kind, p0, p1, r_out - r_in, 0.3)
    return n, da, rise, ang0 + n * da


def fan_floor(chunk, cx, cy, r, z, a0, a1, seed, kind='Stone', mat='M_Paving', n=8, thick=0.3):
    """Flat sector a0..a1 (degrees) of radius r at height z: wedge slabs + rotated box colliders."""
    rng = random.Random(seed)
    for k in range(n):
        aa = math.radians(a0 + (a1 - a0) * k / n)
        ab = math.radians(a0 + (a1 - a0) * (k + 1) / n)
        co = np.array([(cx, cy, z), (cx + math.cos(aa) * r, cy + math.sin(aa) * r, z), (cx + math.cos(ab) * r, cy + math.sin(ab) * r, z),
                       (cx, cy, z - 0.14), (cx + math.cos(aa) * r, cy + math.sin(aa) * r, z - 0.14), (cx + math.cos(ab) * r, cy + math.sin(ab) * r, z - 0.14)])
        faces = [(0, 1, 2), (3, 5, 4), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)]
        uv = [(c[0], c[1]) for f in faces for c in co[list(f)]]
        chunk.append(G.Part(co, faces, uv, mat, nmode='weighted', sharp=40, wear=0.7))
        am = (aa + ab) / 2
        w = 2 * r * math.tan((ab - aa) / 2) + 0.04
        Z.col(kind, (cx + math.cos(am) * r / 2, cy + math.sin(am) * r / 2, z - thick / 2), (r + 0.04, w, thick), math.degrees(am))


def arc_rail(chunk, cx, cy, r, z, a0, a1, seed, h=1.0, kind='Stone', mat='stone', step=20.0):
    """Parapet / railing along an arc (degrees a0..a1, counter-clockwise) with colliders."""
    rng = random.Random(seed)
    n = max(1, int(abs(a1 - a0) / step))
    for k in range(n):
        a = math.radians(a0 + (a1 - a0) * k / n)
        b = math.radians(a0 + (a1 - a0) * (k + 1) / n)
        p0 = (cx + math.cos(a) * r, cy + math.sin(a) * r)
        p1 = (cx + math.cos(b) * r, cy + math.sin(b) * r)
        if mat == 'stone':
            chunk.extend(kit.coursed_wall(p0, p1, z - 0.05, z + h - 0.12, 0.26, seed + k, course=(0.25, 0.35), length=(0.4, 0.7), bev=0.025))
            Z.coping(chunk, p0, p1, z + h - 0.12, 0.26, seed + 50 + k, h=0.12, over=0.03)
        else:
            chunk.append(kit.timber((p0[0], p0[1], z), (p0[0], p0[1], z + h), 0.07, 0.07, seed + k))
            chunk.append(G.tube([(p0[0], p0[1], z + h - 0.05), (p1[0], p1[1], z + h - 0.05)], 0.03, sides=5, mat='M_Rope', cap='flat'))
            chunk.append(G.tube([(p0[0], p0[1], z + h * 0.5), (p1[0], p1[1], z + h * 0.5)], 0.022, sides=5, mat='M_Rope', cap='flat'))
        Z.col_seg(kind, p0, p1, z - 0.2, z + 1.4, 0.2)
    if mat != 'stone':
        b = math.radians(a1)
        chunk.append(kit.timber((cx + math.cos(b) * r, cy + math.sin(b) * r, z), (cx + math.cos(b) * r, cy + math.sin(b) * r, z + h), 0.07, 0.07, seed + 99))


def rect_water(name, x0, x1, y0, y1, z, n=6, depth=0.5):
    import water as W
    WATER.append(Spec(name, [W.rect(x0, x1, y0, y1, z, 'M_Water', n=n, depth=depth)], pivot=((x0 + x1) / 2, (y0 + y1) / 2, z), ao=False))


# ============================================================================ CISTERN
def cistern():
    ch = {'ENV_CisternC0': [], 'ENV_CisternWest': [], 'ENV_CisternCamp': [], 'ENV_SteleRoom': [], 'ENV_DigChamber': [], 'ENV_CisternStairs': [],
          'ENV_AltarStair': []}
    C = L.CISTERN
    fl = C['floor']
    top = -2.25
    crown = C['crown']
    CH = L.CHAMBERS
    CO = L.CORRIDORS
    cf = C['corridor_floor']
    door_top = fl + 2.4
    a_, b_, c_, d_, e_, run = CO['A'], CO['B'], CO['C'], CO['D'], CO['E'], CO['RUN']
    ps = L.POOL_STAIR
    sc = L.SHORTCUT
    td = L.TABLET_DOOR
    # ---- C0 entry hall at the foot of the pool stair; corridor A leaves west
    c0 = CH['C0']
    room(ch['ENV_CisternC0'], *c0['x'], *c0['y'], fl, top, crown,
         {'S': [(ps['x'][0] - 0.1, ps['x'][1] + 0.1, fl, fl + 2.7)], 'W': [(a_['y'][0], a_['y'][1], fl, door_top)]}, 5000)
    # ---- pool stair: climbs south from C0 to the hatch in the pool floor
    E = ch['ENV_CisternStairs']
    n = ps['n']
    y_bot = ps['y_top'] + n * ps['run']
    E.extend(kit.stairs(ps['x'][0], ps['x'][1], y_bot, fl, n, ps['rise'], ps['run'], -1, 5010))
    # (bản 8) the steeper stair ends short of the hall: a landing slab between its foot and the hall's south door
    if y_bot < c0['y'][0] + 0.05:
        E.append(G.box((ps['x'][1] - ps['x'][0] + 0.1, c0['y'][0] + 0.12 - y_bot, 0.3), bev=0.01, mat='M_Paving')
                 .move((ps['x'][0] + ps['x'][1]) / 2, (y_bot + c0['y'][0] + 0.12) / 2, fl - 0.15))
        Z.col('Stone', ((ps['x'][0] + ps['x'][1]) / 2, (y_bot + c0['y'][0] + 0.12) / 2, fl - 0.2), (ps['x'][1] - ps['x'][0] + 0.1, c0['y'][0] + 0.12 - y_bot, 0.4))
    Z.stair_ramp('Stone', ps['x'][0], ps['x'][1], y_bot, fl, n, ps['rise'], ps['run'], -1, 'y', extra=0.25)
    hatch_y = L.POOL_HATCH['y']
    stair_tunnel(E, ps['x'], y_bot, fl, n, ps['rise'], ps['run'], -1, 'y', ceil_max=L.POOL['floor'] - 0.42, open_from=hatch_y[1],
                 surface=L.POOL['floor'], seed=5011, end_wall=c0['y'][0] - 0.6)
    # ---- corridor A (floods with every surge) and C1 (lever 0)
    corridor(ch['ENV_CisternWest'], a_['x'][0], a_['x'][1], a_['y'][0], a_['y'][1], cf, fl + 2.0, 5020, 'x')
    c1 = CH['C1']
    room(ch['ENV_CisternWest'], *c1['x'], *c1['y'], fl, top, crown,
         {'E': [(a_['y'][0], a_['y'][1], fl, door_top)], 'N': [(b_['x'][0], b_['x'][1], fl, door_top)], 'W': [(-1.8, -0.6, fl, door_top)]}, 5030,
         holes=[well_hole(L.LIGHT_WELLS[0])])
    # ---- lumen-run gallery (shrine 5): west of C1, its east side north of y -2.6 is C1's west wall
    gx0, gx1 = run['x']
    gy0, gy1 = run['y']
    room(ch['ENV_CisternWest'], gx0, gx1, gy0, gy1, fl, top, crown - 0.4, {}, 5040, axis='y', skip=('E',))
    Z.wall(ch['ENV_CisternWest'], (gx1 + 0.3, gy0 - 0.6), (gx1 + 0.3, c1['y'][0] - 0.6), fl - 0.3, top, 0.6, 5045, course=(0.35, 0.55), length=(0.7, 1.3))
    # ---- corridor B (old flood channel) and C2 (lever 1)
    corridor(ch['ENV_CisternWest'], b_['x'][0], b_['x'][1], b_['y'][0], b_['y'][1], cf, fl + 2.0, 5050, 'y')
    c2 = CH['C2']
    room(ch['ENV_CisternWest'], *c2['x'], *c2['y'], fl, top, crown,
         {'S': [(b_['x'][0], b_['x'][1], fl, door_top)], 'E': [(c_['y'][0], c_['y'][1], fl, door_top)]}, 5060,
         holes=[well_hole(L.LIGHT_WELLS[1])])
    # ---- corridor C and the survey camp (C3): shortcut door south, tablet door east (SR's west wall)
    corridor(ch['ENV_CisternCamp'], c_['x'][0], c_['x'][1], c_['y'][0], c_['y'][1], cf, fl + 2.0, 5070, 'x')
    c3 = CH['C3']
    dxs = sc['door'][0]
    room(ch['ENV_CisternCamp'], *c3['x'], *c3['y'], fl, top, crown,
         {'W': [(c_['y'][0], c_['y'][1], fl, door_top)], 'S': [(dxs - 0.62, dxs + 0.62, fl, fl + 2.3)]}, 5080, skip=('E',))
    # ---- shortcut stair: from the landing south of the camp, climbing west to the iron lid in the court
    Ss = ch['ENV_CisternStairs']
    lx0, lx1, ly0, ly1 = sc['landing']
    n = sc['n']
    rise = (sc['z_top'] - fl) / n
    srun = (sc['x_front'] - sc['x_top']) / n
    Ss.extend(kit.stairs_x(sc['y'][0], sc['y'][1], sc['x_front'], fl, n, rise, srun, -1, 5100))
    Z.stair_ramp('Stone', sc['y'][0], sc['y'][1], sc['x_front'], fl, n, rise, srun, -1, 'x', extra=0.25)
    stair_tunnel(Ss, sc['y'], sc['x_front'], fl, n, rise, srun, -1, 'x', ceil_max=L.COURT - 0.45, open_from=sc['opening'][1],
                 surface=L.COURT, seed=5101, end_wall=None)
    Ss.extend(kit.paving(lx0, lx1, ly0, ly1, fl, 5090, slab=(0.5, 0.8)))
    Z.col('Stone', ((lx0 + lx1) / 2, (ly0 + ly1) / 2, fl - 0.2), (lx1 - lx0, ly1 - ly0, 0.4))
    kw = dict(course=(0.3, 0.45), length=(0.6, 1.1), bev=0.035)
    Z.wall(Ss, (lx1 + 0.25, sc['y'][0] - 0.5), (lx1 + 0.25, ly1), fl - 0.3, fl + 2.7, 0.5, 5091, **kw)            # east
    Z.wall(Ss, (lx0, sc['y'][0] - 0.25), (lx1 + 0.5, sc['y'][0] - 0.25), fl - 0.3, fl + 2.7, 0.5, 5092, **kw)      # south
    Z.wall(Ss, (lx0 - 0.25, sc['y'][1]), (lx0 - 0.25, ly1), fl - 0.3, fl + 2.7, 0.5, 5093, **kw)                  # west, north of the lane
    slab_ceiling(Ss, lx0 - 0.5, lx1 + 0.5, sc['y'][0] - 0.5, ly1, fl + 2.6, 0.3, 5094)
    Z.col('Stone', ((lx0 + lx1) / 2, (sc['y'][0] + ly1) / 2 - 0.25, fl + 2.9), (lx1 - lx0 + 1.0, ly1 - sc['y'][0] + 0.5, 0.6))
    # ---- stele room (shares its west wall with the camp: the tablet door), corridor E to the collapsed chamber, the altar stair north
    sr = CH['SR']
    room(ch['ENV_SteleRoom'], *sr['x'], *sr['y'], fl, top, crown,
         {'W': [(td['y'][0], td['y'][1], fl, fl + td['h'])], 'N': [(d_['x'][0], d_['x'][1], fl, door_top)], 'E': [(e_['y'][0], e_['y'][1], fl, fl + 2.0)]},
         5110)
    altar_stair(ch['ENV_AltarStair'], fl)
    # ---- the crack and the collapsed chamber (rubble, broken paving, roots through the vault)
    E2 = ch['ENV_DigChamber']
    E2.extend(kit.paving(e_['x'][0], e_['x'][1], e_['y'][0], e_['y'][1], fl, 5141, slab=(0.5, 0.8)))
    Z.col('Stone', ((e_['x'][0] + e_['x'][1]) / 2, (e_['y'][0] + e_['y'][1]) / 2, fl - 0.2), (e_['x'][1] - e_['x'][0] + 0.2, e_['y'][1] - e_['y'][0], 0.4))
    dc = CH['DC']
    # 0.4 m walls: its west wall now meets the stele room's east wall instead of overlapping it by 0.2 m (the two door reveals
    # and lintels lay in one plane)
    room(E2, *dc['x'], *dc['y'], fl, top, crown, {'W': [(e_['y'][0], e_['y'][1], fl, fl + 2.0)]}, 5150, paving=False, ruin=0.25, thick=0.4)
    E2.extend(kit.paving(dc['x'][0], dc['x'][1], dc['y'][0], dc['y'][1], fl, 5151, slab=(0.5, 0.9), missing=0.35))
    rng = random.Random(5152)
    for k in range(30):
        x = rng.uniform(dc['x'][0] + 0.4, dc['x'][1] - 0.4)
        y = rng.uniform(dc['y'][0] + 0.4, dc['y'][1] - 0.4)
        if math.hypot(x - L.DIG['c'][0], y - L.DIG['c'][1]) < 1.4 or (x < dc['x'][0] + 1.8 and abs(y - 16.0) < 1.2) or x > dc['x'][1] - 0.9:
            continue
        s = rng.uniform(0.25, 0.7)
        blk = kit.stone_block((s, s * rng.uniform(0.6, 1.1), s * rng.uniform(0.4, 0.8)), rng, bev=0.04, seg=1, chip=0.9)
        blk.rot(G.rz(rng.uniform(0, TAU)) @ G.rx(rng.uniform(-0.3, 0.3)))
        E2.append(blk.move(x, y, fl + s * 0.25))
        if s > 0.45:
            Z.col('Rock', (x, y, fl + s * 0.3), (s * 0.8, s * 0.8, s * 0.6))
    for k in range(7):
        rx = rng.uniform(dc['x'][0] + 0.5, dc['x'][1] - 0.5)
        ry = rng.uniform(dc['y'][0] + 0.5, dc['y'][1] - 0.5)
        pts = [(rx, ry, crown + 0.1)]
        for j in range(6):
            pts.append((pts[-1][0] + rng.uniform(-0.3, 0.3), pts[-1][1] + rng.uniform(-0.3, 0.3), pts[-1][2] - rng.uniform(0.3, 0.6)))
        E2.append(G.tube(pts, np.linspace(0.05, 0.015, len(pts)), sides=5, mat='M_Bark', cap='round'))
    # ---- lights, triggers, flood blockers, water
    sv = L.SURVEY_CAMP
    # (bản 8) the cistern torches are real torches in iron wall brackets (their light used to come out of bare wall)
    TORCHES.extend([('L_CisternTorch0', (c0['x'][0], 1.0), (1, 0), fl + 1.8), ('L_CisternTorch1', (c0['x'][1], 6.4), (-1, 0), fl + 1.8),
                    ('L_SteleRoomTorch', (sr['x'][1], 13.2), (-1, 0), fl + 1.9)])
    LIGHTS.extend([('L_CampLanternA', (sv['lanterns'][0][0], sv['lanterns'][0][1], fl + 0.75), 'lantern'),
                   ('L_CampLanternB', (sv['lanterns'][1][0], sv['lanterns'][1][1], fl + 0.75), 'lantern'),
                   # bản 9: sky light down the two light wells over the flood chambers (Atmosphere sets it by hour and weather)
                   ] + [(f'L_CisternGrate{w["name"]}', (w['c'][0], w['c'][1], crown - 0.25), 'grate') for w in L.LIGHT_WELLS])
    for k, w in enumerate(L.LIGHT_WELLS):
        light_well(ch['ENV_CisternWest'], w, crown, fl, 5090 + 17 * k)
    # entering the camp (from corridor C or through the shortcut door) and entering the stele room (through the tablet door)
    TRIGS.append(('TRIG_Camp', (c3['x'][0] + 0.9, (c_['y'][0] + c_['y'][1]) / 2, fl + 1.0), (1.2, c_['y'][1] - c_['y'][0] + 0.4, 2.2), 0.0))
    TRIGS.append(('TRIG_CampSouth', (dxs, c3['y'][0] + 0.7, fl + 1.0), (1.6, 1.0, 2.2), 0.0))
    TRIGS.append(('TRIG_SteleRoom', (sr['x'][0] + 0.9, (td['y'][0] + td['y'][1]) / 2, fl + 1.0), (1.2, td['y'][1] - td['y'][0] + 0.4, 2.2), 0.0))
    for nm, cr in (('A', a_), ('B', b_), ('C', c_)):
        cx_, cy_ = (cr['x'][0] + cr['x'][1]) / 2, (cr['y'][0] + cr['y'][1]) / 2
        COLX.append((f'COLX_Corridor{nm}', (cx_, cy_, cf + 1.1), (cr['x'][1] - cr['x'][0] - 0.1, cr['y'][1] - cr['y'][0] - 0.05, 2.2)))
        rect_water(f'W_Cistern{nm}', cr['x'][0] - 0.6, cr['x'][1] + 0.6, cr['y'][0], cr['y'][1], C['low'], n=6)
    for nm in ('C0', 'C1', 'C2'):
        r_ = CH[nm]
        rect_water(f'W_CisternPool{nm}', r_['x'][0], r_['x'][1], r_['y'][0], r_['y'][1], fl + 0.015, n=8, depth=0.15)
    ANCHORS.extend([('P_CorridorA_W', (a_['x'][0] - 0.8, 3.8, fl)), ('P_CorridorA_E', (a_['x'][1] + 0.8, 3.8, fl)),
                    ('P_CorridorB_S', (-10.8, b_['y'][0] - 0.8, fl)), ('P_CorridorB_N', (-10.8, b_['y'][1] + 0.8, fl)),
                    ('P_CorridorC_W', (c_['x'][0] - 0.8, 18.8, fl)), ('P_CorridorC_E', (c_['x'][1] + 0.8, 18.8, fl)),
                    ('S_Surge', (-8.0, 8.0, fl + 1.0)), ('S_CisternDrip', (0.0, 4.0, fl + 2.0)), ('S_Camp2', (-2.4, 16.0, fl + 1.0))])
    return ch


def stair_tunnel(E, across, front, z0, n, rise, run, direction, along, ceil_max, open_from, surface, seed, end_wall=None, gap=2.35):
    """Walls and ceiling of a straight stair under a floor: sloped ceiling `gap` above the treads, flat at ceil_max, open over
    the last part where the stair comes up through the floor (beyond `open_from`, measured along the climb axis)."""
    a0, a1 = across
    top = front + direction * n * run

    def at(d):
        return front + direction * d

    def zstep(pos):
        d = (pos - front) * direction
        return z0 + max(0.0, min(n, d / run)) * rise
    # distance (from the front) where the sloped ceiling reaches ceil_max, and where the opening starts
    d_flat = max(0.0, (ceil_max - gap - z0) / rise * run)
    d_open = (open_from - front) * direction
    kw = dict(course=(0.3, 0.45), length=(0.6, 1.1), bev=0.035)
    # side walls: three pieces (sloped part approximated by steps of 1.2 m), the open part only up to the floor
    d = -0.3
    while d < d_open - 0.01:
        e = min(d_open, d + 1.2)
        zt = min(ceil_max + 0.2, zstep(at(e)) + gap + 0.25)
        for s_ in (a0 - 0.25, a1 + 0.25):
            p0 = (s_, at(d)) if along == 'y' else (at(d), s_)
            p1 = (s_, at(e)) if along == 'y' else (at(e), s_)
            Z.wall(E, p0, p1, zstep(at(d)) - 0.4, zt, 0.5, seed + int(d * 10) + int(s_ * 3), **kw)
        d = e
    for s_ in (a0 - 0.25, a1 + 0.25):
        p0 = (s_, at(d_open)) if along == 'y' else (at(d_open), s_)
        p1 = (s_, top + direction * 0.3) if along == 'y' else (top + direction * 0.3, s_)
        Z.wall(E, p0, p1, zstep(at(d_open)) - 0.4, surface - 0.06, 0.5, seed + 77 + int(s_ * 3), **kw)
    # ceiling: sloped plane then flat
    def quad(pa, pb, za, zb):
        if along == 'y':
            co = np.array([(a0 - 0.05, pa, za), (a1 + 0.05, pa, za), (a1 + 0.05, pb, zb), (a0 - 0.05, pb, zb)])
        else:
            co = np.array([(pa, a1 + 0.05, za), (pa, a0 - 0.05, za), (pb, a0 - 0.05, zb), (pb, a1 + 0.05, zb)])
        f = [(0, 1, 2, 3)]
        nrm = np.cross(co[1] - co[0], co[3] - co[0])
        if nrm[2] > 0:
            f = [(3, 2, 1, 0)]
        E.append(G.Part(co, f, [(0, 0), (1, 0), (1, 1), (0, 1)], 'M_Sandstone', nmode='flat', wear=0.2))
    za = z0 + gap
    if d_flat > 0.3:
        quad(at(-0.3), at(min(d_flat, d_open)), za - 0.3 / run * rise, zstep(at(min(d_flat, d_open))) + gap)
        zA = za - 0.3 / run * rise + 0.4
        zB = zstep(at(min(d_flat, d_open))) + gap + 0.4
        Z.ramp('Stone', ((a0 + a1) / 2, at(-0.3), zA) if along == 'y' else (at(-0.3), (a0 + a1) / 2, zA),
               ((a0 + a1) / 2, at(min(d_flat, d_open)), zB) if along == 'y' else (at(min(d_flat, d_open)), (a0 + a1) / 2, zB), a1 - a0 + 0.6, 0.4)
    if d_open > d_flat:
        quad(at(d_flat), at(d_open), ceil_max, ceil_max)
        ca = at((d_flat + d_open) / 2)
        ln = d_open - d_flat
        Z.col('Stone', ((a0 + a1) / 2, ca, ceil_max + 0.2) if along == 'y' else (ca, (a0 + a1) / 2, ceil_max + 0.2),
              (a1 - a0 + 0.6, ln, 0.4) if along == 'y' else (ln, a1 - a0 + 0.6, 0.4))
    # (bản 8) the lintel where the ceiling ends under the opening: the face of the floor slab from the ceiling up to the
    # paving. Without it the ceiling's edge was open, and from the stair you looked up past it into the empty space under
    # the paving and out to the sky beyond.
    if d_open > 0.0:
        la, lb = at(d_open - 0.45), at(d_open)
        lo_, hi_ = min(la, lb), max(la, lb)
        zc0 = ceil_max - 0.02 if d_open >= d_flat else zstep(at(d_open)) + gap - 0.02
        hh = surface - 0.03 - zc0
        if hh > 0.04:
            blk = kit.stone_block((a1 - a0 + 0.5, hi_ - lo_, hh) if along == 'y' else (hi_ - lo_, a1 - a0 + 0.5, hh),
                                  random.Random(seed + 991), bev=0.025, seg=2, chip=0.2)
            ccx, ccy = ((a0 + a1) / 2, (lo_ + hi_) / 2) if along == 'y' else ((lo_ + hi_) / 2, (a0 + a1) / 2)
            E.append(blk.move(ccx, ccy, zc0 + hh / 2))
    if end_wall is not None:
        pass


def altar_stair(E, fl):
    """Dog-leg stair under the sanctuary's east aisle: flight A north from the stele room, landing, flight B south up to the altar."""
    S = L.ALTAR_STAIR
    ax0, ax1 = S['a_x']
    bx0, bx1 = S['b_x']
    run = S['run']
    zl = S['landing_z']
    lx0, lx1, ly0, ly1 = S['landing']
    ceil = S['ceiling']
    ra = (zl - fl) / S['a_n']
    E.extend(kit.stairs(ax0, ax1, S['a_front'], fl, S['a_n'], ra, run, 1, 5160))
    Z.stair_ramp('Stone', ax0, ax1, S['a_front'], fl, S['a_n'], ra, run, 1, 'y', extra=0.2)
    E.extend(kit.stairs(bx0, bx1, S['b_front'], zl, S['b_n'], S['b_rise'], run, -1, 5161))
    Z.stair_ramp('Stone', bx0, bx1, S['b_front'], zl, S['b_n'], S['b_rise'], run, -1, 'y', extra=0.3)
    # landing block + paving
    E.append(G.box((lx1 - lx0, ly1 - ly0, zl - 0.12 - fl + 0.3), bev=0.0, mat='M_Sandstone').move((lx0 + lx1) / 2, (ly0 + ly1) / 2, (zl - 0.12 + fl - 0.3) / 2))
    E.extend(kit.paving(lx0, lx1, ly0, ly1, zl, 5162, slab=(0.5, 0.8)))
    Z.col('Stone', ((lx0 + lx1) / 2, (ly0 + ly1) / 2, zl - 0.2), (lx1 - lx0, ly1 - ly0, 0.4))
    # corridor D floor between the stele room and flight A
    d_ = L.CORRIDORS['D']
    E.extend(kit.paving(d_['x'][0], d_['x'][1], d_['y'][0], d_['y'][1], fl, 5163, slab=(0.5, 0.8)))
    Z.col('Stone', ((d_['x'][0] + d_['x'][1]) / 2, (d_['y'][0] + d_['y'][1]) / 2, fl - 0.2), (d_['x'][1] - d_['x'][0], d_['y'][1] - d_['y'][0], 0.4))
    kw = dict(course=(0.38, 0.55), length=(0.7, 1.2), bev=0.04)
    ys = 20.6                                                            # north face of the stele room's north wall
    Z.wall(E, (ax0 - 0.25, ys), (ax0 - 0.25, ly1 + 0.35), fl - 0.3, ceil, 0.5, 5164, **kw)                 # west
    Z.wall(E, (bx1 + 0.25, ys), (bx1 + 0.25, ly1 + 0.35), fl - 0.3, ceil, 0.5, 5165, **kw)                 # east
    Z.wall(E, (ax0 - 0.5, ly1 + 0.175), (bx1 + 0.5, ly1 + 0.175), zl - 0.3, ceil, 0.35, 5166, **kw)        # north (behind the landing)
    dv0, dv1 = S['divider']
    Z.wall(E, ((dv0 + dv1) / 2, ys), ((dv0 + dv1) / 2, S['b_front']), fl - 0.3, ceil, dv1 - dv0, 5167, **kw)
    # south wall of the stairwell (above corridor D, and beside it under flight B's void)
    Z.wall_opening(E, (ax0 - 0.5, ys + 0.25), (bx1 + 0.5, ys + 0.25), fl - 0.3, ceil, 0.5, 5168,
                   (0.5 + (d_['x'][0] - ax0), 0.5 + (d_['x'][1] - ax0), fl, fl + 2.4), **kw)
    # ceiling: thin stone slabs under the podium paving, open over flight B's top; collider leaves the opening
    op = L.ALTAR['opening']
    slab_ceiling(E, ax0 - 0.5, bx1 + 0.5, ys, ly1 + 0.35, ceil, L.PODIUM - 0.12 - ceil, 5169, holes=[op])
    fx0, fx1, fy0, fy1 = L.ALTAR_STAIR_FOOT
    Z.col_holes('Stone', fx0, fx1, fy0, fy1, L.PODIUM, L.PODIUM - ceil, [op])
    # the counterweight chain: two iron chains from the altar's east edge down into a slot in the east wall
    for dy in (-1.2, 1.2):
        y = L.ALTAR['c'][1] + dy
        pts = [(bx1 - 0.02, y, L.PODIUM - 0.05), (bx1 - 0.02, y, ceil - 0.6), (bx1 + 0.1, y, ceil - 1.4)]
        E.append(G.tube(pts, 0.025, sides=5, mat='M_Iron', cap='flat'))
    TORCHES.append(('L_AltarStair', ((lx0 + lx1) / 2, ly1), (0, -1), zl + 1.6))


# ============================================================================ BEHIND THE FALL and THE OBSERVATORY
def fall_and_obs():
    ch = {'ENV_Alcove': [], 'ENV_ObsShaft': [], 'ENV_Observatory': [], 'ENV_ObsDome': []}
    rng = random.Random(5200)
    al = L.ALCOVE
    T = al['floor']
    cx, cy = al['c']
    R_ = al['r']
    E = ch['ENV_Alcove']
    # rock-cut facade closing the gap between the two terrace cliff segments, doorway behind the fall, spout for the fall on top
    fx0, fx1 = 28.05, 32.35            # wide enough to close the gap between the two shortened cliff segments
    fy = 24.95
    ftop = 10.5
    for (xa, xb) in ((fx0, cx - 0.75), (cx + 0.75, fx1)):
        blk = kit.stone_block((xb - xa, 1.2, ftop - T), rng, bev=0.08, seg=2, chip=0.6, mat='M_Rock')
        E.append(blk.move((xa + xb) / 2, fy, (T + ftop) / 2))
        Z.col('Rock', ((xa + xb) / 2, fy, (T + ftop) / 2), (xb - xa, 1.2, ftop - T))
    E.append(kit.stone_block((1.5, 1.2, ftop - T - 2.6), rng, bev=0.08, seg=2, chip=0.5, mat='M_Rock').move(cx, fy, (T + 2.6 + ftop) / 2))
    Z.col('Rock', (cx, fy, (T + 2.6 + ftop) / 2), (1.5, 1.2, ftop - T - 2.6))
    # carved lintel over the doorway (only seen when the fall is stopped)
    E.append(kit.stone_block((1.8, 0.3, 0.32), rng, bev=0.03, seg=2, chip=0.2).move(cx, fy - 0.62, T + 2.72))
    # the fall pours from a worn stone spout on the facade top
    wf = L.WATERFALL
    spout = G.box((0.9, 1.1, 0.22), bev=0.04, seg=2, mat='M_Sandstone', rng=rng)
    spout.co[:, 2] += np.where(spout.co[:, 1] < 0, -0.06, 0.0)
    E.append(spout.move(wf['x'], wf['lip_y'] + 0.3, wf['top'] - 0.1))
    # alcove: round rock wall (door gaps south and north), paving, domed ceiling
    ring_wall(E, (cx, cy), R_ + 0.3, T - 0.2, T + 3.0, 0.6, 5210, gaps=[(-90.0, 0.78, T + 3.0), (90.0, 0.72, T + 2.3)], nseg=14, mat='M_Rock')
    E.extend(kit.paving(cx - R_, cx + R_, cy - R_, cy + R_ + 0.3, T, 5220, slab=(0.5, 0.8)))
    Z.col('Stone', (cx, cy, T - 0.2), (2 * R_ + 0.4, 2 * R_ + 2.2, 0.4))
    dome = G.lathe([(0.0, 1.35), (R_ * 0.7, 1.15), (R_ + 0.2, 0.6), (R_ + 0.32, 0.0)], 18, 'M_Rock', nmode='smooth')
    E.append(dome.move(cx, cy, T + 3.0))
    Z.col('Rock', (cx, cy, T + 3.6), (2 * R_ + 1.0, 2 * R_ + 1.0, 1.0))
    # the spray blocks the strip behind the reservoir while the fall runs
    fc = L.FALL_CURTAIN
    COLX.append(('COLX_FallCurtain', fc['c'], fc['size']))
    # ---- spiral shaft up to the observatory (enters from the alcove's north door, tops out facing north-east)
    sp = L.OBS_SPIRAL
    scx, scy = sp['c']
    O = L.OBS
    zf = O['floor']
    S_ = ch['ENV_ObsShaft']
    r_in = 0.24
    n, da, rise, top_ang = spiral_steps(S_, scx, scy, r_in, sp['r'], sp['z0'], zf, sp['start'], sp['turns'], 5230, step_h=0.18)
    S_.append(kit.cylinder((scx, scy, sp['z0'] - 0.1), (scx, scy, zf + 2.75), r_in, 14, 'M_Sandstone'))
    Z.col('Stone', (scx, scy, (sp['z0'] + zf + 2.7) / 2), (r_in * 1.6, r_in * 1.6, zf + 2.7 - sp['z0']))
    ring_wall(S_, (scx, scy), sp['r'] + 0.3, sp['z0'] - 0.3, zf - 0.02, 0.5, 5235, gaps=[(-90.0, 0.68, T + 2.3)], nseg=14)
    S_.extend(kit.paving(scx - sp['r'], scx + sp['r'], al['door_y'] - 0.05, scy + sp['r'], sp['z0'], 5236, slab=(0.5, 0.8)))
    Z.col('Stone', (scx, scy, sp['z0'] - 0.2), (2 * sp['r'] + 0.6, 2 * sp['r'] + 0.6, 0.4))
    LIGHTS.append(('L_ObsShaft', (scx + 1.2, scy, sp['z0'] + 4.0), 'torch'))
    # top: the open part of the last turn (everything within one head-height below the floor) has a parapet; the rest is a floor
    per_turn = (zf - sp['z0']) / sp['turns']
    # open: every part of the stair whose head room is under the floor slab, plus the capsule's width (0.3 m ~ 20 deg at mid tread)
    open_deg = min(300.0, (1.75 + 0.45) / per_turn * 360.0 + 25.0)
    a_floor0 = top_ang % 360.0
    P = ch['ENV_Observatory']
    fan_floor(P, scx, scy, sp['r'] + 0.06, zf, a_floor0, a_floor0 + 360.0 - open_deg, 5237, n=16)
    arc_rail(P, scx, scy, sp['r'] + 0.2, zf, a_floor0 - open_deg, a_floor0 - 4.0, 5238, h=0.95)
    ra = math.radians(a_floor0 - open_deg)
    pa = (scx + math.cos(ra) * (r_in + 0.1), scy + math.sin(ra) * (r_in + 0.1))
    pb = (scx + math.cos(ra) * (sp['r'] + 0.2), scy + math.sin(ra) * (sp['r'] + 0.2))
    P.extend(kit.coursed_wall(pa, pb, zf - 0.05, zf + 0.83, 0.24, 5239, course=(0.25, 0.35), length=(0.4, 0.7), bev=0.025))
    Z.coping(P, pa, pb, zf + 0.83, 0.24, 5240, h=0.12, over=0.03)
    Z.col_seg('Stone', pa, pb, zf - 0.2, zf + 1.4, 0.24)
    # ---- the platform: paving with a hole for the shaft, retaining walls, low parapet on the cliff side
    ox0, ox1 = O['x']
    oy0, oy1 = O['y']
    hole = (scx - sp['r'] - 0.02, scx + sp['r'] + 0.02, scy - sp['r'] - 0.02, scy + sp['r'] + 0.02)
    in_hole = lambda px, py, a, b: px + a > hole[0] and px - a < hole[1] and py + b > hole[2] and py - b < hole[3]
    P.extend(kit.paving(ox0, ox1, oy0, oy1, zf, 5241, slab=(0.8, 1.3), missing=0.04, skip=in_hole))
    Z.col_holes('Stone', ox0, ox1, oy0, oy1, zf, 0.6, [hole])
    # ring wall top fills the hole's corners outside the stair
    for (a, b, h) in (((ox0, oy0), (ox1, oy0), 0.8), ((ox1, oy0), (ox1, oy1), 1.0), ((ox1, oy1), (ox0, oy1), 1.0), ((ox0, oy1), (ox0, oy0), 1.0)):
        Z.wall(P, a, b, zf - 2.2, zf + h, 0.5, 5250 + int(a[0] * 3 + a[1]), course=(0.35, 0.5), length=(0.7, 1.2), bev=0.04)
        Z.coping(P, a, b, zf + h, 0.5, 5260 + int(a[1]))
        Z.col_seg('Stone', a, b, zf, zf + 1.45, 0.5)
    # kiosk over the stairhead: four posts on the ring wall, a small hipped roof; the central column carries the roof
    for k in range(4):
        a = math.radians(45 + 90 * k)
        px, py = scx + math.cos(a) * (sp['r'] + 0.3), scy + math.sin(a) * (sp['r'] + 0.3)
        P.extend(kit.square_pillar(px, py, zf, zf + 2.55, 0.26, 0.26, 5270 + k, plinth=False, capital=True, course=(0.5, 0.7)))
        Z.col('Stone', (px, py, zf + 1.3), (0.3, 0.3, 2.6))
    rr = sp['r'] + 0.75
    P.extend(kit.gable_roof(scx - rr, scx + rr, scy - rr, scy + rr, zf + 2.7, zf + 3.5, 0.25, 'x', 5280, mat='M_RoofSlate'))
    # dome house (round wall, west door, dome with a sky slit), a lectern for the star rule
    dm = L.OBS_DOME
    D_ = ch['ENV_ObsDome']
    dcx, dcy = dm['c']
    rr = dm['r']
    ring_wall(D_, (dcx, dcy), rr, zf - 0.1, zf + 2.6, 0.4, 5300, gaps=[(180.0, 0.6, zf + 2.15)], nseg=18)
    D_.append(G.lathe([(0, 0), (rr + 0.25, 0), (rr + 0.1, 0.5), (rr * 0.7, 1.4), (rr * 0.25, 1.85), (0, 1.9)], 20, 'M_RoofSlate', nmode='smooth').move(dcx, dcy, zf + 2.6))
    D_.append(kit.torus((dcx, dcy, zf + 2.62), (0, 0, 1), rr + 0.2, 0.08, seg=32, sides=6))
    Z.col('Stone', (dcx, dcy, zf + 3.3), (2 * rr + 0.6, 2 * rr + 0.6, 1.2))
    sr_ = L.STAR_RULE
    D_.append(kit.stone_block((0.5, 0.4, sr_[2] - zf - 0.04), rng, bev=0.03, seg=2).move(sr_[0], sr_[1], (zf + sr_[2] - 0.04) / 2))
    Z.col('Stone', (sr_[0], sr_[1], (zf + sr_[2]) / 2), (0.5, 0.4, sr_[2] - zf))
    LIGHTS.extend([('L_ObsBrazier0', (ox0 + 0.8, oy1 - 0.8, zf + 0.9), 'brazier'), ('L_ObsBrazier1', (ox1 - 0.8, oy0 + 0.8, zf + 0.9), 'brazier'),
                   ('L_ObsDome', (dcx, dcy, zf + 2.2), 'lantern')])
    ANCHORS.extend([('P_ObsLook', (27.0, 28.0, zf + 1.6)), ('P_AlcoveEntry', (cx, al['entry_y'] - 1.0, T)), ('S_ObsWind', (30.0, 31.0, zf + 2.0))])
    return ch


# ============================================================================ GARDEN (vantage planter, brackets)
def garden():
    ch = {'ENV_GardenPlanter': []}
    E = ch['ENV_GardenPlanter']
    rng = random.Random(5400)
    pb = L.PLANTER_BIG
    cx, cy = pb['c']
    h = pb['half']
    top = pb['top']
    for k, (a, b) in enumerate((((cx - h, cy - h), (cx + h, cy - h)), ((cx + h, cy - h), (cx + h, cy + h)), ((cx + h, cy + h), (cx - h, cy + h)),
                                ((cx - h, cy + h), (cx - h, cy - h)))):
        E.extend(kit.coursed_wall(a, b, L.COURT - 0.1, top - 0.1, 0.4, 5401 + k, course=(0.25, 0.35), length=(0.5, 0.9), bev=0.03))
        Z.coping(E, a, b, top - 0.1, 0.4, 5410 + k, h=0.1)
    Z.col('Stone', (cx, cy, (L.COURT + top) / 2), (2 * h + 0.4, 2 * h + 0.4, top - L.COURT))
    # two steps on the east side up to the planter rim
    E.extend(kit.stairs_x(cy - 0.7, cy + 0.7, cx + h + 0.2 + 0.72, L.COURT, 2, (top - L.COURT) / 2, 0.36, -1, 5420))
    Z.stair_ramp('Stone', cy - 0.7, cy + 0.7, cx + h + 0.2 + 0.72, L.COURT, 2, (top - L.COURT) / 2, 0.36, -1, 'x', extra=0.3)
    E.append(G.box((2 * h - 0.3, 2 * h - 0.3, 0.06), bev=0.0, mat='M_Ground').move(cx, cy, top - 0.08))
    return ch


# ============================================================================ SHRINE ROOMS
def shrine_rooms():
    ch = {'ENV_Shrine0Room': [], 'ENV_Shrine3Room': [], 'ENV_WaterLock': []}
    for n, key in ((0, 'ENV_Shrine0Room'), (3, 'ENV_Shrine3Room')):
        r = L.SHRINE_ROOMS[n]
        x0, x1 = r['x']
        y0, y1 = r['y']
        fl = r['floor']
        side, pos = r['door']
        E = ch[key]
        wt = 0.4
        top = fl + 3.0
        kw = dict(course=(0.4, 0.55), length=(0.7, 1.3))
        Z.wall(E, (x0, y0 - wt / 2), (x1, y0 - wt / 2), fl - 0.4, top, wt, 5500 + n, **kw)
        Z.wall(E, (x0, y1 + wt / 2), (x1, y1 + wt / 2), fl - 0.4, top, wt, 5510 + n, **kw)
        Z.wall_opening(E, (x1 + wt / 2, y0 - wt), (x1 + wt / 2, y1 + wt), fl - 0.4, top, wt, 5520 + n,
                       (pos - 0.65 - (y0 - wt), pos + 0.65 - (y0 - wt), fl, fl + 2.3), **kw)
        E.extend(kit.paving(x0, x1, y0, y1, fl, 5530 + n, slab=(0.6, 1.0)))
        E.append(G.box((x1 - x0 + 0.8, y1 - y0 + 0.8, 0.3), bev=0.03, mat='M_Sandstone').move((x0 + x1) / 2, (y0 + y1) / 2, top + 0.15))
        Z.col('Stone', ((x0 + x1) / 2, (y0 + y1) / 2, top + 0.15), (x1 - x0 + 0.8, y1 - y0 + 0.8, 0.3))
        E.append(kit.sweep([(x0 - 0.4, y0 - 0.4, top + 0.3), (x1 + 0.4, y0 - 0.4, top + 0.3), (x1 + 0.4, y1 + 0.4, top + 0.3), (x0 - 0.4, y1 + 0.4, top + 0.3)][::-1],
                           kit.cornice_profile(0.16, 0.22), closed=True, cap=False))
        LIGHTS.append((f'L_Shrine{n}', (x1 - 0.3, pos + 1.0, fl + 2.0), 'lantern_wall'))
    # water lock basin on the terrace: walls high enough to hold every water level, three stepped chambers and the head pool
    wl = L.WATER_LOCK
    lk = L.LOCK
    cx, cy = wl['c']
    T = wl['floor']
    E = ch['ENV_WaterLock']
    x0, x1 = lk['x']
    y0, y1 = lk['y']
    for k, (a, b) in enumerate((((x0, y0), (x0, y1)), ((x1, y0), (x1, y1)), ((x0, y0), (x1, y0)), ((x1, y1), (x0, y1)))):
        E.extend(kit.coursed_wall(a, b, T, lk['wall_top'] - 0.1, lk['wall_t'], 5540 + k, course=(0.25, 0.35), length=(0.5, 0.9), bev=0.025))
        E.append(kit.stone_block((float(np.hypot(b[0] - a[0], b[1] - a[1])) + lk['wall_t'], lk['wall_t'] + 0.06, 0.1), random.Random(5550 + k), bev=0.02, seg=1)
                 .xf(kit.frame_from_dir((b[0] - a[0], b[1] - a[1], 0)), ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, lk['wall_top'] - 0.05)))
        Z.col_seg('Stone', a, b, T, lk['wall_top'], lk['wall_t'])
    inner = lk['wall_t'] / 2
    edges = [y0 + inner] + list(lk['gates']) + [y1 - inner]
    for k in range(4):                      # chamber 0, 1, 2, head pool: solid stepped floors
        ya, yb = edges[k], edges[k + 1]
        ft = lk['floors'][k]
        E.append(kit.stone_block((x1 - x0 - 2 * inner + 0.02, yb - ya + 0.01, ft - T + 0.1), random.Random(5560 + k), bev=0.02, seg=1, chip=0.1,
                                 mat='M_Paving').move(cx, (ya + yb) / 2, (ft + T - 0.1) / 2))
    # bronze spout through the north wall feeding the head pool
    E.append(kit.cylinder((cx, y1 + 0.25, lk['wall_top'] - 0.12), (cx, y1 - inner - 0.18, lk['wall_top'] - 0.16), 0.06, 10, 'M_Bronze'))
    E.append(kit.torus((cx, y1 - inner - 0.18, lk['wall_top'] - 0.16), (0, -1, 0), 0.065, 0.015, seg=12, sides=5))
    return ch


# ============================================================================ FOREST
def forest_paths():
    """Polylines of the walkable forest network (with half widths) and clearings (centre, radius)."""
    st = L.FOREST_START
    J = L.JUNCTIONS
    paths = [([(L.WEST_WALL_X - 0.5, L.POSTERN['y']), st, J[0]], 1.35), ([J[0], J[1]], 1.3), ([J[1], J[2]], 1.3)]
    for j, ex in enumerate(L.JUNCTION_EXITS):
        for w, end in ex.items():
            if j < 2 and w == L.FOREST_ROUTE[j]:
                continue                           # covered by the J0-J1-J2 polylines above
            paths.append(([J[j], end], 1.3 if w == L.FOREST_ROUTE[j] else 1.2))
    ts = L.TREE_STAIR
    bc = L.BELLS['c']
    paths.append(([(bc[0], 16.0), (bc[0], bc[1] + 1.4)], 1.2))
    clearings = [(J[0], 2.6), (J[1], 2.6), (J[2], 2.6), (ts['c'], ts['r'][1] + 1.0), (bc, 2.8), (L.BURIED, 1.3), (st, 2.0)]
    return paths, clearings


def forest_walkable(x, y):
    import dress as D
    paths, clearings = forest_paths()
    d = np.full(np.shape(x), 1e9)
    for pts, hw in paths:
        d = np.minimum(d, D.dist_to_polyline(x, y, pts) - hw)
    for (c, r) in clearings:
        d = np.minimum(d, np.hypot(x - c[0], y - c[1]) - r)
    return d          # <= 0 inside the walkable network


def deck(chunk, cx, cy, r_in, r_out, z, seed, cut=None, openings=(), kind='Wood', ic=None, trunk_r=None):
    """Round plank deck around a trunk. cut=(a0, a1, r0): no deck over r >= r0 for angles a0..a1 (degrees, where a stair comes up);
    a railing runs round the outer edge (except at `openings`, list of (angle, half_deg)) and along the cut."""
    k = 24
    brk = {360.0 * j / k for j in range(k + 1)}
    if cut is not None:
        brk |= {cut[0] % 360.0, cut[1] % 360.0}
    for ang, half in openings:
        brk |= {(ang - half) % 360.0, (ang + half) % 360.0}
    brk = sorted(brk)
    for j in range(len(brk) - 1):
        a, b = brk[j], brk[j + 1]
        if b - a < 0.2:
            continue
        mid = (a + b) / 2
        in_cut = cut is not None and ((mid - cut[0]) % 360.0) < ((cut[1] - cut[0]) % 360.0)
        r1 = cut[2] if in_cut else r_out
        if r1 - r_in > 0.05:
            ra, rb = math.radians(a), math.radians(b)
            icx, icy = ic if ic is not None else (cx, cy)
            pts = [(icx + math.cos(ra) * r_in, icy + math.sin(ra) * r_in), (cx + math.cos(ra) * r1, cy + math.sin(ra) * r1),
                   (cx + math.cos(rb) * r1, cy + math.sin(rb) * r1), (icx + math.cos(rb) * r_in, icy + math.sin(rb) * r_in)]
            co = np.array([(x, y, z) for x, y in pts] + [(x, y, z - 0.12) for x, y in pts])
            faces = [(0, 3, 2, 1), (4, 5, 6, 7), (1, 2, 6, 5), (0, 1, 5, 4), (2, 3, 7, 6), (3, 0, 4, 7)]
            if np.cross(co[3] - co[0], co[1] - co[0])[2] < 0:
                faces = [tuple(reversed(f)) for f in faces]
            uv = [(c[0] * 0.8 + c[1] * 0.3, c[1] * 0.8) for f in faces for c in co[list(f)]]
            chunk.append(G.Part(co, faces, uv, 'M_Wood', nmode='weighted', sharp=40, wear=0.6))
            rm = (r_in + r1) / 2
            am = math.radians(mid)
            Z.col(kind, (cx + math.cos(am) * rm, cy + math.sin(am) * rm, z - 0.15), (r1 - r_in + 0.1, 2 * r1 * math.sin(math.radians(b - a) / 2) + 0.06, 0.3), mid)
        open_ = in_cut or any(abs((mid - ang + 180.0) % 360.0 - 180.0) < half for ang, half in openings)
        if not open_:
            arc_rail(chunk, cx, cy, r_out - 0.06, z, a, b, seed + j, h=1.0, kind=kind, mat='wood', step=30.0)
    if trunk_r is not None:
        # (bản 8) the trunk is solid at deck height (an octagon of two crossed boxes just inside the bark) and the floor
        # under it is closed: walking into the tree used to step inside the trunk (no collider up there) and drop through
        # the deck's inner hole
        icx, icy = ic if ic is not None else (cx, cy)
        side = 2.0 * trunk_r * 0.92
        for yaw in (0.0, 45.0):
            Z.col(kind, (icx, icy, z + 1.5), (side, side, 3.0), yaw)
        Z.col(kind, (icx, icy, z - 0.15), (2.0 * r_in + 0.3, 2.0 * r_in + 0.3, 0.3))
    if cut is not None:
        arc_rail(chunk, cx, cy, cut[2] - 0.05, z, cut[0], cut[1], seed + 90, h=1.0, kind=kind, mat='wood', step=12.0)
        ra = math.radians(cut[0])
        pa = (cx + math.cos(ra) * cut[2], cy + math.sin(ra) * cut[2])
        pb = (cx + math.cos(ra) * r_out, cy + math.sin(ra) * r_out)
        chunk.append(G.tube([(pa[0], pa[1], z + 0.95), (pb[0], pb[1], z + 0.95)], 0.03, sides=5, mat='M_Rope', cap='flat'))
        Z.col_seg(kind, pa, pb, z + 0.05, z + 1.4, 0.15)          # above the deck only: the stair passes under it


def forest():
    """Static forest structures + boundary colliders + triggers (vegetation is placed by dress)."""
    import dress as D
    import water as W
    ch = {'ENV_ForestStair': [], 'ENV_ForestDecks': [], 'ENV_ForestBridge': [], 'ENV_Stream': []}
    rng = random.Random(5600)
    # ---- the stair tree: a wooden spiral on brackets around a giant, deck in the crown
    ts = L.TREE_STAIR
    cx, cy = ts['c']
    gz = ground(cx, cy)
    EXTRA_TREES.append((ts['proto'], (cx, cy, gz - 0.15), ts['yaw'], ts['scale'], True))
    r_in, r_out = ts['r']
    fa = math.radians(ts['start'])
    z0 = ground(cx + math.cos(fa) * (r_in + r_out) / 2, cy + math.sin(fa) * (r_in + r_out) / 2)
    deck_z = gz + ts['top']
    E = ch['ENV_ForestStair']
    n, da, rise, top_ang = spiral_steps(E, cx, cy, r_in, r_out, z0, deck_z, ts['start'], ts['turns'], 5610, mat='M_Wood', step_h=0.2, kind='Wood', solid=False)
    for i in range(0, n, 3):                       # brackets from the trunk to every third tread, and the stair's own rails
        a = math.radians(ts['start'] + (i + 0.5) * da)
        z = z0 + rise * (i + 1) - 0.16
        E.append(kit.timber((cx + math.cos(a) * 0.9, cy + math.sin(a) * 0.9, z - 0.9), (cx + math.cos(a) * (r_out - 0.1), cy + math.sin(a) * (r_out - 0.1), z), 0.1, 0.12, 5620 + i))
    # (bản 8) the hand ropes are continuous: one rope per rail, following the spiral tread by tread and sagging a little
    # between the posts it is tied to (they used to be short straight chords that missed each other at every post)
    def rail_pts(rr_, h, every, sag):
        pts = []
        for i in range(0, n + 1):
            a = math.radians(ts['start'] + i * da)
            zz = z0 + rise * (min(n, i) + 1) + h
            k = i % every
            zz -= sag * math.sin(math.pi * k / every)
            pts.append((cx + math.cos(a) * rr_, cy + math.sin(a) * rr_, zz))
        return pts
    E.append(G.tube(rail_pts(r_out - 0.04, 0.95, 2, 0.04), 0.028, sides=6, mat='M_Rope', cap='round'))
    E.append(G.tube(rail_pts(r_out - 0.04, 0.5, 2, 0.03), 0.02, sides=6, mat='M_Rope', cap='round'))
    E.append(G.tube(rail_pts(r_in + 0.04, 0.85, 4, 0.06), 0.022, sides=6, mat='M_Rope', cap='round'))
    for i in range(0, n, 2):
        for rr_, side in ((r_out - 0.04, 1), (r_in + 0.04, -1)):
            a = math.radians(ts['start'] + i * da)
            b = math.radians(ts['start'] + min(n, i + 2) * da)
            za = z0 + rise * (i + 1)
            zb = z0 + rise * min(n, i + 3)
            pa = (cx + math.cos(a) * rr_, cy + math.sin(a) * rr_)
            pb = (cx + math.cos(b) * rr_, cy + math.sin(b) * rr_)
            if side > 0:
                E.append(kit.timber((pa[0], pa[1], za), (pa[0], pa[1], za + 1.0), 0.06, 0.06, 5700 + i))
            elif i % 4 == 0:
                E.append(kit.timber((pa[0], pa[1], za), (pa[0], pa[1], za + 0.9), 0.05, 0.05, 5800 + i))
            Z.col_seg('Wood', (pa[0] + math.cos(a) * 0.08 * side, pa[1] + math.sin(a) * 0.08 * side),
                      (pb[0] + math.cos(b) * 0.08 * side, pb[1] + math.sin(b) * 0.08 * side), min(za, zb) - 0.1, max(za, zb) + 1.5, 0.12)
    # a post where each rope ends at the top
    a_end = math.radians(ts['start'] + n * da)
    for rr_, hh in ((r_out - 0.04, 1.0), (r_in + 0.04, 0.9)):
        pe = (cx + math.cos(a_end) * rr_, cy + math.sin(a_end) * rr_)
        E.append(kit.timber((pe[0], pe[1], z0 + rise * (n + 1)), (pe[0], pe[1], z0 + rise * (n + 1) + hh), 0.06, 0.06, 5790))
    # deck: the last head-height of the stair is left open (cut) so nobody bumps their head coming up
    per_turn = (deck_z - z0) / ts['turns']
    cut_deg = (2.35 + 0.45) / per_turn * 360.0 + 14.0     # (round 5) wider: coming down, the deck's edge stopped the player at 1.45 m headroom
    t_a = top_ang % 360.0
    ts_c = L.TREE_SHRINE
    bdir = math.degrees(math.atan2(ts_c['c'][1] - cy, ts_c['c'][0] - cx))
    # (bản 8) the plank ring closes round the real trunk: the giant's trunk at deck height is ~0.6 m in radius and its axis
    # leans off the root point (measured on PROTO_stg0/stg1 LOD0 bark), so a 0.95 m hole round the root point left a gap
    # the player fell through. Inner edge: just inside the bark, centred on the trunk at that height.
    def trunk_at(proto_c, yaw, sc):
        ya = math.radians(yaw)
        return (math.cos(ya) * proto_c[0] - math.sin(ya) * proto_c[1]) * sc, (math.sin(ya) * proto_c[0] + math.cos(ya) * proto_c[1]) * sc
    o0 = trunk_at((-0.22, -0.07), ts['yaw'], ts['scale'])
    deck(ch['ENV_ForestDecks'], cx, cy, 0.5, ts['deck_r'], deck_z, 5630, cut=(t_a - cut_deg, t_a, r_in - 0.08), openings=[(bdir, 9.0)],
         ic=(cx + o0[0], cy + o0[1]), trunk_r=0.62)
    # ---- the second giant with the canopy shrine (a little hut on its deck)
    sx, sy = ts_c['c']
    gzb = ground(sx, sy)
    EXTRA_TREES.append((ts_c['proto'], (sx, sy, gzb - 0.15), ts_c['yaw'], ts_c['scale'], True))
    sz = gzb + ts_c['floor']
    o1 = trunk_at((-0.21, 0.07), ts_c['yaw'], ts_c['scale'])
    deck(ch['ENV_ForestDecks'], sx, sy, 0.58, ts_c['r'], sz, 5640, openings=[(bdir + 180.0, 10.0)], ic=(sx + o1[0], sy + o1[1]), trunk_r=0.66)
    for k in range(0, 360, 60):                    # struts under the deck
        a = math.radians(k + 15)
        ch['ENV_ForestDecks'].append(kit.timber((sx + math.cos(a) * 0.8, sy + math.sin(a) * 0.8, sz - 1.8), (sx + math.cos(a) * (ts_c['r'] - 0.2), sy + math.sin(a) * (ts_c['r'] - 0.2), sz - 0.1), 0.1, 0.12, 5641 + k))
    for k in range(0, 360, 45):
        a = math.radians(k + 5)
        # (round 6) no strut over the stair's last turn (they crossed the stairway at head height, under the deck)
        rel = ((k + 5) - (t_a - cut_deg - 12.0)) % 360.0
        if rel <= cut_deg + 24.0:
            continue
        ch['ENV_ForestDecks'].append(kit.timber((cx + math.cos(a) * 0.9, cy + math.sin(a) * 0.9, deck_z - 1.8), (cx + math.cos(a) * (ts['deck_r'] - 0.2), cy + math.sin(a) * (ts['deck_r'] - 0.2), deck_z - 0.1), 0.1, 0.12, 5650 + k))
    hut = ch['ENV_ForestDecks']
    hx, hy = sx - 1.6, sy + 1.4
    for (dx, dy) in ((-0.9, -0.7), (0.9, -0.7), (0.9, 0.7), (-0.9, 0.7)):
        hut.append(kit.timber((hx + dx, hy + dy, sz), (hx + dx, hy + dy, sz + 2.2), 0.1, 0.1, 5660 + int(dx * 10 + dy * 3)))
        Z.col('Wood', (hx + dx, hy + dy, sz + 1.1), (0.14, 0.14, 2.2))
    hut.extend(kit.gable_roof(hx - 0.9, hx + 0.9, hy - 0.7, hy + 0.7, sz + 2.2, sz + 2.9, 0.3, 'x', 5665, mat='M_RoofTile'))
    hut.append(kit.stone_block((0.6, 0.4, 0.7), rng, bev=0.03, seg=2).move(hx - 0.2, hy + 0.35, sz + 0.35))
    for k in range(6):                             # plank back wall (Mai's UV note is painted on it)
        hut.append(G.box((0.3, 0.05, 1.9), bev=0.008, mat='M_WoodDark', grain=2, rng=rng).move(hx - 0.75 + k * 0.3, hy + 0.72, sz + 0.97))
    Z.col('Wood', (hx, hy + 0.72, sz + 1.0), (1.85, 0.08, 2.0))
    Z.col('Stone', (hx - 0.2, hy + 0.35, sz + 0.35), (0.6, 0.4, 0.7))
    # ---- rope bridge between the decks
    ang = math.atan2(sy - cy, sx - cx)
    dv = np.array([math.cos(ang), math.sin(ang)])
    a = np.array([cx, cy]) + dv * (ts['deck_r'] - 0.15)
    b = np.array([sx, sy]) - dv * (ts_c['r'] - 0.15)
    za, zb = deck_z, sz
    d = b - a
    Lb = float(np.linalg.norm(d))
    side = np.array([-dv[1], dv[0]])
    nb = max(4, int(Lb / 0.3))
    sag = min(0.3, 0.06 * Lb)
    for k in range(nb + 1):
        t = k / nb
        p = a + d * t
        z = za + (zb - za) * t - sag * math.sin(math.pi * t)
        pl = G.box((0.24, 1.1, 0.05), bev=0.01, mat='M_Wood', rng=rng)
        pl.xf(kit.frame_from_dir((dv[0], dv[1], 0)), (p[0], p[1], z - 0.025))
        ch['ENV_ForestBridge'].append(pl)
    for sgn in (-1, 1):
        for h_ in (0.0, 0.95):
            pts = []
            for k in range(nb + 1):
                t = k / nb
                p = a + d * t + side * sgn * 0.58
                pts.append((p[0], p[1], za + (zb - za) * t - sag * math.sin(math.pi * t) * (1.0 if h_ == 0 else 0.6) + h_))
            ch['ENV_ForestBridge'].append(G.tube(pts, 0.026, sides=5, mat='M_Rope', cap='flat'))
        for k in range(0, nb + 1, 3):
            t = k / nb
            p = a + d * t + side * sgn * 0.58
            z = za + (zb - za) * t - sag * math.sin(math.pi * t)
            ch['ENV_ForestBridge'].append(G.tube([(p[0], p[1], z), (p[0], p[1], z + 0.95 - 0.4 * sag * math.sin(math.pi * t))], 0.012, sides=4, mat='M_Rope', cap='flat'))
        Z.ramp('Wood', (a[0] + side[0] * sgn * 0.66, a[1] + side[1] * sgn * 0.66, za + 0.7), (b[0] + side[0] * sgn * 0.66, b[1] + side[1] * sgn * 0.66, zb + 0.7), 0.12, 1.4)
    mid = (a + b) / 2
    zm = (za + zb) / 2 - sag
    Z.ramp('Wood', (a[0], a[1], za), (mid[0], mid[1], zm), 1.1, 0.3)
    Z.ramp('Wood', (mid[0], mid[1], zm), (b[0], b[1], zb), 1.1, 0.3)
    ANCHORS.append(('S_BridgeCreak', (mid[0], mid[1], zm + 0.5)))
    # ---- dry stream bed (fills at the true ending)
    S_ = ch['ENV_Stream']
    pts = L.STREAM
    for i in range(len(pts) - 1):
        p0, p1 = np.array(pts[i]), np.array(pts[i + 1])
        tdir = (p1 - p0) / np.linalg.norm(p1 - p0)
        nrm = np.array([-tdir[1], tdir[0]])
        nseg = max(1, int(np.linalg.norm(p1 - p0) / 0.7))
        for k in range(nseg):
            t = (k + rng.random()) / nseg
            p = p0 + (p1 - p0) * t
            for sgn in (-1, 1):
                q = p + nrm * sgn * rng.uniform(0.55, 0.85)
                s = rng.uniform(0.2, 0.45)
                blk = kit.stone_block((s, s * 0.8, s * 0.5), rng, bev=0.04, seg=1, chip=0.8, mat='M_Rock')
                S_.append(blk.rot(G.rz(rng.uniform(0, TAU))).move(q[0], q[1], ground(q[0], q[1]) + s * 0.1))
            if rng.random() < 0.5:
                q = p + nrm * rng.uniform(-0.3, 0.3)
                s = rng.uniform(0.08, 0.16)
                S_.append(kit.stone_block((s, s, s * 0.6), rng, bev=0.03, seg=1, chip=0.6, mat='M_Rock').move(q[0], q[1], ground(q[0], q[1]) + 0.01))
    spts = []
    for i in range(len(pts) - 1):
        p0, p1 = np.array(pts[i]), np.array(pts[i + 1])
        nseg = max(1, int(np.linalg.norm(p1 - p0) / 0.6))
        for k in range(nseg):
            p = p0 + (p1 - p0) * (k / nseg)
            spts.append((p[0], p[1], ground(p[0], p[1]) + 0.05))
    spts.append((pts[-1][0], pts[-1][1], ground(*pts[-1]) + 0.05))
    WATER.append(Spec('W_ForestStream', [W.strip(spts, 0.95, seg_len=0.6)], pivot=spts[0], ao=False))
    # ---- invisible boundary: box rows around the walkable network (1 m grid, merged along x)
    x0, x1, y0, y1 = L.FOREST_REGION
    xs = np.arange(x0, x1 + 0.01, 1.0)
    ys = np.arange(y0, y1 + 0.01, 1.0)
    X, Y = np.meshgrid(xs + 0.5, ys + 0.5)
    walk = forest_walkable(X, Y) <= 0.15
    walk |= (X > L.WEST_WALL_X - 1.6) & (np.abs(Y - L.POSTERN['y']) < L.POSTERN['half'] + 0.6)
    inner = X > L.PRECINCT_X[0] - 0.2
    border = np.zeros_like(walk)
    for dj in (-1, 0, 1):
        for di in (-1, 0, 1):
            border |= np.roll(np.roll(walk, dj, 0), di, 1)
    border &= ~walk & ~inner
    nboxes = 0
    for j in range(len(ys)):
        i = 0
        while i < len(xs):
            if border[j, i]:
                k = i
                while k + 1 < len(xs) and border[j, k + 1]:
                    k += 1
                xa, xb = xs[i], xs[k] + 1.0
                zc = max(ground(xa + 0.5, ys[j] + 0.5), ground(xb - 0.5, ys[j] + 0.5))
                Z.col('Boundary', ((xa + xb) / 2, ys[j] + 0.5, zc + 1.6), (xb - xa, 1.0, 4.4))
                nboxes += 1
                i = k + 1
            else:
                i += 1
    # ---- triggers where each exit path leaves its junction clearing
    J = L.JUNCTIONS
    for j, (jx, jy) in enumerate(J):
        for w, end in L.JUNCTION_EXITS[j].items():
            dv = np.array(end, float) - np.array((jx, jy))
            dv = dv / np.linalg.norm(dv)
            c = np.array((jx, jy)) + dv * 3.1
            yaw = math.degrees(math.atan2(dv[1], dv[0]))
            TRIGS.append((f'TRIG_J{j}_{w}', (c[0], c[1], ground(*c) + 1.3), (0.8, 3.6, 3.0), yaw))
    # a wall of mist across the last trail until the forest route is solved (the runtime drops it on ForestDone)
    j2 = J[2]
    mx_ = j2[0] - 4.0
    COLX.append(('COLX_ForestMist', (mx_, j2[1], ground(mx_, j2[1]) + 1.8), (0.6, 4.6, 4.0)))
    ANCHORS.append(('FX_ForestMist', (mx_, j2[1], ground(mx_, j2[1]) + 0.2)))
    zs = ground(*L.FOREST_START)
    ANCHORS.append(('P_ForestStart', (L.FOREST_START[0], L.FOREST_START[1], zs)))
    ANCHORS.append(('P_ForestStartLook', (J[0][0], J[0][1], zs + 1.6)))
    ANCHORS.append(('P_TreeStairTop', (cx + math.cos(math.radians(t_a + 8)) * (r_in + r_out) / 2, cy + math.sin(math.radians(t_a + 8)) * (r_in + r_out) / 2, deck_z)))
    # fireflies along the true route (the runtime spawns small swarms at night) and glowing fungus near the wrong turns
    route = [L.FOREST_START, J[0], J[1], J[2], L.JUNCTION_EXITS[2][L.FOREST_ROUTE[2]]]
    k = 0
    for i in range(len(route) - 1):
        p0, p1 = np.array(route[i]), np.array(route[i + 1])
        for t in (0.35, 0.75):
            p = p0 + (p1 - p0) * t
            ANCHORS.append((f'FX_Fireflies{k:02d}', (p[0], p[1], ground(*p) + 1.2)))
            k += 1
    k = 0
    for j, ex in enumerate(L.JUNCTION_EXITS):
        for w, end in ex.items():
            if w != L.FOREST_ROUTE[j]:
                ANCHORS.append((f'FX_Fungus{k:02d}', (end[0], end[1], ground(*end) + 0.05)))
                k += 1
    print('forest boundary boxes:', nboxes, 'stair steps', n, 'top angle', round(t_a, 1), 'cut', round(cut_deg, 1))
    return ch


# ============================================================================ WALL TORCHES (bản 8)
def wall_torches():
    """An iron wall bracket holding a pitch torch, for each TORCHES entry. Returns (static parts, flames) — flames in the
    form dress.props_static() uses: (light name, flame parts, light position, kind)."""
    parts, flames = [], []
    for k, (name, w, nrm, zf) in enumerate(TORCHES):
        rng = random.Random(7300 + k)
        n = np.array([nrm[0], nrm[1], 0.0], float)
        n /= np.linalg.norm(n)
        side = np.array([-n[1], n[0], 0.0])
        wp = np.array([w[0], w[1], 0.0])
        cup = wp + n * 0.2
        zc = zf - 0.3                       # the cup ring holding the torch
        # wall plate with two bolts
        pl = G.box((0.1, 0.025, 0.2), bev=0.005, mat='M_Iron')
        pl.xf(np.stack([side, n, np.array([0, 0, 1.0])], 1), wp + n * 0.012 + np.array([0, 0, zc - 0.12]))
        parts.append(pl)
        for dz in (-0.07, 0.07):
            parts.append(G.bolt(tuple(wp + n * 0.026 + np.array([0, 0, zc - 0.12 + dz])), tuple(n), r=0.012))
        # the bracket arm and its cup ring
        parts.append(G.tube([tuple(wp + n * 0.02 + np.array([0, 0, zc - 0.17])), tuple(wp + n * 0.12 + np.array([0, 0, zc - 0.1])),
                             tuple(cup + np.array([0, 0, zc - 0.02]))], 0.012, sides=6, mat='M_Iron', cap='flat'))
        parts.append(kit.torus((cup[0], cup[1], zc), (0, 0, 1), 0.038, 0.009, seg=14, sides=5, mat='M_Iron'))
        parts.append(kit.torus((cup[0], cup[1], zc - 0.12), (0, 0, 1), 0.03, 0.008, seg=12, sides=5, mat='M_Iron'))
        # the torch: a wooden shaft leaning a little out from the wall, its head wrapped in pitch-soaked cloth
        top = cup + n * 0.03 + np.array([0, 0, zf - 0.1])
        bot = cup - n * 0.01 + np.array([0, 0, zc - 0.28])
        parts.append(G.tube([tuple(bot), tuple(top)], 0.022, sides=7, mat='M_WoodDark', cap='round'))
        head = G.lathe([(0, -0.01), (0.03, -0.01), (0.042, 0.03), (0.044, 0.09), (0.036, 0.13), (0, 0.135)], 9, 'M_Leather', nmode='smooth')   # pitch-soaked, charred
        head.move(top[0], top[1], top[2] - 0.08)
        parts.append(head)
        fz = top[2] + 0.06
        flame = [G.lathe([(0, 0), (0.05, 0.01), (0.055, 0.06), (0.035, 0.14), (0.012, 0.21), (0, 0.24)], 9, 'M_Flame', nmode='smooth')
                 .move(top[0], top[1], fz - 0.02)]
        flames.append((name, flame, (float(top[0]), float(top[1]), float(fz + 0.08)), 'torch'))
    return parts, flames
