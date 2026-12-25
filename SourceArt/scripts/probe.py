import bpy, sys
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/home/claude/work/build/world.blend')
dg = bpy.context.evaluated_depsgraph_get()
sc = bpy.context.scene
for (x, y) in ((6.0, -19.3), (7.0, -19.6), (5.0, -19.1)):
    for z0 in (2.0,):
        hit, loc, nrm, idx, ob, mat = sc.ray_cast(dg, Vector((x, y, z0)), Vector((0, 0, -1)))
        print((x, y), hit, ob.name if ob else None, tuple(round(c, 3) for c in loc), ob.data.materials[ob.data.polygons[idx].material_index].name if ob and ob.type == 'MESH' else '')
