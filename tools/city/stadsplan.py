"""Stad stap 1: het stadsplan als data, rond de bestaande Wijk (verzonnen havenstad, 2 x 2 km).

Usage: python tools/city/stadsplan.py [--png media/stad/stadsplan.png]
Writes assets/city/stadsplan.json in the SAME local meters as assets/street/grachtengordel_oost/scene.json
(x east, y north, origin = the Reguliersgracht), so the Wijk drops in unchanged:
  districts  [{id, name, style, poly}]           wijken (de Wijk = de 85 bestaande tegels)
  water      [{name, poly}]                      IJ, havenbekkens, Amstel, verlengde grachten, vijver
  roads      [{name, kind, width, line, bridge}]  alleen NIEUWE wegen; die van de Wijk staan in scene.json
  blocks     [{district, type, floors, poly}]    bouwblokken; kavels en gevels maakt de generator per type (stap 3)
  parks      [{name, poly}]
  buildings  [{id, name, kind, district, poly, note}]  sleutelgebouwen (museum, basis, politie, winkels, ...)
  tram       [{name, line}]
  exits      [{name, at, dir}]
  checks     rijtijden over het wegennet + de uitkomst van de zelftest
Everything is placed by hand-written rules below (verzonnen stad, Rafi 30-11-2026); nothing here is real
Amsterdam outside the Wijk. Plain Python + shapely (same as prepare_street.py), no Blender.
"""
import argparse
import heapq
import json
import math
import pathlib

from shapely import affinity
from shapely.geometry import LineString, MultiPolygon, Point, Polygon, box
from shapely.ops import unary_union

ROOT = pathlib.Path(__file__).resolve().parents[2]
WIJK = ROOT / "assets" / "street" / "grachtengordel_oost"
OUT = ROOT / "assets" / "city" / "stadsplan.json"
TILE = 100.0
CITY = box(-1000, -1000, 1000, 1000)        # 2 x 2 km (Rafi, 30-11-2026)
RING_BOX = (-950, -950, 950, 650)           # de ringweg; de haven ligt erbuiten, aan het IJ
SIDEWALK = 2.5                              # stoep tussen rijbaan en gevel
MIN_BLOCK = 600.0                           # m2; kleinere restjes worden plantsoen/plein
# km/u per wegsoort voor de rijtijden (wat een busje gemiddeld haalt, kruisingen meegerekend)
SPEED = {"ring": 60, "hoofdweg": 40, "straat": 30, "kade": 25, "wijk": 20, "snelweg": 90}
WIDTH = {"ring": 16, "hoofdweg": 12, "straat": 8, "kade": 7, "snelweg": 22}

# per wijk: bebouwingstype voor de generator (stap 3) en verdiepingen (min, max)
STYLE = {
    "wijk":      ("grachtenpand", (3, 5)),
    "stadshart": ("winkelpand_1900", (4, 6)),
    "grachten_west": ("grachtenpand", (3, 5)),
    "gordel":    ("woonblok_19e", (4, 4)),
    "tuinstad":  ("portiekblok_30", (3, 4)),
    "bedrijven": ("bedrijfshal", (1, 2)),
    "haven":     ("pakhuis_1880", (4, 6)),
}


def P(*pts):
    return Polygon(pts)


def rect(cx, cy, w, h, rot=0.0):
    return affinity.rotate(box(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2), rot, origin=(cx, cy))


def grid(area, origin, rot, dx, dy, name_x, name_y, kind="straat"):
    """Straight streets every dx (north-south) and dy (east-west) through `area`, rotated `rot` degrees."""
    out = []
    minx, miny, maxx, maxy = area.bounds
    span = max(maxx - minx, maxy - miny) * 1.6
    ox, oy = origin
    for i in range(-int(span / dx), int(span / dx) + 1):
        out.append((f"{name_x} {abs(i) + 1}", affinity.rotate(LineString([(ox + i * dx, oy - span), (ox + i * dx, oy + span)]), rot, origin=origin)))
    for j in range(-int(span / dy), int(span / dy) + 1):
        out.append((f"{name_y} {abs(j) + 1}", affinity.rotate(LineString([(ox - span, oy + j * dy), (ox + span, oy + j * dy)]), rot, origin=origin)))
    roads = []
    for name, line in out:
        part = line.intersection(area)
        for seg in getattr(part, "geoms", [part]):
            if isinstance(seg, LineString) and seg.length > 30:
                roads.append(dict(name=name, kind=kind, line=seg))
    return roads


def place(blocks, district, x, y, w, d):
    """Footprint w x d with its front (w) on the street edge of the block nearest to (x, y), sliding along that
    edge until it fits inside the block. Returns None when nothing fits (the self-test then reports it)."""
    cand = sorted((b for b in blocks if b["district"] == district), key=lambda b: b["poly"].distance(Point(x, y)))
    for b in cand[:3]:
        blk = b["poly"]
        ring = LineString(blk.exterior.coords)
        s0 = ring.project(Point(x, y))
        for step in [0, 6, -6, 12, -12, 20, -20, 30, -30, 45, -45, 60, -60, 80, -80]:
            s = (s0 + step) % ring.length
            p, q = ring.interpolate(s), ring.interpolate((s + 1) % ring.length)
            ang = math.atan2(q.y - p.y, q.x - p.x)
            for side in (1, -1):
                nx, ny = -math.sin(ang) * side, math.cos(ang) * side
                cx, cy = p.x + nx * (d / 2 + 0.3), p.y + ny * (d / 2 + 0.3)
                r = rect(cx, cy, w, d, math.degrees(ang))
                if blk.contains(r):
                    return r
    return None


