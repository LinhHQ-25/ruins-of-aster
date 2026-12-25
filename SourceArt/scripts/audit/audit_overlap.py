"""Buried / intersecting objects: for every interactable, mover and prop chunk piece, the share of its surface points that sit
more than DEPTH inside some OTHER solid (architecture, terrain, props, other mechanisms). Inside test: nearest surface of the
other geometry and its (outward) normal.
Run: python3 audit_overlap.py world.blend [out.json]
"""
import sys, json
from collections import defaultdict
import bpy, bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree

bpy.ops.wm.open_mainfile(filepath=sys.argv[1])
out = sys.argv[2] if len(sys.argv) > 2 else None
dg = bpy.context.evaluated_depsgraph_get()
DEPTH = 0.03
SKIP = ('COL', 'TRIG_', 'ZONE_', 'PROTO', 'W_', 'FX_', 'VEG_', 'G_', 'P_', 'S_', 'L_', 'AX_')
TWO = ('M_Banner', 'M_Beam', 'M_Flame', 'M_Foliage', 'M_Grass', 'M_Ivy', 'M_Lily', 'M_Paper', 'M_Water', 'M_Glyph', 'M_Collision', 'M_Canvas')


import os
VEG = bool(os.environ.get('VEG'))


def vis(ob):
    if VEG and ob.type == 'MESH' and ob.name.startswith('VEG_T') and ob.name.endswith('_LOD0'):
        return True
    return ob.type == 'MESH' and not ob.name.startswith(SKIP) and not any(
        c.name in ('PROTO', 'COLLISION', 'WATER', 'FX', 'ANCHORS') for c in ob.users_collection)


def root_of(ob):
    r = ob
    while r.parent is not None and r.parent.name not in ('ITEMS', 'MECH', 'ENV', 'PROPS', 'VEG'):
        r = r.parent
    return r.name


objs = [o for o in bpy.data.objects if vis(o)]
data = {}
for o in objs:
    ev = o.evaluated_get(dg)
    me = ev.to_mesh()
    mw = o.matrix_world
    vs = [mw @ v.co for v in me.vertices]
    fs = [tuple(p.vertices) for p in me.polygons if not (o.material_slots and p.material_index < len(o.material_slots)
          and o.material_slots[p.material_index].material and o.material_slots[p.material_index].material.name.startswith(TWO))
          and not (o.name.startswith('VEG_') and not (o.material_slots and p.material_index < len(o.material_slots) and o.material_slots[p.material_index].material
                   and o.material_slots[p.material_index].material.name == 'M_Bark'))]
    pts = [mw @ p.center for p in me.polygons]
    ev.to_mesh_clear()
    if fs:
        data[o.name] = (vs, fs, pts, root_of(o))
# one BVH per root group (architecture chunks are one group each)
groups = defaultdict(lambda: ([], []))
for n, (vs, fs, pts, r) in data.items():
    V, F = groups[r]
    b = len(V)
    V.extend(vs)
    F.extend(tuple(b + i for i in f) for f in fs)
trees = {r: BVHTree.FromPolygons(V, F) for r, (V, F) in groups.items() if F}
bounds = {}
for r, (V, F) in groups.items():
    xs = [v.x for v in V]; ys = [v.y for v in V]; zs = [v.z for v in V]
    bounds[r] = (min(xs), max(xs), min(ys), max(ys), min(zs), max(zs))

res = []
targets = [r for r in trees if r.startswith(('VEG_T',) if VEG else ('I_', 'A_', 'PROP_', 'DESK_'))]
for r in targets:
    pts = [p for n, (vs, fs, ps, rr) in data.items() if rr == r for p in ps]
    if not pts:
        continue
    b0 = bounds[r]
    for other, t in trees.items():
        if other == r:
            continue
        b1 = bounds[other]
        if b0[1] < b1[0] or b1[1] < b0[0] or b0[3] < b1[2] or b1[3] < b0[2] or b0[5] < b1[4] or b1[5] < b0[4]:
            continue
        inside = 0
        worst = 0.0
        at = None
        for p in pts:
            loc, nrm, idx, d = t.find_nearest(p, 1.0)
            if loc is None or d < DEPTH:
                continue
            if nrm.dot(p - loc) < 0:
                # confirm with a parity ray (open sheets fool the normal test)
                hits = 0
                q = p.copy()
                for _ in range(8):
                    h = t.ray_cast(q, Vector((0.0123, 0.0071, 1.0)).normalized(), 50.0)
                    if h[0] is None:
                        break
                    hits += 1
                    q = h[0] + Vector((0, 0, 1e-4))
                if hits % 2 == 1:
                    inside += 1
                    if d > worst:
                        worst, at = d, p
        if inside >= 2 and (inside > 0.02 * len(pts) or worst > 0.06):
            res.append(dict(obj=r, inside=other, frac=round(inside / len(pts), 3), depth=round(worst, 3),
                            at=tuple(round(c, 2) for c in at)))
res.sort(key=lambda x: (-x['frac'] * x['depth']))
for x in res[:80]:
    print(x)
print('pairs', len(res))
if out:
    json.dump(res, open(out, 'w'), indent=1)
