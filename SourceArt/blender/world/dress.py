"""dress.py — terrain, underlays, props placement, vegetation, ivy, banners, cliffs, boundary."""
import math, random, sys
import numpy as np
sys.path.insert(0, '/home/claude/work/blender/props')
sys.path.insert(0, '/home/claude/work/blender/world')
sys.path.insert(0, '/home/claude/work/blender/veg')
import propgeo as G
import kit
import layout as L
import mechs as M
import props2 as P2
import props as P0
import zones as Z
from objspec import Spec

TAU = math.tau
CAMP_C = np.array(L.CAMP['clearing_center'])
CAMP_BOUND = [(-14.0, -19.2), (-15.5, -25.0), (-14.5, -34.0), (-9.5, -41.5), (0.0, -44.5), (9.5, -41.5), (14.5, -34.0),
              (15.5, -25.0), (14.0, -19.2)]


# ============================================================================ helpers
def fbm(x, y, seed=0, oct_=4):
    v = 0.0
    a = 1.0
    f = 1.0
    rng = np.random.default_rng(seed)
    ph = rng.uniform(0, 100, (oct_, 4))
    for o in range(oct_):
        v += a * (np.sin(x * f * 0.9 + ph[o, 0]) * np.cos(y * f * 1.1 + ph[o, 1]) + 0.5 * np.sin((x + y) * f * 0.7 + ph[o, 2]))
        a *= 0.5
        f *= 2.03
    return v / 1.6


def dist_to_polyline(px, py, pts):
    pts = np.array(pts, float)
    best = np.full(np.shape(px), 1e9)
    for i in range(len(pts) - 1):
        a, b = pts[i], pts[i + 1]
        ab = b - a
        t = np.clip(((px - a[0]) * ab[0] + (py - a[1]) * ab[1]) / (ab @ ab), 0, 1)
        dx = px - (a[0] + ab[0] * t)
        dy = py - (a[1] + ab[1] * t)
        best = np.minimum(best, np.sqrt(dx * dx + dy * dy))
    return best


def in_precinct(x, y, m=0.0):
    return (x > L.PRECINCT_X[0] - m) & (x < L.PRECINCT_X[1] + 2.0 + m) & (y > L.PRECINCT_Y[0] - m) & (y < L.PRECINCT_Y[1] + 2.0 + m)


def terrain_height(x, y):
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    h = 0.32 * fbm(x / 8.0, y / 8.0, 1) + 0.12 * fbm(x / 2.6, y / 2.6, 2)
    dc = np.hypot(x - CAMP_C[0], y - CAMP_C[1])
    flat = np.clip((dc - 8.0) / 6.0, 0, 1)
    h *= flat
    dp = dist_to_polyline(x, y, L.CAMP['path'])
    h *= np.clip((dp - 1.0) / 2.5, 0, 1) * 0.8 + 0.2 * np.clip(dp / 1.0, 0, 1)
    near_wall = np.clip((L.SOUTH_WALL_Y - 0.6 - y) / 4.0, 0, 1)
    h *= np.where(y < L.SOUTH_WALL_Y + 2, near_wall, 1.0)
    # hills rising away from the site
    d = np.hypot((x - 6.0) / 1.05, (y + 4.0))
    rise = np.clip(d - 42.0, 0, None)
    h += 0.004 * rise ** 1.75
    # plateaus behind north and east cliffs
    # the plateau edge sits INSIDE the cliff mass (cliff fronts at y 28.9 / x 35, ~4.5 m deep) so no grassy step shows in front
    h = np.where((y > L.PRECINCT_Y[1] + 4.0) & (x > L.PRECINCT_X[0] - 2), np.maximum(h, 9.6 + 0.4 * fbm(x / 6, y / 6, 3)), h)
    h = np.where((x > L.PRECINCT_X[1] + 3.5) & (y > L.PRECINCT_Y[0] - 1), np.maximum(h, 9.6 + 0.4 * fbm(x / 6, y / 6, 4)), h)
    # the plateau continues right behind the terrace cliffs (their tops end at y ~28.3): the observatory stands on it
    obs = (y > L.PRECINCT_Y[1] + 0.2) & (x > 19.5) & (x < L.PRECINCT_X[1] + 6.0)
    h = np.where(obs, np.maximum(h, 9.6 + 0.4 * fbm(x / 6, y / 6, 3)), h)
    O = L.OBS
    under = (x > O['x'][0] - 0.6) & (x < O['x'][1] + 0.6) & (y > O['y'][0] - 0.6) & (y < O['y'][1] + 0.6)
    h = np.where(under, np.minimum(h, O['floor'] - 0.7), h)
    # inside the precinct the ground drops out of sight; the step happens under the middle of the walls
    # (walls are founded 0.4 m below ground), so no gap can open at the foot of a wall
    h = np.where(in_precinct(x, y, -0.6) & ~obs, -0.7, h)
    return h


TERRAIN_VIS_HOLES = [(28.2, 32.2, 28.1, 31.9)]          # the observatory stairwell (seen from the platform)


def forest_d(x, y):
    """Signed distance to the walkable forest network (<= 0 on the paths and clearings)."""
    import exp_zones as XZ
    return XZ.forest_walkable(np.asarray(x, float), np.asarray(y, float))


# ============================================================================ terrain
def terrain(tree_pos):
    xs = np.arange(-72.0, 84.01, 1.25)
    ys = np.arange(-90.0, 74.01, 1.25)
    X, Y = np.meshgrid(xs, ys)
    H = terrain_height(X, Y)
    ny, nx = X.shape
    co = np.stack([X, Y, H], -1).reshape(-1, 3)
    faces = []
    for j in range(ny - 1):
        for i in range(nx - 1):
            a = j * nx + i
            # skip quads fully inside the precinct (hidden)
            if H[j, i] < -0.65 and H[j, i + 1] < -0.65 and H[j + 1, i] < -0.65 and H[j + 1, i + 1] < -0.65:
                continue
            mx, my = (X[j, i] + X[j, i + 1]) / 2, (Y[j, i] + Y[j + 1, i]) / 2
            if any(h[0] <= mx <= h[1] and h[2] <= my <= h[3] for h in TERRAIN_VIS_HOLES):
                continue
            faces.append((a, a + 1, a + nx + 1, a + nx))
    # splat weights
    dp = dist_to_polyline(X, Y, L.CAMP['path']).reshape(-1)
    dirt = np.clip(1.6 - dp, 0, 1) ** 0.8
    dc = np.hypot(X - CAMP_C[0], Y - CAMP_C[1]).reshape(-1)
    dirt = np.maximum(dirt, np.clip((6.5 - dc) / 3.0, 0, 1) * (0.55 + 0.45 * np.clip(fbm(X / 2, Y / 2, 9).reshape(-1), 0, 1)))
    # forest trails: trodden dirt in the middle fading into leaf litter at the edges
    fx0, fx1, fy0, fy1 = L.FOREST_REGION
    inreg = ((X > fx0 - 2) & (X < fx1 + 2) & (Y > fy0 - 2) & (Y < fy1 + 2)).reshape(-1)
    fd = np.full(len(co), 9.0)
    fd[inreg] = forest_d(X.reshape(-1)[inreg], Y.reshape(-1)[inreg])
    dirt = np.maximum(dirt, np.clip(-fd / 1.1, 0, 1) * (0.6 + 0.4 * np.clip(fbm(X / 1.5, Y / 1.5, 10).reshape(-1), 0, 1)))
    lit = np.zeros(len(co))
    if len(tree_pos):
        tp = np.array(tree_pos)
        for (tx, ty) in tp:
            d = np.hypot(co[:, 0] - tx, co[:, 1] - ty)
            lit = np.maximum(lit, np.clip((4.0 - d) / 2.5, 0, 1))
    lit = np.clip(lit * (0.7 + 0.3 * fbm(X / 3, Y / 3, 7).reshape(-1)), 0, 1)
    lit *= np.clip((dc - 10.0) / 4.0, 0, 1)
    far = np.clip((np.hypot(co[:, 0] - 6, co[:, 1] + 4) - 40) / 15, 0, 1)
    lit = np.maximum(lit, far * 0.6)
    near_wall = np.clip(1.0 - np.abs(co[:, 1] - (L.SOUTH_WALL_Y - 1.0)) / 1.6, 0, 1) * (np.abs(co[:, 0]) > 3.5)
    lit = np.maximum(lit, near_wall * 0.5)
    col = np.stack([np.ones(len(co)), dirt, lit * (1 - dirt), np.zeros(len(co))], 1)
    uv_v = co[:, :2]
    uv = []
    lv = []
    for f in faces:
        for vi in f:
            uv.append(uv_v[vi])
            lv.append(vi)
    p = G.Part(co, faces, uv, 'M_Ground', nmode='smooth', wear=0, ao=False)
    p.ground_col = col
    return p


def underlay(x0, x1, y0, y1, z, seed, litter=0.3, mud=0.0, step=1.0, holes=()):
    xs = np.arange(x0, x1 + 1e-3, step)
    ys = np.arange(y0, y1 + 1e-3, step)
    if xs[-1] < x1 - 1e-3:
        xs = np.append(xs, x1)
    if ys[-1] < y1 - 1e-3:
        ys = np.append(ys, y1)
    # grid lines on every hole edge, so a hole is cut exactly (a coarse grid used to widen holes by up to one cell)
    for h in holes:
        xs = np.append(xs, [v for v in (h[0], h[1]) if x0 < v < x1])
        ys = np.append(ys, [v for v in (h[2], h[3]) if y0 < v < y1])
    xs = np.unique(np.round(xs, 4))
    ys = np.unique(np.round(ys, 4))
    X, Y = np.meshgrid(xs, ys)
    ny, nx = X.shape
    co = np.stack([X, Y, np.full_like(X, z)], -1).reshape(-1, 3)
    faces = []
    for j in range(ny - 1):
        for i in range(nx - 1):
            cxq = (X[j, i] + X[j, i + 1]) / 2
            cyq = (Y[j, i] + Y[j + 1, i]) / 2
            if any(h[0] <= cxq <= h[1] and h[2] <= cyq <= h[3] for h in holes):
                continue
            faces.append((j * nx + i, j * nx + i + 1, (j + 1) * nx + i + 1, (j + 1) * nx + i))
    n = fbm(X / 2.5, Y / 2.5, seed).reshape(-1)
    col = np.stack([np.full(len(co), 0.55), np.clip(0.3 + 0.4 * n, 0, 1) * 0.6, np.full(len(co), litter), np.full(len(co), mud)], 1)
    uv = [co[vi][:2] for f in faces for vi in f]
    p = G.Part(co, faces, uv, 'M_Ground', nmode='flat', wear=0, ao=False)
    p.ground_col = col
    return p


