"""Dump the real footprint (2D convex hull of every vertex) of each hall build_tile.hall() puts on a bedrijfshal plot,
for the overlap check (tools/city/check_bedrijven.py; Rafi 08-12: "een paar gebouwen zitten in elkaar").

Run: blender -b --factory-startup -P tools/district/hall_footprints.py -- [tile keys, default: every tile with a hall]
Writes assets/street/stad2/hall_footprints.json  {building id: {"tile", "hull": [[x, y], ...], "type"}}
"""
import json
import pathlib
import random
import sys

import bpy

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_tile as bt  # noqa: E402

D = bt.ROOT / "assets" / "street" / "stad2"


def hull(pts):
    pts = sorted(set(pts))
    if len(pts) < 3:
        return pts
    def half(seq):
        h = []
        for p in seq:
            while len(h) >= 2 and (h[-1][0] - h[-2][0]) * (p[1] - h[-2][1]) - (h[-1][1] - h[-2][1]) * (p[0] - h[-2][0]) <= 0:
                h.pop()
            h.append(p)
        return h
    lo, hi = half(pts), half(reversed(pts))
    return lo[:-1] + hi[:-1]


assert hull([(0, 0), (1, 0), (1, 1), (0, 1), (0.5, 0.5)]) == [(0, 0), (1, 0), (1, 1), (0, 1)]
scene = json.loads((D / "scene.json").read_text(encoding="utf-8"))
tiles = json.loads((D / "tiles.json").read_text(encoding="utf-8"))
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
keys = argv or [k for k, t in tiles.items() if any(scene["buildings"][i].get("type") == "bedrijfshal" for i in t.get("buildings", []))]
out = {}
for k in keys:
    ix, iy = (int(v) for v in k.split("_"))
    for bi in tiles[k]["buildings"]:
        b = scene["buildings"][bi]
        if b.get("type") != "bedrijfshal" or not b.get("fronts"):
            continue
        bpy.ops.wm.read_factory_settings(use_empty=True)
        coll = bpy.context.scene.collection
        if not bt.hall(b, 1000 * ix + iy + bi, coll):
            continue
        bpy.context.view_layer.update()
        pts = []
        names = set()
        for o in bpy.data.objects:
            if o.type == "MESH" and o.users_collection and not o.name.startswith(("LeafCard", "Water")):   # as build_tile exports
                mw = o.matrix_world
                pts += [tuple(round(c, 2) for c in (mw @ v.co).xy) for v in o.data.vertices]
                names.add(o.name.split("_")[0])
        out[b["id"]] = dict(tile=k, hull=[list(p) for p in hull(pts)], parts=sorted(names)[:6])
        print(f"[fp] {k} {b['id']}: {len(pts)} verts", flush=True)
(D / "hall_footprints.json").write_text(json.dumps(out), encoding="utf-8")
print(f"[fp] {len(out)} halls", flush=True)
