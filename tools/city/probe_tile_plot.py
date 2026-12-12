"""Blender, read-only: which city-tile faces lie under a building plot and in front of it.
  blender -b --factory-startup -P tools/city/probe_tile_plot.py -- [--id parkeergarage] [--tiles -10_-1,-9_-1] [--export <dir>]
Imports unreal/export/stad2/tile_<t>.fbx, checks it lands on the tile json's bounds (city metres), then reports per zone
(inside the plot polygon of assets/city/stadsplan_v2.json, 0-4 m and 4-10 m in front of its front edge poly[1]->poly[2])
the face count, z min/max and the material names. Saves nothing.
"""
import argparse
import json
import math
import pathlib
import sys
from collections import defaultdict

import bpy

ROOT = pathlib.Path(__file__).resolve().parents[2]
ap = argparse.ArgumentParser()
ap.add_argument("--id", default="parkeergarage")
ap.add_argument("--tiles", default="-10_-1,-9_-1")
ap.add_argument("--export", default=str(ROOT / "unreal" / "export" / "stad2"))
ap.add_argument("--fbx", default="", help="probe these .fbx files (comma list) instead of the tiles")
a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])

plan = json.loads((ROOT / "assets" / "city" / "stadsplan_v2.json").read_text(encoding="utf-8"))
poly = next(p["poly"] for p in plan["buildings"] if p["id"] == a.id)
(fx, fy), (rx, ry) = poly[1], poly[2]
L = math.hypot(rx - fx, ry - fy)
ux, uy = (rx - fx) / L, (ry - fy) / L          # along the front
dx, dy = -uy, ux                                # into the depth (towards poly[0]'s side)
if (poly[0][0] - fx) * dx + (poly[0][1] - fy) * dy < 0:
    dx, dy = -dx, -dy


def inside(x, y, pg):
    c = False
    j = len(pg) - 1
    for i in range(len(pg)):
        xi, yi = pg[i]
        xj, yj = pg[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            c = not c
        j = i
    return c


def zone(x, y):
    if inside(x, y, poly):
        return "plot"
    s = (x - fx) * ux + (y - fy) * uy           # along the front
    d = -((x - fx) * dx + (y - fy) * dy)        # metres in front of the front edge (street side)
    if 0 <= s <= L:
        if 0 <= d < 4:
            return "front 0-4 m"
        if 4 <= d <= 10:
            return "front 4-10 m"
    return None


stats = defaultdict(lambda: dict(n=0, zmin=1e9, zmax=-1e9, mats=defaultdict(int)))
detail = []
srcs = a.fbx.split(",") if a.fbx else [str(pathlib.Path(a.export) / f"tile_{t}.fbx") for t in a.tiles.split(",")]
for f in srcs:
    t = pathlib.Path(f).stem
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(f))
    tj = pathlib.Path(f).with_suffix(".json")
    tb = json.loads(tj.read_text(encoding="utf-8")).get("bounds") if tj.exists() else None
    xs, ys = [], []
    for o in bpy.context.scene.objects:
        if o.type != "MESH":
            continue
        mw = o.matrix_world
        me = o.data
        for v in list(me.vertices)[::max(1, len(me.vertices) // 200)]:
            w = mw @ v.co
            xs.append(w.x)
            ys.append(w.y)
    print(f"[probe] tile {t}: json bounds {tb}, mesh x {min(xs):.1f}..{max(xs):.1f} y {min(ys):.1f}..{max(ys):.1f}", flush=True)
    for o in bpy.context.scene.objects:
        if o.type != "MESH":
            continue
        mw = o.matrix_world
        me = o.data
        vw = [mw @ v.co for v in me.vertices]
        for p in me.polygons:
            c = mw @ p.center
            z = zone(c.x, c.y)
            if not z and any(inside(vw[i].x, vw[i].y, poly) for i in p.vertices):
                z = "plot (big face, centre outside)"     # large ground faces reach into the plot
            if not z:
                continue
            m = me.materials[p.material_index].name if me.materials and p.material_index < len(me.materials) else "-"
            vs = [vw[i] for i in p.vertices]
            bx0, bx1 = min(v.x for v in vs), max(v.x for v in vs)
            by0, by1 = min(v.y for v in vs), max(v.y for v in vs)
            vz0, vz1 = min(v.z for v in vs), max(v.z for v in vs)
            near0 = vz0 <= 0.5 and vz1 >= -0.5 and any(bx0 <= x <= bx1 and by0 <= y <= by1 for x, y in poly)
            if z in ("plot", "plot (big face, centre outside)") or near0:
                nrm = (mw.to_3x3() @ p.normal).normalized()
                detail.append(f"{t} {m}: normal ({nrm.x:.2f}, {nrm.y:.2f}, {nrm.z:.2f}), z {vz0:.3f}..{vz1:.3f}, "
                              f"x {bx0:.2f}..{bx1:.2f} y {by0:.2f}..{by1:.2f}, area {p.area * mw.median_scale ** 2:.2f} m2"
                              f"{'  [bbox over plot, z~0]' if near0 else ''}")
            if not z:
                continue
            s = stats[z]
            s["n"] += 1
            s["zmin"] = min(s["zmin"], c.z)
            s["zmax"] = max(s["zmax"], c.z)
            s["mats"][m] += 1
print(f"[probe] plot {a.id}: front-left ({fx:.2f}, {fy:.2f}), front {L:.2f} m, poly {poly}", flush=True)
for z in ("plot", "plot (big face, centre outside)", "front 0-4 m", "front 4-10 m"):
    s = stats.get(z)
    if not s:
        print(f"[probe] {z}: no faces", flush=True)
        continue
    top = sorted(s["mats"].items(), key=lambda kv: -kv[1])[:8]
    print(f"[probe] {z}: {s['n']} faces, centre z {s['zmin']:.3f}..{s['zmax']:.3f} m, materials {top}", flush=True)
for d in detail[:60]:
    print(f"[probe]   face {d}", flush=True)
print(f"[probe] {len(detail)} detail faces", flush=True)