def underlays():
    parts = []
    P_ = L.POOL
    pool_hole = (P_['center'][0] - P_['half'][0] - 0.3, P_['center'][0] + P_['half'][0] + 0.3, P_['center'][1] - P_['half'][1] - 0.3, P_['center'][1] + P_['half'][1] + 0.3)
    rx = L.RILL['path'][0][0]
    # holes only as wide as the rill bed: the kerbs (0.21-0.37 m off the axis) sit on the ground layer, so there is no strip
    # of nothing beside them any more (the old 0.5 m holes showed the sky through every missing paving slab next to the rill)
    rw = L.RILL['width'] / 2 + 0.04
    rill_holes = ((rx - rw, rx + rw, -5.0 - rw, 10.0), (P_['center'][0] + P_['half'][0], rx + rw, -5.0 - rw, -5.0 + rw))
    parts.append(underlay(L.WEST_WALL_X + 0.5, L.COURT_EAST_WALL_X - 0.3, L.SOUTH_WALL_Y + 0.5, L.PRECINCT_Y[1] + 1.2, L.COURT - 0.09, 1, litter=0.25, step=0.5,
                          holes=(pool_hole,) + rill_holes + tuple(L.FLOOR_HOLES) + tuple(L.WELL_RECTS) + (L.ALTAR_STAIR_FOOT,) + (L.DRAIN_RECTS['Reg'],)))
    # east of the first sheet only: it started at the podium (x 8), so both sheets lay in the same plane over the whole workshop
    # and z-fought (the workshop floor flickered / rendered black)
    parts.append(underlay(L.COURT_EAST_WALL_X - 0.3, 20.0, L.WORKSHOP['y'][0], L.PRECINCT_Y[1] + 1.2, L.COURT - 0.09, 2, litter=0.4, step=0.5,
                          holes=((L.PIT['x'][0], L.PIT['x'][1], L.PIT['y'][0], L.PIT['y'][1]),) + rill_holes))
    parts.append(underlay(L.HALL['x'][0], L.HALL['x'][1] + 0.3, L.HALL['y'][0], L.HALL['y'][1], L.HALL_FLOOR - 0.09, 3, litter=0.5, step=2.0))
    # ground strip along the foot of the terrace cliffs (north of the reservoir): the terrace floor used to stop short of the
    # cliff and the sky showed through the gap
    R_ = L.RESERVOIR
    parts.append(underlay(20.3, L.PRECINCT_X[1] + 1.2, 23.6, 26.4, L.TERRACE - 0.06, 7, litter=0.35, step=0.5,
                          holes=((R_['x'][0] + 0.2, R_['x'][1] - 0.2, R_['y'][0], R_['y'][1] - 0.2),)))
    # under the observatory platform: paving stones touching the stair hole are left out, and between them and the ring wall round
    # the shaft the sky showed through (the platform stands on air above the cliff). The hole is 1.4 m square: its corners
    # meet the ring wall's outer face (r 1.95), its sides stop 5 cm inside the shaft wall's top
    O_, sp_ = L.OBS, L.OBS_SPIRAL
    sx_, sy_ = sp_['c']
    parts.append(underlay(O_['x'][0], O_['x'][1], O_['y'][0], O_['y'][1], O_['floor'] - 0.09, 9, litter=0.4, step=0.5,
                          holes=((sx_ - 1.4, sx_ + 1.4, sy_ - 1.4, sy_ + 1.4),)))
    # under the alcove behind the fall and the foot of the observatory stair (their paving has gaps too)
    parts.append(underlay(27.6, 32.8, 26.4, 31.7, L.TERRACE - 0.06, 8, litter=0.5, step=0.5))
    parts.append(underlay(L.SANCT['podium_x'][0] + 0.3, L.SANCT['podium_x'][1] - 0.3, L.SANCT['podium_y'][0] + 0.3, L.SANCT['podium_y'][1] - 0.3, L.PODIUM - 0.09, 4, litter=0.5, step=0.5,
                          holes=(L.ALTAR['opening'],)))
    # earth under the cistern floors (missing flagstones show soil, the collapsed chamber is mostly mud)
    C = L.CISTERN
    for k, (nm, r_) in enumerate(sorted(L.CHAMBERS.items())):
        parts.append(underlay(r_['x'][0], r_['x'][1], r_['y'][0], r_['y'][1], C['floor'] - 0.1, 40 + k, litter=0.15, mud=0.9 if nm == 'DC' else 0.4, step=1.0))
    for k, (nm, r_) in enumerate(sorted(L.CORRIDORS.items())):
        z = C['corridor_floor'] if nm in ('A', 'B', 'C') else C['floor']
        parts.append(underlay(r_['x'][0], r_['x'][1], r_['y'][0], r_['y'][1], z - 0.1, 50 + k, litter=0.1, mud=0.7, step=1.0))
    # terrace ground, leaving the stair passage from the side gate open (a ground sheet at terrace height used to cover
    # the 14 steps: from the terrace the passage read as a flat lawn between low walls)
    sg = L.SIDE_GATE
    ps0, ps1 = sg['y'] - sg['half'] - 0.55, sg['y'] + sg['half'] + 0.55
    tx0, tx1 = L.COURT_EAST_WALL_X + 0.3, L.PRECINCT_X[1] + 1.3
    for k, (xa, xb, ya, yb) in enumerate(((tx0, tx1, L.SOUTH_WALL_Y + 0.5, ps0), (tx0, tx1, ps1, 9.0), (sg['stairs_to_x'] + 0.1, tx1, ps0, ps1))):
        parts.append(underlay(xa, xb, ya, yb, L.TERRACE - 0.09, 5 + 10 * k, litter=0.2, step=2.0, holes=tuple(L.DRAIN_RECTS.values())))
    parts.append(underlay(20.4, L.PRECINCT_X[1] + 1.3, 9.0, 23.6, L.TERRACE - 0.09, 6, litter=0.2, step=2.0, holes=tuple(L.DRAIN_RECTS.values())))   # the cliff-foot strip takes over at 23.6
    P = L.POOL
    cx, cy = P['center']
    # open over the hatch: the mud sheet ran across the stairwell mouth, so the opened hatch showed a floor of mud
    ph = L.POOL_HATCH
    parts.append(underlay(cx - P['half'][0], cx + P['half'][0], cy - P['half'][1], cy + P['half'][1], P['floor'] - 0.09, 7, litter=0.1, mud=0.9, step=1.0,
                          holes=((ph['x'][0], ph['x'][1], ph['y'][0], ph['y'][1]),
                                 L.DRAIN_RECTS['Sump'])))
    parts.append(underlay(L.PIT['x'][0], L.PIT['x'][1], L.PIT['y'][0], L.PIT['y'][1], L.PIT['floor'] - 0.02, 8, litter=0.0, mud=1.0, step=1.0))
    # walkable floor under the court-level underlays: the terrain is cut inside the precinct, so every visible court-level
    # floor needs a collider (the workshop interior and the strip in front of it had none: the player fell through)
    pool_in = (cx - P['half'][0], cx + P['half'][0], cy - P['half'][1], cy + P['half'][1])
    floor_slabs(L.WEST_WALL_X + 0.3, L.COURT_EAST_WALL_X, L.SOUTH_WALL_Y + 0.4, L.PRECINCT_Y[1] - 0.2, L.COURT, holes=(pool_in,) + tuple(L.FLOOR_HOLES) + tuple(L.WELL_RECTS) + (L.ALTAR_STAIR_FOOT,))
    pit = (L.PIT['x'][0], L.PIT['x'][1], L.PIT['y'][0], L.PIT['y'][1])
    floor_slabs(L.COURT_EAST_WALL_X, 20.3, 9.0, L.PRECINCT_Y[1] - 0.2, L.COURT, holes=(pit,))
    floor_slabs(*pit, L.PIT['floor'])
    # strips between the paving edges and the cliff fronts (the terrain is cut there; they were holes to fall through)
    floor_slabs(L.WEST_WALL_X - 0.6, 19.9, L.PRECINCT_Y[1] - 0.4, L.PRECINCT_Y[1] + 1.3, L.COURT)
    floor_slabs(20.3, L.PRECINCT_X[1] + 1.4, 24.0, 25.3, L.TERRACE)
    floor_slabs(L.PRECINCT_X[1] - 0.2, L.PRECINCT_X[1] + 1.4, L.SOUTH_WALL_Y, 25.3, L.TERRACE)
    return parts


def floor_slabs(x0, x1, y0, y1, top, holes=(), thick=0.4):
    """Box colliders covering the rectangle minus the hole rectangles (grid split on the hole edges, merged in rows)."""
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
                Z.col('Stone', ((run[0] + run[1]) / 2, my, top - thick / 2), (run[1] - run[0], yb - ya, thick))
                run = None
        if run:
            Z.col('Stone', ((run[0] + run[1]) / 2, (ya + yb) / 2, top - thick / 2), (run[1] - run[0], yb - ya, thick))


# ============================================================================ props
PLACED = []      # (local bbox min, max, yaw, pos) of every prop placed with place(); see prop_colliders()


def place(parts, yaw, pos):
    co = np.concatenate([p.co for p in parts]) if parts else np.zeros((1, 3))
    PLACED.append((co.min(0), co.max(0), yaw, tuple(pos)))
    return P2.xform(parts, yaw, pos)


FLOORS = (0.0, L.COURT, L.HALL_FLOOR, L.PODIUM, L.TERRACE)


