"""30-12: parked bicycles that stand more than 15 cm on the new carriageway or cycle track get a place on the pavement beside it.
  python tools/city/fiets_plan.py <props.json of wereld_props_lijst.py> <plan.json>     plan: {tile: [[x, y, angle, x2, y2, angle2] or [x, y, angle] = no room, goes]}
Also writes <plan>_los.json: every other loose thing that stands on the road (list only)."""
import json
import math
import sys

import numpy as np
from shapely import STRtree, box, points
from shapely.affinity import rotate, translate
from shapely.geometry import Point, Polygon
from shapely.ops import unary_union

import wegvrij

HALF, SIDE, GAP = 0.95, 0.3, 0.30            # half length and half width of a bicycle, free strip along the kerb (m)
PLANTS = ("celandine", "leaf", "blad", "grass", "gras", "Leaf", "Grass", "weed", "moss")


def shape(x, y, a, extra=0.0):
    return translate(rotate(box(-HALF - extra, -SIDE - extra, HALF + extra, SIDE + extra), a, (0, 0), use_radians=True), x, y)


def tree_of(polys):
    return STRtree(polys), polys


def near(index, g, d=0.0):
    t, polys = index
    return [polys[i] for i in t.query(g.buffer(d) if d else g)]


def deep(index, x, y, a):
    """How far (m) a wheel stands inside the road."""
    ends = [Point(x + s * 0.55 * math.cos(a), y + s * 0.55 * math.sin(a)) for s in (-1, 1)]
    road = unary_union(near(index, Point(x, y), 4))
    return max((e.distance(road.boundary) if road.contains(e) else 0.0 for e in ends), default=0.0), road


def place(x, y, a, road, walk, things):
    """The nearest free spot along the kerb, or None."""
    edge = road.boundary
    best = None
    for line in getattr(edge, "geoms", [edge]):
        for s in np.arange(0, line.length, 0.4):
            p, q = line.interpolate(s), line.interpolate(min(line.length, s + 0.2))
            if p.distance(Point(x, y)) > 14 or p.distance(q) < 1e-6:
                continue
            t = math.atan2(q.y - p.y, q.x - p.x)
            for off in (GAP + SIDE + 0.02, 0.9, 1.3):
                for side in (1, -1):
                    c = (p.x - math.sin(t) * off * side, p.y + math.cos(t) * off * side)
                    d = math.dist(c, (x, y)) + off          # rather close to the kerb
                    if best and d >= best[0]:
                        continue
                    g = shape(*c, t)
                    if road.distance(g) >= GAP and unary_union(near(walk, g)).buffer(0.01).contains(g) and not any(o.intersects(g) for o in near(things, g)):
                        b = t if math.cos(t - a) >= 0 else t + math.pi
                        best = (d, *c, b)
    return best


def world(src):
    """The props list, the roads, the pavements and everything a parked thing may not touch."""
    ground, tiles = (json.loads((wegvrij.OUT / f).read_text(encoding="utf-8")) for f in ("grond3.json", "tiles.json"))
    props = json.loads(open(src, encoding="utf-8").read())

    def polys(*names):
        return [p for c in ground.values() for n in names for r, *_ in c[n] if (p := Polygon(r[0], r[1:]).buffer(0)).area > 0]
    road, walk = tree_of(polys("asphalt", "red", "brick", "mid")), tree_of(polys("walk"))
    block = [Point(p[:2]).buffer(0.9) for t in tiles.values() for n in ("trees", "added_trees") for p in t.get(n, []) if isinstance(p[0], (int, float))]
    block += [Point(wegvrij.free(*p[:2], wegvrij.TREE)).buffer(0.9) for t in tiles.values() for p in t.get("added_trees", [])]
    block += [Point(p[:2]).buffer(0.3) for t in tiles.values() for n in ("lamps", "added_lamps", "bollards") for p in t.get(n, []) if isinstance(p[0], (int, float))]
    for v in props.values():
        for slot, (_, f) in v["slots"].items():
            if not slot.startswith(("Bike_", "Prop_", "AK_rooster", "celandine")) and f:
                a = np.array(f)
                block += [Point(p).buffer(0.25) for p in np.unique(np.round(a[a[:, 2] > 0.2][:, :2] / 0.25) * 0.25, axis=0)]
    return props, road, walk, block


def main(src, dst):
    props, road, walk, block = world(src)
    bikes = [(k, *b[:3]) for k, v in props.items() for b in v["bikes"] if 1.2 < b[3] < 2.2]
    wrong, right = [], []
    for k, x, y, a in bikes:
        d, r = deep(road, x, y, a)
        (wrong if d > 0.15 else right).append((k, x, y, a, d))
    block += [shape(x, y, a, 0.1) for _, x, y, a, _ in right]
    plan, gone = {}, 0
    for k, x, y, a, d in sorted(wrong, key=lambda w: w[4]):
        new = place(x, y, a, unary_union(near(road, Point(x, y), 16)), walk, tree_of(block))
        gone += new is None
        plan.setdefault(k, []).append([x, y, a] + ([round(v, 3) for v in new[1:]] if new else []))
        if new:
            block.append(shape(*new[1:], 0.1))
            assert deep(road, *new[1:])[0] == 0
    json.dump(plan, open(dst, "w"))
    loose = []
    for k, v in props.items():
        for slot, (n, f) in v["slots"].items():
            if slot.startswith(("Bike_", "Prop_", "AK_rooster")) or any(w in slot for w in PLANTS) or not f:
                continue
            pts = points(np.array(f)[:, :2])
            on = {i for i, j in zip(*road[0].query(pts, predicate="within"))}
            for g in clusters([f[i] for i in on]):
                x, y = sum(p[0] for p in g) / len(g), sum(p[1] for p in g) / len(g)
                r = unary_union(near(road, Point(x, y), 4))
                dd = max(Point(p[:2]).distance(r.boundary) for p in g)
                if dd > 0.15:
                    loose.append([k, slot, round(x, 1), round(y, 1), round(dd, 2), round(max(p[2] for p in g), 2), len(g)])
    json.dump(loose, open(dst.replace(".json", "_los.json"), "w"))
    print(f"[fiets] {len(bikes)} bicycles, {len(wrong)} more than 15 cm on the road in {len(plan)} tiles: {len(wrong) - gone} get a place, {gone} have no room; {len(loose)} other things")


def clusters(pts, cell=0.6):
    grid = {}
    for p in pts:
        grid.setdefault((math.floor(p[0] / cell), math.floor(p[1] / cell)), []).append(p)
    while grid:
        todo, group = [next(iter(grid))], []
        while todo:
            c = todo.pop()
            if c in grid:
                group += grid.pop(c)
                todo += [(c[0] + i, c[1] + j) for i in (-1, 0, 1) for j in (-1, 0, 1)]
        yield group


if __name__ == "__main__":
    main(*sys.argv[1:])
