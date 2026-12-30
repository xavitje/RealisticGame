"""Rafi 27-12 ("alle wegovergangen moeten kloppen, gras mooi in lijn"): the ground of the stad2 city as real Dutch streets.

  python tools/city/grond3.py [--box x0,y0,x1,y1]     -> assets/street/stad2/grond3.json   (needs shapely)
  tools/district/grond3_mesh.py builds the meshes from it (own mesh per tile, apart from the houses).

What the old ground (city_scene2 + build_tile: flat polygons of pavement, grass and asphalt) lacked, and this makes:
  - the leftover sliver between pavement and road was grass on nearly every street: it is pavement now, up to the kerb
  - kerbs (13/15 x 25 concrete kerbstone), a gutter course, a low edging where grass meets a road
  - round corners at junctions (closing of the carriageway: 3-4 m in the city, 8 m on main roads)
  - a side street that meets a road of a higher class crosses the main road's pavement over a raised exit
    (uitritconstructie, CROW: 0.5 m sloping blocks on both sides, 8 cm high, slope 1:6): that settles who gives way
    and hides the change from brick to asphalt; where there is no pavement, brick and asphalt meet on a flush concrete band
  - bricks and tiles laid along the street instead of along the world axes
"""
import argparse
import json
import math
import pathlib
import sys

import shapely
from shapely import STRtree
from shapely.geometry import LineString, Point, Polygon, box
from shapely.prepared import prep
from shapely.ops import linemerge, unary_union

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "city"))
import markering  # noqa: E402
ST = ROOT / "assets" / "street" / "stad2"
RANK = dict(snelweg=4, ring=3, parallel=3, hoofdweg=3, kade=2, straat=2, woonerf=1)
NEW_TOWN = ("tuinstad", "bedrijven", "haven")
RADIUS = {3: 8.0, 2: 4.0, 1: 3.0}
EXIT_W, BLOCK = 3.0, 0.5          # the raised exit: 0.5 m blocks, 2 m pavement, 0.5 m blocks
SLIVER = 1.7                      # m: grass narrower than this along a pavement is pavement
KERB, GUTTER_A, GUTTER_B, EDGE, BAND = 0.13, 0.20, 0.31, 0.10, 0.20    # m: kerb, concrete / brick gutter, edging, flush band
# where a city canal meets the old town's the quay had a corner missing, right in the road along it (28-12)
QUAY_FILL = [[(-496.0, -100.0), (-496.0, -109.5), (-492.5, -109.7), (-476.5, -101.2), (-479.0, -98.0)],
             [(-490.0, 346.0), (-496.0, 345.0), (-496.0, 328.0), (-492.5, 326.2), (-480.0, 325.8), (-477.0, 330.0)],
             [(-467.967, -128.182), (-477.428, -123.384), (-476.5, -126.5), (-469.5, -130.0)]]          # a hollow in the shore under the bridge's end
# lawn again where a planned street ran into a house of the old town and went (28-12): Kalverstraat 5, Grensstraat, Kalverstraat 3
ROAD_GONE = [box(262, 511, 382, 526.5), box(424, 424, 436.5, 486), box(400, 424, 425, 441)]
FACADE = 1.2                      # m of pavement a round corner leaves in front of a house


def polys(items):
    return [Polygon(p[0], p[1:]).buffer(0) for p in items or [] if p and len(p[0]) > 3]


def parts(g, kind="Polygon"):
    return [q for q in getattr(g, "geoms", [g]) if q.geom_type == kind and not q.is_empty]


def grow(g, d, **kw):
    """buffer() with the outline and every hole on its own: GEOS 3.13.1 sometimes fills the hole of a whole road loop."""
    solid = lambda ring, by: shapely.make_valid(Polygon(ring).buffer(by, **kw), method="structure", keep_collapsed=False)  # noqa: E731
    return unary_union([solid(q.exterior, d).difference(unary_union([solid(h, -d) for h in q.interiors])) for q in parts(g)])


