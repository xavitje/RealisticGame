"""Stad stap 3: the stadsplan as real buildings. Turns assets/city/stadsplan.json into assets/street/stad/scene.json +
tiles.json in exactly the Wijk format (tools/street/prepare_street.py), so tools/district/build_tile.py builds the city
tiles with the same pipeline as the Wijk: generated fronts on every street wall, roofs, land with quay walls, sidewalks,
bridges, trees, lamps, bikes.

Run: python tools/city/city_scene.py        (needs shapely)
Then on the PC: python tools/district/build_all.py --name stad --jobs 6 [--only 0_1,...]

Every block of the plan is cut into plots (kavels) along its street edges; a plot is a building with walls and a roof in
3DBAG form (LoD2.2-like polygons), and every part of its outline on the block edge is a front. The plot width, depth,
height and roof follow the block type:
  grachtenpand     5-8 m wide, 14 m deep, mostly gabled (ridge back from the street)      -> gevel.py
  woonblok_19e     6-8 m, 12 m, flat roof with cornice                                     -> gevel.py (lijst)
  winkelpand_1900  6-8 m, 14 m, shop front below, few gables                                 -> gevel.py (shop=True)
  portiekblok_30   14-18 m, 10 m deep, flat roof, entrance in the middle (split in 2)      -> gevel.py (portiek)
  pakhuis_1880     7-8.4 m, 20 m deep, gabled warehouse with loading doors                 -> gevel.py (warehouse)
  bedrijfshal      one hall per block (max 80 x 60 m), 6 m yard to the street, flat roof   -> hal.py
The Wijk core is left out (its own tiles), and so are the key buildings (stadsplan 'buildings': museum, base and police
are real models; the others get their own models in stap 4).
"""
import json
import math
import pathlib
import random
import sys
import zlib

import shapely
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import linemerge, split, unary_union

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "city"))
from grey_city import REAL, multi, polys  # noqa: E402

OUT = ROOT / "assets" / "street" / "stad"
TILE = 100.0
WATER_Z = -1.067            # same canal level as the Wijk (grachtengordel_oost scene.json): one water level everywhere
STOREY0, STOREY = 3.7, 3.05  # ground floor and upper storeys, as fit_front counts them
# type: (plot width range, depth, gable chance, front type for build_tile)
TYPES = {
    "grachtenpand": ((5.0, 8.0), 14.0, 0.85, "gevel"),
    "woonblok_19e": ((6.0, 8.2), 12.0, 0.0, "gevel"),
    "winkelpand_1900": ((6.0, 8.2), 14.0, 0.10, "winkel"),
    "portiekblok_30": ((14.0, 18.0), 10.0, 0.0, "portiek"),
    "pakhuis_1880": ((7.0, 8.4), 20.0, 1.0, "pakhuis"),     # a row of gabled warehouses (one gevel each)
    "bedrijfshal": (None, None, 0.0, "hal"),
}
# key buildings made by the plot generators: id -> (building type, storeys)
KEY_GEN = dict(kleding=("winkelpand_1900", 4), telefoon=("winkelpand_1900", 4), restaurant=("winkelpand_1900", 3),
               gereedschap=("winkelpand_1900", 4), heler=("winkelpand_1900", 3), kapper=("winkelpand_1900", 3),
               snackbar=("winkelpand_1900", 3), cafe_gordel=("winkelpand_1900", 3), warenhuis=("winkelpand_1900", 6),
               hotel=("woonblok_19e", 6), politiepost=("portiekblok_30", 2), school=("portiekblok_30", 3),
               havenkantoor=("pakhuis_1880", 3), supermarkt=("bedrijfshal", 1), bouwmarkt=("bedrijfshal", 1))
KEY_OWN = ("kerk", "parkeergarage", "tank_stad", "tank_snelweg", "autosloop", "theehuis", "veerpont", "jachthaven")
ASPHALT = ("hoofdweg", "ring", "snelweg")                 # always asphalt; plain streets are asphalt outside the old town
NEW_TOWN = ("tuinstad", "bedrijven", "haven")


