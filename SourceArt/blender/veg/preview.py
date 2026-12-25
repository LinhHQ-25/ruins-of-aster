"""Preview renders for the vegetation module (Cycles, headless).

    python3 /home/claude/work/blender/veg/preview.py trees|small|cliff|edge|all [samples]

Writes PNGs to /home/claude/work/blender/veg/check/.
Lighting: warm sun 42 deg elevation from the south-west, gradient sky, material-level
distance haze (preview only; the module's own materials stay fog-free).
"""
import os
import sys
import math
import time

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import veg            # noqa: E402
import veg_mat as M   # noqa: E402

CHECK = os.path.join(HERE, "check")
TEX = "/home/claude/work/tex"
HORIZON = '#B7D7EE'
ZENITH = '#4A8FE0'


# ---------------------------------------------------------------- scene
def new_scene(res=(960, 540), samples=48):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 4
    sc.cycles.diffuse_bounces = 2
    sc.cycles.glossy_bounces = 1
    sc.cycles.transmission_bounces = 2
    sc.cycles.transparent_max_bounces = 32
    sc.cycles.use_adaptive_sampling = True
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = False
    sc.view_settings.view_transform = 'Standard'
    sc.view_settings.look = 'None'
    sc.view_settings.exposure = -0.35
    sc.view_settings.gamma = 1.0
    # world: gradient sky
    w = bpy.data.worlds.new("Sky")
    sc.world = w
    nt = w.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Generated'], sep.inputs[0])
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = M.hex_lin(HORIZON)
    ramp.color_ramp.elements[1].position = 0.55
    ramp.color_ramp.elements[1].color = M.hex_lin(ZENITH)
    mr = nt.nodes.new('ShaderNodeMapRange')
    mr.inputs['From Min'].default_value = -0.05
    mr.inputs['From Max'].default_value = 1.0
    nt.links.new(sep.outputs['Z'], mr.inputs['Value'])
    nt.links.new(mr.outputs['Result'], ramp.inputs['Fac'])
    bg = nt.nodes.new('ShaderNodeBackground')
    bg.inputs['Strength'].default_value = 1.0
    nt.links.new(ramp.outputs['Color'], bg.inputs['Color'])
    out = nt.nodes.new('ShaderNodeOutputWorld')
    nt.links.new(bg.outputs[0], out.inputs['Surface'])
    # sun from the south-west, 42 deg elevation
    el, az = math.radians(42), math.radians(225)
    to_sun = Vector((math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el)))
    ld = bpy.data.lights.new("Sun", 'SUN')
    ld.energy = 3.6
    ld.color = (1.0, 0.90, 0.76)
    ld.angle = math.radians(1.5)
    sun = bpy.data.objects.new("Sun", ld)
    sun.rotation_euler = to_sun.to_track_quat('Z', 'Y').to_euler()
    sc.collection.objects.link(sun)
    return sc


def camera(loc, target, lens=35):
    cd = bpy.data.cameras.new("Cam")
    cd.lens = lens
    cd.clip_end = 2000
    cam = bpy.data.objects.new("Cam", cd)
    cam.location = loc
    d = Vector(target) - Vector(loc)
    cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.collection.objects.link(cam)
    bpy.context.scene.camera = cam
    return cam


def _tiled_mat(name, tex, tile, fallback='#7FA043', rough=0.9):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    b = nt.nodes.new('ShaderNodeBsdfPrincipled')
    b.inputs['Roughness'].default_value = rough
    nt.links.new(b.outputs[0], out.inputs['Surface'])
    path = os.path.join(TEX, tex + "_A.png")
    if os.path.exists(path):
        tc = nt.nodes.new('ShaderNodeTexCoord')
        mp = nt.nodes.new('ShaderNodeMapping')
        mp.inputs['Scale'].default_value = (1 / tile, 1 / tile, 1 / tile)
        nt.links.new(tc.outputs['Object'], mp.inputs['Vector'])
        ti = nt.nodes.new('ShaderNodeTexImage')
        ti.image = bpy.data.images.load(path, check_existing=True)
        nt.links.new(mp.outputs['Vector'], ti.inputs['Vector'])
        nt.links.new(ti.outputs['Color'], b.inputs['Base Color'])
        npath = os.path.join(TEX, tex + "_N.png")
        if os.path.exists(npath):
            tn = nt.nodes.new('ShaderNodeTexImage')
            tn.image = bpy.data.images.load(npath, check_existing=True)
            tn.image.colorspace_settings.name = 'Non-Color'
            nt.links.new(mp.outputs['Vector'], tn.inputs['Vector'])
            nm = nt.nodes.new('ShaderNodeNormalMap')
            nm.space = 'OBJECT'
            nm.inputs['Strength'].default_value = 0.0
            nt.links.new(tn.outputs['Color'], nm.inputs['Color'])
    else:
        b.inputs['Base Color'].default_value = M.hex_lin(fallback)
    return m


