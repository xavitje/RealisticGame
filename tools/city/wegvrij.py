"""Rafi 27-12: "lantaarnpalen op de weg", "bomen in de weg". A lamp stood every 28 m along each road by itself, also where another
road crosses; trees were shaken up to 1.2 m from their row, onto the asphalt. free() puts a point beside every road of the plan.
Plain Python, so that the scripts inside Unreal and Blender can use it too.

  python tools/city/wegvrij.py      moves the lamps in assets/street/stad2/{scene,tiles}.json and writes lamp_moves.json
Then: wereld_wegvrij.py (Unreal: the posts in the tile meshes and the trees), wereld_straatlicht.py (their lights)
"""
import collections
import json
import math
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "assets" / "street" / "stad2"
LAMP, TREE = 0.45, 0.9          # m beside the road's edge
CELL = 50.0
_grid = _corner = _wet = None


def segments():
    plan = json.loads((ROOT / "assets" / "city" / "stadsplan_v2.json").read_text(encoding="utf-8"))
    out = []
    for r in plan["roads"]:
        ln = r["line"]
        for i, (a, b) in enumerate(zip(ln, ln[1:])):
            if math.dist(a, b) > 0.01:
                out.append((a, b, r["width"] / 2, i == 0, i == len(ln) - 2))
    # no road in the plan: the car park's driveway (tools/buildings/parkeergarage.py LANES, 1.0-8.2 m along its front)
    p = next(b["poly"] for b in plan["buildings"] if b["id"] == "parkeergarage")
    (ax, ay), (bx, by), (dx, dy) = p[1], p[2], p[0]
    L, D = math.dist(p[1], p[2]), math.dist(p[1], p[0])
    mx, my = ax + (bx - ax) / L * 4.6, ay + (by - ay) / L * 4.6
    out.append(((mx, my), (mx - (dx - ax) / D * 8.0, my - (dy - ay) / D * 8.0), 4.0, True, True))
    return out


def _near(x, y):
    global _grid
    if _grid is None:
        _grid = collections.defaultdict(list)
        for s in segments():
            (ax, ay), (bx, by), h = s[:3]
            for i in range(math.floor((min(ax, bx) - h - 3) / CELL), math.floor((max(ax, bx) + h + 3) / CELL) + 1):
                for j in range(math.floor((min(ay, by) - h - 3) / CELL), math.floor((max(ay, by) + h + 3) / CELL) + 1):
                    _grid[i, j].append(s)
    return _grid.get((math.floor(x / CELL), math.floor(y / CELL)), ())


def _corners(x, y):
    """Paving outside the straight roads: round corners and zebra landings (grond3.py writes hoeken.json), rings near the point."""
    global _corner
    if _corner is None:
        _corner = collections.defaultdict(list)
        f = OUT / "hoeken.json"
        for r in json.loads(f.read_text(encoding="utf-8")) if f.exists() else []:
            xs, ys = [q[0] for q in r], [q[1] for q in r]
            for i in range(math.floor((min(xs) - 2) / CELL), math.floor((max(xs) + 2) / CELL) + 1):
                for j in range(math.floor((min(ys) - 2) / CELL), math.floor((max(ys) + 2) / CELL) + 1):
                    _corner[i, j].append(r)
    return _corner.get((math.floor(x / CELL), math.floor(y / CELL)), ())


