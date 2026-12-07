"""Stad v2: the approved sea front (zee_models.py, review 03-12) into the Wereld, along the stadsplan_v2 coast.

zee_models builds in a local frame (dike crown along x at y = 0, sea at +y). Here that frame is bent onto the plan:
every vertex of a local part gets y += C(x), C = the plan coast line (clamped flat past its ends), so the dike crown
follows the coast. The parts that have plan coordinates of their own (the two piers from the plan outlines, their
lights and armour rock, the Voorhaven quays, the land strip up to the polder, the sea) are built in the plan frame.

  beach + groynes + strandpalen   west of the Voorhaven (x < -800), dressing only in front of the city (x > -2600)
  basalt setting                  east of it (x > 700)
  Voorhaven                       open water x -800..700 from y 1000 to the sea, between the pier roots
  sea                             one water plane at the city water line (-1.07 m) from y 1100 to the horizon
Polder ground stops at y = 1100 (rand.py COAST, polder tiles j <= 10); between there and the dike toe a grass strip.

Run: blender -b --factory-startup -P tools/city/zee_export.py -- [--x0 -1400 --x1 1100]
  -> unreal/export/zee/ zee.fbx, zee_stenen.fbx (armour rock), zee_water.fbx, zee.json (LAB_BUILDING=zee import_basis)
tile_guard checks the land groups before anything is written.
"""
import argparse
import json
import math
import pathlib
import random
import sys

import bpy
import bmesh
import numpy as np
from mathutils import Matrix

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "city"))
sys.path.insert(0, str(ROOT / "tools" / "district"))
import zee_models as zm  # noqa: E402  (ring_models puts tools/facade, street ... on sys.path)
from zee_models import bs, st, groen  # noqa: E402
import export_ue  # noqa: E402
import tile_guard  # noqa: E402

SEA = -1.07                      # the city water line (swim system: "water line -107 cm")
COAST = 1100.0                   # polder ground (rand.py, polder tiles) stops here
HAVEN = (-800.0, 700.0, 1000.0)  # Voorhaven x0, x1 and its south edge (stadsplan_v2 water "Voorhaven")
FAR = 40000.0
DRESS = (-2600.0, 2600.0)        # groynes, stairs, fence, beach dressing only in front of the city
PIERS = dict(                    # centre lines through the stadsplan_v2 pier outlines (root on the coast, head at the mouth)
    W=[(-822, 1130), (-800, 1250), (-735, 1370), (-620, 1460), (-470, 1520), (-285, 1560)],
    O=[(722, 1130), (690, 1265), (600, 1380), (470, 1465), (260, 1535), (70, 1572)])
PLAN = json.loads((ROOT / "assets" / "city" / "stadsplan_v2.json").read_text(encoding="utf-8"))
CX, CY = (np.array(v, float) for v in zip(*PLAN["coast"]))


def C(x):
    return np.interp(x, CX, CY)


def parse():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--x0", type=float, default=-10000.0)
    ap.add_argument("--x1", type=float, default=10000.0)
    ap.add_argument("--out", default=str(ROOT / "unreal" / "export" / "zee"))
    return ap.parse_args(argv)


def cap(name, x, prof, m, coll):
    """Close the open end of the dike at x (local frame) with one face down to the sea bed."""
    bm = bmesh.new()
    pts = [(x, y, z) for y, z in prof] + [(x, prof[-1][0], -8.0), (x, prof[0][0], -8.0)]
    bm.faces.new([bm.verts.new(p) for p in pts])
    bs.uv_world(bm)
    return bs.mesh_obj(name, bm, m, coll)


def quads(name, rects, z, m, coll, uv=True):
    bm = bmesh.new()
    for x0, y0, x1, y1 in rects:
        bm.faces.new([bm.verts.new(p) for p in ((x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z))])
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.01)
    if uv:
        bs.uv_world(bm)
    else:   # the sea's material is world-projected: no 24 km world UVs (16-bit in UE, suspected of the edge lines)
        bm.loops.layers.uv.new()
    return bs.mesh_obj(name, bm, m, coll)