def _ends(line):
    c = list(line.coords)
    for (x0, y0), (x1, y1) in ((c[1], c[0]), (c[-2], c[-1])):
        n = math.hypot(x1 - x0, y1 - y0) or 1
        yield (x1, y1), ((x1 - x0) / n, (y1 - y0) / n)


def loose_ends(roads, wijk_roads, foot, tol=1.5, water=None, squares=()):
    """Every street end that does not touch another street: new streets, and Wijk streets cut off at the Wijk edge."""
    from shapely.strtree import STRtree
    lines = [r["line"] for r in roads] + list(wijk_roads)
    tree = STRtree(lines)
    out = []
    for i, l in enumerate(lines):
        wijk_line = i >= len(roads)
        for (x, y), d in _ends(l):
            pt = Point(x, y)
            if not CITY.buffer(-1).contains(pt):
                continue                                    # exits leave the map on purpose
            if wijk_line and foot.exterior.distance(pt) > 2:
                continue                                    # dead ends inside the Wijk are the real Wijk
            if any(j != i and lines[j].distance(pt) < tol for j in tree.query(pt.buffer(tol))):
                continue
            if water is not None and water.distance(pt) < 15:
                continue                                    # a street that ends on the quay is a real Dutch dead end
            if any(sq.buffer(3).contains(pt) for sq in squares):
                continue                                    # ends on a square: open to traffic
            out.append((i, pt, d))
    return lines, out


def connect(roads, wijk_roads, foot, core, water):
    """Join loose ends: continue the street straight ahead to the first street it meets (bridges up to 50 m of water),
    else a short link to the nearest street. Returns the extra pieces."""
    extra = []
    lines, ends = loose_ends(roads, wijk_roads, foot)
    for i, pt, (dx, dy) in ends:
        others = unary_union([l for j, l in enumerate(lines) if j != i] + [e["line"] for e in extra])
        best = None
        for reach in (160,):
            ray = LineString([(pt.x + dx * 0.5, pt.y + dy * 0.5), (pt.x + dx * reach, pt.y + dy * reach)])
            hit = ray.intersection(others)
            if not hit.is_empty:
                hp = min(getattr(hit, "geoms", [hit]), key=lambda g: g.distance(pt))
                hp = hp if isinstance(hp, Point) else Point(hp.coords[0])
                seg = LineString([pt, hp])
                inside_wijk = seg.intersection(core).length
                if seg.intersection(water).length <= 50 and inside_wijk <= 100:
                    best = seg
        if best is None:
            from shapely.ops import nearest_points
            q = nearest_points(pt, others)[1]
            seg = LineString([pt, q])
            if seg.length <= 25 and not seg.intersects(water):
                best = seg
        if best is not None and best.length > 0.5:
            extra.append(dict(name="aansluiting", kind="straat", line=best))
    return extra


def trim_stubs(roads, wijk_roads, foot, water, max_stub=60):
    """A street that still ends loose just past its last crossing is cut back to that crossing (no stubby dead ends)."""
    from shapely.ops import substring
    lines, ends = loose_ends(roads, wijk_roads, foot, water=water)
    for i, pt, _ in ends:
        if i >= len(roads):
            continue
        l = roads[i]["line"]
        others = unary_union([x for j, x in enumerate(lines) if j != i])
        cuts = [l.project(g) for g in getattr(l.intersection(others), "geoms", [l.intersection(others)])
                if not g.is_empty and isinstance(g, Point)]
        at_end = l.project(pt)
        if not cuts:
            continue
        cut = max(c for c in cuts) if at_end > l.length / 2 else min(c for c in cuts)
        if abs(at_end - cut) <= max_stub:
            roads[i]["line"] = substring(l, 0, cut) if at_end > l.length / 2 else substring(l, cut, l.length)


def polys(g):
    if g.is_empty:
        return []
    if isinstance(g, Polygon):
        return [g]
    return [p for p in getattr(g, "geoms", []) if isinstance(p, Polygon)]


