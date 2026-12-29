"""A walking route through the district for the performance walk (stap 18): from the road nearest the base along the
roads (assets/street/<area>/scene.json) to the farthest reachable crossing, then on to the next far one, until about
LEN metres. Prints -LabRoute=x_y_x_y... in Unreal cm (city metres x, y -> x*100, -y*100).
  python tools/unreal/walk_route.py [length_m]"""
import heapq
import json
import math
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
SC = json.loads((ROOT / "assets" / "street" / "grachtengordel_oost" / "scene.json").read_text(encoding="utf-8"))
BASE = (-637.461, 67.906)          # the base's front door (unreal/export/basis/basis.json), city metres
LEN = float(sys.argv[1]) if len(sys.argv) > 1 else 1100.0


def dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


# graph: every road point a node; edges along each road, and between points of different roads closer than 8 m
nodes, edges = [], {}
for r in SC["roads"]:
    ids = []
    for p in r["line"]:
        nodes.append((p[0], p[1]))
        ids.append(len(nodes) - 1)
    for a, b in zip(ids, ids[1:]):
        edges.setdefault(a, []).append(b)
        edges.setdefault(b, []).append(a)
for a in range(len(nodes)):
    for b in range(a + 1, len(nodes)):
        if dist(nodes[a], nodes[b]) < 8.0:
            edges.setdefault(a, []).append(b)
            edges.setdefault(b, []).append(a)


def dijkstra(src):
    d, prev, q = {src: 0.0}, {}, [(0.0, src)]
    while q:
        du, u = heapq.heappop(q)
        if du > d[u]:
            continue
        for v in edges.get(u, []):
            nd = du + dist(nodes[u], nodes[v])
            if nd < d.get(v, 1e18):
                d[v], prev[v] = nd, u
                heapq.heappush(q, (nd, v))
    return d, prev


cur = min(range(len(nodes)), key=lambda i: dist(nodes[i], BASE))
route, total, seen = [cur], 0.0, set()
while total < LEN:
    d, prev = dijkstra(cur)
    far = max((v for v in d if v not in seen), key=lambda v: d[v])     # the farthest crossing not walked yet
    path = [far]
    while path[-1] != cur:
        path.append(prev[path[-1]])
    path.reverse()
    for v in path[1:]:
        total += dist(nodes[route[-1]], nodes[v])
        route.append(v)
        seen.add(v)
        if total >= LEN:
            break
    cur = route[-1]
pts = [nodes[route[0]]]
for v in route[1:]:
    if dist(nodes[v], pts[-1]) > 2.0:
        pts.append(nodes[v])
print(f"# {len(pts)} points, {total:.0f} m, start {pts[0]}", file=sys.stderr)
print("-LabRoute=" + "_".join(f"{p[0] * 100:.0f}_{-p[1] * 100:.0f}" for p in pts))
