"""Stap 2: de grijze stad als modellen (blokken op hoogte, wegen, parken, pleinen, grond met gaten voor het water).

Run: python tools/city/grey_city.py      (needs shapely; reads assets/city/stadsplan.json)
Writes assets/city/grijs/<laag>.obj + .mtl in the stadsplan frame (m, x east, y north, z up, Wijk origin), so the
meshes line up with the Wijk tiles in Unreal when placed at the origin. The Wijk itself is left out (its tiles exist).
Next: blender -b --factory-startup -P tools/city/grey_fbx.py  ->  unreal/export/stad_grijs/*.fbx
"""
import json
import pathlib
import zlib

import shapely
from shapely.geometry import Polygon, box
from shapely.ops import unary_union

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "assets" / "city" / "grijs"
STOREY = 3.2
DEPTH = 14.0          # house depth of a perimeter block (m)
# grey-box colours (linear RGB): one per district, so you know where you are while driving
COL = dict(stadshart=(0.30, 0.22, 0.18), grachten_west=(0.32, 0.26, 0.20), gordel=(0.34, 0.30, 0.26),
           tuinstad=(0.30, 0.32, 0.30), bedrijven=(0.28, 0.30, 0.34), haven=(0.26, 0.22, 0.20),
           grond=(0.22, 0.22, 0.21), land=(0.10, 0.16, 0.06), weg=(0.05, 0.05, 0.055), park=(0.08, 0.20, 0.05), plein=(0.40, 0.38, 0.34),
           hoofdgebouw=(0.60, 0.12, 0.08), winkel=(0.65, 0.45, 0.10), buiten=(0.10, 0.30, 0.55),
           speelbaar=(0.45, 0.15, 0.50), rijtjeshuis=(0.32, 0.26, 0.20))   # basis = same colour as its neighbours
# built for real in Blender (tools/buildings/<id>.py): grow = plan depth factor (the base's model brings its 10 m garden),
# clear = the rest of its block goes too (the police HQ stands on its own block, the leftover becomes paved square)
# margin = a paved alley of that width round it (the museum, an old exchange, stands free in its block)
REAL = dict(basis=dict(grow=22.0 / 16.0), politie_hoofd=dict(clear=True), museum=dict(margin=6.0), parkeergarage=dict())
KEY_H = dict(hoofdgebouw=18.0, winkel=10.0, buiten=5.0, speelbaar=12.0)


def multi(rings):
    """stadsplan.json stores an area as a list of outer rings (to_json keeps no holes)."""
    return unary_union([Polygon(r) for r in rings])


def polys(g):
    return [p for p in getattr(g, "geoms", [g]) if isinstance(p, Polygon) and p.area > 1.0]


class Obj:
    def __init__(self):
        self.v, self.f = [], {}

    def vert(self, x, y, z):
        self.v.append((x, y, z))
        return len(self.v)

    def flat(self, g, z, mat):
        """Top faces (normal up) of a polygon area, holes kept: constrained Delaunay triangles."""
        for p in polys(g):
            for t in polys(shapely.constrained_delaunay_triangles(shapely.orient_polygons(p))):
                c = list(t.exterior.coords)[:3]
                if (c[1][0] - c[0][0]) * (c[2][1] - c[0][1]) - (c[1][1] - c[0][1]) * (c[2][0] - c[0][0]) < 0:
                    c = c[::-1]
                self.f.setdefault(mat, []).append([self.vert(x, y, z) for x, y in c])

    def prism(self, p, h, mat):
        p = shapely.orient_polygons(p.simplify(0.05))     # exterior counter-clockwise, holes clockwise
        if p.is_empty:
            return
        self.flat(p, h, mat)
        for ring in [p.exterior, *p.interiors]:
            c = list(ring.coords)
            for a, b in zip(c, c[1:]):                    # walls face outward (right of a ccw edge)
                self.f.setdefault(mat, []).append([self.vert(a[0], a[1], 0.0), self.vert(b[0], b[1], 0.0),
                                                   self.vert(b[0], b[1], h), self.vert(a[0], a[1], h)])

    def write(self, name):
        OUT.mkdir(parents=True, exist_ok=True)
        with open(OUT / f"{name}.mtl", "w") as m:
            for mat in self.f:
                m.write(f"newmtl grijs_{mat}\nKd {' '.join(f'{c:.3f}' for c in COL[mat.split('_')[0] if mat.split('_')[0] in COL else mat])}\n")
        with open(OUT / f"{name}.obj", "w") as o:
            o.write(f"# grey city layer {name}, stadsplan frame (m, z up)\nmtllib {name}.mtl\no grijs_{name}\n")
            o.writelines(f"v {x:.3f} {y:.3f} {z:.3f}\n" for x, y, z in self.v)
            for mat, faces in self.f.items():
                o.write(f"usemtl grijs_{mat}\n")
                o.writelines("f " + " ".join(map(str, fc)) + "\n" for fc in faces)
        return len(self.v), sum(len(x) for x in self.f.values())


