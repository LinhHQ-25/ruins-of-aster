"""Find mesh pieces whose faces point inward (Unity culls them -> you see through the piece).
For every linked component of every visible mesh object: closed or almost closed components get the signed volume test.
Run: python3 audit_winding.py world.blend
"""
import sys
from collections import defaultdict
import numpy as np
import bpy, bmesh

bpy.ops.wm.open_mainfile(filepath=sys.argv[1])
SKIP = ('COL', 'TRIG_', 'ZONE_', 'PROTO', 'W_', 'FX_')
TWO = ('M_Banner', 'M_Beam', 'M_Flame', 'M_Foliage', 'M_Grass', 'M_Ivy', 'M_Lily', 'M_Paper', 'M_Water', 'M_Glyph', 'M_Collision')
bad = defaultdict(list)
tot = 0
for ob in bpy.data.objects:
    if ob.type != 'MESH' or ob.name.startswith(SKIP):
        continue
    if any(c.name in ('PROTO', 'COLLISION', 'WATER', 'FX', 'ANCHORS') for c in ob.users_collection):
        continue
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.transform(ob.matrix_world)
    bm.verts.ensure_lookup_table()
    seen = set()
    for f0 in bm.faces:
        if f0.index in seen:
            continue
        comp = []
        stack = [f0]
        seen.add(f0.index)
        while stack:
            f = stack.pop()
            comp.append(f)
            for e in f.edges:
                for g in e.link_faces:
                    if g.index not in seen:
                        seen.add(g.index)
                        stack.append(g)
        if len(comp) < 4:
            continue
        tot += 1
        edges = {e for f in comp for e in f.edges}
        open_e = sum(1 for e in edges if len(e.link_faces) < 2)
        if open_e > 0.12 * len(edges):
            continue
        vol = 0.0
        area = 0.0
        for f in comp:
            vs = [v.co for v in f.verts]
            for i in range(1, len(vs) - 1):
                vol += vs[0].dot(vs[i].cross(vs[i + 1])) / 6.0
            area += f.calc_area()
        if area < 1e-6:
            continue
        mats = {ob.material_slots[f.material_index].material.name if f.material_index < len(ob.material_slots) and ob.material_slots[f.material_index].material else '' for f in comp}
        if all(m.startswith(TWO) for m in mats):
            continue
        # thickness-normalised: strongly negative volume = inside-out
        if vol < -1e-5 and vol < -0.002 * area ** 1.5:
            c = sum((v.co for f in comp for v in f.verts), comp[0].verts[0].co * 0) / sum(len(f.verts) for f in comp)
            bad[ob.name].append((round(vol, 3), round(area, 2), tuple(round(x, 2) for x in c), sorted(mats)))
    bm.free()
print('components checked', tot)
n = 0
for k, v in sorted(bad.items(), key=lambda t: -len(t[1])):
    n += len(v)
    print(k, len(v), v[:4])
print('inside-out components', n)