def _ring_depth(x, y, ring, margin):
    """As depth(), for one closed ring."""
    d, px, py = min((math.hypot(x - qx, y - qy), qx, qy) for (ax, ay), (bx, by) in zip(ring, ring[1:])
                    for L2 in [(bx - ax) ** 2 + (by - ay) ** 2 or 1.0]
                    for t in [max(0.0, min(1.0, ((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / L2))]
                    for qx, qy in [(ax + (bx - ax) * t, ay + (by - ay) * t)])
    s = -1 if inside((x, y), ring) else 1
    return margin - s * d, s * (x - px) / (d or 1), s * (y - py) / (d or 1)


def depth(x, y, margin):
    """How far (m) the point lies inside the worst road (plus margin), and the way out; 0 = beside every road."""
    worst = (0.0, 0.0, 0.0)
    for (ax, ay), (bx, by), h, first, last in _near(x, y):
        L = math.dist((ax, ay), (bx, by))
        ux, uy = (bx - ax) / L, (by - ay) / L
        t = (x - ax) * ux + (y - ay) * uy
        over = -t if t < 0 and first else t - L if t > L and last else 0
        if over:                                        # a road ends flat: only the margin beyond it
            side = abs((x - ax) * uy - (y - ay) * ux)
            if min(margin - over, h + margin - side) > worst[0] + 1e-6:
                worst = (margin - over, *((-ux, -uy) if t < 0 else (ux, uy)))
            continue
        t = max(0.0, min(L, t))
        ox, oy = x - ax - ux * t, y - ay - uy * t
        d = math.hypot(ox, oy)
        if h + margin - d > worst[0] + 1e-6:
            worst = (h + margin - d, *((ox / d, oy / d) if d > 1e-6 else (-uy, ux)))
    for ring in _corners(x, y):
        worst = max(worst, _ring_depth(x, y, ring, margin))
    return worst


def dry(x, y, room=0.4):
    """On land and in no house, with room (m) around it: the quay edge and a facade keep that distance."""
    global _wet
    if _wet is None:
        _wet = collections.defaultdict(list)
        scene = json.loads((OUT / "scene.json").read_text(encoding="utf-8"))
        for r in [w[0] if isinstance(w[0][0], list) else w for w in scene["water"]] + [b["roof"][0] for b in scene["buildings"]]:
            r = [q[:2] for q in r]
            xs, ys = [q[0] for q in r], [q[1] for q in r]
            for i in range(math.floor((min(xs) - 1) / CELL), math.floor((max(xs) + 1) / CELL) + 1):
                for j in range(math.floor((min(ys) - 1) / CELL), math.floor((max(ys) + 1) / CELL) + 1):
                    _wet[i, j].append(r)
    return not any(inside((x + a, y + b), r) for r in _wet.get((math.floor(x / CELL), math.floor(y / CELL)), ())
                   for a, b in ((0, 0), (room, 0), (-room, 0), (0, room), (0, -room)))


def free(x, y, margin, ok=lambda *q: True, reach=12):
    """The nearest place beside all roads (at most reach m off) that is ok, or None. A point that is free already stays exactly where it is."""
    if depth(x, y, margin)[0] < 0.01 and ok(x, y):
        return x, y
    for r in [0.25 * i for i in range(1, reach * 4 + 1)]:
        n = max(8, int(r * 12))
        for k in range(n):
            q = x + r * math.cos(2 * math.pi * k / n), y + r * math.sin(2 * math.pi * k / n)
            if depth(*q, margin)[0] < 0.01 and ok(*q):
                return round(q[0], 2), round(q[1], 2)
    return None


def inside(p, ring):
    x, y = p
    return sum((a[1] > y) != (b[1] > y) and x < a[0] + (y - a[1]) * (b[0] - a[0]) / (b[1] - a[1])
               for a, b in zip(ring, ring[1:] + ring[:1])) % 2 == 1


def main():
    scene = json.loads((OUT / "scene.json").read_text(encoding="utf-8"))
    tiles = json.loads((OUT / "tiles.json").read_text(encoding="utf-8"))
    houses = collections.defaultdict(list)
    for b in scene["buildings"]:
        r = [q[:2] for q in b["roof"][0]]
        xs, ys = [q[0] for q in r], [q[1] for q in r]
        for i in range(math.floor(min(xs) / CELL), math.floor(max(xs) / CELL) + 1):
            for j in range(math.floor(min(ys) / CELL), math.floor(max(ys) / CELL) + 1):
                houses[i, j].append(r)
    old = [tuple(p) for t in tiles.values() for p in t["added_lamps"]]
    stay = [p for p in old if free(*p, LAMP - 0.05) == p]       # they stood at 0.45 m, rounded
    kept, moves = set(stay), {}
    grid = collections.defaultdict(list)
    for p in stay:
        grid[math.floor(p[0] / CELL), math.floor(p[1] / CELL)].append(p)
    for k, t in tiles.items():
        new = []
        for p in map(tuple, t["added_lamps"]):
            if p in kept:
                new.append(p)
                continue
            q = free(*p, LAMP)
            c = (math.floor(q[0] / CELL), math.floor(q[1] / CELL)) if q else None
            # no second post beside one that is there already, none in a house or the water
            if q and (any(math.dist(q, o) < 9.0 for i in (-1, 0, 1) for j in (-1, 0, 1) for o in grid[c[0] + i, c[1] + j])
                      or any(inside(q, r) for r in houses[c]) or not any(inside(q, r[0]) for r in t["land"])):
                q = None
            moves.setdefault(k, []).append([p, q])
            if q:
                new.append(q)
                grid[c].append(q)
        t["added_lamps"] = new
    scene["added"]["lamps"] = [p for t in tiles.values() for p in t["added_lamps"]]
    assert all(depth(*p, LAMP - 0.05)[0] < 0.01 for p in scene["added"]["lamps"]), "a lamp still on a road"
    n = [q for m in moves.values() for _, q in m]
    if n:           # a second run finds nothing: keep the list of the first
        (OUT / "lamp_moves.json").write_text(json.dumps(moves), encoding="utf-8")
        (OUT / "scene.json").write_text(json.dumps(scene), encoding="utf-8")
        (OUT / "tiles.json").write_text(json.dumps(tiles), encoding="utf-8")
    print(f"[wegvrij] {len(old)} lamps: {len(n)} on a road in {len(moves)} tiles, {sum(q is not None for q in n)} moved, {n.count(None)} removed")


if __name__ == "__main__":
    main()