def clean(g, eps=0.02):
    """Without hairs and pinholes from many booleans."""
    return unary_union([q for q in parts(grow(grow(g, -eps, join_style=2), eps, join_style=2)) if q.area > 0.05])


def runs(line, turn=8.0):
    """The road axis as (nearly) straight runs: [(LineString, angle)]."""
    pts, out = list(line.coords), []
    cur = [pts[0], pts[1]]
    for p in pts[2:]:
        a0 = math.atan2(cur[-1][1] - cur[0][1], cur[-1][0] - cur[0][0])
        a1 = math.atan2(p[1] - cur[-1][1], p[0] - cur[-1][0])
        if abs((a1 - a0 + math.pi) % (2 * math.pi) - math.pi) > math.radians(turn):
            out.append(cur)
            cur = [cur[-1], p]
        else:
            cur.append(p)
    out.append(cur)
    return [(LineString(c), math.atan2(c[-1][1] - c[0][1], c[-1][0] - c[0][0])) for c in out]


def laid(area, axes):
    """Split a paved area over the street axes it lies along: [(polygon, angle)]. The first (highest) road wins a junction."""
    out, tree = [], STRtree([a[0] for a in axes])
    for q in parts(area):
        near = sorted(tree.query(q.buffer(12.0)), key=lambda i: axes[i][3])
        rest = q
        for i in near:
            ln, w, ang, _ = axes[i]
            zone = ln.buffer(w / 2 + 7.0, cap_style="square")
            hit = rest.intersection(zone)
            if hit.area < 0.5:
                continue
            out += [(h, ang) for h in parts(hit)]
            rest = rest.difference(zone)
            if rest.is_empty:
                break
        if near and not rest.is_empty:
            best = min(near, key=lambda i: axes[i][0].distance(rest))
            out += [(h, axes[best][2]) for h in parts(rest)]
        elif not rest.is_empty:
            out += [(h, 0.0) for h in parts(rest)]
    return out


def edge_lines(area, other, near=0.03, shortest=0.25):
    """The boundary of area where it touches other, as polylines with area on their LEFT."""
    if area.is_empty or other.is_empty:
        return []
    ln = area.boundary.intersection(other.buffer(near))
    ln = linemerge(ln) if ln.geom_type == "MultiLineString" else ln
    out = []
    for s in parts(ln, "LineString"):
        s = s.simplify(0.01)
        if s.length < shortest:
            continue
        c = list(s.coords)                                    # the buffer leaves a hook of `near` round a corner at the ends
        while len(c) > 2 and math.dist(c[0], c[1]) < near * 2:
            c = c[1:]
        while len(c) > 2 and math.dist(c[-1], c[-2]) < near * 2:
            c = c[:-1]
        s = LineString(c)
        a, b = s.interpolate(s.length / 2 - 0.05), s.interpolate(s.length / 2 + 0.05)
        d = a.distance(b) or 1
        left = Point((a.x + b.x) / 2 - (b.y - a.y) / d * 0.05, (a.y + b.y) / 2 + (b.x - a.x) / d * 0.05)
        out.append(list(s.coords) if area.contains(left) else list(s.coords)[::-1])
    return out


