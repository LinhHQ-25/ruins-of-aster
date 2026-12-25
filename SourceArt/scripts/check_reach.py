"""check_reach.py — walkability and reach check on build/world.blend, using the same colliders the game builds.

  python3 check_reach.py [world.blend]

1. Flood-fills walkable cells (0.2 m grid) from the spawn with the player's CharacterController dimensions
   (radius 0.3, height 1.75, step 0.38) against every COL_ box and the COL_Terrain mesh. Door leaves are treated as
   open (their colliders only exist while closed; the order of play is covered by the logic tests).
2. For every interactable I_* it looks for a reachable standing spot whose eye (1.62 m) is within Explorer.ReachDistance
   (2.7 m) of the object and whose view ray is not blocked by a solid collider first (same rule as Explorer.UpdateFocus:
   blocked when a solid surface is hit more than 0.15 m before the interactable's trigger box).
Exit code 1 if an interactable cannot be reached.
"""
import math, sys
from collections import deque
import numpy as np
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

BLEND = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1].endswith('.blend') else '/home/claude/work/build/world.blend'
R, H, STEP, EYE, REACH = 0.3, 1.75, 0.38, 1.62, 2.7
CELL = 0.2

bpy.ops.wm.open_mainfile(filepath=BLEND)
bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()
_t = bpy.data.objects['COL_Terrain']
_m = _t.evaluated_get(dg).to_mesh()
terrain = BVHTree.FromPolygons([_t.matrix_world @ v.co for v in _m.vertices], [tuple(p.vertices) for p in _m.polygons])


class Box:
    def __init__(self, ob):
        M = np.array(ob.matrix_world)
        self.name = ob.name
        self.c = M[:3, 3]
        cols = M[:3, :3]
        self.half = 0.5 * np.linalg.norm(cols, axis=0)
        self.ax = cols / np.linalg.norm(cols, axis=0)          # columns = box axes
        corners = np.array([self.c + self.ax @ (self.half * np.array(s)) for s in
                            [(i, j, k) for i in (-1, 1) for j in (-1, 1) for k in (-1, 1)]])
        self.lo, self.hi = corners.min(0), corners.max(0)
        self.flat = abs(self.ax[2, 2]) > 0.999                 # yaw-only box

    def local(self, p):
        return self.ax.T @ (np.asarray(p, float) - self.c)

    def contains_xy(self, x, y):
        u = self.local((x, y, self.c[2]))
        return abs(u[0]) <= self.half[0] + 1e-4 and abs(u[1]) <= self.half[1] + 1e-4      # shared edges of adjacent slabs

    def circle_overlap_xy(self, x, y, r):
        u = self.local((x, y, self.c[2]))
        dx = max(abs(u[0]) - self.half[0], 0.0)
        dy = max(abs(u[1]) - self.half[1], 0.0)
        return dx * dx + dy * dy < r * r

    def dist(self, p):
        q = np.abs(self.local(p)) - self.half
        return float(np.linalg.norm(np.maximum(q, 0.0)))

    def top_at(self, x, y):
        """z of the walkable top face above (x, y) for tilted boxes (ramps), else None."""
        if self.ax[2, 2] < 0.64:
            return None
        t = self.ray(np.array([x, y, 200.0]), np.array([0.0, 0.0, -1.0]))
        return None if t is None or t <= 0 else 200.0 - t

    def ray(self, o, d):
        """entry distance of ray o + t d (t >= 0) into the box, or None."""
        lo_, ld = self.local(o), self.ax.T @ d
        t0, t1 = 0.0, 1e9
        for i in range(3):
            if abs(ld[i]) < 1e-9:
                if abs(lo_[i]) > self.half[i]:
                    return None
                continue
            a, b = (-self.half[i] - lo_[i]) / ld[i], (self.half[i] - lo_[i]) / ld[i]
            if a > b:
                a, b = b, a
            t0, t1 = max(t0, a), min(t1, b)
            if t0 > t1:
                return None
        return t0


boxes = [Box(o) for o in bpy.data.objects if o.name.startswith('COL_') and o.name != 'COL_Terrain' and o.type == 'MESH']
# spatial hash on xy
HASH = 2.0
grid = {}
for i, b in enumerate(boxes):
    for gx in range(int(math.floor((b.lo[0] - R) / HASH)), int(math.floor((b.hi[0] + R) / HASH)) + 1):
        for gy in range(int(math.floor((b.lo[1] - R) / HASH)), int(math.floor((b.hi[1] + R) / HASH)) + 1):
            grid.setdefault((gx, gy), []).append(i)


