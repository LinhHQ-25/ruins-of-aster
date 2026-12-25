"""Preview helpers for the props contact sheets (NOT needed by the game build).

Creates simple Principled-BSDF preview materials for the contract material names
(uses /home/claude/work/tex/T_<Name>_A.png when present, otherwise a procedural
stand-in), a warm afternoon sun from the south-west (~42 deg) + sky, a ground
plane, cameras and a PIL label overlay.  Import has no side effects.
"""
import math
import os

import bpy
import numpy as np
from mathutils import Vector

TEX_DIR = '/home/claude/work/tex'

# name: (fallback sRGB colour, dark variant, roughness, metallic, tile size in metres, kind)
MATS = {
    'M_Wood': ('#7A4A26', '#4A2A14', 0.72, 0.0, 1.0, 'wood'),
    'M_WoodDark': ('#4A2C18', '#2A170B', 0.75, 0.0, 1.0, 'wood'),
    'M_Bronze': ('#C49250', '#7A5426', 0.38, 1.0, 0.5, 'metal'),
    'M_Iron': ('#4A4846', '#262524', 0.55, 0.85, 0.5, 'metal'),
    'M_Canvas': ('#E6D3AA', '#CDB98F', 0.9, 0.0, 1.0, 'fabric'),
    'M_Rope': ('#B8986A', '#8A6E45', 0.9, 0.0, 0.25, 'rope'),
    'M_Terracotta': ('#B5653A', '#94502D', 0.8, 0.0, 0.5, 'clay'),
    'M_Leather': ('#7A4528', '#4E2A16', 0.6, 0.0, 0.25, 'fabric'),
    'M_Cloth': ('#2F6466', '#24494B', 0.92, 0.0, 0.5, 'fabric'),
    'M_Paper': ('#EBDDBB', '#D8C49A', 0.85, 0.0, 1.0, 'paper'),
    'M_Glass': ('#FFF4DC', '#FFF4DC', 0.08, 0.0, 1.0, 'glass'),
    'M_Flame': ('#FFB547', '#FF8A2A', 0.5, 0.0, 1.0, 'flame'),
    'M_Sandstone': ('#D9BC8C', '#B89A6C', 0.85, 0.0, 2.0, 'clay'),
    'M_Banner': ('#1E4A4C', '#163638', 0.9, 0.0, 1.0, 'banner'),
    'M_Ground': ('#CDB287', '#A88E68', 0.95, 0.0, 2.0, 'clay'),
}


def _lin(h):
    h = h.lstrip('#')
    c = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    c = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return (c[0], c[1], c[2], 1.0)


def _tex_path(name):
    p = os.path.join(TEX_DIR, 'T_%s_A.png' % name[2:])
    return p if os.path.exists(p) else None


