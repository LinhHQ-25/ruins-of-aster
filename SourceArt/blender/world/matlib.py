"""matlib.py — Blender preview materials matching the Unity materials (names identical).

These are ONLY for Blender previews/icons. The Unity side uses its own shaders/materials with the same
names, same textures and the same tiling (TILE metres per texture repeat).
"""
import bpy, os, math

TEX = '/home/claude/work/tex/'

# name: (albedo, normal, tile_m or None for atlas, extra dict)
MATS = {
    'M_Sandstone': ('T_Sandstone_A', 'T_Sandstone_N', 2.0, dict(rough=0.82, tint=(1.0, 0.97, 0.92), moss=True, var=0.2, grime=0.4)),
    'M_Paving': ('T_Paving_A', 'T_Paving_N', 2.0, dict(rough=0.85, tint=(1.0, 0.98, 0.94), moss=True, var=0.24, grime=0.5)),
    'M_Rock': ('T_Rock_A', 'T_Rock_N', 4.0, dict(rough=0.9, tint=(0.88, 0.82, 0.74), moss=True, var=0.18, grime=0.4)),
    'M_Wood': ('T_Wood_A', 'T_Wood_N', 1.0, dict(rough=0.72)),
    'M_WoodDark': ('T_WoodDark_A', 'T_WoodDark_N', 1.0, dict(rough=0.75)),
    'M_Bronze': ('T_Bronze_A', 'T_Bronze_N', 0.5, dict(rough=0.42, metal=0.85)),
    'M_Iron': ('T_Iron_A', 'T_Iron_N', 0.5, dict(rough=0.6, metal=0.7)),
    'M_Canvas': ('T_Canvas_A', 'T_Canvas_N', 1.0, dict(rough=0.9, tint=(0.96, 0.88, 0.74))),
    'M_Rope': ('T_Rope_A', 'T_Rope_N', 0.25, dict(rough=0.9)),
    'M_Terracotta': ('T_Terracotta_A', 'T_Terracotta_N', 0.5, dict(rough=0.75)),
    'M_RoofTile': ('T_RoofTile_A', 'T_RoofTile_N', 1.0, dict(rough=0.8)),
    'M_RoofSlate': ('T_RoofSlate_A', 'T_RoofSlate_N', 1.0, dict(rough=0.7)),
    'M_Leather': ('T_Leather_A', 'T_Leather_N', 0.5, dict(rough=0.7)),
    'M_Cloth': ('T_Cloth_A', 'T_Cloth_N', 0.5, dict(rough=0.95, tint=(0.25, 0.55, 0.57))),
    'M_Banner': ('T_Banner_A', 'T_Banner_N', None, dict(rough=0.9, cutout=True)),
    'M_Paper': ('T_Paper_A', None, None, dict(rough=0.9, cutout=True)),
    'M_Carved': ('T_Carved_A', 'T_Carved_N', None, dict(rough=0.8, tint=(1.0, 0.9, 0.76))),
    'M_CarvedBronze': ('T_Carved_A', 'T_Carved_N', None, dict(rough=0.4, metal=0.8, tint=(1.0, 0.78, 0.45))),
    'M_Foliage': ('T_Foliage_A', 'T_Foliage_N', None, dict(rough=0.7, cutout=True, sss=True)),
    'M_Grass': ('T_Grass_A', None, None, dict(rough=0.7, cutout=True, sss=True)),
    'M_Ivy': ('T_Ivy_A', None, None, dict(rough=0.7, cutout=True, sss=True)),
    'M_Lily': ('T_Lily_A', None, None, dict(rough=0.4, cutout=True)),
    'M_Bark': ('T_Bark_A', 'T_Bark_N', 1.0, dict(rough=0.9)),
    'M_Plaster': ('T_Sandstone_A', 'T_Sandstone_N', 3.0, dict(rough=0.92, tint=(1.08, 1.06, 1.0), var=0.3, grime=0.7, moss=True)),
}
FLAT = {
    'M_Glass': dict(color=(0.95, 0.88, 0.7), rough=0.05, trans=0.9),
    'M_Flame': dict(color=(1.0, 0.62, 0.2), emit=6.0),
    'M_Mirror': dict(color=(0.92, 0.9, 0.85), rough=0.03, metal=1.0),
    'M_Glow': dict(color=(1.0, 0.8, 0.45), emit=3.0),
    'M_Collision': dict(color=(1, 0, 1), rough=1),
    # expansion (simple stand-ins until their textures exist)
    'M_Amber': dict(color=(0.95, 0.58, 0.16), rough=0.12, trans=0.55),
    'M_GlyphInk': dict(color=(0.13, 0.1, 0.08), rough=0.92),
    'M_Jade': dict(color=(0.36, 0.6, 0.46), rough=0.28),
    'M_Lumen': dict(color=(0.5, 1.0, 0.62), emit=0.7),
}