def near(x, y):
    return [boxes[i] for i in grid.get((int(math.floor(x / HASH)), int(math.floor(y / HASH))), [])]


def terrain_z(x, y):
    loc, nrm, _, _ = terrain.ray_cast(Vector((x, y, 200.0)), Vector((0, 0, -1)))
    # Unity's mesh collider is one-sided: a face pointing down holds nobody up
    return loc.z if (loc and nrm.z > 0.0) else None


def floors(x, y):
    """possible standing heights at (x, y): terrain and tops of boxes under the point."""
    fl = []
    tz = terrain_z(x, y)
    if tz is not None:
        fl.append(tz)
    for b in near(x, y):
        if b.flat:
            if b.contains_xy(x, y):
                fl.append(b.hi[2])
        else:
            z = b.top_at(x, y)
            if z is not None:
                fl.append(z)
    return sorted(set(round(f, 3) for f in fl))


def free(x, y, f):
    lo, hi = f + STEP + 0.02, f + H
    for b in near(x, y):
        if b.hi[2] <= f + 0.01 or b.lo[2] >= hi:
            continue
        if not b.flat:
            # tilted box (ramp): test the upright part of the capsule against the oriented box
            # sphere centres along the capsule axis: the spheres cover f + STEP .. f + H (below that the step offset climbs)
            if any(b.dist((x, y, z)) < R for z in np.arange(f + STEP + R, f + H - R + 1e-6, 0.15)):
                return False
            continue
        if b.hi[2] <= lo:
            # low enough to step onto: only blocked when the player would stand inside it
            if b.contains_xy(x, y):
                return False
            continue
        if b.circle_overlap_xy(x, y, R):
            return False
    tz = terrain_z(x, y)
    if tz is not None and f + STEP + 0.02 < tz < f + H:      # the terrain is a surface: only blocks inside the capsule's span
        return False
    return True


spawn = bpy.data.objects['P_Spawn'].matrix_world.translation
X0, X1, Y0, Y1 = -66.0, 44.0, -46.0, 38.0
nx, ny = int((X1 - X0) / CELL), int((Y1 - Y0) / CELL)
cache = {}


def nodes_at(i, j):
    if (i, j) not in cache:
        x, y = X0 + (i + 0.5) * CELL, Y0 + (j + 0.5) * CELL
        cache[(i, j)] = [f for f in floors(x, y) if free(x, y, f)]
    return cache[(i, j)]


si, sj = int((spawn.x - X0) / CELL), int((spawn.y - Y0) / CELL)
start = min(nodes_at(si, sj), key=lambda f: abs(f - spawn.z))
seen = {(si, sj, start)}
q = deque([(si, sj, start)])
while q:
    i, j, f = q.popleft()
    for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        a, b = i + di, j + dj
        if not (0 <= a < nx and 0 <= b < ny):
            continue
        for g in nodes_at(a, b):
            if abs(g - f) <= STEP + 0.02 and (a, b, g) not in seen:
                seen.add((a, b, g))
                q.append((a, b, g))
print('walkable cells reached from spawn:', len(seen))
np.save(__import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(BLEND)), 'reach_seen.npy'), np.array([(X0 + (i + 0.5) * CELL, Y0 + (j + 0.5) * CELL, f) for (i, j, f) in seen], np.float32))
if '--probe' in sys.argv:
    k = sys.argv.index('--probe')
    for tok in sys.argv[k + 1:]:
        if tok.startswith('--'):
            break
        x, y = map(float, tok.split(','))
        fl = floors(x, y)
        print('probe', x, y, 'floors', fl, 'free', [free(x, y, f) for f in fl])
        for f in fl:
            for b in near(x, y):
                if b.hi[2] <= f + 0.01 or b.lo[2] >= f + H:
                    continue
                if (b.flat and (b.circle_overlap_xy(x, y, R) if b.hi[2] > f + STEP + 0.02 else b.contains_xy(x, y))) or (not b.flat and b.dist((x, y, f + 1.0)) < R):
                    print('   f', f, 'blocked by', b.name, np.round(b.lo, 2), np.round(b.hi, 2))
    sys.exit(0)