def ground(size=400, tex="T_GroundGrass", tile=4.0):
    me = bpy.data.meshes.new("Ground")
    h = size / 2
    me.from_pydata([(-h, -h, 0), (h, -h, 0), (h, h, 0), (-h, h, 0)], [], [(0, 1, 2, 3)])
    ob = bpy.data.objects.new("Ground", me)
    me.materials.append(_tiled_mat("PV_Ground", tex, tile))
    bpy.context.scene.collection.objects.link(ob)
    return ob


def box(name, size, loc, mat_name="PV_Sandstone", tex="T_Sandstone", tile=2.0):
    import bmesh
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= size[0]
        v.co.y *= size[1]
        v.co.z = (v.co.z + 0.5) * size[2]
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=0.05, segments=2, affect='EDGES')
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    ob = bpy.data.objects.new(name, me)
    ob.location = loc
    me.materials.append(_tiled_mat(mat_name, tex, tile))
    bpy.context.scene.collection.objects.link(ob)
    return ob


def place(ob, loc, rot_z=0.0):
    ob.location = loc
    ob.rotation_euler = (0, 0, rot_z)
    return ob


# ---------------------------------------------------------------- haze
def add_haze(start=12.0, half=70.0, colour=HORIZON, strength=1.0, height_fall=0.0):
    """Insert a distance-haze mix into every material (preview only)."""
    k = math.log(2) / half
    hc = M.hex_lin(colour)
    for m in bpy.data.materials:
        nt = m.node_tree
        if nt is None:
            continue
        out = next((n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL'), None)
        if out is None or not out.inputs['Surface'].is_linked:
            continue
        cut = nt.nodes.get('CUTOUT_MIX')
        if cut is not None:
            target_in = cut.inputs[2]
        else:
            target_in = out.inputs['Surface']
        src = target_in.links[0].from_socket
        cam = nt.nodes.new('ShaderNodeCameraData')
        sub = nt.nodes.new('ShaderNodeMath')
        sub.operation = 'SUBTRACT'
        sub.use_clamp = True
        nt.links.new(cam.outputs['View Distance'], sub.inputs[0])
        sub.inputs[1].default_value = start
        mul = nt.nodes.new('ShaderNodeMath')
        mul.operation = 'MULTIPLY'
        mul.inputs[1].default_value = -k
        nt.links.new(sub.outputs[0], mul.inputs[0])
        ex = nt.nodes.new('ShaderNodeMath')
        ex.operation = 'EXPONENT'
        nt.links.new(mul.outputs[0], ex.inputs[0])
        inv = nt.nodes.new('ShaderNodeMath')
        inv.operation = 'SUBTRACT'
        inv.inputs[0].default_value = 1.0
        nt.links.new(ex.outputs[0], inv.inputs[1])
        em = nt.nodes.new('ShaderNodeEmission')
        em.inputs['Color'].default_value = hc
        em.inputs['Strength'].default_value = strength
        mx = nt.nodes.new('ShaderNodeMixShader')
        nt.links.new(inv.outputs[0], mx.inputs['Fac'])
        nt.links.new(src, mx.inputs[1])
        nt.links.new(em.outputs[0], mx.inputs[2])
        nt.links.new(mx.outputs[0], target_in)


# ---------------------------------------------------------------- labels
def render(path, labels=None):
    sc = bpy.context.scene
    sc.render.filepath = path
    t = time.time()
    bpy.ops.render.render(write_still=True)
    print("rendered", path, round(time.time() - t, 1), "s", flush=True)
    if labels:
        draw_labels(path, labels)


def draw_labels(path, labels):
    from bpy_extras.object_utils import world_to_camera_view
    from PIL import Image, ImageDraw, ImageFont
    sc = bpy.context.scene
    im = Image.open(path).convert('RGB')
    d = ImageDraw.Draw(im)
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 13)
    except Exception:
        font = ImageFont.load_default()
    W, H = im.size
    for text, pos in labels:
        co = world_to_camera_view(sc, sc.camera, Vector(pos))
        x, y = co.x * W, (1 - co.y) * H
        tw = d.textlength(text, font=font)
        d.rectangle([x - tw / 2 - 3, y - 1, x + tw / 2 + 3, y + 16], fill=(16, 36, 40))
        d.text((x - tw / 2, y), text, fill=(241, 227, 198), font=font)
    im.save(path)


def tri_label(ob, extra=""):
    return "%s %d%s" % (extra, ob['tris'], "")


# ---------------------------------------------------------------- sheets
def sheet_trees(samples=48):
    sc = new_scene((1280, 640), samples)
    ground(tex="T_GroundGrass")
    items = [
        ("broadleaf L0", lambda: veg.tree_broadleaf(1, 8.0, 0)),
        ("broadleaf L1", lambda: veg.tree_broadleaf(1, 8.0, 1)),
        ("broadleaf L2", lambda: veg.tree_broadleaf(1, 8.0, 2)),
        ("young", lambda: veg.tree_young(3, 4.5, 0)),
        ("tall L0", lambda: veg.tree_tall(2, 14.0, 0)),
        ("tall L1", lambda: veg.tree_tall(2, 14.0, 1)),
        ("tall L2", lambda: veg.tree_tall(2, 14.0, 2)),
        ("far_tree", lambda: veg.far_tree(4, 12.0)),
    ]
    xs = [-33, -23, -14, -6.5, 2.5, 13, 23, 32.5]
    labels = []
    for (nm, fn), x in zip(items, xs):
        ob = fn()
        place(ob, (x, 0, 0))
        labels.append(("%s  %d" % (nm, ob['tris']), (x, -5.0, -0.8)))
    camera((0, -66, 7), (0, 0, 6.2), lens=30)
    add_haze(start=40, half=160)
    render(os.path.join(CHECK, "sheet_trees.png"), labels)


def sheet_small(samples=48):
    sc = new_scene((1280, 640), samples)
    ground(tex="T_GroundGrass")
    labels = []
    row0 = [
        ("bush L0", lambda: veg.bush(5, 1.2, 0)),
        ("bush L1", lambda: veg.bush(6, 1.2, 1)),
        ("fern", lambda: veg.fern(6, 0.8)),
        ("fern", lambda: veg.fern(11, 0.8)),
        ("leafy_plant", lambda: veg.leafy_plant(7, 0.7)),
        ("grass", lambda: veg.grass_tuft(8, 0.4)),
        ("grass", lambda: veg.grass_tuft(21, 0.45)),
        ("flowers", lambda: veg.flowers(9)),
        ("flowers", lambda: veg.flowers(10)),
        ("flowers", lambda: veg.flowers(12)),
        ("reeds", lambda: veg.reeds(10)),
    ]
    x = -7.2
    for nm, fn in row0:
        ob = fn()
        w = max(ob.dimensions.x, 0.6)
        x += w / 2
        place(ob, (x, 0, 0))
        labels.append(("%s %d" % (nm, ob['tris']), (x, -0.9, -0.15)))
        x += w / 2 + 0.35
    # row 1: rocks, lily pads, ivy on a block
    row1 = [
        ("rock boulder", lambda: veg.rock(14, 1.2, 'boulder')),
        ("rock flat", lambda: veg.rock(15, 1.2, 'flat')),
        ("rock slab", lambda: veg.rock(16, 1.2, 'slab')),
        ("rock L1", lambda: veg.rock(14, 1.2, 'boulder', lod=1)),
        ("lily_pads", lambda: veg.lily_pads(13, 0.9, 7)),
    ]
    x = -7.5
    for nm, fn in row1:
        ob = fn()
        w = max(ob.dimensions.x, 0.8)
        x += w / 2
        place(ob, (x, 3.2, 0))
        labels.append(("%s %d" % (nm, ob['tris']), (x, 2.2, -0.15)))
        x += w / 2 + 0.5
    # ivy curtain + strand on a sandstone block
    box("Wall", (3.2, 0.8, 2.6), (4.6, 4.2, 0))
    ivy = veg.ivy_curtain(2.8, 2.6, 11)
    place(ivy, (4.6, 3.8, 0))
    labels.append(("ivy_curtain %d" % ivy['tris'], (4.6, 3.0, -0.2)))
    st = veg.ivy_strand([(6.4, 3.75, 2.55), (6.9, 3.72, 2.0), (7.5, 3.8, 2.5)], 12)
    labels.append(("ivy_strand %d" % st['tris'], (7.4, 3.4, 2.9)))
    camera((0.2, -9.5, 3.6), (0.2, 1.8, 0.55), lens=32)
    add_haze(start=30, half=120)
    render(os.path.join(CHECK, "sheet_small.png"), labels)


def sheet_cliff(samples=48):
    sc = new_scene((1280, 640), samples)
    ground(tex="T_GroundGrass")
    labels = []
    for i, s in enumerate((17, 18)):
        c = veg.cliff_segment(12, 10, s)
        place(c, (-6 + 12 * i, 6, 0))
        g = veg.ledge_greenery(c, s)
        place(g, (-6 + 12 * i, 6, 0))
        labels.append(("cliff %d + greenery %d" % (c['tris'], g['tris']), (-6 + 12 * i, 4.5, -0.8)))
    for k, (kind, x, sz) in enumerate((("boulder", -8, 1.6), ("slab", -3, 1.3), ("flat", 3, 1.5), ("boulder", 8, 2.2))):
        r = veg.rock(30 + k, sz, kind)
        place(r, (x, 2.5, 0), k * 0.7)
    camera((0, -20, 5.0), (0, 6, 4.6), lens=30)
    add_haze(start=40, half=150)
    render(os.path.join(CHECK, "sheet_cliff.png"), labels)


def scene_edge(samples=64, res=(1280, 720), name="forest_edge.png", cam=None):
    """Forest edge: sandstone wall with ivy and base planting, broadleaf trees behind,
    tall trees further back, far-tree ring in haze."""
    sc = new_scene(res, samples)
    ground(tex="T_GroundGrass")
    # wall 6 m high, 14 m long, facing -Y at y = 0
    box("Wall", (14.0, 1.4, 6.0), (0, 0.7, 0))
    box("Cap", (14.4, 1.6, 0.35), (0, 0.7, 6.0))
    box("Pillar", (1.6, 1.8, 6.8), (-4.2, 0.6, 0))
    # ivy
    for x, w, h, s in ((-1.5, 3.4, 6.3, 1), (3.8, 2.6, 6.3, 2), (-6.2, 1.8, 6.3, 3)):
        iv = veg.ivy_curtain(w, h, s)
        place(iv, (x, -0.0, 0))
    veg.ivy_strand([(-5.0, -0.25, 6.6), (-4.2, -0.32, 6.25), (-3.4, -0.25, 6.6)], 5)
    # base planting
    import numpy as np
    rng = np.random.default_rng(7)
    for i in range(7):
        b = veg.bush(i, rng.uniform(0.9, 1.4), 0)
        place(b, (rng.uniform(-6.8, 6.8), -rng.uniform(0.4, 1.1), 0), rng.uniform(0, 6.28))
    for i in range(9):
        f = veg.fern(20 + i, rng.uniform(0.6, 0.9))
        place(f, (rng.uniform(-6.8, 6.8), -rng.uniform(0.3, 1.6), 0), rng.uniform(0, 6.28))
    for i in range(5):
        f = veg.leafy_plant(40 + i, rng.uniform(0.5, 0.8))
        place(f, (rng.uniform(-6.5, 6.5), -rng.uniform(0.4, 1.8), 0), rng.uniform(0, 6.28))
    for i in range(30):
        g = veg.grass_tuft(60 + i, rng.uniform(0.3, 0.5))
        place(g, (rng.uniform(-7.5, 7.5), -rng.uniform(0.2, 4.0), 0), rng.uniform(0, 6.28))
    for i in range(8):
        f = veg.flowers(100 + i)
        place(f, (rng.uniform(-6.5, 6.5), -rng.uniform(1.0, 4.0), 0), rng.uniform(0, 6.28))
    for k, (x, y, sz, kind) in enumerate(((5.8, -1.5, 1.1, 'boulder'), (-2.6, -2.2, 0.8, 'flat'))):
        place(veg.rock(50 + k, sz, kind), (x, y, 0), k)
    # broadleaf trees behind the wall
    for i, (x, y, h) in enumerate(((-5.5, 4.0, 8.5), (0.5, 5.5, 9.0), (6.5, 3.5, 8.0), (11.0, 7.0, 8.5))):
        t = veg.tree_broadleaf(10 + i, h, 0)
        place(t, (x, y, 0), i * 1.3)
    # tall trees further back
    for i, (x, y, h) in enumerate(((-13, 16, 15), (-3, 20, 16), (8, 18, 14.5), (17, 22, 15.5), (-20, 24, 14))):
        t = veg.tree_tall(30 + i, h, 1 if y > 19 else 0)
        place(t, (x, y, 0), i * 0.9)
    # far ring in haze
    for i in range(18):
        x = -55 + i * 6.5 + rng.uniform(-1.5, 1.5)
        y = 40 + rng.uniform(0, 14)
        t = veg.far_tree(200 + i, rng.uniform(11, 16))
        place(t, (x, y, 0), rng.uniform(0, 6.28))
    # cliffs at the back left
    for i in range(3):
        c = veg.cliff_segment(12, 10, 70 + i)
        place(c, (-30 + 12 * i, 30, 0))
    if cam is None:
        camera((-2.0, -13.0, 1.62), (0.8, 4.0, 4.9), lens=24)
    else:
        camera(*cam)
    add_haze(start=10, half=48)
    render(os.path.join(CHECK, name))


if __name__ == "__main__":
    args = [a for a in sys.argv[1:]]
    which = args[0] if args else "all"
    samples = int(args[1]) if len(args) > 1 else 48
    os.makedirs(CHECK, exist_ok=True)
    if which in ("trees", "all"):
        sheet_trees(samples)
    if which in ("small", "all"):
        sheet_small(samples)
    if which in ("cliff", "all"):
        sheet_cliff(samples)
    if which in ("edge", "all"):
        scene_edge(max(samples, 48))
