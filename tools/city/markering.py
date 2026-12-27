"""Road markings, zebras and signs on the ground of grond3.py, Dutch rules for a 50 km/h main road and 30 km/h side streets.

add(g) puts into g: lines (white paint polygons), red (cycle lanes), dips (pavement lowered at a zebra), signs [(x, y, face angle, kind)].
Sizes: Uitvoeringsvoorschriften BABW (Stcrt 1997/239): zebra >= 4 m, bars and gaps 0.4-0.6; lines >= 0.10; sign 2.20 m high,
0.60-3.60 m from the road; B6 and zebra not in a 30 zone; B1 right before a side road. Shark teeth 0.50/0.50 x 0.50 and
3-3 lane lines: legend of the N324 drawing (exb-2019-6445). The 1.7 m cycle lane is my own estimate.
"""
import math

from shapely import STRtree
from shapely.geometry import LineString, MultiPolygon, Point, Polygon
from shapely.ops import unary_union
from shapely.prepared import prep

LANE, LINE = 1.7, 0.10
ZEBRA, ZEBRA_EVERY = 4.0, 140.0


def parts(g, kind="Polygon"):
    return [q for q in getattr(g, "geoms", [g]) if q.geom_type == kind and not q.is_empty]


def at(ln, s):
    """Point and unit direction of a line at s."""
    a, b = ln.interpolate(max(0, s - 0.5)), ln.interpolate(min(ln.length, s + 0.5))
    d = a.distance(b) or 1
    return ln.interpolate(s), ((b.x - a.x) / d, (b.y - a.y) / d)


def quad(p, u, v, a0, a1, b0, b1):
    """Rectangle at p: a0..a1 along u, b0..b1 along v."""
    return Polygon([(p[0] + u[0] * a + v[0] * b, p[1] + u[1] * a + v[1] * b) for a, b in ((a0, b0), (a1, b0), (a1, b1), (a0, b1))])


def crossings(ln, H):
    """Where the axis runs into the higher road H: [(point, unit vector away from H)]."""
    out = []
    for q in parts(ln.intersection(H.boundary), "Point"):
        s = ln.project(q)
        _, t = at(ln, s)
        for sg in (1, -1):
            far, near = ln.interpolate(s + sg * 6) if 0 <= s + sg * 6 <= ln.length else None, Point(q.x + sg * t[0], q.y + sg * t[1])
            if far is not None and not H.contains(near) and H.buffer(0.1).contains(Point(q.x - sg * t[0], q.y - sg * t[1])):
                out.append((q, (sg * t[0], sg * t[1])))
    return out


