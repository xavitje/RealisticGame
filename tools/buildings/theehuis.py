"""Stad stap 4b: het theehuis aan de vijver in het park (16 x 12 m), een houten paviljoen uit 1910 met een terras.

Run: blender -b --factory-startup -P tools/buildings/theehuis.py -- [--samples 128] [--res 1920x1080] [--cams all]
         [--out renders/stad/theehuis] [--save] [--export]
--export writes unreal/export/theehuis/ (one Nanite mesh in the city frame, like politie.py).

Layout (local m): x along the front (y = 0, facing -y: the path), y to the back (the pond side).
- A pavilion of 10 x 7 m on a brick plinth: white painted timber posts, glass between them (small panes over a
  low panelled parapet), double doors in the middle of the front, a steep hipped roof of dark tiles with a deep
  overhang on brackets, a lantern with a weather vane on the top.
- A wooden terrace round the back and the sides (to the plot edge), with railings, tables and chairs, parasols.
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
from politie import B  # noqa: E402

L, DP = 16.0, 12.0
PX0, PX1, PY0, PY1 = 3.0, 13.0, 1.0, 8.0      # the pavilion
PL, E, RISE, OVER = 0.6, 3.6, 3.4, 1.1          # plinth, eaves (above the plinth), roof rise, overhang
DECK = 0.45                                       # terrace level


def parse():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--samples", type=int, default=128)
    ap.add_argument("--res", default="1920x1080")
    ap.add_argument("--cams", default="all")
    ap.add_argument("--out", default=str(ROOT / "renders" / "stad" / "theehuis"))
    ap.add_argument("--look", default="AgX - Medium High Contrast")
    ap.add_argument("--save", action="store_true")
    ap.add_argument("--export", action="store_true")
    return ap.parse_args(argv)


class M:
    def __init__(self, mats):
        self.white = bs.lib("hout_geverfd", "Th_white", color=(0.86, 0.85, 0.80), wear=0.35, dirt=0.35, paint=1.0)
        self.green = bs.lib("hout_geverfd", "Th_green", color=(0.10, 0.26, 0.18), wear=0.4, dirt=0.35, paint=1.0)
        self.deck = bs.lib("hout_kaal", "Th_deck")
        self.brick = bs.lib("baksteen", "Th_brick", dirt=0.45, wear=0.25)
        self.roof = bs.lib("dakpannen", "Th_roof", color=(0.20, 0.20, 0.22), dirt=0.45, wear=0.2)
        self.zinc = bs.simple("Th_zinc", (0.42, 0.43, 0.44), 0.45, metallic=0.8, noise=0.1)
        self.copper = bs.simple("Th_copper", (0.28, 0.50, 0.42), 0.55, metallic=0.2, noise=0.25, scale=6.0)
        self.metal = bs.simple("Th_chair", (0.06, 0.07, 0.07), 0.45, metallic=0.7)
        self.cloth = bs.simple("Th_parasol", (0.85, 0.82, 0.72), 0.8, noise=0.2, scale=4.0)
        self.table = bs.simple("Th_table", (0.80, 0.80, 0.78), 0.5)
        self.glass = mats["glass"]
        self.inside = bpy.data.materials.get("Gevel_shop") or mats["room"]


def hip_roof(b, m, x0, x1, y0, y1, z, rise):
    """Hipped roof with a short ridge along x, tiles UV'd along the eaves."""
    xc0, xc1 = x0 + (y1 - y0) / 2, x1 - (y1 - y0) / 2
    yc = (y0 + y1) / 2
    top = [Vector((xc0, yc, z + rise)), Vector((xc1, yc, z + rise))]
    ring = [Vector((x0, y0, z)), Vector((x1, y0, z)), Vector((x1, y1, z)), Vector((x0, y1, z))]
    faces = [(ring[0], ring[1], top[1], top[0]), (ring[1], ring[2], top[1]), (ring[2], ring[3], top[0], top[1]),
             (ring[3], ring[0], top[0])]
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    for q in faces:
        fc = bm.faces.new([bm.verts.new(v) for v in q])
        e = (q[1] - q[0]).normalized()
        for lp in fc.loops:
            c = lp.vert.co - q[0]
            lp[uvl].uv = (c.dot(e), c.z * 1.5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for fc in bm.faces:
        if fc.normal.z < 0:
            fc.normal_flip()
    o = bs.mesh_obj(b.name("Roof"), bm, m.roof, b.coll)
    o.data.shade_flat()
    b.objs.append(o)
    for (a, c) in zip(ring, ring[1:] + ring[:1]):                 # gutters round the eaves
        b.box("Gutter", (min(a.x, c.x) - 0.08, min(a.y, c.y) - 0.08, z - 0.15), (max(a.x, c.x) + 0.08, max(a.y, c.y) + 0.08, z),
              m.zinc)
    for a, c in ((ring[0], top[0]), (ring[1], top[1]), (ring[2], top[1]), (ring[3], top[0])):   # hip rolls
        n = 8
        for i in range(n):
            p = a.lerp(c, (i + 0.5) / n)
            b.box("Hip", (p.x - 0.1, p.y - 0.1, p.z - 0.02), (p.x + 0.1, p.y + 0.1, p.z + 0.12), m.zinc)
    return top


def walls(b, m, rng):
    z0 = PL
    b.box("Plinth", (PX0 - 0.2, PY0 - 0.2, 0.0), (PX1 + 0.2, PY1 + 0.2, PL), m.brick)
    b.box("Floor", (PX0, PY0, PL - 0.05), (PX1, PY1, PL), m.deck)
    sides = [((PX0, PY0), (PX1, PY0)), ((PX1, PY0), (PX1, PY1)), ((PX1, PY1), (PX0, PY1)), ((PX0, PY1), (PX0, PY0))]
    for k, ((ax, ay), (cx, cy)) in enumerate(sides):
        n = math.dist((ax, ay), (cx, cy))
        dx, dy = (cx - ax) / n, (cy - ay) / n
        nb = max(2, round(n / 1.25))
        for i in range(nb + 1):
            t = n * i / nb
            x, y = ax + dx * t, ay + dy * t
            b.box("Post", (x - 0.09, y - 0.09, z0), (x + 0.09, y + 0.09, z0 + E), m.white)
        for i in range(nb):
            t0, t1 = n * i / nb + 0.09, n * (i + 1) / nb - 0.09
            pa = (ax + dx * t0, ay + dy * t0)
            pc = (ax + dx * t1, ay + dy * t1)
            lo = (min(pa[0], pc[0]) - abs(dy) * 0.05, min(pa[1], pc[1]) - abs(dx) * 0.05)
            hi = (max(pa[0], pc[0]) + abs(dy) * 0.05, max(pa[1], pc[1]) + abs(dx) * 0.05)
            door = k == 0 and i in (nb // 2 - 1, nb // 2) if nb % 2 == 0 else k == 0 and i == nb // 2
            zg = z0 if door else z0 + 0.8
            if not door:                                         # panelled parapet under the glass
                b.box("Parapet", (*lo, z0), (*hi, z0 + 0.8), m.green)
                b.box("Sill", (lo[0] - abs(dy) * 0.05, lo[1] - abs(dx) * 0.05, z0 + 0.78),
                      (hi[0] + abs(dy) * 0.05, hi[1] + abs(dx) * 0.05, z0 + 0.84), m.white)
            b.box("Glass", (lo[0] + abs(dy) * 0.04, lo[1] + abs(dx) * 0.04, zg),
                  (hi[0] - abs(dy) * 0.04, hi[1] - abs(dx) * 0.04, z0 + E - 0.3), m.glass)
            zt = z0 + E - 0.85                                   # transom with small panes above it
            b.box("Transom", (*lo, zt - 0.04), (*hi, zt + 0.04), m.white)
            for s in (1 / 3, 2 / 3):
                xm, ym = pa[0] + (pc[0] - pa[0]) * s, pa[1] + (pc[1] - pa[1]) * s
                b.box("Bar", (xm - 0.02 - abs(dy) * 0.05, ym - 0.02 - abs(dx) * 0.05, zt),
                      (xm + 0.02 + abs(dy) * 0.05, ym + 0.02 + abs(dx) * 0.05, z0 + E - 0.3), m.white)
            if door:
                b.box("Door_rail", (*lo, z0 + 1.0), (*hi, z0 + 1.08), m.white)
        b.box("Head", (min(ax, cx) - 0.1, min(ay, cy) - 0.1, z0 + E - 0.3), (max(ax, cx) + 0.1, max(ay, cy) + 0.1, z0 + E),
              m.white)
    b.box("Inside", (PX0 + 1.5, PY0 + 2.5, z0), (PX1 - 1.5, PY0 + 2.52, z0 + E - 0.3), m.inside)
    # steps up to the doors
    xc = (PX0 + PX1) / 2
    for i in range(3):
        b.box("Step", (xc - 1.4 + 0.1 * i, PY0 - 0.9 + 0.3 * i, 0.2 * i), (xc + 1.4 - 0.1 * i, PY0, 0.2 * (i + 1)), m.brick)


def roof(b, m):
    z = PL + E
    b.box("Soffit", (PX0 - OVER, PY0 - OVER, z - 0.02), (PX1 + OVER, PY1 + OVER, z), m.white)
    for x in np.arange(PX0, PX1 + 0.01, (PX1 - PX0) / 6):        # brackets under the overhang
        for y, s in ((PY0, -1), (PY1, 1)):
            for k in range(4):
                b.box("Bracket", (x - 0.05, min(y, y + s * (0.9 - k * 0.2)), z - 0.15 - k * 0.15),
                      (x + 0.05, max(y, y + s * (0.9 - k * 0.2)), z - k * 0.15), m.white)
    top = hip_roof(b, m, PX0 - OVER, PX1 + OVER, PY0 - OVER, PY1 + OVER, z, RISE)
    c = (top[0] + top[1]) / 2                                     # lantern with a vane
    b.box("Lantern", (c.x - 0.6, c.y - 0.6, c.z - 0.3), (c.x + 0.6, c.y + 0.6, c.z + 0.6), m.white)
    for s in (-1, 1):
        b.box("Lantern_glass", (c.x - 0.45, c.y + s * 0.6 - 0.01, c.z - 0.1), (c.x + 0.45, c.y + s * 0.6 + 0.01, c.z + 0.45), m.glass)
    b.box("Lantern_cap", (c.x - 0.75, c.y - 0.75, c.z + 0.6), (c.x + 0.75, c.y + 0.75, c.z + 0.75), m.copper)
    b.box("Vane_rod", (c.x - 0.02, c.y - 0.02, c.z + 0.75), (c.x + 0.02, c.y + 0.02, c.z + 2.0), m.metal)
    b.box("Vane", (c.x - 0.02, c.y - 0.5, c.z + 1.6), (c.x + 0.02, c.y + 0.4, c.z + 1.85), m.copper)


def terrace(b, m, rng):
    """A deck on posts round the sides and the back, a railing on the pond side, tables, chairs and parasols."""
    for lo, hi in (((0.5, PY0), (PX0, DP - 0.5)), ((PX1, PY0), (L - 0.5, DP - 0.5)), ((PX0, PY1), (PX1, DP - 0.5))):
        b.box("Deck", (*lo, DECK - 0.08), (*hi, DECK), m.deck)
        for x in np.arange(lo[0] + 0.1, hi[0], 0.15):           # boards
            b.box("Gap", (x, lo[1], DECK - 0.002), (x + 0.008, hi[1], DECK + 0.001), m.metal)
        for x in (lo[0] + 0.2, hi[0] - 0.2):
            for y in np.arange(lo[1] + 0.2, hi[1], 1.8):
                b.box("Deck_post", (x - 0.08, y - 0.08, 0.0), (x + 0.08, y + 0.08, DECK - 0.08), m.deck)
    y = DP - 0.5                                                  # railing along the pond
    for x in np.arange(0.5, L - 0.4, 1.5):
        b.box("Rail_post", (x - 0.05, y - 0.05, DECK), (x + 0.05, y + 0.05, DECK + 1.0), m.white)
    b.box("Rail", (0.5, y - 0.06, DECK + 0.95), (L - 0.5, y + 0.06, DECK + 1.05), m.white)
    for x in np.arange(0.6, L - 0.5, 0.12):
        b.box("Baluster", (x - 0.015, y - 0.015, DECK + 0.1), (x + 0.015, y + 0.015, DECK + 0.95), m.white)
    for x in (0.5, L - 0.5):
        b.box("Rail", (x - 0.06, PY0, DECK + 0.95), (x + 0.06, DP - 0.5, DECK + 1.05), m.white)
    for (tx, ty) in ((1.7, 3.0), (1.7, 6.5), (14.3, 3.0), (14.3, 6.5), (5.0, 10.2), (8.0, 10.2), (11.0, 10.2)):
        table(b, m, tx, ty, rng)


def table(b, m, x, y, rng):
    b.box("Table_top", (x - 0.4, y - 0.4, DECK + 0.72), (x + 0.4, y + 0.4, DECK + 0.75), m.table)
    b.box("Table_leg", (x - 0.03, y - 0.03, DECK), (x + 0.03, y + 0.03, DECK + 0.72), m.metal)
    for a in (0.0, math.pi / 2, math.pi, 3 * math.pi / 2):
        cx, cy = x + 0.7 * math.cos(a + rng.uniform(-0.2, 0.2)), y + 0.7 * math.sin(a + rng.uniform(-0.2, 0.2))
        b.box("Seat", (cx - 0.22, cy - 0.22, DECK + 0.44), (cx + 0.22, cy + 0.22, DECK + 0.47), m.metal)
        for dx, dy in ((-0.18, -0.18), (0.18, -0.18), (-0.18, 0.18), (0.18, 0.18)):
            b.box("Chair_leg", (cx + dx - 0.015, cy + dy - 0.015, DECK), (cx + dx + 0.015, cy + dy + 0.015, DECK + 0.44), m.metal)
        bx, by = cx + 0.22 * math.cos(a), cy + 0.22 * math.sin(a)    # the back, away from the table
        b.box("Chair_back", (bx - 0.2 * abs(math.sin(a)) - 0.015, by - 0.2 * abs(math.cos(a)) - 0.015, DECK + 0.47),
              (bx + 0.2 * abs(math.sin(a)) + 0.015, by + 0.2 * abs(math.cos(a)) + 0.015, DECK + 0.9), m.metal)
    b.box("Parasol_pole", (x - 0.025, y - 0.025, DECK + 0.75), (x + 0.025, y + 0.025, DECK + 2.4), m.metal)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=False, segments=8, radius1=1.3, radius2=0.05, depth=0.5)
    bmesh.ops.translate(bm, verts=bm.verts, vec=(x, y, DECK + 2.25))
    bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=0.01)
    bs.uv_world(bm)
    b.objs.append(bs.mesh_obj(b.name("Parasol"), bm, m.cloth, b.coll))


