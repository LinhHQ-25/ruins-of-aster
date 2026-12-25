import bpy, time, sys
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
bpy.ops.mesh.primitive_monkey_add(); bpy.ops.object.shade_smooth()
bpy.ops.mesh.primitive_plane_add(size=10,location=(0,0,-1))
cam=bpy.data.objects.new('cam',bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera=cam
cam.location=(0,-5,1.5); cam.rotation_euler=(1.35,0,0)
l=bpy.data.objects.new('sun',bpy.data.lights.new('sun','SUN')); l.rotation_euler=(0.8,0.3,0.6); sc.collection.objects.link(l)
sc.render.resolution_x=640; sc.render.resolution_y=360
for eng in sys.argv[sys.argv.index('--')+1:]:
    try:
        sc.render.engine=eng
        if eng=='CYCLES':
            sc.cycles.samples=32; sc.cycles.device='CPU'
            sc.cycles.use_denoising=True
        sc.render.filepath=f'/home/claude/work/out/test_{eng}.png'
        t=time.time(); bpy.ops.render.render(write_still=True); print(eng,'OK',round(time.time()-t,1))
    except Exception as e: print(eng,'FAIL',e)