SAND = [(23, 3.0), (30, 2.6), (60, 1.6), (100, 0.2), (140, -1.2), (220, -3.0), (320, -8.0)]


def sand_dz(x, y):
    """Bars and runnels on the beach (+-0.4 m, none at the dike foot): the waterline wanders instead of a ruled line."""
    w = float(np.clip((y - 40.0) / 40.0, 0, 1) * np.clip((260.0 - y) / 60.0, 0, 1))
    return w * (0.3 * math.sin(x / 37.0 + 1.3) * math.sin(x / 91.0 + 0.4) + 0.14 * math.sin(x / 13.0 + y / 21.0)
                + 0.08 * math.sin(x / 5.3 - y / 7.0))


def beach_strip(m, coll, x0, x1):
    """The beach from the dike foot into the sea on a 4 m grid: dry pale sand, darker wet sand from 1 m above the
    water line down, and a broken foam line where the water meets it."""
    ys = list(np.arange(23.0, 180.0, 3.0)) + list(np.arange(180.0, 321.0, 10.0))
    yp, zp = zip(*SAND)
    nx = max(1, int(math.ceil((x1 - x0) / 4.0)))
    bm = bmesh.new()
    rows = []
    for i in range(nx + 1):
        x = x0 + (x1 - x0) * i / nx
        rows.append([bm.verts.new((x, y, float(np.interp(y, yp, zp)) + sand_dz(x, y))) for y in ys])
    for i in range(nx):
        for j in range(len(ys) - 1):
            f = bm.faces.new((rows[i][j], rows[i + 1][j], rows[i + 1][j + 1], rows[i][j + 1]))
            f.material_index = 0 if f.calc_center_median().z > SEA + 1.5 else 1   # v4: wider wet band (was +1.0, unseen)
    bm.normal_update()
    bs.uv_world(bm)
    o = bs.mesh_obj(f"Z_strandv2_{x0:.0f}", bm, m["zand"], coll)
    o.data.materials.append(m["natzand"])
    foam(m, coll, x0, x1, yp, zp)
    return o


def foam(m, coll, x0, x1, yp, zp):
    """Surf: a broken band of foam on the water just off the waterline, and a thinner one over the bar further out."""
    bm = bmesh.new()
    for line, base in ((0, 0.0), (1, 38.0)):
        x = x0
        while x < x1:
            L = 12.0 + 20.0 * (0.5 + 0.5 * math.sin(x * 0.7 + line))
            for k in range(int(L / 2.0)):
                xa, xb = x + k * 2.0, x + (k + 1) * 2.0
                if xb > x1:
                    break
                yw = [next(y for y in np.arange(60.0, 300.0, 0.5)
                           if float(np.interp(y, yp, zp)) + sand_dz(xx, y) < SEA) + base for xx in (xa, xb)]
                wd = (4.0 if line == 0 else 2.0) * (1.0 + 0.5 * math.sin(xa * 0.31 + line * 2))   # v4: 1.2 m was sub-pixel at 200 m
                bm.faces.new([bm.verts.new(p) for p in ((xa, yw[0], SEA + 0.14), (xb, yw[1], SEA + 0.14),
                                                        (xb, yw[1] + wd, SEA + 0.14), (xa, yw[0] + wd, SEA + 0.14))])
            x += L + 2.0 + 5.0 * (0.5 + 0.5 * math.sin(x * 1.3 + line))
    bs.uv_world(bm)
    return bs.mesh_obj(f"Z_schuim_{x0:.0f}", bm, m["schuim"], coll)


