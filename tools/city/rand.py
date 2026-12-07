"""Stad stap 5: de rand rond de stad. The city tiles cover the 2 x 2 km box; build_world_city.py removes the grey
ground (Grijs_grond), which also held the flat polder round the city. This puts real ground there instead: a 12 x 12 km
polder of grass round the box, the four exit roads running on out of the city (motorway with lanes and a crash barrier,
the polder road, the dike road along the Amstel, the road north over the IJ side), and rows of trees along the two
country roads (instances, like the city's trees).

Run: blender -b --factory-startup -P tools/city/rand.py -- [--export] [--cams lucht,weg] [--out renders/stad/rand]
--export writes unreal/export/rand/ (rand.fbx + rand.json with "trees", city frame); import with
LAB_BUILDING=rand tools/unreal/import_basis.py, build_world_city.py places it with the trees.
"""
import argparse
import json
import math
import os
import pathlib
import random
import sys

import bmesh
import bpy
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[2]
for sub in ("facade", "room", "lookdev", "materials", "aging", "street"):
    sys.path.insert(0, str(ROOT / "tools" / sub))
import build_shed as bs  # noqa: E402
import matlib  # noqa: E402
import build_street as st  # noqa: E402

CITY, OUT, FAR = 1000.0, 10000.0, 40000.0   # ditched polder to 10 km, plain pasture to 40 km (past the horizon)
COAST = 1100.0                  # v2 (07-12): north of this the sea (tools/city/zee_export.py: dike, beach, sea)
VOORHAVEN = {(i, 10) for i in range(-8, 7)}     # v2: the Voorhaven (x -800..700, y 1000..1100) is water
DIRS = dict(noord=(0, 1), zuid=(0, -1), west=(-1, 0), oost=(1, 0), zuidoost=(1 / math.sqrt(2), -1 / math.sqrt(2)))
WIDTH = {"Snelweg (later de reis)": 26.0, "Snelweg A (later de reis)": 26.0}              # 2 x 2 lanes + verge; the others are 7 m country roads
DITCH, HALF = 100.0, 2.5        # a ditch every 100 m (on the cell lines), 5 m wide from bank top to bank top
WL, BED = -0.45, -0.8           # ditch water and bed below the polder (z = 0)


def parse():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--samples", type=int, default=64)
    ap.add_argument("--res", default="1280x720")
    ap.add_argument("--cams", default="lucht,weg,sloot")
    ap.add_argument("--out", default=str(ROOT / "renders" / "stad" / "rand"))
    ap.add_argument("--look", default="AgX - Medium High Contrast")
    ap.add_argument("--export", action="store_true")
    ap.add_argument("--v2", action="store_true", help="stadsplan v2: hole = the v2 city tiles, roads from the v2 plan")
    ap.add_argument("--holes", default="", help="v2: also leave these 100 m cells out (keys i_j, comma-separated): "
                                                "polder tiles (tools/city/polder_export.py) go there")
    return ap.parse_args(argv)


def blocked(lo, hi, fixed, axis, roads):
    """Intervals [a, b] along a ditch line (coordinate `fixed` on `axis`, running lo..hi on the other axis) where it
    must stay grass: 3 m at both ends and where a road crosses it (with room for the road's tree rows)."""
    out = [(lo, lo + 3.0), (hi - 3.0, hi)]
    for (x0, y0), (ux, uy), w in roads:
        h = w / 2 + 8.0
        nx, ny = -uy, ux                                   # road normal; signed distance of (x, y) is n . (p - p0)
        if axis == 0:   # ditch x = fixed, t = y
            c, k = nx * (fixed - x0) - ny * y0, ny
        else:           # ditch y = fixed, t = x
            c, k = ny * (fixed - y0) - nx * x0, nx
        if abs(k) < 1e-6:                                  # parallel: the whole line is grass if the road is close
            if abs(c) < h + HALF:
                return [(lo, hi)]
            continue
        a, b = sorted(((-h - c) / k, (h - c) / k))
        out.append((max(lo, a), min(hi, b)))
    out = sorted(iv for iv in out if iv[1] > iv[0])
    merged = []
    for a, b in out:
        if merged and a <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], b))
        else:
            merged.append((a, b))
    return merged


