"""check_fbx_transforms.py — reads build/World.fbx with a raw FBX parser (no importer conventions) and checks that every
node's world transform, as Unity will compute it, equals the Blender scene (build/world.blend) converted to FBX axes.

  python3 check_fbx_transforms.py [World.fbx] [world.blend]

Unity evaluates FBX nodes as  World = Parent * T * R(XYZ euler) * S.  With bake_space_transform the expected world
matrix of every object is  G * M_blender * G^-1  (G: Blender Z-up -> FBX Y-up). Exit code 1 on any mismatch.
"""
import math, sys
import numpy as np

sys.path.insert(0, '/usr/local/lib/python3.13/dist-packages/bpy/5.1/scripts/addons_core')
import bpy  # noqa: E402
from io_scene_fbx import parse_fbx  # noqa: E402

FBX = sys.argv[1] if len(sys.argv) > 1 else '/home/claude/work/build/World.fbx'
BLEND = sys.argv[2] if len(sys.argv) > 2 else '/home/claude/work/build/world.blend'


def child(el, name):
    for c in el.elems:
        if c.id == name:
            return c


def fbx_world(path):
    root, _ = parse_fbx.parse(path)
    objs, conns = child(root, b'Objects'), child(root, b'Connections')
    models = {}
    for e in objs.elems:
        if e.id == b'Model':
            props = {}
            p70 = child(e, b'Properties70')
            if p70:
                for p in p70.elems:
                    props[p.props[0].decode()] = p.props[4:]
            for k in ('PreRotation', 'PostRotation', 'RotationPivot', 'ScalingPivot', 'RotationOffset', 'ScalingOffset'):
                if k in props and np.abs(np.array(props[k], float)).max() > 1e-6:
                    raise SystemExit('unsupported FBX property %s on %s' % (k, e.props[1]))
            models[e.props[0]] = (e.props[1].split(b'\x00')[0].decode(), props)
    parent = {c.props[1]: c.props[2] for c in conns.elems if c.props[0] == b'OO' and c.props[1] in models}

    def local(props):
        t = np.array(props.get('Lcl Translation', [0, 0, 0]), float)
        rx, ry, rz = np.radians(props.get('Lcl Rotation', [0, 0, 0]))
        s = np.array(props.get('Lcl Scaling', [1, 1, 1]), float)
        Rx = np.array([[1, 0, 0], [0, math.cos(rx), -math.sin(rx)], [0, math.sin(rx), math.cos(rx)]])
        Ry = np.array([[math.cos(ry), 0, math.sin(ry)], [0, 1, 0], [-math.sin(ry), 0, math.cos(ry)]])
        Rz = np.array([[math.cos(rz), -math.sin(rz), 0], [math.sin(rz), math.cos(rz), 0], [0, 0, 1]])
        M = np.eye(4)
        M[:3, :3] = Rz @ Ry @ Rx @ np.diag(s)
        M[:3, 3] = t
        return M

    out = {}
    for uid, (name, props) in models.items():
        M, p, depth = local(props), parent.get(uid), 0
        while p in models:
            M = local(models[p][1]) @ M
            p = parent.get(p)
            depth += 1
        out[name] = (M, depth)
    return out


fbx = fbx_world(FBX)
bpy.ops.wm.open_mainfile(filepath=BLEND)
bpy.context.view_layer.update()
G = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], float)
bad, n, by_depth = [], 0, {}
for name, (W, depth) in fbx.items():
    ob = bpy.data.objects.get(name)
    if ob is None:
        continue
    n += 1
    by_depth[depth] = by_depth.get(depth, 0) + 1
    Mb = np.array(ob.matrix_world)
    dp = np.linalg.norm(W[:3, 3] - G @ Mb[:3, 3])
    dr = np.abs(W[:3, :3] - G @ Mb[:3, :3] @ G.T).max()
    if dp > 0.005 or dr > 0.002:
        bad.append((name, depth, round(float(dp), 3), round(float(dr), 3)))
print('FBX nodes compared with world.blend:', n, 'by hierarchy depth:', dict(sorted(by_depth.items())))
print('mismatched world transforms:', len(bad))
for b in bad[:25]:
    print('  ', b)
sys.exit(1 if bad else 0)
