"""See-through audit: from walkable eye points, cast rays like a camera would and find
  (a) back faces of single-sided (culled in Unity) materials -> you look *through* that surface in the game
  (b) rays pointing below the horizon that reach nothing -> a void (sky colour) shows through the ground
Run: python3 audit_holes.py world.blend out.json [step]
"""
import sys, json, math
from collections import defaultdict
import numpy as np
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

blend, out = sys.argv[1], sys.argv[2]
STEP = float(sys.argv[3]) if len(sys.argv) > 3 else 1.0
bpy.ops.wm.open_mainfile(filepath=blend)
dg = bpy.context.evaluated_depsgraph_get()
TWO = ('M_Banner', 'M_Beam', 'M_Flame', 'M_Foliage', 'M_Grass', 'M_Ivy', 'M_Lily', 'M_Paper', 'M_Water', 'M_Glyph', 'M_Collision', 'M_Canvas')
SKIP = ('COL', 'TRIG_', 'ZONE_', 'PROTO', 'W_', 'FX_', 'ShotCam')


def hidden_coll(ob):
    return any(c.name in ('PROTO', 'COLLISION', 'WATER', 'FX', 'ANCHORS') for c in ob.users_collection)


V, F, own, mat, two = [], [], [], [], []
names = []
for ob in bpy.data.objects:
    if ob.type != 'MESH' or ob.name.startswith(SKIP) or hidden_coll(ob) or ob.hide_render:
        continue
    if ob.name.startswith('VEG_') and ('_LOD1' in ob.name or '_LOD2' in ob.name):
        continue
    if ob.name.startswith('A_') and ('Glow' in ob.name):
        continue
    ev = ob.evaluated_get(dg)
    me = ev.to_mesh()
    mw = ob.matrix_world
    base = len(V)
    V.extend(mw @ v.co for v in me.vertices)
    oi = len(names)
    names.append(ob.name)
    ms = [s.material.name if s.material else '' for s in ob.material_slots]
    for p in me.polygons:
        F.append(tuple(base + i for i in p.vertices))
        own.append(oi)
        mn = ms[p.material_index] if p.material_index < len(ms) else ''
        mat.append(mn)
        two.append(mn.startswith(TWO))
    ev.to_mesh_clear()
print('polys', len(F))
bvh = BVHTree.FromPolygons(V, F, all_triangles=False, epsilon=0.0)

pts = np.load(__import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(sys.argv[1])), 'reach_seen.npy'))
# thin to one point per STEP cell per floor level
keys = {}
for x, y, f in pts:
    k = (int(math.floor(x / STEP)), int(math.floor(y / STEP)), int(round(f / 0.5)))
    keys.setdefault(k, (x, y, f))
eyes = [Vector((x, y, f + 1.62)) for (x, y, f) in keys.values()]
print('eyes', len(eyes))

# ray directions: below-horizon heavy, like a person looking around and down
dirs = []
n = 260
ga = math.pi * (3 - math.sqrt(5))
for i in range(n):
    z = 1 - (i + 0.5) / n * 1.15          # from +1 down to -0.15 ... then below
    z = max(-1.0, min(1.0, -abs(z) if i % 2 else z))
    r = math.sqrt(max(0.0, 1 - z * z))
    a = i * ga
    dirs.append(Vector((r * math.cos(a), r * math.sin(a), z)))
for i in range(120):                      # extra steep-down rays (floors, holes at your feet)
    z = -0.35 - 0.6 * (i / 120)
    r = math.sqrt(1 - z * z)
    a = i * ga
    dirs.append(Vector((r * math.cos(a), r * math.sin(a), z)))

back = defaultdict(lambda: [0, None, None])     # (obj, cell) -> count, sample point, eye
void = defaultdict(lambda: [0, None, None, None])
for e in eyes:
    for d in dirs:
        o = e.copy()
        travelled = 0.0
        seen_back = None
        for it in range(5):
            loc, nrm, idx, dist = bvh.ray_cast(o, d, 40.0 - travelled)
            if loc is None:
                if d.z < -0.08 and travelled < 30:
                    p = seen_back if seen_back is not None else (e + d * 2.5)
                    k = (round(p.x * 2) / 2, round(p.y * 2) / 2, round(p.z * 2) / 2)
                    v = void[k]
                    v[0] += 1
                    if v[1] is None:
                        v[1] = tuple(round(c, 2) for c in p); v[2] = tuple(round(c, 2) for c in e); v[3] = tuple(round(c, 3) for c in d)
                break
            travelled += dist
            if nrm.dot(d) > 0 and not two[idx]:
                # culled back face: Unity draws nothing here, the ray continues
                if travelled < 25:
                    k = (names[own[idx]], round(loc.x * 2) / 2, round(loc.y * 2) / 2, round(loc.z * 2) / 2)
                    b = back[k]
                    b[0] += 1
                    if b[1] is None:
                        b[1] = tuple(round(c, 2) for c in loc); b[2] = tuple(round(c, 2) for c in e)
                if seen_back is None:
                    seen_back = loc.copy()
                o = loc + d * 0.002
                continue
            break

res = dict(
    back=sorted([dict(obj=k[0], n=v[0], at=v[1], eye=v[2]) for k, v in back.items()], key=lambda r: -r['n']),
    void=sorted([dict(n=v[0], at=v[1], eye=v[2], dir=v[3]) for k, v in void.items()], key=lambda r: -r['n']),
)
json.dump(res, open(out, 'w'), indent=1)
by_obj = defaultdict(int)
for r in res['back']:
    by_obj[r['obj']] += r['n']
print('back-face hits by object:', sorted(by_obj.items(), key=lambda t: -t[1])[:40])
print('void clusters', len(res['void']), 'rays', sum(r['n'] for r in res['void']))
for r in res['void'][:30]:
    print(' void', r)
