"""render_icons.py — inventory icons rendered from the SAME meshes the game uses (Blender Cycles), the AR card,
and a check render of the disc's back exactly as the in-game viewer shows it after "Lật mặt sau".

Run:  python3 render_icons.py            (needs build/world.blend from build_world.py --save-blend)
Out:  /home/claude/work/icons_out/{Journal,Flashlight,Disc,Gear0,Gear1,Gear2,Handle,Note0}.png  (512², transparent)
      /home/claude/work/icons_out/card/disc_front.png, disc_back_viewer.png
"""
import bpy, sys, math, os
from mathutils import Vector, Matrix
sys.path.insert(0, '/home/claude/work/blender/world'); sys.path.insert(0, '/home/claude/work/blender/props')
import matlib

OUT = '/home/claude/work/icons_out'
os.makedirs(OUT + '/card', exist_ok=True)
bpy.ops.wm.open_mainfile(filepath='/home/claude/work/build/world.blend')
for m in list(bpy.data.materials):
    m['aster_built'] = False

ITEMS = {'I_Journal': 'Journal', 'I_Flashlight': 'Flashlight', 'I_Disc': 'Disc', 'I_Gear0': 'Gear0', 'I_Gear1': 'Gear1',
         'I_Gear2': 'Gear2', 'I_Handle': 'Handle', 'I_Note0': 'Note0',
         # every satchel item now shows the mesh it is in the world (the old line icons did not match what was picked up)
         'I_RubKit': 'RubKit', 'I_StarRule': 'StarRule', 'I_SealHalf0': 'SealHalf', 'I_TabletCrate': 'Tablets',
         'I_Backpack': 'Backpack'}
# the six gears of the two-stage train, named by tooth count (I_Gear<k> has Puzzle.GearTeeth[k] teeth)
for k, teeth in enumerate((12, 16, 20, 24, 28, 32)):
    ITEMS[f'I_Gear{k}'] = f'GearT{teeth}'

sc = bpy.data.scenes.new('Icons')
bpy.context.window.scene = sc
sc.render.engine = 'CYCLES'
sc.cycles.device = 'CPU'
sc.cycles.samples = int(os.environ.get('SAMPLES', 48))
sc.cycles.use_denoising = True
sc.render.film_transparent = True
sc.render.resolution_x = sc.render.resolution_y = 512
sc.view_settings.view_transform = 'Standard'
sc.view_settings.exposure = 0.05
sc.render.image_settings.file_format = 'PNG'
sc.render.image_settings.color_mode = 'RGBA'
w = bpy.data.worlds.new('IconWorld')
sc.world = w
w.use_nodes = True
nt = w.node_tree
env = nt.nodes.new('ShaderNodeTexEnvironment')
env.image = bpy.data.images.load('/home/claude/work/tex/T_Sky_A.png')
nt.links.new(env.outputs[0], nt.nodes['Background'].inputs[0])
nt.nodes['Background'].inputs[1].default_value = 0.55


def light(name, kind, energy, rot, color=(1, 1, 1), size=1.0):
    l = bpy.data.lights.new(name, kind)
    l.energy = energy
    l.color = color
    if kind == 'SUN':
        l.angle = math.radians(8)
    else:
        l.size = size
    o = bpy.data.objects.new(name, l)
    sc.collection.objects.link(o)
    o.rotation_euler = [math.radians(a) for a in rot]
    return o


light('Key', 'SUN', 3.2, (48, 8, 35), (1.0, 0.92, 0.8))
light('Fill', 'SUN', 0.9, (65, 0, -140), (0.7, 0.85, 1.0))
light('Rim', 'SUN', 1.6, (110, 0, 190), (1.0, 0.85, 0.6))
cam = bpy.data.objects.new('Cam', bpy.data.cameras.new('Cam'))
sc.collection.objects.link(cam)
sc.camera = cam
cam.data.type = 'ORTHO'


def isolate(src):
    """Copy the item (mesh data shared) into the icon scene at the origin, keeping its own orientation."""
    o = bpy.data.objects.new(src.name + '_icon', src.data)
    sc.collection.objects.link(o)
    o.matrix_world = Matrix.Translation(-src.matrix_world.translation) @ src.matrix_world
    matlib.ensure_all([o])
    for s in o.material_slots:
        if s.material:
            matlib.make(s.material.name)
    return o


def frame(o, direction, up=Vector((0, 0, 1)), margin=1.1):
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for c in o.bound_box]
    c = sum(pts, Vector()) / 8
    d = Vector(direction).normalized()
    cam.location = c + d * 5.0
    cam.rotation_euler = (-d).to_track_quat('-Z', 'Y' if abs(d.z) < 0.99 else 'Y').to_euler()
    if abs(d.z) > 0.99:
        # looking straight down/up: align camera up with the requested axis
        z = -d
        x = up.cross(-z).normalized() if up.cross(-z).length > 1e-6 else Vector((1, 0, 0))
        y = (-z).cross(x)
        R = Matrix((x, y, -z)).transposed()
        cam.rotation_euler = R.to_euler()
    bpy.context.view_layer.update()
    inv = cam.matrix_world.inverted()
    # frame the actual vertices (not the bounding box corners): the item fills the icon
    mw = o.matrix_world
    loc = [inv @ (mw @ v.co) for v in o.data.vertices] if o.type == 'MESH' and len(o.data.vertices) else [inv @ p for p in pts]
    xs = [p.x for p in loc]
    ys = [p.y for p in loc]
    cam.data.ortho_scale = max(max(xs) - min(xs), max(ys) - min(ys)) * margin
    cam.data.shift_x = ((max(xs) + min(xs)) / 2) / cam.data.ortho_scale
    cam.data.shift_y = ((max(ys) + min(ys)) / 2) / cam.data.ortho_scale
    cam.data.clip_end = 20


