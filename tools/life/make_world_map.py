"""Stap 19 (Rafi via the plan: "de kaart toont alleen de oude Wijk"): one map of the whole Wereld, city, harbour,
polder and sea, in the tactical style Rafi picked on 1-12 (tools/life/map_styles.py tactisch), with street names.
Drawn from the data the Wereld is built from, in the Wijk's scene metres (x east, y north; Unreal X = x*100,
Y = -y*100): assets/city/stadsplan_v2.json (sea, coast, piers, water, roads, squares, parks, blocks, buildings,
polder edge and ditches) and assets/street/grachtengordel_oost/scene.json (the Wijk in full detail).

  python tools/life/make_world_map.py   -> assets/props/map/wereld_map.png + wereld_map.json (bounds in scene metres)
Then: python tools/unreal/run_ue.py wereld_map "Kaart" "importeren" --cmd tools/unreal/import_map.py  (LAB_MAP_NAME=wereld_map)
"""
import json
import math
import pathlib

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from road_net import OWN_BRIDGES, built_roads
from shapely.geometry import LineString

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "assets" / "props" / "map"
PLAN = json.loads((ROOT / "assets" / "city" / "stadsplan_v2.json").read_text(encoding="utf-8"))
SC = json.loads((ROOT / "assets" / "street" / "grachtengordel_oost" / "scene.json").read_text(encoding="utf-8"))
PX = 8192
# the square: the plan's bounds with the sea and the polder edge round it
X0, X1, Y0, Y1 = -2600.0, 3600.0, -2400.0, 2300.0
SIZE = max(X1 - X0, Y1 - Y0)
LEFT, TOP = (X0 + X1) / 2 - SIZE / 2, (Y0 + Y1) / 2 + SIZE / 2
K = PX / SIZE                                   # pixels per metre

# tactisch (map_styles.py): dark, one accent colour on the water's edge
COL = dict(bg=(16, 20, 24), land=(30, 35, 40), field=(28, 38, 34), side=(44, 50, 56), road=(78, 86, 94),
           main=(96, 104, 112), water=(18, 44, 58), edge=(60, 130, 160), build=(52, 58, 66), build_edge=(84, 92, 102),
           park=(32, 50, 40), tree=(46, 74, 52), grid=(36, 44, 52))


def px(p):
    return ((p[0] - LEFT) * K, (TOP - p[1]) * K)


def rings(poly):
    """[outer, hole, ...] or a flat ring."""
    return poly if poly and isinstance(poly[0][0], (list, tuple)) else [poly]


def font(name, size):
    for n in (name, "arial.ttf"):
        try:
            return ImageFont.truetype(n, size)
        except OSError:
            pass
    return ImageFont.load_default()


def layer(draw_fn):
    m = Image.new("L", (PX, PX), 0)
    draw_fn(ImageDraw.Draw(m))
    return m


def polys(d, items, key="poly"):
    for it in items:
        poly = it[key] if isinstance(it, dict) else it
        r = rings(poly)
        if len(r[0]) > 2:
            d.polygon([px(p) for p in r[0]], fill=255)
            for hole in r[1:]:
                if len(hole) > 2:
                    d.polygon([px(p) for p in hole], fill=0)


def lines(d, items, width_m, minimum=2):
    for it in items:
        w = max(minimum, int((it.get("width") or width_m) * K))
        d.line([px(p) for p in it["line"]], fill=255, width=w, joint="curve")


img = Image.new("RGB", (PX, PX), COL["bg"])
LAND = layer(lambda d: d.rectangle([0, 0, PX, PX], fill=255))
SEA = layer(lambda d: polys(d, PLAN["sea"], None) if False else [d.polygon([px(p) for p in rings(s)[0]], fill=255) for s in PLAN["sea"]])
FIELDS = layer(lambda d: polys(d, [r for r in PLAN["rand"] if r["kind"] in ("volkstuin", "sportpark", "kassen", "boerderij", "strand")]))
PARKS = layer(lambda d: polys(d, PLAN["parks"]))
SQUARES = layer(lambda d: polys(d, PLAN["squares"]))
WATER = layer(lambda d: (polys(d, PLAN["water"]), polys(d, SC["water"], None) if False else [d.polygon([px(p) for p in rings(w)[0]], fill=255) for w in SC["water"]],
                         [d.line([px(p) for p in dl], fill=255, width=max(2, int(3 * K))) for dl in PLAN["ditches"]]))