# edges where the player could walk off into a hole with no floor or terrain underneath (endless fall)
voids = set()
for (i, j, f) in seen:
    for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        a, b = i + di, j + dj
        if not (0 <= a < nx and 0 <= b < ny):
            continue
        x, y = X0 + (a + 0.5) * CELL, Y0 + (b + 0.5) * CELL
        if floors(x, y):
            continue
        blocked = any(bx.lo[2] < f + H and bx.hi[2] > f + STEP + 0.02 and bx.circle_overlap_xy(x, y, R) for bx in near(x, y))
        if not blocked:
            voids.add((round(x, 1), round(y, 1)))
print('walkable edges into a bottomless hole:', len(voids), sorted(voids)[:12])

# leaks: reachable ground outside the camp clearing, the ruins, the forest trails and the observatory
_here = __import__('os').path.dirname(__import__('os').path.abspath(__file__))
sys.path.insert(0, __import__('os').path.join(_here, '..', 'blender', 'world'))
sys.path.insert(0, __import__('os').path.join(_here, '..', 'blender', 'props'))
import layout as LAY
from dress import CAMP_BOUND, inside_poly, forest_d
camp_poly = CAMP_BOUND + [(0.0, -18.6)]
leaks = set()
for (i, j, f) in seen:
    x, y = X0 + (i + 0.5) * CELL, Y0 + (j + 0.5) * CELL
    inside = (LAY.PRECINCT_X[0] - 0.8 <= x <= LAY.PRECINCT_X[1] + 1.6 and LAY.PRECINCT_Y[0] - 0.8 <= y <= LAY.PRECINCT_Y[1] + 1.4)
    near_camp = inside_poly((x, y), camp_poly) or any(inside_poly((x + dx, y + dy), camp_poly) for dx in (-1.5, 1.5) for dy in (-1.5, 1.5))
    fx0, fx1, fy0, fy1 = LAY.FOREST_REGION
    in_forest = fx0 <= x <= fx1 and fy0 <= y <= fy1 and float(forest_d(np.array([x]), np.array([y]))[0]) <= 0.6
    O = LAY.OBS
    up = (O['x'][0] - 0.3 <= x <= O['x'][1] + 0.3 and O['y'][0] - 0.3 <= y <= O['y'][1] + 0.3) or (28.0 <= x <= 32.6 and 24.0 <= y <= 31.8)
    canopy = f > 3.0 and fx0 <= x <= fx1 and fy0 <= y <= fy1          # stair tree, decks and bridge
    if not (inside or near_camp or in_forest or up or canopy):
        leaks.add((round(x, 1), round(y, 1)))
