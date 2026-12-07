"""Stad stap 4b: de veerpont over het IJ, aan de kade bij de haven (vluchtroute over het water).

Run: blender -b --factory-startup -P tools/buildings/veerpont.py -- [--samples 128] [--res 1920x1080] [--cams all]
         [--out renders/stad/veerpont] [--save] [--export]
--export writes unreal/export/veerpont/ (one Nanite mesh in the city frame, like politie.py; the pont is static for
now, sailing comes later).

Frame: the plot of the plan (16 x 10 m): x along its front (y = 0, the IJ side), y towards the quay (y = 10 is the
quay edge at street level z = 0). The water is at z = -1.07 (the Unreal water planes). The pont itself is longer
than the plot: 32 x 11 m, its long axis across the quay, from the quay (y = 10) out over the IJ to y = -22.
- Steel hull with raked ends, a vehicle deck between two side casings, bulwarks with life rings.
- A hinged ramp (klep) at each end: the quay end lies on the landing, the far end is raised.
- On the east casing a raised wheelhouse with windows all round, a mast with lights and a horn, a funnel.
- Painted deck lanes, yellow-black stripes on the ramp edges, bollards, a bench for foot passengers.
- The landing: a steel bridge on two piles from the quay down to the ramp, with railings.
"""
import argparse
import json
import math
import pathlib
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
import gevel  # noqa: E402
from politie import B  # noqa: E402

L, DP = 16.0, 10.0                 # plot (the frame); the pont sticks out of it over the water
WL = -1.07                         # water level
X0, X1 = 2.5, 13.5                 # pont beam (11 m), centred on the plot
Y0, Y1 = -20.0, 8.0                # hull ends (without the ramps)
DECK = WL + 0.95                   # vehicle deck
CAS = 1.6                          # width of each side casing
RAMP = 2.0                         # ramp length


def parse():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--samples", type=int, default=128)
    ap.add_argument("--res", default="1920x1080")
    ap.add_argument("--cams", default="all")
    ap.add_argument("--out", default=str(ROOT / "renders" / "stad" / "veerpont"))
    ap.add_argument("--look", default="AgX - Medium High Contrast")
    ap.add_argument("--save", action="store_true")
    ap.add_argument("--export", action="store_true")
    return ap.parse_args(argv)


class M:
    def __init__(self, mats):
        self.hull = bs.lib("metaal_geverfd", "Vp_hull", color=(0.04, 0.10, 0.22), wear=0.5, dirt=0.5, rust=0.35)
        self.white = bs.lib("metaal_geverfd", "Vp_white", color=(0.85, 0.85, 0.82), wear=0.35, dirt=0.45, rust=0.2)
        self.deck = bs.lib("metaal_geverfd", "Vp_deck", color=(0.22, 0.26, 0.24), wear=0.7, dirt=0.6, rust=0.3)
        self.yellow = bs.lib("metaal_geverfd", "Vp_yellow", color=(0.88, 0.66, 0.05), wear=0.5, dirt=0.4, rust=0.2)
        self.black = bs.simple("Vp_black", (0.03, 0.03, 0.03), 0.5)
        self.red = bs.simple("Vp_red", (0.70, 0.05, 0.04), 0.5)
        self.line = bs.simple("Vp_line", (0.80, 0.80, 0.76), 0.6, noise=0.4, scale=30.0)
        self.rubber = bs.simple("Vp_fender", (0.03, 0.03, 0.03), 0.8, noise=0.3, scale=10.0)
        self.steel = bs.lib("metaal_roestig", "Vp_steel")
        self.wood = bs.lib("hout_kaal", "Vp_wood")
        self.lamp = bs.simple("Vp_lamp", (0.95, 0.95, 0.90), 0.3)
        self.glass = mats["glass"]
        self.room = mats["room"]


