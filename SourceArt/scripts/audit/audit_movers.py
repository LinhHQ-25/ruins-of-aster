"""Moving parts through their travel: every mover (doors, gates, levers, boards, wheels) is posed at several points of its
motion (manifest: hinge/slide/step/spin about its *_Axis empty) and tested against all other solids. Reports the pose and
how deep it goes into what. A door that swings into a wall, a lever that sinks into a board, a board that slides into a
cap stone all show up here, although none of them overlaps anything in the rest pose stored in the blend.
Run: python3 audit_movers.py world.blend WorldManifest.json
"""
import sys, json, math
from collections import defaultdict
import bpy
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

bpy.ops.wm.open_mainfile(filepath=sys.argv[1])
man = json.load(open(sys.argv[2]))
dg = bpy.context.evaluated_depsgraph_get()
DEPTH = 0.025
SKIP = ('COL', 'TRIG_', 'ZONE_', 'PROTO', 'W_', 'FX_', 'VEG_', 'G_', 'P_', 'S_', 'L_', 'AX_')
TWO = ('M_Banner', 'M_Beam', 'M_Flame', 'M_Foliage', 'M_Grass', 'M_Ivy', 'M_Lily', 'M_Paper', 'M_Water', 'M_Glyph', 'M_Collision', 'M_Canvas', 'M_Cloth')
movers = man['movers']


def vis(o):
    return o.type == 'MESH' and not o.name.startswith(SKIP) and not any(
        c.name in ('PROTO', 'COLLISION', 'WATER', 'FX', 'ANCHORS') for c in o.users_collection)


def mesh_world(o):
    ev = o.evaluated_get(dg)
    me = ev.to_mesh()
    mw = o.matrix_world
    ms = [s.material.name if s.material else '' for s in o.material_slots]
    vs = [mw @ v.co for v in me.vertices]
    fs = [tuple(p.vertices) for p in me.polygons if not (p.material_index < len(ms) and ms[p.material_index].startswith(TWO))]
    ev.to_mesh_clear()
    return vs, fs


def ancestors(o):
    out = []
    while o is not None:
        out.append(o.name)
        o = o.parent
    return out


def mover_of(o):
    """The nearest mover at or above o (o moves with it)."""
    while o is not None:
        if o.name in movers:
            return o.name
        o = o.parent
    return None


# static solids: everything that is not part of any mover, grouped by object
static = {}
for o in bpy.data.objects:
    if vis(o) and mover_of(o) is None:
        vs, fs = mesh_world(o)
        if fs:
            static[o.name] = (vs, fs)
trees = {}
bounds = {}
for n, (vs, fs) in static.items():
    trees[n] = BVHTree.FromPolygons(vs, fs)
    xs = [v.x for v in vs]; ys = [v.y for v in vs]; zs = [v.z for v in vs]
    bounds[n] = (min(xs), max(xs), min(ys), max(ys), min(zs), max(zs))
UP = Vector((0.0123, 0.0071, 1.0)).normalized()


def inside(t, p):
    loc, nrm, idx, d = t.find_nearest(p, 0.6)
    if loc is None or d < DEPTH or nrm.dot(p - loc) >= 0:
        return 0.0
    hits = 0
    q = p.copy()
    for _ in range(10):
        h = t.ray_cast(q, UP, 60.0)
        if h[0] is None:
            break
        hits += 1
        q = h[0] + UP * 1e-4
    return d if hits % 2 == 1 else 0.0


res = []
for name, row in movers.items():
    o = bpy.data.objects.get(name)
    ax = bpy.data.objects.get(name + '_Axis')
    if o is None or ax is None:
        continue
    piv = o.matrix_world.translation.copy()
    axis = (ax.matrix_world.translation - piv)
    if axis.length < 1e-6:
        continue
    axis.normalize()
    # all meshes moving with this mover (itself and its children, but not child movers that move on their own as well)
    parts = [c for c in [o] + list(o.children_recursive) if vis(c)]
    pts = []
    for c in parts:
        vs, fs = mesh_world(c)
        pts += [sum((vs[i] for i in f), Vector()) / len(f) for f in fs]
        pts += vs[::3]
    if not pts:
        continue
    own = set(ancestors(o)) | {c.name for c in o.children_recursive}
    kind = row['type']
    if kind == 'hinge':
        poses = [('%d%%' % int(f * 100), Matrix.Translation(piv) @ Matrix.Rotation(math.radians(row['angle'] * f), 4, axis) @ Matrix.Translation(-piv))
                 for f in (0.0, 0.33, 0.66, 1.0)]
    elif kind == 'slide':
        d = row.get('distance', 0.0)
        poses = [('%.2fm' % (d * f), Matrix.Translation(axis * d * f)) for f in (0.0, 0.5, 1.0, 2.0, 3.0)
                 if f <= 1.0 or ('Board' in name or 'Weir' in name or 'Gate' in name and d < 0.3)]
    else:
        a = row.get('angle', 90.0)
        poses = [('%d deg' % int(a * f), Matrix.Translation(piv) @ Matrix.Rotation(math.radians(a * f), 4, axis) @ Matrix.Translation(-piv))
                 for f in (0.0, 0.5, 1.0, 2.0, 3.0)]
    worst = {}
    for label, M in poses:
        P = [M @ p for p in pts]
        xs = [p.x for p in P]; ys = [p.y for p in P]; zs = [p.z for p in P]
        b0 = (min(xs), max(xs), min(ys), max(ys), min(zs), max(zs))
        for sn, t in trees.items():
            if sn in own:
                continue
            b1 = bounds[sn]
            if b0[1] < b1[0] or b1[1] < b0[0] or b0[3] < b1[2] or b1[3] < b0[2] or b0[5] < b1[4] or b1[5] < b0[4]:
                continue
            n_in = 0
            deep = 0.0
            at = None
            for p in P:
                d = inside(t, p)
                if d > 0:
                    n_in += 1
                    if d > deep:
                        deep, at = d, p
            if n_in >= 2 and deep > 0.035:
                k = sn
                if k not in worst or worst[k][1] < deep:
                    worst[k] = (label, deep, n_in / len(P), tuple(round(c, 2) for c in at))
    for sn, (label, deep, frac, at) in worst.items():
        res.append(dict(mover=name, kind=kind, pose=label, into=sn, depth=round(deep, 3), frac=round(frac, 3), at=at))
res.sort(key=lambda r: -r['depth'] * (0.2 + r['frac']))
for r in res:
    print(r)
print('mover collisions', len(res))