def setup_material(m):
    spec = MATS.get(m.name)
    if spec is None:
        return
    c0, c1, rough, metal, tile, kind = spec
    try:
        m.use_nodes = True
    except Exception:
        pass
    nt = m.node_tree
    nt.nodes.clear()
    N = nt.nodes
    Lk = nt.links.new
    out = N.new('ShaderNodeOutputMaterial')
    if kind == 'flame':
        em = N.new('ShaderNodeEmission')
        em.inputs['Color'].default_value = _lin('#FFC260')
        em.inputs['Strength'].default_value = 12.0
        Lk(em.outputs[0], out.inputs['Surface'])
        return
    bs = N.new('ShaderNodeBsdfPrincipled')
    Lk(bs.outputs[0], out.inputs['Surface'])
    bs.inputs['Roughness'].default_value = rough
    bs.inputs['Metallic'].default_value = metal
    if kind == 'glass':
        bs.inputs['Base Color'].default_value = _lin(c0)
        bs.inputs['Transmission Weight'].default_value = 1.0
        bs.inputs['IOR'].default_value = 1.2
        return
    uvn = N.new('ShaderNodeUVMap')
    uvn.uv_map = 'UVMap'
    mp = N.new('ShaderNodeMapping')
    s = 1.0 / tile
    mp.inputs['Scale'].default_value = (s, s, s)
    Lk(uvn.outputs[0], mp.inputs['Vector'])
    tp = _tex_path(m.name)
    if tp:
        im = N.new('ShaderNodeTexImage')
        im.image = bpy.data.images.load(tp, check_existing=True)
        Lk(mp.outputs[0], im.inputs['Vector'])
        albedo = im.outputs['Color']
    else:
        ramp = N.new('ShaderNodeValToRGB')
        ramp.color_ramp.elements[0].color = _lin(c1)
        ramp.color_ramp.elements[1].color = _lin(c0)
        if kind == 'wood':
            sep = N.new('ShaderNodeVectorMath')
            sep.operation = 'MULTIPLY'
            sep.inputs[1].default_value = (1.5, 30.0, 1.0)
            Lk(mp.outputs[0], sep.inputs[0])
            nz = N.new('ShaderNodeTexNoise')
            nz.inputs['Scale'].default_value = 1.0
            nz.inputs['Detail'].default_value = 6.0
            nz.inputs['Distortion'].default_value = 0.6
            Lk(sep.outputs[0], nz.inputs['Vector'])
            ramp.color_ramp.elements[0].position = 0.3
            ramp.color_ramp.elements[1].position = 0.7
        else:
            nz = N.new('ShaderNodeTexNoise')
            nz.inputs['Scale'].default_value = {'fabric': 30.0, 'rope': 60.0, 'metal': 12.0,
                                                'clay': 8.0, 'paper': 20.0, 'banner': 10.0}.get(kind, 10)
            nz.inputs['Detail'].default_value = 4.0
            Lk(mp.outputs[0], nz.inputs['Vector'])
            ramp.color_ramp.elements[0].position = 0.25
            ramp.color_ramp.elements[1].position = 0.75
        Lk(nz.outputs['Fac'], ramp.inputs['Fac'])
        albedo = ramp.outputs['Color']
    # vertex colour: AO (R) and edge wear (G)
    ca = N.new('ShaderNodeVertexColor')
    ca.layer_name = 'Col'
    sp = N.new('ShaderNodeSeparateColor')
    Lk(ca.outputs['Color'], sp.inputs['Color'])
    aomix = N.new('ShaderNodeMix')
    aomix.data_type = 'FLOAT'
    aomix.inputs['A'].default_value = 1.0
    aomix.inputs['Factor'].default_value = 0.8
    Lk(sp.outputs[0], aomix.inputs['B'])
    mul = N.new('ShaderNodeMix')
    mul.data_type = 'RGBA'
    mul.blend_type = 'MULTIPLY'
    mul.inputs['Factor'].default_value = 1.0
    Lk(albedo, mul.inputs['A'])
    Lk(aomix.outputs[0], mul.inputs['B'])
    inv = N.new('ShaderNodeMath')
    inv.operation = 'SUBTRACT'
    inv.inputs[0].default_value = 1.0
    Lk(sp.outputs[1], inv.inputs[1])
    wf = N.new('ShaderNodeMath')
    wf.operation = 'MULTIPLY'
    wf.inputs[1].default_value = 0.6
    Lk(inv.outputs[0], wf.inputs[0])
    light = N.new('ShaderNodeMix')
    light.data_type = 'RGBA'
    light.blend_type = 'SCREEN'
    light.inputs['B'].default_value = (0.42, 0.33, 0.22, 1)
    Lk(wf.outputs[0], light.inputs['Factor'])
    Lk(mul.outputs[2], light.inputs['A'])
    Lk(light.outputs[2], bs.inputs['Base Color'])
    if kind in ('fabric', 'banner', 'paper'):
        try:
            bs.inputs['Subsurface Weight'].default_value = 0.0
            bs.inputs['Sheen Weight'].default_value = 0.3
        except KeyError:
            pass


