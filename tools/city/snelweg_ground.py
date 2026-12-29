"""Stadsaudit 09-12: where Snelweg A crosses a city tile (ring, bedrijven), the tile only had land on the city side.
The road and the polder side had no ground, so the 100 m water plane at -1.07 m showed through (a flooded motorway),
and the land's quay wall ran across the road. This adds to assets/street/stad2/tiles.json, for every dry tile the
snelweg crosses:
  asphalt  the carriageway (11 m each side of the line) where the tile has no land
  meadow   the rest of the tile outside land and road (verge grass, as the v2 edge cells)
Run after city_scene2.py, before build_tile:  python tools/city/snelweg_ground.py
"""
import json
import pathlib

from shapely.geometry import LineString, Polygon, box, mapping
from shapely.ops import unary_union

ROOT = pathlib.Path(__file__).resolve().parents[2]
F = ROOT / "assets" / "street" / "stad2" / "tiles.json"
plan = json.loads((ROOT / "assets" / "city" / "stadsplan_v2.json").read_text(encoding="utf-8"))
line = LineString([p[:2] for p in next(r["line"] for r in plan["roads"] if r["kind"] == "snelweg")])
road = line.buffer(11.0, cap_style=2)


def polys(g):
    """shapely -> the tiles.json form: [[outer ring, hole, ...], ...] with closed rings."""
    gs = [g] if g.geom_type == "Polygon" else [p for p in getattr(g, "geoms", []) if p.geom_type == "Polygon"]
    return [[[list(map(float, c)) for c in r] for r in mapping(p)["coordinates"]] for p in gs if p.area > 1.0]


def shp(rings):
    return unary_union([Polygon(p[0], p[1:]).buffer(0) for p in rings]) if rings else Polygon()


tiles = json.loads(F.read_text(encoding="utf-8"))
done = []
for k, t in tiles.items():
    b = box(*t["bounds"])
    if t.get("snelweg_ground") or t.get("water") or not road.intersects(b) or t.get("district") not in ("ring", "bedrijven"):
        continue
    land = shp(t["land"])
    carriage = road.intersection(b).difference(land)
    t["asphalt"] = t.get("asphalt", []) + polys(carriage)
    t["snelweg_ground"] = True          # once: city_scene2.py rewrites tiles.json without it
    t["meadow"] = polys(b.difference(unary_union([land, road])))
    done.append((k, round(carriage.area), round(sum(Polygon(p[0]).area for p in t["meadow"]))))
F.write_text(json.dumps(tiles), encoding="utf-8")
print("[snelweg_ground] tile, road m2, meadow m2:", done)
assert all(a >= 0 for _, a, _ in done)
