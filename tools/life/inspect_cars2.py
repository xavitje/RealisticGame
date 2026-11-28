"""Niveau 8: per car, the largest objects (to spot ground planes, backdrops and unit-scale problems) and object types."""
import pathlib
import sys
from collections import Counter

import bpy
from mathutils import Vector

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from inspect_cars import CARS, load  # noqa: E402  (inspect_cars runs its loop only under __main__? no: guarded below)

for k, p in CARS.items():
    load(p)
    objs = list(bpy.context.scene.objects)
    rows = []
    for o in objs:
        if o.type != "MESH":
            continue
        pts = [o.matrix_world @ Vector(c) for c in o.bound_box]
        d = [max(v[i] for v in pts) - min(v[i] for v in pts) for i in range(3)]
        c = sum(pts, Vector()) / 8
        rows.append((max(d), o.name, [round(x, 2) for x in d], [round(x, 2) for x in c], len(o.data.polygons)))
    rows.sort(reverse=True)
    print(f"== {k} types={dict(Counter(o.type for o in objs))} unit={bpy.context.scene.unit_settings.scale_length}")
    for r in rows[:6]:
        print("   ", r[1][:40], r[2], "c", r[3], "f", r[4])
