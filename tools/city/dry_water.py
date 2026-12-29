"""The 100 m water planes under the map (build_world_city, z -1.07 m, the swimming contract) over dry land in a district:
on the bedrijventerrein a teleport landed the player on them and he swam until the tiles streamed in (09-12, walk_test
bedr_a/b/c). Writes assets/street/stad2/dry_water.json: per district the plane centres (stadsplan metres, the 100 m
grid of the planes) whose square touches no water (scene water polygons, plan ditches + 3 m); wereld_stad2 hides those.
  python tools/city/dry_water.py [district ...]      (default: bedrijven)
"""
import json
import pathlib
import sys

from shapely.geometry import LineString, Polygon, box
from shapely.ops import unary_union

ROOT = pathlib.Path(__file__).resolve().parents[2]
scene = json.loads((ROOT / "assets" / "street" / "stad2" / "scene.json").read_text(encoding="utf-8"))
plan = json.loads((ROOT / "assets" / "city" / "stadsplan_v2.json").read_text(encoding="utf-8"))
wet = unary_union([Polygon(w[0], w[1:]).buffer(0) for w in scene["water"]] +
                  [LineString([q[:2] for q in d]).buffer(3.0) for d in plan["ditches"]])
out = {}
for dist in sys.argv[1:] or ["bedrijven"]:
    poly = Polygon(next(d["poly"][0] for d in plan["districts"] if d["id"] == dist))
    x0, y0, x1, y1 = poly.bounds
    cells = []
    for gx in range(int(x0 // 100) * 100 - 50, int(x1) + 100, 100):        # plane centres sit at 50 + 100 k
        for gy in range(int(y0 // 100) * 100 - 50, int(y1) + 100, 100):
            sq = box(gx - 50, gy - 50, gx + 50, gy + 50)
            # only squares wholly in the district: a plane shared with the neighbour keeps its water
            if poly.buffer(1.0).contains(sq) and not sq.intersects(wet):
                cells.append([gx, gy])
    out[dist] = cells
    print(f"[dry] {dist}: {len(cells)} dry planes")
(ROOT / "assets" / "street" / "stad2" / "dry_water.json").write_text(json.dumps(out), encoding="utf-8")