def prop_colliders(first):
    """Box colliders for every grounded prop placed since index `first` that the player could otherwise walk
    through (pots, stools, sacks, benches...). Skips small/low things (step over), large open structures (awnings,
    handled by hand), anything not standing on a floor, and props already covered by a hand-made collider."""
    existing = [(c, s_, yaw) for (_, c, s_, yaw, _) in Z.COLS]
    made = 0
    for (lo, hi, yaw, pos) in PLACED[first:]:
        size = hi - lo
        if lo[2] > 0.06 or size[2] < 0.36 or size[0] * size[1] > 2.6 or size[0] * size[1] < 0.02:
            continue
        if not any(abs(pos[2] - f) < 0.12 for f in FLOORS) and abs(pos[2]) > 0.35:
            continue
        a = math.radians(yaw)
        cl = (lo + hi) / 2
        cx = pos[0] + cl[0] * math.cos(a) - cl[1] * math.sin(a)
        cy = pos[1] + cl[0] * math.sin(a) + cl[1] * math.cos(a)
        r = 0.5 * max(size[0], size[1])
        covered = False
        for (c, s_, y_) in existing:
            # prop centre inside an existing (yawed) box that reaches above the prop's knees -> already solid
            b = math.radians(y_)
            dx, dy = cx - c[0], cy - c[1]
            u = dx * math.cos(b) + dy * math.sin(b)
            v = -dx * math.sin(b) + dy * math.cos(b)
            if abs(u) <= s_[0] / 2 + 0.05 and abs(v) <= s_[1] / 2 + 0.05 and c[2] + s_[2] / 2 > pos[2] + 0.3 \
                    and c[2] - s_[2] / 2 < pos[2] + 0.5:
                covered = True
                break
        if covered or r < 0.08:
            continue
        h = min(size[2], 2.0)
        Z.col('Wood', (cx, cy, pos[2] + h / 2), (size[0] * 0.92, size[1] * 0.92, h), yaw)
        made += 1
    return made


def mechanism_colliders():
    """Solid stone/bronze bodies of the puzzle mechanisms (their interactable triggers stay in front of these)."""
    for c in (L.M1, L.M2):                                  # mirror pedestals + mirror (the third, outside, is exp_mechs')
        h = L.MIRROR_Z + 0.35 - L.HALL_FLOOR
        Z.col('Stone', (c[0], c[1], L.HALL_FLOOR + h / 2), (1.0, 1.0, h))
    r = L.RECEIVER                                          # sun stele on the north wall
    Z.col('Stone', (r[0], r[1] + 0.2, L.HALL_FLOOR + 1.3), (1.42, 0.42, 2.6))
    wx = L.SANCT['walls_x'][1] - L.SANCT['wall_t']
    for v in L.FINAL_VALVES:                                # three main valve pedestals + wheels + linkage rods to the wall
        Z.col('Stone', (v[0] - 0.15, v[1], L.PODIUM + 0.92), (1.04, 0.9, 1.84))
        Z.col('Wood', ((v[0] + wx) / 2, v[1], L.PODIUM + 1.27), (wx - v[0] + 0.1, 0.2, 0.2))
    px, py = L.VALVE['x'], L.VALVE['y']                     # terrace valve pedestal + handwheel
    hv = L.VALVE['wheel_z'] + 0.36 - L.TERRACE
    Z.col('Stone', (px, py - 0.2, L.TERRACE + hv / 2), (0.72, 1.0, hv))
    for tt in L.TURNTABLES:                                 # catch basin + rotor block
        h = tt['water'] + 0.1 - L.TERRACE
        Z.col('Stone', (tt['c'][0], tt['c'][1], L.TERRACE + h / 2), (2.3, 2.3, h))
    ls = L.LINE_SHAFT                                       # shaft at chest height in front of the sanctuary
    x0, x1 = ls['x_to'] - 0.05, L.SANCT['podium_x'][1] + 0.1
    Z.col('Wood', ((x0 + x1) / 2, ls['y'], ls['z']), (x1 - x0, 0.26, 0.26))
    lb = L.LOCK_BAR                                         # (round 5) the right-angle gearbox at the shaft's end
    Z.col('Wood', ((lb['pivot'][0] - 0.2 + ls['x_to'] + 0.04) / 2, (lb['pivot'][1] + L.SANCT['walls_y'][0]) / 2, ls['z']),
          (ls['x_to'] + 0.24 - lb['pivot'][0], L.SANCT['walls_y'][0] - lb['pivot'][1], 0.4))


def table_local(yaw, origin, lx, ly, z):
    a = math.radians(yaw)
    return (origin[0] + lx * math.cos(a) - ly * math.sin(a), origin[1] + lx * math.sin(a) + ly * math.cos(a), z)


def hang_banner(cell, width, length, face, yaw, top_z, standoff=0.17):
    """Banner on forged brackets. face = (x, y) of the wall surface behind the banner (its most protruding stone,
    measured from the built geometry); yaw = place() rotation that turns the cloth to face away from that wall."""
    a = math.radians(yaw)
    ox = face[0] + standoff * math.sin(a)
    oy = face[1] - standoff * math.cos(a)
    return place(P2.banner(cell, width, length, standoff=standoff), yaw, (ox, oy, top_z))


def awning_cols(pos, yaw, w, d, h):
    """Colliders for the four posts of P2.awning(w, d, h) placed at pos with yaw (degrees). The canvas roof gets no
    collider: a roof slab at 1.2-1.4 m used to cut through the player's capsule and block the space under the awning."""
    a = math.radians(yaw)
    for sx in (-1, 1):
        for sy in (-1, 1):
            lx, ly = sx * w / 2, sy * d / 2
            x = pos[0] + lx * math.cos(a) - ly * math.sin(a)
            y = pos[1] + lx * math.sin(a) + ly * math.cos(a)
            Z.col('Wood', (x, y, pos[2] + h / 2), (0.16, 0.16, h), yaw)


