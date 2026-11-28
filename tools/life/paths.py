"""Niveau 8 (leven): walking lanes for pedestrians, from the sidewalks of the district (assets/street/<area>/scene.json).

A lane is a closed loop around a block, KERB_OUT m into the street from the kerb. The pavement strips in the data are
only ~1.5 m wide and full of stoops and parked bikes; on the canals people walk in the street along the kerb, so that
is where the lanes go (one lane per block, so walkers never meet head-on on a lane).
Closed loops make the walk cycle seamless (each person walks one lap and the lap repeats forever in Sequencer).
Writes assets/life/<area>/lanes.json (scene metres, z added later by a line trace in Unreal) and a check image.

  python tools/life/paths.py [--area grachtengordel_oost]
"""
import argparse
import json
import pathlib

from PIL import Image, ImageDraw
from shapely.geometry import LineString, Polygon
from shapely.ops import unary_union

ROOT = pathlib.Path(__file__).resolve().parents[2]
KERB_OUT = 0.9         # m from the kerb into the street (shoulder 0.25 m + clearance from kerb, lamp posts)
MIN_LAP = 40.0          # m: shorter loops (around a lamp post island) look like people walking in circles
STEP = 1.0              # m between lane points


def poly(rings):
    p = Polygon(rings[0], [r for r in rings[1:] if len(r) >= 3])
    return p if p.is_valid else p.buffer(0)


def footprint(b):
    faces = [Polygon([p[:2] for p in f]) for f in b["roof"] if len(f) >= 3]
    return unary_union([f.buffer(0) for f in faces if f.buffer(0).area > 0.01])


def walkable(s):
    """Pavement and quay where people walk: blocks minus buildings, within reach of a street or the water."""
    walk = unary_union([poly(r) for r in s["sidewalks"]])
    houses = unary_union([footprint(b) for b in s["buildings"] if b["roof"]]).buffer(0.3)
    water = unary_union([poly(w) for w in s["water"]])
    near = unary_union([LineString(r["line"]).buffer(r["width"] / 2 + 6.0) for r in s["roads"] if len(r["line"]) > 1]
                       + [water.buffer(9.0)])
    return walk.intersection(near).difference(houses).difference(water.buffer(0.3))


def loops(geom):
    for g in getattr(geom, "geoms", [geom]):
        if g.is_empty:
            continue
        for ring in [g.exterior]:   # holes are back gardens
            if ring.length >= MIN_LAP:
                n = int(ring.length // STEP)
                yield [list(ring.interpolate(i * ring.length / n).coords[0]) for i in range(n)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--area", default="grachtengordel_oost")
    a = ap.parse_args()
    s = json.loads((ROOT / "assets" / "street" / a.area / "scene.json").read_text(encoding="utf-8"))
    # the "sidewalk" polygons are whole blocks (land minus roads): take out the buildings (union of their roof faces
    # seen from above) and keep only the strip along streets and quays, so nobody walks through back gardens
    walk = walkable(s)
    water = unary_union([poly(w) for w in s["water"]])
    lanes = []
    for pts in loops(walk.buffer(KERB_OUT, join_style=1)):
        ring = Polygon(pts)
        if ring.exterior.intersects(water.buffer(0.5)):   # a lane must not dip into a canal (block next to a bridge)
            continue
        lanes.append(dict(inset=-KERB_OUT, length=round(len(pts) * STEP, 1), pts=[[round(x, 2), round(y, 2)] for x, y in pts]))
    total = sum(l["length"] for l in lanes)
    out = ROOT / "assets" / "life" / a.area
    out.mkdir(parents=True, exist_ok=True)
    (out / "lanes.json").write_text(json.dumps(dict(area=a.area, step=STEP, lanes=lanes)), encoding="utf-8")

    # check image: sidewalks grey, lanes red, 1 px = 0.5 m
    xs = [p[0] for l in lanes for p in l["pts"]]
    ys = [p[1] for l in lanes for p in l["pts"]]
    x0, y0, sc = min(xs) - 10, max(ys) + 10, 2.0
    im = Image.new("RGB", (int((max(xs) - x0 + 10) * sc), int((y0 - min(ys) + 10) * sc)), "white")
    dr = ImageDraw.Draw(im)
    tr = lambda p: ((p[0] - x0) * sc, (y0 - p[1]) * sc)
    for g in getattr(walk, "geoms", [walk]):
        dr.polygon([tr(p) for p in g.exterior.coords], fill=(205, 205, 205))
        for r in g.interiors:
            dr.polygon([tr(p) for p in r.coords], fill="white")
    for l in lanes:
        dr.line([tr(p) for p in l["pts"] + l["pts"][:1]], fill=(200, 0, 0) if l["inset"] < 1 else (0, 90, 200), width=1)
    im.save(out / "lanes_check.png")
    print(f"{len(lanes)} lanes, {total / 1000:.1f} km, walkable {walk.area:.0f} m2 -> {out}")
    assert lanes and total > 5000, "too few lanes: sidewalks missing?"


if __name__ == "__main__":
    main()
