"""Rafi 29-12, green triangles on the corners of Woonerf B: the lawns and paths of the new-build blocks (3 cm high, square corners) stick out
from under the round corners of the new pavement, onto the street. This finds them in what tools/city/tegel_fbx.py wrote, standing sides too.
  python tools/city/gazon_scan.py laag.json out.json [report.json]     out: {tile: [[triangle number, x, y, z, ...], ...]} for tools/unreal/wereld_gazon_hoek.py
Front gardens also lie over the new ground, but never touch a carriageway (wegvrij.depth): they stay. So do faces within 3 m of water, bridges and the edge of the land: only in the report."""
import json
import pathlib
import sys
from collections import Counter

from shapely import STRtree
from shapely.geometry import LineString, MultiPoint, Polygon
from shapely.ops import unary_union
from shapely.prepared import prep

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import wegvrij  # noqa: E402
from grond3 import polys  # noqa: E402

OVER = ("NB_gras", "NB_tegels", "NB_klinkers", "Real_", "BT_erf", "Rand_gras")      # the old street: only what tegel_fbx.py lets through
GREEN = ("Real_grass", "G3_wegverf", "Rand_gras")
SKIP = {"5_-11"}                # its bank was made by hand (tegel_herstel29.py)


def tri(q):
    """Footprint of a face and its top in cm; a standing face is a strip of 1 cm."""
    p = [(q[i] / 100, -q[i + 1] / 100) for i in (1, 4, 7)]
    g = Polygon(p)
    return (g if g.area > 2e-3 else MultiPoint(p).convex_hull.buffer(0.005, cap_style="flat")), max(q[3::3])


def top(v):
    if "top" not in v:
        v["top"] = [tri(q) + (m,) for m, r in v.get("nieuw", {}).items() for q in r]
    return v["top"]


def scan(v, ground=None):
    """(faces to delete, street spots, faces that also show elsewhere) of one tile; ground: its own and its neighbours' new ground (30-12, a stub stayed on the seam)."""
    every = [e for g in ground or [v] for e in top(g)]
    faces = [(q, *tri(q)) for m, r in v.get("oud", {}).items() if m.startswith(OVER) for q in r if max(q[3::3]) < 16]
    faces = [f for f in faces if f[2] > 0.4 and not f[1].is_empty]
    if not every or not faces:
        return [], [], []
    tree, seen = STRtree([e[0] for e in every]), []
    for q, g, z in faces:                       # what shows: not under the new ground
        near = [i for i in tree.query(g, predicate="intersects")]
        shows = g.difference(unary_union([every[i][0] for i in near if every[i][1] >= z - 0.4]))
        street = shows.intersection(unary_union([every[i][0] for i in near if every[i][1] < z - 0.4 and every[i][2] not in GREEN]), grid_size=1e-5)
        seen.append((shows.buffer(0), street.buffer(0)))         # buffer(0): only the areas, GEOS trips over a mix with loose lines
    a = unary_union([s for _, s in seen if s.area > 1e-5]).buffer(0.02)
    spots = [h for h in getattr(a, "geoms", [a]) if not h.is_empty and max(wegvrij.depth(x, y, 0)[0] for x, y in [*h.exterior.coords, *h.representative_point().coords]) > 0]      # a point inside too: the corners lie on the road edge itself
    road, cut, big = unary_union(spots), [], []
    for (q, g, z), (shows, street) in zip(faces, seen):
        flat = g.area > 0.011 * g.length / 2    # else a strip of 1 cm: its area says its length
        on = street.intersection(road).area * (1 if flat else 100)
        if on < (0.01 if flat else 0.05):
            continue
        rest = shows.difference(road).area * (1 if flat else 100)
        (cut if rest < (0.2 if flat else 0.5) else big).append((q, round(on, 2), round(rest, 2), [round(c, 1) for c in g.centroid.coords[0]]))
    return cut, spots, big


def edges():
    """Water, bridges and the edge of the land, 3 m wide: faces there are listed apart, to be looked at."""
    load = lambda *p: json.loads((pathlib.Path(__file__).resolve().parents[2] / "assets").joinpath(*p).read_text(encoding="utf-8"))  # noqa: E731
    st, wijk = load("street", "stad2", "tiles.json"), load("street", "grachtengordel_oost", "scene.json")
    layer = lambda n: [q for d in (*st.values(), wijk) for q in polys(d.get(n))]  # noqa: E731
    water = layer("water") + [q for w in load("city", "stadsplan_v2.json")["water"] for q in polys([w["poly"]])]
    bridges = [LineString(b["line"]).buffer(b["width"] / 2 + 2.2) for b in load("street", "stad2", "bruggen.json")]
    return prep(unary_union(water + bridges + [unary_union([q.buffer(0.05) for q in layer("land")]).boundary]).buffer(3))


if __name__ == "__main__":
    out, rep, shore = {}, {}, edges()
    tiles = json.loads(pathlib.Path(sys.argv[1]).read_text())
    for k, v in tiles.items():
        x, y = map(int, k.split("_"))
        cut, spots, big = scan(v, [v] + [tiles[n] for n in (f"{x + i}_{y + j}" for i in (-1, 0, 1) for j in (-1, 0, 1) if i or j) if n in tiles])
        slot = {id(q): m for m, r in v.get("oud", {}).items() for q in r}
        big += [c for c in cut if slot[id(c[0])] == "NB_klinkers"]          # brick yards beside the street, no green: they stay
        cut = [c for c in cut if slot[id(c[0])] != "NB_klinkers"]
        # a row: slot, x, y, lowest and highest z in cm, m2 (flat) or m (standing) on the street, the same elsewhere
        row = lambda c: [slot[id(c[0])], *c[3], min(c[0][3::3]), max(c[0][3::3]), c[1], c[2]]  # noqa: E731
        wet = [c for c in cut if shore.intersects(tri(c[0])[0])]
        if cut or big:
            flat = [c for c in cut if Polygon([(c[0][i], c[0][i + 1]) for i in (1, 4, 7)]).area > 20]
            rep[k] = {"faces": len(cut), "m2": round(sum(c[1] for c in flat), 2), "m_standing": round(sum(c[1] for c in cut) - sum(c[1] for c in flat), 1),
                      "slots": dict(Counter(slot[id(c[0])] for c in cut)), "stay": [row(c) for c in big], "shore": [row(c) for c in wet], **({"skipped": 1} if k in SKIP else {})}
        dry = [c[0] for c in cut if c not in wet]
        if dry and k not in SKIP:
            out[k] = dry
    pathlib.Path(sys.argv[2]).write_text(json.dumps(out))
    if len(sys.argv) > 3:
        pathlib.Path(sys.argv[3]).write_text("{\n" + ",\n".join(f"{json.dumps(k)}: {json.dumps(r)}" for k, r in rep.items()) + "\n}\n")
    print(len(rep), "tiles", {n: round(sum(r[n] for r in rep.values()), 1) for n in ("faces", "m2", "m_standing")}, "stay", sum(len(r["stay"]) for r in rep.values()),
          "shore", sum(len(r["shore"]) for r in rep.values()), "| in the list to delete", len(out), "tiles", sum(map(len, out.values())), "faces")
