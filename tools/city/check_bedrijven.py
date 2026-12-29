"""Overlap check of the bedrijventerrein (Rafi 08-12: "het lijkt alsof er een paar gebouwen in elkaar zitten").

Compares the real hall footprints (assets/street/stad2/hall_footprints.json, from tools/district/hall_footprints.py)
with each other, with the other buildings on the bedrijven tiles (scene.json), with the own models on their v2 plot
(autosloop, tank_snelweg), and with roads (line buffered by half its
width) and water. Prints every pair overlapping more than TOL m and writes assets/street/stad2/bedrijven_check.json.

Run: python tools/city/check_bedrijven.py
"""
import json
import pathlib

from shapely.geometry import LineString, Polygon
from shapely.ops import unary_union

ROOT = pathlib.Path(__file__).resolve().parents[2]
D = ROOT / "assets" / "street" / "stad2"
TOL = 0.2          # m: deeper than this counts as "in elkaar"


def depth(a, b):
    """How far two shapes run into each other: the width of their intersection's thinnest side (0: none)."""
    i = a.intersection(b)
    if i.is_empty or i.area < 1e-6:
        return 0.0
    r = i.minimum_rotated_rectangle
    xy = list(r.exterior.coords)
    sides = [((xy[k][0] - xy[k + 1][0]) ** 2 + (xy[k][1] - xy[k + 1][1]) ** 2) ** 0.5 for k in range(2)]
    return min(sides) if len(xy) > 3 else 0.0


sq = Polygon([(0, 0), (1, 0), (1, 1), (0, 1)])
assert abs(depth(sq, Polygon([(0.7, 0), (2, 0), (2, 1), (0.7, 1)])) - 0.3) < 1e-6 and depth(sq, Polygon([(2, 0), (3, 0), (3, 1)])) == 0

fp = json.loads((D / "hall_footprints.json").read_text(encoding="utf-8"))
scene = json.loads((D / "scene.json").read_text(encoding="utf-8"))
halls = {k: Polygon(v["hull"]) for k, v in fp.items()}
area = unary_union(list(halls.values())).buffer(150)
others = {}
for b in scene["buildings"]:
    if b["id"] in halls or not b.get("roof"):
        continue
    p = Polygon([q[:2] for q in b["roof"][0]]).buffer(0)
    if p.intersects(area):
        others[b["id"]] = p
for nm, f in (("v2", "stadsplan_v2.json"),):     # wereld_stad2 moves them there (MOVED)
    plan = json.loads((ROOT / "assets" / "city" / f).read_text(encoding="utf-8"))
    for b in plan["buildings"]:
        if b["id"] in ("autosloop", "tank_snelweg"):
            others[f"{b['id']} ({nm}-perceel)"] = Polygon(b["poly"]).buffer(0)
plan = json.loads((ROOT / "assets" / "city" / "stadsplan_v2.json").read_text(encoding="utf-8"))
roads = [(f'{r["kind"]} {r["name"]}', LineString(r["line"]).buffer(r.get("width", 8) / 2.0, cap_style=2))
         for r in plan["roads"] if LineString(r["line"]).intersects(area)]
roads += [("sloot", LineString(d).buffer(1.5)) for d in plan["ditches"] if LineString(d).intersects(area)]
water = unary_union([Polygon(w["poly"][0]).buffer(0) for w in plan["water"]]).intersection(area)
found = []
ids = sorted(halls)
for i, a in enumerate(ids):
    for b in ids[i + 1:]:
        d = depth(halls[a], halls[b])
        if d > TOL:
            found.append(dict(a=a, b=b, kind="hal-hal", depth=round(d, 2), tile=fp[a]["tile"]))
    for b, p in others.items():
        d = depth(halls[a], p)
        if d > TOL:
            found.append(dict(a=a, b=b, kind="hal-gebouw", depth=round(d, 2), tile=fp[a]["tile"]))
    for n, p in roads:
        d = depth(halls[a], p)
        if d > TOL:
            found.append(dict(a=a, b=n, kind="hal-weg/kade", depth=round(d, 2), tile=fp[a]["tile"]))
    d = depth(halls[a], water)
    if d > TOL:
        found.append(dict(a=a, b="water", kind="hal-water", depth=round(d, 2), tile=fp[a]["tile"]))
# the own models against the other buildings too (they never moved with plan v2)
for own in [k for k in others if "perceel" in k]:
    for b, p in list(others.items()):
        if "perceel" not in b and depth(others[own], p) > TOL:
            found.append(dict(a=own, b=b, kind="eigen-gebouw", depth=round(depth(others[own], p), 2), tile=""))
for f in found:
    print(f"{f['kind']:12s} {f['a']:28s} x {f['b']:32s} {f['depth']:6.2f} m  {f['tile']}")
print(f"{len(found)} overlaps ({len(halls)} halls, {len(others)} other buildings, {len(roads)} roads)")
(D / "bedrijven_check.json").write_text(json.dumps(found, indent=1), encoding="utf-8")
