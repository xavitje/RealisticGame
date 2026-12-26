"""26-12 (Rafi, speeltest: "de auto's staan gewoon op de weg, ze moeten echt aan de rand staan"): plan_life.py put the parked cars
0.95 m inside the road's edge, metres away from the water. Every parked car of the Wijk moves to the quay's edge, its side
0.7 m from the water, in the gap between the trees (a bike may lean on a tree: 1.1 m round it stays free); a car that finds no
gap within 9 m goes. The bays of the new car park (tools/buildings/kade.py --export) are filled for two thirds.

  python tools/life/park_edge.py      -> assets/life/<area>/park_edge.json (tools/unreal/park_edge.py puts it in the Wereld)
"""
import json
import math
import pathlib
import random

from shapely.affinity import rotate, translate
from shapely.geometry import LineString, Point, box
from shapely.ops import nearest_points, unary_union
from shapely.strtree import STRtree

from plan_life import CARS, CAR_LEN, poly

ROOT = pathlib.Path(__file__).resolve().parents[2]
AREA = "grachtengordel_oost"
HALF, EDGE = 0.95, 0.7                      # half a car's width; from its side to the water
KADE = box(348, -108, 422, -20)             # the car park: loose cars there go (tools/buildings/kade.py)


def footprint(car, x, y, yaw):
    h = CAR_LEN[car] / 2
    return translate(rotate(box(-h, -HALF, h, HALF), yaw, origin=(0, 0)), x, y)


def main():
    s = json.loads((ROOT / "assets/street" / AREA / "scene.json").read_text(encoding="utf-8"))
    d = ROOT / "assets/life" / AREA
    parked = json.loads((d / "life.json").read_text(encoding="utf-8"))["parked"]
    lanes = json.loads((d / "lanes.json").read_text())["lanes"]
    walk = unary_union([LineString(l["pts"] + l["pts"][:1]) for l in lanes])
    water = unary_union([poly(w) for w in s["water"]])
    edge = water.boundary
    trees = [Point(p[:2]).buffer(1.1) for p in s["trees"] + s["added"]["trees"]]
    posts = [Point(p[:2]).buffer(0.3) for p in s["lamps"] + s["bollards"] + s["added"]["lamps"] + s["added"]["posts"]]
    houses = [poly([[p[:2] for p in f]]) for b in s["buildings"] for f in (b.get("roof") or []) if len(f) > 2]
    fixed = trees + posts + houses
    tree = STRtree(fixed)
    # bridges: no parking on or right beside one (a car's nose would stand in the crossing)
    over = unary_union([LineString(r["line"]).buffer(r.get("width", 6) / 2 + 2.0) for r in s["roads"]
                        if len(r["line"]) > 1 and LineString(r["line"]).intersects(water.buffer(-1.0))])
    placed, out, moved = [], [], []
    for c in parked:
        best = None
        here = Point(c["x"], c["y"])
        if not KADE.contains(here):
            on = nearest_points(edge, here)[0]
            if on.distance(here) < 14.0:
                line = min(getattr(edge, "geoms", [edge]), key=lambda g: g.distance(on))
                k0 = line.project(on)
                for step in sorted((i * 0.5 for i in range(-18, 19)), key=abs):
                    a, b = line.interpolate(k0 + step - 1.5), line.interpolate(k0 + step + 1.5)
                    if a.distance(b) < 2.9:                          # a corner of the quay
                        continue
                    yaw = math.atan2(b.y - a.y, b.x - a.x)
                    m = line.interpolate(k0 + step)
                    for sg in (1, -1):
                        x, y = m.x - sg * math.sin(yaw) * (HALF + EDGE), m.y + sg * math.cos(yaw) * (HALF + EDGE)
                        if water.contains(Point(x, y)):
                            continue
                        deg = math.degrees(yaw)
                        if math.cos(math.radians(deg - c["yaw"])) < 0:
                            deg += 180.0                             # it keeps looking the way it did
                        fp = footprint(c["car"], x, y, deg)
                        if fp.distance(water) < EDGE - 0.35 or fp.intersects(over) or fp.distance(walk) < 0.5 or KADE.intersects(fp):
                            continue
                        if any(fp.intersects(fixed[i]) for i in tree.query(fp)) or any(fp.distance(q) < 0.9 for q in placed):
                            continue
                        best = (x, y, deg, fp)
                    if best:
                        break
        if best:
            placed.append(best[3])
            moved.append(math.dist((c["x"], c["y"]), best[:2]))
        out.append(dict(x=c["x"], y=c["y"], to=[round(v, 3) for v in best[:3]] if best else None))
    assert not any(a.intersects(b) for i, a in enumerate(placed) for b in placed[i + 1:]), "parked cars overlap"
    rng = random.Random(2612)
    bays = []
    for b in json.loads((ROOT / "unreal/export/kade/kade.json").read_text(encoding="utf-8"))["bays"]:
        if rng.random() < (0.3 if b["wide"] else 0.66):
            car = rng.choice([c for c in CARS if CAR_LEN[c] < 5.05])       # the van sticks out of a 5 m bay
            yaw = b["yaw"] + (180.0 if rng.random() < 0.25 else 0.0) + rng.uniform(-1.2, 1.2)
            bays.append(dict(car=car, x=b["pos"][0], y=b["pos"][1], z=b["pos"][2], yaw=round(yaw, 1), paint=rng.randrange(8)))
    (d / "park_edge.json").write_text(json.dumps(dict(cars=out, bays=bays)), encoding="utf-8")
    print(f"{len(moved)} of {len(out)} cars to the quay's edge (mean {sum(moved) / len(moved):.1f} m), {len(out) - len(moved)} go, {len(bays)} in the car park")
    return s, water, trees, placed


def picture(s, water, trees, placed, at=(-11, 70), r=90):
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (1200, 1200), (200, 195, 185))
    dr = ImageDraw.Draw(im)
    T = lambda p: ((p[0] - at[0] + r) / (2 * r) * 1200, (at[1] + r - p[1]) / (2 * r) * 1200)  # noqa: E731
    for g in getattr(water, "geoms", [water]):
        dr.polygon([T(p) for p in g.exterior.coords], fill=(90, 130, 170))
        for h in g.interiors:
            dr.polygon([T(p) for p in h.coords], fill=(200, 195, 185))
    for b in s["buildings"]:
        for f in b.get("roof") or []:
            if len(f) > 2:
                dr.polygon([T(p) for p in f], fill=(150, 80, 60))
    for g, col in [(t, (60, 140, 60)) for t in trees] + [(p, (20, 20, 20)) for p in placed]:
        dr.polygon([T(p) for p in g.exterior.coords], fill=col)
    im.save(ROOT / "renders" / "park_edge.png")


if __name__ == "__main__":
    picture(*main())
