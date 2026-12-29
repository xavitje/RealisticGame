"""Stap 20c (Rafi 13-12, screenshot 15:04: "a large part of the facade is missing" beside the museum): between the
museum's back-east pavilion and the first canal house of the row behind it (stad_184_31) the street wall had a 7 m
gap, and you looked straight into the yard behind the museum (the loading dock). A gatehouse (poortgebouw) closes it:
a brick front in the museum's style, flush with the pavilion, with a round-arched carriage gateway (the dock yard stays
reachable on foot and by van), an open iron gate, a window above, a cornice and a flat roof. Its own mesh, so the
museum (and the heist) is not re-exported.

Run: blender -b --factory-startup -P tools/buildings/museum_poort.py -- [--export] [--cams poort,erf]
--export writes unreal/export/museum_poort/ (city frame); then LAB_BUILDING=museum_poort import_basis.py and
LAB_OWN=museum_poort wereld_own.py.
"""
import argparse
import json
import math
import pathlib
import random
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import museum as mu  # noqa: E402
from politie import B, F, T, window  # noqa: E402

st, gevel = mu.st, mu.gevel

# museum frame (museum.py): x along the canal front, y to the back (y = 100). The back-east pavilion stands 0.6 m
# proud, to x 64.6 / y 100.6; stad_184_31 (scene.json) runs from y 107.98 (its south wall) between x 57.5 and 71.5.
X0, X1 = 57.5, mu.L + mu.PP            # back (yard) face, street face
Y0, Y1 = mu.DP + mu.PP, 107.93         # against the pavilion, against the house (5 cm air: no z-fighting)
G = Y1 - Y0
TOP = 12.6                             # under the pavilion (17.0) and the house (~20)
AW, AS = 2.1, 3.7                      # arch half width, springing height (crown 5.8)


def gate_face(b, m, f, rng, street):
    """One face (street or yard): the museum's plinth, brick, band and cornice, the arched gateway, a window above."""
    c = G / 2
    holes = [(c - AW, c + AW, 0.0, AS + AW)]
    win = (c - 0.85, c + 0.85, 8.5, 11.7)
    holes.append(win)
    window(b, m, f, *win, 0.14, rng)
    b.fbox("Sill", f, c - 0.95, c + 0.95, -0.08, 0.16, 8.4, 8.52, m.stone)
    b.fbox("Lintel", f, c - 1.0, c + 1.0, -0.08, T, 11.7, 12.1, m.stone)
    mu.facade(b, m, f, 0.0, G, rng, top=TOP, ext=(False, False), bays=False, extra=holes)
    top = AS + AW
    b.prism("Gate_arch_fill", f, [(c - AW, top + 0.01)] + mu.arc(c, AS, AW, math.pi, 0.0) + [(c + AW, top + 0.01)],
            0.0, T, m.brick)
    b.prism("Gate_archivolt", f, mu.arc(c, AS, AW + 0.35, 0.0, math.pi) + mu.arc(c, AS, AW, math.pi, 0.0), -0.08, 0.02,
            m.stone)
    b.prism("Gate_keystone", f, [(c - 0.2, top - 0.02), (c + 0.2, top - 0.02), (c + 0.28, top + 0.5),
                                 (c - 0.28, top + 0.5)], -0.12, 0.02, m.stone)
    for u in (c - AW - 0.45, c + AW):                     # stone jambs (posts) up to the springing
        b.fbox("Gate_jamb", f, u, u + 0.45, -0.1, T, 0.0, AS, m.stone)
        b.fbox("Gate_guard", f, u + (0.3 if u < c else 0.0), u + (0.45 if u < c else 0.15), -0.35, -0.1, 0.0, 0.9,
               m.stone, bevel=0.04)                       # schampstenen: wheel guards at the foot
    if street:                                            # the name plate of the dock entrance
        b.fbox("Gate_plate", f, c + AW + 0.6, c + AW + 1.4, -0.03, 0.0, 2.0, 2.45, m.iron)


def iron_gate(b, m):
    """Two open wrought-iron gate leaves, swung back against the passage walls just inside the street face."""
    hw = G / 2 - 0.05
    for side, y_wall in ((-1, Y0 + G / 2 - AW + 0.05), (1, Y0 + G / 2 + AW - 0.05)):
        x_h = X1 - T - 0.15                               # the hinge, just behind the jamb
        x_e = x_h - (AW - 0.05)                           # the leaf lies along the wall, into the passage
        y = y_wall - side * 0.06
        b.box("Gate_leaf_top", (x_e, y - 0.02, AS - 0.4), (x_h, y + 0.02, AS - 0.32), m.iron)
        b.box("Gate_leaf_mid", (x_e, y - 0.02, 1.2), (x_h, y + 0.02, 1.28), m.iron)
        b.box("Gate_leaf_bot", (x_e, y - 0.02, 0.12), (x_h, y + 0.02, 0.2), m.iron)
        for x in np.arange(x_e, x_h + 0.01, 0.12):
            b.box("Gate_bar", (x - 0.012, y - 0.012, 0.12), (x + 0.012, y + 0.012, AS - 0.2), m.iron)
    del hw


