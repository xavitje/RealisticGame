"""Check: no lamp post, tree or sign on (or within 20 cm of) the roads of grond3.json. Run after grond3.py and wegvrij.py."""
import json
import sys

from shapely import STRtree
from shapely.geometry import Point, Polygon

import wegvrij

d, t = (json.loads((wegvrij.OUT / f).read_text(encoding="utf-8")) for f in ("grond3.json", "tiles.json"))
road = [Polygon(r[0], r[1:]).buffer(0) for c in d.values() for n in ("asphalt", "red", "brick", "mid") for r, _ in c[n]]
tree = STRtree(road)
things = [("lamp", k, p) for k, v in t.items() for p in v.get("added_lamps", [])]
things += [("tree", k, wegvrij.free(*p, wegvrij.TREE)) for k, v in t.items() for p in v.get("added_trees", [])]
things += [("sign", k, s[:2]) for k, c in d.items() for s in c["signs"]]
bad = [q for q in things if q[2] and len(tree.query(Point(q[2]), predicate="dwithin", distance=0.2))]
print(f"[weg_check] {len(things)} lamps, trees and signs, {len(bad)} on the road", bad[:20])
sys.exit(bool(bad))
