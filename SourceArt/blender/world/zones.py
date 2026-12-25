"""zones.py — static architecture per zone (Part lists grouped in chunks) + collision boxes."""
import math, random, sys
import numpy as np
sys.path.insert(0, '/home/claude/work/blender/props')
sys.path.insert(0, '/home/claude/work/blender/world')
import propgeo as G
import kit
import layout as L
import mechs as M
import props2 as P2

TAU = math.tau
COLS = []          # (name, centre, size, yaw_deg, pitch_deg)
LIGHTS = []        # (name, pos, kind)
BEAMS = []         # (name, top, bottom, width)


def col(kind, c, s, yaw=0.0, pitch=0.0):
    COLS.append((f'COL_{kind}_{len(COLS):03d}', tuple(c), tuple(s), yaw, pitch))


def ramp(kind, p0, p1, width, thick=0.4):
    """Walkable slope from p0 (x, y, z low end) to p1 (high end): one tilted box whose top face is the slope.
    Used instead of per-step boxes so the character controller glides up stairs instead of snapping step by step."""
    p0 = np.array(p0, float)
    p1 = np.array(p1, float)
    d = p1 - p0
    run = float(np.hypot(d[0], d[1]))
    length = float(np.linalg.norm(d))
    pitch = math.degrees(math.atan2(d[2], run))
    yaw = math.degrees(math.atan2(-d[0], d[1]))          # box local +y = climbing direction
    up = np.array([0.0, -math.sin(math.radians(pitch)), math.cos(math.radians(pitch))])
    cy, sy = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    up = np.array([up[0] * cy - up[1] * sy, up[0] * sy + up[1] * cy, up[2]])
    c = (p0 + p1) / 2 - up * (thick / 2)
    col(kind, tuple(c), (width, length, thick), yaw, pitch)


def stair_ramp(kind, x0, x1, y_front, z_bottom, n, rise, run, direction=1, along='y', extra=0.0):
    """Ramp + top landing matching kit.stairs / kit.stairs_x (front = lowest step edge, climbing along +direction).
    The slope runs through the middle of the treads: it meets the ground half a tread before the first step and the
    landing half a tread before the top, so the eye height follows the visible steps on average."""
    def pt(dist, z, across=0.0):
        a = y_front + direction * dist
        mid = (x0 + x1) / 2 + across
        return (mid, a, z) if along == 'y' else (a, mid, z)
    top = z_bottom + rise * n
    w = x1 - x0
    ramp(kind, pt(-0.5 * run, z_bottom), pt((n - 0.5) * run, top), w)
    # last half tread (+ optional extra) flat at the top level
    a0 = y_front + direction * (n - 0.5) * run
    a1 = y_front + direction * (n * run + extra)
    ca = (a0 + a1) / 2
    la = abs(a1 - a0) + 0.02
    if along == 'y':
        col(kind, ((x0 + x1) / 2, ca, top - 0.2), (w, la, 0.4))
    else:
        col(kind, (ca, (x0 + x1) / 2, top - 0.2), (la, w, 0.4))


def col_holes(kind, x0, x1, y0, y1, z_top, thick, holes):
    """Slab collider (top at z_top) over the rectangle minus the hole rectangles (x0, x1, y0, y1)."""
    xs = sorted({x0, x1} | {min(max(h[i], x0), x1) for h in holes for i in (0, 1)})
    ys = sorted({y0, y1} | {min(max(h[i], y0), y1) for h in holes for i in (2, 3)})
    for j in range(len(ys) - 1):
        ya, yb = ys[j], ys[j + 1]
        if yb - ya < 1e-4:
            continue
        run = None
        for i in range(len(xs) - 1):
            xa, xb = xs[i], xs[i + 1]
            mx, my = (xa + xb) / 2, (ya + yb) / 2
            inside = any(h[0] <= mx <= h[1] and h[2] <= my <= h[3] for h in holes)
            if not inside and xb - xa > 1e-4:
                run = (run[0], xb) if run else (xa, xb)
            elif run:
                col(kind, ((run[0] + run[1]) / 2, my, z_top - thick / 2), (run[1] - run[0], yb - ya, thick))
                run = None
        if run:
            col(kind, ((run[0] + run[1]) / 2, (ya + yb) / 2, z_top - thick / 2), (run[1] - run[0], yb - ya, thick))


def col_seg(kind, p0, p1, z0, z1, thick):
    p0 = np.array(p0, float)
    p1 = np.array(p1, float)
    d = p1 - p0
    yaw = math.degrees(math.atan2(d[1], d[0]))
    c = (p0 + p1) / 2
    col(kind, (c[0], c[1], (z0 + z1) / 2), (float(np.linalg.norm(d)), thick, z1 - z0), yaw)


def wall(chunk, p0, p1, z0, z1, thick, seed, **kw):
    kw.setdefault('jitter', 0.022)
    parts = kit.coursed_wall(p0, p1, z0, z1, thick, seed, **kw)
    if kw.get('skip') is None:
        parts.append(kit.wall_mortar_core(p0, p1, z0, z1 - 0.15, thick * 0.7))
    chunk.extend(parts)
    col_seg('Stone', p0, p1, z0, z1, thick)
    return parts


def wall_opening(chunk, p0, p1, z0, z1, thick, seed, opening, **kw):
    """Wall from p0 to p1 with a rectangular opening (a0, a1 = distances along the wall, zb, zt)."""
    p0 = np.array(p0, float)
    p1 = np.array(p1, float)
    d = (p1 - p0) / np.linalg.norm(p1 - p0)
    Lw = float(np.linalg.norm(p1 - p0))
    a0, a1, zb, zt = opening
    A, B = p0 + d * a0, p0 + d * a1
    if a0 > 0.2:
        wall(chunk, p0, A, z0, z1, thick, seed, **kw)
    if Lw - a1 > 0.2:
        wall(chunk, B, p1, z0, z1, thick, seed + 1, **kw)
    if zb - z0 > 0.15:
        wall(chunk, A, B, z0, zb, thick, seed + 2, **kw)
    if z1 - zt > 0.15:
        wall(chunk, A, B, zt, z1, thick, seed + 3, **kw)


def coping(chunk, p0, p1, z, thick, seed, h=0.16, over=0.06):
    rng = random.Random(seed)
    p0 = np.array([p0[0], p0[1], 0.0])
    p1 = np.array([p1[0], p1[1], 0.0])
    Lh = float(np.linalg.norm(p1 - p0))
    F = kit.frame_from_dir(p1 - p0)
    s = 0
    while s < Lh - 0.05:
        w = rng.uniform(0.7, 1.3)
        b = min(Lh, s + w)
        if Lh - b < 0.4:
            b = Lh
        blk = kit.stone_block((b - s - 0.01, thick + 2 * over, h), rng, bev=0.03, seg=2, chip=0.35)
        blk.xf(F, p0 + F @ np.array([(s + b) / 2, 0, 0]) + np.array([0, 0, z + h / 2]))
        chunk.append(blk)
        s = b


