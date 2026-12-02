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
import build_street as st  # noqa: E402

CITY, OUT = 1000.0, 6000.0
DIRS = dict(noord=(0, 1), zuid=(0, -1), west=(-1, 0), oost=(1, 0), zuidoost=(1 / math.sqrt(2), -1 / math.sqrt(2)))
WIDTH = {"Snelweg (later de reis)": 26.0}              # 2 x 2 lanes + verge; the others are 7 m country roads


def parse():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--samples", type=int, default=64)
    ap.add_argument("--res", default="1280x720")
    ap.add_argument("--cams", default="lucht,weg")
    ap.add_argument("--out", default=str(ROOT / "renders" / "stad" / "rand"))
    ap.add_argument("--look", default="AgX - Medium High Contrast")
    ap.add_argument("--export", action="store_true")
    return ap.parse_args(argv)


def quad_mesh(name, quads, z, mat, coll):
    """Flat quads [(x0, y0, x1, y1)] at height z, cut into 100 m cells (texture scale and Nanite clusters)."""
    bm = bmesh.new()
    for x0, y0, x1, y1 in quads:
        xs = np.unique(np.r_[np.arange(x0, x1, 100.0), x1])
        ys = np.unique(np.r_[np.arange(y0, y1, 100.0), y1])
        for a, c in zip(xs, xs[1:]):
            for b, d in zip(ys, ys[1:]):
                bm.faces.new([bm.verts.new(p) for p in ((a, b, z), (c, b, z), (c, d, z), (a, d, z))])
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.01)
    bs.uv_world(bm)
    o = bs.mesh_obj(name, bm, mat, coll)
    return o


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


def build(coll, rng):
    plan = json.loads((ROOT / "assets" / "city" / "stadsplan.json").read_text(encoding="utf-8"))
    grass = bs.lib("gras", "Rand_gras")
    asf = bs.lib("asfalt", "Rand_asfalt", dirt=0.3, wear=0.3)
    line = bs.simple("Rand_line", (0.80, 0.80, 0.76), 0.6, noise=0.4, scale=30.0)
    rail = bs.simple("Rand_rail", (0.55, 0.56, 0.57), 0.35, metallic=0.9)
    objs = [quad_mesh("Rand_polder", [(-OUT, -OUT, OUT, -CITY), (-OUT, CITY, OUT, OUT), (-OUT, -CITY, -CITY, CITY),
                                      (CITY, -CITY, OUT, CITY)], 0.0, grass, coll)]
    trees = []
    for ex in plan["exits"]:
        x0, y0 = ex["at"]
        ux, uy = DIRS[ex["dir"]]
        # start on the city box edge, run out to the edge of the polder
        t1 = min((OUT - abs(x0)) / abs(ux) if ux else 1e9, (OUT - abs(y0)) / abs(uy) if uy else 1e9)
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
                    trees.append(dict(pos=(round(px, 2), round(py, 2), 0.0), proto=rng.randrange(6), yaw=rng.uniform(0, 360)))
    return objs, trees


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


def export(objs, trees):
    import export_ue
    out = ROOT / "unreal" / "export" / "rand"
    out.mkdir(parents=True, exist_ok=True)
    real = export_ue.realize_all({"rand": objs})
    used = sorted({mt.name for me, _ in real["rand"] for mt in me.materials if mt})
    info = dict(yaw_deg=0.0, lamps=[], triangles={}, trees=trees,
                materials={n: export_ue.material_info(bpy.data.materials[n]) for n in used})
    info["triangles"]["rand"] = export_ue.export_group("rand", real["rand"], out, {n: n for n in used})
    (out / "rand.json").write_text(json.dumps(info, indent=1, default=str), encoding="utf-8")
    print(f"[rand] export: {info['triangles']} triangles, {len(used)} materials, {len(trees)} trees", flush=True)


def main():
    a = parse()
    sc = st.setup(argparse.Namespace(samples=a.samples))
    objs, trees = build(sc.collection, random.Random(5))
    assert len(trees) > 200, f"only {len(trees)} trees along the country roads"
    print(f"[rand] {len(objs)} parts, {len(trees)} trees", flush=True)
    if a.export:
        export(objs, trees)
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    nrng = np.random.default_rng(7)
    resx, resy = (int(v) for v in a.res.split("x"))
    sc.render.resolution_x, sc.render.resolution_y = resx, resy
    cams = {"lucht": ((-1400.0, -1400.0, 300.0), (-200.0, -200.0, 0.0), 30),
            "weg": ((-1040.0, -152.0, 1.7), (-2000.0, -150.0, 0.0), 30)}
    for name in [c for c in a.cams.split(",") if c in cams]:
        loc, tgt, f = cams[name]
        st.camera(sc, name, loc, tgt, f)
        st.render(sc, name, out, nrng, a.look, dict(building="rand"))


if __name__ == "__main__":
    main()
