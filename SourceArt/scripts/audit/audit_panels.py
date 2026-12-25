"""Readable panels (G_* glyph anchors): is the face blocked, does it face a wall, can anyone stand in front of it?
Run: python3 audit_panels.py world.blend
"""
import sys, math
import numpy as np
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

bpy.ops.wm.open_mainfile(filepath=sys.argv[1])
dg = bpy.context.evaluated_depsgraph_get()
SKIP = ('COL', 'TRIG_', 'ZONE_', 'PROTO', 'W_', 'FX_', 'G_', 'P_', 'S_', 'L_', 'AX_', 'A_LumenGlow', 'A_EyeGlow')
TWO = ('M_Foliage', 'M_Grass', 'M_Ivy', 'M_Lily', 'M_Water', 'M_Glyph', 'M_Collision', 'M_Flame', 'M_Beam')
V, F = [], []
for o in bpy.data.objects:
    if o.type != 'MESH' or o.name.startswith(SKIP) or any(c.name in ('PROTO', 'COLLISION', 'WATER', 'FX', 'ANCHORS') for c in o.users_collection):
        continue
    if o.name.startswith('VEG_') and ('_LOD1' in o.name or '_LOD2' in o.name):
        continue
    ev = o.evaluated_get(dg)
    me = ev.to_mesh()
    mw = o.matrix_world
    b = len(V)
    V += [mw @ v.co for v in me.vertices]
    ms = [s.material.name if s.material else '' for s in o.material_slots]
    for p in me.polygons:
        if p.material_index < len(ms) and ms[p.material_index].startswith(TWO):
            continue
        F.append(tuple(b + i for i in p.vertices))
    ev.to_mesh_clear()
bvh = BVHTree.FromPolygons(V, F)
reach = np.load(__import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(sys.argv[1])), 'reach_seen.npy'))
names = sorted(o.name for o in bpy.data.objects if o.name.startswith('G_') and not o.name.endswith(('_N', '_R', '_U'))
               and bpy.data.objects.get(o.name + '_N'))
bad = 0
for n in names:
    c = bpy.data.objects[n].matrix_world.translation.copy()
    nn = (bpy.data.objects[n + '_N'].matrix_world.translation - c).normalized()
    u = bpy.data.objects.get(n + '_U')
    up = (u.matrix_world.translation - c).normalized() if u else Vector((0, 0, 1))
    issues = []
    h = bvh.ray_cast(c + nn * 0.03, nn, 1.2)
    if h[0] is not None and h[3] < 0.5:
        issues.append('face blocked at %.2f m' % (h[3] + 0.03))
    if abs(nn.z) < 0.5:
        # someone must be able to stand 0.6-2.4 m in front of it, on a floor below the panel
        d = reach[:, :2] - np.array([c.x, c.y])
        dist = np.hypot(d[:, 0], d[:, 1])
        front = (d[:, 0] * nn.x + d[:, 1] * nn.y) / np.maximum(dist, 1e-6)
        ok = (dist > 0.5) & (dist < 2.6) & (front > 0.55) & (reach[:, 2] < c.z + 0.3) & (reach[:, 2] > c.z - 2.6)
        if not ok.any():
            issues.append('no standing spot in front')
        if up.z < 0.3:
            issues.append('text not upright (up=%.2f)' % up.z)
    if issues:
        bad += 1
        print(n, tuple(round(x, 2) for x in c), 'n=', tuple(round(x, 2) for x in nn), '|', '; '.join(issues))
print('panels', len(names), 'with issues', bad)
