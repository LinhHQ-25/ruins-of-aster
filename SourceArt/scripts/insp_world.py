import bpy, sys
bpy.ops.wm.open_mainfile(filepath='/home/claude/work/build/world.blend')
for n in sys.argv[sys.argv.index('--')+1:]:
    o=bpy.data.objects.get(n)
    if not o: print(n,'MISSING'); continue
    import mathutils
    if o.type=='MESH':
        bb=[o.matrix_world@mathutils.Vector(c) for c in o.bound_box]
        mn=[min(v[i] for v in bb) for i in range(3)]; mx=[max(v[i] for v in bb) for i in range(3)]
        print(n, o.type, 'loc',tuple(round(x,2) for x in o.matrix_world.translation), 'bb',[round(x,2) for x in mn],[round(x,2) for x in mx], len(o.data.polygons),'polys', [m.name for m in o.data.materials], 'parent', o.parent.name if o.parent else None)
    else:
        print(n, o.type, tuple(round(x,2) for x in o.matrix_world.translation), 'children',[c.name for c in o.children])
