import bpy, json, sys, math
names=sys.argv[sys.argv.index('--')+1:]
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
x=0
for n in names:
    d=json.load(open(f'/home/claude/src/04_PROJECT_THAM_CHIEU/RuinsOfAster/Assets/Resources/Reference/{n}.json'))
    for p in d['parts']:
        v=[(-q['x'],q['z'],q['y']) for q in p['vertices']]
        t=p['triangles']; f=[(t[i],t[i+2],t[i+1]) for i in range(0,len(t),3)]
        me=bpy.data.meshes.new(n); me.from_pydata(v,[],f); me.update()
        for poly in me.polygons: poly.use_smooth=True
        ob=bpy.data.objects.new(n,me); sc.collection.objects.link(ob)
        mat=bpy.data.materials.get(p['material']) or bpy.data.materials.new(p['material'])
        col={'stone':(.7,.59,.43),'bronze':(.62,.39,.13),'wood':(.26,.13,.06),'cloth':(.05,.22,.24),'glass':(.4,.7,.7)}.get(p['material'],(.5,.5,.5))
        mat.diffuse_color=(*col,1); me.materials.append(mat)
        ob.location.x=x
    dims=max(ob.dimensions); x+=max(2.5,dims*1.3)
    print(n, len(d['parts']), sum(len(p['vertices']) for p in d['parts']))
cam=bpy.data.objects.new('cam',bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera=cam
cam.location=(x/2-1, -x*0.9, x*0.35); cam.rotation_euler=(math.radians(75),0,0)
l=bpy.data.objects.new('sun',bpy.data.lights.new('sun','SUN')); l.rotation_euler=(0.8,0.3,0.6); sc.collection.objects.link(l)
sc.render.engine='BLENDER_WORKBENCH'; sc.display.shading.light='STUDIO'; sc.display.shading.color_type='MATERIAL'
sc.display.shading.show_cavity=True
sc.render.resolution_x=1400; sc.render.resolution_y=500; sc.render.filepath='/home/claude/work/out/json_preview.png'
bpy.ops.render.render(write_still=True)