def setup_materials():
    for m in bpy.data.materials:
        setup_material(m)


def setup_scene(res=(960, 540), samples=48, exposure=0.0):
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 6
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    sc.view_settings.view_transform = 'AgX'
    try:
        sc.view_settings.look = 'AgX - Medium High Contrast'
    except Exception:
        pass
    sc.view_settings.exposure = exposure
    # world: sky gradient
    w = bpy.data.worlds.new('PreviewSky')
    sc.world = w
    try:
        w.use_nodes = True
    except Exception:
        pass
    nt = w.node_tree
    nt.nodes.clear()
    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Generated'], sep.inputs[0])
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = _lin('#A9D3F2')
    ramp.color_ramp.elements[1].position = 0.6
    ramp.color_ramp.elements[1].color = _lin('#4A8FE0')
    nt.links.new(sep.outputs[2], ramp.inputs[0])
    bg = nt.nodes.new('ShaderNodeBackground')
    bg.inputs['Strength'].default_value = 0.9
    nt.links.new(ramp.outputs[0], bg.inputs[0])
    o = nt.nodes.new('ShaderNodeOutputWorld')
    nt.links.new(bg.outputs[0], o.inputs[0])
    # sun from the south-west at 42 deg elevation (south = -Y, west = -X)
    el = math.radians(42)
    az = math.radians(225)  # direction TO the sun, measured from +X? -> use vector
    to_sun = Vector((-math.cos(el) * math.sqrt(0.5), -math.cos(el) * math.sqrt(0.5), math.sin(el)))
    ld = bpy.data.lights.new('Sun', 'SUN')
    ld.energy = 4.2
    ld.color = (1.0, 0.9, 0.74)
    ld.angle = math.radians(2.5)
    lo = bpy.data.objects.new('Sun', ld)
    lo.rotation_euler = (-to_sun).to_track_quat('-Z', 'Y').to_euler()
    sc.collection.objects.link(lo)
    return sc


def add_ground(size=60, z=0.0, mat='M_Ground'):
    from propgeo import get_material
    me = bpy.data.meshes.new('Ground')
    s = size / 2
    me.from_pydata([(-s, -s, z), (s, -s, z), (s, s, z), (-s, s, z)], [], [(0, 1, 2, 3)])
    uvl = me.uv_layers.new(name='UVMap')
    for i, l in enumerate(me.loops):
        v = me.vertices[l.vertex_index].co
        uvl.data[i].uv = (v.x, v.y)
    ca = me.color_attributes.new('Col', 'FLOAT_COLOR', 'CORNER')
    for d in ca.data:
        d.color = (1, 1, 1, 1)
    me.materials.append(get_material(mat))
    ob = bpy.data.objects.new('Ground', me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def camera(loc, target, lens=35.0, name='Cam'):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.clip_start = 0.02
    co = bpy.data.objects.new(name, cd)
    bpy.context.scene.collection.objects.link(co)
    co.location = loc
    d = Vector(target) - Vector(loc)
    co.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.camera = co
    return co


def render(path):
    sc = bpy.context.scene
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    return path


def label(path, labels, font_size=15):
    """labels: list of (text, world_xyz).  Draws names onto the rendered image."""
    from bpy_extras.object_utils import world_to_camera_view
    from PIL import Image, ImageDraw, ImageFont
    sc = bpy.context.scene
    im = Image.open(path).convert('RGB')
    d = ImageDraw.Draw(im)
    try:
        f = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', font_size)
    except Exception:
        f = ImageFont.load_default()
    W, H = im.size
    for text, p in labels:
        c = world_to_camera_view(sc, sc.camera, Vector(p))
        x, y = c.x * W, (1 - c.y) * H
        tw = d.textlength(text, font=f)
        d.rectangle([x - tw / 2 - 4, y - 2, x + tw / 2 + 4, y + font_size + 3], fill=(12, 36, 41))
        d.text((x - tw / 2, y), text, fill=(241, 227, 198), font=f)
    im.save(path)
