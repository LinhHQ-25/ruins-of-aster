import bpy
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/home/claude/work/build/world.blend')
for o in sorted(bpy.data.objects, key=lambda o: o.name):
    if o.name.startswith('ENV_Cliff'):
        bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
        mn = [round(min(v[i] for v in bb), 1) for i in range(3)]; mx = [round(max(v[i] for v in bb), 1) for i in range(3)]
        print(o.name, mn, mx, tuple(round(c, 2) for c in o.location), round(o.rotation_euler.z, 2))