def build(coll, mats, rng):
    m = M(mats)
    b = B(coll)
    walls(b, m, rng)
    roof(b, m)
    terrace(b, m, rng)
    return b, m


def export(b):
    sys.path.insert(0, str(ROOT / "tools" / "street"))
    import export_ue
    plan = json.loads((ROOT / "assets" / "city" / "stadsplan.json").read_text(encoding="utf-8"))
    poly = next(p["poly"] for p in plan["buildings"] if p["id"] == "theehuis")
    fl, fr = Vector((*poly[1], 0.0)), Vector((*poly[2], 0.0))
    theta = math.atan2(fr.y - fl.y, fr.x - fl.x)
    to_city = Matrix.Translation(fl) @ Matrix.Rotation(theta, 4, "Z")
    assert abs((fr - fl).length - L) < 0.1, "plan front differs from the model"
    assert abs((Vector((*poly[0], 0.0)) - fl).length - DP) < 0.1, "plan depth differs from the model"
    objs = [o for o in b.objs if o.type == "MESH" and o.name in bpy.data.objects]
    out = ROOT / "unreal" / "export" / "theehuis"
    out.mkdir(parents=True, exist_ok=True)
    real = export_ue.realize_all({"theehuis": objs})
    real["theehuis"] = [(me, to_city @ mw) for me, mw in real["theehuis"]]
    used = sorted({mt.name for me, _ in real["theehuis"] for mt in me.materials if mt})
    info = dict(yaw_deg=math.degrees(theta), lamps=[], triangles={},
                materials={n: export_ue.material_info(bpy.data.materials[n]) for n in used})
    info["triangles"]["theehuis"] = export_ue.export_group("theehuis", real["theehuis"], out, {n: n for n in used})
    (out / "theehuis.json").write_text(json.dumps(info, indent=1, default=str), encoding="utf-8")
    print(f"[theehuis] export: {info['triangles']} triangles, {len(used)} materials", flush=True)


