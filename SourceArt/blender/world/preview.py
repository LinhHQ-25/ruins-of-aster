"""preview.py — Blender Cycles preview renders of the built world (NOT Unity screenshots)."""
import bpy, sys, math, os
from mathutils import Vector
sys.path.insert(0, '/home/claude/work/blender/world'); sys.path.insert(0, '/home/claude/work/blender/props')
import matlib, layout as L
ARGS = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
bpy.ops.wm.open_mainfile(filepath='/home/claude/work/build/world.blend')
sc = bpy.context.scene
for m in list(bpy.data.materials):
    m['aster_built'] = False
for o in bpy.data.objects:
    if o.type == 'MESH':
        for s in o.material_slots:
            if s.material: matlib.make(s.material.name)
# beams / flame / collision visibility
for o in bpy.data.objects:
    n = o.name
    if n.startswith(('COL_', 'ZONE_', 'PROTO_', 'TRIG_', 'COLX_')):
        o.hide_render = True
    if os.environ.get('HIDE') and n.startswith(tuple(os.environ['HIDE'].split(','))):
        o.hide_render = True
    if n.startswith('FX_Beam'):
        m = bpy.data.materials.get('M_BeamPreview') or bpy.data.materials.new('M_BeamPreview')
        m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
        out = nt.nodes.new('ShaderNodeOutputMaterial'); em = nt.nodes.new('ShaderNodeEmission'); tr = nt.nodes.new('ShaderNodeBsdfTransparent')
        mix = nt.nodes.new('ShaderNodeMixShader'); tx = nt.nodes.new('ShaderNodeTexImage'); tx.image = bpy.data.images.load('/home/claude/work/tex/T_Beam_A.png', check_existing=True)
        mul = nt.nodes.new('ShaderNodeMath'); mul.operation = 'MULTIPLY'; mul.inputs[1].default_value = 0.35
        em.inputs[0].default_value = (1, 0.85, 0.55, 1); em.inputs[1].default_value = 1.0
        nt.links.new(tx.outputs['Alpha'], mul.inputs[0]); nt.links.new(mul.outputs[0], mix.inputs[0])
        nt.links.new(tr.outputs[0], mix.inputs[1]); nt.links.new(em.outputs[0], mix.inputs[2]); nt.links.new(mix.outputs[0], out.inputs[0])
        o.data.materials.clear(); o.data.materials.append(m)
state = ARGS[0] if ARGS else 'dry'
wet_always = ('W_Reservoir', 'W_Fall')
for o in bpy.data.objects:
    if o.name.startswith('W_'):
        if state == 'dry':
            o.hide_render = not (o.name in wet_always or o.name == 'W_Puddles' or o.name.startswith('W_SpillF0'))
        else:
            o.hide_render = o.name.startswith(('W_Spill', 'W_Overflow', 'W_Puddles'))
    if o.name.startswith('A_Lily'):
        o.hide_render = state == 'dry'