def rings0(geom):
    return [[[(round(x, 3), round(y, 3)) for x, y in p.exterior.coords]] +
            [[(round(x, 3), round(y, 3)) for x, y in h.coords] for h in p.interiors]
            for p in polys(geom)]


def eave_of(n):
    return STOREY0 + (n - 1) * STOREY


def segments(line_geom):
    """Straight pieces (a, b) of the lines in a (multi)line geometry."""
    out = []
    for ln in getattr(line_geom, "geoms", [line_geom]):
        if isinstance(ln, LineString):
            c = list(ln.coords)
            out += list(zip(c, c[1:]))
    return out


def fronts_of(plot, edge, ftype):
    """Fronts of a plot: the parts of its outline on the block edge (street side), outside on the right of a -> b,
    collinear pieces merged, at least 2.4 m wide."""
    on = plot.boundary.intersection(edge.buffer(0.02))
    if on.is_empty:
        return []
    lines = linemerge([LineString(s) for s in segments(on) if math.dist(*s) > 0.05]) if not isinstance(on, LineString) else on
    out = []
    for ln in getattr(lines, "geoms", [lines]):
        c = list(ln.simplify(0.05).coords)
        for a, b in zip(c, c[1:]):
            w = math.dist(a, b)
            if w < 2.4:
                continue
            dx, dy = (b[0] - a[0]) / w, (b[1] - a[1]) / w
            mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
            if plot.contains(Point(mx + dy * 0.3, my - dx * 0.3)):     # right side is inside: turn round
                a, b = b, a
            out.append(dict(a=[round(v, 3) for v in a], b=[round(v, 3) for v in b], width=round(w, 2), type=ftype,
                            focus=True))
    return out


def building(bid, plot, eave, ridge=None, gh=0.0):
    """Walls and roof of a plot in 3DBAG form. ridge = (point, direction) of a saddle roof whose ridge runs along that
    line, gh = ridge height above the eave; else a flat roof at the eave."""
    plot = shapely.orient_polygons(plot.simplify(0.05))
    if ridge is not None:
        (rx, ry), (ux, uy) = ridge
        half = max(1e-3, max(abs((x - rx) * -uy + (y - ry) * ux) for x, y in plot.exterior.coords))

        def z(x, y):
            return eave + gh * max(0.0, 1.0 - abs((x - rx) * -uy + (y - ry) * ux) / half)
        cut = LineString([(rx - ux * 500, ry - uy * 500), (rx + ux * 500, ry + uy * 500)])
        parts = [p for p in split(plot, cut).geoms if p.area > 0.5]
        # outline with the ridge points inserted, so every wall is a planar quad under a straight roof edge
        ring = list(plot.exterior.coords)
        pts = []
        for p, q in zip(ring, ring[1:]):
            pts.append(p)
            x = LineString([p, q]).intersection(cut)
            if isinstance(x, Point) and min(math.dist(p, x.coords[0]), math.dist(q, x.coords[0])) > 0.02:
                pts.append(x.coords[0])
        roof = [[(x, y, round(z(x, y), 3)) for x, y in list(shapely.orient_polygons(p).exterior.coords)[:-1]]
                for p in parts]
    else:
        def z(x, y):
            return eave
        pts = list(plot.exterior.coords)[:-1]
        roof = [[(x, y, round(eave, 3)) for x, y in pts]]
    pts = [p for i, p in enumerate(pts) if i == 0 or math.dist(p, pts[i - 1]) > 0.02]
    walls = []
    for p, q in zip(pts, pts[1:] + pts[:1]):
        if math.dist(p, q) < 0.05:
            continue
        walls.append([(p[0], p[1], 0.0), (q[0], q[1], 0.0), (q[0], q[1], round(z(*q), 3)), (p[0], p[1], round(z(*p), 3))])
    return dict(id=bid, ground=0.0, floors=None, roof=roof, walls=walls, fronts=[])