def height(b):
    lo, hi = b["floors"]
    n = lo + zlib.crc32(json.dumps(b["poly"][:2]).encode()) % (hi - lo + 1)   # stable per block
    return n * STOREY + 1.5                                                     # + roof edge


def main():
    c = json.loads((ROOT / "assets" / "city" / "stadsplan.json").read_text(encoding="utf-8"))
    city = box(-1000, -1000, 1000, 1000)
    districts = unary_union([multi(d["poly"]) for d in c["districts"]])
    # the Wijk core (its own tiles carry ground and canals): the gap in the districts around the origin, not the strip
    # outside the ring
    wijk = unary_union([q for q in polys(city.difference(districts)) if q.intersects(box(-200, -200, 200, 200))]).buffer(-0.5)
    print(f"[grijs] Wijk core {wijk.area / 1e6:.2f} km2, districts {districts.area / 1e6:.2f} km2")
    water = unary_union([multi(w["poly"]) for w in c["water"]])
    roads = unary_union([shapely.LineString(r["line"]).buffer(r["width"] / 2, cap_style="flat")
                         for r in c["roads"] if len(r["line"]) > 1]).difference(wijk)
    keys = {b["id"]: Polygon(b["poly"]) for b in c["buildings"]}
    # buildings that exist for real (tools/buildings/): no grey box, and a hole in the grey ground and blocks for the
    # house + its 10 m garden (the real model brings its own floors, cellar and garden)
    real = {}
    for rid, opt in REAL.items():
        br, fr, fl, bl_ = next(b["poly"] for b in c["buildings"] if b["id"] == rid)[:4]
        k = opt.get("grow", 1.0)                          # basis: plan depth 16 m -> house 12 m + garden 10 m
        ext = lambda f, b: (f[0] + (b[0] - f[0]) * k, f[1] + (b[1] - f[1]) * k)   # noqa: E731
        real[rid] = Polygon([fr, fl, ext(fl, bl_), ext(fr, br)])
    real_union = unary_union(list(real.values())) if real else Polygon()
    alleys = unary_union([real[r].buffer(o["margin"], join_style=2).difference(real[r]) for r, o in REAL.items()
                          if o.get("margin")])
    cleared = [Polygon(b["poly"]) for b in c["blocks"]
               if any(Polygon(b["poly"]).intersects(real[r]) for r, o in REAL.items() if o.get("clear"))]
    stats = {}

    o = Obj()
    o.flat(city.difference(water).difference(wijk).difference(roads).difference(real_union), 0.0, "grond")
    o.flat(box(-6000, -6000, 6000, 6000).difference(city), 0.0, "land")     # flat polder around the city: a horizon
    stats["grond"] = o.write("grond")
    o = Obj()
    o.flat(roads, 0.04, "weg")                        # over water this strip is the bridge deck
    stats["wegen"] = o.write("wegen")
    o = Obj()
    for p in c["parks"]:
        o.flat(multi(p["poly"]).difference(roads).difference(water), 0.03, "park")
    for s in c["squares"]:
        o.flat(Polygon(s["poly"]).difference(roads), 0.03, "plein")
    for q in cleared:                                 # pavement around a building that has its block to itself
        o.flat(q.difference(roads).difference(real_union), 0.03, "plein")
    o.flat(alleys.difference(roads).difference(water).difference(real_union), 0.03, "plein")
    stats["open"] = o.write("open")

    o = Obj()
    key_union = unary_union(list(keys.values()) + [real_union, alleys]).buffer(0.3)
    for b in c["blocks"]:
        shape = Polygon(b["poly"])
        if any(shape.equals(q) for q in cleared):
            continue
        if b["type"] not in ("bedrijfshal", "pakhuis_1880") and shape.area > 2500:
            shape = shape.difference(shape.buffer(-DEPTH))        # perimeter block around a courtyard
        for p in polys(shape.difference(key_union)):
            o.prism(p, height(b), b["district"])
    stats["blokken"] = o.write("blokken")
    o = Obj()
    for b in [b for b in c["buildings"] if b["id"] not in REAL]:
        h = KEY_H.get(b["kind"])
        if b["kind"] == "rijtjeshuis":                   # the crew base: an ordinary 4-storey row house (Rafi 30-11)
            h, mat = 4 * STOREY + 1.5, "rijtjeshuis"
        else:
            mat = b["kind"]
        for p in polys(keys[b["id"]]):
            o.prism(p, h, mat)
    stats["sleutel"] = o.write("sleutel")
    for k, (nv, nf) in stats.items():
        print(f"[grijs] {k}: {nv} vertices, {nf} faces")
    # self-check: the grey ground must not cover water, and the city must have its blocks
    assert stats["blokken"][1] > 1000, "too few block faces"
    assert not shapely.LineString([(0, 880.5), (0, 999)]).within(city.difference(water)), "IJ is covered by ground"


if __name__ == "__main__":
    main()
