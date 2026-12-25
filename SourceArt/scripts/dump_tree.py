import bpy, sys
bpy.ops.wm.open_mainfile(filepath='/home/claude/work/build/world.blend')
out=[]
def rec(o,d):
    if o.name.startswith(('VEG_T','COL_','PROTO_')) and d>1: return
    mats = ','.join(s.material.name for s in o.material_slots if s.material) if o.type=='MESH' else ''
    tris = sum(len(p.vertices)-2 for p in o.data.polygons) if o.type=='MESH' else 0
    out.append('  '*d + f'{o.name} [{o.type}] {tris} {mats}')
    for c in sorted(o.children, key=lambda c:c.name): rec(c,d+1)
for o in sorted([o for o in bpy.data.objects if o.parent is None], key=lambda o:o.name):
    if o.name.startswith('PROTO_'): continue
    rec(o,0)
open('/home/claude/work/build/tree.txt','w').write('\n'.join(out))
print(len(out))