# ============================================================================ PRECINCT WALLS + GATE
def precinct():
    ch = {'ENV_WallSouthW': [], 'ENV_WallSouthE': [], 'ENV_WallWest': [], 'ENV_Gate': [], 'ENV_WallCourtE': []}
    g = L.GATE
    y = L.SOUTH_WALL_Y
    T = L.WALL_T
    # ---- south wall west part
    # starts at the west wall's inner face (from the precinct corner, the corner block was built by both walls)
    wall(ch['ENV_WallSouthW'], (L.WEST_WALL_X + T / 2, y), (-g['pylon_x'][1], y), -0.4, L.WALL_H, T, 11,
         course=(0.42, 0.85), length=(0.7, 2.1), bev=0.065, ruin=0.25,
         top_profile=lambda t: L.WALL_H - (0.55 if 0.12 < t < 0.3 else 0.0))
    coping(ch['ENV_WallSouthW'], (L.WEST_WALL_X + T / 2, y), (-6.0, y), L.WALL_H - 0.02, T, 12)
    # ---- south wall east part (dial panel region skipped)
    pc = g['panel_c']
    px0, px1 = pc[0] - g['panel_size'][0] / 2 - 0.05, pc[0] + g['panel_size'][0] / 2 + 0.05
    pz0, pz1 = pc[1] - g['panel_size'][1] / 2 - 0.05, pc[1] + g['panel_size'][1] / 2 + 0.05
    x0 = g['pylon_x'][1]

    wall_opening(ch['ENV_WallSouthE'], (x0, y), (L.COURT_EAST_WALL_X + 0.3, y), -0.4, L.WALL_H, T, 13, (px0 - x0, px1 - x0, pz0, pz1),
                 course=(0.42, 0.85), length=(0.7, 2.1), bev=0.065, ruin=0.15)
    coping(ch['ENV_WallSouthE'], (x0 + 2.0, y), (L.COURT_EAST_WALL_X + 0.3, y), L.WALL_H - 0.02, T, 14)
    # dial panel: inner half wall behind, frame stones, dark cavities
    rng = random.Random(15)
    yfront = y - T / 2
    pw, ph, pd = g['panel_size']
    E = ch['ENV_WallSouthE']
    back = kit.coursed_wall((px0, y + 0.3), (px1, y + 0.3), pz0, pz1, 0.6, 16, course=(0.4, 0.5), length=(0.8, 1.2), bev=0.04)
    E.extend(back)
    cav = G.box((px1 - px0 - 0.1, 0.62, pz1 - pz0 - 0.1), bev=0.0, mat='M_Rock')
    cav.move((px0 + px1) / 2, y - 0.25, (pz0 + pz1) / 2)
    cav.wear = 0
    cav.alpha = 0.0
    E.append(cav)
    zc = pc[1]
    E.append(kit.stone_block((pw + 0.35, pd + 0.06, 0.24), rng, bev=0.04, seg=2).move(pc[0], yfront - pd / 2 + 0.02, zc - ph / 2 - 0.12))
    E.append(kit.stone_block((pw + 0.45, pd + 0.12, 0.26), rng, bev=0.045, seg=2).move(pc[0], yfront - pd / 2 + 0.0, zc + ph / 2 + 0.13))
    E.append(kit.sweep([(pc[0] - pw / 2 - 0.3, yfront - pd - 0.05, zc + ph / 2 + 0.26), (pc[0] + pw / 2 + 0.3, yfront - pd - 0.05, zc + ph / 2 + 0.26)],
                       [(0, 0), (0.05, 0.02), (0.09, 0.08), (0.09, 0.12), (0, 0.14)][::1], cap=True))
    xs = g['dials_x']
    seps = [xs[0] - 0.475, (xs[0] + xs[1]) / 2, (xs[1] + xs[2]) / 2, xs[2] + 0.475]
    for k, sx in enumerate(seps):
        wdt = 0.36 if k in (0, 3) else 0.38
        E.append(kit.stone_block((wdt, pd, ph), rng, bev=0.035, seg=2, chip=0.2).move(sx + (0.0 if 0 < k < 3 else (-0.12 if k == 0 else 0.12)),
                                                                                      yfront - pd / 2, zc))
    for x in xs:
        for zz in (zc + 0.42, zc - 0.42):
            E.append(kit.stone_block((0.58, pd, 0.2), rng, bev=0.03, seg=2, chip=0.2).move(x, yfront - pd / 2, zz))
    col('Stone', (pc[0], yfront - pd / 2, zc), (pw + 0.4, pd + 0.02, ph + 0.5))
    # ---- gate pylons, lintel, cornice, threshold, steps
    Gc = ch['ENV_Gate']
    for sx in (-1, 1):
        cx = sx * (g['pylon_x'][0] + g['pylon_x'][1]) / 2
        w = g['pylon_x'][1] - g['pylon_x'][0]
        d = T + g['pylon_proj'] + 0.2
        cy = y - g['pylon_proj'] / 2 + 0.1
        Gc.extend(kit.square_pillar(cx, cy, 0.0, g['pylon_top'], w, d, 20 + sx, course=(0.55, 0.75)))
        col('Stone', (cx, cy, g['pylon_top'] / 2), (w + 0.3, d + 0.3, g['pylon_top']))
        LIGHTS.append((f'L_GateLantern{0 if sx < 0 else 1}', (sx * 3.15, -20.65, 1.45), 'lantern'))
    lz0, lz1 = g['lintel']
    for k, (xa, xb) in enumerate(((-2.5, -0.7), (-0.7, 0.7), (0.7, 2.5))):
        Gc.append(kit.stone_block((xb - xa - 0.012, T + 0.5, lz1 - lz0), rng, bev=0.05, seg=2, chip=0.25).move((xa + xb) / 2, y - 0.1, (lz0 + lz1) / 2))
    # carved aster plaque on the keystone
    u0, v0, u1, v1 = M.carved_cell('aster')
    pcz = (lz0 + lz1) / 2
    yk = y - 0.1 - (T + 0.5) / 2 - 0.006
    Gc.append(M.quad((-0.42, yk, pcz - 0.42), (0.42, yk, pcz - 0.42), (0.42, yk, pcz + 0.42), (-0.42, yk, pcz + 0.42),
                     [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], 'M_Carved'))
    col('Stone', (0, y - 0.1, (lz0 + lz1) / 2), (5.0, T + 0.5, lz1 - lz0))
    Gc.append(kit.sweep([(-3.6, y - 0.95, g['pylon_top']), (3.6, y - 0.95, g['pylon_top'])], kit.cornice_profile(0.3, 0.4), cap=True))
    for k in range(7):
        x = -3.0 + k * 1.0
        Gc.append(kit.stone_block((0.86, T + 0.6, 0.3), rng, bev=0.04, seg=2, chip=0.4).move(x, y - 0.15, g['pylon_top'] + 0.55))
    Gc.append(kit.stone_block((g['open_half'] * 2 + 0.2, T + 0.1, 0.3), rng, bev=0.03, seg=2).move(0, y, L.COURT - 0.15))
    # threshold under the leaves: fills the gap between the top step and the courtyard floor (was a 0.45 m pit)
    col('Stone', (0, y - 0.01, L.COURT / 2), (g['open_half'] * 2 + 0.2, T + 0.08, L.COURT))
    # stair flight up to the threshold: the lowest step is the outer one (it used to be built mirrored)
    y_out = y - T / 2 - 0.02 - 3 * g['step_run']
    Gc.extend(kit.stairs(-2.6, 2.6, y_out, 0.0, 3, 0.15, g['step_run'], 1, 30))
    for sx in (-1, 1):
        Gc.append(kit.stone_block((0.5, 1.7, 0.62), rng, bev=0.04, seg=2, chip=0.3).move(sx * 2.85, y - T / 2 - 0.85, 0.31))
        col('Stone', (sx * 2.85, y - T / 2 - 0.85, 0.31), (0.52, 1.72, 0.62))
    stair_ramp('Stone', -2.6, 2.6, y_out, 0.0, 3, 0.15, g['step_run'], 1, 'y')
    # the west wall stops short of the north cliff: close the gap so nobody slips out into the forest
    col('Stone', (L.WEST_WALL_X, L.PRECINCT_Y[1] + 0.6, L.WALL_H / 2), (L.WALL_T + 0.2, 2.4, L.WALL_H))
    # ---- west wall (x = WEST_WALL_X), courtyard side 0.45
    po = L.POSTERN
    wy0 = y - T / 2
    wlen = L.PRECINCT_Y[1] - wy0
    wall_opening(ch['ENV_WallWest'], (L.WEST_WALL_X, wy0), (L.WEST_WALL_X, L.PRECINCT_Y[1]), -0.4, L.WALL_H + 0.2, T, 40,
                 (po['y'] - po['half'] - wy0, po['y'] + po['half'] - wy0, -0.4, po['top']),
                 course=(0.42, 0.85), length=(0.7, 2.1), bev=0.065, ruin=0.3,
                 top_profile=lambda t: L.WALL_H + 0.2 - (0.7 if 0.55 < t < 0.68 else 0.0))
    W_ = ch['ENV_WallWest']
    # postern frame: jambs, lintel, threshold and the steps down to the forest floor outside
    for sy in (-1, 1):
        W_.append(kit.stone_block((T + 0.16, 0.3, po['top'] - L.COURT + 0.1), rng, bev=0.04, seg=2, chip=0.2)
                  .move(L.WEST_WALL_X, po['y'] + sy * (po['half'] + 0.15), (po['top'] + L.COURT) / 2))
    W_.append(kit.stone_block((T + 0.3, 2 * po['half'] + 0.9, 0.42), rng, bev=0.04, seg=2, chip=0.2).move(L.WEST_WALL_X, po['y'], po['top'] + 0.21))
    W_.append(kit.stone_block((T + 0.1, 2 * po['half'] + 0.1, 0.2), rng, bev=0.03, seg=2).move(L.WEST_WALL_X, po['y'], L.COURT - 0.1))
    col('Stone', (L.WEST_WALL_X, po['y'], (L.COURT - 0.4) / 2 + 0.0), (T + 0.1, 2 * po['half'] + 0.1, L.COURT + 0.4))
    W_.extend(kit.stairs_x(po['y'] - po['half'] - 0.2, po['y'] + po['half'] + 0.2, L.WEST_WALL_X - T / 2 - 0.02 - 3 * 0.36, -0.15, 3, 0.2, 0.36, 1, 41))
    stair_ramp('Stone', po['y'] - po['half'] - 0.2, po['y'] + po['half'] + 0.2, L.WEST_WALL_X - T / 2 - 0.02 - 3 * 0.36, -0.15, 3, 0.2, 0.36, 1, 'x', extra=0.4)
    # culvert of the forest sluice (dry until the true ending)
    fs = L.FOREST_SLUICE
    W_.append(G.box((T + 0.4, 0.9, 0.12), bev=0.02, mat='M_Sandstone').move(L.WEST_WALL_X - 0.2, fs['wheel'][1], 0.0))
    W_.append(G.box((0.5, 0.86, 0.6), bev=0.0, mat='M_Rock').move(L.WEST_WALL_X - T / 2 - 0.1, fs['wheel'][1], 0.3))
    # ---- courtyard east wall (also terrace retaining wall); side gate opening
    sg = L.SIDE_GATE
    xw = L.COURT_EAST_WALL_X
    top = L.TERRACE + 1.0
    wall(ch['ENV_WallCourtE'], (xw, y + T / 2), (xw, sg['y'] - sg['half'] - 0.35), 0.0, top, 0.7, 50, course=(0.45, 0.65), length=(0.8, 1.5), bev=0.045)
    wall(ch['ENV_WallCourtE'], (xw, sg['y'] + sg['half'] + 0.35), (xw, 9.2), 0.0, top, 0.7, 51, course=(0.45, 0.65), length=(0.8, 1.5), bev=0.045)
    coping(ch['ENV_WallCourtE'], (xw, y + T / 2), (xw, sg['y'] - sg['half'] - 0.35), top - 0.02, 0.7, 52)
    coping(ch['ENV_WallCourtE'], (xw, sg['y'] + sg['half'] + 0.35), (xw, 9.2), top - 0.02, 0.7, 53)
    # side gate jambs + lintel
    for sy in (-1, 1):
        yy = sg['y'] + sy * (sg['half'] + 0.2)
        ch['ENV_WallCourtE'].extend(kit.square_pillar(xw, yy, L.COURT - 0.45, L.COURT + sg['height'] + 0.75, 0.85, 0.42, 55 + sy, course=(0.5, 0.7)))
        col('Stone', (xw, yy, L.COURT + (sg['height'] + 0.3) / 2), (0.89, 0.46, sg['height'] + 1.2))
    ch['ENV_WallCourtE'].append(kit.stone_block((0.9, sg['half'] * 2 + 0.9, 0.5), rng, bev=0.05, seg=2).move(xw, sg['y'], L.COURT + sg['height'] + 0.3))
    col('Stone', (xw, sg['y'], L.COURT + sg['height'] + 0.3), (0.9, sg['half'] * 2 + 0.9, 0.5))
    return ch