def wijk():
    scene = json.loads((WIJK / "scene.json").read_text(encoding="utf-8"))
    tiles = json.loads((WIJK / "tiles.json").read_text(encoding="utf-8"))
    foot = unary_union([box(int(k.split("_")[0]) * TILE, int(k.split("_")[1]) * TILE,
                            (int(k.split("_")[0]) + 1) * TILE, (int(k.split("_")[1]) + 1) * TILE) for k in tiles])
    foot = foot.buffer(0.5).buffer(-0.5)
    water = unary_union([Polygon(w[0], w[1:]) for w in scene["water"]])
    roads = [LineString(r["line"]).intersection(foot) for r in scene["roads"] if r["kind"] not in ("footway", "cycleway")]
    # the Wijk as it really is: its buildings and water, closed over the streets between them. The empty corners of
    # the 100 m tiles (no buildings) belong to the new neighbourhoods, so the city grows right up to the old houses.
    houses = unary_union([Polygon([q[:2] for q in r]).buffer(0) for b in scene["buildings"] for r in b["roof"]])
    core = unary_union([houses.buffer(14), water.buffer(3)]).buffer(30).buffer(-36).intersection(foot)
    core = unary_union([p for p in polys(core) if p.area > 5000])
    return foot, core, houses, water, [l for r in roads for l in getattr(r, "geoms", [r]) if isinstance(l, LineString) and l.length > 1]


