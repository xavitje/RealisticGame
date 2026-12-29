"""Rafi 27-12: scan the whole city on its build data for things that are wrong on or along the road.

  python tools/city/wereld_scan.py      -> assets/city/wereld_scan.json + renders/stad/scan/scan_kaart.png

Reads the plan and both tile sets (stad2 + the Wijk). Every finding has a place, so a fix can be checked by running this again.
"""
import collections
import json
import math
import pathlib

import shapely
from shapely import STRtree
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

ROOT = pathlib.Path(__file__).resolve().parents[2]
TRUNK = 0.35          # m: a trunk or pole this close to the roadway's edge stands in it


def load(*p):
    return json.loads(ROOT.joinpath("assets", *p).read_text(encoding="utf-8"))


def polys(items):
    return [Polygon(p[0], p[1:]).buffer(0) for p in items or [] if p and len(p[0]) > 3]


def parts(g):
    return [q for q in getattr(g, "geoms", [g]) if q.geom_type == "Polygon" and not q.is_empty]


def thin(poly, w):
    """The parts of poly narrower than w (what an opening with w/2 loses)."""
    return poly.difference(poly.buffer(-w / 2, join_style=2).buffer(w / 2 + 0.02, join_style=2))


def main():
    plan, city, wijk = load("city", "stadsplan_v2.json"), load("street", "stad2", "tiles.json"), load("street", "grachtengordel_oost", "tiles.json")
    wsc = load("street", "grachtengordel_oost", "scene.json")
    extra = load("street", "grachtengordel_oost", "lamps_extra.json")
    CAR = ("residential", "service", "busway")
    proads = [(r, LineString(r["line"])) for r in plan["roads"] if len(r["line"]) > 1]
    wroads = [(r, LineString(r["line"])) for r in wsc["roads"] if r["kind"] in CAR and len(r["line"]) > 1]
    every = [(r, ln, ln.buffer(r["width"] / 2, cap_style="flat")) for r, ln in proads + wroads]
    tree = STRtree([g for *_, g in every])
    out = collections.defaultdict(list)

    def on_road(x, y, grow=0.0):
        p = Point(x, y)
        return [i for i in tree.query(p.buffer(grow + 0.01)) if every[i][2].distance(p) <= grow]

    # 1/2 poles and trees in the roadway
    n = collections.Counter()
    for name, T in (("stad", city), ("wijk", wijk)):
        for k, t in T.items():
            for x, y, *_ in t["lamps"] + t["added_lamps"]:
                n[name + "_lamps"] += 1
                if on_road(x, y):
                    out["lamp_op_weg"].append((x, y))
            for x, y, *_ in t["trees"] + t["added_trees"]:
                n[name + "_trees"] += 1
                if on_road(x, y, TRUNK):
                    out["boom_op_weg"].append((x, y))
                elif t["added_trees"] and on_road(x, y, 1.2 + TRUNK):     # build_tile.py shifts every added tree by up to 1.2 m
                    out["boom_kan_op_weg"].append((x, y))
    for x, y, *_ in extra:
        n["wijk_lamps"] += 1
        if on_road(x, y):
            out["lamp_op_weg"].append((x, y))

    # 3 grass slivers along the kerb
    walk = unary_union([q for t in city.values() for q in polys(t["sidewalks"])])
    grass = unary_union([q for t in city.values() for q in polys(t["grass"])]).difference(walk)
    asph = unary_union([q for t in city.values() for q in polys(t["asphalt"])])
    for q in parts(grass):
        for s in parts(thin(q, 1.2)):
            if s.area > 0.8 and s.length > 6:
                c = s.representative_point()
                out["groen_strookje"].append((round(c.x, 1), round(c.y, 1), round(s.length / 2, 1)))
    # 4 junctions: what meets there
    ends = []
    for i, (r, ln, g) in enumerate(every):
        for e in (ln.coords[0], ln.coords[-1]):
            ends.append((i, e))
    seen = []
    kinds_asph = [asph.contains(ln.interpolate(0.5, normalized=True)) for _, ln, _ in every]
    for i, (r, ln, g) in enumerate(every):
        for j in tree.query(g):
            if j <= i:
                continue
            inter = ln.buffer(0.1).intersection(every[j][1].buffer(max(0.1, every[j][0]["width"] / 2)))
            if inter.is_empty:
                continue
            c = inter.centroid
            if any(abs(c.x - a) < 9 and abs(c.y - b) < 9 for a, b, *_ in seen):
                continue
            mix = kinds_asph[i] != kinds_asph[j]
            seen.append((c.x, c.y, mix, r["kind"], every[j][0]["kind"]))
    MAIN = {"hoofdweg", "ring", "parallel"}
    for x, y, mix, a, b in seen:
        out["kruising"].append((round(x, 1), round(y, 1)))
        if mix:
            out["asfalt_klinker"].append((round(x, 1), round(y, 1)))
        if (a in MAIN) != (b in MAIN):
            out["voorrang_nodig"].append((round(x, 1), round(y, 1)))
    # 5 road ends that meet nothing
    wet = unary_union([shapely.geometry.shape(dict(type="Polygon", coordinates=[w])) if not isinstance(w[0][0], (list, tuple)) else Polygon(w[0]) for w in
                       [x["poly"] for x in plan["water"]]]).buffer(0)
    edge = unary_union([ln.buffer(r["width"] / 2 + 12) for r, ln in proads])
    for i, e in sorted(set(ends)):
        p = Point(e)
        ln = every[i][1]
        if ln.is_ring or p.distance(wet) < 15 or max(abs(e[0]), abs(e[1])) > 980 and every[i][0]["kind"] != "woonerf":
            continue                          # a closed ring, a street that ends at a quay, a road that leaves the map
        if p.within(edge) and every[i][0]["kind"] in CAR:
            continue                          # the Wijk's own streets run on under the city tiles
        if not any(j != i and every[j][2].distance(p) < 3.0 for j in tree.query(p.buffer(3.0))):
            out["dood_eind"].append((round(p.x, 1), round(p.y, 1), every[i][0]["kind"]))
    # 6 pavement that lies on a road, pavement with a square corner at a junction
    roads = unary_union([g for *_, g in every])
    for q in parts(walk.intersection(roads.buffer(-0.15))):
        if q.area > 1.0:
            c = q.representative_point()
            out["stoep_op_weg"].append((round(c.x, 1), round(c.y, 1), round(q.area, 1)))
    jt = STRtree([Point(x, y) for x, y, *_ in seen])
    for q in parts(walk):
        co = list(q.exterior.coords)[:-1]
        for a, b, c in zip(co[-1:] + co[:-1], co, co[1:] + co[:1]):
            v, w = (b[0] - a[0], b[1] - a[1]), (c[0] - b[0], c[1] - b[1])
            lv, lw = math.hypot(*v), math.hypot(*w)
            if lv < 3 or lw < 3:
                continue
            if abs(v[0] * w[1] - v[1] * w[0]) / (lv * lw) > 0.5 and len(jt.query(Point(b).buffer(12))) and on_road(*b, 1.5):
                out["scherpe_hoek"].append((round(b[0], 1), round(b[1], 1)))
    # 7 roads per kind: length, metres without a pavement on either side
    km = collections.Counter()
    for r, ln, g in every:
        km[r["kind"]] += ln.length
    main_m = sum(v for k, v in km.items() if k in MAIN)
    out = {k: v for k, v in out.items()}
    report = dict(totals=dict(n), km={k: round(v / 1000, 2) for k, v in km.items()}, counts={k: len(v) for k, v in out.items()},
                  strook_m=round(sum(s[2] for s in out.get("groen_strookje", []))), hoofdweg_km_zonder_markering=round(main_m / 1000, 2), found=out)
    (ROOT / "assets" / "city" / "wereld_scan.json").write_text(json.dumps(report), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "found"}, indent=1))
    draw(every, out, walk, asph, wet)


