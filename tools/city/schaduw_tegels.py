"""30-12: the house tiles whose distance field may go off (the near-black shade by day): not one with, or within 15 m of, a building you can enter,
whose rooms change with it (supermarket 28% darker, car park almost white).   python tools/city/schaduw_tegels.py   ->   assets/street/stad2/schaduw_tegels.json"""
import json
import pathlib

from shapely.geometry import LineString, Polygon, box
from shapely.ops import unary_union

ROOT = pathlib.Path(__file__).resolve().parents[2]
D = ROOT / "assets" / "street" / "stad2"
INSIDE = {"museum", "basis", "politie_hoofd", "politiepost", "parkeergarage", "tank_stad", "tank_snelweg", "kleding", "restaurant", "kapper", "snackbar",
          "supermarkt", "supermarkt_nb", "theehuis", "autosloop"}
KLAAR = {"kapper", "supermarkt_nb", "supermarkt", "snackbar"}          # buildings whose rooms were checked by day and night with the distance field off (tools/unreal/schaduw_gebouw.py)


def read(p):
    return json.loads(p.read_text(encoding="utf-8"))


def main():
    plan, scene, tiles = read(ROOT / "assets/city/stadsplan_v2.json"), read(D / "scene.json"), read(D / "tiles.json")
    own = {b["id"]: Polygon(b["poly"]) for b in plan["buildings"] if b["id"] in INSIDE}
    assert set(own) == INSIDE, INSIDE - set(own)
    own["stad_221_10"] = unary_union([Polygon([p[:2] for p in r]).buffer(0) for b in scene["buildings"] if b["id"] == "stad_221_10" for r in b["roof"]])     # part of the restaurant
    off, stay = [], {}
    for k, t in tiles.items():
        x0, y0, x1, y1 = t["bounds"]
        # a house belongs to the tile of its middle and can stick out over the seam, a row by tens of metres
        area = [box(x0, y0, x1, y1)] + [Polygon([p[:2] for p in r]).buffer(0) for i in t["buildings"] for r in scene["buildings"][i]["roof"]]
        area += [LineString([scene["rows"][i]["a"], scene["rows"][i]["b"]]).buffer(scene["rows"][i]["depth"]) for i in t["rows"]]
        area = unary_union(area)
        near = [n for n, p in own.items() if n not in KLAAR and area.distance(p) < 15]
        if near:
            stay[k] = near
        else:
            off.append(k)
    assert KLAAR <= INSIDE and ("-14_-5" in stay) == ("supermarkt_nb" not in KLAAR) and "2_5" in off and len(stay) < 80
    (D / "schaduw_tegels.json").write_text(json.dumps(dict(uit=sorted(off), blijft=stay), indent=1), encoding="utf-8")
    print(len(off), "tiles off,", len(stay), "stay:", stay)


main()
