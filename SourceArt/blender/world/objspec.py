"""objspec.py — turn propgeo.Part lists into named Blender objects with pivots, anchors and children."""
import bpy, sys
import numpy as np
from mathutils import Vector
sys.path.insert(0, '/home/claude/work/blender/props')
import propgeo as G


class Spec:
    """A separately named object (moving part, interactable, anchor group).
    parts   : list of propgeo.Part in WORLD coordinates (may be empty -> empty object)
    pivot   : world position that becomes the object origin
    axis    : optional world direction; creates child empty '<name>_Axis' at pivot + axis
    empties : list of (name, world_pos) child anchors
    children: list of Spec parented to this one
    """

    def __init__(self, name, parts=(), pivot=(0, 0, 0), axis=None, empties=(), children=(), ao=True,
                 ao_dist=None, mesh_from=None, rot_euler=None):
        self.name = name
        self.parts = list(parts)
        self.pivot = tuple(float(c) for c in pivot)
        self.axis = axis
        self.empties = list(empties)
        self.children = list(children)
        self.ao = ao
        self.ao_dist = ao_dist
        self.mesh_from = mesh_from      # name of an existing object whose mesh data is shared (linked)
        self.rot_euler = rot_euler      # (rx, ry, rz) radians, only for mesh_from objects


def empty(name, pos, parent=None, size=0.15, coll=None):
    e = bpy.data.objects.new(name, None)
    e.empty_display_size = size
    e.empty_display_type = 'PLAIN_AXES'
    (coll or bpy.context.scene.collection).objects.link(e)
    if parent is not None:
        e.parent = parent
        e.matrix_parent_inverse = parent.matrix_world.inverted()
    e.location = Vector(pos)
    if parent is not None:
        # location given in world: convert
        e.matrix_world.translation = Vector(pos)
    return e


def mesh_object(name, parts, pivot=(0, 0, 0), ao=True, ao_dist=None, coll=None, ao_extra=None):
    ob = G.finalize(name, parts, collection=coll, ao=ao, ao_dist=ao_dist, ao_rays=16, ao_extra=ao_extra)
    piv = np.array(pivot, float)
    if np.any(piv != 0):
        me = ob.data
        n = len(me.vertices)
        co = np.zeros(n * 3, np.float32)
        me.vertices.foreach_get('co', co)
        co = co.reshape(-1, 3) - piv
        me.vertices.foreach_set('co', co.ravel())
        me.update()
        ob.location = Vector(pivot)
    return ob


def realize(spec, parent=None, coll=None):
    if spec.mesh_from is not None:
        src = bpy.data.objects[spec.mesh_from]
        ob = bpy.data.objects.new(spec.name, src.data)
        (coll or bpy.context.scene.collection).objects.link(ob)
        ob.location = Vector(spec.pivot)
        if spec.rot_euler is not None:
            ob.rotation_euler = spec.rot_euler
    elif spec.parts:
        ob = mesh_object(spec.name, spec.parts, spec.pivot, spec.ao, spec.ao_dist, coll)
    else:
        ob = bpy.data.objects.new(spec.name, None)
        ob.empty_display_size = 0.2
        (coll or bpy.context.scene.collection).objects.link(ob)
        ob.location = Vector(spec.pivot)
    if parent is not None:
        from mathutils import Matrix
        mw = Matrix.LocRotScale(ob.location, ob.rotation_euler, ob.scale)
        ob.parent = parent
        ob.matrix_parent_inverse = parent.matrix_world.inverted()
        ob.matrix_basis = mw
    bpy.context.view_layer.update()
    if spec.axis is not None:
        a = np.array(spec.axis, float)
        a = a / np.linalg.norm(a)
        empty(spec.name + '_Axis', tuple(np.array(spec.pivot) + a), parent=ob, coll=coll)
    for en, ep in spec.empties:
        empty(en, ep, parent=ob, coll=coll)
    for ch in spec.children:
        realize(ch, ob, coll)
    return ob