def _img(name, noncolor=False):
    path = TEX + name + '.png'
    if not os.path.exists(path):
        return None
    im = bpy.data.images.get(name + '.png') or bpy.data.images.load(path, check_existing=True)
    if noncolor:
        im.colorspace_settings.name = 'Non-Color'
    return im


def _srgb(c):
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


def make(name):
    m = bpy.data.materials.get(name)
    if m is not None and m.get('aster_built'):
        return m
    if m is None:
        m = bpy.data.materials.new(name)
    m['aster_built'] = True
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
    nt.links.new(bsdf.outputs[0], out.inputs[0])
    if name in FLAT:
        f = FLAT[name]
        bsdf.inputs['Base Color'].default_value = (*_srgb(f['color']), 1)
        bsdf.inputs['Roughness'].default_value = f.get('rough', 0.5)
        bsdf.inputs['Metallic'].default_value = f.get('metal', 0.0)
        if 'emit' in f:
            bsdf.inputs['Emission Color'].default_value = (*_srgb(f['color']), 1)
            bsdf.inputs['Emission Strength'].default_value = f['emit']
        if 'trans' in f:
            bsdf.inputs['Transmission Weight'].default_value = f['trans']
        return m
    if name.startswith('M_Water'):
        bsdf.inputs['Base Color'].default_value = (0.05, 0.42, 0.40, 1)
        bsdf.inputs['Roughness'].default_value = 0.04
        bsdf.inputs['Transmission Weight'].default_value = 0.85
        bsdf.inputs['IOR'].default_value = 1.33
        img = _img('T_Water_N', True)
        if img:
            tc = nt.nodes.new('ShaderNodeTexCoord')
            mp = nt.nodes.new('ShaderNodeMapping')
            mp.inputs['Scale'].default_value = (0.5, 0.5, 0.5)
            tx = nt.nodes.new('ShaderNodeTexImage')
            tx.image = img
            nm = nt.nodes.new('ShaderNodeNormalMap')
            nm.inputs['Strength'].default_value = 0.4
            nt.links.new(tc.outputs['UV'], mp.inputs[0])
            nt.links.new(mp.outputs[0], tx.inputs[0])
            nt.links.new(tx.outputs['Color'], nm.inputs['Color'])
            nt.links.new(nm.outputs[0], bsdf.inputs['Normal'])
        return m
    if name == 'M_Ground':
        return _ground(m, nt, bsdf)
    a, n, tile, ex = MATS.get(name, ('T_Sandstone_A', None, 2.0, {}))
    tc = nt.nodes.new('ShaderNodeTexCoord')
    src = tc.outputs['UV']
    if tile:
        mp = nt.nodes.new('ShaderNodeMapping')
        s = 1.0 / tile
        mp.inputs['Scale'].default_value = (s, s, s)
        nt.links.new(tc.outputs['UV'], mp.inputs[0])
        src = mp.outputs[0]
    ia = _img(a)
    col_out = None
    if ia:
        tx = nt.nodes.new('ShaderNodeTexImage')
        tx.image = ia
        nt.links.new(src, tx.inputs[0])
        col_out = tx.outputs['Color']
        if ex.get('cutout'):
            nt.links.new(tx.outputs['Alpha'], bsdf.inputs['Alpha'])
    # vertex colour: R = AO, G = 1 - wear, A = tint variation
    va = nt.nodes.new('ShaderNodeVertexColor')
    va.layer_name = 'Col'
    sep = nt.nodes.new('ShaderNodeSeparateColor')
    nt.links.new(va.outputs['Color'], sep.inputs[0])
    tint = ex.get('tint', (1, 1, 1))
    mix_t = nt.nodes.new('ShaderNodeMix')
    mix_t.data_type = 'RGBA'
    mix_t.blend_type = 'MULTIPLY'
    mix_t.inputs['Factor'].default_value = 1.0
    if col_out is not None:
        nt.links.new(col_out, mix_t.inputs[6])
    else:
        mix_t.inputs[6].default_value = (0.8, 0.7, 0.5, 1)
    mix_t.inputs[7].default_value = (*tint, 1)
    cur = mix_t.outputs[2]
    # tint variation +-8 % from alpha
    mt = nt.nodes.new('ShaderNodeMath')
    mt.operation = 'MULTIPLY_ADD'
    var = ex.get('var', 0.08)
    mt.inputs[1].default_value = 2 * var
    mt.inputs[2].default_value = 1.0 - var
    nt.links.new(va.outputs['Alpha'], mt.inputs[0])
    mv = nt.nodes.new('ShaderNodeMix')
    mv.data_type = 'RGBA'
    mv.blend_type = 'MULTIPLY'
    mv.inputs['Factor'].default_value = 1.0
    nt.links.new(cur, mv.inputs[6])
    cr = nt.nodes.new('ShaderNodeCombineColor')
    nt.links.new(mt.outputs[0], cr.inputs[0])
    nt.links.new(mt.outputs[0], cr.inputs[1])
    nt.links.new(mt.outputs[0], cr.inputs[2])
    nt.links.new(cr.outputs[0], mv.inputs[7])
    cur = mv.outputs[2]
    # edge wear lighten (1-G)
    inv = nt.nodes.new('ShaderNodeMath')
    inv.operation = 'SUBTRACT'
    inv.inputs[0].default_value = 1.0
    nt.links.new(sep.outputs['Green'], inv.inputs[1])
    mw = nt.nodes.new('ShaderNodeMix')
    mw.data_type = 'RGBA'
    mw.blend_type = 'SCREEN'
    nt.links.new(inv.outputs[0], mw.inputs['Factor'])
    nt.links.new(cur, mw.inputs[6])
    mw.inputs[7].default_value = (0.75, 0.65, 0.5, 1)
    cur = mw.outputs[2]
    # AO multiply
    mo = nt.nodes.new('ShaderNodeMix')
    mo.data_type = 'RGBA'
    mo.blend_type = 'MULTIPLY'
    mo.inputs['Factor'].default_value = 1.0
    nt.links.new(cur, mo.inputs[6])
    gam = nt.nodes.new('ShaderNodeGamma')
    gam.inputs[1].default_value = 1.0
    nt.links.new(sep.outputs['Red'], gam.inputs[0])
    cr2 = nt.nodes.new('ShaderNodeCombineColor')
    for i in range(3):
        nt.links.new(sep.outputs['Red'], cr2.inputs[i])
    nt.links.new(cr2.outputs[0], mo.inputs[7])
    cur = mo.outputs[2]
    if ex.get('moss'):
        cur = _moss(nt, cur, sep, ex.get('grime', 0.35))
    nt.links.new(cur, bsdf.inputs['Base Color'])
    bsdf.inputs['Roughness'].default_value = ex.get('rough', 0.7)
    bsdf.inputs['Metallic'].default_value = ex.get('metal', 0.0)
    if n:
        inn = _img(n, True)
        if inn:
            tn = nt.nodes.new('ShaderNodeTexImage')
            tn.image = inn
            nt.links.new(src, tn.inputs[0])
            nm = nt.nodes.new('ShaderNodeNormalMap')
            nm.inputs['Strength'].default_value = 0.8
            nt.links.new(tn.outputs['Color'], nm.inputs['Color'])
            nt.links.new(nm.outputs[0], bsdf.inputs['Normal'])
    if ex.get('sss'):
        bsdf.inputs['Subsurface Weight'].default_value = 0.0
        bsdf.inputs['Transmission Weight'].default_value = 0.0
    return m



