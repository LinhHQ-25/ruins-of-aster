"""Find z-fighting: axis-aligned faces of the visible world that lie in the same plane (within TOL), face the same way and
overlap. In Unity two such surfaces flicker against each other (and Cycles renders them black).
python3 audit_coplanar.py world.blend [min_area_m2]
"""
import sys
from collections import defaultdict
import numpy as np
import bpy

blend = sys.argv[1]
MIN_AREA = float(sys.argv[2]) if len(sys.argv) > 2 else 0.02
TOL = 0.003
CELL = 0.04
bpy.ops.wm.open_mainfile(filepath=blend)
SKIP = ('COL', 'TRIG_', 'ZONE_', 'PROTO', 'W_', 'FX_', 'VEG_', 'G_', 'P_', 'S_', 'L_')
SKIP_MAT = ('M_Glyph', 'Glyph', 'M_Water', 'M_Beam', 'M_Flame', 'M_Ink', 'M_Paper', 'M_Carved')

import os
ONLY = tuple(x for x in os.environ.get('ONLY', '').split(',') if x)
planes = defaultdict(list)          # (axis, sign, round(coord/TOL)) -> [(obj#island, tri2d)]
ISL_BOX = {}
for ob in bpy.data.objects:
    if ob.type != 'MESH' or ob.name.startswith(SKIP) or any(c.name in ('COLLISION', 'PROTO') for c in ob.users_collection):
        continue
    if ONLY and not ob.name.startswith(ONLY):
        continue
    me = ob.data
    mw = np.array(ob.matrix_world)
    co = np.array([v.co[:] for v in me.vertices]) if len(me.vertices) else np.zeros((0, 3))
    if not len(co):
        continue
    co = co @ mw[:3, :3].T + mw[:3, 3]
    me.calc_loop_triangles()
    mats = [m.name if m else '' for m in me.materials]
    # islands (the parts joined into this object): a part overlapping another part of the same object is reported per pair
    par = list(range(len(co)))
    def find(a):
        while par[a] != a:
            par[a] = par[par[a]]; a = par[a]
        return a
    for e in me.edges:
        ra, rb = find(e.vertices[0]), find(e.vertices[1])
        if ra != rb:
            par[ra] = rb
    isl = np.array([find(i) for i in range(len(co))])
    roots, inv = np.unique(isl, return_inverse=True)
    lo = np.full((len(roots), 3), 1e9); hi = np.full((len(roots), 3), -1e9)
    np.minimum.at(lo, inv, co); np.maximum.at(hi, inv, co)
    for r_, a_, b_ in zip(roots, lo, hi):
        ISL_BOX[f'{ob.name}#{r_}'] = (tuple(np.round((a_ + b_) / 2, 2)), tuple(np.round(b_ - a_, 2)))
    for lt in me.loop_triangles:
        if mats and mats[lt.material_index].startswith(SKIP_MAT):
            continue
        t = co[list(lt.vertices)]
        n = np.cross(t[1] - t[0], t[2] - t[0])
        a = np.linalg.norm(n)
        if a < 1e-6:
            continue
        n /= a
        ax = int(np.argmax(np.abs(n)))
        if abs(n[ax]) < 0.999:
            continue
        c = float(t[:, ax].mean())
        key = (ax, int(np.sign(n[ax])), int(round(c / TOL)))
        other = [i for i in range(3) if i != ax]
        iid = f'{ob.name}#{isl[lt.vertices[0]]}'
        planes[key].append((iid, t[:, other]))

from mathutils import Vector
for ob in bpy.data.objects:
    if ob.name.startswith(('COL', 'TRIG_', 'ZONE_', 'PROTO')) or any(c.name in ('COLLISION', 'PROTO') for c in ob.users_collection):
        ob.hide_viewport = True
dg = bpy.context.evaluated_depsgraph_get()
SC = bpy.context.scene


def exposed(p, ax, sign):
    # just outside the face: inside another solid (the first hit along the normal is a face pointing the same way, i.e. we
    # leave that solid) or touching something -> the face is covered, its z-fight can't be seen
    n = Vector((0, 0, 0)); n[ax] = sign
    hit, loc, nrm = SC.ray_cast(dg, Vector(p) + n * 0.008, n, distance=2.0)[:3]
    if not hit:
        return True
    return not ((loc - Vector(p)).length < 0.02 or nrm.dot(n) > 0.5)


found = defaultdict(float)
where = {}
for key, tris in planes.items():
    names = {nm for nm, _ in tris}
    # merge neighbouring buckets so a plane split across a bucket edge is still compared
    for d in (-1, 1):
        k2 = (key[0], key[1], key[2] + d)
        if k2 in planes and k2 > key:
            tris = tris + planes[k2]
            names |= {nm for nm, _ in planes[k2]}
    if len(tris) < 2:
        continue
    cover = defaultdict(list)
    for idx, (nm, t2) in enumerate(tris):
        lo = np.floor(t2.min(0) / CELL).astype(int)
        hi = np.floor(t2.max(0) / CELL).astype(int)
        if (hi - lo).prod() > 250000:
            continue
        gx, gy = np.meshgrid(np.arange(lo[0], hi[0] + 1), np.arange(lo[1], hi[1] + 1), indexing='ij')
        px = (gx.ravel() + 0.5) * CELL
        py = (gy.ravel() + 0.5) * CELL
        a, b, c = t2
        def edge(p, q):
            return (q[0] - p[0]) * (py - p[1]) - (q[1] - p[1]) * (px - p[0])
        e0, e1, e2 = edge(a, b), edge(b, c), edge(c, a)
        inside = ((e0 > 1e-9) & (e1 > 1e-9) & (e2 > 1e-9)) | ((e0 < -1e-9) & (e1 < -1e-9) & (e2 < -1e-9))   # strict: shared edges count once
        for cx, cy in zip(gx.ravel()[inside], gy.ravel()[inside]):
            cover[(cx, cy)].append((nm, idx))
    for cell, lst in cover.items():
        if len(lst) < 2:
            continue
        objs = sorted({nm for nm, _ in lst})
        if len(objs) < 2:
            continue
        ax = key[0]
        oth = [i for i in range(3) if i != ax]
        pp = [0.0, 0.0, 0.0]; pp[ax] = key[2] * TOL; pp[oth[0]] = (cell[0] + 0.5) * CELL; pp[oth[1]] = (cell[1] + 0.5) * CELL
        if not exposed(pp, ax, key[1]):
            continue
        pair = (objs[0], objs[1])
        found[pair] += CELL * CELL
        if pair not in where:
            ax = key[0]
            other = [i for i in range(3) if i != ax]
            p = [0.0, 0.0, 0.0]
            p[ax] = key[2] * TOL
            p[other[0]] = (cell[0] + 0.5) * CELL
            p[other[1]] = (cell[1] + 0.5) * CELL
            where[pair] = (('x', 'y', 'z')[ax] + ('+' if key[1] > 0 else '-'), tuple(round(float(v), 2) for v in p))
n = 0
for pair, area in sorted(found.items(), key=lambda kv: -kv[1]):
    if area < MIN_AREA:
        continue
    n += 1
    print(f'{area:7.3f} m2  {pair[0]:28s} {pair[1]:28s} plane {where[pair][0]} at {where[pair][1]}')
    if os.environ.get('ISL'):
        for q in pair:
            print('      ', q, 'centre/size', ISL_BOX.get(q))
print('coplanar overlaps', n)
