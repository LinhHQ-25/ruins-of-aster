"""Quick look-dev render of single assets: python3 look_test.py <expr> <out.png> [samples] [dist] [h]"""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import preview as PV
import veg
expr, out = sys.argv[1], sys.argv[2]
samples = int(sys.argv[3]) if len(sys.argv) > 3 else 24
dist = float(sys.argv[4]) if len(sys.argv) > 4 else 18
h = float(sys.argv[5]) if len(sys.argv) > 5 else 4
sc = PV.new_scene((800, 600), samples)
PV.ground()
obs = eval(expr, {'veg': veg})
if not isinstance(obs, (list, tuple)):
    obs = [obs]
x = 0.0
xs = []
for ob in obs:
    w = max(ob.dimensions.x, 0.5)
    xs.append(x + w / 2)
    x += w + 0.3
for ob, xx in zip(obs, xs):
    ob.location.x = xx - x / 2
ch = float(sys.argv[6]) if len(sys.argv) > 6 else 1.7
PV.camera((0, -dist, ch), (0, 0, h), lens=30)
PV.add_haze(start=40, half=150)
PV.render(out)
