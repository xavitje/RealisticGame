"""30-12: tram masts on the cycle track of the Utrechtseweg go sideways to the pavement or the verge; the span wire is stretched with them. And the rack that has no place goes.
  python tools/city/mast_plan.py <props.json> <plan.json>      plan for wereld_fiets_stoep.py LAB_GROEP: ["stretch", x, y (middle of the pair), angle to the mast, half length, half width, along, out]"""
import json
import math
import sys

import numpy as np
from shapely.geometry import Point

from fiets_plan import clusters, near, tree_of, world

import wegvrij

# pairs that still stand on the cycle track: (mast, mast), as rek_plan.py found them
PAIRS = [((103.3, -527.2), (116.3, -526.8)), ((104.2, -557.2), (117.2, -556.8)), ((105.1, -587.1), (118.1, -586.8)), ((106.0, -617.1), (119.0, -616.7)),
         ((106.9, -647.1), (119.9, -646.7)), ((107.8, -677.1), (120.8, -676.7))]


def main(src, dst):
    props, road, walk, block = world(src)
    ground = json.loads((wegvrij.OUT / "grond3.json").read_text(encoding="utf-8"))
    from shapely.geometry import Polygon
    green = tree_of([p for c in ground.values() for n in ("walk", "grass") for e in c.get(n, []) if (p := Polygon(*((e[0][0], e[0][1:]) if isinstance(e[0][0][0], list) else (e[0], e[1:]))).buffer(0)).area > 0])
    things = tree_of(block)
    where = {}
    for k, v in props.items():
        for g in clusters(v["slots"].get("AK_mast", (0, []))[1]):
            where.setdefault((round(float(np.mean([p[0] for p in g])), 1), round(float(np.mean([p[1] for p in g])), 1)), set()).add(k)
    plan = {}
    for pair in PAIRS:
        mx, my = (pair[0][0] + pair[1][0]) / 2, (pair[0][1] + pair[1][1]) / 2
        half = math.dist(*pair) / 2

        def free(q):
            own = min(q.distance(Point(m)) for m in pair) < 0.35
            return any(o.contains(q) for o in near(green, q)) and not any(o.distance(q) < 0.42 for o in near(road, q, 0.5)) and (own or not any(o.distance(q) < 0.3 for o in near(things, q, 0.4)))
        best = None
        for s in sorted(np.arange(-10, 10.1, 0.5), key=abs):
            outs = []
            for m in pair:
                a = math.atan2(m[1] - my, m[0] - mx)
                t = (-math.sin(a), math.cos(a))
                sg = s if m is pair[0] else -s            # the same way along the street for both
                outs.append(next((float(d) for d in np.arange(0, 5.01, 0.1) if free(Point(m[0] + math.cos(a) * d + t[0] * sg, m[1] + math.sin(a) * d + t[1] * sg))), None))
            if None not in outs and (best is None or abs(s) + sum(outs) < best[0]):
                best = (abs(s) + sum(outs), float(s), outs)
        print(pair, "->", best, [sorted(where.get(m, "?")) for m in pair])
        if best:
            for m, d in zip(pair, best[2]):
                a = math.atan2(m[1] - my, m[0] - mx)
                for k in set().union(*(where.get(q, set()) for q in pair)):
                    plan.setdefault(k, []).append(["stretch", mx, my, a, half, 0.3, best[1] if m is pair[0] else -best[1], round(d, 2)])
    a, b = (-759.9, 481.26), (-762.98, 478.71)
    x, y = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
    print("rack -8_4 stands on", [n for c in ground.values() for n in ("asphalt", "red", "brick", "mid", "walk") for r, *_ in c[n] if Polygon(r[0], r[1:]).buffer(0).contains(Point(x, y))])
    plan["-8_4"] = [["gone", x, y, math.atan2(b[1] - a[1], b[0] - a[0]), math.dist(a, b) / 2 + 0.6, 1.1, 0, 0]]
    json.dump(plan, open(dst, "w"))


if __name__ == "__main__":
    main(*sys.argv[1:])
