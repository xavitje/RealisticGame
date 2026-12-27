"""Stad v2 step 6: the approved stadsplan v2 (assets/city/stadsplan_v2.json) as tiles for tools/district/build_tile.py,
in the same Wijk format as city_scene.py (v1), written to assets/street/stad2/ so the v1 tiles stay as they are until
each district is swapped in the Wereld.

Run: python tools/city/city_scene2.py        (needs shapely)
Then: python tools/district/build_all.py --name stad2 --jobs 6 --only <keys>   (keys per district: districts.json)

New against v1:
  - the old types are cut into plots as in v1 (city_scene.plots_of_block); a block's mix adds modern infill plots
    (7 m, nieuwbouw.invul_modern) and corner shops (hoekwinkel: a corner plot gets a shop front on both streets)
  - the post-war and modern types (rijtjes_70, tweekap, vinex_rij, galerijflat_60, appartement_modern) are whole rows
    from tools/facade/nieuwbouw.py, set back behind their front garden along the block edges, filled greedily without
    overlapping each other or leaving the block ('rows' in the scene, built by build_tile.py)
  - ground: everything inside the ring (+ the districts outside it) is land; parks (incl. the green strip along the
    ring) and courtyards are grass; ring, parallel road, Snelweg, main roads and new-town streets are asphalt;
    woonerven stay klinkers (a Dutch woonerf is brick paved)
  - street dressing (aankleding.py) is placed by build_tile.py per front and per row; the tram overhead line
    (bovenleiding) and bus shelters along the tram lines come from here, cut per tile
  - districts.json: for every district the tile keys whose box it covers most (the swap order in the Wereld)
"""
import json
import math
import pathlib
import random
import sys

import shapely
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "city"))
import city_scene as cs  # noqa: E402
from grey_city import REAL, multi, polys  # noqa: E402

PLAN = ROOT / "assets" / "city" / "stadsplan_v2.json"
OUT = ROOT / "assets" / "street" / "stad2"
TILE = cs.TILE
# row types (nieuwbouw.py): unit width, units per row (min, max), extra length (stair tower), depth, front garden
ROWS = dict(rijtjes_70=(5.4, (3, 8), 0.0, 9.5, 4.0), tweekap=(19.6, (1, 1), 0.0, 10.0, 5.0),
            vinex_rij=(5.1, (3, 8), 0.0, 10.0, 2.5), galerijflat_60=(7.2, (4, 10), 3.6, 10.5, 4.0),
            appartement_modern=(3.6, (6, 14), 0.0, 14.0, 0.0))
KEY_GEN = dict(cs.KEY_GEN, supermarkt_nb=("bedrijfshal", 1))
KEY_OWN = ("kerk", "parkeergarage", "tank_stad", "tank_snelweg", "autosloop", "theehuis", "jachthaven", "vuurtoren")
ASPHALT = ("hoofdweg", "ring", "snelweg", "parallel")
BANK_W, BANK_DROP = 4.0, 1.6        # park lake bank: 4 m wide, from the lawn down to 0.5 m under the water
BANK_MUD = 2.2                      # mud from 2.2 m in: 0.2 m above the water (-1.07), wet edge and under water
NEW_TOWN = ("tuinstad", "bedrijven", "haven")       # Vinex streets stay brick (klinkers), as they are built
LEAFY = ("tuinstad", "gordel", "haven", "bedrijven", "nieuwbouw")
# Wereld swap order (Rafi 03-12: wijk voor wijk)
ORDER = [("binnenstad", ("oude_stad", "stadshart", "grachten_west", "gordel")), ("tuinstad", ("tuinstad", "park")),
         ("nieuwbouw", ("nieuwbouw",)), ("haven", ("haven",)), ("bedrijven", ("bedrijven",))]


