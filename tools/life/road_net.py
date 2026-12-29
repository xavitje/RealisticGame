"""Rafi 26-12: the map drew a bridge that is not in the game. One place that knows which roads really run on: every road of the
city plan and the Wijk, cut where it crosses water without a built bridge. make_world_map.py draws these, and
  python tools/life/road_net.py
writes the graph for the route on the small map: unreal/RealismLab/Source/RealismLab/LabRoads.inl (scene metres).
"""
import collections
import json
import math
import pathlib
import sys

from shapely import STRtree, union_all
from shapely.geometry import LineString, MultiPolygon, Point, Polygon, box
from shapely.ops import unary_union

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "city"))
from grond3 import QUAY_FILL  # noqa: E402
OUT = ROOT / "unreal" / "RealismLab" / "Source" / "RealismLab" / "LabRoads.inl"
CAR = {"residential", "service", "straat", "woonerf", "hoofdweg", "kade", "ring", "parallel", "snelweg"}
FAST = {"hoofdweg", "ring", "parallel", "snelweg"}
OWN_BRIDGES = [dict(line=[(405.0, -60.0), (458.0, -60.0)], width=12.0)]      # tools/buildings/amstelbrug.py


def load(*p):
    return json.loads(ROOT.joinpath("assets", *p).read_text(encoding="utf-8"))


OWN_BRIDGES += load("street", "stad2", "bruggen.json")                        # tools/buildings/bruggen.py


def outer(poly):
    ring = poly[0] if isinstance(poly[0][0], (list, tuple)) else poly
    return Polygon(ring).buffer(0)


def lines(g):
    return [q for q in getattr(g, "geoms", [g]) if q.geom_type == "LineString" and q.length > 0.5]


def built_roads():
    """[(road, [LineString, ...])]: what is left of every road, in scene metres."""
    plan, wijk, stad2 = load("city", "stadsplan_v2.json"), load("street", "grachtengordel_oost", "scene.json"), load("street", "stad2", "scene.json")
    land = unary_union([outer(p) for p in wijk["land"]] + [outer(p) for p in plan["piers"]] + [Polygon(q) for q in QUAY_FILL])
    wet = unary_union([outer(w["poly"] if isinstance(w, dict) else w) for w in plan["water"] + wijk["water"] + plan["sea"]]).difference(land)
    decks = [r for r in wijk["roads"] + stad2["roads"] if r.get("bridge") and len(r["line"]) > 1] + OWN_BRIDGES
    wet = wet.difference(unary_union([LineString(r["line"]).buffer(r["width"] / 2 + 1.5, cap_style="square") for r in decks]))
    # a sliver of water along a quay is no gap in the road
    wet = MultiPolygon([p for p in getattr(wet.buffer(-1.0).buffer(1.0), "geoms", [wet]) if p.area > 20])
    # the Wijk's streets run on in its data past its own ground, where the city plan built houses and the Museumplein over them
    over = unary_union([outer(b["poly"]) for b in plan["blocks"] + plan["buildings"] + plan["squares"]])
    # its data also has streets that run under a house; in the game that house is solid (28-12: the route led into a front)
    homes = unary_union([Polygon([q[:2] for q in ring]).buffer(0) for b in wijk["buildings"] for ring in b["roof"] if len(ring) > 2]).buffer(-0.5)
    # Steeg 45 ends at the terrace MP_terras_w0 on the Museumplein (tools/district/museumplein.py); 29-12 the test car drove into it
    wet = unary_union([wet, homes, box(-785.5, 39.5, -778.0, 60.0)])
    return [(r, lines(LineString(r["line"]).difference(wet.union(over) if own else wet)))
            for own, rs in ((False, plan["roads"]), (True, wijk["roads"])) for r in rs if len(r["line"]) > 1], wet