def _moss(nt, cur, sep, grime):
    """Preview stand-in for the Unity Aster/Stone shader: grime in occlusion + moss on upward faces (world noise)."""
    geo = nt.nodes.new('ShaderNodeNewGeometry')
    sxyz = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(geo.outputs['Normal'], sxyz.inputs[0])
    up = nt.nodes.new('ShaderNodeMapRange')
    up.inputs['From Min'].default_value = 0.45
    up.inputs['From Max'].default_value = 0.9
    nt.links.new(sxyz.outputs['Z'], up.inputs['Value'])
    nz = nt.nodes.new('ShaderNodeTexNoise')
    nz.inputs['Scale'].default_value = 0.22
    nz.inputs['Detail'].default_value = 4.0
    nt.links.new(geo.outputs['Position'], nz.inputs['Vector'])
    nr = nt.nodes.new('ShaderNodeMapRange')
    nr.inputs['From Min'].default_value = 0.5
    nr.inputs['From Max'].default_value = 0.68
    nt.links.new(nz.outputs['Fac'], nr.inputs['Value'])
    m = nt.nodes.new('ShaderNodeMath')
    m.operation = 'MULTIPLY'
    nt.links.new(up.outputs['Result'], m.inputs[0])
    nt.links.new(nr.outputs['Result'], m.inputs[1])
    mt = nt.nodes.new('ShaderNodeTexImage')
    mt.image = _img('T_Moss_A')
    mp = nt.nodes.new('ShaderNodeMapping')
    mp.inputs['Scale'].default_value = (0.7, 0.7, 0.7)
    nt.links.new(geo.outputs['Position'], mp.inputs[0])
    nt.links.new(mp.outputs[0], mt.inputs[0])
    tint = nt.nodes.new('ShaderNodeMix')
    tint.data_type = 'RGBA'
    tint.blend_type = 'MULTIPLY'
    tint.inputs['Factor'].default_value = 1.0
    nt.links.new(mt.outputs['Color'], tint.inputs[6])
    tint.inputs[7].default_value = (0.75, 0.82, 0.55, 1)
    mix = nt.nodes.new('ShaderNodeMix')
    mix.data_type = 'RGBA'
    nt.links.new(m.outputs[0], mix.inputs['Factor'])
    nt.links.new(cur, mix.inputs[6])
    nt.links.new(tint.outputs[2], mix.inputs[7])
    # grime: darker, browner where occluded (vertex R)
    inv = nt.nodes.new('ShaderNodeMath')
    inv.operation = 'SUBTRACT'
    inv.inputs[0].default_value = 1.0
    nt.links.new(sep.outputs['Red'], inv.inputs[1])
    gm = nt.nodes.new('ShaderNodeMath')
    gm.operation = 'MULTIPLY'
    gm.inputs[1].default_value = grime * 1.6
    nt.links.new(inv.outputs[0], gm.inputs[0])
    gr = nt.nodes.new('ShaderNodeMix')
    gr.data_type = 'RGBA'
    gr.blend_type = 'MULTIPLY'
    nt.links.new(gm.outputs[0], gr.inputs['Factor'])
    nt.links.new(mix.outputs[2], gr.inputs[6])
    gr.inputs[7].default_value = (0.55, 0.48, 0.38, 1)
    return gr.outputs[2]