# ============================================================================ COURTYARD
def courtyard():
    ch = {'ENV_Court': [], 'ENV_Pool': [], 'ENV_CourtNorth': []}
    P = L.POOL
    cx, cy = P['center']
    hx, hy = P['half']
    co_ = P['coping']
    rill = L.RILL

    def in_rect(px, py, hx_, hy_, r):
        return px + hx_ > r[0] and px - hx_ < r[1] and py + hy_ > r[2] and py - hy_ < r[3]

    excl = [
        (cx - hx - co_, cx + hx + co_, cy - hy - co_, cy + hy + co_),            # pool
        (L.HALL['x'][0], L.HALL['x'][1] + 0.4, L.HALL['y'][0] - 0.8, L.HALL['y'][1] + 0.8),  # hall
        (L.SANCT['podium_x'][0], L.SANCT['podium_x'][1], L.SANCT['steps_y'][0], 40),  # podium + steps
        (L.WORKSHOP['x'][0] - 0.0, 30, L.WORKSHOP['y'][0], 40),                   # workshop + service yard (own floor)
        (rill['path'][0][0] - 0.3, rill['path'][0][0] + 0.3, rill['path'][1][1] - 0.3, rill['path'][0][1] + 0.1),   # rill N-S
        (rill['path'][2][0] - 0.1, rill['path'][1][0] + 0.3, rill['path'][1][1] - 0.3, rill['path'][1][1] + 0.3),   # rill E-W
    ]
    # the two optional shrine rooms lay their own floor at court level: the court paving ran on under it, the same flagstone
    # tops in the same plane (they flickered against each other)
    rooms = [(r['x'][0] - 0.4, r['x'][1] + 0.4, r['y'][0] - 0.4, r['y'][1] + 0.4) for r in L.SHRINE_ROOMS.values()]
    excl += rooms

    def skip(px, py, hx_, hy_):
        return any(in_rect(px, py, hx_, hy_, r) for r in excl)

    def hole(px, py, hx_, hy_):                    # stairwell openings into the cistern (and the shrine rooms' own floors)
        return any(in_rect(px, py, hx_, hy_, (r[0] - 0.02, r[1] + 0.02, r[2] - 0.02, r[3] + 0.02)) for r in L.FLOOR_HOLES) or \
            any(in_rect(px, py, hx_, hy_, r) for r in rooms)

    ch['ENV_Court'].extend(kit.paving(L.WEST_WALL_X + 0.6, L.COURT_EAST_WALL_X - 0.35, L.SOUTH_WALL_Y + 0.6, 7.2, L.COURT, 100,
                                      skip=skip, missing=0.035, cut=L.WELL_RECTS))
    # court floor collider; the pool basin is cut out (it can be walked once drained: steps in its west end)
    col_holes('Stone', L.WEST_WALL_X, L.COURT_EAST_WALL_X, L.SOUTH_WALL_Y, 7.2, L.COURT, 0.4, [(cx - hx, cx + hx, cy - hy, cy + hy)] + L.WELL_RECTS)
    # west garden north of hall (more ruined)
    # starts where the court paving stops (y 7.2): from the hall's north side it paved the strip 5.4..7.2 a second time
    ch['ENV_CourtNorth'].extend(kit.paving(L.WEST_WALL_X + 0.6, L.SANCT['podium_x'][0] - 0.05, 7.2, L.PRECINCT_Y[1] - 0.5, L.COURT,
                                           101, missing=0.12, slab=(0.7, 1.2), skip=hole, cut=L.WELL_RECTS))
    col_holes('Stone', L.WEST_WALL_X, L.SANCT['podium_x'][0], L.HALL['y'][1], L.PRECINCT_Y[1], L.COURT, 0.4, L.FLOOR_HOLES + L.WELL_RECTS)
    # strip between court and podium (y 7.2 .. steps)
    ch['ENV_Court'].extend(kit.paving(L.SANCT['podium_x'][1], L.WORKSHOP['x'][0], 7.2, L.WORKSHOP['y'][0] + 0.0, L.COURT, 102,
                                      skip=skip, missing=0.05))
    # (the strip west of the podium, x -9.1..-8, y 7.2..9.6, is part of the north garden paving: a second paving here overlapped it)
    # lane + service yard behind workshop, rougher
    ch['ENV_CourtNorth'].extend(kit.paving(L.SANCT['podium_x'][1], 20.0, L.WORKSHOP['y'][1], L.PRECINCT_Y[1] - 0.5, L.COURT, 104,
                                           missing=0.15, slab=(0.7, 1.1),
                                           skip=lambda px, py, a, b: in_rect(px, py, a, b, (8.3, 9.7, 9.0, 23.0)) or
                                           in_rect(px, py, a, b, (17.0, 20.0, 0, 16.0)) or in_rect(px, py, a, b, (8.4, 19.0, 20.4, 22.2))))
    ch['ENV_CourtNorth'].extend(kit.paving(L.SANCT['podium_x'][1] + 0.0, L.WORKSHOP['x'][0], L.WORKSHOP['y'][0], L.WORKSHOP['y'][1], L.COURT, 105,
                                           missing=0.08, skip=lambda px, py, a, b: in_rect(px, py, a, b, (8.6, 9.4, 0, 30))))
    col('Stone', (14.0, 23.7, L.COURT - 0.2), (12.0, 7.6, 0.4))
    col('Stone', (8.9, 14.6, L.COURT - 0.2), (1.4, 11, 0.4))
    # ---- pool walls & coping
    pz_top = P['coping_top']
    pool = ch['ENV_Pool']
    for (a, b) in (((cx - hx - co_ / 2, cy - hy - co_ / 2), (cx + hx + co_ / 2, cy - hy - co_ / 2)),
                   ((cx + hx + co_ / 2, cy - hy - co_ / 2), (cx + hx + co_ / 2, cy + hy + co_ / 2)),
                   ((cx + hx + co_ / 2, cy + hy + co_ / 2), (cx - hx - co_ / 2, cy + hy + co_ / 2)),
                   ((cx - hx - co_ / 2, cy + hy + co_ / 2), (cx - hx - co_ / 2, cy - hy - co_ / 2))):
        col_seg('Stone', a, b, L.COURT - 0.2, pz_top, co_)
        if abs(a[0] - b[0]) < 1e-6 and a[0] > cx:
            # (round 5) east wall: a notch where the rill comes in, so its water runs over a bronze sill and falls into the
            # pool (the wall and coping used to stand right across the rill: water "flowed" through stone)
            sy_ = L.SPOUT['at'][1]
            gw = L.RILL['width'] / 2 + 0.06
            for (pa, pb) in ((a, (a[0], sy_ - gw)), ((a[0], sy_ + gw), b)):
                pool.extend(kit.coursed_wall(pa, pb, P['floor'] - 0.1, pz_top - 0.16, co_, 110 + len(pool), course=(0.3, 0.42), length=(0.6, 1.1), bev=0.035))
                coping(pool, pa, pb, pz_top - 0.16, co_, 120 + len(pool), h=0.16, over=0.05)
            sill = L.RILL['z'][1] - 0.05
            pool.append(kit.stone_block((co_, 2 * gw + 0.04, sill - 0.02 - (P['floor'] - 0.1)), random.Random(133), bev=0.02, seg=1, chip=0.1)
                        .move(a[0], sy_, (sill - 0.02 + P['floor'] - 0.1) / 2))
            pool.append(G.box((co_ + 0.04, 2 * gw, 0.02), bev=0.004, mat='M_Bronze').move(a[0] - 0.02, sy_, sill - 0.01))
            continue
        pool.extend(kit.coursed_wall(a, b, P['floor'] - 0.1, pz_top - 0.16, co_, 110 + len(pool), course=(0.3, 0.42), length=(0.6, 1.1), bev=0.035))
        coping(pool, a, b, pz_top - 0.16, co_, 120 + len(pool), h=0.16, over=0.05)
    # four steps down the inside of the west wall (under water while the pool is full)
    ps_ = L.POOL_STEPS
    n_ = ps_['n']
    rise_ = (pz_top - P['floor']) / n_
    pool.extend(kit.stairs_x(ps_['y'][0], ps_['y'][1], ps_['x_front'], P['floor'], n_, rise_, ps_['run'], -1, 132))
    stair_ramp('Stone', ps_['y'][0], ps_['y'][1], ps_['x_front'], P['floor'], n_, rise_, ps_['run'], -1, 'x', extra=0.0)
    ph = L.POOL_HATCH
    ps = L.POOL_SUMP
    in_hatch = lambda px, py, a, b: px + a > ph['x'][0] - 0.02 and px - a < ph['x'][1] + 0.02 and py + b > ph['y'][0] - 0.02 and py - b < ph['y'][1] + 0.02
    # the floor is paved in three rectangles round the sump's kerb (west of it, south of it, north of it), so the flagstones
    # meet the kerb exactly instead of whole slabs being left out around it
    kx0, kx1, ky0, ky1 = L.DRAIN_RECTS['Sump']
    for k_, (ax0, ax1, ay0, ay1) in enumerate(((cx - hx, kx0, cy - hy, cy + hy), (kx0, cx + hx, cy - hy, ky0), (kx0, cx + hx, ky1, cy + hy))):
        pool.extend(kit.paving(ax0, ax1, ay0, ay1, P['floor'], 130 + 7 * k_, slab=(0.6, 1.0), missing=0.05 if k_ == 0 else 0.0, mat='M_Paving', skip=in_hatch))
    # (bản 9b) the sump under the spout is a built drain: a dressed kerb frame, a bronze-and-iron grille, a pit 0.9 m deep
    # lined with stone, a little standing water at the bottom and a terracotta outlet pipe (it was a shallow box that showed
    # the mossy floor through the bars, a drain into nothing)
    d = [d_ for d_ in L.DRAIN_PITS if d_['name'] == 'Sump'][0]
    dp, _ = kit.drain_pit(d['c'][0], d['c'][1], d['top'], random.Random(134), half=d['half'], depth=d['depth'], out=d['out'],
                          frame=d['frame'], bars=d['bars'])
    pool.extend(dp)
    # pool floor collider around the hatch (the hatch leaves carry their own collider while closed)
    for (xa, xb, ya, yb) in ((cx - hx, ph['x'][0], cy - hy, cy + hy), (ph['x'][1], cx + hx, cy - hy, cy + hy),
                             (ph['x'][0], ph['x'][1], cy - hy, ph['y'][0]), (ph['x'][0], ph['x'][1], ph['y'][1], cy + hy)):
        if xb - xa > 0.02 and yb - ya > 0.02:
            col('Wet', ((xa + xb) / 2, (ya + yb) / 2, P['floor'] - 0.2), (xb - xa, yb - ya, 0.4))
    # bronze frame around the hatch
    for (a, b) in (((ph['x'][0] - 0.06, ph['y'][0] - 0.06), (ph['x'][1] + 0.06, ph['y'][0] - 0.06)), ((ph['x'][1] + 0.06, ph['y'][1] + 0.06), (ph['x'][0] - 0.06, ph['y'][1] + 0.06)),
                   ((ph['x'][0] - 0.06, ph['y'][0] - 0.06), (ph['x'][0] - 0.06, ph['y'][1] + 0.06)), ((ph['x'][1] + 0.06, ph['y'][0] - 0.06), (ph['x'][1] + 0.06, ph['y'][1] + 0.06))):
        pool.append(G.tube([(a[0], a[1], P['floor'] + 0.01), (b[0], b[1], P['floor'] + 0.01)], 0.03, sides=6, mat='M_Bronze', cap='flat'))
    # spout notch on east coping (carved lip)
    rng = random.Random(131)
    sp = L.SPOUT['at']     # (round 5) the old lip block sat inside the wall; the notch in the east wall replaces it
    # planters with young trees + stone benches around the court (positions used by dress)
    return ch


