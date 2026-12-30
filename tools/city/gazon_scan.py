"""Rafi 29-12, green triangles on the corners of Woonerf B: the lawns and paths of the new-build blocks (3 cm high, square corners) stick out
from under the round corners of the new pavement, onto the street. This finds them in what tools/city/tegel_fbx.py wrote, standing sides too.
  python tools/city/gazon_scan.py laag.json out.json     out: {tile: [[triangle number, x, y, z, ...], ...]} for tools/unreal/wereld_gazon_hoek.py
Front gardens also lie over the new ground, but never touch a carriageway (wegvrij.depth): they stay."""
import json
import pathlib
import sys

from shapely import STRtree
from shapely.geometry import MultiPoint, Polygon
from shapely.ops import unary_union

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import wegvrij  # noqa: E402

OVER = ("NB_gras", "NB_tegels", "NB_klinkers", "Real_", "BT_erf", "Rand_gras")      # the old street: only what tegel_fbx.py lets through
GREEN = ("Real_grass", "G3_wegverf", "Rand_gras")
SKIP = {"5_-11"}                # its bank was made by hand (tegel_herstel29.py)


def tri(q):
    """Footprint of a face and its top in cm; a standing face is a strip of 1 cm."""
    p = [(q[i] / 100, -q[i + 1] / 100) for i in (1, 4, 7)]
    g = Polygon(p)
    return (g if g.area > 2e-3 else MultiPoint(p).convex_hull.buffer(0.005, cap_style="flat")), max(q[3::3])


def scan(v):
    """(faces to delete, street spots, faces that also show elsewhere) of one tile."""
    every = [tri(q) + (m,) for m, r in v.get("nieuw", {}).items() for q in r]
    faces = [(q, *tri(q)) for m, r in v["oud"].items() if m.startswith(OVER) for q in r if max(q[3::3]) < 16]
    faces = [f for f in faces if f[2] > 0.4 and not f[1].is_empty]
    if not every or not faces:
        return [], [], []
    tree, seen = STRtree([e[0] for e in every]), []
    for q, g, z in faces:                       # what shows: not under the new ground
        near = [i for i in tree.query(g, predicate="intersects")]
        shows = g.difference(unary_union([every[i][0] for i in near if every[i][1] >= z - 0.4]))
        seen.append((shows, shows.intersection(unary_union([every[i][0] for i in near if every[i][1] < z - 0.4 and every[i][2] not in GREEN]))))
    a = unary_union([s for _, s in seen if s.area > 1e-5]).buffer(0.02)
    spots = [h for h in getattr(a, "geoms", [a]) if not h.is_empty and max(wegvrij.depth(x, y, 0)[0] for x, y in h.exterior.coords) > 0]
    road, cut, big = unary_union(spots), [], []
    for (q, g, z), (shows, street) in zip(faces, seen):
        flat = g.area > 0.011 * g.length / 2    # else a strip of 1 cm: its area says its length
        on = street.intersection(road).area * (1 if flat else 100)
        if on < (0.03 if flat else 0.05):
            continue
        rest = shows.difference(road).area * (1 if flat else 100)
        (cut if rest < (0.2 if flat else 0.5) else big).append((q, round(on, 2), round(rest, 2), [round(c, 1) for c in g.centroid.coords[0]]))
    return cut, spots, big


if __name__ == "__main__":
    out, total = {}, 0.0
    for k, v in json.loads(pathlib.Path(sys.argv[1]).read_text()).items():
        cut, spots, big = scan(v)
        if cut or big:
            total += sum(c[1] for c in cut)
            print(k, f"{len(cut)} faces, {sum(c[1] for c in cut):.1f} m2 / m on the street", [(*c[3], c[1]) for c in sorted(cut, key=lambda c: -c[1])[:3]],
                  f"STAY (also seen elsewhere): {[(*c[3], c[1], c[2]) for c in big]}" if big else "", "SKIPPED" if k in SKIP else "")
        if cut and k not in SKIP:
            out[k] = [c[0] for c in cut]
    pathlib.Path(sys.argv[2]).write_text(json.dumps(out))
    print("sum", len(out), "tiles", sum(map(len, out.values())), "faces", round(total, 1), "m2")
