"""Stad stap 4b: de jachthaven in het IJ (120 x 30 m, 4 m uit de kade), drijvende steigers met sloepen en speedboten.

Run: blender -b --factory-startup -P tools/buildings/jachthaven.py -- [--samples 128] [--res 1920x1080] [--cams all]
         [--out renders/stad/jachthaven] [--save] [--export]
--export writes unreal/export/jachthaven/ (one Nanite mesh in the city frame, like politie.py) and "boats": the
berths with their boat type, for when the boats become their own (stealable) actors.

Frame: the plot of the plan: x along its front (y = 0, the open IJ, facing -y), y towards the quay; the quay edge is
at y = 34 (street level z = 0), the water at z = -1.07 (the Unreal water planes).
- A floating main walkway along the quay (y 22..24.5) on pontoon floats, reached by a hinged aluminium gangway
  from the quay with railings and a gate.
- Finger piers every 6 m to the north (10 m long), steel piles at their ends, power and water pedestals.
- A wave screen pontoon along the front (y 0..2), joined to the main walkway at both ends.
- Boats (downloaded models, ext_props): speedboats and RIBs in the berths, motor yachts and sailing yachts moored
  along the inside of the wave screen.
- Lamp posts and life ring posts along the walkway, cleats, fenders.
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
import gevel  # noqa: E402
import ext_props  # noqa: E402
from politie import B  # noqa: E402

L, DP = 120.0, 30.0
WL = -1.07
QUAY = 34.0
WD = WL + 0.5                      # walkway deck
MAIN = (22.0, 24.5)
SCREEN = (0.0, 2.0)
FINGERS = [4.0 + 6.0 * i for i in range(19)]   # x of every finger pier
FY0, FY1 = 12.0, MAIN[0]
# downloaded boats (assets/props_ext, ext_props): length (m) and draft below the waterline (m)
BERTH = {"speedboot": (7.5, 0.45)}     # the RIB model came rolled over and without textures: left out
ALONG = [("motorjacht_a", 13.0, 0.9), ("zeiljacht", 9.5, 1.6), ("motorjacht_b", 12.0, 0.9), ("zeiljacht", 9.0, 1.6)]


def parse():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--samples", type=int, default=128)
    ap.add_argument("--res", default="1920x1080")
    ap.add_argument("--cams", default="all")
    ap.add_argument("--out", default=str(ROOT / "renders" / "stad" / "jachthaven"))
    ap.add_argument("--look", default="AgX - Medium High Contrast")
    ap.add_argument("--save", action="store_true")
    ap.add_argument("--export", action="store_true")
    return ap.parse_args(argv)


class M:
    def __init__(self, mats):
        self.deck = bs.lib("hout_kaal", "Jh_deck")
        self.float = bs.lib("beton", "Jh_float", color=(0.55, 0.55, 0.53), dirt=0.7, wear=0.5)
        self.alu = bs.simple("Jh_alu", (0.62, 0.63, 0.64), 0.35, metallic=0.9, noise=0.1)
        self.pile = bs.lib("metaal_roestig", "Jh_pile")
        self.pilecap = bs.simple("Jh_pilecap", (0.85, 0.85, 0.82), 0.5)
        self.pedestal = bs.simple("Jh_pedestal", (0.12, 0.30, 0.55), 0.4)
        self.red = bs.simple("Jh_red", (0.70, 0.05, 0.04), 0.5)
        self.white = bs.simple("Jh_white", (0.88, 0.88, 0.86), 0.35)
        self.gelcoat = bs.simple("Jh_gelcoat", (0.90, 0.90, 0.88), 0.25, noise=0.1, scale=2.0)
        self.navy = bs.simple("Jh_navy", (0.03, 0.06, 0.14), 0.25)
        self.teak = bs.lib("hout_kaal", "Jh_teak")
        self.cushion = bs.simple("Jh_cushion", (0.75, 0.72, 0.64), 0.85, noise=0.2, scale=6.0)
        self.black = bs.simple("Jh_black", (0.02, 0.02, 0.02), 0.5)
        self.rope = bs.simple("Jh_rope", (0.80, 0.76, 0.66), 0.9)
        self.lamp = bs.simple("Jh_lamp", (0.95, 0.95, 0.90), 0.3)
        self.glass = mats["glass"]


def walkway(b, m, x0, x1, y0, y1, posts=True):
    """A floating walkway: plank deck on a concrete float, a timber edge, cleats every 3 m."""
    b.box("Float", (x0, y0, WL - 0.45), (x1, y1, WD - 0.12), m.float)
    b.box("Deck", (x0, y0, WD - 0.12), (x1, y1, WD), m.deck)
    along_x = (x1 - x0) > (y1 - y0)
    if along_x:
        for y in np.arange(y0 + 0.14, y1, 0.14):
            b.box("Gap", (x0, y - 0.006, WD - 0.004), (x1, y + 0.006, WD + 0.001), m.black)
        for y in (y0, y1 - 0.1):
            b.box("Edge", (x0, y, WD - 0.3), (x1, y + 0.1, WD + 0.02), m.deck)
        for x in np.arange(x0 + 1.5, x1, 3.0) if posts else ():
            for y in (y0 + 0.15, y1 - 0.15):
                b.box("Cleat", (x - 0.15, y - 0.04, WD), (x + 0.15, y + 0.04, WD + 0.08), m.alu)
    else:
        for x in np.arange(x0 + 0.14, x1, 0.14):
            b.box("Gap", (x - 0.006, y0, WD - 0.004), (x + 0.006, y1, WD + 0.001), m.black)
        for x in (x0, x1 - 0.1):
            b.box("Edge", (x, y0, WD - 0.3), (x + 0.1, y1, WD + 0.02), m.deck)
        for y in np.arange(y0 + 1.5, y1, 3.0) if posts else ():
            for x in (x0 + 0.15, x1 - 0.15):
                b.box("Cleat", (x - 0.04, y - 0.15, WD), (x + 0.04, y + 0.15, WD + 0.08), m.alu)


def pile(b, m, x, y, top=1.6):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=16, radius1=0.2, radius2=0.2, depth=top - (WL - 2.0))
    bmesh.ops.translate(bm, verts=bm.verts, vec=(x, y, (top + WL - 2.0) / 2))
    bs.uv_world(bm)
    o = bs.mesh_obj(b.name("Pile"), bm, m.pile, b.coll)
    o.data.shade_smooth()
    b.objs.append(o)
    b.box("Pile_cap", (x - 0.22, y - 0.22, top), (x + 0.22, y + 0.22, top + 0.08), m.pilecap)
    b.box("Pile_ring", (x - 0.23, y - 0.23, WD - 0.2), (x + 0.23, y + 0.23, WD + 0.1), m.alu)


def gangway(b, m):
    """Hinged aluminium gangway from the quay (y = QUAY, z = 0) down to the main walkway, with railings and a gate."""
    x0, x1 = 58.8, 60.2
    y0, y1 = MAIN[1] - 0.3, QUAY - 0.4
    bm = bmesh.new()
    v = [bm.verts.new(p) for p in ((x0, y0, WD), (x1, y0, WD), (x1, y1, 0.0), (x0, y1, 0.0))]
    bm.faces.new(v)
    bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=0.08)
    bs.uv_world(bm)
    b.objs.append(bs.mesh_obj(b.name("Gangway"), bm, m.alu, b.coll))
    for x in (x0, x1 - 0.05):
        for t in np.linspace(0, 1, 7):
            yy = y0 + (y1 - y0) * t
            zz = WD + (0.0 - WD) * t
            b.box("Gw_post", (x, yy - 0.025, zz), (x + 0.05, yy + 0.025, zz + 1.0), m.alu)
        bm = bmesh.new()
        v = [bm.verts.new(p) for p in ((x, y0, WD + 0.95), (x + 0.05, y0, WD + 0.95), (x + 0.05, y1, 0.95), (x, y1, 0.95))]
        bm.faces.new(v)
        bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=0.05)
        bs.uv_world(bm)
        b.objs.append(bs.mesh_obj(b.name("Gw_rail"), bm, m.alu, b.coll))
    # gate on the quay with a sign, posts on both sides
    for x in (x0 - 0.3, x1 + 0.2):
        b.box("Gate_post", (x, QUAY - 0.3, 0.0), (x + 0.1, QUAY - 0.2, 1.6), m.alu)
    for xx in np.arange(x0 - 0.2, x1 + 0.2, 0.12):
        b.box("Gate_bar", (xx, QUAY - 0.28, 0.1), (xx + 0.02, QUAY - 0.22, 1.5), m.alu)
    b.box("Gate_sign", (x0, QUAY - 0.32, 1.6), (x1, QUAY - 0.29, 2.0), m.pedestal)


def furniture(b, m, rng):
    for x in FINGERS[::2]:                                       # lamp posts on the main walkway
        b.box("Lamp_post", (x - 0.04, MAIN[0] + 0.2, WD), (x + 0.04, MAIN[0] + 0.28, WD + 1.1), m.alu)
        b.box("Lamp_head", (x - 0.08, MAIN[0] + 0.16, WD + 1.1), (x + 0.08, MAIN[0] + 0.32, WD + 1.25), m.lamp)
    for x in FINGERS[1::2]:                                      # power / water pedestals at the finger roots
        b.box("Pedestal", (x - 0.15, MAIN[0] + 0.15, WD), (x + 0.15, MAIN[0] + 0.45, WD + 0.95), m.pedestal)
        b.box("Pedestal_top", (x - 0.17, MAIN[0] + 0.13, WD + 0.95), (x + 0.17, MAIN[0] + 0.47, WD + 1.02), m.white)
    for x in (20.0, 60.0, 100.0):                                # life ring posts
        b.box("Ring_post", (x - 0.04, MAIN[1] - 0.3, WD), (x + 0.04, MAIN[1] - 0.22, WD + 1.3), m.red)
        b.box("Ring", (x - 0.35, MAIN[1] - 0.36, WD + 0.6), (x + 0.35, MAIN[1] - 0.3, WD + 1.25), m.red)


def build(coll, mats, rng):
    m = M(mats)
    b = B(coll)
    walkway(b, m, 0.0, L, *MAIN)
    walkway(b, m, 0.0, L, *SCREEN)
    for x0, x1 in ((0.0, 2.0), (L - 2.0, L)):                     # the ends that join the screen to the main walkway
        walkway(b, m, x0, x1, SCREEN[1], MAIN[0], posts=False)
    pr = ext_props.Props(coll)
    boats = []
    kinds = [k for k in BERTH if ext_props.have(k)]
    assert kinds, "no boat models in assets/props_ext (speedboot, rib)"
    for i, x in enumerate(FINGERS):
        walkway(b, m, x - 0.4, x + 0.4, FY0, FY1)
        pile(b, m, x, FY0 - 0.35)
        for s in (-1, 1):                                       # a berth on each side of the finger (3 m wide)
            if rng.random() < 0.2 or not (3.0 < x + s * 1.6 < L - 3.0):
                continue
            kind = rng.choice(kinds)
            length, draft = BERTH[kind]
            bx, by = x + s * 1.65, FY1 - length / 2 - 0.6
            pr.put(kind, bx, by, WL - draft, rng.uniform(-2, 2), length=length)
            boats.append([bx, by, kind, length])
    x = 4.0                                                     # the big boats moored along the inside of the screen
    for kind, length, draft in ALONG:
        if not ext_props.have(kind):
            continue
        pr.put(kind, x + length / 2, SCREEN[1] + 2.4, WL - draft, -90.0, length=length)
        boats.append([x + length / 2, SCREEN[1] + 2.4, kind, length])
        x += length + 4.0
    for x in np.arange(10.0, L, 20.0):                          # piles along the main walkway and the screen
        pile(b, m, x, MAIN[1] + 0.35)
        pile(b, m, x, SCREEN[0] - 0.35, top=1.2)
    gangway(b, m)
    furniture(b, m, rng)
    return b, m, pr, boats


def export(b, pr, boats):
    sys.path.insert(0, str(ROOT / "tools" / "street"))
    import export_ue
    plan = json.loads((ROOT / "assets" / "city" / "stadsplan_v2.json").read_text(encoding="utf-8"))
    poly = next(p["poly"] for p in plan["buildings"] if p["id"] == "jachthaven")
    fl, fr = Vector((*poly[1], 0.0)), Vector((*poly[2], 0.0))
    theta = math.atan2(fr.y - fl.y, fr.x - fl.x)
    to_city = Matrix.Translation(fl) @ Matrix.Rotation(theta, 4, "Z")
    assert abs((fr - fl).length - L) < 0.1, "plan front differs from the model"
    assert abs((Vector((*poly[0], 0.0)) - fl).length - DP) < 0.1, "plan depth differs from the model"
    objs = [o for o in b.objs if o.type == "MESH" and o.name in bpy.data.objects]
    out = ROOT / "unreal" / "export" / "jachthaven"
    out.mkdir(parents=True, exist_ok=True)
    real = export_ue.realize_all({"jachthaven": objs})
    real["jachthaven"] = [(me, to_city @ mw) for me, mw in real["jachthaven"]]
    used = sorted({mt.name for me, _ in real["jachthaven"] for mt in me.materials if mt})
    info = dict(yaw_deg=math.degrees(theta), lamps=[], triangles={},
                materials={n: export_ue.material_info(bpy.data.materials[n]) for n in used},
                boats=[[*(to_city @ Vector((x, y, WL)))[:3], 90.0 + math.degrees(theta), kind, length]
                       for x, y, kind, length in boats],
                props=pr.to_json(to_city, theta))
    pr.for_unreal(out)
    info["triangles"]["jachthaven"] = export_ue.export_group("jachthaven", real["jachthaven"], out, {n: n for n in used})
    (out / "jachthaven.json").write_text(json.dumps(info, indent=1, default=str), encoding="utf-8")
    print(f"[jachthaven] export: {info['triangles']} triangles, {len(used)} materials, {len(boats)} boats", flush=True)


def main():
    a = parse()
    sc = st.setup(argparse.Namespace(samples=a.samples))
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    mats = gevel.materials()
    b, m, pr, boats = build(sc.collection, mats, random.Random(4))
    print(f"[jachthaven] {len(b.objs)} parts, {len(boats)} boats", flush=True)
    if a.export:
        export(b, pr, boats)
    water = bpy.data.materials.get("Water") or bs.simple("Ctx_water", (0.03, 0.05, 0.05), 0.05)
    quay = bs.lib("klinkers", "Ctx_quay")
    bs.slab("Ctx_water", (-200, -200, WL - 0.02), (L + 200, QUAY, WL), water, coll=sc.collection)
    bs.slab("Ctx_quay", (-200, QUAY, -3.0), (L + 200, QUAY + 40, 0.0), quay, coll=sc.collection)
    nrng = np.random.default_rng(7)
    resx, resy = (int(v) for v in a.res.split("x"))
    sc.render.resolution_x, sc.render.resolution_y = resx, resy
    cams = {
        "kade": ((52.0, 40.0, 1.7), (70.0, 10.0, -0.5), 22),
        "steiger": ((40.5, 23.2, WD + 1.6), (40.0, 8.0, -0.3), 20),
        "water": ((60.0, -25.0, 0.3), (60.0, 15.0, 0.0), 24),
        "lucht": ((-30.0, -40.0, 45.0), (60.0, 15.0, -1.0), 30),
    }
    want = list(cams) if a.cams == "all" else [c for c in a.cams.split(",") if c != "none"]
    for name in want:
        loc, tgt, f = cams[name]
        st.camera(sc, name, loc, tgt, f)
        st.render(sc, name, out, nrng, a.look, dict(building="jachthaven", size=[L, DP]))
    if a.save:
        p = ROOT / "assets" / "buildings" / "jachthaven.blend"
        p.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(p))


if __name__ == "__main__":
    main()