def rill_and_release():
    ch = {'ENV_Rill': []}
    rng = random.Random(140)
    R_ = L.RILL
    E = ch['ENV_Rill']
    P = R_['path']
    w = R_['width']
    # (bản 8) kerbs follow the two offset lines of the rill, mitred at the bend: the first leg's kerbs run 8 cm past the
    # mitre point and the next leg's start 8 cm after it, so the corner is closed on the outside and open on the inside
    # (the last kerb of the first leg used to be lengthened on BOTH sides, and its inner one lay across the second leg's
    # water like the arm of a cross)
    off = w / 2 + 0.08
    def offset_line(sx):
        pts = []
        Pn = [np.array(p_, float) for p_ in P]
        for j in range(len(Pn)):
            if j == 0 or j == len(Pn) - 1:
                dd = Pn[1] - Pn[0] if j == 0 else Pn[-1] - Pn[-2]
                dd = dd / np.linalg.norm(dd)
                nn = np.array([-dd[1], dd[0]])
                pts.append(Pn[j] + nn * sx * off)
            else:
                d0 = (Pn[j] - Pn[j - 1]) / np.linalg.norm(Pn[j] - Pn[j - 1])
                d1 = (Pn[j + 1] - Pn[j]) / np.linalg.norm(Pn[j + 1] - Pn[j])
                n0, n1 = np.array([-d0[1], d0[0]]), np.array([-d1[1], d1[0]])
                bis = n0 + n1
                bis = bis / np.linalg.norm(bis)
                pts.append(Pn[j] + bis * sx * off / max(0.2, float(bis @ n0)))
        return pts
    for sx in (-1, 1):
        Q = offset_line(sx)
        for i in range(len(Q) - 1):
            a, b = Q[i], Q[i + 1]
            d = (b - a) / np.linalg.norm(b - a)
            a = a + d * (0.08 if i > 0 else 0.0)
            b = b + d * (0.08 if i < len(Q) - 2 else 0.0)
            Lk = float(np.linalg.norm(b - a))
            F = kit.frame_from_dir(b - a)
            n = max(1, int(Lk / 0.9))
            for k in range(n):
                m = a + (b - a) * (k + 0.5) / n
                kerb = kit.stone_block((Lk / n - 0.01, 0.16, 0.2), rng, bev=0.02, seg=1, chip=0.2, mat='M_Paving')
                kerb.xf(F, np.array([m[0], m[1], L.COURT - 0.1]))
                E.append(kerb)
    for i in range(len(P) - 1):
        a, b = np.array(P[i]), np.array(P[i + 1])
        d = b - a
        Lseg = float(np.linalg.norm(d))
        F = kit.frame_from_dir(d)
        n = max(1, int(Lseg / 0.9))
        for k in range(n):
            t0, t1 = k / n, (k + 1) / n
            m = a + d * (t0 + t1) / 2
            # the bed runs on past the bend by half a width, so the corner square of an L-turn has a floor too
            e0 = (w / 2 + 0.1) if (k == 0 and i > 0) else 0.0
            e1 = (w / 2 + 0.1) if (k == n - 1 and i < len(P) - 2) else 0.0
            bot = kit.stone_block((Lseg / n - 0.005 + e0 + e1, w + 0.02, 0.08), rng, bev=0.01, seg=1, chip=0.1, mat='M_Paving')
            mm = m + (d / Lseg) * (e1 - e0) / 2
            bot.xf(F, np.array([mm[0], mm[1], L.COURT - 0.19]))
            E.append(bot)
    # cascade from release channel into the rill (stepped chute)
    c0 = np.array(L.CASCADE['top'])
    for k in range(3):
        st = kit.stone_block((0.62, 0.22, 0.3 - k * 0.08), rng, bev=0.02, seg=2)
        st.move(c0[0], c0[1] - 0.1 - k * 0.18, L.COURT + 0.05 - k * 0.12)
        E.append(st)
    # regulator basin + overflow grate
    rc = L.REGULATOR['c']
    h = L.REGULATOR['half']
    for k_, (a, b) in enumerate((((rc[0] - h, rc[1] - h), (rc[0] + h, rc[1] - h)), ((rc[0] + h, rc[1] - h), (rc[0] + h, rc[1] + h)),
                                 ((rc[0] + h, rc[1] + h), (rc[0] - h, rc[1] + h)), ((rc[0] - h, rc[1] + h), (rc[0] - h, rc[1] - h)))):
        col_seg('Stone', a, b, L.COURT - 0.1, L.COURT + 0.62, 0.2)
        if k_ == 0:
            # south wall: three gate openings (the regulator sluice boards slide in them), stone piers between, a sill below
            yw = rc[1] - h
            for (xa, xb) in ((rc[0] - h - 0.1, rc[0] - 0.64), (rc[0] - 0.25, rc[0] - 0.17), (rc[0] + 0.17, rc[0] + 0.25), (rc[0] + 0.64, rc[0] + h + 0.1)):
                E.append(kit.stone_block((xb - xa, 0.22, 0.72), rng, bev=0.02, seg=1, chip=0.2).move((xa + xb) / 2, yw, L.COURT - 0.1 + 0.36))
            E.append(kit.stone_block((1.3, 0.24, 0.16), rng, bev=0.02, seg=1).move(rc[0], yw, L.COURT - 0.02))
            continue
        if k_ == 1:
            # east wall: opening for the tailrace (its trough walls run on through it)
            ty = L.TAILRACE['path'][-1][1]
            for (pa, pb) in ((a, (a[0], ty - 0.37)), ((a[0], ty + 0.37), b)):
                E.extend(kit.coursed_wall(pa, pb, L.COURT - 0.1, L.COURT + 0.62, 0.2, 141 + len(E), course=(0.3, 0.4), length=(0.4, 0.7), bev=0.025))
            continue
        E.extend(kit.coursed_wall(a, b, L.COURT - 0.1, L.COURT + 0.62, 0.2, 141 + len(E), course=(0.3, 0.4), length=(0.5, 0.9), bev=0.025))
    E.append(G.box((2 * h - 0.2, 2 * h - 0.2, 0.08), bev=0.0, mat='M_Paving').move(rc[0], rc[1], L.COURT + 0.05))
    # (bản 9b) overflow: a terracotta pipe through the north wall just under the full level pours into a built drain in the
    # yard (the water used to come out of the solid wall onto a grate lying on the earth)
    wz = L.REGULATOR['water'] - 0.03
    E.append(kit.cylinder((rc[0], rc[1] + h - 0.14, wz), (rc[0], rc[1] + h + 0.2, wz), 0.065, 12, 'M_Terracotta'))
    E.append(kit.torus((rc[0], rc[1] + h + 0.2, wz), (0, 1, 0), 0.065, 0.02, seg=14, sides=6, mat='M_Terracotta'))
    E.append(kit.cylinder((rc[0], rc[1] + h + 0.21, wz), (rc[0], rc[1] + h + 0.17, wz), 0.05, 10, 'M_Iron'))
    d = [d_ for d_ in L.DRAIN_PITS if d_['name'] == 'Reg'][0]
    dp, _ = kit.drain_pit(d['c'][0], d['c'][1], d['top'], random.Random(152), half=d['half'], depth=d['depth'], out=d['out'],
                          frame=d['frame'], bars=d['bars'])
    E.extend(dp)
    # tailrace, release troughs (raised)
    E.extend(M.trough_parts(L.TAILRACE['path'], L.TAILRACE['z'], width=0.48, seed=150))
    E.extend(M.trough_parts(L.RELEASE['path'], L.RELEASE['z'], width=0.4, seed=151))
    for path, z in ((L.TAILRACE['path'], L.TAILRACE['z']), (L.RELEASE['path'], L.RELEASE['z'])):
        for i in range(len(path) - 1):
            col_seg('Stone', path[i], path[i + 1], L.COURT, z[0] + 0.12, 0.8)
    return ch


# ============================================================================ MIRROR HALL
def mirror_hall():
    ch = {'ENV_Hall': [], 'ENV_HallRoof': []}
    H = L.HALL
    E = ch['ENV_Hall']
    x0, x1 = H['x']
    y0, y1 = H['y']
    fl = L.HALL_FLOOR
    rng = random.Random(200)
    # floor platform: plinth retaining edge + paving
    E.extend(kit.paving(x0, x1 + 0.3, y0, y1, fl, 201, slab=(0.7, 1.1), missing=0.02))
    col('Stone', ((x0 + x1) / 2, (y0 + y1) / 2, fl - 0.2), (x1 - x0 + 0.6, y1 - y0, 0.4))
    E.extend(kit.coursed_wall((x1 + 0.3, y0 - 0.35), (x1 + 0.3, y1 + 0.35), 0.0, fl - 0.1, 0.4, 202, course=(0.3, 0.35), length=(0.8, 1.4), bev=0.03))
    E.extend(kit.stairs_x(y0 + 1.0, y1 - 1.0, x1 + 0.3 + 0.84, L.COURT, 2, 0.15, 0.42, -1, 203))
    stair_ramp('Stone', y0 + 1.0, y1 - 1.0, x1 + 0.3 + 0.84, L.COURT, 2, 0.15, 0.42, -1, 'x')
    # north & south walls
    top = H['roof'] + 0.05
    hw = L.HALL_WINDOW
    wall_opening(E, (x0, y1 + 0.4), (x1 + 0.45, y1 + 0.4), fl - 0.1, top, 0.8, 204, (hw['x'][0] - x0, hw['x'][1] - x0, hw['z'][0], hw['z'][1]),
                 course=(0.45, 0.62), length=(0.8, 1.5), bev=0.045)
    # window frame: sill, lintel, two bronze bars
    E.append(kit.stone_block((hw['x'][1] - hw['x'][0] + 0.3, 0.95, 0.16), rng, bev=0.03, seg=2).move((hw['x'][0] + hw['x'][1]) / 2, y1 + 0.4, hw['z'][0] - 0.06))
    E.append(kit.stone_block((hw['x'][1] - hw['x'][0] + 0.5, 0.95, 0.28), rng, bev=0.03, seg=2).move((hw['x'][0] + hw['x'][1]) / 2, y1 + 0.4, hw['z'][1] + 0.12))
    wall(E, (x0, y0 - 0.4), (x1 + 0.45, y0 - 0.4), fl - 0.1, top, 0.8, 205, course=(0.45, 0.62), length=(0.8, 1.5), bev=0.045)
    # colonnade on the east side + corner pilasters
    for (cxx, cyy) in H['columns']:
        E.extend(kit.round_column((cxx, cyy, fl), H['roof'] - fl - 0.42, 0.3, 206 + int(cyy * 10)))
        col('Stone', (cxx, cyy, (fl + H['roof']) / 2), (0.62, 0.62, H['roof'] - fl))
    # architrave beam on columns
    E.append(kit.stone_block((0.7, y1 - y0 + 1.6, 0.42), rng, bev=0.04, seg=2).move(x1 + 0.0, (y0 + y1) / 2, H['roof'] - 0.2))
    # roof: timber beams + deck with skylight hole + parapet
    R_ = ch['ENV_HallRoof']
    sk = L.skylight_point()
    h = L.SKYLIGHT_HALF
    for k in range(11):
        yy = y0 + 0.4 + k * (y1 - y0 - 0.8) / 10
        if abs(yy - sk[1]) < h + 0.1 or abs(abs(yy - sk[1]) - (h + 0.14)) < 0.4:     # (one beam sat 6 cm off a skylight trimmer)
            continue
        R_.append(kit.timber((x0 - 0.2, yy, H['roof'] - 0.15), (x1 + 0.2, yy, H['roof'] - 0.15), 0.24, 0.3, 210 + k))
    for yy in (sk[1] - h - 0.14, sk[1] + h + 0.14):
        R_.append(kit.timber((x0 - 0.2, yy, H['roof'] - 0.15), (x1 + 0.2, yy, H['roof'] - 0.15), 0.26, 0.3, 230 + int(yy)))
    for xx in (sk[0] - h - 0.14, sk[0] + h + 0.14):
        R_.append(kit.timber((xx, sk[1] - h - 0.3, H['roof'] - 0.05), (xx, sk[1] + h + 0.3, H['roof'] - 0.05), 0.22, 0.2, 240 + int(xx)))
    zt = H['roof']
    dt = H['roof_t']
    for (ax0, ax1, ay0, ay1) in ((x0 - 0.2, sk[0] - h, y0 - 0.2, y1 + 0.2), (sk[0] + h, x1 + 0.3, y0 - 0.2, y1 + 0.2),
                                 (sk[0] - h, sk[0] + h, y0 - 0.2, sk[1] - h), (sk[0] - h, sk[0] + h, sk[1] + h, y1 + 0.2)):
        if ax1 - ax0 < 0.05 or ay1 - ay0 < 0.05:
            continue
        R_.extend(kit.plank_floor(ax0, ax1, ay0, ay1, zt + 0.06, along='y', seed=250 + int(ax0 * 3)))
        slab = G.box((ax1 - ax0, ay1 - ay0, dt - 0.06), bev=0.01, mat='M_Sandstone').move((ax0 + ax1) / 2, (ay0 + ay1) / 2, zt + 0.06 + (dt - 0.06) / 2)
        R_.append(slab)
    col('Stone', ((x0 + x1) / 2, (y0 + y1) / 2, zt + dt / 2), (x1 - x0 + 0.4, y1 - y0 + 0.4, dt))
    # skylight frame and shutter rails
    for yy in (sk[1] - h - 0.1, sk[1] + h + 0.1):
        R_.append(G.box((2 * h + 2.2, 0.08, 0.08), bev=0.01, mat='M_Bronze').move(sk[0] + 0.9, yy, zt + dt + 0.04))
    # parapet with cornice
    for (a, b) in (((x0 - 0.2, y0 - 0.6), (x1 + 0.45, y0 - 0.6)), ((x1 + 0.45, y1 + 0.6), (x0 - 0.2, y1 + 0.6))):
        R_.extend(kit.coursed_wall(a, b, zt + dt, zt + dt + 0.45, 0.4, 260 + len(R_), course=(0.2, 0.25), length=(0.8, 1.2), bev=0.03))
    R_.append(kit.sweep([(x1 + 0.65, y0 - 0.9, zt + 0.0), (x1 + 0.65, y1 + 0.9, zt + 0.0)], kit.cornice_profile(0.25, 0.32)[::1], cap=True))
    # pent roof (tiles) over the colonnade
    R_.extend(kit.gable_roof(x1 - 1.6, x1 + 1.6, y0 - 0.7, y1 + 0.7, zt + 0.25, zt + 0.95, 0.35, 'y', 270)[1::2])
    # interior lever post for the shutter + rope to the roof
    lv = L.SHUTTER_LEVER
    post = (lv[0] - 0.55, lv[1])
    E.extend(kit.square_pillar(post[0], post[1], fl, fl + 2.2, 0.36, 0.36, 280, plinth=False, capital=False, course=(0.55, 0.75)))
    col('Stone', (post[0], post[1], fl + 1.1), (0.36, 0.36, 2.2))
    rope = [(post[0] + 0.25, post[1], fl + 1.3), (post[0] + 0.2, post[1], H['roof'] - 0.4), (sk[0] + h + 0.3, sk[1], H['roof'] - 0.35)]
    E.append(G.tube(rope, 0.012, sides=5, mat='M_Rope', cap='flat'))
    E.append(kit.torus((post[0] + 0.2, post[1], H['roof'] - 0.4), (0, 1, 0), 0.07, 0.02, seg=14, sides=6, mat='M_Bronze'))
    LIGHTS.append(('L_HallLantern', (x0 + 0.5, y0 + 0.7, fl + 2.3), 'lantern_wall'))
    return ch