PIERS = layer(lambda d: [d.polygon([px(p) for p in rings(s)[0]], fill=255) for s in PLAN["piers"]])
WIJK_LAND = layer(lambda d: polys(d, SC["land"]))      # its holes are the canals between the streets
SIDE = layer(lambda d: [d.polygon([px(p) for p in rings(s)[0]], fill=255) for s in SC["sidewalks"]])
MAIN = {"ring", "snelweg", "hoofdweg", "provinciaal", "afrit"}
# only what is really built (26-12: the map showed a bridge where the game has water): road_net.py cuts every road at open water
BUILT = [dict(r, line=list(g.coords)) for r, gs in built_roads()[0] for g in gs] + OWN_BRIDGES
ROAD = layer(lambda d: lines(d, [r for r in BUILT if r.get("kind") not in MAIN], 5.0))
ROAD_MAIN = layer(lambda d: lines(d, [r for r in BUILT if r.get("kind") in MAIN], 10.0, 3))
# the car park on the quay (tools/buildings/kade.py): its frame, x to the water, y north along the quay
_c, _s = math.cos(math.radians(16.7)), math.sin(math.radians(16.7))
KADE = [(353 + x * _c - y * _s, -28 + x * _s + y * _c) for x, y in ((5.5, -8.5), (34.2, -8.5), (34.2, -70.5), (5.5, -70.5))]


def build_layer(d):
    polys(d, PLAN["blocks"])
    polys(d, PLAN["buildings"])
    for b in SC["buildings"]:
        for face in b.get("roof") or []:
            if len(face) > 2:
                d.polygon([px(p[:2]) for p in face], fill=255)


BUILD = layer(build_layer)


def paint(m, rgb):
    img.paste(rgb, (0, 0), m)


paint(LAND, COL["land"])
paint(FIELDS, COL["field"])
paint(PARKS, COL["park"])
paint(SQUARES, COL["side"])
paint(SEA, COL["water"])
paint(WATER, COL["water"])
paint(PIERS, COL["side"])
paint(WIJK_LAND, COL["land"])
paint(SIDE, COL["side"])
wet = Image.composite(SEA, WATER, SEA)
paint(wet.filter(ImageFilter.FIND_EDGES), COL["edge"])
paint(ROAD, COL["road"])
paint(layer(lambda d: d.polygon([px(p) for p in KADE], fill=255)), COL["side"])
paint(ROAD_MAIN, COL["main"])
paint(BUILD, COL["build"])
paint(BUILD.filter(ImageFilter.FIND_EDGES), COL["build_edge"])
d = ImageDraw.Draw(img)
r = max(1, int(1.6 * K))
for t in SC["trees"] + SC.get("added", {}).get("trees", []):
    x, y = px(t[:2])
    d.ellipse([x - r, y - r, x + r, y + r], fill=COL["tree"])
# a faint 250 m grid
for i in range(-3000, 4000, 250):
    x, _ = px((i, 0))
    _, y = px((0, i))
    d.line([(x, 0), (x, PX)], fill=COL["grid"], width=1)
    d.line([(0, y), (PX, y)], fill=COL["grid"], width=1)


def along(line):
    """The middle and direction (degrees, never upside down) of a line's longest straight piece, and that piece's length.
    26-12: the piece at half length could be a short kink: PRINSENGRACHT stood across the blocks."""
    c = list(LineString(line).simplify(3.0).coords)
    a, b = max(zip(c, c[1:]), key=lambda s: math.dist(*s))
    ang = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
    return ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), ((ang + 90) % 180) - 90, math.dist(a, b)


TAKEN = []                                    # boxes of the labels so far: later ones that would overlap are skipped