def draw(every, out, walk, asph, wet):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(15, 13), facecolor="#f4f1ea")
    ax.set_facecolor("#f4f1ea")
    for q in parts(wet):
        ax.fill(*q.exterior.xy, color="#bcd3ea", lw=0)
    for r, ln, _ in every:
        ax.plot(*ln.xy, color="#b9b4a8", lw=r["width"] / 6, solid_capstyle="round", zorder=1)
    st = (("groen_strookje", "#4c9a4c", 3, "groen strookje langs de stoeprand"), ("asfalt_klinker", "#8b5cf6", 16, "asfalt en klinkers zonder overgang"),
          ("voorrang_nodig", "#f2b705", 16, "kruising zonder voorrang"), ("lamp_op_weg", "#d62828", 9, "lantaarn op de weg"),
          ("dood_eind", "#111111", 30, "weg die nergens op uitkomt"))
    for k, c, s, lab in st:
        p = out.get(k, [])
        ax.scatter([q[0] for q in p], [q[1] for q in p], s=s, color=c, label=f"{lab} ({len(p)})", zorder=3, lw=0)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.legend(loc="upper left", frameon=False, fontsize=12, markerscale=1.8)
    d = ROOT / "renders" / "stad" / "scan"
    d.mkdir(parents=True, exist_ok=True)
    fig.savefig(d / "scan_kaart.png", dpi=110, bbox_inches="tight")


if __name__ == "__main__":
    main()