# ============================================================================ SANCTUARY
def sanctuary():
    ch = {'ENV_Podium': [], 'ENV_Sanct': [], 'ENV_SanctRoof': [], 'ENV_SanctInt': []}
    S = L.SANCT
    px0, px1 = S['podium_x']
    py0, py1 = S['podium_y']
    rng = random.Random(300)
    Pd = ch['ENV_Podium']
    pt = L.PODIUM
    # podium retaining walls
    for (a, b) in (((px0, py0), (px1, py0)), ((px1, py0), (px1, py1)), ((px0, py1), (px0, py0))):
        Pd.extend(kit.coursed_wall(a, b, 0.0, pt - 0.16, 0.7, 301 + len(Pd), course=(0.38, 0.5), length=(0.9, 1.6), bev=0.045))
        if a[1] == py0 and b[1] == py0:
            # front: behind the stair the coping sits 4 mm low, under the top step's back half (the two tops were one plane)
            coping(Pd, (px0, py0), (-4.0, py0), pt - 0.16, 0.7, 310 + len(Pd), h=0.16, over=0.04)
            coping(Pd, (-4.0, py0), (4.0, py0), pt - 0.164, 0.7, 311 + len(Pd), h=0.16, over=0.04)
            coping(Pd, (4.0, py0), (px1, py0), pt - 0.16, 0.7, 312 + len(Pd), h=0.16, over=0.04)
        else:
            coping(Pd, a, b, pt - 0.16, 0.7, 310 + len(Pd), h=0.16, over=0.04)
        col_seg('Stone', a, b, 0.0, pt, 0.7)
    ah = L.ALTAR['opening']                      # stairwell from the stele room (the altar slab lies over it)
    Pd.extend(kit.paving(px0 + 0.35, px1 - 0.35, py0 + 0.35, py1 - 0.3, pt, 320, slab=(0.8, 1.3), missing=0.01,
                         skip=lambda qx, qy, a, b: qx + a > ah[0] and qx - a < ah[1] and qy + b > ah[2] and qy - b < ah[3]))
    # the thick podium collider leaves out the whole stairwell; exp_zones.cistern() puts a thin ceiling slab there
    col_holes('Stone', px0, px1, py0, py1, pt, 0.8, [L.ALTAR_STAIR_FOOT])
    # front steps
    sy0, sy1 = S['steps_y']
    run = (sy1 - sy0) / S['steps']
    rise = (pt - L.COURT) / S['steps']
    Pd.extend(kit.stairs(-4.0, 4.0, sy0, L.COURT, S['steps'], rise, run, 1, 330))
    stair_ramp('Stone', -4.0, 4.0, sy0, L.COURT, S['steps'], rise, run, 1, 'y', extra=0.2)
    for sx in (-1, 1):
        cheek = kit.coursed_wall((sx * 4.35, sy0), (sx * 4.35, py0), L.COURT, pt + 0.5, 0.7, 340 + sx, course=(0.35, 0.5), length=(0.8, 1.3), bev=0.04)
        Pd.extend(cheek)
        coping(Pd, (sx * 4.35, sy0), (sx * 4.35, py0), pt + 0.5, 0.7, 345 + sx)
        col_seg('Stone', (sx * 4.35, sy0), (sx * 4.35, py0), L.COURT, pt + 0.66, 0.7)
        # brazier plinth stands in FRONT of the cheek wall (it used to sit where the wall begins, so the bowl was buried in it)
        Pd.append(kit.stone_block((0.9, 0.9, 0.5), rng, bev=0.04, seg=2).move(sx * 4.35, sy0 - L.STEP_BRAZIER_DY, L.COURT + 0.25))
        col('Stone', (sx * 4.35, sy0 - L.STEP_BRAZIER_DY, L.COURT + 0.25), (0.94, 0.94, 0.5))
        LIGHTS.append((f'L_SanctBrazier{0 if sx < 0 else 1}', (sx * 4.35, sy0 - L.STEP_BRAZIER_DY, L.COURT + 0.5), 'brazier'))
    # walls
    E = ch['ENV_Sanct']
    wx0, wx1 = S['walls_x']
    wy0, wy1 = S['walls_y']
    t = S['wall_t']
    eave = S['roof_eave']
    dh = S['door_half']

    # the south and north walls run between the east and west walls (all four ran corner to corner, so every corner was built
    # twice and the two sets of stones flickered on the outside faces)
    wall_opening(E, (wx0 + t, wy0 + t / 2), (wx1 - t, wy0 + t / 2), pt, eave, t, 350, (-dh - 0.62 - wx0 - t, dh + 0.62 - wx0 - t, pt, S['door_top'] + 0.8), course=(0.5, 0.7), length=(0.9, 1.7), bev=0.05)
    wy = S['window'][1]
    wall_opening(E, (wx1 - t / 2, wy0), (wx1 - t / 2, wy1), pt, eave, t, 351, (wy - 0.75 - wy0, wy + 0.75 - wy0, pt + 0.74, pt + 2.46),
                 course=(0.5, 0.7), length=(0.9, 1.7), bev=0.05)
    wall(E, (wx1 - t, wy1 - t / 2), (wx0 + t, wy1 - t / 2), pt, eave, t, 352, course=(0.5, 0.7), length=(0.9, 1.7), bev=0.05)
    wall(E, (wx0 + t / 2, wy1), (wx0 + t / 2, wy0), pt, eave, t, 353, course=(0.5, 0.7), length=(0.9, 1.7), bev=0.05)
    # door frame: pilasters + lintel + cornice
    for sx in (-1, 1):
        E.extend(kit.square_pillar(sx * (dh + 0.32), wy0 - 0.05, pt, S['door_top'] + 0.1, 0.6, t + 0.3, 360 + sx, plinth=True, capital=False))
        col('Stone', (sx * (dh + 0.32), wy0 - 0.05, (pt + S['door_top'] + 0.1) / 2), (0.68, t + 0.38, S['door_top'] + 0.1 - pt))
    E.append(kit.stone_block((2 * dh + 1.4, t + 0.4, 0.7), rng, bev=0.05, seg=2).move(0, wy0 + t / 2 - 0.15, S['door_top'] + 0.45))
    u0, v0, u1, v1 = M.carved_cell('aster')
    yk = wy0 + t / 2 - 0.15 - (t + 0.4) / 2 - 0.006
    zc = S['door_top'] + 0.45
    E.append(M.quad((-0.3, yk, zc - 0.3), (0.3, yk, zc - 0.3), (0.3, yk, zc + 0.3), (-0.3, yk, zc + 0.3), [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], 'M_Carved'))
    E.append(kit.sweep([(-dh - 1.0, wy0 - 0.35, S['door_top'] + 0.8), (dh + 1.0, wy0 - 0.35, S['door_top'] + 0.8)], kit.cornice_profile(0.22, 0.3), cap=True))
    E.append(kit.stone_block((2 * dh + 0.2, t + 0.1, 0.12), rng, bev=0.02, seg=2).move(0, wy0 + t / 2, pt - 0.04))
    # window (east) frame stones
    wy = S['window'][1]
    for zz in (pt + 0.85, pt + 2.35):
        E.append(kit.stone_block((t + 0.12, 1.5, 0.22), rng, bev=0.03, seg=2).move(wx1 - t / 2, wy, zz))
    for k in range(4):
        E.append(G.box((0.04, 0.04, 1.4), bev=0.005, mat='M_Iron').move(wx1 - t / 2, wy - 0.45 + k * 0.3, pt + 1.6))
    # eave cornice all around
    E.append(kit.sweep([(wx0 - 0.0, wy0 - 0.0, eave - 0.3), (wx1, wy0, eave - 0.3), (wx1, wy1, eave - 0.3), (wx0, wy1, eave - 0.3)][::-1],
                       kit.cornice_profile(0.32, 0.42), closed=True, cap=False))
    # gable pediments (triangular stone walls) south & north
    Rf = ch['ENV_SanctRoof']
    ridge = S['ridge']
    for yy in (wy0 + t / 2, wy1 - t / 2):
        co = np.array([(wx0 - 0.2, yy - t / 2, eave + 0.1), (wx1 + 0.2, yy - t / 2, eave + 0.1), (0, yy - t / 2, ridge),
                       (wx0 - 0.2, yy + t / 2, eave + 0.1), (wx1 + 0.2, yy + t / 2, eave + 0.1), (0, yy + t / 2, ridge)])
        faces = [(0, 1, 2), (3, 5, 4), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)]
        uv = []
        for f in faces:
            for vi in f:
                uv.append((co[vi][0] * 0.5 + co[vi][1] * 0.5, co[vi][2] * 0.5))
        Rf.append(G.Part(co, faces, uv, 'M_Sandstone', nmode='weighted', sharp=40, wear=0.6))
        u0, v0, u1, v1 = M.carved_cell('sun')
        zc = eave + (ridge - eave) * 0.38
        yf = yy - t / 2 - 0.01 if yy < 15 else yy + t / 2 + 0.01
        q = M.quad((-0.55, yf, zc - 0.55), (0.55, yf, zc - 0.55), (0.55, yf, zc + 0.55), (-0.55, yf, zc + 0.55), [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], 'M_Carved')
        if yy > 15:
            q.flip()
        Rf.append(q)
    Rf.extend(kit.gable_roof(wx0 - 0.1, wx1 + 0.1, wy0 - 0.25, wy1 + 0.25, eave + 0.1, ridge + 0.05, 0.55, 'y', 370, mat='M_RoofSlate'))
    col('Stone', (0, (wy0 + wy1) / 2, eave + 0.6), (wx1 - wx0 + 1.0, wy1 - wy0 + 1.0, 1.2))
    # roof light opening is represented by a beam card (real opening would need a hole in the slab; stylized)
    # (round 5) the shaft of light comes down from the bronze oculus nearest the table (it used to start in the dark under
    # the roof, by the south gable, where there is no opening)
    oc = L.DAWN_FIXED['apertures'][1]
    BEAMS.append(('FX_BeamSanct', (oc[0], oc[1], L.DAWN_Z['aperture'] - 0.05), (L.SANCT['diorama'][0] - 0.2, L.SANCT['diorama'][1] - 0.3, S['diorama_top']), 0.5))
    # interior: columns, diorama table, banners
    I = ch['ENV_SanctInt']
    for (cxx, cyy) in S['columns']:
        I.extend(kit.round_column((cxx, cyy, pt), eave - pt - 0.2, 0.36, 380 + int(cyy * 10 + cxx)))
        col('Stone', (cxx, cyy, (pt + eave) / 2), (0.8, 0.8, eave - pt))
    dx, dy = S['diorama']
    sx_, sy_ = S['diorama_size']
    I.append(kit.stone_block((sx_ + 0.3, sy_ + 0.3, 0.25), rng, bev=0.04, seg=2).move(dx, dy, pt + 0.125))
    I.append(kit.stone_block((sx_, sy_, 0.6), rng, bev=0.04, seg=2).move(dx, dy, pt + 0.25 + 0.3))
    # table top 4 mm below the miniature's base slab (both tops lay in one plane and flickered)
    I.append(kit.stone_block((sx_ + 0.2, sy_ + 0.2, 0.1), rng, bev=0.03, seg=2).move(dx, dy, S['diorama_top'] - 0.054))
    col('Stone', (dx, dy, (pt + S['diorama_top']) / 2), (sx_ + 0.3, sy_ + 0.3, S['diorama_top'] - pt))
    for k, (xx, yy) in enumerate(L.SANCT_BRAZIERS):
        LIGHTS.append((f'L_SanctInt{k}', (xx, yy, pt), 'brazier_floor'))
    return ch