def main():
    a = parse()
    sc = st.setup(argparse.Namespace(samples=a.samples))
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    mats = gevel.materials()
    b, m = build(sc.collection, mats, random.Random(1910))
    print(f"[theehuis] {len(b.objs)} parts", flush=True)
    if a.export:
        export(b)
    grass = bs.lib("gras", "Ctx_gras")
    far = bs.lib("weiland", "Ctx_weiland")
    water = bpy.data.materials.get("Water") or bs.simple("Ctx_water", (0.03, 0.05, 0.05), 0.05)
    # the pond bank runs under the back of the terrace (the plot reaches 1 m over the water, stadsplan.py)
    bs.slab("Ctx_grass", (-60, -60, -0.3), (L + 60, DP - 2.0, 0.0), grass, coll=sc.collection)
    bs.slab("Ctx_pond", (-200, DP - 2.0, -0.3), (L + 200, DP + 120, -0.15), water, coll=sc.collection)
    bs.slab("Ctx_bank", (-200, DP + 120, -0.3), (L + 200, DP + 400, 0.0), far, coll=sc.collection)
    nrng = np.random.default_rng(7)
    resx, resy = (int(v) for v in a.res.split("x"))
    sc.render.resolution_x, sc.render.resolution_y = resx, resy
    cams = {
        "pad": ((8.0, -14.0, 1.7), (8.0, 4.0, 3.0), 24),
        "hoek": ((-8.0, -8.0, 1.7), (8.0, 6.0, 3.0), 22),
        "terras": ((3.5, 10.6, DECK + 1.6), (14.0, 5.0, 2.0), 22),
        "vijver": ((8.0, 40.0, 1.5), (8.0, 4.0, 3.0), 26),
    }
    want = list(cams) if a.cams == "all" else [c for c in a.cams.split(",") if c != "none"]
    for name in want:
        loc, tgt, f = cams[name]
        st.camera(sc, name, loc, tgt, f)
        st.render(sc, name, out, nrng, a.look, dict(building="theehuis", size=[L, DP]))
    if a.save:
        p = ROOT / "assets" / "buildings" / "theehuis.blend"
        p.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(p))


if __name__ == "__main__":
    main()
