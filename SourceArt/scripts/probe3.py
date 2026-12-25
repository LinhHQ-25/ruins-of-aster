import bpy, math
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/home/claude/work/build/world.blend')
for o in bpy.data.objects:
    if o.name.startswith(('COL_', 'ZONE_', 'PROTO_')): o.hide_viewport = True
bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get(); sc = bpy.context.scene
cam = Vector((25.8, 6.8, 4.12))
for tgt in ((18, 20, 6), (19, 22, 7), (16, 24, 8), (20, 25, 6), (21, 26, 9)):
    d = (Vector(tgt) - cam).normalized()
    hit, loc, nrm, idx, ob, mat = sc.ray_cast(dg, cam, d, distance=200)
    m = ob.data.materials[ob.data.polygons[idx].material_index].name if hit and ob.type == 'MESH' else ''
    print('T', tgt, ob.name if hit else None, m, tuple(round(c, 1) for c in loc) if hit else '', tuple(round(c, 2) for c in nrm) if hit else '')
cam = Vector((11.2, 11.0, 2.07))
for tgt in ((8, 16, 3.5), (7, 18, 4), (9, 17, 3)):
    d = (Vector(tgt) - cam).normalized()
    hit, loc, nrm, idx, ob, mat = sc.ray_cast(dg, cam, d, distance=200)
    m = ob.data.materials[ob.data.polygons[idx].material_index].name if hit and ob.type == 'MESH' else ''
    print('W', tgt, ob.name if hit else None, m, tuple(round(c, 1) for c in loc) if hit else '', tuple(round(c, 2) for c in nrm) if hit else '')
for y in [-5.4 + 0.2 * k for k in range(10)]:
    for z in (0.46, 0.5, 0.56):
        hit, loc, nrm, idx, ob, mat = sc.ray_cast(dg, Vector((15.0, y, z)), Vector((1, 0, 0)), distance=30)
        if not hit or not ob.name.startswith(('A_SideGate', 'ENV_')):
            print('G', round(y, 2), z, ob.name if hit else None, tuple(round(c, 2) for c in loc) if hit else '')
cam = Vector((9.4, -7.2, 2.07))
for tgt in ((16.2, -4.6, 0.48), (16.2, -4.3, 0.5), (16.1, -4.0, 0.47), (16.3, -4.4, 0.45)):
    d = (Vector(tgt) - cam).normalized()
    hit, loc, nrm, idx, ob, mat = sc.ray_cast(dg, cam, d, distance=200)
    m = ob.data.materials[ob.data.polygons[idx].material_index].name if hit and ob.type == 'MESH' else ''
    print('S', tgt, ob.name if hit else None, m, tuple(round(c, 2) for c in loc) if hit else '')