def diorama():
    """Miniature of the site on the sanctuary table (scale 1:22), built from simplified layout data."""
    S = L.SANCT
    dx, dy = S['diorama']
    top = S['diorama_top']
    sc = 1.0 / 22.0
    ox, oy = 2.6, -1.8      # recentring of the site (camp excluded)
    rng = random.Random(400)
    parts = []

    def P(x, y, z=0.0):
        return np.array([dx + (x - ox) * sc, dy + (y - oy) * sc, top + z * sc])

    def box(x0, x1, y0, y1, h, mat='M_Sandstone', z0=0.0):
        b = G.box(((x1 - x0) * sc, (y1 - y0) * sc, h * sc), bev=0.004, mat=mat, rng=rng)
        c = P((x0 + x1) / 2, (y0 + y1) / 2, z0 + h / 2)
        return b.move(*c)

    # (bản 8) painted model, not more ruin: each kind of thing in its own material so the miniature reads at a glance
    # (it was all mossy sandstone, a dark green slab), and the glass pool no longer shares its top face with the pool box
    # (the two flickered white)
    # base terrain slab
    parts.append(box(-21, 34.5, -19, 28.5, 0.6, mat='M_WoodDark', z0=-0.6))
    # walls
    parts.append(box(-20.3, 34, -18.6, -17.4, 4.6, mat='M_Plaster'))
    parts.append(box(-20.3, -19.1, -18.6, 28, 4.6, mat='M_Plaster'))
    parts.append(box(15.9, 16.5, -17.4, 9.2, 3.5, mat='M_Plaster'))
    # terrace block
    parts.append(box(16.5, 34, -17.4, 9.0, 2.5, mat='M_Paving'))
    parts.append(box(20.0, 34, 9.0, 26, 2.5, mat='M_Paving'))
    # hall, sanctuary, workshop
    parts.append(box(-19.1, -9.4, -9.4, 5.4, 5.6, mat='M_Plaster'))
    parts.append(box(-8, 8, 10.5, 27.6, 1.65, mat='M_Paving'))
    parts.append(box(-7, 7, 12, 26.8, 7.8, mat='M_Plaster', z0=1.65))
    rf = G.lathe([(0, 0), (1.0, 0), (0, 1.0)], 4, 'M_RoofTile', nmode='flat', phase=math.pi / 4)
    rf.co[:, 0] *= 7.6 * sc / 1.0 * 0.72
    rf.co[:, 1] *= 15.3 * sc / 1.0 * 0.72
    rf.co[:, 2] *= 2.4 * sc
    rf.move(*P(0, 19.4, 9.45))
    parts.append(rf)
    parts.append(box(9.4, 16.9, 9.2, 20.0, 4.3, mat='M_Wood', z0=0.45))
    # reservoir & cliffs
    parts.append(box(L.RESERVOIR['x'][0], L.RESERVOIR['x'][1], L.RESERVOIR['y'][0], L.RESERVOIR['y'][1], 1.45, mat='M_Paving', z0=2.5))
    parts.append(box(16.5, 34.5, 24.5, 28.5, 7.5, mat='M_Rock', z0=2.5))
    # pool & water lines (bronze inlay strips + glass "water")
    parts.append(box(-4.9, 4.9, -8.5, -1.5, 0.2, mat='M_Paving', z0=0.45))
    parts.append(box(-4.4, 4.4, -8.0, -2.0, 0.12, mat='M_Glass', z0=0.6))      # top 0.72 (pool box top 0.65)
    route = [(28.0, 17.2), (28.0, 13.3), (24.0, 13.3), (21.5, 13.3), (21.5, 11.75), (18.4, 11.75), (18.4, 21.6), (8.75, 21.6), (8.75, -5.0), (4.9, -5.0)]
    zs = [3.7, 3.62, 3.52, 3.42, 3.4, 3.33, 0.85, 0.8, 0.39, 0.37]
    for i in range(len(route) - 1):
        a = P(route[i][0], route[i][1], zs[i] + 0.3)
        b = P(route[i + 1][0], route[i + 1][1], zs[i + 1] + 0.3)
        parts.append(G.tube([a, b], 0.006, sides=6, mat='M_Glass', cap='flat'))
    # wheel
    wc = P(L.WHEEL['x'], L.WHEEL['y'], L.WHEEL['z'])
    parts.append(kit.torus(tuple(wc), (1, 0, 0), L.WHEEL['r'] * sc, 0.004, seg=18, sides=5, mat='M_Bronze'))
    # gate
    parts.append(box(-3.3, 3.3, -19.05, -17.2, 5.5, mat='M_Plaster'))
    # tiny trees (bronze/green) in the garden
    for (x, y) in ((-15, 12), (-12, 20), (-17, 24), (12, -12), (-6, -14), (6, 3)):
        t = G.lathe([(0, 0), (0.5, 0.6), (0.9, 1.6), (0.6, 2.6), (0, 3.0)], 7, 'M_Foliage', nmode='smooth')
        t.co = t.co * sc
        t.move(*P(x, y, 0.45))
        t.uv = t.uv * 0.02 + 0.3
        parts.append(t)
    return parts