def local_parts(m, coll, x0, x1, rng):
    """The dike in the local frame: beach west of the Voorhaven, basalt east, both closed where they stop."""
    beach = [(23, 3.0), (30, 2.6), (60, 1.6), (100, 0.2), (140, -1.2), (220, -3.0), (320, -8.0)]
    for lo, hi, is_beach in ((x0, min(x1, HAVEN[0]), True), (max(x0, HAVEN[1]), x1, False)):
        if hi - lo < 10:
            continue
        zm.dike(m, coll, lo, hi, is_beach)
        # the review's crown path is one box and the fence wires one straight line from end to end: bent onto the coast
        # only their ends follow it (07-12: the path lay beside the crown with the sea showing through). Remade in 4 m
        # and 10 m pieces.
        for nm in (f"Z_fiets{lo}", f"Z_raster{lo}"):
            bpy.data.objects.remove(bpy.data.objects[nm])
        groen.strip(f"Z_fiets2_{lo:.0f}", [(-1.6, zm.CREST + 0.04), (1.6, zm.CREST + 0.04)], lo, hi, 4.0, m["fiets"], coll)
        xs = list(np.arange(lo, hi, 10.0)) + [hi]
        zm._curve(f"Z_raster2_{lo:.0f}", [[(x, 4.2, zm.CREST - 0.15 + z, 0.003) for x in xs] for z in (0.3, 0.6, 0.9)],
                  m["hek"], coll, res=0)
        if is_beach:              # the review's straight 10 m strip -> beach() (waterline, wet sand, foam)
            bpy.data.objects.remove(bpy.data.objects[f"Z_strand{lo}"])
            beach_strip(m, coll, lo, hi)
        else:
            groen.strip(f"Z_talud{lo:.0f}", [(42, -2.5), (60, -8.0)], lo, hi, 20.0, m["basalt"], coll)
        prof = zm.DIKE[:5] + (beach if is_beach else [(23, 3.0), (35, -0.6), (42, -2.5), (60, -8.0)])
        for x in (lo, hi):
            if HAVEN[0] - 1 <= x <= HAVEN[1] + 1:
                cap(f"Z_eind{x:.0f}", x, prof, m["beton"], coll)
    # the long fence and the beach dressing only where anyone will see them (thousands of small parts otherwise)
    for x in range(int(max(x0, DRESS[0])) // 200 * 200, int(min(x1, HAVEN[0])), 200):
        if x < HAVEN[0] - 80:
            zm.groyne(m, coll, x, rng)
    one, groen.one = groen.one, lambda *a, **k: None       # the shell grit is thousands of scan copies: left out
    try:
        zm.beach_dressing(m, coll, max(x0, DRESS[0]), min(x1, HAVEN[0] - 40), rng)
    finally:
        groen.one = one
    for o in [o for o in coll.objects if o.name.startswith("Z_vloedlijn")]:   # 07-12: read as dark seams in Unreal
        bpy.data.objects.remove(o)
    for x in (-1500, -1000, 900, 1500):
        if x0 + 5 < x < x1 - 5:
            zm.dike_stairs(m, coll, x)
    if x0 < -1000 < x1:
        zm.vuurtoren("Z_vuurtoren", (-1000.0, -12.0, 4.0), m, coll)
        bs.slab("Z_vuurtorenerf", (-1008, -20, 3.6), (-992, -4, 4.0), m["beton"], coll=coll)


def plan_parts(m, coll, x0, x1, rng):
    """Piers with their lights, the Voorhaven quays and the grass strip from the polder edge to the dike toe."""
    rocks = []
    for k, ctrl in PIERS.items():
        if not x0 < ctrl[0][0] < x1:
            continue
        p = zm.pier(f"Z_pier{k}", ctrl, m, coll, rng)
        zm.havenlicht(f"Z_licht{k}", (*p["path"][-1], 4.6), "groen" if k == "W" else "rood", m, coll)
        rocks += p["talud"] + [p["kop"]]
    for x, s in ((HAVEN[0], -1), (HAVEN[1], 1)):                 # quay walls of the Voorhaven up to the dike end
        if x0 < x < x1:
            bs.slab(f"Z_kade{s}", (min(x, x + s * 12), HAVEN[2], -8.0), (max(x, x + s * 12), C(x) - 20, 0.3),
                    m["beton"], coll=coll)
    xs = np.arange(x0, x1 + 1e-6, 20.0)
    strip = [(a, COAST, b, C((a + b) / 2) - 33.5) for a, b in zip(xs, xs[1:])
             if b <= HAVEN[0] - 12 or a >= HAVEN[1] + 12]
    if strip:
        quads("Z_achterland", strip, 0.0, m["zode"], coll)
    return rocks


def armour(talud, protos, m, rng, dens=0.12):
    """Armour rock on the pier slopes above the water: scan boulders, own random points (the review used a geometry
    nodes scatter; its instances do not survive export). Returns [(mesh copy, matrix)] for the export."""
    items = []
    for o in talud:
        me = o.data
        for f in me.polygons:
            n = np.random.default_rng(rng.randrange(1 << 30)).poisson(f.area * dens)
            vs = [o.matrix_world @ me.vertices[i].co for i in f.vertices]
            for _ in range(n):
                a, b = rng.random(), rng.random()
                if len(vs) == 4:
                    p = (vs[0] * (1 - a) + vs[1] * a) * (1 - b) + (vs[3] * (1 - a) + vs[2] * a) * b
                else:
                    if a + b > 1:
                        a, b = 1 - a, 1 - b
                    p = vs[0] + (vs[1] - vs[0]) * a + (vs[-1] - vs[0]) * b
                if p.z < -2.0:                     # under the water line: nobody sees it
                    continue
                src = rng.choice(protos)
                mw = (Matrix.Translation(p) @ Matrix.Rotation(rng.uniform(0, 6.283), 4, "Z")
                      @ Matrix.Rotation(rng.uniform(-0.6, 0.6), 4, "X") @ Matrix.Scale(rng.uniform(0.7, 1.2), 4))   # scans: real size
                c = src.copy()
                c.materials.clear()
                c.materials.append(m["steen"])
                items.append((c, mw))
    return items


def lowpoly(me, tris=1500):
    """A decimated copy of a scan mesh (LOD2 is ~50k tris: 1300 rocks made 67M triangles)."""
    o = bpy.data.objects.new("tmp_" + me.name, me)
    bpy.context.scene.collection.objects.link(o)
    d = o.modifiers.new("dec", "DECIMATE")
    d.ratio = min(1.0, tris / max(1, sum(len(pl.vertices) - 2 for pl in me.polygons)))
    dg = bpy.context.evaluated_depsgraph_get()
    out = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
    bpy.data.objects.remove(o)
    return out


def stones(rng, n=6):
    """Angular quarry stone for the armour rock (the review's boulder scans are not on this PC): jittered icospheres,
    flat-shaded, about 1.2 x 1.0 x 0.75 m before the scatter's scale."""
    out = []
    for k in range(n):
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.6)
        for v in bm.verts:
            v.co *= rng.uniform(0.8, 1.15)
            v.co.x *= 1.2
            v.co.z *= 0.75
        bmesh.ops.planar_faces(bm, faces=bm.faces, iterations=3, factor=0.6)
        bs.uv_world(bm)
        me = bpy.data.meshes.new(f"Z_steen{k}")
        bm.to_mesh(me)
        out.append(me)
    return out


