"""Quick look: python look.py <car> [views] -> /tmp-style folder given by OUT, render next to the crop of the sheet."""
import importlib, os, sys, time
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.environ.get("REFS", "/home/user/w")]
import bpy
import bl
bpy.ops.wm.read_factory_settings(use_empty=True)
car, views = sys.argv[1], (sys.argv[2] if len(sys.argv) > 2 else "hero,side,front,top").split(",")
out = os.environ.get("OUT", "/home/user/w/out"); os.makedirs(out, exist_ok=True)
t = time.time()
C = importlib.import_module(car)
import shell
P = shell.build(C, float(os.environ.get("STEP", .02)))
import mats
from surf import move, join, rot
M = mats.make(**C.SPEC["kleur"])
w = C.wheels()
P["wheels"] = join(*[move(w, rot("z", 0 if s > 0 else 180), (x, s * C.HALF, C.R)) for x in C.HUBS for s in (1, -1)])
O = {k: bl.add(k, m, M) for k, m in P.items()}
bl.street(os.environ.get("HDR", "/home/user/w/hdr/wide4k.hdr"), float(os.environ.get("TURN", 0)), float(os.environ.get("STR", 1)), float(os.environ.get("SUN", .5))) if not os.environ.get("STUDIO") else bl.studio()
print("built", round(time.time() - t, 1), {k: len(m.F) for k, m in P.items()})
for v in views:
    loc, tg, lens, size = {**bl.VIEWS, **getattr(C, "VIEWS", {})}[v]
    inside = v.startswith("in")
    O["cabin"].hide_render = O["lining"].hide_render = v == "in_open"
    if v == 'in_dash':
        F_ = bl.fill((loc[0] + .1, loc[1], loc[2] + .12), (tg[0], tg[1], tg[2] - .05), float(os.environ.get('VUL', 16)))
    k = float(os.environ.get('BIG', 1)); size = (int(size[0] * k), int(size[1] * k))
    bl.shoot(f"{out}/{car}_{v}.jpg", loc, tg, lens, size, int(os.environ.get('SPP', 24)), exposure=float(os.environ.get('EV', 0)) + (1.4 if v == 'in_dash' else .3 if inside else 0))
    if v == 'in_dash':
        F_.hide_render = True
print("done", round(time.time() - t, 1))
import compare
views = [v for v in views if v in bl.VIEWS and not v.startswith("in")]
if views:
    compare.sheet(car, views, out)
