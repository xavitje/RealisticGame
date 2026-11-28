"""Niveau 6: turn the downloaded open data into one local scene file (plain Python: pyproj + shapely).

Usage: python tools/street/prepare_street.py [--name reguliersgracht]
Reads assets/street/<name>/{osm.json,3dbag.json}, writes assets/street/<name>/scene.json in LOCAL METERS:
x east, y north, z up, origin = the middle of the focus canal at street level (NAP of the median ground height).
  buildings  [{id, ground, floors, roof:[poly3d], walls:[poly3d], fronts:[{a, b, eave, peak, focus}]}]
             fronts = LoD2.2 wall surfaces on the footprint edge that face a street or the water (outward normal
             towards the nearest street line < 14 m, at least 3 m wide); a: b is the base edge with the outside on the
             right; eave/peak = lowest and highest top of that wall above the ground; focus = on the focus canal.
  land       [ring, holes...] polygons of everything that is not water (ground level), sidewalks along buildings
  water      [rings] canal water, water_z = NAP -0.40 (Amsterdam canal level) in local z
  roads      [{kind, name, line, width, bridge}]
  trees/lamps/bollards  [xy]
Blender has neither pyproj nor shapely, so all geometry work happens here.
"""
import argparse
import json
import math
import pathlib
import statistics

from pyproj import Transformer
from shapely.geometry import LineString, MultiPolygon, Point, Polygon, box
from shapely.ops import unary_union

ROOT = pathlib.Path(__file__).resolve().parents[2]
FOCUS = {"reguliersgracht": "Reguliersgracht",
         # niveau 7: every canal and the Amstel are 'focus' (LOD 0 fronts, trees and leaves along every quay)
         "grachtengordel_oost": ("Reguliersgracht", "Herengracht", "Keizersgracht", "Prinsengracht", "Amstel")}
TILE = 100.0                # niveau 7: everything is cut into 100 m tiles (build, export and streaming per tile)
# fixed scene origin (RD New): the middle of the Reguliersgracht between Herengracht and Keizersgracht, so cameras keep
# their place when the download box grows
ORIGIN = {"reguliersgracht": (121539.5, 486304.6), "grachtengordel_oost": (121539.5, 486304.6)}
WATER_NAP = -0.40           # Amsterdam canal water level (stadspeil)
ROAD_W = {"residential": 6.0, "pedestrian": 5.0, "busway": 7.0, "cycleway": 2.5, "footway": 2.0, "service": 4.0}