views = {'Journal': (0.2, -0.5, 1.0), 'Flashlight': (0.4, -0.75, 0.75), 'Disc': (0.25, -0.55, 1.0), 'Gear0': (0.3, -0.6, 1.0),
         'Gear1': (0.3, -0.6, 1.0), 'Gear2': (0.3, -0.6, 1.0), 'Handle': (0.3, -0.6, 1.0), 'Note0': (0.2, -0.45, 1.0),
         'RubKit': (0.35, -0.6, 0.8), 'StarRule': (0.25, -0.55, 1.0), 'SealHalf': (0.35, -0.6, 0.8), 'Tablets': (0.45, -0.7, 0.7),
         'Backpack': (0.55, -0.8, 0.45)}
for teeth in (12, 16, 20, 24, 28, 32):
    views[f'GearT{teeth}'] = (0.3, -0.6, 1.0)
only = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
for src_name, out in ITEMS.items():
    if only and out not in only and 'icons' not in only:
        continue
    src = bpy.data.objects.get(src_name)
    if src is None:
        print('missing', src_name)
        continue
    o = isolate(src)
    for other in sc.objects:
        if other.type == 'MESH':
            other.hide_render = other is not o
    frame(o, views[out])
    sc.render.filepath = f'{OUT}/{out}.png'
    bpy.ops.render.render(write_still=True)
    print('icon', out)

# ---- the two torch lenses: a bronze ring holding a clear (focus) or violet (UV) glass
def lens_icon(name, tint):
    if only and name not in only and 'icons' not in only:
        return
    bpy.ops.mesh.primitive_torus_add(major_radius=0.05, minor_radius=0.008, major_segments=40, minor_segments=10)
    ring = bpy.context.active_object
    bpy.ops.mesh.primitive_cylinder_add(radius=0.047, depth=0.006, vertices=40)
    glass = bpy.context.active_object
    bpy.ops.mesh.primitive_cube_add(size=1)
    tab = bpy.context.active_object
    tab.scale = (0.03, 0.012, 0.006)
    tab.location = (0.062, 0, 0)
    # plain bronze (the game material multiplies by the baked vertex colour, which these primitives do not have)
    bron = bpy.data.materials.get('IconBronze') or bpy.data.materials.new('IconBronze')
    bron.use_nodes = True
    pb = bron.node_tree.nodes['Principled BSDF']
    pb.inputs['Base Color'].default_value = (0.62, 0.42, 0.17, 1.0)
    pb.inputs['Metallic'].default_value = 0.9
    pb.inputs['Roughness'].default_value = 0.35
    gm = bpy.data.materials.new(name + '_glass')
    gm.use_nodes = True
    b = gm.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = tint
    b.inputs['Roughness'].default_value = 0.05
    b.inputs['Transmission Weight'].default_value = 0.85
    b.inputs['Emission Color'].default_value = tint
    b.inputs['Emission Strength'].default_value = 0.35
    for o_ in (ring, tab):
        o_.data.materials.clear()
        if bron:
            o_.data.materials.append(bron)
    glass.data.materials.clear()
    glass.data.materials.append(gm)
    for o_ in (ring, glass, tab):
        for uc in list(o_.users_collection):
            uc.objects.unlink(o_)
        sc.collection.objects.link(o_)
    bpy.ops.object.select_all(action='DESELECT')
    for o_ in (ring, glass, tab):
        o_.select_set(True)
    bpy.context.view_layer.objects.active = ring
    bpy.ops.object.join()
    ring.rotation_euler = (math.radians(70), 0, math.radians(20))
    for other in sc.objects:
        if other.type == 'MESH':
            other.hide_render = other is not ring
    frame(ring, (0.0, -0.3, 1.0))
    sc.render.filepath = f'{OUT}/{name}.png'
    bpy.ops.render.render(write_still=True)
    print('icon', name)


lens_icon('LensFocus', (0.92, 0.95, 1.0, 1.0))
lens_icon('LensUV', (0.55, 0.32, 1.0, 1.0))

# ---- the disc for the AR card and the clue check (same mesh as the pickup)
if '--icons-only' in sys.argv:
    print('done (icons only: the printed AR card is left untouched)')
    sys.exit(0)
src = bpy.data.objects['I_Disc']
o = bpy.data.objects.new('DiscCard', src.data)
sc.collection.objects.link(o)
o.matrix_world = Matrix.Identity(4)           # mesh space: front +Z, image up +Y (see mechs.disc_item)
for other in sc.objects:
    if other.type == 'MESH':
        other.hide_render = other is not o
sc.render.resolution_x = sc.render.resolution_y = 1024
frame(o, (0, 0, 1), up=Vector((0, 1, 0)), margin=1.04)
sc.render.filepath = OUT + '/card/disc_front.png'
bpy.ops.render.render(write_still=True)
# back as the in-game viewer shows it after the flip (rotation 180° about image-up = mesh +Y): camera under the disc, up = +Y
frame(o, (0, 0, -1), up=Vector((0, 1, 0)), margin=1.04)
sc.render.filepath = OUT + '/card/disc_back_viewer.png'
bpy.ops.render.render(write_still=True)
print('done')