def bend(items):
    """Local frame -> plan: y += C(x) per vertex (the coast turns < 5 degrees: verticals stay vertical)."""
    for me, mw in items:
        me.transform(mw)
        co = np.empty(len(me.vertices) * 3)
        me.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        co[:, 1] += C(co[:, 0])
        me.vertices.foreach_set("co", co.ravel())
        me.update()
    return [(me, Matrix.Identity(4)) for me, _ in items]


def sea(coll, x0, x1):
    """The water: the sea from the polder edge to the horizon in 1 km quads, and the Voorhaven."""
    mw = bpy.data.materials.get("Canal_water") or bs.simple("Canal_water", (0.02, 0.04, 0.05), 0.05)
    ks = np.arange(-FAR, FAR + 1, 1000.0)
    ys = np.r_[COAST, np.arange(2000.0, FAR + 1, 1000.0)]
    # v4: 100 m quads off the coast (x +-12 km, to y 4 km): the 1 km triangles showed their edges in the near water
    near = lambda a, c: -12000.0 <= a < 12000.0 and c < 4000.0  # noqa: E731
    rects = [(a, c, b, d) for a, b in zip(ks, ks[1:]) for c, d in zip(ys, ys[1:]) if not near(a, c)]
    fx, fy = np.arange(-12000.0, 12001.0, 100.0), np.r_[COAST, np.arange(1200.0, 4001.0, 100.0)]
    rects += [(a, c, b, d) for a, b in zip(fx, fx[1:]) for c, d in zip(fy, fy[1:])]
    rects.append((HAVEN[0], HAVEN[2], HAVEN[1], COAST))
    # v6: the harbour basins (stadsplan_v2 water) get the sea too: the city's dark canal water there met it in a hard band
    rects += [(-640.0, 790.0, -420.0, HAVEN[2]), (180.0, 770.0, 420.0, HAVEN[2]), (560.0, 890.0, 760.0, HAVEN[2])]
    return quads("Z_zeewater", rects, SEA + 0.06, mw, coll, uv=False)   # the city's water plane lies at SEA under it: z-fight lines