def add(g, lamps=()):
    C, P, asph, houses = g["C"], g["P"], g["asphalt_all"], g["houses"]
    roads = [r for r in g["roads"] if r["rank"] < 4]
    main = [r for r in roads if r["rank"] == 3]
    lines, red, dips, signs = [], [], [], []
    road_in = prep(C.buffer(-0.1))
    solid = unary_union([houses, C, g["zones"]])
    stand, posts = [], STRtree([Point(p) for p in lamps] or [Point(1e9, 1e9)])          # a sign stands 1 m from any other post

    def sign(x, y, face, kind):
        p = Point(x, y)
        if solid.distance(p) < 0.35 or min((p.distance(q) for q in stand), default=9) < 1.0 or \
                len(posts.query(p, predicate="dwithin", distance=1.0)) or not g["land"].contains(p):
            return False
        stand.append(p)
        signs.append((x, y, math.atan2(face[1], face[0]), kind))
        return True

    # who gives way: every lower road, and of two main roads the one that ends on the other, else the narrower / shorter one
    def key(r):
        return (r["rank"], r["w"], r["ln"].length)
    spots = []                                                    # (point on H's edge, away vector, road, H's road or None)
    for r in roads:
        higher = [h for h in main if h is not r and h["g"].intersects(r["ln"]) and (r["rank"] < 3 or key(h) > key(r))]
        if not higher:
            continue
        ends = [Point(r["ln"].coords[0]), Point(r["ln"].coords[-1])]
        for h in higher:
            hends = [Point(h["ln"].coords[0]), Point(h["ln"].coords[-1])]
            for q, t in crossings(r["ln"], h["g"]):
                if any(e.distance(q) < 9 and f.distance(e) < 2.5 for e in ends for f in hends):
                    continue                                      # the same road going on, no junction
                spots.append((q, t, r, h))
    zones = g["zones"]
    for q, t, r, h in spots:
        a = h["g"].boundary
        s = a.project(q) if a.geom_type == "LineString" else 0
        u = at(a, s)[1] if a.geom_type == "LineString" else (-t[1], t[0])
        n = (-u[1], u[0])
        if n[0] * t[0] + n[1] * t[1] < 0:
            n = (-n[0], -n[1])                                   # n: from the main road into the side street
        right = (n[1], -n[0])                                    # of somebody driving into the side street
        w = r["w"] / 2
        exit_ = zones.distance(q) < 0.5 if not zones.is_empty else False
        if not exit_:                                            # shark teeth for whoever comes out: their right = our left
            k = int((w - 0.6) // 1.0)
            for i in range(k):
                b = -(0.45 + i * 1.0)
                tri = Polygon([(q.x + n[0] * c + right[0] * d, q.y + n[1] * c + right[1] * d) for c, d in ((0.45, b), (0.45, b - 0.5), (0.95, b - 0.25))])
                if road_in.contains(tri):
                    lines.append(tri)
        if r["rank"] == 3 or (r["district"] in ("bedrijven", "haven")):
            for off in (1.0, 1.4, 1.9):
                if sign(q.x + n[0] * 0.8 - right[0] * (w + off), q.y + n[1] * 0.8 - right[1] * (w + off), n, "B6"):
                    break
        else:                                                    # 30 zone: begin sign for who drives in, end sign on its back
            for off in (1.0, 1.4, 1.9):
                if sign(q.x + n[0] * 3.6 + right[0] * (w + off), q.y + n[1] * 3.6 + right[1] * (w + off), (-n[0], -n[1]), "zone30"):
                    break
            else:
                if r["rank"] < 3 and not exit_:
                    sign(q.x + n[0] * 0.8 - right[0] * (w + 1.0), q.y + n[1] * 0.8 - right[1] * (w + 1.0), n, "B6")

    main_g = unary_union([m["g"] for m in main]) if main else Polygon()
    for r in main:
        ln = r["ln"]
        others = unary_union([m["g"] for m in main if m is not r and m["g"].intersects(r["g"])] or [Polygon()])
        near = sorted((ln.project(q), r2) for q, t, r2, h in spots if h is r)
        stops = [ln.project(q) for q, t, r2, h in spots if r2 is r]
        body = asph.intersection(ln.buffer(r["w"] / 2 + 0.05, cap_style="flat"))
        # zebra: just beside a side street, pavement on both sides, not near another main road
        zeb, last = [], -ZEBRA_EVERY
        for s0, r2 in near:
            for s in (s0 + r2["w"] / 2 + 6.0, s0 - r2["w"] / 2 - 6.0):
                if s - last < ZEBRA_EVERY or not 12 < s < ln.length - 12 or r["kind"] != "hoofdweg":
                    continue
                p, t = at(ln, s)
                n = (-t[1], t[0])
                box_ = quad((p.x, p.y), t, n, -ZEBRA / 2 - 1.5, ZEBRA / 2 + 1.5, -r["w"] / 2 - 1.2, r["w"] / 2 + 1.2)
                if others.distance(p) < 14 or any(abs(s - x) < r3["w"] / 2 + 4.0 for x, r3 in near) or \
                        box_.difference(asph).difference(P).area > 0.4 or houses.intersects(box_):
                    continue
                bars = int(r["w"] - 0.7 - 0.5) + 1
                for i in range(bars):
                    y = i - bars / 2 + 0.25
                    lines.append(quad((p.x, p.y), t, n, -ZEBRA / 2, ZEBRA / 2, y, y + 0.5))
                dips += [quad((p.x, p.y), t, n, -ZEBRA / 2, ZEBRA / 2, r["w"] / 2 - 0.05, r["w"] / 2 + 0.35),
                         quad((p.x, p.y), t, n, -ZEBRA / 2, ZEBRA / 2, -r["w"] / 2 - 0.35, -r["w"] / 2 + 0.05)]
                for sg in (1, -1):                               # L2 on the right, just before the zebra, both ways
                    sign(p.x - sg * t[0] * (ZEBRA / 2 + 0.6) + sg * n[0] * -(r["w"] / 2 + 0.95),
                         p.y - sg * t[1] * (ZEBRA / 2 + 0.6) + sg * n[1] * -(r["w"] / 2 + 0.95), (-sg * t[0], -sg * t[1]), "L2")
                zeb.append(s)
                last = s
                break
        # priority road sign before a side road, both ways, at most every 120 m
        for sg in (1, -1):
            seen = None
            for s0, r2 in sorted(near, key=lambda q: sg * q[0]):
                s = s0 - sg * (r2["w"] / 2 + 9.0)
                if (seen is not None and abs(s - seen) < 120) or not 5 < s < ln.length - 5 or any(abs(s - z) < 6 for z in zeb):
                    continue
                p, t = at(ln, s)
                if sign(p.x + sg * t[1] * (r["w"] / 2 + 0.95), p.y - sg * t[0] * (r["w"] / 2 + 0.95), (-sg * t[0], -sg * t[1]), "B1"):
                    seen = s
        # free of paint: other main roads and the junction in front of them, the zebras
        no = [others.buffer(1.0)] + [LineString([at(ln, z - 2.6)[0], at(ln, z + 2.6)[0]]).buffer(r["w"], cap_style="flat") for z in zeb]
        free = body.difference(unary_union(no))
        wide = r["kind"] == "hoofdweg" and r["w"] >= 12

        def dashes(off, on, gap, width):
            s = gap / 2
            side = ln.parallel_offset(abs(off), "left" if off > 0 else "right") if off else ln
            for one in parts(side, "LineString"):
                s = gap / 2
                while s + on <= one.length:
                    m = [one.interpolate(s + on * f) for f in (0, 0.5, 1)]
                    d = LineString(m).buffer(width / 2, cap_style="flat", join_style=2)
                    if free.contains(d):
                        lines.append(d)
                    s += on + gap
        dashes(0, 3.0, 3.0, LINE)
        if wide:
            inner = ln.buffer(r["w"] / 2 - LANE - 0.2, cap_style="flat")
            red += [q for q in parts(body.difference(others.buffer(0.3)).difference(inner)) if q.area > 6]
            for sg in (1, -1):
                dashes(sg * (r["w"] / 2 - LANE - 0.2 - LINE / 2), 1.0, 1.0, LINE)
    # edge line along the verge (no kerb there), 30 cm in; not where a cycle lane is
    lanes = unary_union(red) if red else Polygon()
    for k, on in g["edging"]:
        ln = LineString(k)
        if on and ln.length > 10 and not main_g.is_empty and main_g.buffer(0.2).contains(ln.interpolate(0.5, normalized=True)) \
                and lanes.distance(ln.interpolate(0.5, normalized=True)) > 0.5:
            strip = ln.buffer(0.30 + LINE, single_sided=True, join_style=2).difference(ln.buffer(0.30, join_style=2))
            lines += [q for q in parts(strip.intersection(asph)) if q.area > 0.3]
    zebra_area = MultiPolygon([q for q in lines if q.area > 1.5 and q.length < 9.5]) if lines else Polygon()
    red = unary_union(red).difference(zebra_area.buffer(0.3)) if red else Polygon()
    # a street that ends on a path or a lawn: a row of posts just past its end
    lines_of = [r["ln"] for r in g["roads"]]
    for i, r in enumerate(g["roads"]):
        for a, b in ((r["ln"].coords[0], r["ln"].coords[1]), (r["ln"].coords[-1], r["ln"].coords[-2])):
            e = Point(a)
            if r["ln"].is_ring or any(j != i and ln.distance(e) < g["roads"][j]["w"] / 2 + 3 for j, ln in enumerate(lines_of)) or any(ln.distance(e) < 3 for ln in g["wijk"]):
                continue
            d = math.dist(a, b)
            ux, uy = (a[0] - b[0]) / d, (a[1] - b[1]) / d
            n = max(3, round(r["w"] / 1.6))
            row = [(a[0] + ux * 0.4 - uy * o, a[1] + uy * 0.4 + ux * o) for o in ((k - (n - 1) / 2) * r["w"] / n for k in range(n))]
            if all(g["land"].contains(Point(q)) and houses.distance(Point(q)) > 0.5 and C.distance(Point(q)) > 0.25 for q in row):
                signs += [(x, y, math.atan2(uy, ux), "paal") for x, y in row]
    g.update(lines=lines, red=red, dips=dips, signs=signs)
    # keuring: no sign on the road or in a house, no paint next to the asphalt
    tree = STRtree([Point(s[:2]) for s in signs]) if signs else None
    assert tree is None or not len(tree.query(C.buffer(0.25), predicate="intersects")), "a sign on the road"
    return g