def _ground(m, nt, bsdf):
    """Terrain splat by vertex colour: base grass; G = dirt weight, B = litter weight, A = mud weight, R = AO."""
    tc = nt.nodes.new('ShaderNodeTexCoord')
    mp = nt.nodes.new('ShaderNodeMapping')
    mp.inputs['Scale'].default_value = (0.25, 0.25, 0.25)
    nt.links.new(tc.outputs['UV'], mp.inputs[0])
    va = nt.nodes.new('ShaderNodeVertexColor')
    va.layer_name = 'Col'
    sep = nt.nodes.new('ShaderNodeSeparateColor')
    nt.links.new(va.outputs['Color'], sep.inputs[0])
    texs = []
    for n in ('T_GroundGrass_A', 'T_GroundDirt_A', 'T_GroundLitter_A', 'T_GroundMud_A'):
        tx = nt.nodes.new('ShaderNodeTexImage')
        tx.image = _img(n)
        nt.links.new(mp.outputs[0], tx.inputs[0])
        texs.append(tx)
    cur = texs[0].outputs['Color']
    for i, (tx, w) in enumerate(zip(texs[1:], (sep.outputs['Green'], sep.outputs['Blue'], va.outputs['Alpha']))):  # dirt, litter, mud
        mx = nt.nodes.new('ShaderNodeMix')
        mx.data_type = 'RGBA'
        nt.links.new(w, mx.inputs['Factor'])
        nt.links.new(cur, mx.inputs[6])
        nt.links.new(tx.outputs['Color'], mx.inputs[7])
        cur = mx.outputs[2]
    # steep banks -> rock (same rule as the Unity Aster/Ground shader)
    geo = nt.nodes.new('ShaderNodeNewGeometry')
    sxyz = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(geo.outputs['Normal'], sxyz.inputs[0])
    st = nt.nodes.new('ShaderNodeMapRange')
    st.inputs['From Min'].default_value = 0.72
    st.inputs['From Max'].default_value = 0.52
    nt.links.new(sxyz.outputs['Z'], st.inputs['Value'])
    rk = nt.nodes.new('ShaderNodeTexImage')
    rk.image = _img('T_Rock_A')
    rk.projection = 'BOX'
    rk.projection_blend = 0.3
    rmp = nt.nodes.new('ShaderNodeMapping')
    rmp.inputs['Scale'].default_value = (0.25, 0.25, 0.25)
    nt.links.new(geo.outputs['Position'], rmp.inputs[0])
    nt.links.new(rmp.outputs[0], rk.inputs[0])
    rmix = nt.nodes.new('ShaderNodeMix')
    rmix.data_type = 'RGBA'
    nt.links.new(st.outputs['Result'], rmix.inputs['Factor'])
    nt.links.new(cur, rmix.inputs[6])
    nt.links.new(rk.outputs['Color'], rmix.inputs[7])
    cur = rmix.outputs[2]
    mo = nt.nodes.new('ShaderNodeMix')
    mo.data_type = 'RGBA'
    mo.blend_type = 'MULTIPLY'
    mo.inputs['Factor'].default_value = 1.0
    nt.links.new(cur, mo.inputs[6])
    cr = nt.nodes.new('ShaderNodeCombineColor')
    for i in range(3):
        nt.links.new(sep.outputs['Red'], cr.inputs[i])
    nt.links.new(cr.outputs[0], mo.inputs[7])
    nt.links.new(mo.outputs[2], bsdf.inputs['Base Color'])
    bsdf.inputs['Roughness'].default_value = 0.92
    return m


def ensure_all(objs=None):
    names = set()
    for o in (objs or bpy.data.objects):
        if o.type == 'MESH':
            for s in o.material_slots:
                if s.material:
                    names.add(s.material.name)
    for n in names:
        mat = bpy.data.materials.get(n)
        if mat and not mat.get('aster_built'):
            make(n)