def plan_prism(b, n, pts, z0, z1, mat):
    """Polygon pts (x, y) in plan, extruded from z0 to z1."""
    bm = bmesh.new()
    lo = [bm.verts.new((x, y, z0)) for x, y in pts]
    hi = [bm.verts.new((x, y, z1)) for x, y in pts]
    bm.faces.new(lo[::-1])
    bm.faces.new(hi)
    for i in range(len(pts)):
        j = (i + 1) % len(pts)
        bm.faces.new((lo[i], lo[j], hi[j], hi[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    bs.uv_world(bm)
    o = bs.mesh_obj(b.name(n), bm, mat, b.coll)
    b.objs.append(o)
    return o


def hull(b, m):
    """The hull: a pontoon with raked ends (the bottom 1.5 m shorter at each end), a rubbing strake, fenders."""
    bot, k = DECK - 2.2, 1.5
    bm = bmesh.new()
    top = [(X0, Y0), (X1, Y0), (X1, Y1), (X0, Y1)]
    low = [(X0 + 0.3, Y0 + k), (X1 - 0.3, Y0 + k), (X1 - 0.3, Y1 - k), (X0 + 0.3, Y1 - k)]
    vt = [bm.verts.new((x, y, DECK)) for x, y in top]
    vb = [bm.verts.new((x, y, bot)) for x, y in low]
    bm.faces.new(vt)
    bm.faces.new(vb[::-1])
    for i in range(4):
        j = (i + 1) % 4
        bm.faces.new((vb[i], vb[j], vt[j], vt[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bs.uv_world(bm)
    b.objs.append(bs.mesh_obj(b.name("Hull"), bm, m.hull, b.coll))
    b.box("Boot_top", (X0 - 0.02, Y0 + 0.5, WL - 0.05), (X1 + 0.02, Y1 - 0.5, WL + 0.25), m.red)      # boot top line
    for x in (X0 - 0.15, X1):                                            # rubbing strakes and tyre fenders
        b.box("Strake", (x, Y0, DECK - 0.35), (x + 0.15, Y1, DECK - 0.15), m.rubber)
        for y in np.arange(Y0 + 2.0, Y1 - 1.0, 4.0):
            b.box("Fender", (x - 0.05, y - 0.35, DECK - 1.2), (x + 0.2, y + 0.35, DECK - 0.4), m.rubber)


def deck(b, m):
    """Vehicle deck between the casings, lanes, the casings with bulwarks, life rings and a bench."""
    b.box("Deck", (X0, Y0, DECK - 0.05), (X1, Y1, DECK), m.deck)
    xa, xb = X0 + CAS, X1 - CAS
    xc = (xa + xb) / 2
    for x in (xc - 0.06, xa + 0.15, xb - 0.27):
        b.box("Lane", (x, Y0 + 0.5, DECK), (x + 0.12, Y1 - 0.5, DECK + 0.005), m.line)
    for x0, x1 in ((X0, xa), (xb, X1)):                                   # casings: 1.2 m high, walkway on top
        b.box("Casing", (x0, Y0 + 0.6, DECK), (x1, Y1 - 0.6, DECK + 1.2), m.white)
        b.box("Casing_top", (x0, Y0 + 0.6, DECK + 1.2), (x1, Y1 - 0.6, DECK + 1.25), m.deck)
        xo = x0 if x0 == X0 else x1 - 0.06                               # outer rail
        for y in np.arange(Y0 + 0.7, Y1 - 0.5, 1.5):
            b.box("Rail_post", (xo, y - 0.03, DECK + 1.25), (xo + 0.06, y + 0.03, DECK + 2.25), m.white)
        b.box("Rail", (xo - 0.02, Y0 + 0.7, DECK + 2.2), (xo + 0.08, Y1 - 0.7, DECK + 2.28), m.white)
        b.box("Rail", (xo, Y0 + 0.7, DECK + 1.7), (xo + 0.06, Y1 - 0.7, DECK + 1.74), m.white)
        for y in (Y0 + 4.0, Y1 - 4.0):                                     # life rings on the rail
            xr = xo - 0.05 if x0 == X0 else xo + 0.06
            ring(b, m, xr, y)
        for y in (Y0 + 1.2, Y1 - 1.2):                                     # bollards on the casing ends
            b.box("Bollard", (x0 + 0.5, y - 0.2, DECK + 1.25), (x0 + 0.9, y + 0.2, DECK + 1.7), m.black)
    b.box("Bench", (X0 + 0.25, -2.0, DECK + 1.25 + 0.45), (X0 + 0.75, 2.0, DECK + 1.25 + 0.5), m.wood)
    for y in (-1.8, 1.8):
        b.box("Bench_leg", (X0 + 0.3, y - 0.05, DECK + 1.25), (X0 + 0.7, y + 0.05, DECK + 1.25 + 0.45), m.steel)
    for y in (Y0 + 1.0, Y1 - 1.0):                                       # steps from the deck up onto the west casing
        for s in range(4):
            b.box("Step", (xa, y - 0.4, DECK + s * 0.3), (xa + 0.3 * (4 - s), y + 0.4, DECK + (s + 1) * 0.3), m.deck)


def ring(b, m, x, y):
    """A life ring hung flat against the rail (orange-red with white bands), as a 12-sided ring."""
    k, r0, r1 = 12, 0.22, 0.36
    for i in range(k):
        a0, a1 = 2 * math.pi * i / k, 2 * math.pi * (i + 1) / k
        mat = m.red if i % 3 else m.white
        bm = bmesh.new()
        pts = [(r1 * math.cos(a0), r1 * math.sin(a0)), (r1 * math.cos(a1), r1 * math.sin(a1)),
               (r0 * math.cos(a1), r0 * math.sin(a1)), (r0 * math.cos(a0), r0 * math.sin(a0))]
        lo = [bm.verts.new((x - 0.05, y + u, DECK + 1.75 + v)) for u, v in pts]
        hi = [bm.verts.new((x + 0.05, y + u, DECK + 1.75 + v)) for u, v in pts]
        bm.faces.new(lo)
        bm.faces.new(hi[::-1])
        for a in range(4):
            c = (a + 1) % 4
            bm.faces.new((lo[a], lo[c], hi[c], hi[a]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bs.uv_world(bm)
        b.objs.append(bs.mesh_obj(b.name("Ring"), bm, mat, b.coll))


def ramps(b, m):
    """The klep at each end: a steel plate with ribs, hinged at the deck edge; quay end down, far end up 30 deg."""
    xa, xb = X0 + CAS, X1 - CAS
    for y, s, ang in ((Y1, 1, 0.0), (Y0, -1, 30.0)):
        a = math.radians(ang)
        dy, dz = RAMP * math.cos(a) * s, RAMP * math.sin(a)
        zt = DECK if ang else 0.0          # the quay ramp rests on the landing at street level (slopes up from the deck)
        pts = [(y, DECK), (y + dy, DECK + dz if ang else zt), (y + dy, (DECK + dz if ang else zt) - 0.15), (y, DECK - 0.15)]
        bm = bmesh.new()
        lo = [bm.verts.new((xa, yy, zz)) for yy, zz in pts]
        hi = [bm.verts.new((xb, yy, zz)) for yy, zz in pts]
        bm.faces.new(lo)
        bm.faces.new(hi[::-1])
        for i in range(4):
            j = (i + 1) % 4
            bm.faces.new((lo[i], lo[j], hi[j], hi[i]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bs.uv_world(bm)
        b.objs.append(bs.mesh_obj(b.name("Ramp"), bm, m.deck, b.coll))
        ze = pts[1][1]
        for i, x in enumerate(np.arange(xa, xb, 0.5)):                        # yellow-black edge stripes
            b.box("Ramp_edge", (x, min(y + dy, y + dy - s * 0.15), ze), (x + 0.5, max(y + dy, y + dy - s * 0.15), ze + 0.02),
                  m.yellow if i % 2 else m.black)
        if ang:                                                                # chains and the hydraulic arms
            for x in (xa + 0.2, xb - 0.2):
                b.box("Ram", (x - 0.08, y, DECK), (x + 0.08, y + s * 0.15, DECK + 1.4), m.steel)


def wheelhouse(b, m):
    """On the east casing, mid length: a raised cabin on legs, windows all round, mast, horn, funnel."""
    x0, x1 = X1 - CAS - 0.4, X1 + 0.1
    y0, y1 = -9.0, -3.0
    z0 = DECK + 1.25
    zf = z0 + 2.4                                                         # wheelhouse floor (cars pass beside it)
    for x in (x0 + 0.1, x1 - 0.2):
        for y in (y0 + 0.2, y1 - 0.3):
            b.box("Leg", (x, y, z0), (x + 0.12, y + 0.12, zf), m.white)
    b.box("WH_floor", (x0 - 0.5, y0 - 0.3, zf), (x1 + 0.3, y1 + 0.3, zf + 0.2), m.white)
    b.box("WH_lower", (x0 - 0.4, y0 - 0.2, zf + 0.2), (x1 + 0.2, y1 + 0.2, zf + 1.1), m.white)
    for lo, hi in (((x0 - 0.4, y0 - 0.2), (x1 + 0.2, y0 - 0.1)), ((x0 - 0.4, y1 + 0.1), (x1 + 0.2, y1 + 0.2)),
                   ((x0 - 0.4, y0 - 0.2), (x0 - 0.3, y1 + 0.2)), ((x1 + 0.1, y0 - 0.2), (x1 + 0.2, y1 + 0.2))):
        b.box("WH_glass", (*lo, zf + 1.1), (*hi, zf + 2.1), m.glass)
    for x in (x0 - 0.4, x1 + 0.1):
        for y in (y0 - 0.2, y1 + 0.1):
            b.box("WH_post", (x, y, zf + 1.1), (x + 0.1, y + 0.1, zf + 2.1), m.white)
    b.box("WH_inside", (x0, y0, zf + 0.2), (x1 - 0.2, y1, zf + 1.0), m.room)
    b.box("WH_roof", (x0 - 0.6, y0 - 0.4, zf + 2.1), (x1 + 0.4, y1 + 0.4, zf + 2.3), m.white)
    b.box("WH_sign", (x0 - 0.42, y0 + 1.0, zf + 0.35), (x0 - 0.4, y1 - 1.0, zf + 0.85), m.hull)
    xm, ym = (x0 + x1) / 2, (y0 + y1) / 2
    b.box("Mast", (xm - 0.05, ym - 0.05, zf + 2.3), (xm + 0.05, ym + 0.05, zf + 4.8), m.white)
    b.box("Mast_yard", (xm - 0.5, ym - 0.03, zf + 4.2), (xm + 0.5, ym + 0.03, zf + 4.26), m.white)
    for dx, mat in ((-0.45, m.red), (0.45, m.lamp)):
        b.box("Mast_light", (xm + dx - 0.06, ym - 0.06, zf + 4.26), (xm + dx + 0.06, ym + 0.06, zf + 4.42), mat)
    b.box("Mast_top", (xm - 0.07, ym - 0.07, zf + 4.8), (xm + 0.07, ym + 0.07, zf + 4.95), m.lamp)
    b.box("Horn", (xm + 0.1, ym - 0.1, zf + 3.4), (xm + 0.45, ym + 0.1, zf + 3.6), m.steel)
    b.box("Funnel", (x0 + 0.1, y1 + 0.6, z0), (x1 - 0.3, y1 + 1.6, zf + 2.8), m.hull)
    b.box("Funnel_band", (x0 + 0.08, y1 + 0.58, zf + 2.2), (x1 - 0.28, y1 + 1.62, zf + 2.5), m.yellow)
    for s in range(8):                                                     # ladder up to the wheelhouse
        z = z0 + s * (zf - z0) / 8
        b.box("Ladder", (x0 - 0.45, y1 + 0.35, z), (x0 - 0.05, y1 + 0.4, z + 0.04), m.steel)


def landing(b, m):
    """The landing bridge from the quay edge (y = 10) to the end of the quay ramp, on two piles, with railings."""
    xa, xb = X0 + CAS - 0.5, X1 - CAS + 0.5
    y0, y1 = Y1 + RAMP - 0.3, DP
    b.box("Landing", (xa, y0, -0.25), (xb, y1, 0.0), m.deck)
    for x in (xa, xb - 0.1):
        for y in np.arange(y0, y1, 1.0):
            b.box("Land_post", (x, y, 0.0), (x + 0.1, y + 0.08, 1.1), m.yellow)
        b.box("Land_rail", (x, y0, 1.05), (x + 0.1, y1, 1.12), m.yellow)
    for x in (xa - 0.6, xb + 0.2):                                         # piles
        b.box("Pile", (x, y0 - 0.2, WL - 3.0), (x + 0.4, y0 + 0.2, 1.8), m.steel)


def build(coll, mats):
    m = M(mats)
    b = B(coll)
    hull(b, m)
    deck(b, m)
    ramps(b, m)
    wheelhouse(b, m)
    landing(b, m)
    return b, m


def export(b):
    sys.path.insert(0, str(ROOT / "tools" / "street"))
    import export_ue
    plan = json.loads((ROOT / "assets" / "city" / "stadsplan.json").read_text(encoding="utf-8"))
    poly = next(p["poly"] for p in plan["buildings"] if p["id"] == "veerpont")
    fl, fr = Vector((*poly[1], 0.0)), Vector((*poly[2], 0.0))
    theta = math.atan2(fr.y - fl.y, fr.x - fl.x)
    to_city = Matrix.Translation(fl) @ Matrix.Rotation(theta, 4, "Z")
    assert abs((fr - fl).length - L) < 0.1, "plan front differs from the model"
    assert abs((Vector((*poly[0], 0.0)) - fl).length - DP) < 0.1, "plan depth differs from the model"
    objs = [o for o in b.objs if o.type == "MESH" and o.name in bpy.data.objects]
    out = ROOT / "unreal" / "export" / "veerpont"
    out.mkdir(parents=True, exist_ok=True)
    real = export_ue.realize_all({"veerpont": objs})
    real["veerpont"] = [(me, to_city @ mw) for me, mw in real["veerpont"]]
    used = sorted({mt.name for me, _ in real["veerpont"] for mt in me.materials if mt})
    info = dict(yaw_deg=math.degrees(theta), lamps=[], triangles={},
                materials={n: export_ue.material_info(bpy.data.materials[n]) for n in used})
    info["triangles"]["veerpont"] = export_ue.export_group("veerpont", real["veerpont"], out, {n: n for n in used})
    (out / "veerpont.json").write_text(json.dumps(info, indent=1, default=str), encoding="utf-8")
    print(f"[veerpont] export: {info['triangles']} triangles, {len(used)} materials", flush=True)


def main():
    a = parse()
    sc = st.setup(argparse.Namespace(samples=a.samples))
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    mats = gevel.materials()
    b, m = build(sc.collection, mats)
    print(f"[veerpont] {len(b.objs)} parts", flush=True)
    if a.export:
        export(b)
    water = bpy.data.materials.get("Water") or bs.simple("Ctx_water", (0.03, 0.05, 0.05), 0.05)
    quay = bs.lib("klinkers", "Ctx_quay")
    bs.slab("Ctx_water", (-200, -200, WL - 0.02), (200, DP, WL), water, coll=sc.collection)
    bs.slab("Ctx_quay", (-200, DP, -3.0), (200, 60, 0.0), quay, coll=sc.collection)
    nrng = np.random.default_rng(7)
    resx, resy = (int(v) for v in a.res.split("x"))
    sc.render.resolution_x, sc.render.resolution_y = resx, resy
    cams = {
        "kade": ((14.0, 22.0, 1.7), (8.0, -6.0, 0.0), 22),
        "dek": ((8.0, 9.5, 1.6), (8.0, -18.0, 0.5), 22),
        "zij": ((-22.0, -10.0, 2.0), (8.0, -6.0, 0.5), 26),
        "lucht": ((-30.0, 30.0, 30.0), (8.0, -6.0, 0.0), 30),
    }
    want = list(cams) if a.cams == "all" else [c for c in a.cams.split(",") if c != "none"]
    for name in want:
        loc, tgt, f = cams[name]
        st.camera(sc, name, loc, tgt, f)
        st.render(sc, name, out, nrng, a.look, dict(building="veerpont", size=[L, DP]))
    if a.save:
        p = ROOT / "assets" / "buildings" / "veerpont.blend"
        p.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(p))


if __name__ == "__main__":
    main()
