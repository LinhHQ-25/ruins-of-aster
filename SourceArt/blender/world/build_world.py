"""build_world.py — builds the complete Ruins of Aster world in Blender and exports World.fbx.

Run:  python3 build_world.py  [--no-export] [--preview] [--save-blend]
Outputs (default):
  /home/claude/work/build/World.fbx
  /home/claude/work/build/WorldManifest.json
  /home/claude/work/build/layout.json
  /home/claude/work/build/SurfaceMap.png
"""
import bpy, sys, os, math, json, time, random
import numpy as np
from mathutils import Vector

HERE = '/home/claude/work/blender/world'
for p in (HERE, '/home/claude/work/blender/props', '/home/claude/work/blender/veg'):
    if p not in sys.path:
        sys.path.insert(0, p)
import propgeo as G
import layout as L
import kit
import mechs as M
import zones as Z
import water as W
import dress as D
import props2 as P2
import exp_mechs as XM
import exp_zones as XZ
import matlib
from objspec import Spec, realize, empty, mesh_object

OUT = '/home/claude/work/build'
os.makedirs(OUT, exist_ok=True)
ARGS = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
T0 = time.time()


def log(*a):
    print(f'[{time.time() - T0:7.1f}s]', *a, flush=True)


bpy.ops.wm.read_factory_settings(use_empty=True)
SC = bpy.context.scene


def coll(name, parent=None):
    c = bpy.data.collections.new(name)
    (parent or SC.collection).children.link(c)
    return c


C_ENV = coll('ENV')
C_PROP = coll('PROPS')
C_VEG = coll('VEG')
C_MECH = coll('MECH')
C_WATER = coll('WATER')
C_ITEM = coll('ITEMS')
C_COL = coll('COLLISION')
C_ANCH = coll('ANCHORS')
C_FX = coll('FX')
MANIFEST = {'movers': {}, 'lights': [], 'emitters': [], 'zones': [], 'water': {}, 'items': {}, 'triggers': [], 'switchable': [], 'version': 3}


def group(name, coll_):
    e = bpy.data.objects.new(name, None)
    coll_.objects.link(e)
    return e


ROOT_ENV = group('ENV', C_ENV)
ROOT_PROP = group('PROPS', C_PROP)
ROOT_VEG = group('VEG', C_VEG)
ROOT_MECH = group('MECH', C_MECH)
ROOT_WATER = group('WATER', C_WATER)
ROOT_ITEM = group('ITEMS', C_ITEM)
ROOT_COL = group('COLLISION', C_COL)
ROOT_ANCH = group('ANCHORS', C_ANCH)
ROOT_FX = group('FX', C_FX)


def parent_to(ob, par):
    from mathutils import Matrix
    if ob.parent is None:
        mw = Matrix.LocRotScale(ob.location, ob.rotation_euler, ob.scale)
    else:
        bpy.context.view_layer.update()
        mw = ob.matrix_world.copy()
    ob.parent = par
    ob.matrix_parent_inverse = par.matrix_world.inverted()
    ob.matrix_basis = mw if ob.parent is None else mw


def raw_object(name, part, vcol, coll_, smooth=True):
    """Mesh from a Part with explicit per-vertex RGBA colours (no AO/wear)."""
    co = part.co
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(c) for c in co], [], part.faces)
    lv = np.fromiter((i for f in part.faces for i in f), int)
    uvl = me.uv_layers.new(name='UVMap')
    uvl.data.foreach_set('uv', np.asarray(part.uv, np.float32).ravel())
    ca = me.color_attributes.new('Col', 'FLOAT_COLOR', 'CORNER')
    ca.data.foreach_set('color', np.asarray(vcol, np.float32)[lv].ravel())
    me.color_attributes.active_color_name = 'Col'
    me.materials.append(G.get_material(part.mat))
    me.polygons.foreach_set('use_smooth', np.full(len(part.faces), smooth))
    me.update()
    ob = bpy.data.objects.new(name, me)
    coll_.objects.link(ob)
    return ob


def chunk_objects(chunks, coll_, root, prefix=''):
    objs = []
    for name, parts in chunks.items():
        if not parts:
            continue
        t = time.time()
        ob = G.finalize(prefix + name, parts, collection=coll_, ao=False)
        parent_to(ob, root)
        objs.append(ob)
        log('  chunk', ob.name, ob['tris'], 'tris', f'{time.time() - t:.1f}s')
    return objs


def realize_into(spec, coll_, root):
    ob = realize(spec, None, coll_)
    parent_to(ob, root)
    for c in ob.children_recursive:
        if c.name not in coll_.objects:
            for uc in list(c.users_collection):
                uc.objects.unlink(c)
            coll_.objects.link(c)
    return ob


# ============================================================================ 1. ITEMS (pickups first: mechs share their meshes)
log('items + static props')
prop_chunks, items, flames = D.props_static()
for it in items:
    ob = realize_into(it, C_ITEM, ROOT_ITEM)
    MANIFEST['items'][it.name] = {'pos': list(it.pivot)}

# ============================================================================ 2. ARCHITECTURE
log('architecture')
env = {}
for fn in (Z.precinct, Z.courtyard, Z.rill_and_release, Z.mirror_hall, Z.sanctuary, Z.workshop, Z.terrace):
    env.update(fn())
env['ENV_Diorama'] = Z.diorama()
log('expansion architecture')
for fn in (XZ.cistern, XZ.fall_and_obs, XZ.garden, XZ.shrine_rooms, XZ.forest):
    env.update(fn())
# (bản 8) visible wall torches underground (TORCHES is filled by XZ.cistern)
_tp, _tf = XZ.wall_torches()
prop_chunks['PROP_WallTorches'] = _tp
flames += _tf
gear_specs, gear_static = M.gears_and_board()
env['ENV_GearBoard'] = gear_static
env_objs = chunk_objects(env, C_ENV, ROOT_ENV)
prop_objs = chunk_objects(prop_chunks, C_PROP, ROOT_PROP)

