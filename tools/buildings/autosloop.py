"""Stad stap 4b: de autosloop op het bedrijventerrein (90 x 70 m), speelbaar (onderdelen, auto's laten verdwijnen).

Run: blender -b --factory-startup -P tools/buildings/autosloop.py -- [--samples 128] [--res 1920x1080] [--cams all]
         [--out renders/stad/autosloop] [--save] [--export]
--export writes unreal/export/autosloop/ (one Nanite mesh in the city frame + "props": the downloaded wrecks, tyres,
rims, drums and concrete blocks (assets/props_ext, ext_props.py), stacked wrecks up to three high).

Layout (local m): x along the front (the road, y = 0, facing -y), y to the back.
- A 2.6 m fence of corrugated steel sheets on posts round the yard, barbed wire on top, a sliding gate with a sign.
- Ground of compacted gravel with oil stains and puddles, a concrete apron in front of the hall.
- The dismantling hall at the back-east: steel frame, ribbed cladding, three open bays, a two-post car lift inside.
- Office: two stacked portacabins with an outside steel stair, a weighbridge in front of it.
- Rows of real wreck models along the fence, rows of old tyres, rims, oil drums, three shipping containers, a car press.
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
from mathutils import Matrix, Vector

ROOT = pathlib.Path(__file__).resolve().parents[2]
for sub in ("facade", "room", "lookdev", "materials", "aging", "buildings"):
    sys.path.insert(0, str(ROOT / "tools" / sub))
import build_shed as bs  # noqa: E402
import build_street as st  # noqa: E402
import ext_props  # noqa: E402
import gevel  # noqa: E402
from politie import B  # noqa: E402

L, DP = 90.0, 70.0
FENCE = 2.6
GATE = (8.0, 18.0)                    # gate opening in the front fence (x)
HALL = (55.0, 87.0, 45.0, 67.0, 7.0)  # x0, x1, y0, y1, eaves


def parse():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--samples", type=int, default=128)
    ap.add_argument("--res", default="1920x1080")
    ap.add_argument("--cams", default="all")
    ap.add_argument("--out", default=str(ROOT / "renders" / "stad" / "autosloop"))
    ap.add_argument("--look", default="AgX - Medium High Contrast")
    ap.add_argument("--save", action="store_true")
    ap.add_argument("--export", action="store_true")
    return ap.parse_args(argv)


class M:
    def __init__(self, mats):
        self.sheet = bs.lib("metaal_roestig", "As_sheet")
        self.sheet2 = bs.lib("metaal_geverfd", "As_sheet2", color=(0.20, 0.30, 0.22), wear=0.6, dirt=0.6, rust=0.6)
        self.post = bs.lib("metaal_geverfd", "As_post", color=(0.10, 0.10, 0.10), wear=0.5, dirt=0.5, rust=0.5)
        self.gravel = bs.lib("asfalt", "As_gravel", dirt=0.9, wear=0.9)
        self.apron = bs.lib("beton", "As_apron", color=(0.50, 0.49, 0.46), dirt=0.8, wear=0.7)
        self.clad = bs.lib("metaal_geverfd", "As_clad", color=(0.55, 0.55, 0.52), wear=0.4, dirt=0.6, rust=0.3)
        self.cabin = bs.lib("metaal_geverfd", "As_cabin", color=(0.82, 0.80, 0.74), wear=0.4, dirt=0.6, rust=0.2)
        self.blue = bs.lib("metaal_geverfd", "As_container_b", color=(0.08, 0.20, 0.40), wear=0.5, dirt=0.5, rust=0.5)
        self.red = bs.lib("metaal_geverfd", "As_container_r", color=(0.50, 0.10, 0.06), wear=0.5, dirt=0.5, rust=0.5)
        self.green = bs.lib("metaal_geverfd", "As_container_g", color=(0.10, 0.28, 0.14), wear=0.5, dirt=0.5, rust=0.5)
        self.yellow = bs.lib("metaal_geverfd", "As_yellow", color=(0.85, 0.62, 0.05), wear=0.5, dirt=0.5, rust=0.3)
        self.oil = bs.simple("As_oil", (0.01, 0.01, 0.012), 0.08)
        self.water = bs.simple("As_puddle", (0.04, 0.045, 0.05), 0.02)
        self.wire = bs.simple("As_wire", (0.35, 0.35, 0.36), 0.4, metallic=0.9)
        self.white = bs.simple("As_white", (0.85, 0.85, 0.82), 0.5)
        self.black = bs.simple("As_black", (0.03, 0.03, 0.03), 0.5)
        self.glass = mats["glass"]
        self.room = mats["room"]


def cyl(b, n, x, y, z0, z1, r, mat, segs=16, axis="Z"):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r, radius2=r, depth=z1 - z0)
    if axis == "X":
        bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi / 2, 3, "Y"))
    bmesh.ops.translate(bm, verts=bm.verts, vec=(x, y, (z0 + z1) / 2))
    bs.uv_world(bm)
    o = bs.mesh_obj(b.name(n), bm, mat, b.coll)
    o.data.shade_smooth()
    b.objs.append(o)
    return o


def corrugated(b, p0, p1, z0, z1, mat, pitch=0.076, depth=0.03):
    """One corrugated sheet from p0 to p1 (plan), z0..z1: a zigzag strip, solidified to 1 mm."""
    n = max(2, int(math.dist(p0, p1) / pitch))
    dx, dy = (p1[0] - p0[0]) / n, (p1[1] - p0[1]) / n
    ln = math.hypot(dx, dy)
    nx, ny = dy / ln * depth, -dx / ln * depth
    bm = bmesh.new()
    lo, hi = [], []
    for i in range(n + 1):
        o = 1.0 if i % 2 else 0.0
        x, y = p0[0] + dx * i + nx * o, p0[1] + dy * i + ny * o
        lo.append(bm.verts.new((x, y, z0)))
        hi.append(bm.verts.new((x, y, z1)))
    for i in range(n):
        bm.faces.new((lo[i], lo[i + 1], hi[i + 1], hi[i]))
    bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=0.002)
    bs.uv_world(bm)
    o = bs.mesh_obj(b.name("Sheet"), bm, mat, b.coll)
    b.objs.append(o)
    return o


def fence(b, m, rng):
    """Corrugated sheets (ribs every 0.15 m) on posts every 2.5 m, barbed wire on arms, the gate in the front."""
    sides = [((0, 0), (L, 0)), ((L, 0), (L, DP)), ((L, DP), (0, DP)), ((0, DP), (0, 0))]
    for (ax, ay), (cx, cy) in sides:
        n = math.dist((ax, ay), (cx, cy))
        dx, dy = (cx - ax) / n, (cy - ay) / n
        for t in np.arange(0.0, n, 2.5):
            x, y = ax + dx * t, ay + dy * t
            if ay == 0 and cy == 0 and GATE[0] < x < GATE[1]:
                continue
            b.box("Post", (x - 0.05, y - 0.05, 0.0), (x + 0.05, y + 0.05, FENCE + 0.5), m.post)
            ox, oy = dy * 0.35, -dx * 0.35                       # wire arm leaning out
            b.box("Arm", (min(x, x + ox) - 0.02, min(y, y + oy) - 0.02, FENCE + 0.45), (max(x, x + ox) + 0.02,
                  max(y, y + oy) + 0.02, FENCE + 0.5), m.post)
        for t0 in np.arange(0.0, n, 1.05):                      # sheets, 1.05 m wide, every one a bit different
            t1 = min(n, t0 + 1.05)
            xa, ya, xb, yb = ax + dx * t0, ay + dy * t0, ax + dx * t1, ay + dy * t1
            if ay == 0 and cy == 0 and GATE[0] - 0.1 < (xa + xb) / 2 < GATE[1] + 0.1:
                continue
            mat = m.sheet if rng.random() < 0.7 else m.sheet2
            corrugated(b, (xa, ya), (xb, yb), 0.05, FENCE - rng.uniform(0.0, 0.12), mat)
        for h in (FENCE + 0.15, FENCE + 0.3, FENCE + 0.45):    # barbed wire strands
            ox, oy = dy * 0.35 * (h - FENCE) / 0.45, -dx * 0.35 * (h - FENCE) / 0.45
            b.box("Wire", (min(ax, cx) + ox - 0.008, min(ay, cy) + oy - 0.008, h),
                  (max(ax, cx) + ox + 0.008, max(ay, cy) + oy + 0.008, h + 0.016), m.wire)
    # sliding gate: a steel frame with mesh, open half way, on a rail; a sign over the entrance
    g0, g1 = GATE
    gx = g0 + (g1 - g0) * 0.5
    b.box("Gate_rail", (g0 - 10.0, -0.3, 0.0), (g1, -0.2, 0.05), m.post)
    x0 = gx - (g1 - g0)                                         # the gate leaf, slid half open to the west
    b.box("Gate_frame", (x0, -0.45, 0.1), (x0 + (g1 - g0), -0.35, 0.2), m.post)
    b.box("Gate_frame", (x0, -0.45, 2.3), (x0 + (g1 - g0), -0.35, 2.4), m.post)
    for x in np.arange(x0, x0 + (g1 - g0) + 0.01, 0.2):
        b.box("Gate_bar", (x - 0.012, -0.42, 0.2), (x + 0.012, -0.38, 2.3), m.post)
    for x in (g0 - 0.15, g1 + 0.05):
        b.box("Gate_post", (x, -0.15, 0.0), (x + 0.15, 0.15, 4.2), m.post)
    b.box("Sign", (g0, -0.2, 3.4), (g1, -0.1, 4.2), m.yellow)
    b.box("Sign_text", (g0 + 0.6, -0.22, 3.6), (g1 - 0.6, -0.2, 4.0), m.black)


def hall(b, m):
    x0, x1, y0, y1, E = HALL
    rise = 1.5
    for x in np.arange(x0, x1 + 0.1, 8.0):                    # portal frames
        for y in (y0, y1):
            b.box("Hall_col", (x - 0.15, y - 0.15, 0.0), (x + 0.15, y + 0.15, E), m.post)
    b.box("Hall_back", (x0, y1 - 0.1, 0.0), (x1, y1, E), m.clad)            # back wall closed
    for x in (x0, x1):
        b.box("Hall_side", (x - 0.05, y0, 0.0), (x + 0.05, y1, E), m.clad)
    bays = [(x0 + 1.0 + i * (x1 - x0 - 2.0) / 3, x0 + 1.0 + (i + 1) * (x1 - x0 - 2.0) / 3) for i in range(3)]
    b.box("Hall_front_top", (x0, y0 - 0.1, 5.0), (x1, y0, E), m.clad)
    for a, c in zip([x0] + [bb[1] - 0.6 for bb in bays], [bb[0] + 0.6 for bb in bays] + [x1]):
        if c > a:
            b.box("Hall_front", (a, y0 - 0.1, 0.0), (c, y0, 5.0), m.clad)
    for x in np.arange(x0, x1, 0.25):                         # ribs on the cladding (front)
        b.box("Hall_rib", (x, y0 - 0.14, 5.0), (x + 0.05, y0 - 0.1, E), m.clad)
    # roof: a shallow saddle, ridge along x
    yc = (y0 + y1) / 2
    for ya, sgn in ((y0 - 0.4, 1), (y1 + 0.4, -1)):
        bm = bmesh.new()
        v = [bm.verts.new(p) for p in ((x0 - 0.4, ya, E), (x1 + 0.4, ya, E), (x1 + 0.4, yc, E + rise), (x0 - 0.4, yc, E + rise))]
        bm.faces.new(v if sgn > 0 else v[::-1])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=0.12)
        bs.uv_world(bm)
        o = bs.mesh_obj(b.name("Hall_roof"), bm, m.clad, b.coll)
        b.objs.append(o)
    for x in (x0, x1):                                        # gable triangles
        bm = bmesh.new()
        v = [bm.verts.new(p) for p in ((x, y0, E), (x, y1, E), (x, yc, E + rise))]
        bm.faces.new(v)
        bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=0.1)
        bs.uv_world(bm)
        b.objs.append(bs.mesh_obj(b.name("Hall_gable"), bm, m.clad, b.coll))
    b.box("Hall_floor", (x0, y0 - 6.0, -0.05), (x1, y1, 0.05), m.apron)
    # a two-post car lift in the middle bay, a work bench and a parts rack along the back
    lx = (bays[1][0] + bays[1][1]) / 2
    for s in (-1, 1):
        b.box("Lift_post", (lx + s * 1.6 - 0.15, yc - 0.2, 0.05), (lx + s * 1.6 + 0.15, yc + 0.2, 4.2), m.yellow)
        b.box("Lift_arm", (lx + s * 1.6 - 0.05 * s - (0.9 if s > 0 else 0), yc - 1.2, 1.4),
              (lx + s * 1.6 + (0.9 if s < 0 else 0), yc + 1.2, 1.5), m.yellow)
    b.box("Bench", (x0 + 2.0, y1 - 1.0, 0.0), (x0 + 8.0, y1 - 0.2, 0.9), m.post)
    for k in range(4):
        b.box("Rack", (x0 + 12.0 + k * 0.02, y1 - 0.8, 0.5 + k * 0.6), (x1 - 3.0, y1 - 0.2, 0.55 + k * 0.6), m.post)


def office(b, m):
    """Two stacked portacabins (12 x 3 m) with windows, an outside stair, a weighbridge in front."""
    x0, y0 = 24.0, 6.0
    for k in range(2):
        z = k * 2.9
        b.box("Cabin", (x0, y0, z + 0.2), (x0 + 12.0, y0 + 3.0, z + 2.9), m.cabin)
        for x in np.arange(x0 + 0.1, x0 + 12.0, 0.3):
            b.box("Cabin_rib", (x, y0 - 0.03, z + 0.25), (x + 0.08, y0, z + 2.85), m.cabin)
        for xw in (x0 + 2.0, x0 + 5.0, x0 + 9.0):
            b.box("Cabin_win", (xw, y0 - 0.06, z + 1.1), (xw + 1.4, y0 - 0.03, z + 2.2), m.glass)
            b.box("Cabin_dark", (xw, y0 + 0.05, z + 1.1), (xw + 1.4, y0 + 0.08, z + 2.2), m.room)
            if k == 0:                                         # bars on the ground floor windows
                for xb in np.arange(xw + 0.1, xw + 1.4, 0.15):
                    b.box("Cabin_bar", (xb - 0.01, y0 - 0.1, z + 1.05), (xb + 0.01, y0 - 0.08, z + 2.25), m.post)
        b.box("Cabin_door", (x0 + 7.0, y0 - 0.05, z + 0.25), (x0 + 7.9, y0 - 0.02, z + 2.3), m.post)
    b.box("Cabin_feet", (x0, y0, 0.0), (x0 + 12.0, y0 + 3.0, 0.2), m.post)
    # stair to the upper cabin and its landing
    for s in range(15):
        z = (s + 1) * 2.9 / 15
        b.box("Stair", (x0 + 9.0 - s * 0.27 - 0.27, y0 - 1.4, z - 0.05), (x0 + 9.0 - s * 0.27, y0 - 0.2, z), m.post)
    b.box("Landing", (x0 + 4.4, y0 - 1.4, 2.85), (x0 + 9.0, y0 - 0.2, 2.95), m.post)
    b.box("Handrail", (x0 + 4.4, y0 - 1.45, 3.9), (x0 + 9.0, y0 - 1.38, 3.95), m.yellow)
    # weighbridge: a steel deck with kerbs, a display on a pole
    b.box("Weigh", (8.0, 4.0, 0.0), (11.0, 22.0, 0.15), m.post)
    b.box("Weigh_display", (11.5, 12.0, 2.0), (12.3, 12.1, 2.6), m.black)
    b.box("Weigh_pole", (11.85, 12.05, 0.0), (11.95, 12.15, 2.0), m.post)


def ground(b, m, rng):
    b.box("Yard", (0.0, 0.0, -0.1), (L, DP, 0.0), m.gravel)
    for _ in range(22):                                        # oil stains and puddles
        x, y, r = rng.uniform(3, L - 3), rng.uniform(3, DP - 3), rng.uniform(0.4, 2.2)
        mat = m.oil if rng.random() < 0.6 else m.water
        cyl(b, "Stain", x, y, 0.0, 0.006 + rng.random() * 0.002, r, mat, segs=12)


# downloaded wreck models (ext_props: put(length=) lays the long side along y, -90 turns it onto x like the spots)
WRECKS = {"wrak_a": 4.4, "wrak_b": 4.5, "wrak_c": 4.2, "autohoes": 4.38}     # car length in m


def clutter(b, m, pr, rng):
    """Real tyres, rims, drums and wrecks (downloaded models, ext_props), containers and a car press."""
    # the tyre and rim scans stand upright (thin along their y) and Unreal props only turn about z: rows on the tread
    for x in (0.75, 1.45):                                        # rows of old tyres against the west fence
        y = 24.0
        while y < 44.0:
            if rng.random() < 0.9:
                pr.put("band", x + rng.uniform(-0.04, 0.04), y, 0.0, rng.uniform(-6, 6))
            y += 0.19 if rng.random() < 0.92 else 0.9
    for k in range(18):                                           # a row of rims by the hall
        pr.put("velg_a" if k % 2 else "velg_b", HALL[0] - 7.0 + k * 0.18, HALL[2] + 0.6, 0.0, 90.0 + rng.uniform(-6, 6))
    for k in range(10):                                           # drums by the hall
        x, y = HALL[0] - 2.0 - (k % 5) * 0.65, HALL[2] + 1.0 + (k // 5) * 0.65
        pr.put("vat_a" if k % 3 else "vat_b", x, y, 0.0, rng.uniform(0, 360))
    for k in range(4):                                            # concrete blocks round the container stack
        pr.put("betonblok", 32.0 + k * 1.7, 57.4, 0.0, 0.0)
    for k, (x, y, mat) in enumerate(((40.0, 60.0, m.blue), (40.0, 62.6, m.red), (40.0, 61.3, m.green))):
        z = 2.6 if k == 2 else 0.0                              # two side by side, one on top
        b.box("Container", (x, y - 1.2, z), (x + 12.2, y + 1.2, z + 2.59), mat)
        for xr in np.arange(x + 0.3, x + 12.0, 0.28):
            b.box("Cont_rib", (xr, y - 1.26, z + 0.1), (xr + 0.1, y - 1.2, z + 2.5), mat)
        b.box("Cont_doors", (x + 12.2, y - 1.2, z), (x + 12.26, y + 1.2, z + 2.59), mat)
    # car press: a yellow box frame with a lid, a control cabin on its side
    px, py = 66.0, 30.0
    b.box("Press_base", (px, py, 0.0), (px + 7.0, py + 3.0, 1.2), m.yellow)
    b.box("Press_side", (px, py, 1.2), (px + 7.0, py + 0.4, 2.4), m.yellow)
    b.box("Press_side", (px, py + 2.6, 1.2), (px + 7.0, py + 3.0, 2.4), m.yellow)
    b.box("Press_lid", (px + 0.5, py + 0.4, 2.4), (px + 6.5, py + 2.6, 2.7), m.yellow)
    b.box("Press_cab", (px + 7.2, py + 0.5, 0.5), (px + 8.6, py + 2.5, 2.6), m.yellow)
    b.box("Press_win", (px + 7.18, py + 0.8, 1.4), (px + 7.2, py + 2.2, 2.3), m.glass)
    have = [n for n in WRECKS if ext_props.have(n)]
    assert have, "no wreck models in assets/props_ext (wrak_a.. or autohoes)"
    spots = []                                                # rows along the east and back fence, stacked
    for i in range(10):
        for lvl in range(rng.randint(1, 3)):
            spots.append((L - 2.2, 6.0 + i * 2.6, lvl * 1.45, 90.0 + rng.uniform(-6, 6)))
    for i in range(9):
        for lvl in range(rng.randint(1, 2)):
            spots.append((4.0 + i * 4.8, DP - 3.0, lvl * 1.45, rng.uniform(-6, 6)))
    for i in range(6):                                        # loose ones in the yard
        spots.append((rng.uniform(25, 50), rng.uniform(20, 45), 0.0, rng.uniform(0, 360)))
    for k, (x, y, z, yaw) in enumerate(spots):
        n = have[k % len(have)]
        pr.put(n, x, y, z, yaw - 90.0, length=WRECKS[n])
    if ext_props.have("bootwrak"):                            # an old motorboat on the ground by the containers
        pr.put("bootwrak", 22.0, 58.0, 0.0, 15.0, length=6.0)


def build(coll, mats, rng):
    m = M(mats)
    b = B(coll)
    pr = ext_props.Props(coll)
    ground(b, m, rng)
    fence(b, m, rng)
    hall(b, m)
    office(b, m)
    clutter(b, m, pr, rng)
    return b, m, pr


def export(b, pr):
    sys.path.insert(0, str(ROOT / "tools" / "street"))
    import export_ue
    plan = json.loads((ROOT / "assets" / "city" / "stadsplan_v2.json").read_text(encoding="utf-8"))
    poly = next(p["poly"] for p in plan["buildings"] if p["id"] == "autosloop")
    fl, fr = Vector((*poly[1], 0.0)), Vector((*poly[2], 0.0))
    theta = math.atan2(fr.y - fl.y, fr.x - fl.x)
    to_city = Matrix.Translation(fl) @ Matrix.Rotation(theta, 4, "Z")
    assert abs((fr - fl).length - L) < 0.1, "plan front differs from the model"
    assert abs((Vector((*poly[0], 0.0)) - fl).length - DP) < 0.1, "plan depth differs from the model"
    objs = [o for o in b.objs if o.type == "MESH" and o.name in bpy.data.objects]
    out = ROOT / "unreal" / "export" / "autosloop"
    out.mkdir(parents=True, exist_ok=True)
    real = export_ue.realize_all({"autosloop": objs})
    real["autosloop"] = [(me, to_city @ mw) for me, mw in real["autosloop"]]
    used = sorted({mt.name for me, _ in real["autosloop"] for mt in me.materials if mt})
    info = dict(yaw_deg=math.degrees(theta), lamps=[], triangles={},
                materials={n: export_ue.material_info(bpy.data.materials[n]) for n in used},
                props=pr.to_json(to_city, theta))
    pr.for_unreal(out)
    assert len(used) <= 60, f"{len(used)} material slots (Nanite: at most 64)"
    info["triangles"]["autosloop"] = export_ue.export_group("autosloop", real["autosloop"], out, {n: n for n in used})
    (out / "autosloop.json").write_text(json.dumps(info, indent=1, default=str), encoding="utf-8")
    print(f"[autosloop] export: {info['triangles']} triangles, {len(used)} materials, {len(info['props'])} props", flush=True)


def main():
    a = parse()
    sc = st.setup(argparse.Namespace(samples=a.samples))
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    mats = gevel.materials()
    b, m, pr = build(sc.collection, mats, random.Random(31))
    print(f"[autosloop] {len(b.objs)} parts, {len(pr.spots)} props", flush=True)
    if a.export:
        export(b, pr)
    asf = bs.lib("asfalt", "Ctx_asfalt", dirt=0.3, wear=0.3)
    bs.slab("Ctx_road", (-200, -14, -0.15), (L + 200, -0.01, -0.05), asf, coll=sc.collection)
    bs.slab("Ctx_ground", (-300, -300, -0.3), (L + 300, DP + 300, -0.16), bs.lib("beton", "Ctx_beton", dirt=0.5), coll=sc.collection)
    nrng = np.random.default_rng(7)
    resx, resy = (int(v) for v in a.res.split("x"))
    sc.render.resolution_x, sc.render.resolution_y = resx, resy
    cams = {
        "poort": ((13.0, -14.0, 1.7), (13.0, 10.0, 2.0), 22),
        "terrein": ((14.0, 8.0, 1.7), (60.0, 50.0, 3.0), 20),
        "hal": ((70.0, 32.0, 1.7), (71.0, 55.0, 3.0), 20),
        "lucht": ((-40.0, -50.0, 55.0), (45.0, 35.0, 0.0), 30),
        "banden": ((7.0, 28.0, 1.7), (1.2, 33.0, 0.6), 24),
    }
    want = list(cams) if a.cams == "all" else [c for c in a.cams.split(",") if c != "none"]
    for name in want:
        loc, tgt, f = cams[name]
        st.camera(sc, name, loc, tgt, f)
        st.render(sc, name, out, nrng, a.look, dict(building="autosloop", size=[L, DP]))
    if a.save:
        p = ROOT / "assets" / "buildings" / "autosloop.blend"
        p.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(p))


if __name__ == "__main__":
    main()