def plots_of_block(bi, b, shape, rng, infill=0.0):
    """Cut one block into plots along its street edges; returns [(plot polygon, edge, eave, gable?)]. infill (v2) = share
    of 7 m plots that get a modern infill building (nieuwbouw.invul_modern); those carry a 6th item 'invul'."""
    wr, depth, gch, ftype = TYPES[b["type"]]
    lo, hi = b["floors"]
    base_n = lo + zlib.crc32(json.dumps(b["poly"][:2]).encode()) % (hi - lo + 1)
    outer = Polygon(Polygon(b["poly"]).exterior).simplify(0.3)
    edge = outer.exterior
    if ftype == "hal":                                    # one hall, 6 m yard to the street, max 80 x 60 m
        hall = shape.buffer(-6.0, join_style=2)
        out = []
        for p in polys(hall):
            minx, miny, maxx, maxy = p.bounds
            nx, ny = max(1, math.ceil((maxx - minx) / 80)), max(1, math.ceil((maxy - miny) / 60))
            for i in range(nx):
                for j in range(ny):
                    cell = box(minx + (maxx - minx) * i / nx + (1.5 if i else 0), miny + (maxy - miny) * j / ny + (1.5 if j else 0),
                               minx + (maxx - minx) * (i + 1) / nx, miny + (maxy - miny) * (j + 1) / ny)
                    for q in polys(p.intersection(cell)):
                        if q.area > 150:
                            out.append((q, q.exterior, eave_of(1) + rng.uniform(2.0, 5.0), False))
        return out
    band = shape.difference(outer.buffer(-depth, join_style=2)) if shape.area > (2 * depth) ** 2 else shape
    taken = Polygon()
    out = []
    c = list(shapely.orient_polygons(outer).exterior.coords)
    for p0, p1 in zip(c, c[1:]):
        L = math.dist(p0, p1)
        if L < 3.0:
            continue
        ux, uy = (p1[0] - p0[0]) / L, (p1[1] - p0[1]) / L
        ix, iy = -uy, ux                                  # ccw ring: inside is on the left
        widths, s = [], 0.0
        kinds = []
        while L - s > 0.5:
            w = rng.uniform(*wr)
            k_ = "invul" if infill and rng.random() < infill and L - s > 7.0 + wr[0] else None
            if k_:
                w = 7.0
            if L - s - w < wr[0] * 0.7:                   # no sliver at the end: stretch the last plot
                w = L - s
            widths.append(w)
            kinds.append(k_ if w == 7.0 else None)
            s += w
        s = 0.0
        for w, kind in zip(widths, kinds):
            a = (p0[0] + ux * s, p0[1] + uy * s)
            e = (p0[0] + ux * (s + w), p0[1] + uy * (s + w))
            s += w
            quad = Polygon([a, e, (e[0] + ix * depth, e[1] + iy * depth), (a[0] + ix * depth, a[1] + iy * depth)])
            piece = quad.buffer(0.01, join_style=2).intersection(band).difference(taken)
            ps = sorted(polys(piece), key=lambda q: -q.area)
            if not ps or ps[0].area < 20:
                continue
            q = ps[0]
            taken = taken.union(q)
            # morphological opening: no spikes or slivers left over from the corners (they made self-touching plots)
            qs = sorted(polys(q.buffer(-0.3, join_style=2).buffer(0.3, join_style=2)), key=lambda g: -g.area)
            if not qs or qs[0].area < 20:
                continue
            q = shapely.orient_polygons(qs[0].simplify(0.05))
            n = base_n if ftype in ("portiek", "gevel") and rng.random() < 0.7 else rng.randint(lo, hi)
            gable = rng.random() < gch and w < 9.0 + (10 if ftype == "pakhuis" else 0)
            ridge = (((a[0] + e[0]) / 2, (a[1] + e[1]) / 2), (ix, iy)) if gable else None
            item = (q, edge, eave_of(n), ridge, min(w * 0.5 * math.tan(math.radians(52)), 8.5))
            out.append(item + ("invul",) if kind else item)
    return out