def build():
    foot, core, houses, wijk_water, wijk_roads = wijk()
    rx0, ry0, rx1, ry1 = RING_BOX
    ring_poly = box(rx0, ry0, rx1, ry1).buffer(-60).buffer(60)       # afgeronde hoeken, straal 60 m
    inside = ring_poly.difference(foot)

    # ---------------- water
    water = []
    ij = box(-1000, 880, 1000, 1000)
    water.append(("IJ", ij))
    water.append(("Oosterdok", box(180, 700, 420, 880)))
    water.append(("Westerdok", box(-640, 720, -420, 880)))
    # Amstel noord: van de Munt (einde Wijk-water, x 0..110, y 577) recht naar het IJ, 45 m breed
    water.append(("Amstel (Rokin)", P((20, 560), (100, 560), (40, 700), (40, 880), (-5, 880), (-5, 700))))
    # Amstel zuid: vanaf de zuidpunt in de Wijk (x 443..454, y -209) naar het zuiden, 60 m breed, de stad uit
    water.append(("Amstel", P((430, -170), (480, -170), (480, -230), (545, -600), (560, -1000), (500, -1000), (485, -600))))
    # de drie grachten lopen 230 m door naar het westen en eindigen op het Museumplein / Stadsplein
    def canal(x0, y0, slope, length, w, name):
        x1, y1 = x0 - length, y0 + slope * length
        water.append((name, LineString([(x0 + 5, y0 - slope * 5), (x1, y1)]).buffer(w / 2, cap_style=2)))
        return (x1, y1)
    canal(-495, 314, 0.46, 230, 24, "Herengracht (west)")
    keiz_end = canal(-456, 68, 0.13, 250, 26, "Keizersgracht (west)")
    canal(-495, -122, 0.05, 230, 24, "Prinsengracht (west)")
    pond = affinity.scale(Point(-780, -620).buffer(1), 140, 70)
    water.append(("Parkvijver", affinity.rotate(pond, -20)))
    all_water = unary_union([w for _, w in water] + [wijk_water])

    # ---------------- districts (everything outside the Wijk, inside 2 x 2 km)
    D = {}
    D["haven"] = box(-1000, 650, 1000, 1000)
    D["park"] = P((-950, -950), (-560, -950), (-560, -330), (-950, -330))
    D["gordel"] = box(-560, -950, 430, -330).difference(D["park"])
    D["bedrijven"] = box(430, -950, 950, -300)
    D["tuinstad"] = box(430, -300, 950, 650)
    D["grachten_west"] = box(-760, -330, -300, 420)
    D["stadshart"] = box(-950, -330, -760, 650).union(box(-760, 420, 430, 650))
    land = ring_poly.union(box(-1000, 650, 1000, 1000)).intersection(CITY)
    D = {k: unary_union(polys(v.intersection(land).difference(core))) for k, v in D.items()}
    # what is left between the Wijk and the boxes goes to the neighbour it shares the longest border with
    rest = land.difference(core).difference(unary_union(list(D.values())))
    for piece in polys(rest):
        k = max((k for k in D if k != "park"), key=lambda k: piece.buffer(0.5).intersection(D[k]).area)
        D[k] = unary_union([D[k], piece.buffer(0.01)])

    # ---------------- roads
    roads = []
    def road(name, kind, pts):
        roads.append(dict(name=name, kind=kind, line=LineString(pts)))
    # ringweg (gesloten lus) en de vier uitgangen
    ring_line = LineString(list(ring_poly.exterior.coords))
    roads.append(dict(name="Ringweg", kind="ring", line=ring_line))
    road("Snelweg A-oprit", "snelweg", [(930, -930), (1000, -1000)])
    road("Polderweg", "hoofdweg", [(-950, -150), (-1000, -150)])
    road("Dijkweg", "hoofdweg", [(565, -930), (575, -1000)])
    # radialen: de Wijk aan de ring (begin op een bestaande straat aan de rand van de Wijk)
    road("Utrechtseweg", "hoofdweg", [(108, -467), (118, -950)])            # verlengde Utrechtsestraat
    road("Vijzelweg", "hoofdweg", [(-20, -440), (-40, -950)])
    road("Havenstraat", "hoofdweg", [(-150, 480), (-150, 650)])            # winkelstraat noord, naar de kade
    road("Muntkade", "hoofdweg", [(110, 580), (120, 650)])
    road("Stadsweg", "hoofdweg", [(-497, -19), (-950, 40)])                # verlengde Kerkstraat, west
    road("Amstelweg", "hoofdweg", [(330, -60), (950, -60)])                # oost, over de Amstel bij de Wijk
    road("Tuinlaan", "hoofdweg", [(460, 380), (950, 380)])
    road("Marktstraat", "hoofdweg", [(-560, -700), (430, -700)])           # dagmarkt, door de Gordel tot de Amstel
    road("Marktbrug", "hoofdweg", [(430, -700), (950, -700)])
    road("Parklaan", "hoofdweg", [(-560, -330), (-560, -950)])
    # kades langs de verlengde grachten (beide kanten) en langs de havenbekkens
    for name, x0, y0, slope, w in (("Herengracht", -495, 314, 0.46, 24), ("Keizersgracht", -456, 68, 0.13, 26),
                                   ("Prinsengracht", -495, -122, 0.05, 24)):
        for side in (1, -1):
            off = side * (w / 2 + 4)
            n = (-slope / math.hypot(1, slope), -1 / math.hypot(1, slope))   # normaal op de gracht
            road(f"{name} (west)", "kade", [(x0 + n[0] * off, y0 + n[1] * off),
                                            (x0 - 240 + n[0] * off, y0 + slope * 240 + n[1] * off)])
    road("IJkade", "kade", [(-1000, 890 - 14), (1000, 890 - 14)])
    road("Oosterdokskade", "kade", [(170, 660), (170, 870)])
    road("Westerdokskade", "kade", [(-650, 660), (-650, 870)])
    # straten per wijk
    roads += grid(D["gordel"], (0, -540), 0, 165, 78, "Gordelstraat", "Dwarsstraat")
    roads += grid(D["tuinstad"], (700, 150), 8, 115, 72, "Tuinstraat", "Plantsoenstraat")
    roads += grid(D["bedrijven"], (700, -620), 0, 210, 150, "Industrieweg", "Werfweg", kind="hoofdweg")
    roads += grid(D["stadshart"].intersection(box(-950, -330, -760, 650)), (-860, 160), -12, 95, 70,
                  "Kerkstraat-west", "Hofstraat")
    roads += grid(D["stadshart"].intersection(box(-760, 420, 430, 650)), (-150, 540), 0, 120, 90,
                  "Kalverstraat", "Nes")
    roads += grid(D["grachten_west"], (-620, 60), -7.4, 85, 400, "Museumdwarsstraat", "-", kind="straat")
    roads += grid(D["haven"].difference(box(-1000, 860, 1000, 1000)), (0, 760), 0, 260, 200,
                  "Pakhuisstraat", "Havendwarsweg")
    roads = [r for r in roads if not r["name"].startswith("- ")]
    # streets never run through water: grid streets stop at the quay; the main roads above keep their bridges
    wet = all_water.buffer(5)
    dry = []
    for r in roads:
        if r["kind"] in ("ring", "snelweg", "hoofdweg", "kade") and not r["name"][-1].isdigit():
            dry.append(r); continue
        for part in getattr(r["line"].difference(wet), "geoms", [r["line"].difference(wet)]):
            if isinstance(part, LineString) and part.length > 30:
                dry.append(dict(r, line=part))
    roads = dry
    # grensstraten: waar twee nieuwe wijken elkaar raken loopt een straat, zodat beide rasters erop aansluiten
    names = list(D)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            shared = D[a].boundary.intersection(D[b].buffer(1.0))
            for seg in getattr(shared, "geoms", [shared]):
                if not isinstance(seg, LineString) or seg.length < 40:
                    continue
                seg = seg.difference(all_water.buffer(4))
                for part in getattr(seg, "geoms", [seg]):
                    near = unary_union([r["line"] for r in roads]).buffer(6)
                    if isinstance(part, LineString) and part.length > 40 and part.difference(near).length > 0.5 * part.length:
                        roads.append(dict(name=f"Grensstraat {a}-{b}", kind="hoofdweg", line=part))
    roads += connect(roads, wijk_roads, foot, core, all_water)
    trim_stubs(roads, wijk_roads, foot, all_water)
    # pleinen (geen blokken, wel open ruimte)
    squares = [("Stadsplein", rect(-855, 255, 120, 85, -12)), ("Museumplein", rect(-745, 92, 80, 120, -8)),
               ("Gordelplein (markt)", rect(-60, -700, 140, 40)), ("Tuinstadplein", rect(700, 150, 90, 90, 8))]
    # ring/snelweg/radialen over water = brug
    for r in roads:
        r["width"] = WIDTH.get(r["kind"], 8)
        r["bridge"] = r["line"].intersects(all_water)

    # ---------------- parks
    parks = [("Stadspark", D["park"].difference(all_water)),
             ("Amstelplantsoen", rect(520, -150, 50, 120, 10).difference(all_water))]

    # ---------------- blocks: district minus streets (+ stoep), water, parks and squares
    open_space = unary_union([r["line"].buffer(r["width"] / 2 + SIDEWALK, cap_style=2) for r in roads] +
                             [all_water.buffer(6)] + [p for _, p in parks] + [s for _, s in squares] +
                             [l.buffer(3 + SIDEWALK) for l in wijk_roads] + [houses.buffer(1.5)])
    blocks = []
    for d, area in D.items():
        if d == "park":
            continue
        style, floors = STYLE[d]
        for poly in polys(area.difference(open_space)):
            poly = poly.buffer(-0.01).buffer(0.01)
            for p in polys(poly):
                if p.area >= MIN_BLOCK:
                    blocks.append(dict(district=d, type=style, floors=list(floors), poly=p))

    # ---------------- key buildings (footprints), each placed on a block edge so it fronts a street
    kx, ky = keiz_end
    B = []
    def bld(bid, name, kind, district, spec, note="", free=False):
        # spec = (x, y, along-street width, depth): placed in the nearest block of that district, front on its edge
        poly = spec if free else place(blocks, district, *spec)
        B.append(dict(id=bid, name=name, kind=kind, district=district, poly=poly, note=note, free=free))
    # museum: noordkant van de verlengde Keizersgracht, met de voorkant op het Museumplein
    bld("museum", "Museum (oude beurs, 1890)", "hoofdgebouw", "grachten_west", (-640, 108, 64, 100),
        "kelder aan de gracht, laadperron aan de achterkant, binnenplaats met glazen dak")
    # basis: GEWOON rijtjeshuis tussen de buren, aan de overkant van de gracht, zicht op de museumgevel (Rafi 30-11)
    bld("basis", "Basis van de crew", "rijtjeshuis", "grachten_west", (-640, 68, 7, 16),
        "zelfde gevelgenerator en hoogte als de buren, niets wijkt af; alleen het interieur is speelbaar")
    bld("politie_hoofd", "Hoofdbureau politie (1925)", "hoofdgebouw", "stadshart", (-860, 450, 60, 50),
        "binnenplaats met politieauto's, poort aan de Hofstraat")
    bld("politiepost", "Politiepost Gordel", "buiten", "gordel", (250, -600, 20, 14), "kleine post, jaren 90")
    bld("parkeergarage", "Parkeergarage (5 lagen)", "hoofdgebouw", "stadshart", (-880, -40, 45, 70),
        "in- en uitrit aan de Stadsweg")
    bld("tank_stad", "Tankstation (stad)", "speelbaar", "tuinstad", (890, 300, 40, 30), "aan de Ringweg")
    bld("tank_snelweg", "Tankstation (snelweg)", "speelbaar", "bedrijven", (860, -870, 60, 45),
        "bij de oprit, met vrachtwagenpomp")
    bld("autosloop", "Autosloop", "speelbaar", "bedrijven", (620, -860, 90, 70))
    bld("bouwmarkt", "Bouwmarkt", "speelbaar", "bedrijven", (820, -540, 70, 50))
    bld("warenhuis", "Warenhuis", "buiten", "stadshart", (-270, 600, 60, 40))
    bld("kleding", "Kledingwinkel", "winkel", "stadshart", (-90, 585, 14, 18))
    bld("telefoon", "Telefoonwinkel", "winkel", "stadshart", (-205, 515, 10, 16))
    bld("hotel", "Hotel", "buiten", "stadshart", (-880, 330, 40, 30))
    bld("restaurant", "Restaurant met terras", "winkel", "stadshart", (-790, 300, 16, 18))
    bld("gereedschap", "Gereedschapszaak", "winkel", "gordel", (-300, -660, 12, 16))
    bld("heler", "Pandjeshuis (de heler)", "winkel", "gordel", (180, -755, 10, 16))
    bld("kapper", "Kapper", "winkel", "gordel", (-120, -745, 8, 14))
    bld("snackbar", "Snackbar", "winkel", "gordel", (40, -665, 8, 14))
    bld("cafe_gordel", "Bruin cafe", "winkel", "gordel", (-430, -745, 9, 14))
    bld("kerk", "Kerk (herkenningspunt)", "buiten", "gordel", (-200, -860, 25, 55))
    bld("supermarkt", "Supermarkt", "winkel", "tuinstad", (780, 230, 30, 22))
    bld("school", "School", "buiten", "tuinstad", (630, 520, 50, 25))
    bld("theehuis", "Theehuis", "winkel", "park", rect(-715.4, -566.6, 16, 12, -30.2), "aan de vijver: terras tot over de waterkant", free=True)
    bld("havenkantoor", "Havenkantoor", "buiten", "haven", (-300, 790, 30, 20))
    bld("veerpont", "Veerpont", "buiten", "haven", rect(-60, 886, 16, 10), "pont over het IJ, vlucht over water", free=True)
    bld("jachthaven", "Jachthaven", "buiten", "haven", rect(600, 900, 120, 30), "steigers in het IJ, sloepen en speedboten", free=True)
    # binnen de Wijk alleen markeringen (de Wijk zelf verandert niet)
    marks = [("juwelier", "Juwelier (latere kraak)", (-150, 105)), ("cafe_wijk", "Bruin cafe", (60, -300))]

    # tramlijnen
    tram = [("Lijn 1: Stadsplein - Munt - Gordel", LineString([(-855, 255), (-760, 300), (-500, 380), (-430, 400), (60, 470),
                                                              (105, 300), (108, -467), (115, -700), (-60, -700)])),
            ("Lijn 2: Munt - veerpont", LineString([(60, 470), (110, 580), (120, 650), (-60, 650), (-60, 860)]))]
    exits = [("Snelweg (later de reis)", (1000, -1000), "zuidoost"), ("Polderweg", (-1000, -150), "west"),
             ("Dijkweg langs de Amstel", (575, -1000), "zuid"), ("Over het IJ", (0, 1000), "noord")]
    return dict(foot=foot, core=core, wijk_water=wijk_water, wijk_roads=wijk_roads, water=water, all_water=all_water,
                districts=D, roads=roads, squares=squares, parks=parks, blocks=blocks, buildings=B, marks=marks,
                tram=tram, exits=exits, ring_poly=ring_poly)


