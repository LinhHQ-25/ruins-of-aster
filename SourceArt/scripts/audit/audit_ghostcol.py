"""Invisible walls: box colliders (COL_*) that are mostly empty air, i.e. no visible mesh fills them. A box around a diagonal
chain or rope, or one left behind after a prop moved, stops the player in mid-air.
python3 audit_ghostcol.py world.blend [max_air_fraction]
Samples 5x5x5 points inside each box; a point counts as filled when it lies inside a visible mesh or within 0.2 m of one.
"""
import sys
import numpy as np
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

blend = sys.argv[1]
LIMIT = float(sys.argv[2]) if len(sys.argv) > 2 else 0.6
bpy.ops.wm.open_mainfile(filepath=blend)
dg = bpy.context.evaluated_depsgraph_get()
verts, polys = [], []
for ob in bpy.data.objects:
    if ob.type != 'MESH' or ob.name.startswith(('COL', 'TRIG_', 'ZONE_', 'PROTO', 'W_', 'FX_', 'VEG_')):
        continue
    if any(c.name in ('COLLISION', 'PROTO') for c in ob.users_collection):
        continue
    me = ob.evaluated_get(dg).to_mesh()
    mw = ob.matrix_world
    base = len(verts)
    verts.extend(mw @ v.co for v in me.vertices)
    polys.extend(tuple(base + i for i in p.vertices) for p in me.polygons)
    ob.evaluated_get(dg).to_mesh_clear()
bvh = BVHTree.FromPolygons(verts, polys)
print('visible faces', len(polys))
bad = []
for ob in bpy.data.objects:
    if not ob.name.startswith('COL_') or ob.name.startswith(('COL_Terrain', 'COL_Boundary', 'COL_Veg')) or ob.type != 'MESH':
        continue
    M = np.array(ob.matrix_world)
    c = M[:3, 3]
    ax = M[:3, :3]
    half = 0.5 * np.linalg.norm(ax, axis=0)
    if np.prod(2 * half) < 0.15:
        continue
    air = 0
    n = 0
    for u in np.linspace(-0.8, 0.8, 5):
        for v in np.linspace(-0.8, 0.8, 5):
            for w in np.linspace(-0.8, 0.8, 5):
                p = Vector(c + ax @ (0.5 * np.array([u, v, w])))
                n += 1
                loc, nrm, _, d = bvh.find_nearest(p, 0.2)
                if loc is not None:
                    continue
                loc, nrm, _, d = bvh.find_nearest(p)
                if loc is not None and (p - loc).dot(nrm) < 0:
                    continue                     # inside a solid
                air += 1
    if air / n > LIMIT:
        bad.append((air / n, ob.name, tuple(np.round(c, 2)), tuple(np.round(2 * half, 2))))
for f, nm, c, s in sorted(bad, reverse=True):
    print(f'{f:4.2f} air  {nm:18s} at {c} size {s}')
print('mostly-empty colliders', len(bad))
