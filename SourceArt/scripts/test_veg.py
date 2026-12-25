import bpy, sys, time
sys.path.insert(0,'/home/claude/work/blender/veg')
bpy.ops.wm.read_factory_settings(use_empty=True)
import veg
def tris(o):
    return sum(len(p.vertices)-2 for p in o.data.polygons)
tests=[('broadleaf0',lambda: veg.tree_broadleaf(1,8,0)),('tall0',lambda: veg.tree_tall(2,14,0)),('young',lambda: veg.tree_young(3,4.5,0)),
('far',lambda: veg.far_tree(4,12)),('bush',lambda: veg.bush(5,1.2,0)),('fern',lambda: veg.fern(6,0.8)),('leafy',lambda: veg.leafy_plant(7,0.7)),
('grass',lambda: veg.grass_tuft(8,0.4)),('flowers',lambda: veg.flowers(9)),('reeds',lambda: veg.reeds(10)),('ivy_curtain',lambda: veg.ivy_curtain(3,4,11)),
('ivy_strand',lambda: veg.ivy_strand([(0,0,3),(0.5,0,2.5),(1,0,3)],12)),('lily',lambda: veg.lily_pads(13,1,7)),('rock',lambda: veg.rock(14,1.0,'boulder')),
('slab',lambda: veg.rock(15,1.0,'slab')),('cliff',lambda: veg.cliff_segment(12,10,16))]
for n,f in tests:
    t=time.time()
    try:
        o=f(); objs=o if isinstance(o,(list,tuple)) else [o]
        print(n,'OK',[ (x.name,tris(x), [m.name for m in x.data.materials], 'Col' in x.data.color_attributes) for x in objs if x.type=='MESH'], round(time.time()-t,1),'s')
    except Exception as e:
        import traceback; traceback.print_exc(); print(n,'FAIL',e)