# ---------------- road graph and drive times
def drive_times(c):
    def longer(l, d=15.0):   # overshoot both ends so streets that stop short of a crossing still meet it
        (x0, y0), (x1, y1) = l.coords[0], l.coords[1]
        (x8, y8), (x9, y9) = l.coords[-2], l.coords[-1]
        a, b = math.hypot(x1 - x0, y1 - y0) or 1, math.hypot(x9 - x8, y9 - y8) or 1
        return LineString([(x0 - (x1 - x0) / a * d, y0 - (y1 - y0) / a * d)] + list(l.coords) +
                          [(x9 + (x9 - x8) / b * d, y9 + (y9 - y8) / b * d)])
    lines = [(longer(r["line"]), SPEED[r["kind"]]) for r in c["roads"]] + \
            [(longer(l), SPEED["wijk"]) for l in c["wijk_roads"]]
    noded = unary_union([l for l, _ in lines])                         # splits every line at every crossing
    speed_of = [(l.buffer(0.5), s) for l, s in lines]
    G, key = {}, (lambda p: (round(p[0], 1), round(p[1], 1)))
    for seg in getattr(noded, "geoms", [noded]):
        mid = seg.interpolate(0.5, normalized=True)
        s = max((s for b, s in speed_of if b.contains(mid)), default=SPEED["wijk"])
        a, b = key(seg.coords[0]), key(seg.coords[-1])
        t = seg.length / (s / 3.6)
        G.setdefault(a, []).append((b, t, seg.length))
        G.setdefault(b, []).append((a, t, seg.length))
    # glue loose ends (Wijk-OSM and new roads do not share nodes) to the nearest node within 12 m
    nodes = list(G)
    for n in nodes:
        if len(G[n]) == 1:
            near = min((m for m in nodes if m != n and m not in [x for x, _, _ in G[n]]),
                       key=lambda m: (m[0] - n[0]) ** 2 + (m[1] - n[1]) ** 2)
            d = math.dist(n, near)
            if d < 12:
                G[n].append((near, d / 5, d)); G[near].append((n, d / 5, d))
    # only the main network counts (loose Wijk footpaths after clipping are their own little islands)
    comp, seen = None, set()
    for n0 in G:
        if n0 in seen:
            continue
        part, stack = set(), [n0]
        while stack:
            n = stack.pop()
            if n not in part:
                part.add(n); stack += [m for m, _, _ in G[n]]
        seen |= part
        comp = part if comp is None or len(part) > len(comp) else comp

    def nearest(p):
        return min(comp, key=lambda m: (m[0] - p[0]) ** 2 + (m[1] - p[1]) ** 2)
    def route(a, b):
        a, b = nearest(a), nearest(b)
        best, q = {a: (0, 0)}, [(0, 0, a)]
        while q:
            t, dist, n = heapq.heappop(q)
            if n == b:
                return t, dist
            if t > best[n][0]:
                continue
            for m, dt, dl in G[n]:
                if m not in best or t + dt < best[m][0]:
                    best[m] = (t + dt, dist + dl)
                    heapq.heappush(q, (t + dt, dist + dl, m))
        return None, None
    return route


