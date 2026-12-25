import bpy, math
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/home/claude/work/build/world.blend')
for o in bpy.data.objects:
    if o.name.startswith(('COL_', 'ZONE_', 'PROTO_')): o.hide_viewport = True
bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get(); sc = bpy.context.scene
p, t, fov = (25.8, 6.8, 4.12), (24.0, 13.4, 3.2), 72
cam = Vector(p); fwd = (Vector(t) - cam).normalized()
right = fwd.cross(Vector((0, 0, 1))).normalized(); up = right.cross(fwd)
tw = math.tan(math.radians(fov) / 2); th = tw * 540 / 960
for (px, py) in ((250, 40), (300, 80), (200, 100), (350, 130), (150, 60)):
    x = (px / 960 * 2 - 1) * tw; y = (1 - py / 540 * 2) * th
    d = (fwd + right * x + up * y).normalized()
    hit, loc, nrm, idx, ob, mat = sc.ray_cast(dg, cam, d, distance=300)
    m = ob.data.materials[ob.data.polygons[idx].material_index].name if hit and ob.type == 'MESH' else ''
    print('P', (px, py), ob.name if hit else None, m, tuple(round(c, 1) for c in loc) if hit else '', tuple(round(c, 2) for c in nrm) if hit else '')
