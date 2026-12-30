"""Rafi 29-12, green triangles on the corners of Woonerf B: the lawns and paths of the new-build blocks (3 cm high, square corners) stick out
from under the round corners of the new pavement, onto the street. This finds them in what tools/unreal/tegel_laag.py wrote.
  python tools/city/gazon_scan.py laag.json out.json     out: {tile: [[triangle number, x, y, z, ...], ...]} for tools/unreal/wereld_gazon_hoek.py
Front gardens also lie over the new ground, but never touch a carriageway (wegvrij.depth): they stay."""
import json
import pathlib
import sys

from shapely import STRtree
from shapely.geometry import Polygon
from shapely.ops import unary_union

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import wegvrij  # noqa: E402

OVER = ("NB_gras", "NB_tegels", "NB_klinkers")
SKIP = {"5_-11"}                # its bank was made by hand (tegel_herstel29.py)


def tri(q):
    return Polygon([(q[1] / 100, -q[2] / 100), (q[4] / 100, -q[5] / 100), (q[7] / 100, -q[8] / 100)]), max(q[3::3])


def scan(v):
    """(faces to delete, street spots, faces that also show elsewhere) of one tile."""
    every = [tri(q) + (m,) for m, r in v.get("nieuw", {}).items() for q in r]
    faces = [(q, *tri(q)) for m, r in v["oud"].items() if m.startswith(OVER) for q in r]
    faces = [f for f in faces if f[2] > 0.4]
    if not every or not faces:
        return [], [], []
    tree, low = STRtree([e[0] for e in every]), []
    for q, g, z in faces:
        low += [every[i][0].intersection(g) for i in tree.query(g, predicate="intersects")
                if every[i][1] < z - 0.4 and every[i][2] not in ("Real_grass", "G3_wegverf", "Rand_gras")]
    a = unary_union([h for h in low if h.area > 1e-5]).buffer(0.02)
    spots = [h for h in getattr(a, "geoms", [a]) if not h.is_empty and max(wegvrij.depth(x, y, 0)[0] for x, y in h.exterior.coords) > 0]
    road, cut, big = unary_union(spots), [], []
    for q, g, z in faces:
        on = g.intersection(road).area
        if on < 0.03:
            continue
        rest = g.difference(unary_union([every[i][0] for i in tree.query(g, predicate="intersects") if every[i][1] >= z - 0.4] + [road])).area
        (cut if rest < 0.5 or rest < on else big).append((q, round(on, 2), round(rest, 2), [round(c, 1) for c in g.centroid.coords[0]]))
    return cut, spots, big


if __name__ == "__main__":
    out, total = {}, 0.0
    for k, v in json.loads(pathlib.Path(sys.argv[1]).read_text()).items():
        cut, spots, big = scan(v)
        if cut or big:
            total += sum(c[1] for c in cut)
            print(k, f"{len(cut)} faces, {sum(c[1] for c in cut):.1f} m2 on the street", [(*c[3], c[1]) for c in sorted(cut, key=lambda c: -c[1])[:3]],
                  f"STAY (also seen elsewhere): {[(*c[3], c[1], c[2]) for c in big]}" if big else "", "SKIPPED" if k in SKIP else "")
        if cut and k not in SKIP:
            out[k] = [c[0] for c in cut]
    pathlib.Path(sys.argv[2]).write_text(json.dumps(out))
    print("sum", len(out), "tiles", sum(map(len, out.values())), "faces", round(total, 1), "m2")