def check(c):
    """Zelftest: alles moet kloppen voor het plan naar Rafi gaat."""
    errs, out = [], {}
    D, W = c["districts"], c["all_water"]
    road_buf = unary_union([r["line"].buffer(r["width"] / 2) for r in c["roads"]])
    for b in c["buildings"]:
        p = b["poly"]
        if p is None:
            errs.append(f"{b['id']} past nergens in {b['district']}")
            continue
        if b["free"]:
            continue
        if not D[b["district"]].buffer(1).contains(p):
            errs.append(f"{b['id']} ligt niet in {b['district']}")
        if p.intersects(W):
            errs.append(f"{b['id']} staat in het water")
        if p.intersection(road_buf).area > 1:
            errs.append(f"{b['id']} staat op een weg")
        if p.intersects(c["core"]):
            errs.append(f"{b['id']} raakt de bestaande Wijk")
    for b in c["blocks"]:
        if b["poly"].intersection(W).area > 1:
            errs.append(f"blok in {b['district']} overlapt water")
    if not CITY.contains(unary_union([b["poly"] for b in c["blocks"]])):
        errs.append("blokken buiten 2 x 2 km")
    for d in D:
        if d != "park" and not any(b["district"] == d for b in c["blocks"]):
            errs.append(f"wijk {d} heeft geen blokken")
    _, ends = loose_ends(c["roads"], c["wijk_roads"], c["foot"], water=c["all_water"],
                          squares=[q for _, q in c["squares"]])
    for i, pt, _ in ends:
        errs.append(f"los straateinde bij ({pt.x:.0f}, {pt.y:.0f})")
    route = drive_times(c)
    museum = c["buildings"][0]["poly"].centroid.coords[0]
    pts = {b["id"]: b["poly"].centroid.coords[0] for b in c["buildings"]}
    trips = [("politie_hoofd", "museum"), ("politiepost", "museum")] + \
            [("museum", e[0]) for e in c["exits"] if e[0] != "Over het IJ"] + \
            [("museum", "veerpont"), ("basis", "museum"), ("museum", "parkeergarage"), ("museum", "tank_snelweg")]
    exit_at = {e[0]: e[1] for e in c["exits"]}
    for a, b in trips:
        t, dist = route(pts.get(a, exit_at.get(a)), pts.get(b, exit_at.get(b)))
        if t is None:
            errs.append(f"geen route van {a} naar {b}")
        else:
            out[f"{a} -> {b}"] = dict(meter=round(dist), seconden=round(t))
    return errs, out