# ============================================================================ 3. MECHANISMS
log('mechanisms')
mech_specs = []
mech_specs += M.gate_dials()
g = L.GATE
yface = L.SOUTH_WALL_Y - L.WALL_T / 2
mech_specs.append(M.lever('I_GateLever', (g['lever'][0], yface - 0.14, g['lever'][1]), (0, -1, 0), seed=1))
mech_specs += M.gate_doors()
mech_specs += [M.mirror_unit(0), M.mirror_unit(1), M.receiver(), M.shutter()]
lv = L.SHUTTER_LEVER
mech_specs.append(M.lever('I_ShutterLever', (lv[0] - 0.55 + 0.18 + 0.14, lv[1], L.HALL_FLOOR + 1.3), (1, 0, 0), seed=2))
mech_specs += M.side_gate()
tt_specs = []
for tt in L.TURNTABLES:
    sp, rotor = M.turntable(tt)
    rotor.children.append(W.rotor_water(rotor, tt))
    mech_specs.append(sp)
mech_specs.append(M.valve_and_sluice())
mech_specs.append(M.waterwheel())
mech_specs += gear_specs
ml = L.MACHINE_LEVER
mech_specs.append(M.lever('I_MachineLever', (ml[0] - 0.14, ml[1], ml[2]), (-1, 0, 0), seed=3))
mech_specs.extend(M.lock_bar())
mech_specs += M.sanct_doors()
for sp in mech_specs:
    realize_into(sp, C_MECH, ROOT_MECH)

# ---- expansion mechanisms, interactables and pickups
log('expansion mechanisms')
exp_specs = []
for fn in (XM.camp_additions, XM.hall_additions, XM.garden_mechs, XM.court_additions, XM.terrace_mechs, XM.workshop_mechs,
           XM.sanctuary_mechs, XM.fall_obs_mechs, XM.cistern_mechs, XM.forest_mechs, XM.shrine_mechs):
    exp_specs += fn()
exp_specs.append(XM.desk_set())
PICKUP = ('I_Gear', 'I_Artifact', 'I_SealHalf', 'I_RubKit', 'I_Backpack', 'I_Recorder', 'I_Note', 'I_Story')
names_seen = set()
for sp in exp_specs:
    assert sp.name not in names_seen, 'duplicate node ' + sp.name
    names_seen.add(sp.name)
    if sp.name.startswith(PICKUP):
        realize_into(sp, C_ITEM, ROOT_ITEM)
        MANIFEST['items'][sp.name] = {'pos': list(sp.pivot)}
    else:
        realize_into(sp, C_MECH, ROOT_MECH)
log('  expansion specs', len(exp_specs), 'auto colliders', XM.auto_colliders(exp_specs))
mech_specs += exp_specs


def walk(sp):
    yield sp
    for c in sp.children:
        yield from walk(c)


# animation parameters (Blender-space angles/distances) -> manifest
for sp in mech_specs:
    for s in walk(sp):
        if hasattr(s, 'open_angle'):
            MANIFEST['movers'][s.name] = {'type': 'hinge', 'angle': s.open_angle}
MANIFEST['movers'].update({
    'A_GateBolt': {'type': 'slide', 'distance': 2.95},     # the whole bar goes into the right pylon (at 1.15 its left half still spanned the opening)
    'A_Shutter': {'type': 'slide', 'distance': 1.75},
    'A_Sluice': {'type': 'slide', 'distance': 0.5},
    'A_LockBar': {'type': 'hinge', 'angle': 47.0},      # its end stays under the door architrave's lintel (z 5.4); 58 ran into it
    'I_GateLever_Arm': {'type': 'hinge', 'angle': 100.0},
    'I_ShutterLever_Arm': {'type': 'hinge', 'angle': 100.0},
    'I_MachineLever_Arm': {'type': 'hinge', 'angle': 100.0},
    'A_ValveWheel': {'type': 'spin', 'angle': 540.0},
    'A_Banjo': {'type': 'hinge', 'angle': 0.0, 'driven': True},          # swing set by the runtime from the gear pair
    'A_BanjoCarriage': {'type': 'slide', 'distance': 0.6, 'driven': True},
    'A_LineShaft': {'type': 'spin', 'angle': 360.0},
})
for i in range(3):
    MANIFEST['movers'][f'A_DialDrum{i}'] = {'type': 'step', 'angle': 72.0}
for i in range(len(L.TURNTABLES)):
    MANIFEST['movers'][f'A_TurnRotor{i}'] = {'type': 'step', 'angle': -90.0}
    MANIFEST['movers'][f'A_TurnPin{i}'] = {'type': 'slide', 'distance': 0.12}
MANIFEST['movers'].update(XM.MOVERS)
MANIFEST['solid_movers'] = sorted(set(XM.SOLID_MOVERS))
missing = [m for m in MANIFEST['movers'] if bpy.data.objects.get(m) is None]
if missing:
    log('WARNING movers without objects:', missing)

# ============================================================================ 4. WATER
log('water')
wspecs = W.channel_specs() + W.wheel_and_return_specs() + W.reservoir_and_fall() + W.expansion_specs() + XZ.WATER
# (bản 9b) still water at the bottom of every drain pit (FX_: not driven by the water views, always there, no shadows)
for k_, (dx0, dx1, dy0, dy1, dz) in enumerate(kit.DRAIN_WATER):
    wspecs.append(Spec(f'FX_DrainWater{k_}', [W.rect(dx0, dx1, dy0, dy1, dz, 'M_Water', n=2, depth=0.2)],
                       pivot=((dx0 + dx1) / 2, (dy0 + dy1) / 2, dz), ao=False))


