"""Extra lamp posts for the old canal district (grachtengordel_oost). Its OSM data holds 17 lamps and prepare_street.py only
added posts along the quays, so the side streets were pitch dark at night (Rafi 15-12: "Stad verlicht, polder donker").
One post every ~27 m, on alternate kerbs (no pavement: along the fronts), where no other post (district or stad2) stands within 17 m.

  python tools/street/wijk_lamps.py        -> assets/street/grachtengordel_oost/lamps_extra.json  [[x, y, z], ...]
"""
import json
import pathlib

from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union
from shapely.prepared import prep

ST = pathlib.Path(__file__).resolve().parents[2] / "assets" / "street"
STEP, NEAR = 27.0, 17.0


def load(name, part):
    return json.loads((ST / name / f"{part}.json").read_text(encoding="utf-8"))


def polys(items):
    return [Polygon(p[0], p[1:]).buffer(0) for p in items if p and len(p[0]) > 3]


def main():
    sc, tiles, city = load("grachtengordel_oost", "scene"), load("grachtengordel_oost", "tiles"), load("stad2", "tiles")
    land = unary_union(polys(sc["land"]))
    roofs = unary_union([Polygon([p[:2] for p in r]).buffer(0) for b in sc["buildings"] + load("stad2", "scene")["buildings"]
                         for r in (b.get("roof") or []) if len(r) > 2])
    decks = unary_union([LineString(r["line"]).buffer(r["width"] / 2 + 3) for r in sc["roads"] if r["bridge"]])
    free = prep(land.difference(roofs.buffer(0.5)).difference(decks).difference(unary_union(polys(sc["water"])).buffer(0.5)))
    lanes = prep(unary_union([LineString(r["line"]).buffer(r["width"] / 2 + 0.2) for r in sc["roads"] if len(r["line"]) > 1]))
    walk = prep(unary_union(polys([w for t in tiles.values() for w in t["sidewalks"]])))     # 0.12 m high (build_tile.py)
    trees = [Point(p) for t in tiles.values() for p in t["trees"] + t["added_trees"]]
    posts = [Point(p[:2]) for T in (tiles, city) for t in T.values() for p in t["lamps"] + t["added_lamps"]]
    out, length, dark = [], 0.0, 0.0
    for r in sorted(sc["roads"], key=lambda r: -LineString(r["line"]).length):
        line = LineString(r["line"])
        side, s = 1, min(STEP / 2, line.length / 2)
        while s < line.length and not r["bridge"]:
            a, b = line.interpolate(max(0, s - 0.5)), line.interpolate(min(line.length, s + 0.5))
            d = a.distance(b) or 1
            nx, ny = -(b.y - a.y) / d, (b.x - a.x) / d
            c = line.interpolate(s)
            def at(o, shift):
                return Point(round(c.x + nx * o + (b.x - a.x) / d * shift, 2), round(c.y + ny * o + (b.y - a.y) / d * shift, 2))

            spots = []                                     # never in the roadway: the pavement's kerb, else along the facade
            for shift in (0, 4, -4, 8, -8):
                for sd in (side, -side):
                    ray = []
                    for n in range(40):
                        p = at(sd * (r["width"] / 2 + 0.3 + n * 0.25), shift)
                        if not land.contains(p) or roofs.contains(p):
                            break
                        ray.append(p)
                    kerb = next((p for p in ray if walk.contains(p.buffer(0.3))), None)
                    front = ray[-4] if 4 <= len(ray) < 40 and roofs.distance(ray[-1]) < 0.5 else None
                    spots += [(p, sd) for p in (kerb, front) if p]
            for p, sd in spots:
                if free.contains(p) and not lanes.contains(p) and all(p.distance(q) > NEAR for q in posts) \
                        and all(p.distance(q) > 1.5 for q in trees):
                    posts.append(p)
                    out.append([p.x, p.y, 0.12 if walk.contains(p) else 0.0])
                    side = -sd
                    break
            s += STEP
    for r in sc["roads"]:                                  # how much street is still further than 20 m from a post
        line = LineString(r["line"])
        for i in range(int(line.length / 5)):
            length += 5
            dark += 5 * (min(line.interpolate(i * 5).distance(q) for q in posts) > 20)
    (ST / "grachtengordel_oost" / "lamps_extra.json").write_text(json.dumps(out), encoding="utf-8")
    print(f"[wijk_lamps] {len(out)} posts added; {length:.0f} m street, {100 * dark / length:.0f}% further than 20 m from a post")


if __name__ == "__main__":
    main()