def lod22(obj):
    for g in obj.get("geometry", []):
        if str(g["lod"]) == "2.2":
            return g
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", default="reguliersgracht")
    a = ap.parse_args()
    d = ROOT / "assets" / "street" / a.name
    osm = json.loads((d / "osm.json").read_text(encoding="utf-8"))["elements"]
    bag = json.loads((d / "3dbag.json").read_text(encoding="utf-8"))
    to_rd = Transformer.from_crs("EPSG:4326", "EPSG:28992", always_xy=True)
    tf = bag["metadata"]["transform"] if "transform" in bag["metadata"] else None
    focus_name = FOCUS.get(a.name)

    # --- OSM to RD
    def ll(pts):
        return [to_rd.transform(p["lon"], p["lat"]) for p in pts]

    names = (focus_name,) if isinstance(focus_name, str) else tuple(focus_name)
    canal_lines = [LineString(ll(e["geometry"])) for e in osm if e["type"] == "way" and
                   e.get("tags", {}).get("waterway") in ("canal", "river") and e["tags"].get("name") in names]
    focus_line = unary_union(canal_lines)
    c = focus_line.centroid
    ox, oy = ORIGIN.get(a.name, (c.x, c.y))

    roads, street_lines = [], []
    for e in osm:
        t = e.get("tags", {})
        if e["type"] == "way" and t.get("highway") in ROAD_W:
            line = LineString(ll(e["geometry"]))
            roads.append(dict(kind=t["highway"], name=t.get("name", ""), bridge=t.get("bridge") == "yes",
                              width=float(t.get("width", ROAD_W[t["highway"]]) or ROAD_W[t["highway"]]),
                              line=[(x - ox, y - oy) for x, y in line.coords]))
            street_lines.append(line)
    streets = unary_union(street_lines)
    water_polys = []
    for e in osm:
        t = e.get("tags", {})
        if e["type"] == "way" and t.get("natural") == "water" and len(e["geometry"]) > 3:
            water_polys.append(Polygon(ll(e["geometry"])).buffer(0))
        if e["type"] == "relation" and t.get("natural") == "water":
            outers = [Polygon(ll(m["geometry"])) for m in e.get("members", []) if m.get("role") == "outer" and "geometry" in m]
            inners = [Polygon(ll(m["geometry"])) for m in e.get("members", []) if m.get("role") == "inner" and "geometry" in m]
            if outers:
                water_polys.append(unary_union(outers).difference(unary_union(inners)).buffer(0))
    water = unary_union(water_polys)
    pts = lambda kind, val: [(to_rd.transform(e["lon"], e["lat"])[0] - ox, to_rd.transform(e["lon"], e["lat"])[1] - oy)  # noqa: E731
                             for e in osm if e["type"] == "node" and e.get("tags", {}).get(kind) == val]

    # --- 3DBAG buildings
    scale = tf["scale"] if tf else [1, 1, 1]
    trans = tf["translate"] if tf else [0, 0, 0]
    grounds, buildings = [], []
    footprints = []
    for f in bag["features"]:
        sc, tr = (f["transform"]["scale"], f["transform"]["translate"]) if "transform" in f else (scale, trans)
        verts = [(v[0] * sc[0] + tr[0], v[1] * sc[1] + tr[1], v[2] * sc[2] + tr[2]) for v in f["vertices"]]
        objs = f["CityObjects"]
        main = next(o for k, o in objs.items() if o["type"] == "Building")
        attrs = main.get("attributes", {})
        for k, o in objs.items():
            if o["type"] != "BuildingPart":
                continue
            g = lod22(o)
            if g is None:
                continue
            sem = g.get("semantics", {})
            surfaces, values = sem.get("surfaces", []), sem.get("values", [[]])[0]
            roof, walls, ground_polys = [], [], []
            for i, shell_face in enumerate(g["boundaries"][0]):
                ring = [verts[vi] for vi in shell_face[0]]
                st = surfaces[values[i]] if values and values[i] is not None else {}
                typ = st.get("type")
                if typ == "RoofSurface":
                    roof.append(ring)
                elif typ == "WallSurface":
                    walls.append((ring, st.get("on_footprint_edge", False)))
                elif typ == "GroundSurface":
                    ground_polys.append(Polygon([(x, y) for x, y, _ in ring]))
            gz = attrs.get("b3_h_maaiveld", 0.0)
            grounds.append(gz)
            buildings.append(dict(id=k, attrs=attrs, roof=roof, walls=walls, ground=gz, foot=unary_union(ground_polys)))
            footprints.append(unary_union(ground_polys))
    z0 = statistics.median(grounds)
    # self-check: 3DBAG and OSM must line up (a wrong vertex transform once shifted every building 87 m)
    osm_b = {e["tags"]["ref:bag"].zfill(16): Polygon(ll(e["geometry"])).centroid for e in osm
             if e["type"] == "way" and "ref:bag" in e.get("tags", {}) and len(e["geometry"]) > 3}
    offs = [b["foot"].centroid.distance(osm_b[b["id"].split(".")[-1].split("-")[0]]) for b in buildings
            if b["id"].split(".")[-1].split("-")[0] in osm_b and not b["foot"].is_empty]
    assert offs and statistics.median(offs) < 2.0, f"3DBAG and OSM do not line up: median {statistics.median(offs):.1f} m"
    print(f"[prepare] 3DBAG vs OSM footprints: median offset {statistics.median(offs):.2f} m over {len(offs)} buildings")

    out_b = []
    n_front = 0
    # niveau 7 v2: a front is any wall that looks out onto the street space - the open ground (not under a building)
    # that is connected to a street or the water, so squares and wide quays count and closed courtyards do not
    allb = unary_union([fp for fp in footprints if not fp.is_empty])
    xs_ = [c[0] for fp in footprints if not fp.is_empty for c in fp.envelope.exterior.coords]
    ys_ = [c[1] for fp in footprints if not fp.is_empty for c in fp.envelope.exterior.coords]
    space = box(min(xs_) - 60, min(ys_) - 60, max(xs_) + 60, max(ys_) + 60).difference(allb.buffer(0.05))
    space = [g for g in (space.geoms if hasattr(space, "geoms") else [space]) if g.intersects(streets) or g.intersects(water)]
    street_space = unary_union(space)
    for b in buildings:
        fronts, walls_out = [], []
        for ring, _ in b["walls"]:
            walls_out.append([(x - ox, y - oy, z - z0) for x, y, z in ring])
        # fronts from the BAG footprint (2D), not from LoD2 walls: those are split at every roof step and low
        # stoops/porches start them at 2 m (found on Reguliersgracht: 15 of ~35 fronts survived)
        at = b["attrs"]
        foot = b["foot"].simplify(0.15)
        polys = foot.geoms if isinstance(foot, MultiPolygon) else [foot]
        for poly in polys:
            ring = list(poly.exterior.coords)
            for (x0, y0), (x1, y1) in zip(ring, ring[1:]):
                w = math.dist((x0, y0), (x1, y1))
                if w < 2.4:                                  # niveau 7 v2: narrow houses (1 bay) too
                    continue
                p0, p1 = (x0, y0), (x1, y1)
                dx, dy = (x1 - x0) / w, (y1 - y0) / w
                nx, ny = dy, -dx                             # right-hand side of a -> b
                mx, my = (x0 + x1) / 2, (y0 + y1) / 2
                if poly.contains(Point(mx + nx * 0.3, my + ny * 0.3)):
                    nx, ny, p0, p1 = -nx, -ny, p1, p0        # keep the outside on the right of a -> b
                # Rafi 27-11: "the house is just a wall" - 14 m from a street centre line missed squares and quays
                if not street_space.contains(Point(mx + nx * 0.8, my + ny * 0.8)):
                    continue
                g0 = at.get("b3_h_maaiveld") or b["ground"]
                slanted = at.get("b3_dak_type") == "slanted"
                top = at.get("b3_h_dak_max") or (g0 + 12.0)
                eave = (at.get("b3_h_dak_min") if slanted else at.get("b3_h_dak_70p")) or (top - 1.0)
                eave, peak = eave - g0, top - g0
                focus = focus_line.distance(Point(mx, my)) < 22.0
                fronts.append(dict(a=(p0[0] - ox, p0[1] - oy), b=(p1[0] - ox, p1[1] - oy), width=round(w, 2),
                                   eave=round(max(eave, 3.5), 2), peak=round(peak, 2), slanted=slanted, focus=focus))
                n_front += 1
        out_b.append(dict(id=b["id"], ground=round(b["ground"] - z0, 3), floors=b["attrs"].get("b3_bouwlagen"),
                          roof=[[(x - ox, y - oy, z - z0) for x, y, z in r] for r in b["roof"]], walls=walls_out,
                          fronts=fronts))
    # --- land: the box minus water; sidewalks 1.8 m along building faces on land
    xs = [p[0] for b in out_b for r in b["roof"] for p in r]
    ys = [p[1] for b in out_b for r in b["roof"] for p in r]
    bb = box(min(xs) + ox - 10, min(ys) + oy - 10, max(xs) + ox + 10, max(ys) + oy + 10)
    land = bb.difference(water)
    blds = unary_union(footprints)
    side = blds.buffer(1.8, join_style=2).difference(blds).intersection(land)

    def rings(geom):
        geoms = geom.geoms if isinstance(geom, MultiPolygon) else [geom]
        return [[[(x - ox, y - oy) for x, y in p.exterior.coords]] + [[(x - ox, y - oy) for x, y in h.coords] for h in p.interiors]
                for p in geoms if not p.is_empty and p.area > 0.5]

    # Street furniture along the focus canal. OSM has no trees, lamps or bollards on this stretch although the photos
    # show them: they are ADDED (procedural, at the real spacing), only where there is quay (land, no building, no
    # bridge). Flagged as such in the scene and in LAB.md.
    fwater = unary_union([g for g in (water.geoms if hasattr(water, "geoms") else [water]) if g.intersects(focus_line)])
    fwater = fwater.intersection(bb)
    bridges = unary_union([LineString([(x + ox, y + oy) for x, y in r["line"]]).buffer(r["width"] / 2 + 3.0)
                           for r in roads if r["bridge"]])
    free = land.difference(blds.buffer(1.0)).difference(bridges)

    def along(offset, step):
        out = []
        for g in (fwater.geoms if hasattr(fwater, "geoms") else [fwater]):
            ringl = g.buffer(offset, join_style=2).exterior
            n = int(ringl.length / step)
            for i in range(n):
                p = ringl.interpolate(i * step)
                if free.contains(p) and focus_line.distance(p) < 60:
                    out.append((round(p.x - ox, 2), round(p.y - oy, 2)))
        return out
    quay_trees = along(1.4, 9.5)
    quay_lamps = along(0.8, 26.0)
    quay_posts = along(0.35, 2.2)             # low iron posts along the water's edge (cars must not roll in)

    def rings0(geom):
        """rings() for geometry that is already in local coordinates"""
        if geom.is_empty:
            return []
        geoms = geom.geoms if hasattr(geom, "geoms") else [geom]
        return [[list(p.exterior.coords)] + [list(h.coords) for h in p.interiors]
                for p in geoms if isinstance(p, Polygon) and not p.is_empty and p.area > 0.5]

    scene = dict(name=a.name, origin_rd=(ox, oy), z0_nap=z0, water_z=round(WATER_NAP - z0, 3),
                 buildings=out_b, land=rings(land), sidewalks=rings(side), water=rings(water.intersection(bb)),
                 focus_water=rings(fwater), roads=roads, trees=pts("natural", "tree"), lamps=pts("highway", "street_lamp"),
                 bollards=pts("barrier", "bollard"), added=dict(trees=quay_trees, lamps=quay_lamps, posts=quay_posts))
    print(f"[prepare] added along {focus_name}: {len(quay_trees)} trees, {len(quay_lamps)} lamps, {len(quay_posts)} posts")
    (d / "scene.json").write_text(json.dumps(scene), encoding="utf-8")

    # niveau 7: tiles of TILE m (local coordinates). Polygons are clipped to the tile, points and buildings go to the
    # tile that holds them (building: centroid of its roof), so every object exists in exactly one tile.
    def key(x, y):
        return f"{math.floor(x / TILE)}_{math.floor(y / TILE)}"
    local = lambda g: g  # noqa: E731
    from shapely.affinity import translate
    land_l, side_l, fw_l = (translate(g, -ox, -oy) for g in (land, side, fwater))
    tiles = {}

    def tile(k):
        return tiles.setdefault(k, dict(buildings=[], trees=[], lamps=[], bollards=[], added_trees=[], added_lamps=[],
                                        bridges=[]))
    for i, bld in enumerate(out_b):
        xy = [p[:2] for r in bld["roof"] for p in r] or [p[:2] for r in bld["walls"] for p in r]
        if xy:
            tile(key(sum(p[0] for p in xy) / len(xy), sum(p[1] for p in xy) / len(xy)))["buildings"].append(i)
    for name, lst in (("trees", scene["trees"]), ("lamps", scene["lamps"]), ("bollards", scene["bollards"]),
                      ("added_trees", quay_trees), ("added_lamps", quay_lamps)):
        for x, y in lst:
            tile(key(x, y))[name].append((x, y))
    for i, r in enumerate(roads):
        if r["bridge"] and len(r["line"]) >= 2:
            mx, my = (r["line"][0][0] + r["line"][-1][0]) / 2, (r["line"][0][1] + r["line"][-1][1]) / 2
            tile(key(mx, my))["bridges"].append(i)
    for k, t in tiles.items():
        ix, iy = (int(v) for v in k.split("_"))
        tb = box(ix * TILE, iy * TILE, (ix + 1) * TILE, (iy + 1) * TILE)
        t["land"], t["sidewalks"], t["water"] = (rings0(g.intersection(tb)) for g in (land_l, side_l, fw_l))
        t["bounds"] = (ix * TILE, iy * TILE, (ix + 1) * TILE, (iy + 1) * TILE)
    tiles = {k: t for k, t in tiles.items() if t["buildings"] or t["land"] or t["water"]}
    (d / "tiles.json").write_text(json.dumps(tiles), encoding="utf-8")
    assert sum(len(t["buildings"]) for t in tiles.values()) == len([b for b in out_b if b["roof"] or b["walls"]])
    print(f"[prepare] {len(tiles)} tiles of {TILE:.0f} m")
    nf = sum(1 for b in out_b for f in b["fronts"] if f["focus"])
    assert out_b and scene["water"] and nf > 10, (len(out_b), nf)
    print(f"[prepare] {len(out_b)} building parts, {n_front} fronts ({nf} on {focus_name}), "
          f"{len(scene['water'])} water polygons, {len(roads)} roads, {len(scene['trees'])} trees; "
          f"ground NAP {z0:.2f} m, water at {scene['water_z']:.2f} m local")


if __name__ == "__main__":
    main()