def bridges(plan, land, water, old_town):
    """Main roads over open water between two quays: where the road's middle and both its sides (12 m or so apart) leave the land.
    And the one street between the old town's canals and the city's: Museumdwarsstraat 3 over the Prinsengracht.
    The Amstelweg has its own bridge (tools/buildings/kade.py). -> bruggen.json, for tools/buildings/bruggen.py."""
    out = []
    for r in plan["roads"]:
        gracht = r["name"] == "aansluiting" and r["line"][0] == [-473.51, -132.04]
        if not gracht and (r["kind"] not in ("hoofdweg", "ring", "parallel") or r["name"] == "Amstelweg"):
            continue
        ln, ground = LineString(r["line"]), land.union(old_town) if gracht else land
        for q in parts(ln.intersection(water).difference(ground.buffer(0.05)), "LineString"):
            if not (15 < q.length < 40 if gracht else 40 < q.length < 80):
                continue
            (ax, ay), (bx, by) = q.coords[0], q.coords[-1]
            ux, uy = (bx - ax) / q.length, (by - ay) / q.length
            ends = []                                  # quay to quay, 5 m left and right of the axis: the quays lie askew
            for o in (-5.0, 5.0):
                side = LineString([(ax - ux * 9 - uy * o, ay - uy * 9 + ux * o), (bx + ux * 9 - uy * o, by + uy * 9 + ux * o)]).difference(ground)
                m = max(parts(side, "LineString"), key=lambda s: s.length)
                ends.append([[round(v, 3) for v in m.coords[i]] for i in (0, -1)])
            out.append(dict(name=r["name"], kind=r["kind"], width=r["width"], line=[[ax, ay], [bx, by]], right=ends[0], left=ends[1], **(dict(quay=QUAY_FILL) if gracht else {})))
    return out