def props_static():
    """Returns dict chunk->parts and list of item Specs, light list."""
    first_placed = len(PLACED)
    ch = {'PROP_Camp': [], 'PROP_Gate': [], 'PROP_Court': [], 'PROP_Hall': [], 'PROP_Workshop': [], 'PROP_Terrace': [], 'PROP_Sanct': []}
    items = []
    flames = []
    # ---------------- camp
    C = ch['PROP_Camp']
    ax, ay, _ = L.CAMP['awning']
    ayaw = 45.0
    C += place(P2.awning(3), ayaw, (ax, ay, 0))
    awning_cols((ax, ay, 0), ayaw, 3.0, 2.5, 2.4)    # posts only: the canvas is overhead, the table stays reachable
    tx, ty = ax + 0.15, ay + 0.1
    C += place(P2.prop_parts(P0.camp_table, length=1.8, depth=0.9, height=0.78, seed=11), ayaw, (tx, ty, 0))
    Z.col('Wood', (tx, ty, 0.39), (1.8, 0.9, 0.78), ayaw)
    C += place(P2.prop_parts(P0.stool, seed=12), ayaw + 10, table_local(ayaw, (tx, ty), 0.3, -0.85, 0))
    tz = 0.78
    j = table_local(ayaw, (tx, ty), -0.45, 0.05, tz)
    items.append(Spec('I_Journal', place(M.journal_item(), ayaw + 8, j), pivot=j))
    f = table_local(ayaw, (tx, ty), 0.42, -0.12, tz)
    items.append(Spec('I_Flashlight', place(M.flashlight_item(), ayaw - 25, f), pivot=f))
    C += place(P2.map_sheet(), ayaw + 3, table_local(ayaw, (tx, ty), 0.0, 0.2, tz))
    lan, fl, lo = P2.lantern(1)
    lp = table_local(ayaw, (tx, ty), 0.72, 0.25, tz)
    C += place(lan, 0, lp)
    flames.append(('L_CampLantern', place(fl, 0, lp), (lp[0], lp[1], lp[2] + lo[2]), 'lantern'))
    C += place(P2.cloth_sheet(16, 0.5, 0.4, 0.0), ayaw, table_local(ayaw, (tx, ty), -0.1, -0.2, tz))
    # tent and camp clutter
    tpos = L.CAMP['tent']
    C += place(P2.tent(2), tpos[2], (tpos[0], tpos[1], 0))
    Z.col('Wood', (tpos[0], tpos[1], 1.0), (3.4, 2.7, 2.0), tpos[2])
    for k, (x, y, yaw) in enumerate(L.CAMP['crates']):
        fn = P0.crate_large if k % 2 == 0 else P0.crate_small
        C += place(P2.prop_parts(fn, seed=21 + k), yaw, (x, y, 0))
        Z.col('Wood', (x, y, 0.3), (0.85, 0.65, 0.6), yaw)
    C += place(P2.prop_parts(P0.crate_small, seed=40), 20, (L.CAMP['crates'][0][0] + 0.05, L.CAMP['crates'][0][1] + 0.05, 0.62))
    for k, (x, y) in enumerate(L.CAMP['barrels']):
        C += place(P2.barrel(4 + k), k * 40, (x, y, 0))
        Z.col('Wood', (x, y, 0.42), (0.6, 0.6, 0.85))
    fx, fy = L.CAMP['firepit']
    C += place(P2.firepit(7), 0, (fx, fy, 0))
    for k in range(3):
        a = TAU * k / 3 + 0.5
        C += place(P2.prop_parts(P0.stool, seed=60 + k), math.degrees(a), (fx + math.cos(a) * 1.3, fy + math.sin(a) * 1.3, 0))
    C += place(P2.bedroll(8), tpos[2], (tpos[0] + 0.45, tpos[1] + 0.12, 0.02))   # inside, near the opening
    C += place(P2.sack(6), 0, (-6.9, -26.7, 0))
    C += place(P2.rope_coil(9), 0, (-6.2, -27.9, 0))
    C += place(P2.bucket(10), 0, (fx + 1.6, fy - 0.8, 0))
    # note desk (crate desk) with Note0 + lantern on a post
    dx_, dy_, dyaw = L.CAMP['desk']
    C += place(P2.prop_parts(P0.crate_large, seed=70), dyaw, (dx_, dy_, 0))
    Z.col('Wood', (dx_, dy_, 0.3), (0.85, 0.65, 0.62), dyaw)
    items.append(Spec('I_Note0', place(M.note_item('note_1', 1), dyaw + 12, (dx_, dy_, 0.645)), pivot=(dx_, dy_, 0.645)))
    C += place(P2.pot('small', 5), 0, (dx_ + 0.6, dy_ + 0.3, 0))
    post = (dx_ + 0.9, dy_ - 0.5)
    C.append(kit.timber((post[0], post[1], 0), (post[0], post[1], 1.9), 0.09, 0.09, 80, up=(0, 1, 0)))
    C.append(kit.timber((post[0], post[1], 1.85), (post[0] + 0.35, post[1], 1.85), 0.06, 0.06, 81))
    lan, fl, lo = P2.lantern(2)
    lp = (post[0] + 0.32, post[1], 1.45)
    C += place(lan, 0, lp)
    flames.append(('L_CampPostLantern', place(fl, 0, lp), (lp[0], lp[1], lp[2] + lo[2]), 'lantern'))
    Z.col('Wood', (post[0], post[1], 0.95), (0.15, 0.15, 1.9))
    # ---------------- gate area
    Gt = ch['PROP_Gate']
    dp = L.GATE['disc_pedestal']
    rng = random.Random(900)
    Gt.append(kit.stone_block((0.72, 0.72, 0.86), rng, bev=0.05, seg=2, chip=0.4).move(dp[0], dp[1], 0.43))
    Gt.append(kit.stone_block((0.86, 0.86, 0.1), rng, bev=0.03, seg=2, chip=0.3).move(dp[0], dp[1], 0.91))
    Z.col('Stone', (dp[0], dp[1], 0.48), (0.86, 0.86, 0.96))
    items.append(Spec('I_Disc', place(M.disc_item(), 18, (dp[0], dp[1], 0.96 + 0.02)), pivot=(dp[0], dp[1], 0.98)))
    for sx in (-1, 1):
        x = sx * 2.45
        Gt += hang_banner(0 if sx < 0 else 1, 0.9, 2.6, (x, L.SOUTH_WALL_Y - L.WALL_T / 2 - L.GATE['pylon_proj'] - 0.005), 0, 4.9)
        # lantern posts flanking the steps
        px, py = sx * 3.15, -20.65
        Gt.append(kit.timber((px, py, 0), (px, py, 1.35), 0.1, 0.1, 90 + sx, up=(0, 1, 0)))
        Gt.append(G.box((0.22, 0.22, 0.05), bev=0.01, mat='M_Bronze').move(px, py, 1.37))
        lan, fl, lo = P2.lantern(3 + sx)
        Gt += place(lan, 0, (px, py, 1.39))
        flames.append((f'L_GateLantern{0 if sx < 0 else 1}', place(fl, 0, (px, py, 1.39)), (px, py, 1.39 + lo[2]), 'lantern'))
        Z.col('Wood', (px, py, 0.7), (0.15, 0.15, 1.4))
    Gt += place(P2.pot('amphora', 5), 30, (-3.6, -19.4, 0))
    Gt += place(P2.pot('round', 6), 0, (3.7, -19.5, 0))
    # ---------------- courtyard
    Ct = ch['PROP_Court']
    planters = [(-7.2, -13.2), (7.2, -13.2), (-7.0, 4.6), (7.0, 3.6)]
    for k, (x, y) in enumerate(planters):
        pp, soil = P2.planter(21 + k, 1.7, 0.55)
        Ct += place(pp, 0, (x, y, L.COURT))
        Ct += place([soil], 0, (x, y, L.COURT))
        Z.col('Stone', (x, y, L.COURT + 0.28), (1.7, 1.7, 0.56))
    for k, (x, y, yaw) in enumerate(((-6.2, -5.0, 90), (6.2, -9.3, 90), (-3.0, 1.0, 0), (11.0, -12.0, 90))):
        Ct += place(P2.stone_bench(30 + k), yaw, (x, y, L.COURT))
        Z.col('Stone', (x, y, L.COURT + 0.25), (1.6, 0.45, 0.5), yaw)
    for (x, y, kind) in ((-5.2, -1.6, 'amphora'), (5.3, -8.6, 'round'), (-8.6, -16.4, 'tall'), (14.9, -16.6, 'round'), (-8.9, 6.8, 'small'),
                         (5.8, 6.8, 'amphora'), (12.0, 8.4, 'round')):
        Ct += place(P2.pot(kind, int(x * 10)), x * 13, (x, y, L.COURT))
    # a small survey stall in the south-east corner of the courtyard (awning, crates, barrel) — like the concept frames
    sx_, sy_ = 12.6, -15.4
    Ct += place(P2.awning(31, w=2.8, d=2.2, h=2.3), 0, (sx_, sy_, L.COURT))
    awning_cols((sx_, sy_, L.COURT), 0, 2.8, 2.2, 2.3)
    for k, (dx, dy, yaw) in enumerate(((-0.7, 0.3, 8), (0.55, 0.45, -12), (0.1, -0.5, 30))):
        fn = P0.crate_large if k != 1 else P0.crate_small
        Ct += place(P2.prop_parts(fn, seed=90 + k), yaw, (sx_ + dx, sy_ + dy, L.COURT))
        Z.col('Wood', (sx_ + dx, sy_ + dy, L.COURT + 0.3), (0.85, 0.65, 0.6), yaw)
    Ct += place(P2.barrel(93), 10, (sx_ + 1.5, sy_ - 0.6, L.COURT))
    Z.col('Wood', (sx_ + 1.5, sy_ - 0.6, L.COURT + 0.42), (0.6, 0.6, 0.85))
    Ct += place(P2.sack(94), 30, (sx_ - 1.4, sy_ - 0.4, L.COURT))
    Ct += place(P2.cloth_sheet(95, 0.8, 0.6, 0.15), 15, (sx_ - 0.7, sy_ + 0.3, L.COURT + 0.62))
    # clusters of terracotta pots along the walls and steps (some planted, see undergrowth())
    for (x, y, kind) in COURT_POTS:
        Ct += place(P2.pot(kind, int(abs(x * 17 + y * 3))), x * 11 + y, (x, y, L.COURT))
    # broken column drums lying in the west garden
    for k, (x, y, yaw) in enumerate(L.GARDEN_DRUMS):
        dr = G.lathe([(0, 0), (0.33, 0), (0.33, 0.62), (0, 0.62)], 16, 'M_Sandstone', nmode='weighted')
        dr.rot(G.ry(math.pi / 2)).move(-0.31, 0, 0.33)
        Ct += place([dr], yaw, (x, y, L.COURT))
        Z.col('Stone', (x, y, L.COURT + 0.33), (0.62, 0.66, 0.66), yaw)
    # lantern posts by the pool
    for k, (x, y) in enumerate(((-5.6, -9.2), (5.6, -0.8))):
        Ct.append(kit.stone_block((0.3, 0.3, 1.2), random.Random(k), bev=0.03, seg=2).move(x, y, L.COURT + 0.6))
        lan, fl, lo = P2.lantern(10 + k)
        Ct += place(lan, 0, (x, y, L.COURT + 1.2))
        flames.append((f'L_PoolLantern{k}', place(fl, 0, (x, y, L.COURT + 1.2)), (x, y, L.COURT + 1.2 + lo[2]), 'lantern'))
        Z.col('Stone', (x, y, L.COURT + 0.6), (0.3, 0.3, 1.2))
    # banners on the sanctuary facade and hall south wall
    for k, x in enumerate((-4.6, 4.6)):
        Ct += hang_banner(2 if k == 0 else 3, 1.0, 3.0, (x, L.SANCT['walls_y'][0] - 0.035), 0, L.PODIUM + 4.6)
    # ---------------- mirror hall
    Hl = ch['PROP_Hall']
    # (the lectern with note 2 now stands by the north window: exp_mechs.hall_additions)
    Hl += hang_banner(1, 0.9, 2.4, (-14.0, L.HALL['y'][0] + 0.04), 180, L.HALL['roof'] - 0.4)
    for (x, y, kind) in ((-18.5, 3.8, 'amphora'), (-17.6, 3.9, 'small'), (-11.3, -8.0, 'round')):
        Hl += place(P2.pot(kind, int(y * 7)), 15, (x, y, L.HALL_FLOOR))
    Hl += place(P2.stone_bench(41, 1.4), 90, (-18.5, -3.0, L.HALL_FLOOR))
    Z.col('Stone', (-18.5, -3.0, L.HALL_FLOOR + 0.25), (1.4, 0.45, 0.5), 90)
    # ---------------- workshop
    W = ch['PROP_Workshop']
    bx, by = L.WORKSHOP['bench']
    W += place(P2.workbench(13), 0, (bx, by, L.COURT))
    Z.col('Wood', (bx, by, L.COURT + 0.45), (2.2, 0.9, 0.9))
    W += place(P2.cloth_sheet(17, 0.8, 0.6, 0.3), 0, (bx - 0.2, by - 0.1, L.COURT + 0.9))
    W += place(P2.toolbox(15), 10, (bx + 0.75, by + 0.1, L.COURT + 0.9))
    W += place(P2.tools(14), -20, (bx + 0.35, by - 0.15, L.COURT + 0.9))
    sx_, sy_ = L.WORKSHOP['shelf']
    W += place(P2.shelf_unit(12), 0, (sx_, sy_, L.COURT))
    Z.col('Wood', (sx_, sy_, L.COURT + 1.0), (1.8, 0.5, 2.0))
    shelf_z = L.COURT + 0.62 + 0.07
    W += place(P2.pot('small', 3), 0, (sx_ + 0.5, sy_, L.COURT + 1.16 + 0.07))
    W += place(P2.bucket(4), 0, (sx_ + 0.6, sy_ - 0.05, L.COURT + 0.08 + 0.07))
    W += place(P2.prop_parts(P0.crate_small, seed=33), 0, (sx_ - 0.45, sy_ - 0.03, L.COURT + 1.7 + 0.07))
    cx_, cy_ = L.WORKSHOP['crate']
    W += place(P2.prop_parts(P0.crate_open, seed=23), 15, (cx_, cy_, L.COURT))
    Z.col('Wood', (cx_, cy_, L.COURT + 0.19), (0.62, 0.48, 0.38), 15)
    for k, (x, y) in enumerate(((10.1, 11.0), (10.0, 11.75), (10.15, 12.5))):        # third barrel moved off the new door's path
        W += place(P2.barrel(20 + k), k * 33, (x, y, L.COURT))
        Z.col('Wood', (x, y, L.COURT + 0.42), (0.6, 0.6, 0.85))
    W += place(P2.sack(6), 10, (11.0, 19.5, L.COURT))
    W += place(P2.rope_coil(9), 0, (13.9, 19.6, L.COURT))
    dkx, dky = L.WORKSHOP['desk']
    W += place(P2.prop_parts(P0.bench_wood, seed=13), 90, (dkx + 0.4, dky + 1.6, L.COURT))
    # ---------------- terrace (maintenance shelter)
    T = ch['PROP_Terrace']
    mx, my = L.MAINT['x'], L.MAINT['y']
    T += place(P2.awning(4, 3.2, 2.6, 2.5), 90, (mx, my, L.TERRACE))
    awning_cols((mx, my, L.TERRACE), 90, 3.2, 2.6, 2.5)
    T += place(P2.shelf_unit(14, 1.6, 2.0, 0.45), 90, (mx + 0.9, my + 0.2, L.TERRACE))
    Z.col('Wood', (mx + 0.9, my + 0.2, L.TERRACE + 1.0), (0.45, 1.6, 2.0))
    hz = L.TERRACE + 1.16 + 0.07
    items.append(Spec('I_Handle', place(M.handle_item(), 0, (mx + 0.88, my + 0.35, hz + 0.05)), pivot=(mx + 0.88, my + 0.35, hz + 0.05)))
    T += place(P2.tools(18), 90, (mx + 0.9, my - 0.35, L.TERRACE + 0.62 + 0.07))
    T += place(P2.toolbox(19), 90, (mx + 0.88, my - 0.2, L.TERRACE + 1.7 + 0.07))
    T += place(P2.prop_parts(P0.camp_table, length=1.2, depth=0.7, height=0.76, seed=55), 90, (mx - 0.4, my - 1.0, L.TERRACE))
    Z.col('Wood', (mx - 0.4, my - 1.0, L.TERRACE + 0.38), (0.7, 1.2, 0.76))
    items.append(Spec('I_Note2', place(M.note_item('note_3', 3), 95, (mx - 0.4, my - 0.95, L.TERRACE + 0.765)), pivot=(mx - 0.4, my - 0.95, L.TERRACE + 0.765)))
    lan, fl, lo = P2.lantern(20)
    lp = (mx - 0.45, my - 1.4, L.TERRACE + 0.76)
    T += place(lan, 0, lp)
    flames.append(('L_MaintLantern', place(fl, 0, lp), (lp[0], lp[1], lp[2] + lo[2]), 'lantern'))
    for k, (x, y) in enumerate(((mx - 1.4, my + 1.2), (mx - 0.55, my + 1.15))):     # (bản 9b) the small crate stood on a shelter post
        T += place(P2.prop_parts(P0.crate_large if k == 0 else P0.crate_small, seed=90 + k), 12 * k, (x, y, L.TERRACE))
        Z.col('Wood', (x, y, L.TERRACE + 0.3), (0.85, 0.65, 0.6), 12 * k)
    T += place(P2.barrel(77), 0, (mx + 0.75, my - 2.05, L.TERRACE))     # (bản 9b) outside the shelter: a post stood in it
    # ---------------- sanctuary interior
    S = ch['PROP_Sanct']
    # stand clear of the walls (inner faces x = +-6.0, back wall y = 25.8): they used to sit with half the bowl in the masonry
    for (x, y) in L.SANCT_BRAZIERS:
        br, fl, lo = P2.brazier(int(x * 10 + y))
        S += place(br, 0, (x, y, L.PODIUM))
        flames.append((f'L_Brazier_{int(x)}_{int(y)}', place(fl, 0, (x, y, L.PODIUM)), (x, y, L.PODIUM + lo[2]), 'brazier'))
        Z.col('Stone', (x, y, L.PODIUM + 0.45), (0.6, 0.6, 0.9))
    for sx in (-1, 1):
        br, fl, lo = P2.brazier(77 + sx)
        x, y = sx * 4.35, L.SANCT['steps_y'][0] - L.STEP_BRAZIER_DY
        S += place(br, 0, (x, y, L.COURT + 0.5))
        flames.append((f'L_StepBrazier{0 if sx < 0 else 1}', place(fl, 0, (x, y, L.COURT + 0.5)), (x, y, L.COURT + 0.5 + lo[2]), 'brazier'))
    # inner wall faces measured from the built sanctuary (walls_x +-7 outer, 1 m thick; back wall inner face 25.8)
    ix = L.SANCT['walls_x'][1] - L.SANCT['wall_t'] - 0.035
    for k, (fx, fy, yaw) in enumerate(((-ix, 19.0, 90), (ix, 18.0, -90), (-ix, 24.0, 90), (0.0, 25.775, 0))):
        S += hang_banner((k + 2) % 4, 1.0, 3.2, (fx, fy), yaw, L.PODIUM + 5.45)    # hem 2.25 m above the floor
    S += place(P2.pot('tall', 81), 0, (-5.6, 25.4, L.PODIUM))
    S += place(P2.pot('amphora', 82), 0, (3.9, 25.42, L.PODIUM))   # (bản 8) y 25.95 was inside the north wall (inner face 25.8)     # in the corner west of the altar (on the lid it rode the opening slab; at x 1.9 it stood inside the star sluice)
    # canvas roofs: thin boxes above head height so rain stops under them (the old 1.2 m slab blocked the player)
    ax, ay, _ = L.CAMP['awning']
    Z.col('Roof', (ax, ay, 2.28), (3.24, 2.85, 0.08), 45.0)
    sx_, sy_ = 12.6, -15.4
    Z.col('Roof', (sx_, sy_, L.COURT + 2.14), (3.04, 2.55, 0.08), 0.0)
    mx, my = L.MAINT['x'], L.MAINT['y']
    Z.col('Roof', (mx, my, L.TERRACE + 2.34), (3.44, 2.95, 0.08), 90.0)
    mechanism_colliders()
    n_auto = prop_colliders(first_placed)
    print('auto prop colliders:', n_auto)
    return ch, items, flames


