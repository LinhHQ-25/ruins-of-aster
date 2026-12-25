import bpy
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/home/claude/work/build/world.blend')
dg = bpy.context.evaluated_depsgraph_get(); sc = bpy.context.scene
for o in bpy.data.objects:
    if o.name.startswith(('COL_', 'ZONE_')): o.hide_viewport = True
bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get()
for z in (0.47, 0.5, 0.55, 0.6, 0.7):
    for y in (-4.8, -4.3, -3.8):
        hit, loc, nrm, idx, ob, mat = sc.ray_cast(dg, Vector((14.0, y, z)), Vector((1, 0, 0)), distance=30)
        print(z, y, hit, ob.name if ob else None, tuple(round(c, 2) for c in loc) if hit else '')
