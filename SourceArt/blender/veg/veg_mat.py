"""Preview materials for the vegetation module (Blender side only).

Material names follow the contract (M_Foliage, M_Grass, M_Ivy, M_Bark, M_Lily, M_Rock).
If a material with that name already exists in the .blend it is reused untouched,
so the lead (or another module) can own the definitive version.
The node graphs emulate the intended Unity shader: albedo * AO(R) * tint(A),
alpha clip 0.5 for cutouts, mild translucency for leaves.
"""
import os
import bpy

TEX_DIR = "/home/claude/work/tex"

# texture tile size in metres for tiling materials (UV0 is in metres)
TILE_M = {"M_Bark": 1.0, "M_Rock": 4.0}

CUTOUT = {
    "M_Foliage": ("T_Foliage_A", "T_Foliage_N"),
    "M_Grass": ("T_Grass_A", None),
    "M_Ivy": ("T_Ivy_A", None),
    "M_Lily": ("T_Lily_A", None),
}
TILING = {
    "M_Bark": ("T_Bark_A", "T_Bark_N", "#6B4A30"),
    "M_Rock": ("T_Rock_A", "T_Rock_N", "#C9A878"),
}
# A-channel tint range (low, high) for per-element variation (sRGB multipliers)
TINT = {
    "M_Foliage": ((0.80, 0.90, 0.80), (1.10, 1.07, 0.86)),
    "M_Grass": ((0.86, 0.92, 0.84), (1.08, 1.05, 0.88)),
    "M_Ivy": ((0.84, 0.92, 0.84), (1.08, 1.05, 0.90)),
    "M_Lily": ((0.92, 0.95, 0.90), (1.06, 1.04, 0.94)),
    "M_Bark": ((0.90, 0.90, 0.92), (1.06, 1.04, 1.0)),
    "M_Rock": ((0.92, 0.92, 0.94), (1.05, 1.03, 1.0)),
}


def _s2l(c):
    c = c / 255.0 if c > 1 else c
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hex_lin(h, a=1.0):
    h = h.lstrip('#')
    return tuple(_s2l(int(h[i:i + 2], 16) / 255.0) for i in (0, 2, 4)) + (a,)


def _img(name, noncolor=False):
    path = os.path.join(TEX_DIR, name + ".png")
    if not os.path.exists(path):
        return None
    img = bpy.data.images.get(name + ".png")
    if img is None or img.filepath != path:
        img = bpy.data.images.load(path, check_existing=True)
    if noncolor:
        img.colorspace_settings.name = 'Non-Color'
    img.alpha_mode = 'STRAIGHT'
    return img