def seg_dist(p, q, r, s_):
    """Shortest distance between segments pq and rs (2D)."""
    def pt(a, b, c):
        bx, by = c[0] - b[0], c[1] - b[1]
        L = bx * bx + by * by
        t = 0.0 if L == 0 else max(0.0, min(1.0, ((a[0] - b[0]) * bx + (a[1] - b[1]) * by) / L))
        return math.hypot(a[0] - b[0] - t * bx, a[1] - b[1] - t * by)
    def cross(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    if cross(p, q, r) * cross(p, q, s_) < 0 and cross(r, s_, p) * cross(r, s_, q) < 0:
        return 0.0
    return min(pt(p, r, s_), pt(q, r, s_), pt(r, p, q), pt(s_, p, q))


def cell(x, y):
    return (math.floor(x / 100.0), math.floor(y / 100.0))


def plot(a, b):
    """Grass variant of the field at (a, b): 0, 2 or 3 (material slots), fixed per field, no two-colour checkerboard."""
    return (0, 0, 2, 3, 0, 2, 3)[(int(a) * 73856093 ^ int(b) * 19349663) % 7]


def polder(regions, roads, grass, mud, water, coll, variants, hole=frozenset(), segs=()):
    """The polder: 100 m grass cells with ditches on the cell lines (north-south in one region, east-west in another,
    like neighbouring Dutch polders). A ditch: sloped banks to a muddy bed 0.8 m down, water 0.45 m down.
    v2 (Wereld ronde 3: one flat green from a distance): every field gets one of three grass tints (plot()), the banks
    and a 3 m strip of rough grass along every ditch a darker one. Material slots: 0 grass, 1 mud, 2-3 grass variants,
    4 ditch edge.
    v2 (05-12): hole = 100 m cells the city tiles cover (no field, no ditch next to them); segs = road pieces
    (p, q, width) outside the box rays: a ditch stretch within reach of one stays grass."""
    bm, wb = bmesh.new(), bmesh.new()
    slot = {}                     # face centre -> material slot (the faces themselves may change in remove_doubles)
    EDGE = 3.0

    def quad(m, pts, k=0):
        f = m.faces.new([m.verts.new(p) for p in pts])
        if m is bm:
            slot[tuple(round(c, 2) for c in f.calc_center_median())] = k
        return f

    for (x0, y0, x1, y1), axis in regions:
        P = (lambda u, v, z: (u, v, z)) if axis == 0 else (lambda u, v, z: (v, u, z))
        u0, v0, u1, v1 = (x0, y0, x1, y1) if axis == 0 else (y0, x0, y1, x1)
        us = np.r_[np.arange(u0, u1, DITCH), u1]
        vs = np.r_[np.arange(v0, v1, 100.0), v1]
        lines = us[1:-1]                                   # ditches on the inner cell lines
        for a, c in zip(us, us[1:]):                       # grass between the ditch strips
            ga, gc = a + (HALF if a in lines else 0.0), c - (HALF if c in lines else 0.0)
            ia, ic = ga + (EDGE if a in lines else 0.0), gc - (EDGE if c in lines else 0.0)
            for b, d in zip(vs, vs[1:]):
                if cell(*P((a + c) / 2, (b + d) / 2, 0)[:2]) in hole:
                    continue
                quad(bm, (P(ia, b, 0), P(ic, b, 0), P(ic, d, 0), P(ia, d, 0)), plot(a, b))
                for e0, e1 in ((ga, ia), (ic, gc)):          # rough grass along the ditch
                    if e1 > e0:
                        quad(bm, (P(e0, b, 0), P(e1, b, 0), P(e1, d, 0), P(e0, d, 0)), 4)
        for U in lines:
            grassy = blocked(v0, v1, U, axis, roads)
            cuts = sorted({v0, v1, *[x for iv in grassy for x in iv], *vs})
            for b, d in zip(cuts, cuts[1:]):
                mid = (b + d) / 2
                side = [cell(*P(U + s * 50.0, mid, 0)[:2]) in hole for s in (-1, 1)]
                if all(side):
                    continue
                if any(side):           # next to the city: only the field's half of the strip, no ditch
                    s0, s1 = (0.0, HALF) if side[0] else (-HALF, 0.0)
                    quad(bm, (P(U + s0, b, 0), P(U + s1, b, 0), P(U + s1, d, 0), P(U + s0, d, 0)), 4)
                    continue
                pa, pb = P(U, b, 0)[:2], P(U, d, 0)[:2]
                if any(a <= mid <= e for a, e in grassy) or any(
                        seg_dist(pa, pb, q0, q1) < w / 2 + 8.0 + HALF for q0, q1, w in segs):
                    quad(bm, (P(U - HALF, b, 0), P(U + HALF, b, 0), P(U + HALF, d, 0), P(U - HALF, d, 0)), 4)
                    continue
                for s in (-1, 1):                          # the two banks
                    quad(bm, (P(U + s * HALF, b, 0), P(U + s * 0.6, b, BED), P(U + s * 0.6, d, BED), P(U + s * HALF, d, 0)), 4)
                quad(bm, (P(U - 0.6, b, BED), P(U + 0.6, b, BED), P(U + 0.6, d, BED), P(U - 0.6, d, BED)), 1)
                ww = 0.6 + (HALF - 0.6) * (WL - BED) / -BED
                quad(wb, (P(U - ww, b, WL), P(U + ww, b, WL), P(U + ww, d, WL), P(U - ww, d, WL)))
                # the ends of an open stretch: a vertical cap from bank to bank (the grass strip next to it is flat)
                for e in (b, d):
                    quad(bm, (P(U - HALF, e, 0), P(U - 0.6, e, BED), P(U + 0.6, e, BED), P(U + HALF, e, 0)), 4)
    for x0, y0, x1, y1 in ((-FAR, -FAR, FAR, -OUT), (-FAR, -OUT, -OUT, COAST), (OUT, -OUT, FAR, COAST)):
        for a in np.arange(x0, x1, 2000.0):                # beyond: plain pasture in 2 km cells up to the horizon
            for c in np.arange(y0, y1, 2000.0):
                quad(bm, ((a, c, 0), (min(a + 2000, x1), c, 0), (min(a + 2000, x1), min(c + 2000, y1), 0),
                          (a, min(c + 2000, y1), 0)), plot(a, c))
    for m in (bm, wb):
        bmesh.ops.remove_doubles(m, verts=m.verts, dist=0.01)
        bmesh.ops.recalc_face_normals(m, faces=m.faces)
        for f in m.faces:
            if f.normal.z < -1e-3:
                f.normal_flip()
    for f in bm.faces:
        f.material_index = slot.get(tuple(round(c, 2) for c in f.calc_center_median()), 0)
    used = {f.material_index for f in bm.faces}
    assert used >= {0, 1, 2, 3, 4}, f"polder material slots used: {used}"
    bs.uv_world(bm)
    bs.uv_world(wb)
    land = bs.mesh_obj("Rand_polder", bm, grass, coll)
    land.data.materials.append(mud)
    for m in variants:
        land.data.materials.append(m)
    return land, bs.mesh_obj("Rand_sloot", wb, water, coll)


def strip(name, p0, p1, w, z, mat, coll, off=0.0):
    """A straight strip of width w from p0 to p1 (plan), shifted sideways by off, at height z, in 100 m pieces."""
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    n = math.hypot(dx, dy)
    ux, uy = dx / n, dy / n
    nx, ny = -uy, ux
    bm = bmesh.new()
    k = max(1, int(n / 100.0))
    prev = None
    for i in range(k + 1):
        t = n * i / k
        cx, cy = p0[0] + ux * t + nx * off, p0[1] + uy * t + ny * off
        row = [bm.verts.new((cx - nx * w / 2, cy - ny * w / 2, z)), bm.verts.new((cx + nx * w / 2, cy + ny * w / 2, z))]
        if prev:
            bm.faces.new((prev[0], row[0], row[1], prev[1]))
        prev = row
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        if f.normal.z < 0:
            f.normal_flip()
    bs.uv_world(bm)
    return bs.mesh_obj(name, bm, mat, coll)


def v2_city():
    """The v2 city: the 100 m cells of its tiles plus the old 2 x 2 km box (Wijk, museum), and the plan's roads cut to
    the parts outside it, in pieces of <= 20 m (plan frame)."""
    tiles = json.loads((ROOT / "assets" / "street" / "stad2" / "tiles.json").read_text(encoding="utf-8"))
    hole = {cell(t["bounds"][0] + 1, t["bounds"][1] + 1) for t in tiles.values()}
    built = os.environ.get("LAB_RAND_BUILT")     # dir of the exported city tiles: a planned cell without one gets
    if built:                                    # rand grass, not a hole onto the bare base (Rafi 07-12: sand strip)
        done = {tuple(int(v) for v in p.stem[5:].split("_")) for p in pathlib.Path(built).glob("tile_*_*.json")
                if p.stem[5:].replace("-", "").replace("_", "").isdigit()}
        hole &= done
    hole |= {(i, j) for i in range(-10, 10) for j in range(-10, 10)}
    plan = json.loads((ROOT / "assets" / "city" / "stadsplan_v2.json").read_text(encoding="utf-8"))
    segs = []
    for r in plan["roads"]:
        pts = r["line"]
        for p, q in zip(pts, pts[1:]):
            n = max(1, int(math.hypot(q[0] - p[0], q[1] - p[1]) / 20.0) + 1)
            for i in range(n):
                a = (p[0] + (q[0] - p[0]) * i / n, p[1] + (q[1] - p[1]) * i / n)
                b = (p[0] + (q[0] - p[0]) * (i + 1) / n, p[1] + (q[1] - p[1]) * (i + 1) / n)
                if cell((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) not in hole:
                    segs.append((a, b, float(r["width"]), r["kind"]))
    return plan, frozenset(hole), segs


def build(coll, rng, v2=False, holes=()):
    plan = json.loads((ROOT / "assets" / "city" / "stadsplan.json").read_text(encoding="utf-8"))
    hole, segs = frozenset(), []
    extra = set()
    for k in holes:                       # i_j, or i_jxN = the N x N cells from (i, j) (polder big tiles)
        c, _, n = k.partition("x")
        i, j = (int(v) for v in c.split("_"))
        extra |= {(i + u, j + v) for u in range(int(n or 1)) for v in range(int(n or 1))}
    if v2:
        plan, hole, segs = v2_city()
        hole = hole | extra
        segs = [sg for sg in segs if cell((sg[0][0] + sg[1][0]) / 2, (sg[0][1] + sg[1][1]) / 2) not in extra]
    grass = bs.lib("weiland", "Rand_gras")
    # v2: fields in three greens (fresh, mown yellow-green, lush dark) and darker rough grass along the ditches
    variants = [bs.lib("weiland", "Rand_gras_maai", color=(1.10, 1.05, 0.55)),
                bs.lib("weiland", "Rand_gras_vet", color=(0.50, 0.70, 0.45)),
                bs.lib("weiland", "Rand_gras_sloot", color=(0.42, 0.52, 0.33))]
    mud = bs.simple("Rand_modder", (0.06, 0.05, 0.035), 0.5, noise=0.4, scale=2.0)
    water = bs.simple("Rand_water", (0.02, 0.035, 0.03), 0.05)
    asf = bs.lib("asfalt", "Rand_asfalt", dirt=0.3, wear=0.3)
    line = bs.simple("Rand_line", (0.80, 0.80, 0.76), 0.6, noise=0.4, scale=30.0)
    rail = bs.simple("Rand_rail", (0.55, 0.56, 0.57), 0.35, metallic=0.9)
    roads = [(tuple(ex["at"]), DIRS[ex["dir"]], WIDTH.get(ex["name"], 7.0)) for ex in plan["exits"]
             if ex["dir"] in DIRS and not ex["name"].startswith("Havenmond")     # v2: the harbour mouth is by boat
             and not (v2 and ex["dir"] == "noord")]           # v2: north of the city is the Voorhaven, then the sea
    if v2:
        hole = hole | VOORHAVEN
    land, sloot = polder([((-OUT, -OUT, OUT, -CITY), 0), ((-OUT, CITY, OUT, COAST), 0), ((-OUT, -CITY, -CITY, CITY), 1),
                          ((CITY, -CITY, OUT, CITY), 1)], roads, grass, mud, water, coll, variants, hole,
                         [(a, b, w) for a, b, w, _ in segs])
    objs = [land]
    trees = []
    for i, (a, b, w, kind) in enumerate(segs):           # v2: the plan's roads outside the city tiles
        objs.append(strip(f"Rand_weg2_{i}", a, b, w, 0.04, asf, coll))
        if kind not in ("snelweg", "ring"):
            n_ = max(1, int(math.hypot(b[0] - a[0], b[1] - a[1]) / 12.0))
            ux, uy = (b[0] - a[0]) / math.hypot(b[0] - a[0], b[1] - a[1]), (b[1] - a[1]) / math.hypot(b[0] - a[0], b[1] - a[1])
            for k in range(n_):
                t = (k + rng.uniform(0.3, 0.7)) * 12.0
                for sd in (-1, 1):
                    px, py = a[0] + ux * t - uy * sd * (w / 2 + 3.0), a[1] + uy * t + ux * sd * (w / 2 + 3.0)
                    if cell(px, py) not in hole:
                        trees.append(dict(pos=(round(px, 2), round(py, 2), 0.0), proto=rng.randrange(6), yaw=rng.uniform(0, 360)))
    for ex in [e for e in plan["exits"] if not e["name"].startswith("Havenmond") and not (v2 and e["dir"] == "noord")]:
        x0, y0 = ex["at"]
        ux, uy = DIRS[ex["dir"]]
        # start on the city box edge, run out to the edge of the polder
        t1 = min((OUT - abs(x0)) / abs(ux) if ux else 1e9, (OUT - abs(y0)) / abs(uy) if uy else 1e9)
        if uy > 0:                                                    # northwards: to the dike, not into the sea
            t1 = min(t1, (COAST - y0) / uy)
        p0, p1 = (x0, y0), (x0 + ux * t1, y0 + uy * t1)
        w = WIDTH.get(ex["name"], 7.0)
        objs.append(strip(f"Rand_weg_{ex['dir']}", p0, p1, w, 0.04, asf, coll))
        if w > 10:                                                     # motorway: lane lines, a barrier in the middle
            for off in (-7.0, -3.5, 3.5, 7.0):
                objs.append(strip(f"Rand_lijn_{off}", p0, p1, 0.15, 0.045, line, coll, off=off))
            objs.append(strip("Rand_vangrail", p0, p1, 0.3, 0.75, rail, coll))
            for off in (-0.15, 0.15):                                  # the barrier's two faces, as low walls
                objs.append(wall(f"Rand_vangrail_{off}", p0, p1, off, 0.3, 0.75, rail, coll))
        else:                                                          # country road: edge lines, trees both sides
            for off in (-w / 2 + 0.3, w / 2 - 0.3):
                objs.append(strip(f"Rand_kant_{off}", p0, p1, 0.12, 0.045, line, coll, off=off))
            n = int(min(t1, 2500.0) / 12.0)
            for i in range(1, n):
                for s in (-1, 1):
                    t = i * 12.0 + rng.uniform(-1.0, 1.0)
                    px, py = x0 + ux * t - uy * s * (w / 2 + 3.0), y0 + uy * t + ux * s * (w / 2 + 3.0)
                    if cell(px, py) in extra:
                        continue
                    trees.append(dict(pos=(round(px, 2), round(py, 2), 0.0), proto=rng.randrange(6), yaw=rng.uniform(0, 360)))
    return objs, sloot, trees


def wall(name, p0, p1, off, z0, z1, mat, coll):
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    n = math.hypot(dx, dy)
    nx, ny = -dy / n * off, dx / n * off
    bm = bmesh.new()
    v = [bm.verts.new(p) for p in ((p0[0] + nx, p0[1] + ny, z0), (p1[0] + nx, p1[1] + ny, z0),
                                   (p1[0] + nx, p1[1] + ny, z1), (p0[0] + nx, p0[1] + ny, z1))]
    bm.faces.new(v)
    bs.uv_world(bm)
    return bs.mesh_obj(name, bm, mat, coll)


def export(objs, sloot, trees):
    import export_ue
    out = ROOT / "unreal" / "export" / "rand"
    out.mkdir(parents=True, exist_ok=True)
    real = export_ue.realize_all({"rand": objs, "rand_water": [sloot]})
    used = sorted({mt.name for g in real.values() for me, _ in g for mt in me.materials if mt})
    info = dict(yaw_deg=0.0, lamps=[], triangles={}, trees=trees,
                materials={n: export_ue.material_info(bpy.data.materials[n]) for n in used})
    for g in ("rand", "rand_water"):    # rand_water: the ditches, placed with the swimming contract (build_world_city)
        info["triangles"][g] = export_ue.export_group(g, real[g], out, {n: n for n in used})
    (out / "rand.json").write_text(json.dumps(info, indent=1, default=str), encoding="utf-8")
    print(f"[rand] export: {info['triangles']} triangles, {len(used)} materials, {len(trees)} trees", flush=True)


def main():
    a = parse()
    sc = st.setup(argparse.Namespace(samples=a.samples))
    objs, sloot, trees = build(sc.collection, random.Random(5), a.v2, [k for k in (pathlib.Path(a.holes[1:]).read_text().split() if a.holes.startswith("@") else a.holes.split(",")) if k])
    assert len(trees) > 200, f"only {len(trees)} trees along the country roads"
    print(f"[rand] {len(objs)} parts, {len(trees)} trees", flush=True)
    if a.export:
        export(objs, sloot, trees)
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    nrng = np.random.default_rng(7)
    resx, resy = (int(v) for v in a.res.split("x"))
    sc.render.resolution_x, sc.render.resolution_y = resx, resy
    cams = {"lucht": ((-1080.0, -60.0, 60.0), (-2200.0, -700.0, 0.0), 30),     # over the polder west of the city
            "weg": ((-1040.0, -152.0, 1.7), (-2000.0, -150.0, 0.0), 30),
            "sloot": ((-1300.0, -95.5, 1.7), (-1420.0, -100.5, -0.4), 30),
            "hoog": ((-1050.0, -200.0, 350.0), (-2200.0, -900.0, 0.0), 30)}     # v2: the field pattern from above       # along the ditch y = -100
    for name in [c for c in a.cams.split(",") if c in cams]:
        loc, tgt, f = cams[name]
        st.camera(sc, name, loc, tgt, f).data.clip_end = 60000.0    # the polder runs to 40 km
        st.render(sc, name, out, nrng, a.look, dict(building="rand"))


if __name__ == "__main__":
    main()