# ============================================================================ WORKSHOP
def workshop():
    ch = {'ENV_Workshop': [], 'ENV_WorkshopRoof': []}
    W = L.WORKSHOP
    x0, x1 = W['x']
    y0, y1 = W['y']
    E = ch['ENV_Workshop']
    rng = random.Random(500)
    eave = W['eave']
    # north wall (stone, low) + east wall (stone, full) carrying the gear board
    wall(E, (x0, y1 + 0.3), (x1 + 0.6, y1 + 0.3), 0.0, L.COURT + 1.4, 0.6, 501, course=(0.4, 0.55), length=(0.8, 1.4), bev=0.04)
    coping(E, (x0, y1 + 0.3), (x1 + 0.6, y1 + 0.3), L.COURT + 1.4, 0.6, 502)
    ex = L.GEAR_PLANE_X + 0.75
    wall(E, (ex, y0 - 0.3), (ex, y1 + 0.6), 0.0, eave, 0.6, 503, course=(0.45, 0.6), length=(0.8, 1.5), bev=0.045)
    # gear board + mounted gears are solid (the player used to walk into the gear plane)
    gys = [c[1] for c in L.GEAR_CENTERS]
    gzs = [c[2] for c in L.GEAR_CENTERS]
    by0, by1, bz0, bz1 = min(gys) - 0.75, max(gys) + 0.7, min(gzs) - 0.75, max(gzs) + 0.55
    bx0, bx1 = L.GEAR_PLANE_X - 0.12, ex - 0.3
    col('Stone', ((bx0 + bx1) / 2, (by0 + by1) / 2, (bz0 + bz1) / 2), (bx1 - bx0, by1 - by0, bz1 - bz0))
    # timber frame posts + beams
    posts = [(x0, y0), (x0, (y0 + y1) / 2), (x0, y1), ((x0 + ex) / 2, y0), (ex - 0.45, y0), ((x0 + ex) / 2, y1)]
    for (px, py) in posts:
        E.append(G.box((0.22, 0.22, 0.25), bev=0.03, mat='M_Sandstone', rng=rng).move(px, py, L.COURT + 0.125))
        E.append(kit.timber((px, py, L.COURT + 0.25), (px, py, eave), 0.2, 0.2, 510 + int(px * 7 + py), up=(0, 1, 0)))
        col('Wood', (px, py, (L.COURT + eave) / 2), (0.25, 0.25, eave - L.COURT))
        for s in (-1, 1):
            E.append(kit.timber((px, py + s * 0.05, eave - 0.6), (px, py + s * 0.7, eave - 0.12), 0.12, 0.12, 520 + int(px + py) + s))
    for yy in (y0, y1):
        E.append(kit.timber((x0 - 0.3, yy, eave), (ex + 0.1, yy, eave), 0.24, 0.3, 530 + int(yy)))
    E.append(kit.timber((x0, y0 - 0.2, eave), (x0, y1 + 0.2, eave), 0.24, 0.3, 532))
    for k in range(4):
        xx = x0 + 0.8 + k * (ex - x0 - 1.6) / 3
        E.append(kit.timber((xx, y0 - 0.3, eave + 0.05), (xx, y1 + 0.3, eave + 0.05), 0.18, 0.24, 540 + k))
    # west side: stone half wall + timber plank wall above (the workshop is closed: its door is opened by the counterweight)
    # 8 cm east of the frame line: on it, the wall's west face was the same plane as the release trough's inner kerb face
    wall(E, (x0 + 0.08, y0 - 0.1), (x0 + 0.08, y1 + 0.3), 0.0, L.COURT + 0.9, 0.4, 550, course=(0.4, 0.5), length=(0.7, 1.2), bev=0.035)
    coping(E, (x0 + 0.08, y0 - 0.1), (x0 + 0.08, y1 + 0.3), L.COURT + 0.9, 0.4, 551)
    for (a0, a1) in ((y0, (y0 + y1) / 2), ((y0 + y1) / 2, y1)):
        yy = a0
        while yy < a1 - 0.02:
            ww = min(a1, yy + rng.uniform(0.22, 0.3))
            E.append(G.box((0.05, ww - yy - 0.01, eave - L.COURT - 0.95), bev=0.006, mat='M_Wood', grain=2, rng=rng).move(x0 + 0.06, (yy + ww) / 2, (L.COURT + 0.95 + eave) / 2))
            yy = ww
    col('Wood', (x0, (y0 + y1) / 2, (L.COURT + eave) / 2), (0.45, y1 - y0 + 0.4, eave - L.COURT + 0.4))
    # south side: plank wall with the door opening (door leaf is A_WorkshopDoor)
    wd = L.WORKSHOP_DOOR
    for (a0, a1) in ((x0, wd['x'][0]), (wd['x'][1], ex - 0.3)):
        xx = a0
        while xx < a1 - 0.02:
            ww = min(a1, xx + rng.uniform(0.22, 0.3))
            E.append(G.box((ww - xx - 0.01, 0.05, eave - L.COURT), bev=0.006, mat='M_Wood', grain=2, rng=rng).move((xx + ww) / 2, y0 + 0.08, (L.COURT + eave) / 2))
            xx = ww
        col('Wood', ((a0 + a1) / 2, y0 + 0.08, (L.COURT + eave) / 2), (a1 - a0, 0.2, eave - L.COURT))
    # over-door board exactly as wide as the opening (0.5 wider, its ends lay on the planks beside it in the same plane)
    E.append(G.box((wd['x'][1] - wd['x'][0] - 0.01, 0.05, eave - L.COURT - wd['h'] - 0.05), bev=0.006, mat='M_Wood', grain=0, rng=rng)
             .move((wd['x'][0] + wd['x'][1]) / 2, y0 + 0.08, (L.COURT + wd['h'] + 0.05 + eave) / 2))
    col('Wood', ((wd['x'][0] + wd['x'][1]) / 2, y0 + 0.08, (L.COURT + wd['h'] + 0.05 + eave) / 2), (wd['x'][1] - wd['x'][0] + 0.5, 0.2, eave - L.COURT - wd['h'] - 0.05))
    for xx in (wd['x'][0] - 0.07, wd['x'][1] + 0.07):
        E.append(kit.timber((xx, y0 - 0.02, L.COURT), (xx, y0 - 0.02, L.COURT + wd['h'] + 0.2), 0.14, 0.14, 555 + int(xx * 3), up=(0, 1, 0)))
    E.append(kit.timber((wd['x'][0] - 0.2, y0 - 0.02, L.COURT + wd['h'] + 0.2), (wd['x'][1] + 0.2, y0 - 0.02, L.COURT + wd['h'] + 0.2), 0.16, 0.16, 558))
    # north side above the low stone wall: planks up to the eave
    xx = x0
    while xx < ex - 0.02:
        ww = min(ex, xx + rng.uniform(0.22, 0.3))
        E.append(G.box((ww - xx - 0.01, 0.05, eave - L.COURT - 1.4), bev=0.006, mat='M_Wood', grain=2, rng=rng).move((xx + ww) / 2, y1 + 0.18, (L.COURT + 1.4 + eave) / 2))
        xx = ww
    # roof (terracotta), ridge along x
    ch['ENV_WorkshopRoof'].extend(kit.gable_roof(x0, ex + 0.3, y0, y1 + 0.3, eave + 0.25, W['ridge'], 0.6, 'x', 560))
    col('Wood', ((x0 + ex) / 2, (y0 + y1) / 2, eave + 1.0), (ex - x0 + 1.2, y1 - y0 + 1.2, 0.4))
    LIGHTS.append(('L_WorkshopLantern', ((x0 + ex) / 2, (y0 + y1) / 2, eave - 0.45), 'lantern_hang'))
    LIGHTS.append(('L_WorkshopLantern2', (12.6, 19.0, L.COURT + 0.9 + 0.02), 'lantern'))
    return ch