def to_json(c, errs, times):
    def ring(p):
        return [[round(x, 2), round(y, 2)] for x, y in p.exterior.coords]
    def flat(g):
        return [ring(p) for p in polys(g)]
    return dict(
        name="havenstad", size_m=[2000, 2000], frame="zelfde lokale meters als grachtengordel_oost/scene.json",
        ring=RING_BOX, districts=[dict(id=k, poly=flat(v)) for k, v in c["districts"].items()],
        water=[dict(name=n, poly=flat(p)) for n, p in c["water"]],
        roads=[dict(name=r["name"], kind=r["kind"], width=r["width"], bridge=r["bridge"],
                    line=[[round(x, 2), round(y, 2)] for x, y in r["line"].coords]) for r in c["roads"]],
        squares=[dict(name=n, poly=ring(p)) for n, p in c["squares"]],
        parks=[dict(name=n, poly=flat(p)) for n, p in c["parks"]],
        blocks=[dict(district=b["district"], type=b["type"], floors=b["floors"], poly=ring(b["poly"])) for b in c["blocks"]],
        buildings=[dict(id=b["id"], name=b["name"], kind=b["kind"], district=b["district"], note=b["note"],
                        poly=ring(b["poly"])) for b in c["buildings"]],
        wijk_marks=[dict(id=i, name=n, at=list(p)) for i, n, p in c["marks"]],
        tram=[dict(name=n, line=[[round(x, 1), round(y, 1)] for x, y in l.coords]) for n, l in c["tram"]],
        exits=[dict(name=n, at=list(p), dir=d) for n, p, d in c["exits"]],
        checks=dict(errors=errs, drive_times=times))