# ============================================================================ vegetation placement
def poisson(rng, n_try, min_d, sampler, accept, existing=()):
    pts = list(existing)
    out = []
    for _ in range(n_try):
        p = sampler()
        if not accept(p):
            continue
        if all((p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 >= min_d * min_d for q in pts):
            pts.append(p)
            out.append(p)
    return out


def _menu_corridor(p):
    a = np.array(L.CAMP['menu_cam'][:2])
    b = np.array(L.CAMP['menu_look'][:2])
    d = dist_to_polyline(np.array([p[0]]), np.array([p[1]]), [a, b])[0]
    return d


def inside_poly(p, poly):
    x, y = p
    n = len(poly)
    inside = False
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1 + 1e-12) + x1:
            inside = not inside
    return inside


def camp_forest_ok(p):
    """Camp forest placement rule: outside the walkable camp, off the menu view, clear of the sun's side."""
    if p[1] > L.SOUTH_WALL_Y - 1.5:
        return False
    if inside_poly(p, CAMP_BOUND + [(0.0, -18.6)]):
        return False
    if _menu_corridor(p) < 3.0 and p[1] > -40:
        return False
    if in_precinct(np.array(p[0]), np.array(p[1]), 1.5):
        return False
    # keep the sun's side of the clearing open so tree shadows do not fall across the camp
    sx, sy = L.SUN_DIR[0], L.SUN_DIR[1]
    n = math.hypot(sx, sy)
    for t in (0.0, 3.0, 6.0, 9.0, 12.0):
        if math.hypot(p[0] + sx / n * t - CAMP_C[0], p[1] + sy / n * t - CAMP_C[1]) < 9.5:
            return False
    return True


SITE_C = (6.0, -4.0)          # centre of the far forest rings (x is stretched 1.05)


def ancient_trees(rng):
    """Old-growth giants around the site: (proto, (x, y), scale). Separate RNG so the rest of the forest is unchanged."""
    sx, sy = L.SUN_DIR[0], L.SUN_DIR[1]
    sn = math.hypot(sx, sy)

    def no_camp_shade(p):
        # a 30 m giant throws a ~25 m shadow plus its crown: keep the whole shadow off the clearing and the ruins
        for t in range(0, 40, 3):
            q = (p[0] + sx / sn * t, p[1] + sy / sn * t)
            if math.hypot(q[0] - CAMP_C[0], q[1] - CAMP_C[1]) < 19.0 or in_precinct(np.array(q[0]), np.array(q[1]), 5.0):
                return False
        return True

    zones = [  # (count, sampler, accept)
        (3, lambda: (CAMP_C[0] + math.cos(a := rng.uniform(0, TAU)) * (r := rng.uniform(26.0, 46.0)), CAMP_C[1] + math.sin(a) * r),
         lambda p: camp_forest_ok(p) and _menu_corridor(p) > 9.0 and no_camp_shade(p)),
        (2, lambda: (rng.uniform(-42.0, -26.0), rng.uniform(-30.0, 28.0)), lambda p: no_camp_shade(p) and forest_tree_ok(p, 9.0)),
        (3, lambda: (rng.uniform(-14.0, 38.0), rng.uniform(37.0, 46.0)), lambda p: True),
        (2, lambda: (rng.uniform(42.0, 50.0), rng.uniform(-16.0, 26.0)), lambda p: True),
    ]
    out, pts = [], []
    for count, samp, ok in zones:
        got = 0
        for _ in range(4000):
            if got >= count:
                break
            p = samp()
            if not ok(p) or any(math.hypot(p[0] - q[0], p[1] - q[1]) < 16.0 for q in pts):
                continue
            pts.append(p)
            out.append(('anc%d' % (len(out) % 3), p, rng.uniform(0.92, 1.12)))
            got += 1
    return out


def in_forest(p, m=0.0):
    x0, x1, y0, y1 = L.FOREST_REGION
    return x0 - m < p[0] < x1 + m and y0 - m < p[1] < y1 + m


def forest_tree_ok(p, margin=1.5):
    """Trees in the west forest keep off the trails, the two giants with their decks and the rope bridge."""
    if not in_forest(p, 4.0):
        return True
    if float(forest_d(np.array([p[0]]), np.array([p[1]]))[0]) < margin:
        return False
    a = np.array(L.TREE_STAIR['c'])
    b = np.array(L.TREE_SHRINE['c'])
    if min(math.hypot(p[0] - a[0], p[1] - a[1]), math.hypot(p[0] - b[0], p[1] - b[1])) < 7.5:
        return False
    if dist_to_polyline(np.array([p[0]]), np.array([p[1]]), [a, b])[0] < 3.5:
        return False
    return True