# world: sky texture + sun
w = bpy.data.worlds.new('Sky'); sc.world = w; w.use_nodes = True; nt = w.node_tree
bg = nt.nodes['Background']
env = nt.nodes.new('ShaderNodeTexEnvironment'); env.image = bpy.data.images.load('/home/claude/work/tex/T_Sky_A.png')
nt.links.new(env.outputs[0], bg.inputs[0]); bg.inputs[1].default_value = float(os.environ.get('SKY', 0.9))
sun = bpy.data.objects.new('Sun', bpy.data.lights.new('Sun', 'SUN')); sc.collection.objects.link(sun)
sun.data.energy = float(os.environ.get('SUN', 3.4)); sun.data.color = (1.0, 0.9, 0.74); sun.data.angle = math.radians(1.5)
sun.rotation_euler = Vector(L.SUN_DIR).to_track_quat('-Z', 'Y').to_euler()
# the game turns every L_* anchor into a warm point light (WorldRig.SetupLights); do the same here
for o in list(bpy.data.objects):
    if o.name.startswith('L_'):
        brazier = 'Brazier' in o.name or 'SanctInt' in o.name
        ld = bpy.data.lights.new(o.name + '_pl', 'POINT')
        ld.energy = 140.0 if brazier else 70.0
        if o.matrix_world.translation.z < 0.0 or 'Shaft' in o.name or 'AltarStair' in o.name:
            ld.energy = 14.0                          # small rooms underground: the game uses short-range lights there
        ld.color = (1.0, 0.62, 0.3) if brazier else (1.0, 0.72, 0.4)
        ld.shadow_soft_size = 0.15
        lo = bpy.data.objects.new(o.name + '_pl', ld); sc.collection.objects.link(lo)
        lo.location = o.matrix_world.translation
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = int(os.environ.get('SAMPLES', 40)); sc.cycles.use_denoising = True
sc.cycles.max_bounces = 3; sc.cycles.diffuse_bounces = 2
sc.view_settings.view_transform = os.environ.get('VIEW', 'Standard'); sc.view_settings.look = 'AgX - Medium High Contrast' if 'AgX - Medium High Contrast' in [l.name for l in []] else 'None'
sc.view_settings.exposure = 0.0
sc.render.resolution_x = int(os.environ.get('W', 960)); sc.render.resolution_y = int(os.environ.get('H', 540))
VIEWS = {
 'menu': (L.CAMP['menu_cam'], L.CAMP['menu_look'], 70),
 'gate': ((3.2, -24.5, 1.62), (4.6, -18.6, 1.9), 70),
 'disc': ((-3.2, -22.2, 1.55), (-4.7, -20.3, 0.95), 60),
 'court': ((0.0, -15.6, 2.07), (0.0, 8.0, 3.2), 72),
 'hall': ((-8.2, 0.2, 2.37), (-15.5, -2.4, 2.2), 72),
 'terrace': ((25.8, 6.8, 4.12), (24.0, 13.4, 3.2), 72),
 'wheel': ((12.4, 7.8, 2.07), (17.6, 13.0, 2.4), 72),
 'gears': ((14.2, 12.4, 2.07), (16.2, 12.4, 2.3), 70),
 'sanct': ((0.0, 13.9, 3.27), (0.0, 20.0, 2.8), 75),
 'pool': (L.END_CAMERA['pos'], L.END_CAMERA['look'], 65),
 'aerial': ((-70.0, -120.0, 85.0), (6.0, -6.0, 0.0), 50),
 'camp': ((3.5, -36.5, 1.62), (-4.5, -29.6, 0.9), 70),
 'dial': ((5.7, -20.2, 1.85), (5.7, -18.8, 1.78), 50),
 'lever': ((7.0, -19.8, 1.6), (7.75, -18.7, 1.4), 50),
 'refgate': ((4.2, -24.2, 1.62), (4.6, -18.6, 2.0), 66),
 'side': ((9.4, -7.2, 2.07), (16.2, -4.3, 1.9), 70),
 'diorama': ((0.0, 14.4, 3.4), (0.0, 19.4, 2.3), 66),
 'workshop': ((11.2, 11.0, 2.07), (15.5, 15.5, 1.9), 72),
}
VIEWS.update({
 # the user's in-game screenshots: camp looking up over the south wall, camp edge looking west into the forest
 'camp_n': ((-2.0, -31.0, 1.62), (6.0, -14.0, 9.0), 66),
 'camp_w': ((-6.0, -36.0, 1.62), (-50.0, -44.0, 8.0), 66),
 'camp_s': ((1.0, -37.0, 1.62), (6.0, -80.0, 10.0), 66),
 'court_n': ((2.0, -12.0, 2.07), (6.0, 30.0, 12.0), 70),
 'terrace_e': ((24.0, -2.0, 4.12), (70.0, 4.0, 8.0), 70),
 # story pages (StoryIntro): the temple in its days (water running), the closed gate in the mist, the survey camp,
 # sunlight reaching the hall of light; plus the terrace stair passage seen from the top (stairs check)
 'story0': (L.END_CAMERA['pos'], L.END_CAMERA['look'], 62),
 'story1': ((4.0, -41.0, 10.5), (0.0, -4.0, 3.2), 56),
 'story2': ((5.6, -39.6, 2.1), (-3.6, -29.4, 1.2), 64),
 'story3': ((-8.2, 0.2, 2.37), (-15.5, -2.4, 2.4), 74),
 'tstairs': ((21.6, -4.3, 4.12), (15.0, -4.3, 1.2), 72),
 # expansion (chapter II/III areas)
 'x_camp': ((-4.2, 13.0, -2.88), (-1.5, 18.5, -3.9), 74),
 'x_stele': ((1.6, 13.0, -2.88), (3.9, 17.4, -3.4), 72),
 'x_c1': ((-13.2, -1.2, -2.88), (-8.5, 6.0, -3.6), 74),
 'x_gallery': ((-15.0, -1.2, -2.88), (-17.0, -8.5, -3.8), 72),
 'x_altar': ((2.4, 20.5, 3.27), (5.2, 24.4, 1.6), 66),
 'x_altarstair': ((5.2, 22.9, 1.0), (5.2, 26.0, -0.6), 74),
 'x_pool': ((-3.8, -9.6, 2.07), (0.0, -4.0, -0.3), 70),
 'x_shortcut': ((-10.6, 6.6, 2.07), (-7.2, 9.4, 0.3), 66),
 'x_fallwalk': ((27.0, 24.6, 4.12), (31.0, 24.8, 4.2), 70),
 'x_alcove': ((30.2, 25.2, 4.12), (30.2, 28.4, 4.0), 76),
 'x_obs': ((26.2, 35.4, 12.42), (33.0, 28.0, 10.6), 72),
 'x_obs_view': ((28.4, 27.8, 12.42), (0.0, -6.0, 0.0), 60),
 'x_postern': ((-14.0, 16.0, 2.07), (-19.7, 16.0, 1.6), 70),
 'x_forest0': ((-24.0, 16.0, 2.1), (-30.0, 16.0, 1.6), 72),
 'x_junction': ((-34.5, 16.0, 2.3), (-38.0, 16.0, 1.4), 72),
 'x_stairtree': ((-41.0, 25.8, 2.4), (-47.5, 25.0, 5.0), 74),
 'x_canopy': ((-46.3, 28.6, 14.6), (-57.0, 31.0, 13.6), 72),
 'x_garden': ((-9.6, 21.0, 2.07), (-15.0, 13.0, 1.4), 74),
 'x_court_n': ((-3.0, 2.0, 2.07), (-7.4, 9.4, 0.4), 70),
})
if os.environ.get('XVIEWS'):                     # ad-hoc views: {"name": [[x,y,z],[tx,ty,tz],fov], ...}
    import json
    VIEWS.update({k: (tuple(v[0]), tuple(v[1]), v[2]) for k, v in json.loads(os.environ['XVIEWS']).items()})