def main():
    a = parse()
    sc = st.setup(argparse.Namespace(samples=16))
    rng = random.Random(12)
    loc, plan = (bpy.data.collections.new(n) for n in ("Z_lokaal", "Z_plan"))
    for c in (loc, plan):
        sc.collection.children.link(c)
    m = zm.M()
    # 07-12 test: the review's Z_kern (a noise node tree) came out white in Unreal and the basalt scan brown on the
    # boulders: pier core and armour rock both a dark grey stone scan
    m["kern"] = m["steen"] = bs.lib("beton", "Z_breuksteen", color=(0.42, 0.44, 0.5))   # "basalt" is brown cobbles
    # coordinator 07-12: Dutch North Sea sand is pale grey-beige, not yellow; wet sand darker below the drift line
    m["zand"] = bs.lib("zand", "Z_zand2", color=(0.82, 0.86, 0.95))       # coast_sand_01 is yellow: tint towards grey
    m["natzand"] = bs.lib("zand", "Z_natzand", color=(0.2, 0.21, 0.23))   # v6: darker still (coordinator; M_Scan has no gloss knob)
    m["schuim"] = bs.simple("Z_schuim2", (0.75, 0.77, 0.76), 0.8)
    bs.matlib.set_knobs(m["zode"], color=(0.12, 0.18, 0.07))   # v7: the dike ground beyond the blades read mint green
    local_parts(m, loc, a.x0, a.x1, rng)
    talud = plan_parts(m, plan, a.x0, a.x1, rng)
    water = sea(plan, a.x0, a.x1)
    # v7: the Poly Haven boulder scans (fetched 07-12 with Rafi's ok) instead of the icospheres, on the grey stone scan
    protos = [lowpoly(o.data) for o in zm.rocks().objects]
    objs = lambda c: [o for o in c.all_objects if o.type in ("MESH", "CURVE") and o is not water]  # noqa: E731
    real = export_ue.realize_all({"lokaal": objs(loc), "zee": objs(plan), "zee_water": [water]})
    real["zee"] += bend(real.pop("lokaal"))
    real["zee_stenen"] = armour(talud, protos, m, rng)
    bounds = (a.x0, HAVEN[2], a.x1, 1700.0)
    bad = tile_guard.check("zee", bounds, {g: real[g] for g in ("zee", "zee_stenen")})
    for msg in bad:
        print(f"[zee] GUARD {msg}", flush=True)
    if bad:
        raise SystemExit(f"[zee] tile_guard: {len(bad)} problems, nothing exported")
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    used = sorted({mt.name for g in real.values() for me, _ in g for mt in me.materials if mt})
    info = dict(yaw_deg=0.0, lamps=[], triangles={}, range=[a.x0, a.x1], sea=SEA,
                materials={n: export_ue.material_info(bpy.data.materials[n]) for n in used})
    for g in ("zee", "zee_stenen", "zee_water"):
        info["triangles"][g] = export_ue.export_group(g, real[g], out, {n: n for n in used})
    (out / "zee.json").write_text(json.dumps(info, indent=1, default=str), encoding="utf-8")
    print(f"[zee] export x {a.x0:.0f}..{a.x1:.0f}: {info['triangles']} triangles, {len(used)} materials", flush=True)


main()