def rows_of_block(b, shape, taken, roads, rng):
    """Whole rows of one post-war/modern block: along every edge of the block (ccw, inside on the left) the facade line
    lies the garden depth inside the edge; rows as long as fit, 1.5 m paths between them."""
    W, (nlo, nhi), extra, D, G = ROWS[b["type"]]
    outer = shapely.orient_polygons(Polygon(Polygon(b["poly"]).exterior).simplify(0.3))
    c = list(outer.exterior.coords)
    out = []
    for p0, p1 in zip(c, c[1:]):
        L = math.dist(p0, p1)
        if L < W * nlo + extra + 2.0:
            continue
        ux, uy = (p1[0] - p0[0]) / L, (p1[1] - p0[1]) / L
        ix, iy = -uy, ux
        s = 1.0
        while s < L - 1.0:
            for n in range(min(nhi, int((L - 1.0 - s - extra) / W)), nlo - 1, -1):
                Lr = n * W + extra
                a = (p0[0] + ux * s + ix * G, p0[1] + uy * s + iy * G)
                e = (a[0] + ux * Lr, a[1] + uy * Lr)
                foot = Polygon([(a[0] - ix * G, a[1] - iy * G), (e[0] - ix * G, e[1] - iy * G),
                                (e[0] + ix * D, e[1] + iy * D), (a[0] + ix * D, a[1] + iy * D)])
                if foot.difference(shape).area < 0.03 * foot.area and not foot.intersects(taken) \
                        and foot.intersection(roads).area < 0.02 * foot.area:
                    out.append(dict(type=b["type"], district=b["district"], n=n, a=[round(v, 3) for v in a],
                                    b=[round(v, 3) for v in e], length=round(Lr, 2), depth=D, garden=G,
                                    seed=rng.randrange(1 << 30)))
                    taken = taken.union(foot.buffer(0.5, join_style=2))
                    s += Lr + 1.5
                    break
            else:
                s += 2.0
    return out, taken


def corner(fronts):
    """A plot with fronts on two streets that meet at an angle (a corner plot)."""
    dirs = [math.atan2(f["b"][1] - f["a"][1], f["b"][0] - f["a"][0]) for f in fronts]
    return any(abs(math.remainder(d1 - d0, math.pi)) > 0.6 for i, d0 in enumerate(dirs) for d1 in dirs[i + 1:])