which = ARGS[1].split(',') if len(ARGS) > 1 else list(VIEWS)
cam = bpy.data.objects.new('Cam', bpy.data.cameras.new('Cam')); sc.collection.objects.link(cam); sc.camera = cam
os.makedirs('/home/claude/work/out/preview', exist_ok=True)
FOG = float(os.environ.get('FOG', 0))          # Unity ExponentialSquared fog density emulated from the depth pass
if FOG:
    sc.view_layers[0].use_pass_z = True
    sc.render.image_settings.media_type = 'MULTI_LAYER_IMAGE'
    sc.render.image_settings.file_format = 'OPEN_EXR_MULTILAYER'
    sc.render.image_settings.color_depth = '32'


def apply_fog(exr, png, density, colour_srgb=(0.66, 0.76, 0.74)):
    import OpenEXR, numpy as np
    from PIL import Image
    ch = {}
    with OpenEXR.File(exr, separate_channels=True) as f:
        for part in f.parts:            # Blender writes one EXR part per pass
            ch.update({k: v for k, v in part.channels.items()})
    pick = lambda suf: next(v.pixels for k, v in ch.items() if k.endswith(suf))
    rgb = np.stack([pick('Combined.R'), pick('Combined.G'), pick('Combined.B')], -1).astype(np.float64)
    z = pick('Depth.Z').astype(np.float64)
    lin = lambda c: np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    fogc = lin(np.array(colour_srgb))
    f_ = 1.0 - np.exp(-(density * z) ** 2)
    f_ = np.where(z > 1e6, 0.0, f_)[..., None]        # Unity does not fog the skybox
    out = rgb * (1 - f_) + fogc * f_
    out = np.clip(out, 0, 1)
    srgb = np.where(out <= 0.0031308, out * 12.92, 1.055 * out ** (1 / 2.4) - 0.055)
    Image.fromarray((srgb * 255 + 0.5).astype(np.uint8)).save(png)


for k in which:
    p, t, fov = VIEWS[k]
    cam.location = Vector(p); d = Vector(t) - Vector(p)
    cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler(); cam.data.angle = math.radians(fov)
    cam.data.clip_end = 260 if FOG else 400                 # the game camera's far clip
    png = f'/home/claude/work/out/preview/{k}_{state}{"_fog" if FOG else ""}.png'
    sc.render.filepath = png[:-4] + '.exr' if FOG else png
    bpy.ops.render.render(write_still=True)
    if FOG:
        fogc = tuple(float(v) for v in os.environ['FOGC'].split(',')) if os.environ.get('FOGC') else (0.66, 0.76, 0.74)
        apply_fog(png[:-4] + '.exr', png, FOG, fogc)
        os.remove(png[:-4] + '.exr')
    print('rendered', k)
