import bpy, sys, mathutils
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=sys.argv[-1])
objs=bpy.context.scene.objects
print("count",len(objs))
for o in objs:
    if o.name[:2] in ("P_","I_","A_") or o.name.startswith("C_Gate") or o.parent is None:
        w=o.matrix_world.translation
        print(f"{o.name:40s} {o.type:6s} ({w.x:7.2f},{w.y:7.2f},{w.z:7.2f}) parent={o.parent.name if o.parent else None}")