print('reachable cells outside camp + ruins:', len(leaks), sorted(leaks)[:12])
if '-v' in sys.argv:
    import collections
    cl = collections.Counter((int(v[0] // 4) * 4, int(v[1] // 4) * 4) for v in voids)
    print('void edges per 4 m cell:', sorted(cl.items()))

# visible geometry the player can walk into (no collider behind it): reported per object, --clip to run
clip_report = {}
if '--clip' in sys.argv:
    import collections
    groups = collections.defaultdict(list)
    for ob in bpy.data.objects:
        if ob.type != 'MESH' or ob.hide_render or ob.name.startswith(('COL_', 'ZONE_', 'PROTO_', 'FX_', 'W_')):
            continue
        if ob.name.startswith(('VEG_T', 'VEG_FarRing', 'VEG_Canopy', 'ENV_Terrain', 'ENV_Underlay')):
            continue
        groups[ob.name].append(ob)
    trees = {}
    for name, obs in groups.items():
        ob = obs[0]
        me = ob.evaluated_get(dg).to_mesh()
        if len(me.polygons) == 0:
            continue
        mw = ob.matrix_world
        trees[name] = BVHTree.FromPolygons([mw @ v.co for v in me.vertices], [tuple(p.vertices) for p in me.polygons])
        ob.evaluated_get(dg).to_mesh_clear()
    hits = collections.defaultdict(list)
    for (i, j, f) in seen:
        x, y = X0 + (i + 0.5) * CELL, Y0 + (j + 0.5) * CELL
        for dz in (0.45, 0.9, 1.35, 1.65):
            q = Vector((x, y, f + dz))
            for name, bvh in trees.items():
                r = bvh.find_nearest(q, 0.2)
                if r[0] is not None:
                    hits[name].append((round(x, 1), round(y, 1), round(f, 2)))
                    break
    for name, pts in sorted(hits.items(), key=lambda kv: -len(kv[1])):
        pts = sorted(set(pts))
        clip_report[name] = pts
        # connected clusters of cells -> one line each (bounding box), easier to act on
        left = set((round(p[0] / CELL), round(p[1] / CELL)) for p in pts)
        zs = {(round(p[0] / CELL), round(p[1] / CELL)): p[2] for p in pts}
        clusters = []
        while left:
            st = [left.pop()]
            comp = list(st)
            while st:
                a, b = st.pop()
                for da in (-1, 0, 1):
                    for db in (-1, 0, 1):
                        n = (a + da, b + db)
                        if n in left:
                            left.remove(n)
                            st.append(n)
                            comp.append(n)
            xs = [c[0] * CELL for c in comp]
            ys = [c[1] * CELL for c in comp]
            clusters.append((len(comp), round(min(xs), 1), round(max(xs), 1), round(min(ys), 1), round(max(ys), 1), round(float(zs[comp[0]]), 2)))
        print(f'  walk-into {name:28s} {len(pts):5d} cells in {len(clusters)} spots:',
              '; '.join(f'x {c[1]}..{c[2]} y {c[3]}..{c[4]} floor {c[5]}' for c in sorted(clusters, reverse=True)[:6]))
    print('objects the player can walk into:', len(clip_report))

stand = {}
for (i, j, f) in seen:
    stand.setdefault((i, j), []).append(f)

items = [o for o in bpy.data.objects if o.name.startswith('I_') and not o.name.endswith(('_Axis', '_Arm'))
         and o.parent is not None and not o.parent.name.startswith('I_')]
fails = []
BEAM = ('I_Lumen', 'I_Eye')
for it in items:
    pts = []
    for o in [it] + list(it.children_recursive):
        if o.type == 'MESH':
            pts += [o.matrix_world @ Vector(c) for c in o.bound_box]
    if not pts:
        pts = [it.matrix_world.translation]
    P = np.array([p[:] for p in pts])
    lo, hi = P.min(0), P.max(0)
    pad = 0.06
    size = np.maximum(hi - lo + 2 * pad, 0.3)
    c = (lo + hi) / 2
    ibox_lo, ibox_hi = c - size / 2, c + size / 2
    best = None
    reach = 12.0 if it.name.startswith(BEAM) else REACH       # lit by the torch / focus beam from a distance
    ci, cj = int((c[0] - X0) / CELL), int((c[1] - Y0) / CELL)
    rad = int(reach / CELL) + 2
    for i in range(ci - rad, ci + rad + 1):
        for j in range(cj - rad, cj + rad + 1):
            for f in stand.get((i, j), []):
                eye = np.array([X0 + (i + 0.5) * CELL, Y0 + (j + 0.5) * CELL, f + EYE])
                d = c - eye
                L_ = np.linalg.norm(d)
                if L_ > reach + 0.15 or (best is not None and L_ >= best[0]):
                    continue
                d /= L_
                # entry into the item's trigger box
                inv = np.where(np.abs(d) < 1e-9, 1e9, 1.0 / np.where(np.abs(d) < 1e-9, 1, d))
                ta, tb = (ibox_lo - eye) * inv, (ibox_hi - eye) * inv
                t_item = max(np.minimum(ta, tb).max(), 0.0)
                if t_item > reach:
                    continue
                t_block = 1e9
                for b in boxes:
                    if b.hi[0] < min(eye[0], c[0]) - 0.5 or b.lo[0] > max(eye[0], c[0]) + 0.5:
                        continue
                    if b.hi[1] < min(eye[1], c[1]) - 0.5 or b.lo[1] > max(eye[1], c[1]) + 0.5:
                        continue
                    t = b.ray(eye, d)
                    if t is not None and t < t_block:
                        t_block = t
                loc, _, _, dist = terrain.ray_cast(Vector(eye), Vector(d), L_)
                if loc is not None:
                    t_block = min(t_block, dist)
                if t_item <= t_block + 0.15:
                    best = (L_, tuple(np.round(eye, 2)))
    status = 'ok' if best else 'UNREACHABLE'
    if not best:
        fails.append(it.name)
    print(f'{it.name:18s} {status:12s}', f'eye-to-object {best[0]:.2f} m from {best[1]}' if best else '')
print('unreachable interactables:', fails)
sys.exit(1 if fails or voids or leaks else 0)
