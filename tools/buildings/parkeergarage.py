"""Stad: the parking garage (5 levels) in the stadshart, entry and exit on the Stadsweg. The bare concrete shell first:
floors, columns and beams, straight ramps, parapets with steel slats, two stair/lift cores, bay lines. The barriers,
pay machines, lamps, cameras and cars come next (design doc "Parkeergarage - ontwerp", Rafi 01-12: straight ramps on
the short sides, open roof deck with lamp posts, the barrier can be driven through, cameras off in the booth).

Run: blender -b --factory-startup -P tools/buildings/parkeergarage.py -- [--samples 128] [--res 1920x1080] [--cams all]
         [--out renders/stad/parkeergarage] [--save] [--export]
--export writes unreal/export/parkeergarage/ (parkeergarage.fbx + .json, city frame), placed by build_grey_city.py.

Layout (local m): 70 x 45 m, x along the front (Stadsweg side, y = 0, facing -y), y from the front to the back.
Levels at z = 0, 2.9, 5.8, 8.7 and the open roof deck at 11.6; 0.3 m slabs on 0.5 m beams -> 2.1 m clear height.
Across x: the ramp strips (4 m) on the two short sides, between them 8 bay rows of 4.8 m and 4 aisles of 5.75 m (two
way, double bays back to back). Across y: a 6 m cross aisle at the front and at the back, the bays (12 x 2.5 m)
between them. Every ramp rises from the front (level k) to the back (level k+1): 2.9 m over 32.4 m = 9 %. The east
strip is signed up, the west strip down. Columns on the double-bay centre lines every 7.5 m (spans of 15.35 m).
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
from politie import B  # noqa: E402
from museum import rects_minus  # noqa: E402

L, DP, W = 70.0, 45.0, 0.3             # front length, depth, outer wall / parapet thickness
ZS = [0.0, 2.9, 5.8, 8.7, 11.6]         # level floors (top of slab); the last is the roof deck
S, BEAM = 0.3, 0.5                      # slab and beam depth
RW, RE = (W, W + 4.0), (L - W - 4.0, L - W)    # ramp strips
YF, YB = 6.3, DP - 6.3                  # end of the front cross aisle, start of the back one
BAY, AISLE, BW = 4.8, 5.75, 2.5         # bay depth, aisle width, bay width
PAR = 1.1                               # parapet height (roof 1.2)
ENTRY, EXIT = (58.5, 62.0), (53.5, 57.0)       # front openings on the ground floor (x)
CORES = [dict(x=(RW[1], RW[1] + BAY), y=(7.5, 12.5), door_x=RW[1] + BAY, out=(5.0, 7.0, 0.0)),   # out: x0, x1, y of
         dict(x=(RE[0] - BAY, RE[0]), y=(32.5, 37.5), door_x=RE[0] - BAY, out=(62.0, 64.0, DP))]  # a walkway gap


def rows():
    """Bay rows and aisles between the strips: [(kind, x0, x1)] west -> east."""
    out, x = [], RW[1]
    for k in ("b", "a", "b", "b", "a", "b", "b", "a", "b", "b", "a", "b"):
        w = BAY if k == "b" else AISLE
        out.append((k, x, x + w))
        x += w
    assert abs(x - RE[0]) < 1e-6, x
    return out


ROWS = rows()
COL_X = [RW[1]] + [x1 for (k, _, x1), (k2, _, _) in zip(ROWS, ROWS[1:]) if k == "b" and k2 == "b"] + [RE[0]]
BAYS_Y = [7.5 + BW * i for i in range(13)]      # 12 bays of 2.5 m centred between the cross aisles
COL_Y = BAYS_Y[::3]                             # a column every 3 bays (7.5 m)


def parse():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--samples", type=int, default=128)
    ap.add_argument("--res", default="1920x1080")
    ap.add_argument("--cams", default="all")
    ap.add_argument("--out", default=str(ROOT / "renders" / "stad" / "parkeergarage"))
    ap.add_argument("--look", default="AgX - Medium High Contrast")
    ap.add_argument("--save", action="store_true")
    ap.add_argument("--export", action="store_true", help="also write unreal/export/parkeergarage/")
    return ap.parse_args(argv)


class M:
    def __init__(self):
        self.conc = bs.lib("beton", "Pg_beton", color=(0.62, 0.61, 0.58), dirt=0.45, wear=0.35)
        self.floor = bs.lib("beton", "Pg_vloer", color=(0.42, 0.42, 0.41), dirt=0.6, wear=0.5)   # tyre-dark deck
        self.deck = bs.lib("asfalt", "Pg_dak", dirt=0.4, wear=0.4)                              # roof deck
        self.line = bs.simple("Pg_lijn", (0.78, 0.78, 0.74), 0.6, noise=0.3)
        self.yellow = bs.simple("Pg_geel", (0.80, 0.55, 0.03), 0.5, noise=0.2)
        self.steel = bs.simple("Pg_staal", (0.45, 0.46, 0.47), 0.4, metallic=0.9, noise=0.15)    # galvanised slats
        self.door = bs.simple("Pg_deur", (0.10, 0.20, 0.32), 0.45, metallic=0.3, noise=0.1)
        self.lift = bs.simple("Pg_lift", (0.55, 0.56, 0.57), 0.25, metallic=1.0, noise=0.05)
        self.tread = bs.lib("beton", "Pg_trede", color=(0.50, 0.50, 0.49), dirt=0.5, wear=0.6)
        self.lamp = bs.simple("Pg_tl", (0.92, 0.93, 0.95), 0.3)


def ramp(b, n, x0, x1, y0, y1, z0, z1, mat, t=S):
    """Sloped slab over x0..x1, rising from (y0, z0) to (y1, z1), thickness t below its top face."""
    bm = bmesh.new()
    top = [bm.verts.new(v) for v in ((x0, y0, z0), (x1, y0, z0), (x1, y1, z1), (x0, y1, z1))]
    bot = [bm.verts.new((v.co.x, v.co.y, v.co.z - t)) for v in top]
    bm.faces.new(top)
    bm.faces.new(bot[::-1])
    for i in range(4):
        j = (i + 1) % 4
        bm.faces.new((bot[i], bot[j], top[j], top[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bs.uv_world(bm)
    o = bs.mesh_obj(b.name(n), bm, mat, b.coll)
    b.objs.append(o)
    return o


def floors(b, m):
    """Ground floor, the three decks and the roof: full slabs, minus the ramp strips between the cross aisles."""
    b.box("Grond", (0.0, 0.0, -0.3), (L, DP, ZS[0]), m.floor)
    for k, z in enumerate(ZS[1:], 1):
        mat = m.deck if z == ZS[-1] else m.floor
        b.box("Vloer", (W, W, z - S), (L - W, YF, z), mat)                 # front cross aisle, over the strips too
        b.box("Vloer", (W, YB, z - S), (L - W, DP - W, z), mat)            # back cross aisle
        for x0, x1, y0, y1 in rects_minus((RW[1], RE[0], YF, YB), [stair_hole(c) for c in CORES]):
            b.box("Vloer", (x0, y0, z - S), (x1, y1, z), mat)                # the bay field, open over the stairs
    for x0, x1 in (RW, RE):
        for k in range(4):
            ramp(b, "Helling", x0, x1, YF, YB, ZS[k], ZS[k + 1], m.floor)
            xi = x1 - 0.2 if x0 == RW[0] else x0                            # 1 m upstand on the inner edge
            ramp(b, "Helling_rand", xi, xi + 0.2, YF, YB, ZS[k] + 1.0, ZS[k + 1] + 1.0, m.conc, t=1.0)


def structure(b, m):
    """Columns (0.4 x 0.6, yellow foot) on the grid and the facade, beams under each deck along y."""
    for z0, z1 in zip(ZS, ZS[1:]):
        for x in COL_X:
            for y in COL_Y:
                if x in (RW[1], RE[0]) and not (YF < y < YB):
                    continue
                b.box("Kolom", (x - 0.2, y - 0.3, z0), (x + 0.2, y + 0.3, z1 - S - BEAM), m.conc, bevel=0.02)
                b.box("Kolom_voet", (x - 0.21, y - 0.31, z0), (x + 0.21, y + 0.31, z0 + 0.3), m.yellow)
            b.box("Balk", (x - 0.2, W, z1 - S - BEAM), (x + 0.2, DP - W, z1 - S), m.conc)
        for x in COL_X[1:-1]:                     # facade columns at the ends of the beams
            for y in (W, DP - W - 0.6):
                b.box("Gevelkolom", (x - 0.2, y, z0), (x + 0.2, y + 0.6, z1 - S), m.conc)


def facade(b, m):
    """Closed concrete walls along the ramp strips; elsewhere parapets with galvanised vertical slats above them.
    Ground floor front: the entry and exit openings; walkway gaps by the two cores."""
    top = ZS[-1] + 1.2
    for x0, x1 in ((0.0, RW[1]), (RE[0], L)):                      # end walls, full height, also round the corners
        b.box("Kopgevel", (x0 if x0 == 0.0 else L - W, 0.0, -0.3), (W if x0 == 0.0 else L, DP, top), m.conc)
    for z0, z1 in zip(ZS, ZS[1:] + [None]):
        hp = 1.2 if z1 is None else PAR
        for y0, y1, holes in ((0.0, W, [ENTRY, EXIT] if z0 == 0.0 else []), (DP - W, DP, [])):
            gaps = list(holes) + [c["out"][:2] for c in CORES if z0 == 0.0 and abs(c["out"][2] - (y0 if y0 == 0.0 else DP)) < 1]
            cuts = sorted({W} | {L - W} | {v for g in gaps for v in g})
            for a, c in zip(cuts, cuts[1:]):
                if any(g[0] <= a and c <= g[1] for g in gaps):
                    continue
                b.box("Borstwering", (a, y0, z0), (c, y1, z0 + hp), m.conc, bevel=0.02)
                if z1 is not None:                                   # slats up to the next deck
                    for x in np.arange(a + 0.25, c - 0.1, 0.5):
                        b.box("Lamel", (x - 0.03, y0 - 0.12 if y0 == 0.0 else y1, z0 + hp),
                              (x + 0.03, y0 if y0 == 0.0 else y1 + 0.12, z1 - S), m.steel)
            if z0 == 0.0:
                for g in holes:                                     # lintel over the entry/exit
                    b.box("Latei", (g[0], y0, 2.6), (g[1], y1, ZS[1]), m.conc)


def strip_guards(b, m):
    """The roof has no ramp of its own: its ramp strips are open wells over the last ramp, so a 1.1 m wall at their
    front end and along their inner side (cars come up at the back end)."""
    z = ZS[-1]
    for x0, x1 in (RW, RE):
        b.box("Rand", (x0, YF - 0.2, z), (x1, YF, z + PAR), m.conc)
        xi = x1 - 0.2 if x0 == RW[0] else x0
        b.box("Rand", (xi, YF, z), (xi + 0.2, YB - 3.0, z + PAR), m.conc)


def inward(c):
    """Core frame: d = distance from the door face (the aisle side) into the core -> x."""
    (x0, x1), west = c["x"], c["door_x"] == c["x"][1]
    return (lambda d: x1 - d) if west else (lambda d: x0 + d)


def stair_hole(c):
    """The stair well (flights and half landing) cut out of the decks: d 1.3 .. 4.6, beside the lift."""
    X, (y0, y1) = inward(c), c["y"]
    xa, xb = sorted((X(1.3), X(4.6)))
    return (xa, xb, y0 + 2.2, y1)


def cores(b, m):
    """Two stair + lift cores (4.8 x 5 m, a bay row by the ramps), all levels and 2.9 m over the roof. Lift at
    y0 .. y0 + 2 by the door face, a dog-leg stair beside it (2 x 8 risers of 0.18 m, 1.2 m flights along x).
    The doors (lift, stair) face the aisle; on the ground floor the stair stands open."""
    t, zt = 0.2, ZS[-1] + 2.9
    for c in CORES:
        (x0, x1), (y0, y1) = c["x"], c["y"]
        X = inward(c)
        west = c["door_x"] == x1
        xd = X(0.0)
        box = lambda n, d0, d1, ya, yb, za, zb, mat: b.box(n, (min(X(d0), X(d1)), ya, za), (max(X(d0), X(d1)), yb, zb), mat)  # noqa: E731
        for k, z in enumerate(ZS):
            zz = zt if k == len(ZS) - 1 else ZS[k + 1] - S
            b.wall("Kern", _F(xd, y0, west), 0.0, y1 - y0, z, zz, [(0.4, 1.6, z, z + 2.1), (2.8, 3.8, z, z + 2.1)],
                   m.conc, w0=0.0, w1=t)
            box("Liftdeur", 0.14, 0.2, y0 + 0.4, y0 + 1.6, z, z + 2.1, m.lift)
            if k:
                box("Deur", 0.14, 0.2, y0 + 2.8, y0 + 3.8, z, z + 2.1, m.door)
        box("Kern_achter", BAY - t, BAY, y0, y1, ZS[0], zt, m.conc)
        b.box("Kern_zij", (x0, y0 - t, ZS[0]), (x1, y0, zt), m.conc)
        b.box("Kern_zij", (x0, y1, ZS[0]), (x1, y1 + t, zt), m.conc)
        b.box("Kern_dak", (x0, y0 - t, zt), (x1, y1 + t, zt + 0.3), m.conc)
        box("Liftschacht", 0.2, 2.4, y0 + 2.0, y0 + 2.2, ZS[0], zt, m.conc)     # lift | stair
        box("Liftschacht", 2.2, 2.4, y0, y0 + 2.0, ZS[0], zt, m.conc)           # back of the lift
        rise, n, run = 2.9 / 16, 8, 2.2 / 8
        for z in ZS[:-1]:
            for i in range(n):
                zi = z + rise * (i + 1)
                box("Trede", 1.3 + run * i, 1.3 + run * (i + 1), y0 + 2.2, y0 + 3.4, z, zi, m.tread)        # up, inwards
                box("Trede", 3.5 - run * (i + 1), 3.5 - run * i, y0 + 3.6, y1, z + 1.45, zi + 1.45, m.tread)  # back out
            box("Bordes", 3.5, BAY - t, y0 + 2.2, y1, z + 1.25, z + 1.45, m.conc)                            # half landing
            box("Spil", 1.3, 3.5, y0 + 3.45, y0 + 3.55, z, z + 2.9, m.conc)                                   # between flights


class _F:
    """A wall face along y at x = xd (politie.F with the outside on the aisle side)."""
    def __init__(self, xd, y0, west):
        self.o = Vector((xd, y0, 0.0))
        self.d = Vector((0.0, 1.0, 0.0))
        self.n = Vector((1.0, 0.0, 0.0)) if west else Vector((-1.0, 0.0, 0.0))

    def p(self, u, w, z):
        return self.o + self.d * u - self.n * w + Vector((0.0, 0.0, z))


def markings(b, m):
    """White bay lines on every level (not under the core rows), lamp fittings over the aisles; returns lamp spots."""
    lamps = []
    for k, z in enumerate(ZS):
        for kind, x0, x1 in ROWS:
            if kind != "b":
                continue
            for y in BAYS_Y:
                if any(abs(c["x"][0] - x0) < 0.01 and c["y"][0] - 0.1 <= y <= c["y"][1] + 0.1 for c in CORES):
                    continue
                b.box("Vaklijn", (x0 + 0.3, y - 0.05, z), (x1, y + 0.05, z + 0.004), m.line)
        if z == ZS[-1]:
            continue
        zc = ZS[k + 1] - S
        for kind, x0, x1 in ROWS:
            if kind == "a":
                for y in COL_Y[:-1]:
                    yc = y + 3.75
                    b.box("TL", ((x0 + x1) / 2 - 0.08, yc - 0.75, zc - 0.1), ((x0 + x1) / 2 + 0.08, yc + 0.75, zc),
                          m.lamp)
                    lamps.append(((x0 + x1) / 2, yc, zc - 0.3))
        for y in ((W + YF) / 2, (YB + DP - W) / 2):
            for x in np.arange(10.0, L - 9.0, 10.0):
                b.box("TL", (x - 0.75, y - 0.08, zc - 0.1), (x + 0.75, y + 0.08, zc), m.lamp)
                lamps.append((float(x), y, zc - 0.3))
    return lamps


def build(coll):
    m = M()
    b = B(coll)
    floors(b, m)
    structure(b, m)
    facade(b, m)
    strip_guards(b, m)
    cores(b, m)
    lamps = markings(b, m)
    return b, m, lamps


def context(coll):
    """For the Blender renders only: the Stadsweg in front, pavement, grey neighbours."""
    asf = bs.lib("asfalt", "Ctx_asfalt", dirt=0.3, wear=0.3)
    tiles = bs.lib("stoeptegels", "Ctx_stoep", dirt=0.4, wear=0.3)
    grey = bs.simple("Ctx_grey", (0.30, 0.22, 0.18), 0.85)
    out = [bs.slab("Ctx_road", (-200, -200, -0.15), (270, 250, -0.12), asf, coll=coll),
           bs.slab("Ctx_pave", (-4.0, -4.0, -0.12), (L + 4.0, DP + 4.0, 0.0), tiles, coll=coll)]
    for lo, hi in (((-60, 0, 0), (-12, 45, 16)), ((L + 12, 0, 0), (L + 60, 45, 18)), ((-10, DP + 14, 0), (80, DP + 60, 17))):
        out.append(bs.slab("Ctx_block", lo, hi, grey, coll=coll))
    return out


def to_city_matrix():
    plan = json.loads((ROOT / "assets" / "city" / "stadsplan.json").read_text(encoding="utf-8"))
    poly = next(p["poly"] for p in plan["buildings"] if p["id"] == "parkeergarage")
    # poly: front-left (east end on the Stadsweg), front-right, back-right, back-left; local +y runs away from the road
    fl, fr, bl_ = (Vector((*poly[i], 0.0)) for i in (0, 1, 3))
    theta = math.atan2(fr.y - fl.y, fr.x - fl.x)
    assert abs((fr - fl).length - L) < 0.2, f"plan front {(fr - fl).length} differs from the model"
    assert abs((bl_ - fl).length - DP) < 0.2, f"plan depth {(bl_ - fl).length} differs from the model"
    to_city = Matrix.Translation(fl) @ Matrix.Rotation(theta, 4, "Z")
    assert ((to_city @ Vector((0.0, DP, 0.0))) - bl_).length < 0.2, "local +y does not run to the back of the plot"
    return to_city, theta


def export(b, lamps):
    """The whole building as one Nanite mesh in the CITY frame -> unreal/export/parkeergarage/ (as politie.py)."""
    sys.path.insert(0, str(ROOT / "tools" / "street"))
    import export_ue
    to_city, theta = to_city_matrix()
    objs = [o for o in b.objs if o.type == "MESH" and o.name in bpy.data.objects]
    out = ROOT / "unreal" / "export" / "parkeergarage"
    out.mkdir(parents=True, exist_ok=True)
    real = export_ue.realize_all({"parkeergarage": objs})
    real["parkeergarage"] = [(me, to_city @ mw) for me, mw in real["parkeergarage"]]
    city = lambda p: [round(v, 3) for v in (to_city @ Vector(p))[:3]]   # noqa: E731
    info = dict(yaw_deg=math.degrees(theta), lamps=[city(p) for p in lamps], materials={}, triangles={}, cars=[])
    # inside it is lit by tubes only: fix the exposure like a lamp-lit room (the roof deck keeps the street's)
    c = city((L / 2, DP / 2, (ZS[0] + ZS[-1]) / 2 - 0.5))
    info["exposure_rooms"] = [dict(name="binnen", centre=c, size=[L, DP, ZS[-1] - 0.4], ev100=9.5)]
    used = sorted({mt.name for me, _ in real["parkeergarage"] for mt in me.materials if mt})
    infos = {n: export_ue.material_info(bpy.data.materials[n]) for n in used}
    rename = {n: n for n in used}
    assert len(used) <= 60, f"{len(used)} materials: Nanite allows 64 slots"
    info["triangles"]["parkeergarage"] = export_ue.export_group("parkeergarage", real["parkeergarage"], out, rename)
    info["materials"].update(infos)
    assert all(info["materials"].values()), "empty material info"
    (out / "parkeergarage.json").write_text(json.dumps(info, indent=1, default=str), encoding="utf-8")
    print(f"[parkeergarage] export: {info['triangles']} triangles, {len(used)} materials, {len(lamps)} lamps", flush=True)


def main():
    a = parse()
    sc = st.setup(argparse.Namespace(samples=a.samples))
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    coll = sc.collection
    b, m, lamps = build(coll)
    print(f"[parkeergarage] {len(b.objs)} parts, {len(lamps)} lamps", flush=True)
    to_city_matrix()                                    # the plan check, also without --export
    if a.export:
        export(b, lamps)
    context(coll)
    for k, p in enumerate(lamps):                       # the tubes for the Blender renders (Unreal: point lights)
        bpy.ops.object.light_add(type="AREA", location=p)
        li = bpy.context.object
        li.data.shape, li.data.size, li.data.size_y = "RECTANGLE", 1.5, 0.16
        li.data.energy, li.data.color = 40.0, (0.95, 0.97, 1.0)
    nrng = np.random.default_rng(7)
    resx, resy = (int(v) for v in a.res.split("x"))
    sc.render.resolution_x, sc.render.resolution_y = resx, resy
    meta = dict(building="parkeergarage", size=[L, DP], levels=len(ZS))
    cams = {   # name: (location, target, focal), local m
        "straat": ((20.0, -38.0, 1.7), (40.0, 10.0, 6.0), 24),
        "inrit": ((60.2, -8.0, 1.7), (60.2, 10.0, 1.5), 24),
        "laag1": ((27.3, 4.0, ZS[1] + 1.6), (27.3, 36.0, ZS[1] + 1.0), 18),
        "helling": ((67.7, 3.0, ZS[1] + 1.6), (67.7, 30.0, ZS[2] + 0.5), 20),
        "dak": ((5.0, 3.0, ZS[-1] + 1.7), (50.0, 40.0, ZS[-1] + 0.5), 20),
        "lucht": ((-50.0, -80.0, 70.0), (35.0, 22.0, 5.0), 35),
    }
    want = list(cams) if a.cams == "all" else [c for c in a.cams.split(",") if c != "none"]
    for name in want:
        loc, tgt, f = cams[name]
        st.camera(sc, name, loc, tgt, f)
        st.render(sc, name, out, nrng, a.look, meta)
    if a.save:
        p = ROOT / "assets" / "buildings" / "parkeergarage.blend"
        p.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(p))


if __name__ == "__main__":
    random.seed(2026)
    main()