# ============================================================================ TERRACE / WATERWORKS
def terrace():
    ch = {'ENV_Terrace': [], 'ENV_TerraceWalls': [], 'ENV_Reservoir': [], 'ENV_Channels': [], 'ENV_Pit': []}
    T = L.TERRACE
    E = ch['ENV_TerraceWalls']
    rng = random.Random(600)
    sg = L.SIDE_GATE
    xw = L.COURT_EAST_WALL_X
    # south retaining wall (continuation of precinct line)
    wall(E, (xw + 0.3, L.SOUTH_WALL_Y), (L.PRECINCT_X[1], L.SOUTH_WALL_Y), 0.0, T + 1.0, L.WALL_T, 601, course=(0.42, 0.85), length=(0.7, 2.1), bev=0.065, ruin=0.1)
    coping(E, (xw + 0.3, L.SOUTH_WALL_Y), (L.PRECINCT_X[1], L.SOUTH_WALL_Y), T + 1.0, L.WALL_T, 602)
    # north edge at y=9 (x 16.5..20) and west edge x=20 (y 9..26) — retaining walls with parapet
    wall(E, (xw + 0.35, 9.0), (20.3, 9.0), 0.0, T + 1.0, 0.6, 603, course=(0.45, 0.6), length=(0.8, 1.4), bev=0.045)
    notch_y = 11.75

    def skip_notch(a, b, zb, zt):
        ya, yb = 9.0 + a, 9.0 + b
        return yb > notch_y - 0.55 and ya < notch_y + 0.55 and zt > T + 0.5

    wall(E, (20.3, 9.0), (20.3, 24.0), 0.0, T + 1.0, 0.6, 604, course=(0.45, 0.6), length=(0.8, 1.4), bev=0.045, skip=skip_notch)
    # stair passage from the side gate up to the terrace
    for sy in (-1, 1):
        yy = sg['y'] + sy * (sg['half'] + 0.3)
        wall(E, (xw + 0.35, yy), (sg['stairs_to_x'] + 0.2, yy), 0.0, T + 1.0, 0.5, 610 + sy, course=(0.4, 0.55), length=(0.8, 1.3), bev=0.04)
        coping(E, (xw + 0.35, yy), (sg['stairs_to_x'] + 0.2, yy), T + 1.0, 0.5, 615 + sy)
    # side-gate threshold: courtyard floor level through the wall opening up to the first step (a real sill stone: the
    # opening used to have only the collider, so the floor between the court paving and the first step was a hole)
    sill = kit.stone_block((xw + 0.62 - (xw - 0.5), 2 * sg['half'] + 0.5, 0.5), rng, bev=0.03, seg=2, chip=0.25, mat='M_Paving')
    ch['ENV_Terrace'].append(sill.move(((xw - 0.5) + (xw + 0.62)) / 2, sg['y'], L.COURT - 0.25 + 0.005))
    col('Stone', ((xw - 0.4 + xw + 0.42) / 2, sg['y'], L.COURT / 2), (0.82, 2 * sg['half'] + 0.1, L.COURT))
    n = 14
    rise = (T - L.COURT) / n
    run = (sg['stairs_to_x'] - (xw + 0.4)) / n
    steps = kit.stairs_x(sg['y'] - sg['half'] - 0.05, sg['y'] + sg['half'] + 0.05, xw + 0.4, L.COURT, n, rise, run, 1, 620)
    ch['ENV_Terrace'].extend(steps)
    stair_ramp('Stone', sg['y'] - sg['half'] - 0.05, sg['y'] + sg['half'] + 0.05, xw + 0.4, L.COURT, n, rise, run, 1, 'x', extra=0.1)
    # terrace paving
    def tskip(px, py, hx, hy):
        rects = [(xw + 0.3, sg['stairs_to_x'] + 0.1, sg['y'] - sg['half'] - 0.6, sg['y'] + sg['half'] + 0.6),
                 (L.RESERVOIR['x'][0] - 0.1, L.RESERVOIR['x'][1] + 0.1, L.RESERVOIR['y'][0] - 0.1, 30)]
        for tt in L.TURNTABLES:
            c = tt['c']
            rects.append((c[0] - 1.15, c[0] + 1.15, c[1] - 1.15, c[1] + 1.15))
        sp_ = L.SPLITTER['c']
        rects.append((sp_[0] - 0.75, sp_[0] + 0.75, sp_[1] - 0.75, sp_[1] + 0.75))
        bc_, bh_ = L.BASIN['c'], L.BASIN['half']
        rects.append((bc_[0] - bh_[0] - 0.2, bc_[0] + bh_[0] + 0.2, bc_[1] - bh_[1] - 0.2, bc_[1] + bh_[1] + 0.2))
        return any(px + hx > r[0] and px - hx < r[1] and py + hy > r[2] and py - hy < r[3] for r in rects)

    dcut = [L.DRAIN_RECTS[k_] for k_ in L.DRAINS]
    ch['ENV_Terrace'].extend(kit.paving(xw + 0.35, L.PRECINCT_X[1], L.SOUTH_WALL_Y + 0.6, 9.0, T, 630, skip=tskip, missing=0.025, cut=dcut))
    ch['ENV_Terrace'].extend(kit.paving(20.6, L.PRECINCT_X[1], 9.0, 24.2, T, 631, skip=tskip, missing=0.025, cut=dcut))
    # the strip between the terrace edge and the east cliff (x 34..~35.5) was bare ground with the cliff foot showing: paved
    # as a footpath (narrower worn slabs, run under the cliff face) so it reads as the way round behind the reservoir
    ch['ENV_Terrace'].extend(kit.paving(L.PRECINCT_X[1], L.PRECINCT_X[1] + 2.2, 9.0, 24.2, T, 633, slab=(0.5, 0.8), missing=0.0))
    col('Stone', (L.PRECINCT_X[1] + 1.1, 16.6, T - 0.2), (2.2, 15.2, 0.4))
    # (round 5) marked like a way, not a gap: a kerb along the terrace edge, a dashed bronze centre line and bronze
    # chevrons every 3 m pointing north to where it leads (round behind the reservoir to the walkway by the fall)
    xe = L.PRECINCT_X[1]
    xc = xe + 0.8
    rk = random.Random(634)
    yk = 9.0
    while yk < 24.0:
        ln = min(rk.uniform(0.9, 1.4), 24.1 - yk)
        ch['ENV_Terrace'].append(kit.stone_block((0.22, ln - 0.02, 0.16), rk, bev=0.02, seg=1, chip=0.2).move(xe + 0.13, yk + ln / 2, T + 0.03))
        yk += ln
    yd = 9.4
    while yd < 23.6:
        ch['ENV_Terrace'].append(G.box((0.07, 0.5, 0.014), bev=0.003, mat='M_Bronze').move(xc, yd + 0.25, T + 0.005))
        yd += 0.9
    for yc in np.arange(10.6, 23.0, 3.0):
        for sgn in (-1, 1):
            arm = G.box((0.06, 0.42, 0.014), bev=0.003, mat='M_Bronze')
            arm.rot(G.rz(sgn * math.radians(40)))
            arm.move(xc + sgn * 0.14, yc - 0.16, T + 0.006)
            ch['ENV_Terrace'].append(arm)
    # terrace floor slab, leaving the stair passage open (one slab over it used to cap the stairs at 2.1 m)
    x1 = L.PRECINCT_X[1]
    ps0, ps1 = sg['y'] - sg['half'] - 0.55, sg['y'] + sg['half'] + 0.55
    for (xa, xb, ya, yb) in ((xw, x1, L.SOUTH_WALL_Y, ps0), (xw, x1, ps1, 9.0), (sg['stairs_to_x'], x1, ps0, ps1)):
        col('Stone', ((xa + xb) / 2, (ya + yb) / 2, T - 0.2), (xb - xa, yb - ya, 0.4))
    col('Stone', ((20.3 + L.PRECINCT_X[1]) / 2, 16.6, T - 0.2), (L.PRECINCT_X[1] - 20.3, 15.2, 0.4))
    # reservoir
    Rv = ch['ENV_Reservoir']
    R_ = L.RESERVOIR
    rx0, rx1 = R_['x']
    ry0, ry1 = R_['y']
    sl = L.SLUICE

    def skip_sluice(a, b, zb, zt):
        xa, xb = rx0 + a, rx0 + b
        return xb > sl['x'] - sl['w'] / 2 - 0.02 and xa < sl['x'] + sl['w'] / 2 + 0.02 and zt > R_['water'] - 0.45

    # (bản 8) the south wall is built in three parts so the opening is exactly the F0 trough's own section: full height
    # west and east of the trough's outer walls, and a sill under its floor. Skipping whole wall blocks used to leave a
    # hole up to 1.6 m wide beside the trough, through which a full reservoir would simply have poured out.
    f0 = [c for c in L.CHANNELS if c['id'] == 'F0'][0]
    so = 0.25 + 0.12 + 0.005                                          # trough half width + wall
    sill = f0['z'][0] - 0.18 - 0.12                                   # under the trough's floor block
    ys = ry0 + 0.25
    south = [((rx0, ys), (sl['x'] - so, ys), T, R_['rim'] - 0.16), ((sl['x'] + so, ys), (rx1, ys), T, R_['rim'] - 0.16),
             ((sl['x'] - so, ys), (sl['x'] + so, ys), T, sill)]
    for k_, (pa, pb, z0_, z1_) in enumerate(south):
        Rv.extend(kit.coursed_wall(pa, pb, z0_, z1_, 0.5, 640 + len(Rv), course=(0.35, 0.5) if k_ < 2 else (z1_ - z0_, z1_ - z0_ + 0.01),
                                   length=(0.8, 1.4), bev=0.04))
    coping(Rv, (rx0, ys), (rx1, ys), R_['rim'] - 0.16, 0.5, 650 + len(Rv), h=0.16, over=0.04)
    col_seg('Stone', (rx0, ys), (rx1, ys), T, R_['rim'], 0.5)
    for (a, b, sk_) in (((rx1 - 0.25, ry0), (rx1 - 0.25, ry1), None),
                        ((rx1, ry1 - 0.25), (rx0, ry1 - 0.25), None), ((rx0 + 0.25, ry1), (rx0 + 0.25, ry0), None)):
        Rv.extend(kit.coursed_wall(a, b, T, R_['rim'] - 0.16, 0.5, 640 + len(Rv), course=(0.35, 0.5), length=(0.8, 1.4), bev=0.04, skip=sk_))
        coping(Rv, a, b, R_['rim'] - 0.16, 0.5, 650 + len(Rv), h=0.16, over=0.04)
        col_seg('Stone', a, b, T, R_['rim'], 0.5)
    Rv.append(G.box((rx1 - rx0 - 1.0, ry1 - ry0 - 1.0, 0.1), bev=0.0, mat='M_Paving').move((rx0 + rx1) / 2, (ry0 + ry1) / 2, R_['floor']))
    # steps up to the reservoir rim walkway (south-west corner) for viewing
    for k in range(3):
        Rv.append(kit.stone_block((1.4, 0.5, 0.18 * (k + 1)), rng, bev=0.03, seg=2).move(rx0 + 1.2, ry0 - 0.5 - 0.5 * (2 - k) + 0.5, T + 0.09 * (k + 1)))
    # cliff behind with waterfall lip
    wf = L.WATERFALL
    Rv.append(kit.stone_block((1.6, 1.4, 0.35), rng, bev=0.05, seg=2, mat='M_Rock').move(wf['x'], wf['lip_y'] + 0.55, wf['top'] - 0.1))
    # channels (fixed): F0..F3, decoys D0, D2 with drains
    C = ch['ENV_Channels']

    def pier_base(x, y):
        # no pier inside a turntable's catch basin or in the waterwheel's sweep (round 4: they stood in both)
        for tt in L.TURNTABLES:
            if abs(x - tt['c'][0]) < 1.36 and abs(y - tt['c'][1]) < 1.36:
                return None
        Wh = L.WHEEL
        if abs(x - Wh['x']) < 0.9 and abs(y - Wh['y']) < Wh['r'] + 0.55:
            return None
        return T if x > 20.7 else L.PIT['floor']
    for chn in L.CHANNELS:
        C.extend(M.trough_parts(chn['path'], chn['z'], width=0.5, piers_to=pier_base, seed=660 + len(C),
                                notch=L.SPILL_NOTCH if chn['id'] in L.SPILL_CHANNELS else None))
        if chn['id'] == 'F3':
            # (round 4) F3's last leg runs over the wheel: its pier stands just south of the wheel's sweep, under the corner
            px_, py_ = chn['path'][-2][0], chn['path'][-2][1] - 0.36
            ztop = chn['z'][1] + 0.01 - 0.18 - 0.12
            C.append(kit.stone_block((0.42, 0.42, ztop - L.PIT['floor']), random.Random(669), bev=0.03, seg=1, chip=0.2).move(px_, py_, (ztop + L.PIT['floor']) / 2))
        for i in range(len(chn['path']) - 1):
            col_seg('Stone', chn['path'][i], chn['path'][i + 1], T, chn['z'][0] + 0.15, 0.8)
    # (bản 9b) the decoy channels end over built drains flush with the paving (they were raised boxes of bars over a dark
    # slab 10 cm down, with earth showing between the bars)
    for d in L.DRAIN_PITS:
        if d['name'] in L.DRAINS:
            dp, _ = kit.drain_pit(d['c'][0], d['c'][1], d['top'], random.Random(sum(map(ord, d['name'])) + 700), half=d['half'],
                                  depth=d['depth'], out=d['out'], frame=d['frame'], bars=d['bars'])
            C.extend(dp)
    # engraved route map slab near the valve (hint by observation)
    mp = (25.4, 16.4)
    C.append(kit.stone_block((1.3, 0.9, 0.85), rng, bev=0.04, seg=2).rot(G.rx(0.0)).move(mp[0], mp[1], T + 0.42))
    top = T + 0.86
    C.append(kit.stone_block((1.4, 1.0, 0.08), rng, bev=0.03, seg=2).move(mp[0], mp[1], top))
    s = 0.075
    o = np.array([mp[0] - 0.45, mp[1] - 0.25])

    def mp_(x, y):
        return (o[0] + (x - 20.5) * s, o[1] + (y - 11.0) * s * 1.4)
    route = [(28.0, 17.2), (28.0, 13.3), (24.0, 13.3), (21.5, 13.3), (21.5, 12.3), (18.6, 12.3)]
    # the map sits proud of the stone on a dark iron plate (it was half sunk into the slab top and read as a stray rod):
    # bronze lines for the channel, rings for the turning sections, a little wheel at the end, a basin square at the source
    zl = top + 0.04 + 0.012
    C.append(G.box((1.3, 0.92, 0.012), bev=0.003, mat='M_Iron').move(mp[0], mp[1], top + 0.04 + 0.006))
    pts = [(mp_(x, y)[0], mp_(x, y)[1], zl + 0.012) for x, y in route]
    C.append(G.tube(pts, 0.012, sides=6, mat='M_Bronze', cap='round'))
    for (x, y) in route[1:4]:
        p = mp_(x, y)
        C.append(kit.torus((p[0], p[1], zl + 0.01), (0, 0, 1), 0.035, 0.009, seg=12, sides=5, mat='M_Bronze'))
    src = mp_(28.0, 17.35)
    C.append(G.box((0.16, 0.1, 0.012), bev=0.002, mat='M_Bronze').move(src[0], src[1], zl + 0.006))
    wheel = mp_(18.4, 12.3)
    C.append(kit.torus((wheel[0], wheel[1], zl + 0.065), (1, 0, 0), 0.06, 0.01, seg=14, sides=5, mat='M_Bronze'))
    col('Stone', (mp[0], mp[1], T + 0.45), (1.4, 1.0, 0.9))
    # maintenance shelter base (props placed by dress)
    # wheel pit (court level)
    Pt = ch['ENV_Pit']
    P_ = L.PIT
    for (a, b) in (((P_['x'][0], P_['y'][0]), (P_['x'][1], P_['y'][0])), ((P_['x'][1], P_['y'][1]), (P_['x'][0], P_['y'][1]))):
        col_seg('Stone', a, b, 0.0, P_['wall_top'], 0.3)
        segs = [(a, b)]
        if a[1] == P_['y'][1]:
            # (bản 8) north wall: an opening for the tailrace head (its trough walls run on through it to the inner face)
            tx = L.TAILRACE['path'][0][0]
            segs = [(a, (tx + 0.37, a[1])), ((tx - 0.37, a[1]), b)]
        for (sa, sb) in segs:
            Pt.extend(kit.coursed_wall(sa, sb, 0.0, P_['wall_top'] - 0.14, 0.3, 680 + len(Pt), course=(0.3, 0.4), length=(0.6, 1.0), bev=0.03))
            coping(Pt, sa, sb, P_['wall_top'] - 0.14, 0.3, 690 + len(Pt), h=0.14, over=0.03)
    Pt.append(G.box((P_['x'][1] - P_['x'][0], P_['y'][1] - P_['y'][0], 0.1), bev=0.0, mat='M_Paving').move(sum(P_['x']) / 2, sum(P_['y']) / 2, P_['floor']))
    # axle bearing pier near the terrace wall
    Pt.append(kit.stone_block((0.5, 0.6, L.WHEEL['z'] - 0.1), rng, bev=0.04, seg=2).move(L.WHEEL['axle_to'] - 0.1, L.WHEEL['y'], (L.WHEEL['z'] - 0.1) / 2))
    Pt.append(G.box((0.3, 0.36, 0.2), bev=0.03, mat='M_Bronze').move(L.WHEEL['axle_to'] - 0.1, L.WHEEL['y'], L.WHEEL['z'] - 0.05))
    col('Stone', (L.WHEEL['axle_to'] - 0.1, L.WHEEL['y'], (L.WHEEL['z']) / 2), (0.5, 0.6, L.WHEEL['z']))
    col('Stone', (18.4, 13.0, 1.6), (1.2, 2.8, 3.2))      # the wheel itself blocks walking
    return ch