def main():
    c = json.loads(PLAN.read_text(encoding="utf-8"))
    rng = random.Random(3)
    districts = unary_union([multi(d["poly"]) for d in c["districts"]])
    frame = box(*c["bounds"])
    wijk = unary_union([q for q in polys(frame.difference(districts)) if q.intersects(box(-200, -200, 200, 200))]).buffer(-0.5)
    water = unary_union([multi(w["poly"]) for w in c["water"]])
    area = unary_union([Polygon(c["ring"]).buffer(30.0), districts] + [multi(p["poly"]) for p in c["parks"]])
    road_geo = [(r, LineString(r["line"]).buffer(r["width"] / 2, cap_style="flat")) for r in c["roads"] if len(r["line"]) > 1]
    roads = unary_union([g for _, g in road_geo]).difference(wijk)
    dist_of = [(d["id"], multi(d["poly"])) for d in c["districts"]]

    def district(pt):              # a road's midpoint lies between the district polygons: take the nearest one
        return min(dist_of, key=lambda d: d[1].distance(pt))[0]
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
    key_union = unary_union([g for k, g in keys.items() if k not in REAL] + [real_union, alleys]).buffer(1.0, join_style=2)

    buildings, foot, rows = [], [], []
    taken_rows = Polygon()
    for bi, b in enumerate(c["blocks"]):
        shape = Polygon(b["poly"]).buffer(0)
        if any(shape.equals(q) for q in cleared) or shape.area < 40:
            continue
        shape = shape.difference(key_union).difference(water)
        if shape.is_empty:
            continue
        if b["type"] in ROWS:
            rs, taken_rows = rows_of_block(b, shape, taken_rows, roads, rng)
            rows += rs
            continue
        mix = dict(b.get("mix", []))
        claimed = Polygon()
        ftype = cs.TYPES[b["type"]][3]
        for k, item in enumerate(cs.plots_of_block(bi, b, shape, rng, infill=mix.get("invul_modern", 0.0))):
            q, edge, eave = item[:3]
            ridge, gh = (item[3], item[4]) if len(item) > 4 else (None, 0.0)
            invul = len(item) > 5
            bld = cs.building(f"stad_{bi}_{k}", q, 15.9 if invul else eave, None if invul else ridge, 0.0 if invul else gh)
            fr = []
            for f in cs.fronts_of(q, edge, ftype):
                ln = LineString([f["a"], f["b"]]).difference(claimed)
                for seg in getattr(ln, "geoms", [ln]):
                    if isinstance(seg, LineString) and seg.length >= 2.4:
                        a_, b_ = seg.coords[0], seg.coords[-1]
                        if math.dist(a_, f["a"]) > math.dist(b_, f["a"]):
                            a_, b_ = b_, a_
                        fr.append(dict(f, a=[round(v, 3) for v in a_], b=[round(v, 3) for v in b_], width=round(seg.length, 2)))
                        claimed = claimed.union(seg.buffer(0.3, cap_style="flat"))
            bld["fronts"] = fr
            bld["type"], bld["district"] = b["type"], b["district"]
            bld["corner"] = bool(fr) and corner(fr)
            if invul and len(fr) == 1 and 6.0 < fr[0]["width"] < 8.0:
                bld["invul"] = True                       # build_tile puts nieuwbouw.invul_modern on its front
            elif bld["corner"] and ftype != "hal" and rng.random() < mix.get("hoekwinkel", 0.0):
                bld["shop"] = True                        # hoekwinkel: a shop front on both streets
            if ftype == "hal":
                def to_road(f):
                    (ax, ay), (bx, by) = f["a"], f["b"]
                    L = math.dist(f["a"], f["b"])
                    p = Point((ax + bx) / 2 + (by - ay) / L * 8, (ay + by) / 2 - (bx - ax) / L * 8)
                    return round(p.distance(roads)), -f["width"]
                bld["fronts"] = sorted(bld["fronts"], key=to_road)[:1]
            buildings.append(bld)
            foot.append(q)
    blocks_poly = unary_union([Polygon(b["poly"]).buffer(0) for b in c["blocks"]])
    for kb in c["buildings"]:
        if kb["id"] not in KEY_GEN:
            continue
        btype, n = KEY_GEN[kb["id"]]
        q = shapely.orient_polygons(keys[kb["id"]].buffer(0))
        ftype = cs.TYPES[btype][3]
        bld = cs.building(f"key_{kb['id']}", q, 6.5 if ftype == "hal" else cs.eave_of(n))
        fr = []
        for f in cs.fronts_of(q, q.exterior, ftype):
            (ax, ay), (bx, by) = f["a"], f["b"]
            L = math.dist(f["a"], f["b"])
            out = Point((ax + bx) / 2 + (by - ay) / L * 4, (ay + by) / 2 - (bx - ax) / L * 4)
            if not blocks_poly.contains(out) and not unary_union(foot).contains(out):
                fr.append(f)
        if ftype == "hal":
            fr = sorted(fr, key=lambda f: -f["width"])[:1]
        bld.update(fronts=fr, type=btype, district=kb["district"], key=kb["id"], shop=kb["kind"] in ("winkel", "speelbaar")
                   or kb["id"] in ("warenhuis", "supermarkt_nb"))
        buildings.append(bld)
        foot.append(q)
    rowpolys, gardens, lawns = [], [], []
    for r in rows:
        (ax, ay), (bx, by) = r["a"], r["b"]
        L = math.dist(r["a"], r["b"])
        ix, iy = -(by - ay) / L, (bx - ax) / L
        rowpolys.append(Polygon([(ax, ay), (bx, by), (bx + ix * r["depth"], by + iy * r["depth"]),
                                 (ax + ix * r["depth"], ay + iy * r["depth"])]))
        G = r["garden"] + 0.3
        if r["type"] in ("rijtjes_70", "tweekap", "vinex_rij"):     # these bring a front garden (nieuwbouw.front_garden)
            gardens.append(Polygon([(ax, ay), (bx, by), (bx - ix * G, by - iy * G), (ax - ix * G, ay - iy * G)]))
        elif r["garden"] > 0:            # a flat's front strip: a public lawn (plantsoen)
            lawns.append(Polygon([(ax, ay), (bx, by), (bx - ix * G, by - iy * G), (ax - ix * G, ay - iy * G)]))
    blds = unary_union(foot + rowpolys)

    land = area.difference(water).difference(wijk).difference(real_union)
    blocks_all = unary_union([Polygon(b["poly"]).buffer(0) for b in c["blocks"]]).difference(real_union)
    side = blocks_all.buffer(2.2, join_style=2).difference(blocks_all).intersection(land).difference(roads.buffer(-0.01))
    old_blocks = unary_union([Polygon(b["poly"]).buffer(0) for b in c["blocks"] if b["type"] not in ROWS])
    side = side.union(old_blocks.difference(blds).difference(key_union).intersection(land).buffer(0).intersection(
        old_blocks.buffer(-0.01).boundary.buffer(2.2)))           # the strip in front of set-back halls (not gardens)
    asphalt = unary_union([g for r, g in road_geo if r["kind"] in ASPHALT or (r["kind"] != "woonerf" and
                           district(LineString(r["line"]).interpolate(0.5, normalized=True)) in NEW_TOWN)]).intersection(land)
    yards = unary_union([Polygon(b["poly"]).buffer(0) for b in c["blocks"] if b["type"] not in ("bedrijfshal", "pakhuis_1880")])
    yards = yards.difference(blds.buffer(0.5)).difference(key_union).difference(roads).difference(water)
    yards = unary_union([q for q in polys(yards.buffer(-1.0)) if q.area > 120])
    grass = unary_union([multi(pk["poly"]) for pk in c["parks"]]).difference(roads).difference(water).difference(blds)
    # what is neither block, road nor square inside the area (verges, the ring strip) is grass too
    squares = unary_union([Polygon(s["poly"]).buffer(0) for s in c["squares"]])
    verge = land.difference(blocks_all.buffer(2.2, join_style=2)).difference(roads).difference(squares).difference(key_union)
    grass = grass.union(yards).union(unary_union([q for q in polys(verge) if q.area > 30])).intersection(land)
    grass = grass.difference(unary_union(gardens))            # the rows bring their own front gardens
    grass = grass.union(unary_union(lawns).difference(roads).intersection(land))
    # stap 20 (Rafi: a whole street by the museum was a lawn): a few Wijk streets run on past the Wijk's own ground into
    # these tiles; the plan does not hold them (its roads are only the new ones), so they fell into the verge -> grass
    wroads = unary_union([LineString(r["line"]).buffer(r.get("width", 6.0) / 2 + 1.5, cap_style="flat")
                          for r in json.loads((ROOT / "assets" / "street" / "grachtengordel_oost" / "scene.json").read_text(encoding="utf-8"))["roads"]
                          if len(r["line"]) > 1]).difference(wijk)
    # only where the street fell into the verge: not through a park or a block's courtyard
    wroads = wroads.difference(unary_union([multi(pk["poly"]) for pk in c["parks"]])).difference(blocks_all)
    grass = grass.difference(wroads)

    roads_out = []
    for r, g in road_geo:
        ln = LineString(r["line"])
        wet = ln.intersection(water)
        for seg in getattr(wet, "geoms", [wet]):
            # canal bridges only: a ring or harbour crossing (> 35 m) is a viaduct/bascule of its own (district 4/5)
            if isinstance(seg, LineString) and 2.0 < seg.length <= 35.0:
                a, b = seg.coords[0], seg.coords[-1]
                L = seg.length
                ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
                line = [(a[0] - ux * 3, a[1] - uy * 3), (b[0] + ux * 3, b[1] + uy * 3)]
                if wijk.contains(Point(line[0])) and wijk.contains(Point(line[1])):
                    continue
                roads_out.append(dict(kind=r["kind"], name=r.get("name", ""), bridge=True, width=r["width"],
                                      line=[[round(v, 2) for v in p] for p in line]))
    near_bridge = unary_union([LineString(r["line"]).buffer(r["width"] / 2 + 4) for r in roads_out])
    free = land.difference(blds.buffer(1.0)).difference(roads.buffer(-0.01)).difference(near_bridge)
    trees, lamps = [], []
    for r, g in road_geo:
        mid = district(LineString(r["line"]).interpolate(0.5, normalized=True))
        leafy = r["kind"] in ("hoofdweg", "kade", "ring", "parallel") or mid in LEAFY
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
                p = ll.interpolate(i * 28 + (14.0 if sgn > 0 else 0.0))
                if land.contains(p) and not blds.contains(p) and not wijk.contains(p):
                    lamps.append((round(p.x, 2), round(p.y, 2)))
    for q in polys(yards.buffer(-2.5)):
        minx, miny, maxx, maxy = q.bounds
        for _ in range(int(q.area / 180)):
            p = Point(rng.uniform(minx, maxx), rng.uniform(miny, maxy))
            if q.contains(p):
                trees.append((round(p.x, 2), round(p.y, 2)))
    for pk in c["parks"]:
        g = multi(pk["poly"]).difference(roads).difference(water).difference(blds.buffer(2.0))
        minx, miny, maxx, maxy = g.bounds
        for _ in range(int(g.area / 260)):
            p = Point(rng.uniform(minx, maxx), rng.uniform(miny, maxy))
            if g.contains(p) and all(math.dist((p.x, p.y), t) > 7 for t in trees[-40:]):
                trees.append((round(p.x, 2), round(p.y, 2)))

    # tram: overhead line pieces (straight, per tile) on the road the line runs on, a shelter every ~350 m
    tram, shelters = [], []
    on_road = unary_union([g for _, g in road_geo]).buffer(0.5)
    # shortcut: the plan's tram lines are straight chords, not routed along streets; pieces that leave the road
    # (over grass, water or blocks) are dropped instead of rerouted. Route over the road graph when trams drive.
    for t in c["tram"]:
        ln = LineString(t["line"])
        w = max((r["width"] for r, g in road_geo if g.buffer(1.0).contains(ln.interpolate(0.5, normalized=True))), default=12)
        pts = list(ln.coords)
        for p, q in zip(pts, pts[1:]):
            seg = LineString([p, q])
            if seg.intersection(land).length < 5:
                continue
            for k in range(int(seg.length // 90) + 1):            # pieces of <= 90 m, each built in its own tile
                a_ = seg.interpolate(k * 90.0)
                b_ = seg.interpolate(min(seg.length, (k + 1) * 90.0))
                piece = LineString([a_, b_])
                if a_.distance(b_) > 10 and not wijk.contains(a_) and piece.intersection(on_road).length > 0.95 * piece.length:
                    tram.append(dict(a=[round(a_.x, 2), round(a_.y, 2)], b=[round(b_.x, 2), round(b_.y, 2)], half=w / 2 - 0.4))
        for k in range(int(ln.length // 350)):
            p = ln.interpolate(150 + k * 350)
            q = ln.interpolate(152 + k * 350)
            yaw = math.atan2(q.y - p.y, q.x - p.x)
            sx, sy = p.x + math.sin(yaw) * (w / 2 + 1.2), p.y - math.cos(yaw) * (w / 2 + 1.2)   # on the right pavement
            if on_road.contains(p) and land.contains(Point(sx, sy)) and not blds.buffer(0.6).contains(Point(sx, sy)) and not wijk.contains(Point(sx, sy)):
                shelters.append(dict(pos=[round(sx, 2), round(sy, 2)], yaw=round(yaw, 4)))

    scene = dict(name="stad2", origin_rd=None, z0_nap=0.667, water_z=cs.WATER_Z, buildings=buildings, rows=rows,
                 tram=tram, shelters=shelters, land=cs.rings0(land), sidewalks=cs.rings0(side), asphalt=cs.rings0(asphalt),
                 water=cs.rings0(water.intersection(area)), focus_water=cs.rings0(water.intersection(area)), roads=roads_out,
                 trees=[], lamps=[], bollards=[], added=dict(trees=trees, lamps=lamps, posts=[]))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "scene.json").write_text(json.dumps(scene), encoding="utf-8")

    def key(x, y):
        return f"{math.floor(x / TILE)}_{math.floor(y / TILE)}"
    tiles = {}

    def tile(k):
        return tiles.setdefault(k, dict(buildings=[], rows=[], tram=[], shelters=[], trees=[], lamps=[], bollards=[],
                                        added_trees=[], added_lamps=[], bridges=[]))
    for i, bld in enumerate(buildings):
        if bld.get("key") in ("supermarkt", "supermarkt_nb", "kapper", "kleding", "snackbar", "restaurant") or bld["id"] == "stad_221_10":      # 26-12: own models with an interior (tools/buildings/supermarkt.py, winkelpand.py); stays listed, indices are seeds; stad_221_10 = a 2 m sliver that closed off the restaurant door
            continue
        xy = [p[:2] for r in bld["roof"] for p in r]
        tile(key(sum(p[0] for p in xy) / len(xy), sum(p[1] for p in xy) / len(xy)))["buildings"].append(i)
    for i, r in enumerate(rows):
        tile(key((r["a"][0] + r["b"][0]) / 2, (r["a"][1] + r["b"][1]) / 2))["rows"].append(i)
    for i, t in enumerate(tram):
        tile(key((t["a"][0] + t["b"][0]) / 2, (t["a"][1] + t["b"][1]) / 2))["tram"].append(i)
    for i, s in enumerate(shelters):
        tile(key(*s["pos"]))["shelters"].append(i)
    for name, lst in (("added_trees", trees), ("added_lamps", lamps)):
        for x, y in lst:
            tile(key(x, y))[name].append((x, y))
    for i, r in enumerate(roads_out):
        mx, my = (r["line"][0][0] + r["line"][-1][0]) / 2, (r["line"][0][1] + r["line"][-1][1]) / 2
        tile(key(mx, my))["bridges"].append(i)
    x0, y0, x1, y1 = area.bounds
    for ix in range(math.floor(x0 / TILE), math.ceil(x1 / TILE)):
        for iy in range(math.floor(y0 / TILE), math.ceil(y1 / TILE)):
            tb = box(ix * TILE, iy * TILE, (ix + 1) * TILE, (iy + 1) * TILE)
            if not tb.intersection(land).area and not tb.intersection(water.intersection(area)).area:
                continue
            t = tile(f"{ix}_{iy}")
            t["land"], t["sidewalks"], t["asphalt"], t["grass"], t["water"] = (
                cs.rings0(g.intersection(tb)) for g in (land, side, asphalt, grass, water.intersection(area)))
            t["bounds"] = (ix * TILE, iy * TILE, (ix + 1) * TILE, (iy + 1) * TILE)
            t["district"] = max(dist_of, key=lambda d: d[1].intersection(tb).area)[0] if dist_of else ""
            if not any(g.intersects(tb) for _, g in dist_of):
                t["district"] = "ring"
    # the park lake has a natural bank (Rafi 04-12): a grass/mud slope instead of a quay wall, and reeds in patches
    # the same bank for the nieuwbouw's vaart and pond (audit 08-12: a brick quay wall round a flat blue plane; a
    # Vinex pond has a natural, planted bank)
    natural = [multi(w["poly"]) for w in c["water"] if w["name"] in ("Parkvijver", "Vinexvaart en vijver")]
    pond = unary_union(natural) if natural else None
    if pond is not None:
        shore = pond.boundary
        # two bands, each one material: per-face material on one strip gave a sawtooth (triangles span the whole slope)
        mud = pond.buffer(-BANK_MUD)
        bands = {"gras": pond.difference(mud), "slib": mud.difference(pond.buffer(-BANK_W))}
        tea = next((Polygon(b["poly"]) for b in c["buildings"] if b["id"] == "theehuis"), Point(0, 0)).centroid
        reeds, rr = [], random.Random(41)
        belts = [pond.buffer(-d).boundary for d in (2.3, 2.9, 3.5)]   # a reed belt: feet from just above to 0.4 m under water
        for i in range(int(shore.length / 0.55)):
            s_ = i * 0.55
            p = shore.interpolate(s_)
            # belts of 10-40 m with gaps, and an open shore where the theehuis terrace reaches over the water
            if math.sin(s_ / 23.0) + 0.6 * math.sin(s_ / 7.3 + 1.0) < -0.2 or p.distance(tea) < 30:
                continue
            for ln in belts:
                if rr.random() < 0.7:
                    q = ln.interpolate(ln.project(p))
                    reeds.append((round(q.x + rr.uniform(-0.3, 0.3), 2), round(q.y + rr.uniform(-0.3, 0.3), 2),
                                  round(rr.uniform(0, 6.28), 2)))
        for k, t in tiles.items():
            if "bounds" not in t:
                continue
            tb = box(*t["bounds"])
            t["bank"] = {m: [[[(x, y, round(-BANK_DROP * min(1.0, shore.distance(Point(x, y)) / BANK_W), 3)) for x, y in r]
                              for r in poly] for poly in cs.rings0(g.intersection(tb))] for m, g in bands.items()}
            if not any(t["bank"].values()):
                del t["bank"]
            t["reeds"] = [(x, y, round(-BANK_DROP * min(1.0, shore.distance(Point(x, y)) / BANK_W), 3), yaw)
                          for x, y, yaw in reeds if tb.contains(Point(x, y))]
    # 05-12 (wijk 3 test): the polder round the v2 city (rand.py --v2) leaves out every tile's whole 100 m cell, so
    # what the plan leaves empty in an edge cell becomes meadow here (outside the old 2 x 2 km box, not in the sea)
    sea = multi(c["sea"]) if c.get("sea") else Polygon()
    covered = unary_union([land, side, asphalt, grass, water.intersection(area), sea]).buffer(0.05)
    for k, t in tiles.items():
        if "bounds" not in t or box(-1000, -1000, 1000, 1000).contains(box(*t["bounds"]).centroid):
            continue
        rest = box(*t["bounds"]).difference(covered)
        if rest.area > 1.0:
            t["meadow"] = cs.rings0(rest)
    tiles = {k: t for k, t in tiles.items() if "bounds" in t and (t["buildings"] or t["rows"] or t["land"] or t["water"])}
    (OUT / "tiles.json").write_text(json.dumps(tiles), encoding="utf-8")
    groups = {g: sorted(k for k, t in tiles.items() if t["district"] in ds) for g, ds in ORDER}
    groups["ring"] = sorted(k for k, t in tiles.items() if t["district"] == "ring")
    (OUT / "districts.json").write_text(json.dumps(groups, indent=1), encoding="utf-8")

    # keuring
    nb = sum(len(t["buildings"]) for t in tiles.values())
    nr = sum(len(t["rows"]) for t in tiles.values())
    assert nb == len(buildings) and nr == len(rows), (nb, len(buildings), nr, len(rows))
    bad_w = [b["id"] for b, q in zip(buildings, foot) if q.intersection(water).area > 1.0 or q.intersection(wijk).area > 1.0]
    bad_r = [b["id"] for b, q in zip(buildings, foot) if q.intersection(roads).area > 0.15 * q.area]
    assert not bad_w, f"buildings on water or in the Wijk: {bad_w[:5]}"
    assert len(bad_r) < 0.02 * len(buildings), f"{len(bad_r)} buildings on a road: {bad_r[:5]}"
    rw = [i for i, q in enumerate(rowpolys) if q.intersection(water).area > 1.0 or q.intersection(roads).area > 0.05 * q.area]
    assert not rw, f"rows on water or a road: {rw[:5]}"
    ov = sum(1 for i, q in enumerate(rowpolys) for j in range(i + 1, len(rowpolys)) if q.intersection(rowpolys[j]).area > 1.0)
    assert ov == 0, f"{ov} rows overlap"
    nf = sum(len(b["fronts"]) for b in buildings)
    by_type = {}
    for b in buildings:
        t = "invul_modern" if b.get("invul") else b["type"]
        by_type[t] = by_type.get(t, 0) + 1
    for r in rows:
        by_type[r["type"] + " (rows)"] = by_type.get(r["type"] + " (rows)", 0) + 1
    print(f"[stad2] {len(buildings)} buildings + {len(rows)} rows {by_type}; {sum(b.get('shop', False) for b in buildings)} "
          f"shops/corner shops, {nf} fronts, {len(roads_out)} bridges, {len(trees)} trees, {len(lamps)} lamps, "
          f"{len(tram)} tram pieces, {len(shelters)} shelters, {len(tiles)} tiles " +
          ", ".join(f"{g} {len(v)}" for g, v in groups.items()))


if __name__ == "__main__":
    main()
    import wegvrij
    wegvrij.main()          # 27-12: no lamp post on a crossing road
