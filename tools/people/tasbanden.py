"""How the bag's shoulder straps fit each playable body (31-12). SM_tasbanden was made on Pieter; for every other body this
finds the move and scale (as in ULabPlayerComponent::FitStraps) that keeps the straps as far off the clothes as on Pieter, and
for the women as on Anne (both fitted by eye in the game).

Run: blender -b --factory-startup -P tools/people/tasbanden.py      (after export_people_blender.py with all <name>_Heist)
Prints the rows for StrapFits in LabPlayerComponent.cpp.
"""
import ast
import json
import pathlib
import re

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT = pathlib.Path(__file__).resolve().parents[2]
SRC = ROOT / "unreal" / "export" / "mensen"
DATA = json.loads((SRC / "people.json").read_text())
P = np.array(ast.literal_eval(re.search(r"^STRAP = (\(\(.*?\)\))$", (ROOT / "tools/props/heler_spullen.py").read_text(encoding="utf-8"), re.M | re.S)[1]), float)
Q = np.vstack([a + (b - a) * t for a, b in zip(P, P[1:]) for t in np.arange(4) / 4])


def body(n):
    """Distance from the clothes in cm (inside is negative) for points given from spine_03: ahead, across, up."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    k = next(k for k in DATA["people"][n] if k.endswith("Outfits"))
    bpy.ops.import_scene.fbx(filepath=str(SRC / n / f"{k}.fbx"))
    o = next(x for x in bpy.data.objects if x.type == "MESH")
    v = [o.matrix_world @ q.co * 100 for q in o.data.vertices]
    tree = BVHTree.FromPolygons(v, [list(f.vertices) for f in o.data.polygons])
    x, y, z = DATA["spine"][n]                    # Unreal faces +Y, the export mirrors that to -Y
    out = []

    def far(q):
        r = []
        for side in (1, -1):
            for a, b, c in q:
                p = Vector((x + side * b, -(y + a), z + c))
                hit, nrm, _, d = tree.find_nearest(p)
                r.append(d if (p - hit).dot(nrm) > 0 else -d)
        return np.array(r)
    print("BODY", n, len(v), "spine", [round(c, 1) for c in (x, y, z)])
    return far


ANNE = np.array([-4.5, 0, 0.92, 0.76])            # AnneStraps of 21-12
BASE = {"man": body("Pieter_Heist")(Q), "vrouw": body("Anne_Heist")(Q * (ANNE[3], ANNE[2], 1) + (ANNE[0], 0, ANNE[1]))}
WOMEN = "Naomi Yara Femke Esra Mei Dewi".split()
for n in sorted(DATA["spine"]):
    if not n.endswith("_Heist") or n in ("Pieter_Heist", "Anne_Heist"):
        continue
    far, vrouw = body(n), n[:-6] in WOMEN
    base, start = (BASE["vrouw"], ANNE) if vrouw else (BASE["man"], np.array([0, 0, 1, 1.0]))

    def cost(f):
        e = far(Q * (f[3], f[2], 1) + (f[0], 0, f[1])) - base
        sunk = np.minimum(far(Q * (f[3], f[2], 1) + (f[0], 0, f[1])) - np.minimum(base, 1.2), 0)   # a strap half in the chest shows at once
        return float(np.mean(np.where(e < 0, 3, 1) * e ** 2) + 40 * np.mean(sunk ** 2) + (f - start) ** 2 @ (0.02, 0.02, 20, 5))
    f, step = start.copy(), np.array([2, 2, 0.08, 0.08])
    first = best = cost(f)
    while step[0] > 0.1:
        moved = False
        for i in range(4):
            for s in (1, -1):
                g = f.copy()
                g[i] += s * step[i]
                if (c := cost(g)) < best:
                    f, best, moved = g, c, True
        if not moved:
            step /= 2
    e = far(Q * (f[3], f[2], 1) + (f[0], 0, f[1]))
    print("OFF", *(f"{a:.0f}/{z:.0f}:{b:.1f}({c:.1f})" for (a, _, z), b, c in zip(Q, e, base)))
    print(f'FIT {{TEXT("{n[:-6]}"), {f[0]:.1f}f, {f[1]:.1f}f, {f[2]:.2f}f, {f[3]:.2f}f}},   cost {first:.1f} -> {best:.1f}, off the clothes {e.min():.1f}..{e.max():.1f} cm')
