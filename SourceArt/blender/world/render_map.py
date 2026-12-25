"""render_map.py — top-down orthographic passes of the built world for Mai's journal map (NOT Unity screenshots).

  python3 render_map.py            -> build/map/{surface,cistern}_{relief,cat}.png

relief: Workbench, single colour, studio light from the north-west, cavity + outline (the hand shading of the map).
cat:    Workbench, flat object colours by category (stone/building, ground, vegetation, water, wood) for the washes.
The surface map covers Blender x -90..50, y -50..48 (Guide.MapX0.. in Core/Guide.cs), the cistern x -20..15, y -12..23,
cut below the court floor so the chambers show as a floor plan.
"""
import bpy, os, sys, math
from mathutils import Vector

OUT = '/home/claude/work/build/map'
os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.open_mainfile(filepath='/home/claude/work/build/world.blend')
sc = bpy.context.scene

HIDE = ('COL_', 'COLX_', 'ZONE_', 'PROTO_', 'TRIG_', 'FX_', 'P_', 'AX_', 'G_', 'S_', 'DESK_', 'A_Lily')
SKIP_WATER = ('W_Spill', 'W_Overflow', 'W_Puddles', 'W_Corr', 'W_BucketPour', 'W_Chute', 'W_Spout', 'W_Cascade')


def category(o):
    n = o.name
    mats = [s.material.name for s in o.material_slots if s.material] if o.type == 'MESH' else []
    if n.startswith('W_'):
        return 'water'
    if any(m in ('M_Foliage', 'M_Grass', 'M_Ivy', 'M_Bark') for m in mats) or n.startswith(('VEG_', 'TREE', 'Tree', 'Bush', 'Grass')):
        return 'veg'
    if any(m == 'M_Ground' for m in mats) or n.startswith(('TERRAIN', 'Terrain', 'GROUND')):
        return 'ground'
    if any(m in ('M_Wood', 'M_WoodDark', 'M_Canvas', 'M_Cloth', 'M_Rope', 'M_Leather') for m in mats):
        return 'wood'
    return 'stone'


COL = {'stone': (1.0, 0.0, 0.0, 1), 'ground': (0.0, 1.0, 0.0, 1), 'veg': (0.0, 0.0, 1.0, 1), 'water': (1.0, 1.0, 0.0, 1), 'wood': (1.0, 0.0, 1.0, 1)}

for o in bpy.data.objects:
    n = o.name
    if n.startswith(HIDE) or (n.startswith('W_') and n.startswith(SKIP_WATER)):
        o.hide_render = True
        continue
    if o.type == 'MESH':
        o.color = COL[category(o)]

cam_data = bpy.data.cameras.new('MapCam')
cam_data.type = 'ORTHO'
cam = bpy.data.objects.new('MapCam', cam_data)
sc.collection.objects.link(cam)
sc.camera = cam
sc.render.engine = 'BLENDER_WORKBENCH'
sh = sc.display.shading
sc.render.film_transparent = False
sc.view_settings.view_transform = 'Standard'
sc.render.image_settings.file_format = 'PNG'
sc.render.image_settings.color_mode = 'RGB'


def setup(x0, x1, y0, y1, px_per_m, z_cam, clip):
    w, h = x1 - x0, y1 - y0
    sc.render.resolution_x = int(round(w * px_per_m))
    sc.render.resolution_y = int(round(h * px_per_m))
    sc.render.resolution_percentage = 100
    cam_data.ortho_scale = max(w, h)
    cam_data.sensor_fit = 'AUTO'
    cam.location = Vector(((x0 + x1) / 2, (y0 + y1) / 2, z_cam))
    cam.rotation_euler = (0.0, 0.0, 0.0)
    cam_data.clip_start = 0.05
    cam_data.clip_end = clip


def relief(path):
    sh.light = 'STUDIO'
    sh.color_type = 'SINGLE'
    sh.single_color = (0.82, 0.8, 0.76)
    sh.show_cavity = True
    sh.cavity_type = 'BOTH'
    sh.cavity_ridge_factor = 1.2
    sh.cavity_valley_factor = 1.6
    sh.show_object_outline = True
    sh.object_outline_color = (0.0, 0.0, 0.0)
    sh.show_shadows = True
    sh.shadow_intensity = 0.55
    sc.display.light_direction = (-0.45, 0.55, 0.7)
    sh.show_specular_highlight = False
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)


def cats(path):
    sh.light = 'FLAT'
    sh.color_type = 'OBJECT'
    sh.show_cavity = False
    sh.show_object_outline = False
    sh.show_shadows = False
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)


world = sc.world or bpy.data.worlds.new('MapWorld')
sc.world = world
world.color = (0.0, 0.0, 0.0)

# surface: x -90..50, y -50..48 at 10 px / m
setup(-90.0, 50.0, -50.0, 48.0, 10.0, 80.0, 200.0)
relief(OUT + '/surface_relief.png')
cats(OUT + '/surface_cat.png')

# cistern: x -20..15, y -12..23 at 24 px / m, cut 2.6 m below the court
setup(-20.0, 15.0, -12.0, 23.0, 24.0, -2.6, 6.0)
relief(OUT + '/cistern_relief.png')
cats(OUT + '/cistern_cat.png')
print('MAP PASSES DONE')
