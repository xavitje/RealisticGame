"""30-12: bicycle racks (with their bicycles), the cabinet and the tram masts that stand on the road: where they go.
  python tools/city/rek_plan.py <props.json> <plan.json>      plan: {tile: [[kind, x, y, angle, half length, half width, dx, dy]]} for wereld_fiets_stoep.py LAB_GROEP"""
import json
import math
import sys

import numpy as np
from shapely import box
from shapely.affinity import rotate, translate
from shapely.geometry import LineString, Point
from shapely.ops import unary_union

import wegvrij
from fiets_plan import clusters, near, tree_of, world

# rack: first and last hoop as measured in the props list; cabinet: its middle
RACKS = {"-8_4": ((-759.9, 481.26), (-762.98, 478.71)), "-6_5": ((-577.65, 597.31), (-581.57, 596.5)),
         "-1_6": ((-70.84, 625.8), (-70.65, 628.79)), "-5_-3": ((-481.02, -226.71), (-481.4, -229.68))}
CABINET = {"-9_2": (-850.87, 204.5)}


def turned(x, y, a, hl, hw):
    return translate(rotate(box(-hl, -hw, hl, hw), a, (0, 0), use_radians=True), x, y)


def shift(g, road, walk, things, reach, gap=0.3):
    r, w = unary_union(near(road, g, reach + 1)), unary_union(near(walk, g, reach + 1)).buffer(0.01)
    steps = np.arange(-reach, reach + 0.01, 0.1)
    for dx, dy in sorted(((a, b) for a in steps for b in steps), key=lambda q: math.hypot(*q)):
        m = translate(g, dx, dy)
        if r.distance(m) >= gap and w.contains(m) and not any(o.intersects(m) for o in near(things, m)):
            return round(float(dx), 2), round(float(dy), 2)


def main(src, dst):
    props, road, walk, block = world(src)
    plan = {}
    for k, ends in {**RACKS, **CABINET}.items():
        rack = k in RACKS
        (x, y), a = (np.mean(ends, axis=0), math.atan2(ends[1][1] - ends[0][1], ends[1][0] - ends[0][0])) if rack else (ends, 0.0)
        hl, hw = (math.dist(*ends) / 2 + 0.6, 1.1) if rack else (0.65, 0.65)
        g = turned(x, y, a, hl, hw)
        free = tree_of([o for o in block if not o.intersects(g)])          # its own parts are no obstacle
        d = shift(turned(x, y, a, hl - 0.2, hw - 0.15), road, walk, free, 6.0)
        print("rack" if rack else "cabinet", k, round(float(x), 1), round(float(y), 1), "->", d)
        if d:
            plan.setdefault(k, []).append(["rack" if rack else "cabinet", float(x), float(y), a, hl, hw, *d])
    masts = {}
    for k, v in props.items():
        for g in clusters([f for f in v["slots"].get("AK_mast", (0, []))[1]]):
            masts.setdefault((round(np.mean([p[0] for p in g]), 1), round(np.mean([p[1] for p in g]), 1)), set()).add(k)
    lines = [LineString(t["line"]) for t in json.loads((wegvrij.ROOT / "assets/city/stadsplan_v2.json").read_text(encoding="utf-8"))["tram"]]
    things, done = tree_of(block), set()

    def bad(q):
        return any(o.contains(q) for o in near(road, q))
    for m in sorted(masts):
        if m in done or not bad(Point(m)):
            continue
        tram = min(lines, key=lambda t: t.distance(Point(m)))
        c = tram.interpolate(tram.project(Point(m)))
        other = min(masts, key=lambda o: math.dist(o, (2 * c.x - m[0], 2 * c.y - m[1])))
        assert math.dist(other, (2 * c.x - m[0], 2 * c.y - m[1])) < 1.5, (m, other)
        done |= {m, other}
        a = math.atan2(other[1] - m[1], other[0] - m[0])
        t = (-math.sin(a), math.cos(a))
        ok = None
        for s in sorted(np.arange(-14, 14.1, 0.25), key=abs):
            two = [Point(p[0] + t[0] * s, p[1] + t[1] * s) for p in (m, other)]
            if not any(any(o.distance(q) < 0.15 for o in near(road, q, 0.2)) or any(o.distance(q) < 0.3 for o in near(things, q, 0.3) if s and o.distance(Point(m)) > 0.3 and o.distance(Point(other)) > 0.3) for q in two):
                ok = float(s)
                break
        print("masts", m, other, "->", ok)
        if ok is not None:
            for k in masts[m] | masts[other]:
                plan.setdefault(k, []).append(["mast", (m[0] + other[0]) / 2, (m[1] + other[1]) / 2, a, math.dist(m, other) / 2 + 0.6, 0.3, round(t[0] * ok, 3), round(t[1] * ok, 3)])
    json.dump(plan, open(dst, "w"))


if __name__ == "__main__":
    main(*sys.argv[1:])
