"""31-12: bicycles that stand in a tree (the trees were moved off the roads later): each beside its trunk, a small step along its own pavement, otherwise the nearest free kerb.
  python tools/city/fiets_boom.py <props.json> <bomen.json of bomen_plek.py> <plan.json for wereld_fiets_stoep.py>"""
import json
import math
import sys

import numpy as np
from shapely import unary_union
from shapely.geometry import Point

import fiets_plan as F
import wegvrij
from fiets_plan2 import bicycles

R = dict(linde_1=.27, kastanje_2=2.6, rode_eik_3=1.5, rode_eik_2=1.25, rode_eik_1=.85, zwarte_populier_1=2.0, straat_iep_1=.24, straat_iep_3=.21)      # what no bicycle may touch (m, scale 1): the trunk, with the wide park trees the roots (boomwortels.py)


def main():
    src, trees, dst = sys.argv[1:]
    props, road, walk, block = F.world(src)
    block = [b for b in block if b.area < 2]          # without the trees of the plan (0.9 m round): they stand elsewhere now
    trunks = [Point(x - (.15 * s if m.endswith("linde_1") else 0), y).buffer(next((v for k, v in R.items() if m.endswith(k)), .28) * s) for m, x, y, s in json.load(open(trees))]
    lamps = [Point(q).buffer(0.3) for v in json.loads((wegvrij.OUT / "lamp_moves.json").read_text()).values() for _, q in v if q]
    bikes = bicycles(props)
    T, B = F.tree_of(trunks), F.tree_of(block + lamps)
    others = [F.shape(*b[1:]) for b in bikes]
    O = F.tree_of(others)
    out, n, none, added = {}, 0, 0, []
    for i, (k, x, y, a) in enumerate(bikes):
        me = F.shape(x, y, a)
        core = me.buffer(-0.2)                         # frame and wheels, not the handlebars
        if not any(t.intersects(core) for t in F.near(T, core)):
            continue
        n += 1
        pave, street = unary_union(F.near(walk, Point(x, y), 6)).buffer(0.01), unary_union(F.near(road, Point(x, y), 6))

        lawn = not pave.contains(Point(x, y))          # on grass or a square: it stays there at its own height, off the street, the water and the houses

        def free(g):
            ground = not pave.intersects(g) and all(wegvrij.dry(*c, 0.1) for c in g.exterior.coords) if lawn else pave.contains(g)
            return (ground and not any(t.buffer(0.05).intersects(g) for t in F.near(T, g, 0.1)) and (street.is_empty or g.distance(street) >= 0.1)      # the distance to nothing is nan
                   
                    and not any(o.intersects(g) for o in F.near(B, g) if not o.centroid.within(me.buffer(0.1))) and not any(o is not others[i] and o.intersects(g) for o in F.near(O, g))
                    and not any(o.intersects(g) for o in added))
        spots = sorted((math.hypot(u, v), x + u * math.cos(a) - v * math.sin(a), y + u * math.sin(a) + v * math.cos(a)) for u in np.arange(-5, 5.01, .1) for v in (np.arange(-5, 5.01, .1) if lawn else np.arange(-1.2, 1.21, .1)))
        new = next(((d, p, q, a) + ((1,) if lawn else ()) for d, p, q in spots if free(F.shape(p, q, a))), None)
        if not new and not street.is_empty:
            things = [t.buffer(0.05) for t in F.near(T, Point(x, y), 16)] + F.near(B, Point(x, y), 16) + F.near(O, Point(x, y), 16) + added
            new = F.place(x, y, a, unary_union(F.near(road, Point(x, y), 16)), walk, F.tree_of(things))
        if new:
            added.append(F.shape(*new[1:4]))
            out.setdefault(k, []).append([x, y, a, *(round(float(v), 3) for v in new[1:])])
        else:
            none += 1
            print("no spot:", k, round(x, 1), round(y, 1), "on the pavement" if pave.contains(Point(x, y)) else "elsewhere", "road" if not street.is_empty else "no road")
    json.dump(out, open(dst, "w"))
    step = [math.dist(e[:2], e[3:5]) for v in out.values() for e in v]
    print(f"[fietsboom] {len(bikes)} bicycles, {n} in a trunk, {len(step)} moved (median {np.median(step):.1f} m, most {max(step):.1f} m), {none} without a spot, {len(out)} tiles")


main()