def _vc_mods(nt, albedo_socket, mat_name, wear=False):
    """albedo * AO(R) * tint(A) (+ edge-wear lightening from G)."""
    N, L = nt.nodes, nt.links
    attr = N.new('ShaderNodeAttribute')
    attr.attribute_name = 'Col'
    attr.attribute_type = 'GEOMETRY'
    attr.location = (-900, -400)
    sep = N.new('ShaderNodeSeparateColor')
    sep.location = (-700, -400)
    L.new(attr.outputs['Color'], sep.inputs['Color'])
    aof = N.new('ShaderNodeMapRange')
    aof.location = (-500, -300)
    aof.inputs['To Min'].default_value = 0.30
    aof.inputs['To Max'].default_value = 1.0
    L.new(sep.outputs['Red'], aof.inputs['Value'])
    lo, hi = TINT.get(mat_name, ((1, 1, 1), (1, 1, 1)))
    tint = N.new('ShaderNodeMix')
    tint.data_type = 'RGBA'
    tint.location = (-500, -500)
    tint.inputs['A'].default_value = tuple(lo) + (1,)
    tint.inputs['B'].default_value = tuple(hi) + (1,)
    L.new(attr.outputs['Alpha'], tint.inputs['Factor'])
    m1 = N.new('ShaderNodeMix')
    m1.data_type = 'RGBA'
    m1.blend_type = 'MULTIPLY'
    m1.inputs['Factor'].default_value = 1.0
    m1.location = (-300, -200)
    L.new(albedo_socket, m1.inputs['A'])
    L.new(tint.outputs['Result'], m1.inputs['B'])
    out = m1.outputs['Result']
    if wear:
        wl = N.new('ShaderNodeMath')
        wl.operation = 'SUBTRACT'
        wl.inputs[0].default_value = 1.0
        L.new(sep.outputs['Green'], wl.inputs[1])
        wm = N.new('ShaderNodeMath')
        wm.operation = 'MULTIPLY'
        wm.inputs[1].default_value = 0.55
        L.new(wl.outputs[0], wm.inputs[0])
        m3 = N.new('ShaderNodeMix')
        m3.data_type = 'RGBA'
        m3.location = (-150, -250)
        L.new(wm.outputs[0], m3.inputs['Factor'])
        L.new(out, m3.inputs['A'])
        m3.inputs['B'].default_value = hex_lin('#E8D3A8')
        out = m3.outputs['Result']
    m2 = N.new('ShaderNodeMix')
    m2.data_type = 'RGBA'
    m2.blend_type = 'MULTIPLY'
    m2.inputs['Factor'].default_value = 1.0
    m2.location = (-100, -200)
    L.new(out, m2.inputs['A'])
    L.new(aof.outputs['Result'], m2.inputs['B'])
    return m2.outputs['Result'], sep


def _new(name):
    m = bpy.data.materials.new(name)
    try:
        m.use_nodes = True
    except Exception:
        pass
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    return m, nt


def _cutout(name, tex_a, tex_n):
    m, nt = _new(name)
    N, L = nt.nodes, nt.links
    out = N.new('ShaderNodeOutputMaterial')
    out.location = (700, 0)
    uv = N.new('ShaderNodeUVMap')
    uv.uv_map = 'UVMap'
    uv.location = (-1300, 0)
    ia = _img(tex_a)
    if ia is None:
        bsdf = N.new('ShaderNodeBsdfPrincipled')
        bsdf.inputs['Base Color'].default_value = hex_lin('#4F8A2E')
        L.new(bsdf.outputs[0], out.inputs['Surface'])
        return m
    ta = N.new('ShaderNodeTexImage')
    ta.image = ia
    ta.interpolation = 'Linear'
    ta.location = (-1100, 0)
    L.new(uv.outputs['UV'], ta.inputs['Vector'])
    albedo, sep = _vc_mods(nt, ta.outputs['Color'], name)
    bsdf = N.new('ShaderNodeBsdfPrincipled')
    bsdf.location = (100, 100)
    L.new(albedo, bsdf.inputs['Base Color'])
    bsdf.inputs['Roughness'].default_value = 0.62 if name != 'M_Lily' else 0.35
    bsdf.inputs['Specular IOR Level'].default_value = 0.3
    # Cycles flips the shading normal on back faces; the game shader (Cull Off) does not.
    # Un-flip it so cards shade with their authored (outward) normals from both sides.
    geo_n = N.new('ShaderNodeNewGeometry')
    geo_n.location = (-700, 450)
    sgn = N.new('ShaderNodeMath')
    sgn.operation = 'MULTIPLY_ADD'
    sgn.inputs[1].default_value = -2.0
    sgn.inputs[2].default_value = 1.0
    L.new(geo_n.outputs['Backfacing'], sgn.inputs[0])
    nfix = N.new('ShaderNodeVectorMath')
    nfix.operation = 'SCALE'
    nfix.location = (-450, 450)
    L.new(geo_n.outputs['Normal'], nfix.inputs[0])
    L.new(sgn.outputs[0], nfix.inputs['Scale'])
    L.new(nfix.outputs['Vector'], bsdf.inputs['Normal'])
    nfix.name = 'NFIX'
    surf = bsdf.outputs[0]
    if name != 'M_Lily':
        tr = N.new('ShaderNodeBsdfTranslucent')
        tr.location = (100, -250)
        L.new(albedo, tr.inputs['Color'])
        L.new(nt.nodes['NFIX'].outputs['Vector'], tr.inputs['Normal'])
        mx = N.new('ShaderNodeMixShader')
        mx.location = (350, 0)
        mx.inputs['Fac'].default_value = 0.16
        L.new(surf, mx.inputs[1])
        L.new(tr.outputs[0], mx.inputs[2])
        surf = mx.outputs[0]
    clip = N.new('ShaderNodeMath')
    clip.operation = 'GREATER_THAN'
    clip.inputs[1].default_value = 0.5
    clip.location = (-700, 200)
    L.new(ta.outputs['Alpha'], clip.inputs[0])
    tp = N.new('ShaderNodeBsdfTransparent')
    tp.location = (350, 200)
    fin = N.new('ShaderNodeMixShader')
    fin.location = (550, 0)
    fin.name = 'CUTOUT_MIX'
    L.new(clip.outputs[0], fin.inputs['Fac'])
    L.new(tp.outputs[0], fin.inputs[1])
    L.new(surf, fin.inputs[2])
    L.new(fin.outputs[0], out.inputs['Surface'])
    try:
        m.surface_render_method = 'DITHERED'
    except Exception:
        pass
    m.use_backface_culling = False
    return m