def build(coll, mats, rng):
    m = mu.M(mats)
    b = B(coll)
    gate_face(b, m, F(X1, Y0, 0, 1), rng, True)           # street face, outside = +x
    gate_face(b, m, F(X0, Y1, 0, -1), rng, False)         # yard face, outside = -x
    # side walls: against the pavilion and the house (closed: nothing shows through above the passage)
    b.box("Side_s", (X0, Y0, 0.0), (X1, Y0 + 0.12, TOP - 0.7), m.brick)
    b.box("Side_n", (X0, Y1 - 0.12, 0.0), (X1, Y1, TOP - 0.7), m.brick)
    # the passage: a plastered vault ceiling at the crown, cobbles, the upper floors a closed (dark) volume
    c = Y0 + G / 2
    b.box("Passage_ceiling", (X0 + T, c - AW, AS + AW), (X1 - T, c + AW, AS + AW + 0.2), m.wall)
    for s in (-1, 1):
        ya = c + s * AW
        b.box("Passage_wall", (X0 + T, min(ya, ya + s * 0.2), 0.0), (X1 - T, max(ya, ya + s * 0.2), AS + AW), m.wall)
    b.box("Passage_floor", (X0, c - AW, 0.0), (X1, c + AW, 0.04), m.floor)
    b.box("Roof", (X0, Y0, TOP - 0.7), (X1, Y1, TOP - 0.45), m.zinc)
    iron_gate(b, m)
    mu.LAMPS.clear()
    mu.LAMPS.append((X1 - T - 2.0, c, AS + AW - 0.3))      # a lamp under the vault
    b.box("Passage_lamp", (X1 - T - 2.15, c - 0.15, AS + AW - 0.35), (X1 - T - 1.85, c + 0.15, AS + AW), m.iron)
    return b, m


def export(b, m):
    """One Nanite mesh in the city frame (as museum.export) -> unreal/export/museum_poort/."""
    sys.path.insert(0, str(ROOT / "tools" / "street"))
    import export_ue
    plan = json.loads((ROOT / "assets" / "city" / "stadsplan_v2.json").read_text(encoding="utf-8"))
    poly = next(p["poly"] for p in plan["buildings"] if p["id"] == "museum")
    fl, fr = Vector((*poly[1], 0.0)), Vector((*poly[2], 0.0))
    theta = math.atan2(fr.y - fl.y, fr.x - fl.x)
    to_city = Matrix.Translation(fl) @ Matrix.Rotation(theta, 4, "Z")
    objs = [o for o in b.objs if o.type in ("MESH", "CURVE", "FONT") and o.name in bpy.data.objects]
    glass = [o for o in objs if o.type == "MESH" and o.data.materials and all(mt == m.glass for mt in o.data.materials)]
    objs = [o for o in objs if o not in glass]
    out = ROOT / "unreal" / "export" / "museum_poort"
    out.mkdir(parents=True, exist_ok=True)
    real = export_ue.realize_all({"museum_poort": objs, "museum_poort_glas": glass})
    for k in real:
        real[k] = [(me, to_city @ mw) for me, mw in real[k]]
    info = dict(yaw_deg=math.degrees(theta), materials={}, triangles={}, cars=[],
                lamps=[[round(v, 3) for v in (to_city @ Vector(p_))[:3]] for p_ in mu.LAMPS])
    used = sorted({mt.name for me, _ in real["museum_poort"] for mt in me.materials if mt})
    info["materials"] = {n: export_ue.material_info(bpy.data.materials[n]) for n in used}
    info["triangles"]["museum_poort"] = export_ue.export_group("museum_poort", real["museum_poort"], out, None)
    if real["museum_poort_glas"]:
        info["triangles"]["museum_poort_glas"] = export_ue.export_group("museum_poort_glas", real["museum_poort_glas"],
                                                                        out, None)
        info["materials"][m.glass.name] = export_ue.material_info(m.glass)
    (out / "museum_poort.json").write_text(json.dumps(info, indent=1), encoding="utf-8")
    print(f"[poort] export: {info['triangles']} triangles, {len(info['materials'])} materials", flush=True)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--samples", type=int, default=96)
    ap.add_argument("--res", default="1600x900")
    ap.add_argument("--cams", default="poort,erf")
    ap.add_argument("--out", default=str(ROOT / "renders" / "stad" / "museum_poort"))
    ap.add_argument("--export", action="store_true")
    a = ap.parse_args(argv)
    sc = st.setup(argparse.Namespace(samples=a.samples))
    out = pathlib.Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    b, m = build(sc.collection, gevel.materials(), random.Random(2012))
    print(f"[poort] {len(b.objs)} parts, gap {G:.2f} m", flush=True)
    if a.export:
        export(b, m)
    # stand-ins for the render: the pavilion corner and the house beside it, plain blocks
    mu_m = m
    b.box("Ctx_pavilion", (mu.L - mu.PAV, mu.DP - mu.PAV, 0.0), (X1, Y0, mu.EP), mu_m.brick)
    b.box("Ctx_house", (X0, Y1 + 0.05, 0.0), (71.49, 114.65, 18.0), mu_m.brick)
    cams = {"poort": ((X1 + 14.0, Y0 + G / 2 - 6.0, 1.7), (X1, Y0 + G / 2, 5.0), 24),
            "erf": ((X0 - 12.0, Y0 + G / 2 + 3.0, 1.7), (X0, Y0 + G / 2, 4.5), 24)}
    nrng = np.random.default_rng(7)
    resx, resy = (int(v) for v in a.res.split("x"))
    sc.render.resolution_x, sc.render.resolution_y = resx, resy
    for name in [c for c in a.cams.split(",") if c in cams]:
        loc, tgt, f = cams[name]
        st.camera(sc, name, loc, tgt, f)
        st.render(sc, name, out, nrng, "AgX - Medium High Contrast", dict(building="museum_poort"))


if __name__ == "__main__":
    main()
