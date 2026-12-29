"""28-12: the plan's water ran out in the meadow of the edge cells (tiles.json "meadow", city_scene2.py): the Amstel stopped at a lawn 30 m
past the ring road's new bridge, until the polder's own river (polder_full.py) took over at the cell edge. This takes that water out of the
meadow and gives it the natural bank of the park lake (city_scene2.py "bank"): 4 m, grass above and mud at and under the waterline.
Run after city_scene2.py, before build_tile (safe to run again):  python tools/city/rivier_rand.py
"""
import json

from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union

import city_scene as cs
from city_scene2 import BANK_DROP, BANK_MUD, BANK_W, OUT, PLAN, multi
from wegvrij import inside

F = OUT / "tiles.json"
tiles = json.loads(F.read_text(encoding="utf-8"))
plan = json.loads(PLAN.read_text(encoding="utf-8"))["water"]
water, haven = multi(next(w["poly"] for w in plan if w["name"] == "Amstel")), unary_union([multi(w["poly"]) for w in plan if w["name"] != "Amstel"])
done = []
for k, t in tiles.items():
    if not t.get("meadow"):
        continue
    lawn = unary_union([Polygon(r[0], r[1:]).buffer(0) for r in t["meadow"]])
    if haven.intersection(lawn).area > 1.0:      # a 1-12 m strip of lawn lay in the water between the harbour and the sea: no bank there
        lawn = lawn.difference(haven)
        t["meadow"] = cs.rings0(lawn)
        done.append((k, "harbour"))
    wet = water.intersection(lawn)
    if wet.area < 1.0:
        continue
    deep = [water.buffer(-d) for d in (BANK_MUD, BANK_W)]
    bands = {"gras": wet.difference(deep[0]), "slib": wet.intersection(deep[0]).difference(deep[1])}
    t["meadow"] = cs.rings0(lawn.difference(water))
    t["water"] = t["water"] + cs.rings0(wet)
    t["bank"] = {m: [[[(x, y, round(-BANK_DROP * min(1.0, water.boundary.distance(Point(x, y)) / BANK_W), 3)) for x, y in r] for r in p]
                     for p in cs.rings0(g)] for m, g in bands.items()}
    t["kade"] = True              # build_tile.py: the land of this tile keeps its brick quay
    done.append((k, round(wet.area)))
    x, y = wet.representative_point().coords[0]
    assert not any(inside((x, y), r[0]) for r in t["meadow"]), k
F.write_text(json.dumps(tiles), encoding="utf-8")
print("[rivier_rand] tile, water m2 taken out of the meadow:", done)
