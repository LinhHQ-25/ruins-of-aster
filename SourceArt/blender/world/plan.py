"""plan.py — quick orthographic plan views of the built world (Blender Workbench, NOT Unity screenshots).

python3 plan.py -- <view>[,<view>...] [cols]
Each view: (centre x, y, camera z (= cut height), ortho size). 'cols' overlays the colliders (red) and triggers (green)."""
import bpy, sys, math, os
from mathutils import Vector
ARGS = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
bpy.ops.wm.open_mainfile(filepath='/home/claude/work/build/world.blend')
sc = bpy.context.scene
VIEWS = {
    'cistern': ((-3.0, 7.0), -0.45, 38.0),
    'cistern_w': ((-12.0, 4.0), -0.45, 20.0),
    'cistern_e': ((3.0, 15.0), -0.45, 20.0),
    'altar_cut': ((4.5, 23.5), 1.45, 10.0),
    'sanct': ((0.0, 19.5), 6.0, 18.0),
    'forest': ((-40.0, 19.0), 40.0, 48.0),
    'forest_tree': ((-50.5, 25.0), 30.0, 18.0),
    'forest_low': ((-40.0, 19.0), 2.6, 48.0),
    'forest_deck': ((-51.0, 25.5), 14.2, 20.0),
    'forest_mid': ((-51.0, 25.5), 8.0, 20.0),
    'obs': ((30.5, 30.5), 16.0, 16.0),
    'obs_cut': ((30.2, 28.0), 10.6, 9.0),
    'alcove_cut': ((30.2, 27.5), 5.2, 9.0),
    'garden': ((-13.0, 15.0), 6.0, 24.0),
    'court_n': ((-4.0, 6.0), 4.0, 20.0),
    'terrace': ((25.0, 12.0), 8.0, 26.0),
    'site': ((-10.0, 5.0), 60.0, 110.0),
}
which = ARGS[0].split(',') if ARGS else list(VIEWS)
cols = len(ARGS) > 1 and ARGS[1] == 'cols'
sc.render.engine = 'BLENDER_WORKBENCH'
sh = sc.display.shading
sh.light = 'STUDIO'
sh.color_type = 'MATERIAL'
sh.show_backface_culling = True
sh.show_shadows = True
sh.show_cavity = True
sc.render.resolution_x = int(os.environ.get('W', 1100))
sc.render.resolution_y = int(os.environ.get('H', 1100))
for m in bpy.data.materials:
    m.use_backface_culling = True
pal = {'M_Water': (0.2, 0.45, 0.8), 'M_WaterFlow': (0.2, 0.45, 0.8), 'M_WaterFall': (0.4, 0.6, 0.9), 'M_Foliage': (0.18, 0.42, 0.16),
       'M_Ground': (0.42, 0.36, 0.25), 'M_Paving': (0.62, 0.58, 0.5), 'M_Sandstone': (0.8, 0.68, 0.5), 'M_Rock': (0.5, 0.48, 0.45),
       'M_Wood': (0.5, 0.3, 0.15), 'M_Bark': (0.33, 0.22, 0.14), 'M_Collision': (0.9, 0.1, 0.1), 'M_Lumen': (0.3, 1.0, 0.5)}
for n, c in pal.items():
    m = bpy.data.materials.get(n)
    if m:
        m.diffuse_color = (c[0], c[1], c[2], 1.0)
for o in bpy.data.objects:
    n = o.name
    if n.startswith(('PROTO_', 'ZONE_')) or n.endswith(('_LOD1', '_LOD2')) or n.startswith('VEG_Canopy'):
        o.hide_render = True
    elif n.startswith(('COL_', 'COLX_', 'TRIG_')):
        o.hide_render = not cols
        if cols and o.type == 'MESH':
            o.display_type = 'WIRE'
cam = bpy.data.objects.new('Cam', bpy.data.cameras.new('Cam'))
sc.collection.objects.link(cam)
sc.camera = cam
cam.data.type = 'ORTHO'
os.makedirs('/home/claude/work/out/plan', exist_ok=True)
for k in which:
    (cx, cy), z, size = VIEWS[k]
    cam.location = (cx, cy, z)
    cam.rotation_euler = (0, 0, 0)
    cam.data.ortho_scale = size
    cam.data.clip_start = 0.02
    cam.data.clip_end = 200
    sc.render.filepath = f'/home/claude/work/out/plan/{k}{"_cols" if cols else ""}.png'
    bpy.ops.render.render(write_still=True)
    print('plan', k)
