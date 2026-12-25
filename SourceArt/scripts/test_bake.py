import bpy, time, numpy as np
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene; sc.render.engine='CYCLES'; sc.cycles.samples=16; sc.cycles.device='CPU'
bpy.ops.mesh.primitive_plane_add(size=6); p=bpy.context.object
bpy.ops.object.modifier_add(type='SUBSURF'); p.modifiers[0].subdivision_type='SIMPLE'; p.modifiers[0].levels=5; bpy.ops.object.modifier_apply(modifier=p.modifiers[0].name)
bpy.ops.mesh.primitive_cube_add(size=1,location=(0,0,0.5)); c=bpy.context.object
for o in (p,c):
    o.data.color_attributes.new('AOtmp','FLOAT_COLOR','POINT')
    o.data.color_attributes.active_color_name='AOtmp'
    m=bpy.data.materials.new('m'); o.data.materials.append(m)
bpy.ops.object.select_all(action='DESELECT'); p.select_set(True); c.select_set(True); bpy.context.view_layer.objects.active=p
sc.render.bake.target='VERTEX_COLORS'; sc.world=bpy.data.worlds.new('w')
t=time.time(); bpy.ops.object.bake(type='AO'); print('bake',time.time()-t)
a=np.zeros(len(p.data.vertices)*4,np.float32); p.data.color_attributes['AOtmp'].data.foreach_get('color',a); a=a.reshape(-1,4)
print(len(p.data.vertices), a[:,0].min(), a[:,0].max(), a[:,0].mean())