def _tiling(name, tex_a, tex_n, fallback):
    m, nt = _new(name)
    N, L = nt.nodes, nt.links
    out = N.new('ShaderNodeOutputMaterial')
    out.location = (600, 0)
    bsdf = N.new('ShaderNodeBsdfPrincipled')
    bsdf.location = (250, 0)
    bsdf.inputs['Roughness'].default_value = 0.88
    bsdf.inputs['Specular IOR Level'].default_value = 0.25
    L.new(bsdf.outputs[0], out.inputs['Surface'])
    uv = N.new('ShaderNodeUVMap')
    uv.uv_map = 'UVMap'
    uv.location = (-1500, 0)
    mp = N.new('ShaderNodeMapping')
    mp.location = (-1300, 0)
    s = 1.0 / TILE_M.get(name, 1.0)
    mp.inputs['Scale'].default_value = (s, s, s)
    L.new(uv.outputs['UV'], mp.inputs['Vector'])
    ia = _img(tex_a)
    if ia is not None:
        ta = N.new('ShaderNodeTexImage')
        ta.image = ia
        ta.location = (-1100, 0)
        L.new(mp.outputs['Vector'], ta.inputs['Vector'])
        col = ta.outputs['Color']
    else:
        rgb = N.new('ShaderNodeRGB')
        rgb.outputs[0].default_value = hex_lin(fallback)
        col = rgb.outputs[0]
    albedo, sep = _vc_mods(nt, col, name, wear=(name == 'M_Rock'))
    L.new(albedo, bsdf.inputs['Base Color'])
    inn = _img(tex_n, noncolor=True) if tex_n else None
    if inn is not None:
        tn = N.new('ShaderNodeTexImage')
        tn.image = inn
        tn.location = (-1100, -300)
        L.new(mp.outputs['Vector'], tn.inputs['Vector'])
        nm = N.new('ShaderNodeNormalMap')
        nm.uv_map = 'UVMap'
        nm.inputs['Strength'].default_value = 0.8
        nm.location = (0, -300)
        L.new(tn.outputs['Color'], nm.inputs['Color'])
        L.new(nm.outputs['Normal'], bsdf.inputs['Normal'])
    return m


def get_material(name):
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    if name in CUTOUT:
        return _cutout(name, *CUTOUT[name])
    if name in TILING:
        return _tiling(name, *TILING[name])
    m, nt = _new(name)
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    b = nt.nodes.new('ShaderNodeBsdfPrincipled')
    nt.links.new(b.outputs[0], out.inputs['Surface'])
    return m