def vegetation():
    """Returns list of (proto, (x, y, z), yaw_deg, scale, collide)."""
    rng = random.Random(4242)
    out = []

    def ground(x, y):
        return float(terrain_height(np.array([x]), np.array([y]))[0])

    # 1) camp forest (outside the walkable camp polygon, south of the wall)
    def samp():
        a = rng.uniform(0, TAU)
        r = rng.uniform(13.0, 40.0)
        return (CAMP_C[0] + math.cos(a) * r, CAMP_C[1] + math.sin(a) * r)

    acc = camp_forest_ok

    camp_trees = poisson(rng, 4000, 4.6, samp, acc)
    for k, p in enumerate(camp_trees):
        proto = ('bl%d' % (k % 4)) if rng.random() < 0.72 else ('tl%d' % (k % 3))
        out.append((proto, (p[0], p[1], ground(*p) - 0.05), rng.uniform(0, 360), rng.uniform(0.85, 1.2), True))
    # 2) west belt outside the precinct
    west = poisson(rng, 3000, 5.0, lambda: (rng.uniform(-40, -22.0), rng.uniform(-22, 34)),
                   lambda p: not in_precinct(np.array(p[0]), np.array(p[1]), 1.5) and forest_tree_ok(p))
    for k, p in enumerate(west):
        proto = ('tl%d' % (k % 3)) if k % 3 == 0 else ('bl%d' % (k % 4))
        out.append((proto, (p[0], p[1], ground(*p) - 0.05), rng.uniform(0, 360), rng.uniform(0.9, 1.25), False))
    # 2b) the west forest itself: dense old wood right up to the trail edges (the trails read as the only way through)
    rngf = random.Random(4343)
    fx0, fx1, fy0, fy1 = L.FOREST_REGION
    dense = poisson(rngf, 9000, 3.3, lambda: (rngf.uniform(fx0 - 4.0, fx1 - 0.5), rngf.uniform(fy0 - 4.0, fy1 + 5.0)),
                    lambda p: not in_precinct(np.array(p[0]), np.array(p[1]), 1.2) and forest_tree_ok(p, 1.2), existing=west)
    for k, p in enumerate(dense):
        proto = ('tl%d' % (k % 3)) if k % 2 == 0 else ('bl%d' % (k % 4))
        out.append((proto, (p[0], p[1], ground(*p) - 0.05), rngf.uniform(0, 360), rngf.uniform(0.95, 1.35), False))
    # 3) north & east plateaus (above the cliffs)
    north = poisson(rng, 2500, 5.5, lambda: (rng.uniform(-26, 44), rng.uniform(34.0, 48)), lambda p: True)
    east = poisson(rng, 2500, 5.5, lambda: (rng.uniform(39.5, 52), rng.uniform(-24, 30)), lambda p: True, existing=north)
    for k, p in enumerate(north + east):
        proto = ('tl%d' % (k % 3)) if k % 2 == 0 else ('bl%d' % (k % 4))
        out.append((proto, (p[0], p[1], ground(*p) - 0.05), rng.uniform(0, 360), rng.uniform(0.95, 1.3), False))
    # 4) far silhouettes
    for k in range(170):
        a = rng.uniform(0, TAU)
        r = rng.uniform(52, 92)
        x, y = 6 + math.cos(a) * r * 1.05, -4 + math.sin(a) * r
        yw = rng.uniform(0, 360)
        sc = rng.uniform(0.9, 1.5)
        if in_forest((x, y), 8.0):
            continue                                 # the walkable forest has real trees
        out.append(('far%d' % (k % 4), (x, y, ground(x, y) - 0.2), yw, sc, False))
    # 5) inside precinct
    for k, (x, y) in enumerate(((-7.2, -13.2), (7.2, -13.2), (-7.0, 4.6), (7.0, 3.6))):
        out.append(('yg%d' % (k % 2), (x, y, L.COURT + 0.47), rng.uniform(0, 360), rng.uniform(0.9, 1.05), True))
    for k, (x, y, s) in enumerate(tuple(L.GARDEN_TREES) + ((18.7, 25.8, 0.6),)):
        out.append(('bl%d' % (k % 4), (x, y, L.COURT - 0.02), rng.uniform(0, 360), s, True))
    for k, (x, y) in enumerate(((33.0, -11.0), (23.6, -15.2), (32.6, 6.0))):
        out.append(('yg%d' % (k % 2), (x, y, L.TERRACE - 0.02), rng.uniform(0, 360), rng.uniform(0.85, 1.0), True))
    # 6) old-growth giants: trees too close to a giant's trunk make room for it
    rng2 = random.Random(5150)
    giants = ancient_trees(rng2)
    keep = []
    for t in out:
        x, y = t[1][0], t[1][1]
        if any(math.hypot(x - g[1][0], y - g[1][1]) < (7.5 if t[0].startswith('far') else 6.0) for g in giants):
            continue
        keep.append(t)
    out = keep
    for proto, (x, y), sc in giants:
        out.append((proto, (x, y, ground(x, y) - 0.15), rng2.uniform(0, 360), sc, True))
    # the stair tree and the canopy-shrine tree (the decks and stairs of exp_zones.forest are built around them)
    for t in (L.TREE_STAIR, L.TREE_SHRINE):
        x, y = t['c']
        # (round 5) 10.5 m (was 7.5): the crowns of the neighbours reached in over the spiral stair (r 3-4 m) and a low
        # one hung across the steps
        out = [o for o in out if math.hypot(o[1][0] - x, o[1][1] - y) > 10.5]
        out.append((t['proto'], (x, y, ground(x, y) - 0.15), t['yaw'], t['scale'], True))
    # 7) dense outer forest: closes the gaps of the far ring so no open grassland shows beyond the trees
    taken = [(t[1][0], t[1][1]) for t in out]

    def samp_far():
        a = rng2.uniform(0, TAU)
        r = math.sqrt(rng2.uniform(46.0 ** 2, 88.0 ** 2))
        return (SITE_C[0] + math.cos(a) * r * 1.05, SITE_C[1] + math.sin(a) * r)

    def acc_far(p):
        if in_precinct(np.array(p[0]), np.array(p[1]), 8.0) or inside_poly(p, CAMP_BOUND) or in_forest(p, 8.0):
            return False
        return all((p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 > 5.5 ** 2 for q in taken)

    for k, p in enumerate(poisson(rng2, 9000, 7.0, samp_far, acc_far)):
        out.append(('far%d' % (k % 4), (p[0], p[1], ground(*p) - 0.2), rng2.uniform(0, 360), rng2.uniform(1.0, 1.8), False))
    # nothing grows on the observatory platform (and its crowns would hang over it)
    O = L.OBS
    out = [o for o in out if not (O['x'][0] - 4.0 < o[1][0] < O['x'][1] + 4.0 and O['y'][0] - 1.0 < o[1][1] < O['y'][1] + 4.0)]
    return out


def canopy_skirt():
    """Continuous old-forest canopy beyond the far trees (r 66..150 around the site), rolling up into forested hills.
    Returns (Part, per-vertex RGBA). Inner edge dips under the terrain so no gap shows between ground and canopy."""
    rs = np.array([66.0, 71.0, 76.0, 81.0, 86.0, 92.0, 99.0, 107.0, 116.0, 126.0, 137.0, 150.0])
    nphi = 360
    ph = np.linspace(0, TAU, nphi, endpoint=False)
    R_, PH = np.meshgrid(rs, ph, indexing='ij')
    X = SITE_C[0] + np.cos(PH) * R_ * 1.05
    Y = SITE_C[1] + np.sin(PH) * R_
    g = terrain_height(X, Y)
    # forested hills behind: broad swells that rise with distance
    hills = (6.0 + 9.0 * (0.5 + 0.5 * fbm(np.cos(PH) * 2.2 + 7.0, np.sin(PH) * 2.2 + 3.0, 21, 3))) * np.clip((R_ - 95.0) / 55.0, 0, 1)
    crowns = 2.2 * fbm(X / 7.0, Y / 7.0, 22, 3) + 1.4 * fbm(X / 3.2, Y / 3.2, 23, 2)
    canopy = 15.0 + 3.0 * fbm(X / 25.0, Y / 25.0, 24, 2) + crowns
    rise = np.interp(R_, [66.0, 71.0, 76.0, 81.0], [-0.8, 0.35, 0.8, 1.0])
    Z = g + hills + canopy * np.clip(rise, 0, 1) + np.minimum(rise, 0) * 1.0
    # (bản 8) the western forest (the stair tree, the canopy shrine on its giant) reaches into the skirt's inner rings: the
    # skirt rose there as a 15 m mound of leaf texture that swallowed the shrine giant's trunk (seen from below at night
    # the trunk hung in the air, cut off by a black swaying hill). Inside the forest region (+3 m) the skirt stays under
    # the ground, rising again over the next 10 m.
    fx0, fx1, fy0, fy1 = L.FOREST_REGION
    dx_ = np.maximum(np.maximum(fx0 - 3.0 - X, X - fx1 - 3.0), 0.0)
    dy_ = np.maximum(np.maximum(fy0 - 3.0 - Y, Y - fy1 - 3.0), 0.0)
    keep = np.clip(np.hypot(dx_, dy_) / 10.0, 0.0, 1.0)
    Z = np.where(keep < 1.0, g - 0.8 + (Z - (g - 0.8)) * keep, Z)
    co = np.stack([X, Y, Z], -1).reshape(-1, 3)
    nr = len(rs)
    faces, uv = [], []
    rnd = np.random.default_rng(77)
    from veg import _uv as veg_uv
    u0, v0, u1, v1 = veg_uv('T_Foliage_A', 'blobFill', 6)
    for i in range(nr - 1):
        for j in range(nphi):
            a, b = i * nphi + j, i * nphi + (j + 1) % nphi
            c, d = (i + 1) * nphi + (j + 1) % nphi, (i + 1) * nphi + j
            faces.append((a, b, c, d))
            # each quad shows a random window of the leafy fill texture (seams vanish in the distance haze)
            w = 0.42
            ou, ov = rnd.uniform(0, 1 - w), rnd.uniform(0, 1 - w)
            for (du, dv) in ((0, 0), (w, 0), (w, w), (0, w)):
                uv.append((u0 + (u1 - u0) * (ou + du), v0 + (v1 - v0) * (ov + dv)))
    zc = Z.reshape(-1)
    cr = crowns.reshape(-1)
    ao = np.clip(0.62 + 0.12 * cr, 0.35, 1.0)
    ao[: nphi] = 0.45
    tint = np.clip(0.5 + 0.35 * fbm(X / 18.0, Y / 18.0, 25, 2).reshape(-1), 0, 1)
    vcol = np.stack([ao, np.ones_like(ao), np.zeros_like(ao), tint], 1)
    part = G.Part(co, faces, uv, 'M_Foliage', nmode='smooth', wear=0, ao=False)
    return part, vcol


# (round 5) the pots at the foot of the sanctuary steps stood squeezed between the brazier plinths and the cheek walls
COURT_POTS = [(-14.6, -16.7, 'tall'), (-13.9, -16.9, 'small'), (-15.3, -16.4, 'round'), (8.9, -16.8, 'amphora'), (9.6, -16.9, 'small'),
              (-8.7, 6.0, 'round'), (-8.2, 6.5, 'small'), (15.2, 7.4, 'tall'), (14.6, 8.0, 'round'), (-5.25, 6.3, 'round'),
              (5.2, 6.35, 'small'), (15.3, -8.2, 'amphora'), (15.4, -0.6, 'round'), (-2.3, -16.9, 'small')]
PLANTED = {'round', 'tall'}


def undergrowth():
    """Bushes, ferns, grass, flowers, reeds, rocks: list of (proto, pos, yaw, scale)."""
    rng = random.Random(777)
    out = []

    def ground(x, y):
        return float(terrain_height(np.array([x]), np.array([y]))[0])

    # dense band along the camp boundary (justifies the invisible boundary)
    poly = CAMP_BOUND
    for i in range(len(poly) - 1):
        a, b = np.array(poly[i]), np.array(poly[i + 1])
        L_ = np.linalg.norm(b - a)
        n = int(L_ / 1.6)
        out_dir = np.array([-(b - a)[1], (b - a)[0]]) / L_
        c = (a + b) / 2
        if np.dot(c - CAMP_C, out_dir) < 0:
            out_dir = -out_dir
        for k in range(n):
            t = (k + rng.random() * 0.6) / n
            p = a + (b - a) * t + out_dir * rng.uniform(0.2, 1.4)
            out.append(('bush%d' % rng.randrange(4), (p[0], p[1], ground(*p)), rng.uniform(0, 360), rng.uniform(1.0, 1.6)))
            if rng.random() < 0.6:
                q = p + out_dir * rng.uniform(1.2, 2.6)
                out.append(('bush%d' % rng.randrange(4), (q[0], q[1], ground(*q)), rng.uniform(0, 360), rng.uniform(1.2, 1.9)))
            for j in range(2):
                q = p - out_dir * rng.uniform(0.3, 1.0) + (b - a) / L_ * rng.uniform(-0.6, 0.6)
                out.append((rng.choice(['fern0', 'fern1', 'fern2', 'grass0', 'grass1', 'leafy0']), (q[0], q[1], ground(*q)), rng.uniform(0, 360), rng.uniform(0.8, 1.3)))
            if rng.random() < 0.25:
                q = p + out_dir * rng.uniform(0.0, 0.8)
                out.append(('rock%d' % rng.randrange(3), (q[0], q[1], ground(*q) - 0.15), rng.uniform(0, 360), rng.uniform(0.7, 1.5)))
    # camp clearing scatter
    for k in range(70):
        a = rng.uniform(0, TAU)
        r = rng.uniform(4.0, 11.0)
        p = (CAMP_C[0] + math.cos(a) * r, CAMP_C[1] + math.sin(a) * r)
        if dist_to_polyline(np.array([p[0]]), np.array([p[1]]), L.CAMP['path'])[0] < 1.4:
            continue
        out.append((rng.choice(['grass0', 'grass1', 'grass2', 'grass3', 'flow0', 'flow1', 'fern0']), (p[0], p[1], ground(*p)), rng.uniform(0, 360), rng.uniform(0.8, 1.3)))
    # outside the south wall
    for k in range(40):
        x = rng.uniform(-19.5, 15.5)
        if abs(x) < 3.6 or (4.0 < x < 8.3):
            continue
        p = (x, L.SOUTH_WALL_Y - L.WALL_T / 2 - rng.uniform(0.85, 1.9))     # (bản 9b) clear of the wall face (bushes grew through it)
        out.append((rng.choice(['bush0', 'bush1', 'fern0', 'fern1', 'grass0', 'grass2', 'leafy1']), (p[0], p[1], ground(*p)), rng.uniform(0, 360), rng.uniform(0.7, 1.2)))
    # inside wall bases
    lines = [((L.WEST_WALL_X + 0.75, -16.5), (L.WEST_WALL_X + 0.75, -9.8), L.COURT), ((L.WEST_WALL_X + 0.75, 5.8), (L.WEST_WALL_X + 0.75, 27.0), L.COURT),
             ((-19.0, L.SOUTH_WALL_Y + 0.75), (-3.6, L.SOUTH_WALL_Y + 0.75), L.COURT), ((3.6, L.SOUTH_WALL_Y + 0.75), (15.5, L.SOUTH_WALL_Y + 0.75), L.COURT),
             ((15.5, -16.5), (15.5, -6.2), L.COURT), ((15.5, -2.4), (15.5, 8.5), L.COURT),
             ((-8.4, 11.0), (-8.4, 27.0), L.COURT), ((8.3, 22.4), (19.5, 22.4), L.COURT),
             ((17.2, -17.0), (33.5, -17.0), L.TERRACE), ((33.6, -16.5), (33.6, 12.0), L.TERRACE), ((20.9, 18.0), (24.8, 18.0), L.TERRACE),
             ((-5.3, 10.3), (-4.9, 10.3), L.COURT), ((4.9, 10.05), (7.7, 10.05), L.COURT), ((-8.6, -8.9), (-8.6, -8.0), L.COURT),
             ((-8.6, 4.2), (-8.6, 5.2), L.COURT), ((-1.0, -17.0), (-3.5, -17.0), L.COURT), ((1.0, -17.0), (3.5, -17.0), L.COURT),
             ((9.5, 9.0), (9.5, 4.0), L.COURT), ((9.6, -1.0), (9.6, -4.4), L.COURT)]
    for (a, b, z) in lines:
        a, b = np.array(a), np.array(b)
        n = int(np.linalg.norm(b - a) / 1.3)
        for k in range(n):
            p = a + (b - a) * (k + rng.random()) / n
            proto = rng.choice(['fern0', 'fern1', 'fern2', 'grass0', 'grass1', 'grass2', 'grass3', 'bush0', 'bush2', 'leafy0', 'leafy1', 'flow0'])
            if proto.startswith('bush'):
                proto = rng.choice(['fern0', 'fern1', 'leafy0'])   # (bản 9b) a bush 0.75 m from a wall's centre grew through it
            out.append((proto, (p[0], p[1], z), rng.uniform(0, 360), rng.uniform(0.7, 1.15)))
    # planters: low shrubs around the young trees
    for (x, y) in ((-7.2, -13.2), (7.2, -13.2), (-7.0, 4.6), (7.0, 3.6)):
        for j in range(4):
            a = j * TAU / 4 + 0.4
            out.append((rng.choice(['fern0', 'fern1', 'leafy0', 'flow0', 'grass1']), (x + math.cos(a) * 0.5, y + math.sin(a) * 0.5, L.COURT + 0.47), rng.uniform(0, 360), rng.uniform(0.6, 0.9)))
    # wet planting around pool corners, rill, pit
    P = L.POOL
    cx, cy = P['center']
    for (x, y) in ((cx - 5.3, cy - 3.6), (cx + 5.3, cy + 3.6), (cx - 5.3, cy + 3.5), (9.4, 2.0), (9.5, -3.6), (8.0, 8.8)):
        for j in range(3):
            out.append((rng.choice(['reed0', 'reed1', 'leafy0', 'fern1']), (x + rng.uniform(-0.4, 0.4), y + rng.uniform(-0.4, 0.4), L.COURT), rng.uniform(0, 360), rng.uniform(0.7, 1.0)))
    # garden grass in the west garden
    for k in range(60):
        p = (rng.uniform(-18.8, -8.6), rng.uniform(5.8, 27.0))
        out.append((rng.choice(['grass0', 'grass1', 'grass2', 'fern0', 'flow0', 'flow1', 'bush1']), (p[0], p[1], L.COURT), rng.uniform(0, 360), rng.uniform(0.8, 1.3)))
    # joint grass in the courtyard paving: denser toward the walls and corners, sparse on the walking lines
    placed = 0
    while placed < 300:
        p = (rng.uniform(-9.0, 15.5), rng.uniform(-17.0, 7.0))
        if abs(p[0]) < 5.1 and -8.7 < p[1] < -1.3:
            continue
        edge = min(p[0] + 9.0, 15.5 - p[0], p[1] + 17.0, 7.0 - p[1])
        if abs(p[0]) < 1.4 or rng.random() > 0.25 + 0.75 * math.exp(-edge / 2.2):
            continue                       # keep the gate→sanctuary axis clear
        placed += 1
        out.append((rng.choice(['grass0', 'grass1', 'grass2', 'grass3', 'grass0', 'flow1']), (p[0], p[1], L.COURT - 0.02), rng.uniform(0, 360), rng.uniform(0.5, 0.85)))
    # plants in the courtyard pots
    for (x, y, kind) in COURT_POTS:
        if kind in PLANTED:
            top = L.COURT + (0.68 if kind == 'tall' else 0.44)
            out.append((rng.choice(['leafy0', 'leafy1', 'fern1', 'flow0']), (x, y, top), rng.uniform(0, 360), rng.uniform(0.55, 0.75)))
    for k in range(70):
        p = (rng.uniform(17.0, 33.5), rng.uniform(-17.0, 23.5))
        if any(abs(p[0] - t['c'][0]) < 1.3 and abs(p[1] - t['c'][1]) < 1.3 for t in L.TURNTABLES):
            continue
        if p[1] > 8.6 and p[0] < 20.9:
            continue                       # (bản 9b) north of y 9 the terrace starts at x 20.6: here it is the court-level pit strip
                                           # (flowers hung on the terrace wall's face at terrace height)
        if L.RESERVOIR['x'][0] - 0.2 < p[0] < L.RESERVOIR['x'][1] + 0.2 and p[1] > L.RESERVOIR['y'][0] - 0.2:
            continue
        out.append((rng.choice(['grass0', 'grass1', 'grass2', 'grass3', 'flow1']), (p[0], p[1], L.TERRACE - 0.02), rng.uniform(0, 360), rng.uniform(0.5, 0.85)))
    # west forest: thick bushes and ferns along the trail edges (the invisible boundary sits inside them), a few plants on the verges
    rngu = random.Random(778)
    fx0, fx1, fy0, fy1 = L.FOREST_REGION
    for k in range(2400):
        p = (rngu.uniform(fx0, fx1 - 0.3), rngu.uniform(fy0, fy1))
        if in_precinct(np.array(p[0]), np.array(p[1]), 0.8):
            continue
        d = float(forest_d(np.array([p[0]]), np.array([p[1]]))[0])
        r = rngu.random()
        yw = rngu.uniform(0, 360)
        if 0.4 < d < 2.8:
            if r < 0.42:
                out.append(('bush%d' % rngu.randrange(4), (p[0], p[1], ground(*p)), yw, rngu.uniform(1.0, 1.7)))
            elif r < 0.78:
                out.append(('fern%d' % rngu.randrange(3), (p[0], p[1], ground(*p)), yw, rngu.uniform(0.9, 1.4)))
            elif r < 0.92:
                out.append(('leafy%d' % rngu.randrange(2), (p[0], p[1], ground(*p)), yw, rngu.uniform(0.8, 1.2)))
            elif d > 0.9:
                out.append(('rock%d' % rngu.randrange(3), (p[0], p[1], ground(*p) - 0.15), yw, rngu.uniform(0.6, 1.3)))
        elif -0.8 < d <= 0.0 and r < 0.3:
            out.append((rngu.choice(['grass0', 'grass1', 'grass2', 'fern0', 'flow1']), (p[0], p[1], ground(*p)), yw, rngu.uniform(0.6, 0.95)))
    # keep doorways, stairs and interactive spots readable: no plants in front of them
    so = L.SHORTCUT['opening']
    clear = [((r['x'][1] + 1.3, r['door'][1]), 1.9) for r in L.SHRINE_ROOMS.values()] + [(((so[0] + so[1]) / 2, (so[2] + so[3]) / 2), 2.6),
             ((so[0] - 0.8, (so[2] + so[3]) / 2), 1.6)] + [
             ((L.WEST_WALL_X + 1.0, L.POSTERN['y']), 1.6), ((L.WEST_WALL_X + 2.6, L.POSTERN['y']), 1.5), ((L.WEST_WALL_X + 4.0, L.POSTERN['y'] + 0.4), 1.3), ((-13.8, 5.4), 1.2), (L.LUMEN_STONES[0][:2], 1.3), (L.LUMEN_STONES[1][:2], 1.3), (L.LUMEN_STONES[2][:2], 1.3), (L.LUMEN_STONES[3][:2], 1.3), (L.LUMEN_STONES[4][:2], 1.3), ((L.WEST_WALL_X - 1.4, L.POSTERN['y']), 1.8), (L.FOREST_SLUICE['wheel'][:2], 1.0),
             ((L.TREE_STAIR['c'][0] + math.cos(math.radians(L.TREE_STAIR['start'])) * 3.5,
               L.TREE_STAIR['c'][1] + math.sin(math.radians(L.TREE_STAIR['start'])) * 3.5), 1.6)] + [(j, 1.0) for j in L.JUNCTIONS] + [((L.SIDE_GATE['x'], L.SIDE_GATE['y']), 2.6), ((0.0, L.SOUTH_WALL_Y + 1.2), 2.4), ((0.0, L.SOUTH_WALL_Y - 1.4), 2.2),
             ((0.0, 9.0), 2.8), ((L.HALL['x'][1], -4.1), 1.7), ((L.HALL['x'][1], 0.1), 1.7), ((12.6, 8.8), 1.8),
             ((L.VALVE['x'], L.VALVE['y']), 1.6), ((L.MAINT['x'], L.MAINT['y']), 1.8), ((L.GATE['lever'][0], L.SOUTH_WALL_Y - 1.0), 1.4),
             ((5.7, L.SOUTH_WALL_Y - 1.2), 2.0), ((L.GATE['disc_pedestal'][0], L.GATE['disc_pedestal'][1]), 1.2)]
    # (bản 8) nothing at court level inside the podium: a row of plants "along the north wall" at y 27.2 lay inside the
    # podium block (its north edge is at 27.6, against the precinct wall) — invisible, but a bush's collider stuck down into
    # the altar stair's landing below and blocked the way down
    out = [o for o in out if not (L.SANCT['podium_x'][0] - 0.05 < o[1][0] < L.SANCT['podium_x'][1] + 0.05 and
                                  L.SANCT['podium_y'][0] - 0.05 < o[1][1] < L.SANCT['podium_y'][1] + 0.05 and o[1][2] < L.PODIUM - 0.3)]
    rects = list(L.FLOOR_HOLES) + [(r['x'][0] - 0.5, r['x'][1] + 0.5, r['y'][0] - 0.5, r['y'][1] + 0.5) for r in L.SHRINE_ROOMS.values()]
    rects += [L.well_rect(w, 0.55) for w in L.LIGHT_WELLS]          # (bản 9) nothing grows out of the light wells' curbs
    pb = L.PLANTER_BIG
    rects.append((pb['c'][0] - pb['half'] - 0.3, pb['c'][0] + pb['half'] + 1.2, pb['c'][1] - pb['half'] - 0.3, pb['c'][1] + pb['half'] + 0.3))
    wl = L.WATER_LOCK['c']
    rects.append((wl[0] - 1.2, wl[0] + 2.2, wl[1] - 3.0, wl[1] + 2.8))
    bs = L.BASIN
    rects.append((bs['c'][0] - bs['half'][0] - 0.5, bs['c'][0] + bs['half'][0] + 0.5, bs['c'][1] - bs['half'][1] - 0.5, bs['c'][1] + bs['half'][1] + 0.5))
    rects += [(r_[0] - 0.4, r_[1] + 0.4, r_[2] - 0.4, r_[3] + 0.4) for r_ in L.DRAIN_RECTS.values()]
    wl_ = L.WATER_LOCK['c']
    for st_ in (L.VALVE_STELE, L.ROUTE_STELE, (wl_[0] - 1.35, wl_[1] - 1.6)):
        rects.append((st_[0] - 1.3, st_[0] + 1.3, st_[1] - 1.3, st_[1] + 1.3))   # (bản 9b) a bush grew through the water-lock stele
    out = [o for o in out if not any(r[0] <= o[1][0] <= r[1] and r[2] <= o[1][1] <= r[3] for r in rects)]
    # (round 6) nothing grows in the stair tree's spiral (bushes stood in the first turn, through the treads and its
    # headroom, with colliders)
    tsc = L.TREE_STAIR['c']
    out = [o for o in out if not (L.TREE_STAIR['trunk_r'] + 0.2 < math.hypot(o[1][0] - tsc[0], o[1][1] - tsc[1]) < L.TREE_STAIR['r'][1] + 2.8)]
    return [o for o in out if all(math.hypot(o[1][0] - c[0], o[1][1] - c[1]) > r for c, r in clear)]


def ivy_list():
    """(width, height, seed, top_centre(x,y,z), yaw_deg)  curtain hangs from top, faces away from the wall."""
    yS = L.SOUTH_WALL_Y - L.WALL_T / 2 - 0.03
    xW = L.WEST_WALL_X + L.WALL_T / 2 + 0.03
    return [
        (3.0, 3.4, 1, (-12.0, yS, L.WALL_H), 0), (2.2, 2.4, 2, (-7.4, yS, L.WALL_H), 0), (2.6, 3.0, 3, (10.8, yS, L.WALL_H), 0),
        (2.0, 2.0, 4, (14.2, yS, L.WALL_H), 0), (1.4, 2.6, 5, (-3.35, yS - 0.45, 5.2), 0),
        (2.8, 3.6, 6, (xW, -14.0, L.WALL_H + 0.2), 90), (3.4, 4.0, 7, (xW, 9.0, L.WALL_H + 0.2), 90), (2.6, 3.0, 8, (xW, 20.0, L.WALL_H + 0.2), 90),
        (2.4, 3.2, 9, (-15.0, L.HALL['y'][1] + 0.83, L.HALL['roof'] + 0.4), 180),
        (1.4, 4.2, 10, (-6.1, L.SANCT['walls_y'][0] - 0.03, L.SANCT['roof_eave']), 0), (1.6, 3.6, 11, (5.6, L.SANCT['walls_y'][0] - 0.03, L.SANCT['roof_eave']), 0),
        (2.6, 4.0, 12, (L.SANCT['walls_x'][1] + 0.03, 15.0, L.SANCT['roof_eave']), 90 + 180), (2.0, 3.4, 13, (L.SANCT['walls_x'][0] - 0.03, 23.0, L.SANCT['roof_eave']), 90),
        (2.4, 2.6, 14, (L.COURT_EAST_WALL_X - 0.38, -12.0, L.TERRACE + 1.0), -90), (2.0, 2.2, 15, (L.COURT_EAST_WALL_X - 0.38, 3.0, L.TERRACE + 1.0), -90),
        (2.2, 1.0, 16, (24.0, L.SOUTH_WALL_Y + L.WALL_T / 2 + 0.03, L.TERRACE + 1.0), 180), (1.8, 0.9, 17, (30.0, L.SOUTH_WALL_Y + L.WALL_T / 2 + 0.03, L.TERRACE + 1.0), 180),
        (1.6, 2.4, 18, (-10.3, L.HALL['y'][0] - 0.83, L.HALL['roof'] + 0.4), 0),
        (2.4, 1.6, 19, (20.0 + 0.33, 18.0, L.TERRACE + 1.0), -90),
        # court-facing side of the south wall and the court's east wall
        (2.6, 3.0, 20, (-13.5, L.SOUTH_WALL_Y + L.WALL_T / 2 + 0.03, L.WALL_H), 180), (2.0, 2.4, 21, (-5.8, L.SOUTH_WALL_Y + L.WALL_T / 2 + 0.03, L.WALL_H), 180),
        (2.2, 2.8, 22, (7.4, L.SOUTH_WALL_Y + L.WALL_T / 2 + 0.03, L.WALL_H), 180), (1.8, 2.0, 23, (L.COURT_EAST_WALL_X - 0.38, -10.0, L.TERRACE + 1.0), -90),
    ]


def cliffs():
    """(length, height, seed, base(x,y,z), yaw)."""
    out = []
    xs = [-26.0, -14.0, -2.0, 10.0]
    for k, x in enumerate(xs):
        out.append((12.4, 12.0, 100 + k, (x + 6.0, L.PRECINCT_Y[1] + 0.9, L.COURT - 0.3), 0))   # top above the plateau (9.6-10)
    # both stop outside the alcove's round wall (they used to run 0.6 m into the room behind the fall); the facade fills the gap
    out.append((8.3, 8.0, 110, (23.95, 24.9, L.TERRACE - 0.3), 0))          # x 19.8 .. 28.1
    out.append((7.7, 8.0, 111, (36.15, 24.9, L.TERRACE - 0.3), 0))          # x 32.3 .. 40.0
    # closes the corner between the terrace cliff (y 24.9) and the north cliff (y 28.9) behind the workshop
    out.append((5.6, 10.0, 112, (19.7, 26.9, L.COURT - 0.3), -90))
    for k, y in enumerate((-18.0, -6.0, 6.0, 18.0)):
        # one straight line: a 0.7 m step between two segments showed a cut rock face next to the maintenance shelter
        out.append((12.4, 8.5, 120 + k, (L.PRECINCT_X[1] + 1.0, y + 6.0, L.TERRACE - 0.3), -90))
    return out