def graph():
    roads, wet = built_roads()
    segs = [(g.simplify(0.4), r["kind"] in FAST) for r, gs in roads if r["kind"] in CAR for g in gs]
    half = [0.0 if r["kind"] == "snelweg" else r["width"] / 2 + 3.0 for r, gs in roads if r["kind"] in CAR for g in gs]
    # a side street stops at the other road's edge: carry it on to that road's middle
    tree, links = STRtree([s for s, _ in segs]), []
    for i, (s, _) in enumerate(segs):
        for end in (s.coords[0], s.coords[-1]):
            p, best = Point(end), None
            for j in tree.query(p.buffer(16.0)):
                d = segs[j][0].distance(p)
                if j != i and d < 16.0 and (best is None or d < best[0]):
                    best = (d, j)
            if best and best[0] > 0.01:
                o = segs[best[1]][0]
                link = LineString([end, o.interpolate(o.project(p))])
                if not link.intersects(wet):
                    links.append(link)
            for j in tree.query(p.buffer(12.0)):      # it also opens onto every other road whose asphalt it touches
                o, d = segs[j][0], segs[j][0].distance(p)
                if j != i and 0.01 < d < half[j] and not (best and j == best[1]):
                    link = LineString([end, o.interpolate(o.project(p))])
                    if not link.intersects(wet):
                        links.append(link)
    fast = unary_union([s for s, f in segs if f]).buffer(0.5)
    ids, edges = {}, set()
    # 2 % further than the middle: exactly on the line would miss it by a rounding error
    over = [LineString([a, (a[0] + 1.02 * (b[0] - a[0]), a[1] + 1.02 * (b[1] - a[1]))]) for a, b in (k.coords for k in links)]
    # on a 0.1 m grid: 27-12 a street ending 2 mm short of the N201 was not joined to it, the route drove past it
    noded = union_all([s for s, _ in segs] + over, grid_size=0.1)
    for g in noded.geoms:
        pts = [ids.setdefault((round(x), round(y)), len(ids)) for x, y in g.coords]
        edges |= {(min(a, b), max(a, b)) for a, b in zip(pts, pts[1:]) if a != b}
    nodes = list(ids)
    # only what hangs together: a loose bit of street would give a route to nowhere
    near = collections.defaultdict(list)
    for a, b in edges:
        near[a].append(b)
        near[b].append(a)
    seen, parts = set(), []
    for n in range(len(nodes)):
        if n not in seen:
            todo, part = [n], []
            seen.add(n)
            while todo:
                k = todo.pop()
                part.append(k)
                for m in near[k]:
                    if m not in seen:
                        seen.add(m)
                        todo.append(m)
            parts.append(part)
    parts.sort(key=len, reverse=True)
    keep = {n: i for i, n in enumerate(parts[0])}
    out = [(keep[a], keep[b], int(fast.contains(Point((nodes[a][0] + nodes[b][0]) / 2, (nodes[a][1] + nodes[b][1]) / 2)))) for a, b in sorted(edges) if a in keep]
    return [nodes[n] for n in parts[0]], out, [[nodes[n] for n in p] for p in parts[1:]]


def main():
    nodes, edges, loose = graph()
    print(len(nodes), "nodes", len(edges), "edges; loose parts:", [(len(p), p[0]) for p in loose][:30])
    assert len(nodes) > 1000 and sum(map(len, loose)) < 0.1 * len(nodes)
    rows = lambda items, n: "\n".join("\t" + " ".join(items[i:i + n]) for i in range(0, len(items), n))
    OUT.write_text("// written by tools/life/road_net.py: the streets a car can really take (scene metres x east, y north; edge: node, node, main road)\n"
                   "static const int16 RoadNodes[][2] = {\n" + rows([f"{{{x},{y}}}," for x, y in nodes], 16) + "\n};\n"
                   "static const int16 RoadEdges[][3] = {\n" + rows([f"{{{a},{b},{f}}}," for a, b, f in edges], 14) + "\n};\n", encoding="utf-8")


if __name__ == "__main__":
    main()
