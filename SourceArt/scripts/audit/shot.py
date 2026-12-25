"""Quick Cycles snapshots of world.blend.
python3 shot.py world.blend outdir name:x,y,z:tx,ty,tz[:lens] ...
"""
import sys, os, math
import bpy
from mathutils import Vector

blend, outdir = sys.argv[1], sys.argv[2]
shots = sys.argv[3:]
bpy.ops.wm.open_mainfile(filepath=blend)
os.makedirs(outdir, exist_ok=True)
sc = bpy.context.scene
sc.render.engine = 'CYCLES'
sc.cycles.device = 'CPU'
sc.cycles.samples = int(os.environ.get('SAMPLES', '12'))
sc.cycles.use_denoising = True
try:
    sc.cycles.denoiser = 'OPENIMAGEDENOISE'
except Exception:
    pass
sc.cycles.max_bounces = 2
sc.render.resolution_x = int(os.environ.get('W', '640'))
sc.render.resolution_y = int(os.environ.get('H', '360'))
sc.render.image_settings.file_format = 'JPEG'
# hide helpers
for ob in bpy.data.objects:
    if ob.name.startswith(('COL', 'TRIG_', 'ZONE_', 'PROTO')) or any(c.name in ('COLLISION', 'PROTO') for c in ob.users_collection):
        ob.hide_render = True
_hide = tuple(x for x in os.environ.get('HIDE', '').split(',') if x)
if _hide:
    for ob in bpy.data.objects:
        if ob.name.startswith(_hide):
            ob.hide_render = True
# simple world + sun
w = bpy.data.worlds.new('W') if not sc.world else sc.world
sc.world = w
w.use_nodes = True
bg = w.node_tree.nodes.get('Background')
if bg:
    bg.inputs[0].default_value = (0.55, 0.7, 0.9, 1)
    bg.inputs[1].default_value = float(os.environ.get('SKY', '0.9'))
sun = bpy.data.objects.get('ShotSun')
if sun is None:
    ld = bpy.data.lights.new('ShotSun', 'SUN')
    ld.energy = float(os.environ.get('SUN', '3.5'))
    sun = bpy.data.objects.new('ShotSun', ld)
    sc.collection.objects.link(sun)
sun.rotation_euler = (math.radians(40), 0, math.radians(200))
if os.environ.get('BACKFACE'):
    # paint every back face hot magenta: Unity culls them, so anything magenta is a hole in the game
    two_sided = ('M_Banner', 'M_Beam', 'M_Flame', 'M_Foliage', 'M_Grass', 'M_Ivy', 'M_Lily', 'M_Paper', 'M_Water', 'M_Glyph', 'Glyph', 'M_Soil',
                 'M_Leaf', 'M_Fern', 'M_Moss')
    for m in bpy.data.materials:
        if not m.use_nodes or m.name.startswith(two_sided):
            continue
        nt = m.node_tree
        out = next((n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL' and n.is_active_output), None)
        if out is None or not out.inputs[0].links:
            continue
        src = out.inputs[0].links[0].from_socket
        geo = nt.nodes.new('ShaderNodeNewGeometry')
        em = nt.nodes.new('ShaderNodeEmission'); em.inputs[0].default_value = (1, 0, 1, 1); em.inputs[1].default_value = 2.0
        mix = nt.nodes.new('ShaderNodeMixShader')
        nt.links.new(geo.outputs['Backfacing'], mix.inputs[0])
        nt.links.new(src, mix.inputs[1]); nt.links.new(em.outputs[0], mix.inputs[2])
        nt.links.new(mix.outputs[0], out.inputs[0])
cam_d = bpy.data.cameras.new('ShotCam')
cam = bpy.data.objects.new('ShotCam', cam_d)
sc.collection.objects.link(cam)
sc.camera = cam
cam_d.clip_start = 0.05
for s in shots:
    parts = s.split(':')
    name = parts[0]
    p = Vector([float(v) for v in parts[1].split(',')])
    t = Vector([float(v) for v in parts[2].split(',')])
    lens = parts[3] if len(parts) > 3 else '24'
    if lens.startswith('o'):
        cam_d.type = 'ORTHO'; cam_d.ortho_scale = float(lens[1:])
    else:
        cam_d.type = 'PERSP'; cam_d.lens = float(lens)
    cam.location = p
    d = t - p
    cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    sc.render.filepath = os.path.join(outdir, name + '.jpg')
    bpy.ops.render.render(write_still=True)
    print('wrote', sc.render.filepath)