def draw(c, times, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Polygon as MPoly
    col = {"stadshart": "#e8c9a6", "grachten_west": "#e4b98f", "gordel": "#d9a184", "tuinstad": "#c98b6b",
           "bedrijven": "#b9b4ad", "haven": "#a9a29a", "wijk": "#d7b48c"}
    fig, ax = plt.subplots(figsize=(14, 14))
    ax.set_facecolor("#efece4")
    def fill(g, **kw):
        for p in polys(g):
            ax.add_patch(MPoly(list(p.exterior.coords), closed=True, **kw))
            for h in p.interiors:
                ax.add_patch(MPoly(list(h.coords), closed=True, fc="#efece4", ec="none"))
    for n, p in c["parks"]:
        fill(p, fc="#b7d3a0", ec="none")
    fill(c["core"], fc="#e9ddc8", ec="#8a6b4a", lw=1.2, ls="--")
    scene = json.loads((WIJK / "scene.json").read_text(encoding="utf-8"))
    for b in scene["buildings"]:
        for r in b["roof"][:1]:
            ax.add_patch(MPoly([q[:2] for q in r], closed=True, fc=col["wijk"], ec="none"))
    for b in c["blocks"]:
        fill(b["poly"], fc=col[b["district"]], ec="#7a6a5a", lw=0.3)
    for n, p in c["squares"]:
        fill(p, fc="#ddd6c8", ec="#9a8f80", lw=0.5)
    fill(c["all_water"], fc="#9cc3dd", ec="none")
    for l in c["wijk_roads"]:
        ax.plot(*l.xy, color="#ffffff", lw=1.2, solid_capstyle="round", zorder=2)
    for r in c["roads"]:
        w = {"ring": 4.5, "snelweg": 6, "hoofdweg": 3, "straat": 1.8, "kade": 1.5}[r["kind"]]
        ax.plot(*r["line"].xy, color="#f7f3ea" if r["kind"] != "ring" else "#f3d36b", lw=w, zorder=3,
                solid_capstyle="round")
        if r["kind"] in ("ring", "snelweg"):
            ax.plot(*r["line"].xy, color="#8a7a50", lw=w + 1.2, zorder=2.9, solid_capstyle="round")
    for n, l in c["tram"]:
        ax.plot(*l.xy, color="#c0392b", lw=1.2, ls=(0, (4, 2)), zorder=4)
    key_col = {"hoofdgebouw": "#7b2d8b", "rijtjeshuis": "#7b2d8b", "speelbaar": "#1f5fa8", "winkel": "#1f8a5a", "buiten": "#555555"}
    legend = []
    for i, b in enumerate(c["buildings"], 1):
        fill(b["poly"], fc=key_col[b["kind"]], ec="black", lw=0.6, zorder=5)
        x, y = b["poly"].centroid.coords[0]
        ax.text(x + 14, y + 10, str(i), fontsize=9, fontweight="bold", zorder=6,
                bbox=dict(boxstyle="round,pad=0.15", fc="white", ec=key_col[b["kind"]], lw=0.8))
        legend.append(f"{i:>2}  {b['name']}")
    for i, (bid, name, (x, y)) in enumerate(c["marks"], len(c["buildings"]) + 1):
        ax.plot(x, y, "o", ms=7, mfc="#1f8a5a", mec="black", zorder=5)
        ax.text(x + 14, y + 10, str(i), fontsize=9, fontweight="bold", zorder=6,
                bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="#1f8a5a", lw=0.8))
        legend.append(f"{i:>2}  {name} (in de Wijk)")
    labels = {"Haven": (-880, 700), "Stadshart": (-930, -280), "Grachten-west": (-740, -300), "De Wijk (bestaat al)": (-300, -40),
              "De Gordel": (-520, -540), "Tuinstad": (600, 600), "Bedrijventerrein": (600, -400), "Stadspark": (-930, -880),
              "IJ": (-960, 930), "Amstel": (560, -480), "Ringweg": (-940, 600)}
    for t, (x, y) in labels.items():
        ax.text(x, y, t, fontsize=15 if t not in ("Amstel", "Ringweg", "IJ") else 11, fontweight="bold",
                color="#2b2b2b" if t not in ("Amstel", "IJ") else "#1d5a87", zorder=7, alpha=0.85)
    for n, (x, y), d in c["exits"]:
        dx, dy = {"zuidoost": (1, -1), "west": (-1, 0), "zuid": (0, -1), "noord": (0, 1)}[d]
        ax.annotate("", xy=(x, y), xytext=(x - dx * 70, y - dy * 70), zorder=8,
                    arrowprops=dict(arrowstyle="-|>", lw=2.2, color="#c0392b"))
    ax.text(-990, -985, "Uitgangen (rode pijlen): snelweg, polderweg, dijkweg langs de Amstel, over het IJ",
            fontsize=10, color="#c0392b")
    ax.plot([700, 900], [-985, -985], color="black", lw=3)
    ax.text(700, -975, "200 m", fontsize=10)
    ax.set_xlim(-1000, 1000); ax.set_ylim(-1000, 1000); ax.set_aspect("equal"); ax.set_xticks([]); ax.set_yticks([])
    ax.set_title("Havenstad: stadsplan stap 1 (2 x 2 km, noorden boven)", fontsize=17, fontweight="bold")
    fig.text(0.915, 0.88, "Gebouwen\n\n" + "\n".join(legend) +
             "\n\nKleuren nummers\npaars: hoofdgebouw\nblauw: speelbaar\ngroen: winkel/cafe\ngrijs: alleen buitenkant"
             "\n\nRood gestippeld: tram\nGeel: ringweg",
             fontsize=10, va="top", family="monospace")
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=110, bbox_inches="tight")
    # close-up of museum, base and canal for the 'tegenover' check
    for t in fig.texts:
        t.set_visible(False)
    for t in ax.texts:
        t.set_clip_on(True)
        if t.get_text() in labels or t.get_text().startswith("Uitgangen") or t.get_text() == "200 m":
            t.set_visible(False)
    ax.set_xlim(-800, -440); ax.set_ylim(-60, 300)
    ax.set_title("Uitsnede 360 x 360 m: museum (1) aan de gracht, basis (2) als gewoon rijtjeshuis aan de overkant",
                 fontsize=14)
    fig.savefig(path.with_name(path.stem + "_museum.png"), dpi=80)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--png", default=str(ROOT / "media" / "stad" / "stadsplan.png"))
    a = ap.parse_args()
    c = build()
    errs, times = check(c)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(to_json(c, errs, times), ensure_ascii=False), encoding="utf-8")
    draw(c, times, pathlib.Path(a.png))
    print(f"{len(c['blocks'])} blokken, {len(c['roads'])} wegen, {len(c['buildings'])} sleutelgebouwen")
    for k, v in times.items():
        print(f"  {k}: {v['meter']} m, {v['seconden']} s")
    for e in errs:
        print("FOUT:", e)
    raise SystemExit(1 if errs else 0)


if __name__ == "__main__":
    main()