def main():
    c = json.loads((ROOT / "assets" / "city" / "stadsplan.json").read_text(encoding="utf-8"))
    rng = random.Random(3)
    city = box(-1000, -1000, 1000, 1000)
    districts = unary_union([multi(d["poly"]) for d in c["districts"]])
    wijk = unary_union([q for q in polys(city.difference(districts)) if q.intersects(box(-200, -200, 200, 200))]).buffer(-0.5)
    water = unary_union([multi(w["poly"]) for w in c["water"]])
    road_geo = [(r, LineString(r["line"]).buffer(r["width"] / 2, cap_style="flat")) for r in c["roads"] if len(r["line"]) > 1]
    roads = unary_union([g for _, g in road_geo]).difference(wijk)
    dist_of = [(d["id"], multi(d["poly"])) for d in c["districts"]]

    def district(pt):
        return next((n for n, g in dist_of if g.contains(pt)), "")
    keys = {b["id"]: Polygon(b["poly"]) for b in c["buildings"]}
    real = {}
    for rid, opt in REAL.items():
        br, fr, fl, bl_ = keys[rid].exterior.coords[:4]
        k = opt.get("grow", 1.0)
        ext = lambda f, b: (f[0] + (b[0] - f[0]) * k, f[1] + (b[1] - f[1]) * k)   # noqa: E731
        real[rid] = Polygon([fr, fl, ext(fl, bl_), ext(fr, br)])
    real_union = unary_union(list(real.values()))
    alleys = unary_union([real[r].buffer(o["margin"], join_style=2).difference(real[r]) for r, o in REAL.items() if o.get("margin")])
    cleared = [Polygon(b["poly"]) for b in c["blocks"]
               if any(Polygon(b["poly"]).intersects(real[r]) for r, o in REAL.items() if o.get("clear"))]
    # key buildings keep their plot free (stap 4 puts their own model there), with 1 m air round them
    key_union = unary_union([g for k, g in keys.items() if k not in REAL] + [real_union, alleys]).buffer(1.0, join_style=2)

    buildings, foot = [], []
    for bi, b in enumerate(c["blocks"]):
        shape = Polygon(b["poly"]).buffer(0)
        if any(shape.equals(q) for q in cleared) or shape.area < 40:
            continue
        shape = shape.difference(key_union).difference(water)
        if shape.is_empty:
            continue
        claimed = Polygon()
        for k, item in enumerate(plots_of_block(bi, b, shape, rng)):
            q, edge, eave = item[:3]
            ridge, gh = (item[3], item[4]) if len(item) > 4 else (None, 0.0)
            bld = building(f"stad_{bi}_{k}", q, eave, ridge, gh)
            ftype = TYPES[b["type"]][3]
            # every metre of street wall gets one front: what an earlier plot of the block (the corner plot) or this
            # plot already claimed is cut off (corner plots and boundary slivers gave 406 doubled fronts)
            fr = []
            for f in fronts_of(q, edge, ftype):
                ln = LineString([f["a"], f["b"]]).difference(claimed)
                for seg in getattr(ln, "geoms", [ln]):
                    if isinstance(seg, LineString) and seg.length >= 2.4:
                        a_, b_ = seg.coords[0], seg.coords[-1]
                        if math.dist(a_, f["a"]) > math.dist(b_, f["a"]):
                            a_, b_ = b_, a_          # keep the direction (outside on the right)
                        fr.append(dict(f, a=[round(v, 3) for v in a_], b=[round(v, 3) for v in b_], width=round(seg.length, 2)))
                        claimed = claimed.union(seg.buffer(0.3, cap_style="flat"))
            bld["fronts"] = fr
            bld["type"], bld["district"] = b["type"], b["district"]
            if ftype == "hal":            # a hall gets its doors on the wall that faces the nearest road (not on the
                def to_road(f):           # walls between the cells of a big hall block), the longest if two do
                    (ax, ay), (bx, by) = f["a"], f["b"]
                    L = math.dist(f["a"], f["b"])
                    p = Point((ax + bx) / 2 + (by - ay) / L * 8, (ay + by) / 2 - (bx - ax) / L * 8)
                    return round(p.distance(roads)), -f["width"]
                bld["fronts"] = sorted(bld["fronts"], key=to_road)[:1]
            buildings.append(bld)
            foot.append(q)
    # stap 4a: key buildings that the generators can make (shops, hotel, department store, school, police post,
    # supermarket, DIY store, harbour office) stand on their own plot; the rest gets its own model (KEY_OWN)
    blocks_poly = unary_union([Polygon(b["poly"]).buffer(0) for b in c["blocks"]])
    for kb in c["buildings"]:
        if kb["id"] not in KEY_GEN:
            continue
        btype, n = KEY_GEN[kb["id"]]
        q = shapely.orient_polygons(keys[kb["id"]].buffer(0))
        ftype = TYPES[btype][3]
        bld = building(f"key_{kb['id']}", q, 6.5 if ftype == "hal" else eave_of(n))   # a shop hall is 6.5 m high
        fr = []
        for f in fronts_of(q, q.exterior, ftype):
            (ax, ay), (bx, by) = f["a"], f["b"]
            L = math.dist(f["a"], f["b"])
            out = Point((ax + bx) / 2 + (by - ay) / L * 4, (ay + by) / 2 - (bx - ax) / L * 4)
            if not blocks_poly.contains(out) and not unary_union(foot).contains(out):   # only walls on the street
                fr.append(f)
        if ftype == "hal":
            fr = sorted(fr, key=lambda f: -f["width"])[:1]
        bld.update(fronts=fr, type=btype, district=kb["district"], key=kb["id"], shop=kb["kind"] in ("winkel", "speelbaar")
                   or kb["id"] == "warenhuis")
        buildings.append(bld)
        foot.append(q)
    blds = unary_union(foot)

    # ground: everything that is not water, the Wijk core or a real building's own floor; sidewalks 2.2 m round every
    # block (on land, not on a road), asphalt on main roads and new-town streets, squares stay klinkers
    land = city.difference(water).difference(wijk).difference(real_union)
    blocks_all = unary_union([Polygon(b["poly"]).buffer(0) for b in c["blocks"]]).difference(real_union)
    side = blocks_all.buffer(2.2, join_style=2).difference(blocks_all).intersection(land).difference(roads.buffer(-0.01))
    side = side.union(blocks_all.difference(blds).difference(key_union).intersection(land).buffer(0).intersection(
        blocks_all.buffer(-0.01).boundary.buffer(2.2)))          # the strip in front of set-back halls
    asphalt = unary_union([g for r, g in road_geo if r["kind"] in ASPHALT or
                           district(LineString(r["line"]).interpolate(0.5, normalized=True)) in NEW_TOWN]).intersection(land)
    # park lawns (the paths through a park are its roads); squares stay paved
    # + the courtyards of the housing blocks: gardens with a few trees (they read as bare paving from the air)
    yards = unary_union([Polygon(b["poly"]).buffer(0) for b in c["blocks"] if b["type"] not in ("bedrijfshal", "pakhuis_1880")])
    yards = yards.difference(blds.buffer(0.5)).difference(key_union).difference(roads).difference(water)
    yards = unary_union([q for q in polys(yards.buffer(-1.0)) if q.area > 120])
    grass = unary_union([multi(pk["poly"]) for pk in c["parks"]]).difference(roads).difference(water).difference(blds)
    grass = grass.union(yards)
    # bridges: where a road crosses water (+3 m onto the quays), as separate bridge roads
    roads_out = []
    for r, g in road_geo:
        ln = LineString(r["line"])
        wet = ln.intersection(water)
        for seg in getattr(wet, "geoms", [wet]):
            if isinstance(seg, LineString) and seg.length > 2.0:
                a, b = seg.coords[0], seg.coords[-1]
                L = seg.length
                ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
                line = [(a[0] - ux * 3, a[1] - uy * 3), (b[0] + ux * 3, b[1] + uy * 3)]
                if wijk.contains(Point(line[0])) and wijk.contains(Point(line[1])):
                    continue
                roads_out.append(dict(kind=r["kind"], name=r.get("name", ""), bridge=True, width=r["width"],
                                      line=[[round(v, 2) for v in p] for p in line]))
    # trees every 9.5 m on the 2.5 m sidewalk of main roads, quays and the newer districts' streets (the narrow old-town
    # streets have none, as in Amsterdam); a lamp every 28 m along every road, at the kerb
    near_bridge = unary_union([LineString(r["line"]).buffer(r["width"] / 2 + 4) for r in roads_out])
    free = land.difference(blds.buffer(1.0)).difference(roads.buffer(-0.01)).difference(near_bridge)
    trees, lamps = [], []
    for r, g in road_geo:
        mid = district(LineString(r["line"]).interpolate(0.5, normalized=True))
        leafy = r["kind"] in ("hoofdweg", "kade", "ring") or mid in ("tuinstad", "gordel", "haven", "bedrijven")
        for sgn in (1, -1):
            try:
                tl = LineString(r["line"]).offset_curve(sgn * (r["width"] / 2 + 1.3))
                ll = LineString(r["line"]).offset_curve(sgn * (r["width"] / 2 + 0.45))
            except Exception:
                continue
            for i in range(int(tl.length / 9.5) if leafy else 0):
                p = tl.interpolate(i * 9.5 + 4.0)
                if free.contains(p) and not wijk.contains(p):
                    trees.append((round(p.x, 2), round(p.y, 2)))
            for i in range(int(ll.length / 28)):
                p = ll.interpolate(i * 28 + (14.0 if sgn > 0 else 0.0))     # staggered on the two sides
                if land.contains(p) and not blds.contains(p) and not wijk.contains(p):
                    lamps.append((round(p.x, 2), round(p.y, 2)))
    for q in polys(yards.buffer(-2.5)):                   # a garden tree per ~180 m2 of courtyard
        minx, miny, maxx, maxy = q.bounds
        for _ in range(int(q.area / 180)):
            p = Point(rng.uniform(minx, maxx), rng.uniform(miny, maxy))
            if q.contains(p):
                trees.append((round(p.x, 2), round(p.y, 2)))
    for pk in c["parks"]:                                 # park trees in loose groups
        g = multi(pk["poly"]).difference(roads).difference(water)
        minx, miny, maxx, maxy = g.bounds
        for _ in range(int(g.area / 260)):
            p = Point(rng.uniform(minx, maxx), rng.uniform(miny, maxy))
            if g.contains(p) and all(math.dist((p.x, p.y), t) > 7 for t in trees[-40:]):
                trees.append((round(p.x, 2), round(p.y, 2)))

    scene = dict(name="stad", origin_rd=None, z0_nap=0.667, water_z=WATER_Z, buildings=buildings, land=rings0(land),
                 sidewalks=rings0(side), asphalt=rings0(asphalt), water=rings0(water.intersection(city)),
                 focus_water=rings0(water.intersection(city)), roads=roads_out, trees=[], lamps=[], bollards=[],
                 added=dict(trees=trees, lamps=lamps, posts=[]))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "scene.json").write_text(json.dumps(scene), encoding="utf-8")

    def key(x, y):
        return f"{math.floor(x / TILE)}_{math.floor(y / TILE)}"
    tiles = {}

    def tile(k):
        return tiles.setdefault(k, dict(buildings=[], trees=[], lamps=[], bollards=[], added_trees=[], added_lamps=[],
                                        bridges=[]))
    for i, bld in enumerate(buildings):
        xy = [p[:2] for r in bld["roof"] for p in r]
        tile(key(sum(p[0] for p in xy) / len(xy), sum(p[1] for p in xy) / len(xy)))["buildings"].append(i)
    for name, lst in (("added_trees", trees), ("added_lamps", lamps)):
        for x, y in lst:
            tile(key(x, y))[name].append((x, y))
    for i, r in enumerate(roads_out):
        mx, my = (r["line"][0][0] + r["line"][-1][0]) / 2, (r["line"][0][1] + r["line"][-1][1]) / 2
        tile(key(mx, my))["bridges"].append(i)
    for ix in range(-10, 10):
        for iy in range(-10, 10):
            tb = box(ix * TILE, iy * TILE, (ix + 1) * TILE, (iy + 1) * TILE)
            if not tb.intersection(land).area and not tb.intersection(water).area:
                continue
            t = tile(f"{ix}_{iy}")
            t["land"], t["sidewalks"], t["asphalt"], t["grass"], t["water"] = (
                rings0(g.intersection(tb)) for g in (land, side, asphalt, grass, water))
            t["bounds"] = (ix * TILE, iy * TILE, (ix + 1) * TILE, (iy + 1) * TILE)
    tiles = {k: t for k, t in tiles.items() if "bounds" in t and (t["buildings"] or t["land"] or t["water"])}
    (OUT / "tiles.json").write_text(json.dumps(tiles), encoding="utf-8")

    # keuring: every building in one tile, no building on water / in the Wijk / on a road, fronts face the street
    nb = sum(len(t["buildings"]) for t in tiles.values())
    assert nb == len(buildings), (nb, len(buildings))
    bad_w = [b["id"] for b, q in zip(buildings, foot) if q.intersection(water).area > 1.0 or q.intersection(wijk).area > 1.0]
    bad_r = [b["id"] for b, q in zip(buildings, foot) if q.intersection(roads).area > 0.15 * q.area]
    assert not bad_w, f"buildings on water or in the Wijk: {bad_w[:5]}"
    assert len(bad_r) < 0.02 * len(buildings), f"{len(bad_r)} buildings on a road: {bad_r[:5]}"
    nf = sum(len(b["fronts"]) for b in buildings)
    out_ok = 0
    for b, q in zip(buildings, foot):
        for f in b["fronts"]:
            (ax, ay), (bx, by) = f["a"], f["b"]
            L = math.dist(f["a"], f["b"])
            out_ok += not q.contains(Point((ax + bx) / 2 + (by - ay) / L * 0.5, (ay + by) / 2 - (bx - ax) / L * 0.5))
    assert out_ok == nf, f"{nf - out_ok} fronts face inward"
    from shapely.strtree import STRtree
    lines = [LineString([f["a"], f["b"]]) for b in buildings for f in b["fronts"]]
    tree = STRtree(lines)
    dup = sum(1 for i, ln in enumerate(lines) for j in tree.query(ln.buffer(0.2))
              if j > i and lines[j].buffer(0.2).intersection(ln).length > 1.0)
    assert dup == 0, f"{dup} fronts lie on top of another front"
    by_type = {}
    for b in buildings:
        by_type[b["type"]] = by_type.get(b["type"], 0) + 1
    print(f"[stad] {len(buildings)} buildings ({by_type}), {nf} fronts, {len(roads_out)} bridges, {len(trees)} trees, "
          f"{len(lamps)} lamps, {len(tiles)} tiles; {len(bad_r)} plots partly on a road")


if __name__ == "__main__":
    main()
