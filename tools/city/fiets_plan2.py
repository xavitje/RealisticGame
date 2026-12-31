"""31-12: after fiets_plan.py: the bicycles it did not see (two that touch, or one that stands on the pavement already), found by their own frame: 576 faces of paint each,
in the slot of a bicycle or in AK_vuilniszak (black ones share the paint of the bin bags).   python tools/city/fiets_plan2.py <props.json> <plan.json> <plan2.json>"""
import collections
import json
import math
import sys

import numpy as np

import fiets_plan as F
from shapely import unary_union
from shapely.geometry import Point


def bicycles(props):
    """[tile, x, y, angle] of every bicycle in a props list."""
    bikes = []
    for k, v in props.items():
        for slot, (n, f) in v["slots"].items():
            if n % 576 or not slot.startswith(("Bike_", "AK_vuilniszak")):
                continue
            s, parts = max(1, n // 3000), collections.defaultdict(list)
            if len(f) != math.ceil(n / s):                       # something above 1.6 m: not only bicycles
                continue
            for i, p in enumerate(f):
                parts[i * s // 576].append(p)
            for q in parts.values():
                a = np.array(q)[:, :2]
                m = a.mean(0)
                d = np.linalg.eigh(np.cov((a - m).T))[1][:, 1]
                t = (a - m) @ d
                if 1.7 < t.max() - t.min() < 2.1:
                    x, y = m + d * (t.max() + t.min()) / 2
                    bikes.append((k, float(x), float(y), math.atan2(d[1], d[0])))
    return bikes


def main():
    src, plan, dst = sys.argv[1:]
    props, road, walk, block = F.world(src)
    done = json.load(open(plan))
    bikes = bicycles(props)
    old = [e for v in done.values() for e in v]
    block += [F.shape(*e[3:], 0.1) for e in old if len(e) > 3]
    deep = [(F.deep(road, *b[1:])[0], b) for b in bikes]
    wrong = [(d, b) for d, b in deep if d > 0.2 and not any(math.dist(b[1:3], e[:2]) < 0.4 for e in old)]
    block += [F.shape(*b[1:], 0.1) for d, b in deep if d <= 0.2]
    out = {}
    for d, (k, x, y, a) in sorted(wrong):
        new = F.place(x, y, a, unary_union(F.near(road, Point(x, y), 16)), walk, F.tree_of(block))
        out.setdefault(k, []).append([x, y, a] + ([round(v, 3) for v in new[1:]] if new else []))
        if new:
            block.append(F.shape(*new[1:], 0.1))
        print(k, round(x, 1), round(y, 1), "deep", round(d, 2), "->", new and [round(v, 1) for v in new[1:3]])
    json.dump(out, open(dst, "w"))
    print(f"[fiets2] {len(bikes)} bicycles by their paint, {len(wrong)} more on the road")


if __name__ == "__main__":
    main()