def build(plan, tiles, scene, wijk_scene, frame=None):
    cut = frame or box(-2500, -2500, 2500, 2500)

    def layer(name):
        return unary_union([q for t in tiles.values() if "bounds" in t and box(*t["bounds"]).intersects(cut) for q in polys(t.get(name))])
    land, side, grass0, water = (layer(n) for n in ("land", "sidewalks", "grass", "water"))
    grass0 = grass0.union(unary_union(ROAD_GONE).intersection(cut).intersection(land))
    land = land.union(unary_union([Polygon(q) for q in QUAY_FILL]).difference(unary_union(polys(wijk_scene["land"]))).intersection(cut))
    # not the Wijk's own land: at Werfweg 3 that runs 5 m further than the ground in the game, the bridge ended in the water (28-12)
    brug = bridges(plan, land, unary_union([water] + [q for w in plan["water"] for q in polys([w["poly"]])] + polys(wijk_scene["water"])), unary_union(polys(wijk_scene["land"])))
    # the bridge's pavements (2.2 m each side) land on the quay's pavement, not on its lawn
    side = side.union(unary_union([LineString(b["line"]).buffer(b["width"] / 2 + 2.2, cap_style="square") for b in brug if b["kind"] in ("hoofdweg", "straat")]).intersection(land))
    foot = [Polygon([p[:2] for p in r]).buffer(0) for b in scene["buildings"] for r in b["roof"] if len(r) > 2]
    for r in scene["rows"]:
        (ax, ay), (bx, by) = r["a"], r["b"]
        L = math.dist(r["a"], r["b"])
        ix, iy = -(by - ay) / L * r["depth"], (bx - ax) / L * r["depth"]
        foot.append(Polygon([(ax, ay), (bx, by), (bx + ix, by + iy), (ax + ix, ay + iy)]).buffer(0))
    houses = unary_union([q for q in foot if q.intersects(cut)])
    dist = [(d["id"], Polygon(d["poly"][0]) if isinstance(d["poly"][0][0], (list, tuple)) else Polygon(d["poly"])) for d in plan["districts"]]

    roads = []
    for r in plan["roads"]:
        if len(r["line"]) < 2 or not LineString(r["line"]).buffer(20).intersects(cut):
            continue
        ln = LineString(r["line"])
        mid = ln.interpolate(0.5, normalized=True)
        d = min(dist, key=lambda x: x[1].distance(mid))[0]
        rank = RANK[r["kind"]]
        roads.append(dict(ln=ln, w=r["width"], rank=rank, kind=r["kind"], district=d, asphalt=rank >= 3 or (r["kind"] != "woonerf" and d in NEW_TOWN),
                          g=ln.buffer(r["width"] / 2, cap_style="flat", join_style="round")))
    # the old town's own streets run on for a stretch into the city tiles: the same brick street there
    planned, ok = unary_union([r["ln"].buffer(r["w"] / 2 - 1, cap_style="flat") for r in roads]), prep(houses.buffer(-0.3))
    wijk = [(LineString(r["line"]), r["width"]) for r in wijk_scene["roads"] if r["kind"] in ("residential", "service", "busway") and len(r["line"]) > 1]
    for ln, w in wijk:
        for q in parts(ln.intersection(land.buffer(1)).difference(planned), "LineString") if ln.intersects(cut) else ():
            if q.length > 4 and not ok.intersects(q.buffer(w / 2, cap_style="flat")):
                roads.append(dict(ln=q, w=w, rank=2, kind="wijk", district="", asphalt=False, g=q.buffer(w / 2, cap_style="flat", join_style="round")))
    # the way into the car park (tools/buildings/parkeergarage.py LANES, 0.3-9.9 m along its front): a raised exit, there stood a 12 cm kerb (29-12)
    q = next(b["poly"] for b in plan["buildings"] if b["id"] == "parkeergarage")
    front = LineString([q[1], q[2]])
    (mx, my), (dx, dy) = front.interpolate(5.1).coords[0], ((q[1][i] - q[0][i]) / math.dist(q[0], q[1]) * 4.0 for i in (0, 1))
    ln = LineString([(mx, my), (mx + dx, my + dy)])
    if ln.intersects(cut):
        roads.append(dict(ln=ln, w=9.6, rank=1, kind="wijk", district="", asphalt=False, g=ln.buffer(4.8, cap_style="flat")))
    by = {k: unary_union([r["g"] for r in roads if r["rank"] == k]).intersection(land) for k in (4, 3, 2, 1)}

    # raised exits: the lower road where it leaves the edge of a higher one, if a pavement runs on at both sides of it
    exits, flush, taken = [], [], Polygon()
    for lo, hi in ((2, 3), (1, 3), (1, 2)):
        H = unary_union([by[k] for k in by if k >= hi])
        ring = H.buffer(EXIT_W, join_style=2).difference(H)
        for q in parts(by[lo].intersection(ring).difference(taken.buffer(0.2))):
            if q.area < 8:
                continue
            H_edge = q.buffer(0.02).intersection(H.boundary)
            if H_edge.length < 3:
                continue
            walk = [w for w in parts(side.intersection(q.buffer(1.8))) if w.area > 0.8]
            sides = {(w.representative_point().distance(Point(H_edge.interpolate(0) if H_edge.geom_type == "LineString" else H_edge.geoms[0].interpolate(0))) < H_edge.length / 2) for w in walk}
            if len(walk) >= 2 and len(sides) == 2:
                exits.append(dict(zone=q, H=H))
                taken = taken.union(q)
            else:
                flush.append(q)
    zones = unary_union([e["zone"] for e in exits]) if exits else Polygon()

    # the carriageway with round corners (not where an exit runs through: there the kerb goes straight on)
    C0 = unary_union(list(by.values()))
    fillets, z03 = [], zones.buffer(0.3)
    keep_off = houses.buffer(FACADE)                     # round: a sharp corner bit a notch out of the kerb
    close_by = prep(keep_off)
    for k, R in [(k, RADIUS[k]) for k in (3, 2, 1)] + [(1, 1.5)]:      # the last: the ends of a verge under 6 m wide
        base = unary_union([by[j] for j in by if j >= k])
        full = grow(grow(base, R, quad_segs=12), -R, quad_segs=12)
        for f in parts(full.difference(grow(base, 0.01))):
            # a very acute corner has a long fillet: also good if it lies against one corner of the road, not in a closed gap (30-12)
            ok = f.area < R * R * 0.6
            if not ok and f.area < R * R * 4 and f.length < R * 14 and not close_by.intersects(f.buffer(-0.1)):
                near = shapely.clip_by_rect(base, *f.buffer(1).bounds)
                ok = [len(LineString(e).simplify(0.3).coords) for e in edge_lines(f, near)] == [3]
            if 0.15 < f.area and ok and not (exits and f.intersects(z03)):
                fillets.append(f.buffer(0.02).intersection(full))    # not past the arc: that left a step in the kerb at both ends
    C = C0.union(unary_union(fillets).difference(keep_off)) if fillets else C0
    C = clean(C.intersection(land).difference(water.buffer(0.02)).difference(zones))

    # pavement: what it was, plus the slivers of grass and brick between it and the road
    left = land.difference(side).difference(C).difference(zones).difference(houses)
    green = grass0.difference(side).difference(C).difference(zones)
    thin = left.difference(grow(grow(left, -SLIVER / 2, join_style=2), SLIVER / 2 + 0.02, join_style=2))
    near_c, near_s = prep(grow(C, 0.06)), prep(grow(side, 0.06))
    slivers = [q for q in parts(thin) if near_c.intersects(q) and near_s.intersects(q)]
    P = clean(unary_union([side] + slivers).difference(C).difference(zones).difference(water).intersection(land))
    G = clean(green.difference(P), 0.05)
    # no crumbs of grass (Rafi 27-12): tips on street corners, strips under 1 m along a quay and lawns under 12 m2 are paved
    whole = unary_union([q for q in parts(G) if q.area >= 12]) if not G.is_empty else G
    wide_g = grow(grow(whole, -0.5), 0.52, join_style=2)
    crumbs = [q for q in parts(G.difference(wide_g)) if q.area > 1.0 or q.length > 4]
    near_p = prep(grow(unary_union([P, C]), 0.06))
    P = clean(unary_union([P] + [q.buffer(0.01) for q in crumbs if near_p.intersects(q)]).difference(C).difference(zones).difference(water).intersection(land))
    G = clean(G.difference(unary_union(crumbs)).difference(P), 0.05)
    asph = clean(unary_union([r["g"] for r in roads if r["asphalt"]]).intersection(C).union(by[3]).union(by[4]).intersection(C))
    # a brick stub of a few metres between two asphalt roads (ring - parallel road) is asphalt as well; so are its round corners
    for biggest, touching in ((220, 2), (25, 1)):
        more = []
        for q in parts(C.difference(asph)):
            if q.area < biggest:
                near = q.buffer(0.1)
                if len(parts(near.intersection(shapely.clip_by_rect(asph, *near.bounds)))) >= touching:
                    more.append(q.buffer(0.02))
        asph = asph.union(unary_union(more).intersection(C)) if more else asph
    asph = clean(asph)
    brick = clean(C.difference(asph))
    rest = clean(land.difference(C).difference(P).difference(G).difference(zones).difference(houses.buffer(-0.3)))

    axes = sorted(((ln, r["w"], a, -r["rank"] - r["w"] / 100) for r in roads for ln, a in runs(r["ln"])), key=lambda a: a[3])
    ex = []
    for e in exits:
        z = e["zone"]
        near = box(*z.buffer(9).bounds)                       # only the streets round this exit: the whole network is slow
        H, Cn = near.intersection(e["H"]), near.intersection(C)
        inner = z.difference(H.buffer(EXIT_W - BLOCK, join_style=2))
        outer = z.intersection(H.buffer(BLOCK, join_style=2))
        ex.append(dict(mid=z.difference(inner).difference(outer),
                       outer=edge_lines(z, H), inner=edge_lines(z, Cn.difference(H.buffer(0.5)))))
    # the surfaces make room for the kerb, gutter, edging and band that are swept along their edges
    wide = prep(asph.buffer(0.05))
    on_asphalt = lambda k: int(wide.contains(LineString(k).interpolate(0.5, normalized=True)))  # noqa: E731
    kerb = [(k, on_asphalt(k)) for k in edge_lines(C, P)]
    edging = [(k, on_asphalt(k)) for k in edge_lines(C, G)]
    band = [(k, 1) for k in edge_lines(brick, asph)]

    def pieces(c):                      # cut half-way every straight over 3 m
        out = [[c[0]]]
        for p, q in zip(c, c[1:]):
            if math.dist(p, q) > 3:
                m = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
                out[-1].append(m)
                out.append([m])
            out[-1].append(q)
        return out

    def strip(lines, w):                # flat-ended, so nothing is cut beyond the last stone (w > 0 = left of the line)
        lines = [h for k in lines for h in pieces(k)]          # single_sided of a line that (nearly) closes is the whole block: a third of all kerbs lay under the pavement (30-12)
        return unary_union([LineString(k).buffer(w, single_sided=True, join_style=2) for k in lines] or [Point(0, 0)])
    return dict(brug=brug, wijk=[ln for ln, _ in wijk], C=C, P=P, G=G, zones=zones, exits=ex, axes=axes, roads=roads, houses=houses, flush=flush, land=land, rest=rest,
                kerb=kerb, edging=edging, band=band, asphalt_all=asph,
                asphalt=asph.difference(strip([k for k, h in kerb if h], GUTTER_A - 0.01)),
                brick=brick.difference(strip([k for k, h in kerb if not h], GUTTER_B - 0.01)).difference(strip([k for k, _ in band], BAND - 0.01)),
                walk=P.difference(strip([k for k, _ in kerb], 0.01 - KERB)), lawn=G.difference(strip([k for k, _ in edging], 0.01 - EDGE)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--box")
    ap.add_argument("--out", default=str(ST / "grond3.json"))
    a = ap.parse_args()
    load = lambda *p: json.loads(ROOT.joinpath("assets", *p).read_text(encoding="utf-8"))  # noqa: E731
    tiles = load("street", "stad2", "tiles.json")
    frame = box(*map(float, a.box.split(","))) if a.box else None
    g = build(load("city", "stadsplan_v2.json"), tiles, load("street", "stad2", "scene.json"), load("street", "grachtengordel_oost", "scene.json"), frame)
    if not frame:
        (ST / "bruggen.json").write_text(json.dumps(g["brug"], indent=1), encoding="utf-8")
    markering.add(g, [p for t in tiles.values() for p in t.get("added_lamps", [])])
    g["asphalt"] = g["asphalt"].difference(g["red"])
    extra = g["C"].union(g["zones"]).difference(unary_union([r["g"] for r in g["roads"] if r["kind"] != "wijk"]).buffer(0.02))     # for wegvrij.py: lamps and trees keep off these too
    corners = [q for q in parts(extra) if q.area > 0.05] + [q.buffer(0.3, join_style=2) for q in g["dips"]]
    rr = lambda pts: [[round(x, 3), round(y, 3)] for x, y in pts]  # noqa: E731
    ring = lambda q: [rr(q.exterior.coords)] + [rr(i.coords) for i in q.interiors]  # noqa: E731
    cells, hard = {}, prep(g["asphalt_all"])
    tile_at = {(round(t["bounds"][0] / 100), round(t["bounds"][1] / 100)): k for k, t in tiles.items() if "bounds" in t}
    spot = lambda x, y: tile_at.get((math.floor(x / 100), math.floor(y / 100)))  # noqa: E731
    strips, paint, posts = [], {}, {}                                          # whole, in the tile of their middle
    for q in g["lines"]:
        if q.length > 25:               # a long or closed strip in pieces of 10 m: no hole, and its middle lies on the line
            x0, y0, x1, y1 = (int(v // 10) for v in q.bounds)
            pieces = [p for i in range(x0, x1 + 1) for j in range(y0, y1 + 1) for p in parts(shapely.clip_by_rect(q, i * 10, j * 10, i * 10 + 10, j * 10 + 10))]
        else:
            pieces = [q]
        strips += pieces
    for q in strips:
        assert not q.interiors, ("line with a hole", q.centroid)
        m = q.centroid
        paint.setdefault(spot(m.x, m.y), []).append((rr(q.exterior.coords), int(hard.contains(m))))
    for x, y, a_, kind in g["signs"]:
        posts.setdefault(spot(x, y), []).append((round(x, 3), round(y, 3), round(a_, 4), kind))
    long = {n: [(LineString(ln), f) for ln, f in g[n]] for n in ("kerb", "edging", "band")}
    long |= {n: [(LineString(ln), 0) for e in g["exits"] for ln in e[n]] for n in ("outer", "inner")}
    find = {n: STRtree([ln for ln, _ in v]) for n, v in long.items()}
    blocks = {}

    def near_tile(n, tb):               # first the 500 m block: cutting every tile out of the whole city is slow
        b = (n, tb.bounds[0] // 500, tb.bounds[1] // 500)
        if b not in blocks:
            blocks[b] = g[n].intersection(box(b[1] * 500 - 1, b[2] * 500 - 1, b[1] * 500 + 501, b[2] * 500 + 501))
        return blocks[b].intersection(tb)
    for k, t in tiles.items():
        if "bounds" not in t or (frame and not box(*t["bounds"]).intersects(frame)):
            continue
        tb = box(*t["bounds"])
        c = cells[k] = dict(district=t.get("district", ""))
        for name in ("asphalt", "brick", "walk", "red"):
            c[name] = [(ring(h), round(ang, 4)) for h, ang in laid(near_tile(name, tb), g["axes"])]
        c["mid"] = [(ring(h), round(ang, 4)) for e in g["exits"] for h, ang in laid(e["mid"].intersection(tb), g["axes"])]
        c["grass"], c["rest"] = ([ring(h) for h in parts(near_tile(n, tb))] for n in ("lawn", "rest"))
        c["lines"], c["signs"] = paint.get(k, []), posts.get(k, [])
        c["dips"] = [rr(q.exterior.coords) for q in g["dips"] if q.distance(tb) < 3]
        for name, v in long.items():
            cut = [(rr(s.coords), v[i][1]) for i in sorted(find[name].query(tb)) for s in parts(v[i][0].intersection(tb), "LineString") if s.length > 0.1]
            c[name] = [ln for ln, _ in cut] if name in ("outer", "inner") else cut
        c["zones"] = [ring(q) for q in parts(g["zones"].intersection(tb.buffer(3)))]
    json.dump(cells, open(a.out, "w"))
    pathlib.Path(a.out).with_name("hoeken.json").write_text(json.dumps([rr(q.exterior.coords) for q in corners]))
    # keuring
    over = g["P"].intersection(g["C"]).area
    seen = unary_union([g[n] for n in ("asphalt", "red", "brick", "walk", "lawn", "rest", "houses", "zones")])
    holes = [q for q in parts(g["land"].difference(seen).buffer(-0.25, join_style=2)) if q.area > 0.3]
    print("[grond3] holes:", [(round(q.centroid.x), round(q.centroid.y), round(q.area, 1)) for q in holes][:20], len(holes))
    assert over < 1.0, f"pavement on the road: {over:.1f} m2"
    assert g["C"].intersection(g["houses"]).area < 5.0 + 0.02 * g["C"].area / 1000, f"road through houses {g['C'].intersection(g['houses']).area:.0f} m2"
    under = [round(t.x, 1) for k, _ in g["kerb"] for t in [LineString(k).offset_curve(-0.06).intersection(g["walk"])] if t.length > 1 for t in [t.centroid]]
    assert not under, f"kerb under the pavement: {under[:9]}"
    print(f"[grond3] {len(cells)} tiles, {len(g['exits'])} raised exits, {len(g['flush'])} flush, kerb {sum(LineString(k).length for k, _ in g['kerb']) / 1000:.1f} km, "
          f"edging {sum(LineString(k).length for k, _ in g['edging']) / 1000:.1f} km, band {len(g['band'])}")
    return g


if __name__ == "__main__":
    main()
