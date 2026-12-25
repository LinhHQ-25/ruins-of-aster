"""Round-trip check of build/World.fbx: re-import into an empty Blender scene and verify names, hierarchy, anchors and colliders."""
import bpy, sys, json, re
from mathutils import Vector
sys.path.insert(0, '/home/claude/work/blender/world')
import layout as L
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath='/home/claude/work/build/World.fbx', axis_forward='-Z', axis_up='Y', use_custom_normals=True)
names = {o.name: o for o in bpy.data.objects}
src = open('/home/claude/work/unity/Scripts/Runtime/WorldRig.cs').read()
req = re.findall(r'"((?:P|I|A|W)_[A-Za-z0-9]+)"', src[src.index('static readonly string[] Required'):src.index('public static Transform FindWorldRoot')])
rules = open('/home/claude/work/unity/Scripts/Core/Rules.cs').read()
req += re.findall(r'"(I_[A-Za-z0-9]+)"', rules[rules.index('AllInteractables'):])
man = json.load(open('/home/claude/work/build/WorldManifest.json'))
req += list(man['movers'].keys()) + [l['name'] for l in man['lights']] + man['zones'] + man['water']['order']
req += ['AX_O', 'AX_X', 'AX_Y', 'AX_Z', 'P_SunFrom', 'P_SunTo', 'P_Skylight', 'P_ReceiverTarget', 'A_ReceiverGlow', 'A_MirrorYoke0_N', 'A_MirrorYoke1_N', 'COL_Terrain']
req = [n for n in set(req) if not any(o != n and o.startswith(n) and o[len(n):].isdigit() for o in req)]   # drop prefixes like "I_Dial"
# prefixes used with StartsWith / string concatenation in Rules ("I_Gear" + k): satisfied when numbered nodes exist
req = [n for n in req if n in names or not any(o.startswith(n) and o[len(n):][:1].isdigit() for o in names)]
missing = sorted(set(n for n in req if n not in names))
print('required names:', len(set(req)), 'missing:', missing)
bad_axis = [n for n in man['movers'] if n in names and (n + '_Axis') not in names]
print('movers without _Axis:', bad_axis)
wrong_parent = [o.name for o in bpy.data.objects if o.name.endswith('_Axis') and (o.parent is None or o.parent.name != o.name[:-5])]
print('axis empties with wrong parent:', wrong_parent)
cols = [o for o in bpy.data.objects if o.name.startswith('COL_') and o.name != 'COL_Terrain']
nonunit = [o for o in cols if o.type == 'MESH' and max(abs(v.co[i]) for v in o.data.vertices for i in range(3)) > 0.5001]
print('COL boxes:', len(cols), 'with non-unit mesh:', len(nonunit))
import zones as Z
# compare a few collider world sizes against the layout definitions (built in the same python session order is not available; use dims)
dims_ok = sum(1 for o in cols if min(o.matrix_world.to_scale()) > 0.009)
print('COL boxes with positive scale:', dims_ok)
sp = names['P_Spawn'].matrix_world.translation
cp = L.CHECKPOINTS[0]
print('P_Spawn', tuple(round(c, 3) for c in sp), 'expected', (cp[0], cp[1], cp[2]))
for n in ('A_GateDoorL', 'I_Mirror0', 'A_Wheel', 'W_Pool'):
    print(n, tuple(round(c, 3) for c in names[n].matrix_world.translation))
meshes = [o for o in bpy.data.objects if o.type == 'MESH' and not o.name.startswith('COL_')]
nocol = [o.name for o in meshes if not o.data.color_attributes]
nouv = [o.name for o in meshes if not o.data.uv_layers]
print('meshes:', len(meshes), 'without vertex colours:', nocol[:10], 'without UVs:', nouv[:10])
mats = sorted({s.material.name for o in meshes for s in o.material_slots if s.material})
print('materials:', len(mats), [m for m in mats if m not in man['materials']])
lod = [o.name for o in bpy.data.objects if re.match(r'VEG_T\d+$', o.name)]
lodok = sum(1 for n in lod if all((n + f'_LOD{i}') in names for i in range(3)))
print('tree groups:', len(lod), 'with LOD0-2:', lodok)