def label(text, at, ang, f, fill, stroke, sw, nudge=False, alpha=255, reserve=True):
    tw = int(ImageDraw.Draw(img).textlength(text, font=f)) + 2 * sw + 6
    th = f.size + 2 * sw + 8
    lab = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
    ImageDraw.Draw(lab).text((sw + 3, sw + 2), text, font=f, fill=fill + (alpha,), stroke_width=sw, stroke_fill=stroke + (alpha,))
    if ang:
        lab = lab.rotate(ang, expand=True, resample=Image.BICUBIC)
    x, y = px(at)
    for _ in range(6 if nudge else 1):
        box = (x - lab.width / 2, y - lab.height / 2, x + lab.width / 2, y + lab.height / 2)
        if not any(box[0] < b[2] and b[0] < box[2] and box[1] < b[3] and b[1] < box[3] for b in TAKEN):
            break
        y += lab.height * 0.9                      # area names step down until free
    else:
        if not nudge:
            return
    if reserve:
        TAKEN.append(box)
    img.paste(lab, (int(x - lab.width / 2), int(y - lab.height / 2)), lab)


def centroid(poly):
    ring = rings(poly)[0]
    return (sum(p[0] for p in ring) / len(ring), sum(p[1] for p in ring) / len(ring))


# area names, big enough to read on the whole-map view
area = font("arialbd.ttf", 22)    # really small (14-12, 2nd round: at 60 they still covered half the minimap)
water_name = font("arialbi.ttf", 22)
for w in PLAN["water"]:
    if w["name"] in ("Voorhaven", "Westerhaven", "Oosterhaven", "Jachthaven", "Amstel", "Parkvijver"):
        label(w["name"].upper(), centroid(w["poly"]), 0, water_name, (90, 160, 190), (10, 24, 32), 0, alpha=130, reserve=False)
for p in PLAN["parks"]:
    if p["name"] in ("Stadspark",):
        label(p["name"].upper(), centroid(p["poly"]), 0, water_name, (110, 150, 115), (12, 20, 14), 0, alpha=130, reserve=False)
NAMES = dict(park="", gordel="GRACHTENGORDEL", bedrijven="BEDRIJVEN", tuinstad="TUINSTAD", grachten_west="GRACHTEN WEST",
             oude_stad="OUDE STAD", stadshart="STADSHART", haven="HAVEN", nieuwbouw="NIEUWBOUW")
for dist in PLAN["districts"]:
    n = NAMES.get(dist["id"], dist["id"].upper())
    if n:
        label(n, centroid(dist["poly"]), 0, area, (120, 132, 144), (14, 16, 20), 0, nudge=True, alpha=90, reserve=False)
label("ZEE", (400.0, 1900.0), 0, area, (70, 130, 160), (10, 24, 32), 0, alpha=110, reserve=False)
label("POLDER", (-1600.0, -1700.0), 0, area, (110, 140, 115), (12, 20, 14), 0, alpha=110, reserve=False)
for b in PLAN["buildings"]:                    # key buildings (museum, police, ...) small, for orientation
    if b.get("kind") in ("museum", "politie", "basis", "station", "kerk"):
        label(b["name"].split(" (")[0].upper(), centroid(b["poly"]), 0, font("arialbd.ttf", 30), (230, 190, 90), (14, 12, 8), 3)

# street names: once per name, at the middle of its longest straight piece, along the street (as tactisch: upper case)
longest = {}
for road in BUILT:
    n = road.get("name")
    if not n or n.lower().startswith(("afrit", "rondom")):
        continue
    n = n.split(" (")[0]                          # "Ringweg A10-achtig (2x2)" -> "Ringweg A10-achtig"
    at, ang, L = along(road["line"])
    if L > longest.get(n, (0,))[0]:
        longest[n] = (L, at, ang)
street = font("arialbd.ttf", 26)
for n, (L, at, ang) in longest.items():
    if L * K > 2.2 * street.getlength(n.upper()) * 0.5:       # only where the street is long enough to carry it
        label(n.upper(), at, ang, street, (190, 200, 210), (12, 14, 16), 3)


OUT.mkdir(parents=True, exist_ok=True)
img.save(OUT / "wereld_map.png", optimize=True)
info = dict(area="wereld", px=PX, left_m=LEFT, top_m=TOP, size_m=SIZE)
(OUT / "wereld_map.json").write_text(json.dumps(info, indent=1))
img.resize((1024, 1024), Image.LANCZOS).save(ROOT / "renders" / "kraak" / "stap19_wereldkaart_overzicht.jpg", quality=88)
print("[map]", info, len(longest), "street names")