def water_obj(spec, coll_, root):
    parts = spec.parts
    allco = []
    allf = []
    alluv = []
    allc = []
    off = 0
    for p in parts:
        allco.append(p.co)
        allf += [tuple(i + off for i in f) for f in p.faces]
        alluv.append(p.uv)
        allc.append(p.water_col)
        off += len(p.co)
    part = G.Part(np.concatenate(allco), allf, np.concatenate(alluv), parts[0].mat, nmode='smooth', wear=0, ao=False)
    ob = raw_object(spec.name, part, np.concatenate(allc), coll_)
    piv = np.array(spec.pivot)
    me = ob.data
    co = np.zeros(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get('co', co)
    me.vertices.foreach_set('co', (co.reshape(-1, 3) - piv).ravel())
    me.update()
    ob.location = Vector(spec.pivot)
    parent_to(ob, root)
    # length of the flow path (for timing)
    return ob


for ws in wspecs:
    water_obj(ws, C_WATER, ROOT_WATER)
# rotor waters were created as plain meshes through realize(); convert their colours
for i in range(len(L.TURNTABLES)):
    ob = bpy.data.objects.get(f'W_T{i}')
    if ob is None:
        continue
    tt = L.TURNTABLES[i]
    sp = [s for s in walk([m for m in mech_specs if m.name == f'I_Turn{i}'][0]) if s.name == f'W_T{i}'][0]
    p = sp.parts[0]
    me = ob.data
    lv_ = np.fromiter((i_ for f in p.faces for i_ in f), int)
    me.color_attributes['Col'].data.foreach_set('color', np.asarray(p.water_col, np.float32)[lv_].ravel())
# lilies on the pool (children of W_Pool)
import veg
pool = bpy.data.objects['W_Pool']
for k, (dx, dy, r) in enumerate(((-2.6, -1.5, 0.9), (2.4, 1.6, 0.8), (-0.6, 2.0, 0.6), (3.3, -1.9, 0.5))):
    lil = veg.lily_pads(seed=60 + k, radius=r, count=6)
    lil.name = f'A_Lily{k}'
    lil.location = (L.POOL['center'][0] + dx, L.POOL['center'][1] + dy, L.POOL['full'] + 0.005)
    for uc in list(lil.users_collection):
        uc.objects.unlink(lil)
    C_WATER.objects.link(lil)
    bpy.context.view_layer.update()
    parent_to(lil, pool)

# (the two puddles in the dry pool were removed: a dry pool reads better with damp stains in the floor texture)
MANIFEST['water'] = {
    'order': ['W_F0', 'W_T0', 'W_F1a', 'W_F1b', 'W_T1', 'W_F2', 'W_T2', 'W_F3', 'W_Chute', 'W_Pit', 'W_Tail', 'W_Regulator', 'W_Overflow',
              'W_Release', 'W_Cascade', 'W_Rill', 'W_Spout', 'W_Pool'],
    'branch': ['W_FB0', 'W_T3', 'W_FB1', 'W_T4', 'W_FB2', 'W_Basin', 'W_BucketPour'],
    'cistern': ['W_CisternA', 'W_CisternB', 'W_CisternC', 'W_CisternPoolC0', 'W_CisternPoolC1', 'W_CisternPoolC2'],
    'cistern_levels': dict(L.CISTERN),
    'basin': dict(floor=L.BASIN['floor'], full=L.BASIN['full']),
    'pool_floor': L.POOL['floor'] + 0.05, 'pool_full': L.POOL['full'],
}

# ============================================================================ 5. TERRAIN, UNDERLAYS, VEGETATION
log('vegetation placement')
vegp = D.vegetation()
tree_xy = [(p[1][0], p[1][1]) for p in vegp if not p[0].startswith('far')]
log('terrain')
ter = D.terrain(tree_xy)
tob = raw_object('ENV_Terrain', ter, ter.ground_col, C_ENV)
parent_to(tob, ROOT_ENV)
for k, u in enumerate(D.underlays()):
    o = raw_object(f'ENV_Underlay{k}', u, u.ground_col, C_ENV, smooth=False)
    parent_to(o, ROOT_ENV)

log('vegetation prototypes')
PROTO = {}
proto_coll = coll('PROTO')


def make_proto(key, fn_list):
    objs = []
    for lod, fn in enumerate(fn_list):
        o = fn()
        o.name = f'PROTO_{key}_LOD{lod}'
        for uc in list(o.users_collection):
            uc.objects.unlink(o)
        proto_coll.objects.link(o)
        objs.append(o)
    PROTO[key] = objs


for k in range(4):
    make_proto(f'bl{k}', [lambda k=k, l=l: veg.tree_broadleaf(seed=11 + k, height=8.0 + k * 0.6, lod=l) for l in range(3)])
for k in range(3):
    make_proto(f'tl{k}', [lambda k=k, l=l: veg.tree_tall(seed=21 + k, height=13.0 + k, lod=l) for l in range(3)])
for k in range(2):
    make_proto(f'yg{k}', [lambda k=k, l=l: veg.tree_young(seed=31 + k, height=4.3 + k * 0.4, lod=l) for l in range(3)])
for k in range(3):
    make_proto(f'anc{k}', [lambda k=k, l=l: veg.tree_ancient(seed=111 + k, height=(30.0, 27.0, 33.0)[k], lod=l) for l in range(3)])
make_proto('stg0', [lambda l=l: veg.tree_stairgiant(seed=121, height=27.0, lod=l) for l in range(3)])
make_proto('stg1', [lambda l=l: veg.tree_stairgiant(seed=122, height=27.0, lod=l) for l in range(3)])
for k in range(4):
    make_proto(f'far{k}', [lambda k=k: veg.far_tree(seed=41 + k, height=12.0 + k, kind='tall' if k % 2 else 'broadleaf')])
for k in range(4):
    make_proto(f'bush{k}', [lambda k=k: veg.bush(seed=51 + k, size=1.1 + 0.15 * k, lod=0)])
for k in range(3):
    make_proto(f'fern{k}', [lambda k=k: veg.fern(seed=61 + k, size=0.8 + 0.1 * k)])
for k in range(4):
    make_proto(f'grass{k}', [lambda k=k: veg.grass_tuft(seed=71 + k, size=0.38 + 0.05 * k)])
for k in range(2):
    make_proto(f'flow{k}', [lambda k=k: veg.flowers(seed=81 + k)])
    make_proto(f'reed{k}', [lambda k=k: veg.reeds(seed=91 + k)])
    make_proto(f'leafy{k}', [lambda k=k: veg.leafy_plant(seed=95 + k, size=0.7)])
for k in range(3):
    make_proto(f'rock{k}', [lambda k=k: veg.rock(seed=101 + k, size=1.0, kind='boulder')])

log('tree instances', len(vegp))
far_parts = {}
for idx, (proto, pos, yaw, sc, collide) in enumerate(vegp):
    if proto.startswith('far'):
        far_parts.setdefault(proto, []).append((pos, yaw, sc))
        continue
    grp = bpy.data.objects.new(f'VEG_T{idx:03d}', None)
    C_VEG.objects.link(grp)
    grp.location = pos
    grp.rotation_euler = (0, 0, math.radians(yaw))
    grp.scale = (sc, sc, sc)
    grp.parent = ROOT_VEG
    for lod, po in enumerate(PROTO[proto]):
        inst = bpy.data.objects.new(f'VEG_T{idx:03d}_LOD{lod}', po.data)
        C_VEG.objects.link(inst)
        inst.parent = grp
    if collide:
        if proto.startswith(('anc', 'stg')):   # buttressed giant: wide trunk block
            Z.col('Wood', (pos[0], pos[1], pos[2] + 2.5), (2.6 * sc, 2.6 * sc, 5.0), yaw)
        else:
            Z.col('Wood', (pos[0], pos[1], pos[2] + 1.5), (0.55 * sc, 0.55 * sc, 3.0))


def merged_instances(name, placements, coll_, root):
    """Merge many prototype instances into one mesh (keeps materials, UVs, colours)."""
    import bmesh
    bm = bmesh.new()
    mats = []
    for proto, pos, yaw, sc in placements:
        src = PROTO[proto][0].data
        tmp = bmesh.new()
        tmp.from_mesh(src)
        Mx = (__import__('mathutils').Matrix.Translation(pos) @ __import__('mathutils').Matrix.Rotation(math.radians(yaw), 4, 'Z') @
              __import__('mathutils').Matrix.Scale(sc, 4))
        tmp.transform(Mx)
        # remap material indices
        remap = []
        for m in src.materials:
            if m.name not in mats:
                mats.append(m.name)
            remap.append(mats.index(m.name))
        for f in tmp.faces:
            f.material_index = remap[f.material_index] if f.material_index < len(remap) else 0
        me_tmp = bpy.data.meshes.new('tmp')
        tmp.to_mesh(me_tmp)
        tmp.free()
        bm.from_mesh(me_tmp)
        bpy.data.meshes.remove(me_tmp)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(bpy.data.materials[m])
    ob = bpy.data.objects.new(name, me)
    coll_.objects.link(ob)
    ob.parent = root
    return ob


far_all = []
for proto, lst in far_parts.items():
    far_all += [(proto, p, y, s) for p, y, s in lst]
# eight sectors so the camera only draws the part of the ring it faces
for sec in range(8):
    part = [f for f in far_all if int(((math.atan2(f[1][1] - D.SITE_C[1], f[1][0] - D.SITE_C[0]) + math.pi) / (2 * math.pi)) * 8) % 8 == sec]
    if part:
        merged_instances(f'VEG_FarRing{sec}', part, C_VEG, ROOT_VEG)
log('far forest trees', len(far_all))
sk_part, sk_col = D.canopy_skirt()
sk = raw_object('VEG_Canopy', sk_part, sk_col, C_VEG, smooth=True)
parent_to(sk, ROOT_VEG)
log('undergrowth')
ug = D.undergrowth()
# bushes and boulders are solid (a core box: the outer leaves still brush the camera); grass, ferns and flowers are not
n_ug_cols = 0
for (proto, pos, yaw, sc) in ug:
    if not proto.startswith(('bush', 'rock')):
        continue
    dims = PROTO[proto][0].dimensions
    if proto.startswith('bush'):
        sx, sy, sz = dims[0] * sc * 0.6, dims[1] * sc * 0.6, dims[2] * sc * 0.85
    else:
        sx, sy, sz = dims[0] * sc * 0.82, dims[1] * sc * 0.82, dims[2] * sc
    if sz < 0.42 + (0.15 if proto.startswith('rock') else 0.0):
        continue
    Z.col('Veg' if proto.startswith('bush') else 'Rock', (pos[0], pos[1], pos[2] + sz / 2), (sx, sy, sz), yaw)
    n_ug_cols += 1
log('undergrowth colliders', n_ug_cols)
zones_ug = {}
for (proto, pos, yaw, sc) in ug:
    x, y = pos[0], pos[1]
    if y < L.SOUTH_WALL_Y - 0.5:
        key = 'Camp' if x < 0 else 'CampE'
    elif x < L.WEST_WALL_X - 0.5:
        key = 'Forest' if y > 13.0 else 'ForestS'
    elif x < -8.5:
        key = 'West'
    elif x > 16.4:
        key = 'Terrace'
    elif y > 8.0:
        key = 'North'
    else:
        key = 'Court'
    zones_ug.setdefault(key, []).append((proto, pos, yaw, sc))
for key, lst in zones_ug.items():
    o = merged_instances(f'VEG_Under_{key}', lst, C_VEG, ROOT_VEG)
    log('  undergrowth', o.name, len(lst))
log('ivy + cliffs')
for k, (w, h, sd, top, yaw) in enumerate(D.ivy_list()):
    o = veg.ivy_curtain(width=w, height=h, seed=sd)
    o.name = f'VEG_Ivy{k:02d}'
    for uc in list(o.users_collection):
        uc.objects.unlink(o)
    C_VEG.objects.link(o)
    o.location = (top[0], top[1], top[2] - h)
    o.rotation_euler = (0, 0, math.radians(yaw))
    o.parent = ROOT_VEG
for k, (length, height, sd, base, yaw) in enumerate(D.cliffs()):
    o = veg.cliff_segment(length=length, height=height, seed=sd)
    o.name = f'ENV_Cliff{k:02d}'
    for uc in list(o.users_collection):
        uc.objects.unlink(o)
    C_ENV.objects.link(o)
    bb = np.array([v.co[:] for v in o.data.vertices])
    ymin = bb[:, 1].min()
    o.location = (0, 0, 0)
    # shift so the front face sits on the requested line
    ang = math.radians(yaw)
    off = Vector((0, -ymin, 0))
    o.rotation_euler = (0, 0, ang)
    Rm = __import__('mathutils').Matrix.Rotation(ang, 3, 'Z')
    o.location = Vector(base) + Rm @ off
    o.parent = ROOT_ENV
    # collider along the cliff front (deep box); the two terrace segments stop short of the alcove behind the fall
    d = Rm @ Vector((0, 1, 0))
    c = Vector(base) + d * 2.0
    cl = length
    if sd in (110, 111):
        trim = 0.0
        cl = length - trim
        c = c + Rm @ Vector(((-trim / 2) if sd == 110 else (trim / 2), 0, 0))
    Z.col('Rock', (c.x, c.y, base[2] + height / 2), (cl, 4.0, height), yaw)

# ============================================================================ 6. LIGHTS, FX, ANCHORS, ZONES, EMITTERS
log('anchors + fx')
for (name, parts, pos, kind) in flames:
    o = mesh_object('FX_Flame_' + name[2:], parts, pos, ao=False, coll=C_FX)
    parent_to(o, ROOT_FX)
    e = empty(name, pos, coll=C_ANCH)
    parent_to(e, ROOT_ANCH)
    MANIFEST['lights'].append({'name': name, 'kind': kind})
for (name, pos, kind) in Z.LIGHTS + XZ.LIGHTS:
    if bpy.data.objects.get(name) is None:
        e = empty(name, pos, coll=C_ANCH)
        parent_to(e, ROOT_ANCH)
        MANIFEST['lights'].append({'name': name, 'kind': kind})
# light shafts (soft beam cards)
beams = list(Z.BEAMS)
sk = L.skylight_point()
beams.append(('FX_BeamSkylight', (sk[0], sk[1], L.HALL['roof'] + 0.3), L.M1, 1.25))
# (forest light-shaft cards removed: as flat cards they read as slabs; the haze + dust motes carry the mood)
for (name, top, bot, w) in beams:
    top = np.array(top, float)
    bot = np.array(bot, float)
    d = bot - top
    side = np.cross(d, (0, 0, 1))
    if np.linalg.norm(side) < 1e-6:
        side = np.array([1.0, 0, 0])
    side = side / np.linalg.norm(side) * w / 2
    cards = []
    for rot in (0, math.pi / 2):
        s = G.rot_axis(d, rot) @ side
        co = np.array([top - s * 0.7, top + s * 0.7, bot + s, bot - s])
        cards.append(G.Part(co, [(0, 1, 2, 3)], [(0, 1), (1, 1), (1, 0), (0, 0)], 'M_Beam', nmode='flat', wear=0, ao=False))
    o = mesh_object(name, cards, tuple(bot), ao=False, coll=C_FX)
    parent_to(o, ROOT_FX)

A = []
cp = L.CHECKPOINTS
A.append(('P_Spawn', (cp[0][0], cp[0][1], cp[0][2])))
A.append(('P_SpawnLook', (cp[0][3], cp[0][4], cp[0][2] + 1.6)))
A.append(('P_Menu', L.CAMP['menu_cam']))
A.append(('P_MenuLook', L.CAMP['menu_look']))
for i, c in enumerate(cp):
    z = c[2] if c[2] is not None else float(D.terrain_height(np.array([c[0]]), np.array([c[1]]))[0])
    A.append((f'P_CP{i}', (c[0], c[1], z)))
    A.append((f'P_CP{i}Look', (c[3], c[4], z + 1.6)))
A.append(('P_EndCam', L.END_CAMERA['pos']))
A.append(('P_EndLook', L.END_CAMERA['look']))
A.append(('P_SideGateView', (L.SIDE_GATE['x'], L.SIDE_GATE['y'], L.COURT + 1.6)))
A.append(('P_SunFrom', (0.0, 0.0, 50.0)))
A.append(('P_SunTo', tuple(np.array((0.0, 0.0, 50.0)) + np.array(L.SUN_DIR) * 10)))
A.append(('AX_O', (0, 0, 0)))
A.append(('AX_X', (1, 0, 0)))
A.append(('AX_Y', (0, 1, 0)))
A.append(('AX_Z', (0, 0, 1)))
# audio emitters
A += [('P_FallLanding', (L.WATERFALL['x'], L.WATERFALL['land_y'], L.RESERVOIR['water'])),
      ('S_Waterfall', (L.WATERFALL['x'], L.WATERFALL['land_y'], 5.0)), ('S_Wheel', (L.WHEEL['x'], L.WHEEL['y'], L.WHEEL['z'])),
      ('S_Mechanism', L.GEAR_CENTERS[1]), ('S_Fountain', (L.SPOUT['at'][0], L.SPOUT['at'][1], 0.4)),
      ('S_StreamTerrace', (24.0, 13.3, 3.6)), ('S_StreamTail', (13.0, 21.6, 0.9)), ('S_StreamRill', (8.75, 2.0, 0.4)),
      ('S_Reservoir', (29.5, 20.4, 3.8)), ('S_Sluice', (L.SLUICE['x'], L.SLUICE['y'], 3.6)), ('S_SideGate', (L.SIDE_GATE['x'], L.SIDE_GATE['y'], 1.5)),
      ('S_Regulator', (L.REGULATOR['c'][0], L.REGULATOR['c'][1], 0.9)), ('S_Camp', (-4.0, -30.0, 1.2)), ('S_Hall', (-14.0, -2.0, 2.0)),
      ('S_SanctDoor', (0.0, 12.0, 3.0)), ('S_GateDoor', (0.0, -18.0, 2.0)), ('S_LockBar', L.LOCK_BAR['pivot'])]
A += [(n_, tuple(p_)) for n_, p_ in XZ.ANCHORS]
for name, pos in A:
    e = empty(name, pos, coll=C_ANCH)
    parent_to(e, ROOT_ANCH)
MANIFEST['emitters'] = [n_ for n_, _ in A if n_.startswith('S_')]
# zones (boxes): reverb/ambience areas
ZONES = [('ZONE_Camp', (0.0, -31.0, 2.0), (34.0, 28.0, 8.0)), ('ZONE_Court', (-2.0, -5.0, 3.0), (35.0, 26.0, 8.0)),
         ('ZONE_Hall', (-14.5, -2.0, 3.0), (9.6, 13.4, 5.0)), ('ZONE_Sanctuary', (0.0, 19.4, 4.5), (12.0, 12.8, 6.0)),
         ('ZONE_Workshop', (13.2, 14.6, 2.5), (7.6, 10.8, 4.5)), ('ZONE_Terrace', (25.5, 3.0, 4.0), (18.0, 42.0, 6.0)),
         ('ZONE_Garden', (-13.5, 16.5, 3.0), (11.0, 22.0, 8.0)),
         ('ZONE_Forest', (-41.8, 19.5, 8.0), (44.6, 33.0, 20.0)), ('ZONE_Cistern', (-5.0, 9.0, -2.9), (38.0, 38.0, 4.4)),
         ('ZONE_SteleRoom', (3.9, 16.0, -3.0), (6.4, 8.2, 4.2)), ('ZONE_Alcove', (30.2, 28.4, 6.6), (5.4, 8.2, 8.6)),
         ('ZONE_Observatory', (30.9, 30.8, 13.0), (12.2, 11.2, 4.4))]
for name, c, s in ZONES:
    b = G.box(s, bev=0.0, mat='M_Collision')
    o = mesh_object(name, [b.move(*c)], c, ao=False, coll=C_ANCH)
    parent_to(o, ROOT_ANCH)
    MANIFEST['zones'].append(name)

# gameplay triggers (TRIG_*) and runtime-switched colliders (COLX_*): boxes on the shared unit cube, like the colliders
_tcube = bpy.data.meshes.new('TRIG_UnitCube')
_tcube.from_pydata([(x, y, z) for x in (-0.5, 0.5) for y in (-0.5, 0.5) for z in (-0.5, 0.5)], [],
                   [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
_tcube.materials.append(G.get_material('M_Collision'))
_tcube.update()
for row in XZ.TRIGS + [(n_, c_, s_, 0.0) for n_, c_, s_ in XZ.COLX]:
    name, c, sz, yaw = row
    o = bpy.data.objects.new(name, _tcube)
    C_ANCH.objects.link(o)
    o.location = Vector(c)
    o.rotation_euler = (0.0, 0.0, math.radians(yaw))
    o.scale = tuple(max(v, 0.01) for v in sz)
    parent_to(o, ROOT_ANCH)
    (MANIFEST['triggers'] if name.startswith('TRIG_') else MANIFEST['switchable']).append(name)

# ============================================================================ 7. COLLISION
log('collision', len(Z.COLS))
# boundary around the camp (follows the dense undergrowth band)
pts = D.CAMP_BOUND
for i in range(len(pts) - 1):
    a, b = np.array(pts[i]), np.array(pts[i + 1])
    d = b - a
    nrm_ = np.array([-d[1], d[0]]) / np.linalg.norm(d)
    if np.dot((a + b) / 2 - D.CAMP_C, nrm_) < 0:
        nrm_ = -nrm_
    Z.col_seg('Boundary', a + nrm_ * 0.9, b + nrm_ * 0.9, -1.0, 3.0, 0.6)
# every box collider is ONE shared unit cube; size/rotation live in the object transform,
# so Unity's BoxCollider (center 0, size 1 from the mesh bounds) matches the box exactly, even when rotated.
_cube = bpy.data.meshes.new('COL_UnitCube')
_cv = [(x, y, z) for x in (-0.5, 0.5) for y in (-0.5, 0.5) for z in (-0.5, 0.5)]
_cube.from_pydata(_cv, [], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
_cube.materials.append(G.get_material('M_Collision'))
_cube.update()
for (name, c, s, yaw, pitch) in Z.COLS:
    o = bpy.data.objects.new(name, _cube)
    C_COL.objects.link(o)
    o.location = Vector(c)
    o.rotation_euler = (math.radians(pitch), 0.0, math.radians(yaw))     # XYZ: tilt (ramps) first, then yaw
    o.scale = (max(s[0], 0.01), max(s[1], 0.01), max(s[2], 0.01))
    parent_to(o, ROOT_COL)
# terrain collider: the visual terrain's 1.25 m grid where people walk outside the walls (camp, forest), coarser elsewhere;
# a safety floor at -0.5 under the precinct, with holes where the stairs go down into the cistern and up to the observatory
xs = np.arange(-66.25, 50.01, 1.25)
ys = np.arange(-56.25, 42.51, 1.25)
X, Y = np.meshgrid(xs, ys)
H = D.terrain_height(X, Y)
ny, nx = X.shape
co = np.stack([X, Y, np.maximum(H, -0.5)], -1).reshape(-1, 3)


def _col_face_ok(j, i):
    if max(H[j, i], H[j, i + 1], H[j + 1, i], H[j + 1, i + 1]) <= -1.5:
        return False
    mx, my = (X[j, i] + X[j, i + 1]) / 2, (Y[j, i] + Y[j + 1, i]) / 2
    return not any(h[0] <= mx <= h[1] and h[2] <= my <= h[3] for h in L.TERRAIN_COL_HOLES)


faces = [(j * nx + i, j * nx + i + 1, (j + 1) * nx + i + 1, (j + 1) * nx + i) for j in range(ny - 1) for i in range(nx - 1) if _col_face_ok(j, i)]
tp = G.Part(co, faces, [(0, 0)] * sum(len(f) for f in faces), 'M_Collision', nmode='flat', wear=0, ao=False)
o = mesh_object('COL_Terrain', [tp], (0, 0, 0), ao=False, coll=C_COL)
parent_to(o, ROOT_COL)
# Unity's mesh collider only stops you from the side its faces point to: every face of the ground collider must face up
_down = sum(1 for p_ in o.data.polygons if p_.normal.z <= 0.0)
assert _down == 0, f'COL_Terrain: {_down} faces point down (people would fall through the ground in Unity)'
log('  COL_Terrain faces up:', len(o.data.polygons))

# ============================================================================ 7b. SETTLE small objects on what holds them
# Pickups, notes and loose finds are authored at nominal heights; furniture, terrain and shelves come from other modules,
# so some of them ended up hovering above (or sunk into) their support. Lying objects drop onto the surface under them,
# pinned papers move flush against the wall behind them. Moves are logged and the manifest positions follow.
SETTLE_PREFIX = ('I_Journal', 'I_Flashlight', 'I_RubKit', 'I_Disc', 'I_Handle', 'I_Gear', 'I_Artifact', 'I_SealHalf', 'I_Backpack',
                 'I_Recorder', 'I_Note', 'I_Story', 'I_StarRule', 'I_TabletCrate')
SETTLE_SKIP = ('I_Story14', 'I_Story15', 'I_Story17')     # Mai's UV paint marks are painted ON walls already


def settle_items():
    from mathutils.bvhtree import BVHTree
    dg = bpy.context.evaluated_depsgraph_get()
    targets = [o for o in bpy.data.objects if o.type == 'MESH' and o.name.startswith(SETTLE_PREFIX) and o.name not in SETTLE_SKIP
               and o.parent is not None and o.parent.name in ('ITEMS', 'MECH')]
    own = set()
    for t in targets:
        own.add(t.name)
        own.update(c.name for c in t.children_recursive)
    verts, faces = [], []
    for o in bpy.data.objects:
        if o.type != 'MESH' or o.name in own or o.name.startswith(('COL_', 'TRIG_', 'ZONE_', 'W_', 'FX_', 'PROTO_', 'VEG_', 'A_LumenGlow')):
            continue
        if {c.name for c in o.users_collection} & {'PROTO', 'COLLISION', 'WATER', 'FX', 'ANCHORS'}:
            continue
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        mw = o.matrix_world
        base = len(verts)
        verts += [mw @ v.co for v in me.vertices]
        faces += [[base + i for i in p.vertices] for p in me.polygons]
        ev.to_mesh_clear()
    bvh = BVHTree.FromPolygons(verts, faces)
    moved = 0
    for t in targets:
        meshes = [t] + [c for c in t.children_recursive if c.type == 'MESH']
        pts, big_n, big_a = [], None, -1.0
        for m in meshes:
            ev = m.evaluated_get(dg)
            me = ev.to_mesh()
            mw = m.matrix_world
            pts += [mw @ v.co for v in me.vertices]
            for p in me.polygons:
                if p.area > big_a:
                    big_a, big_n = p.area, (mw.to_3x3() @ p.normal).normalized()
            ev.to_mesh_clear()
        if not pts:
            continue
        lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
        hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
        ext = hi - lo
        delta = Vector((0, 0, 0))
        paper = t.name.startswith(('I_Note', 'I_Story')) and abs(big_n.z) < 0.5 and ext.z > 0.1
        if not paper:
            # lying: rest the lowest points on the highest surface found right under them
            low = [p for p in pts if p.z < lo.z + 0.012]
            step = max(1, len(low) // 24)
            best = None
            for p in low[::step]:
                h = bvh.ray_cast(Vector((p.x, p.y, lo.z + 0.06)), Vector((0, 0, -1)), 3.0)
                if h[0] is not None and (best is None or h[0].z > best):
                    best = h[0].z
            if best is None:
                log('  settle: nothing under', t.name)
                continue
            dz = best + 0.002 - lo.z
            if abs(dz) > 0.004:
                if dz < -1.6:
                    log('  settle: WARNING floating far above anything', t.name, round(dz, 3))
                    continue
                if dz < -0.25:
                    log('  settle: WARNING large drop', t.name, round(dz, 3))
                delta = Vector((0, 0, dz))
        else:
            # pinned / standing paper: push it flush against the nearest wall along its face normal
            c = (lo + hi) / 2
            n = Vector((big_n.x, big_n.y, 0)).normalized()
            best = None
            for sgn in (-1, 1):
                d = n * sgn
                for off in (Vector((0, 0, 0)), Vector((0, 0, ext.z * 0.3)), Vector((0, 0, -ext.z * 0.3))):
                    h = bvh.ray_cast(c + off, d, 0.6)
                    if h[0] is not None and (best is None or h[3] < best[0]):
                        best = (h[3], d)
            if best is None:
                log('  settle: no wall behind', t.name)
                continue
            half = abs((hi - lo).dot(best[1])) / 2
            gap = best[0] - half
            if gap > 0.006:
                delta = best[1] * (gap - 0.004)
        if delta.length > 0:
            t.location = t.location + delta
            if t.name in MANIFEST['items']:
                MANIFEST['items'][t.name]['pos'] = [v + d for v, d in zip(MANIFEST['items'][t.name]['pos'], delta)]
            log('  settle', t.name, tuple(round(v, 3) for v in delta))
            moved += 1
    bpy.context.view_layer.update()
    log('  settled', moved, 'of', len(targets))


log('settle items')
settle_items()

# ============================================================================ 8. AO BAKE (Cycles) for static environment
def ao_bake(objs, dist=1.2, samples=32):
    SC.render.engine = 'CYCLES'
    SC.cycles.device = 'CPU'
    SC.cycles.samples = samples
    w = bpy.data.worlds.new('AOWorld')
    SC.world = w
    w.light_settings.distance = dist
    SC.render.bake.target = 'VERTEX_COLORS'
    # occluders: everything visible except collision/anchors/fx
    for o in bpy.data.objects:
        o.hide_render = o.name.startswith(('COL_', 'ZONE_', 'FX_', 'PROTO_', 'W_'))
    for ob in objs:
        me = ob.data
        if 'AOtmp' not in me.color_attributes:
            me.color_attributes.new('AOtmp', 'FLOAT_COLOR', 'CORNER')
        me.color_attributes.active_color_name = 'AOtmp'
        if len(me.materials) == 0:
            me.materials.append(G.get_material('M_Sandstone'))
    bpy.ops.object.select_all(action='DESELECT')
    for ob in objs:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    t = time.time()
    bpy.ops.object.bake(type='AO')
    log('  AO bake', len(objs), 'objects', f'{time.time() - t:.1f}s')
    for ob in objs:
        me = ob.data
        n = len(me.loops)
        a = np.zeros(n * 4, np.float32)
        me.color_attributes['AOtmp'].data.foreach_get('color', a)
        a = a.reshape(-1, 4)
        c = np.zeros(n * 4, np.float32)
        me.color_attributes['Col'].data.foreach_get('color', c)
        c = c.reshape(-1, 4)
        ao = np.clip(a[:, 0], 0, 1)
        ao = 0.25 + 0.75 * ao ** 0.8          # keep it soft
        c[:, 0] = np.minimum(c[:, 0], 1.0) * ao
        me.color_attributes['Col'].data.foreach_set('color', c.ravel())
        me.color_attributes.remove(me.color_attributes['AOtmp'])
        me.color_attributes.active_color_name = 'Col'
    for o in bpy.data.objects:
        o.hide_render = False


if '--no-ao' not in ARGS:
    log('AO bake')
    static = [o for o in bpy.data.objects if o.type == 'MESH' and (o.name.startswith(('ENV_', 'PROP_')) or o.name.startswith('I_'))
              and not o.name.startswith('ENV_Cliff') and 'Col' in o.data.color_attributes]
    ao_bake(static)

log('re-oriented inside-out pieces:', G.ORIENT_FLIPS[0], sorted(G.ORIENT_LOG.items(), key=lambda t: -t[1])[:40])
# ============================================================================ 9. CLEAN, EXPORT
for o in list(proto_coll.objects):
    pass
for o in bpy.data.objects:
    if o.type == 'MESH':
        for s in o.material_slots:
            if s.material is None:
                s.material = G.get_material('M_Sandstone')

log('manifest + layout json')
L.export_json(os.path.join(OUT, 'layout.json'))
MANIFEST['handedness_note'] = 'angles are BLENDER right-handed degrees about the *_Axis empties; Unity converts using AX_ anchors.'
MANIFEST['solutions'] = {'gate': list(L.GATE_SOLUTION), 'mirrors': list(L.MIRROR_SOLUTION), 'mirror_initial': list(L.MIRROR_INITIAL),
                         'turntables': [list(t['solution']) for t in L.TURNTABLES], 'turn_initial': [t['initial'] for t in L.TURNTABLES]}
MANIFEST['materials'] = sorted({s.material.name for o in bpy.data.objects if o.type == 'MESH' for s in o.material_slots if s.material})
json.dump(MANIFEST, open(os.path.join(OUT, 'WorldManifest.json'), 'w'), indent=1, ensure_ascii=False)

# surface map for footsteps (128x128 over x -72..84, y -90..74): 0 stone, 1 dirt, 2 grass, 3 wood, 4 wet
from PIL import Image
sx = np.linspace(-72, 84, 256)
sy = np.linspace(-90, 74, 256)
SX, SY = np.meshgrid(sx, sy)
dp = D.dist_to_polyline(SX, SY, L.CAMP['path'])
dc = np.hypot(SX - D.CAMP_C[0], SY - D.CAMP_C[1])
surf = np.full(SX.shape, 2, np.uint8)
surf[(dp < 1.4) | (dc < 6.0)] = 1
fx0_, fx1_, fy0_, fy1_ = L.FOREST_REGION
reg_ = (SX > fx0_) & (SX < fx1_) & (SY > fy0_) & (SY < fy1_)
fd_ = np.full(SX.shape, 9.0)
fd_[reg_] = D.forest_d(SX[reg_], SY[reg_])
surf[fd_ < -0.4] = 1
surf[D.in_precinct(SX, SY, 0.0)] = 0
img = Image.fromarray((surf[::-1] * 40).astype(np.uint8), 'L')
img.save(os.path.join(OUT, 'SurfaceMap.png'))

stats = {'objects': len(bpy.data.objects), 'meshes': len(bpy.data.meshes),
         'tris_total_unique': int(sum(sum(len(p.vertices) - 2 for p in m.polygons) for m in bpy.data.meshes))}
log('stats', stats)
json.dump(stats, open(os.path.join(OUT, 'stats.json'), 'w'))

if '--no-export' not in ARGS:
    log('export FBX')
    # prototypes are not exported (only their instances / merged meshes)
    for o in proto_coll.objects:
        o.hide_set(True)
        o.hide_viewport = True
    bpy.ops.object.select_all(action='DESELECT')
    for o in bpy.data.objects:
        if not o.name.startswith('PROTO_'):
            o.select_set(True)
    bpy.context.view_layer.update()
    import fbxfix
    fbxfix.patch_fbx_bake_hierarchy()   # nested objects were written in Blender space (trees in the sky, mover axes off)
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, 'World.fbx'), use_selection=True, apply_unit_scale=True,
                             apply_scale_options='FBX_SCALE_ALL', axis_forward='-Z', axis_up='Y', bake_space_transform=True,
                             object_types={'EMPTY', 'MESH'}, use_mesh_modifiers=True, mesh_smooth_type='OFF', use_custom_props=False,
                             add_leaf_bones=False, colors_type='LINEAR', use_tspace=False, path_mode='STRIP', embed_textures=False,
                             use_mesh_edges=False, prioritize_active_color=True, use_triangles=True)
    log('FBX size', os.path.getsize(os.path.join(OUT, 'World.fbx')) // 1024, 'KB')
if '--save-blend' in ARGS:
    matlib.ensure_all()
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, 'world.blend'), compress=True)
    log('saved blend')
log('done')
