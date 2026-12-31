"""A supermarket checkout after a real one (Wanzl "Standard cash desk": leaflets 1641 and 1681 EN, 0.878 m high, no name on it): steel
worktop with a packing recess, rollers and scanner, belt with bag hooks under it, tapered dark body on a steel plinth, the
cashier's box with drawers and a door, a lit lane number. The electronics are real models by Horrd (CC0,
assets/props_ext/LICENTIES.md): kassa_scherm, kassa_scanner, kassa_printer, pin_paal.

Look at one: blender -b --factory-startup -P tools/buildings/kassa.py -- [--samples 64] [--out renders/stad/kassa]
Local frame: the customer walks from the shop (y1, high y) to the door (y0) along the -x side; the cashier stands at +x."""
import argparse
import math
import pathlib
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Vector

ROOT = pathlib.Path(__file__).resolve().parents[2]
for sub in ("facade", "room", "lookdev", "materials", "aging", "buildings"):
    sys.path.insert(0, str(ROOT / "tools" / sub))
import build_shed as bs  # noqa: E402
import ext_props  # noqa: E402
import politie  # noqa: E402

LONG = 3.5                 # y0..y0 + LONG
RIM, PACK, SCAN = 0.878, 0.80, 0.866       # heights: rim, floor of the packing recess, scanner plate = belt
CLERK, CUSTOMER, TILL = (0.86, 1.55, 0.02), (-0.78, 1.45, 0.02), (0.57, 2.12, 0.66)


class Mats:
    def __init__(self, clear):
        s = bs.simple
        self.steel = s("Ck_steel", (0.60, 0.585, 0.56), 0.36, metallic=0.9)
        self.panel = s("Ck_panel", (0.052, 0.056, 0.064), 0.48)
        self.black = s("Ck_black", (0.016, 0.016, 0.017), 0.5)
        self.belt = s("Ck_belt", (0.020, 0.021, 0.022), 0.62)
        self.kraft = s("Ck_kraft", (0.42, 0.27, 0.145), 0.85)
        self.green = s("Ck_green", (0.03, 0.20, 0.07), 0.45)
        self.red = s("Ck_red", (0.55, 0.025, 0.02), 0.4)
        self.white = s("Ck_white", (0.82, 0.82, 0.80), 0.4)
        self.off = s("Ck_off", (0.20, 0.23, 0.21), 0.3)
        self.glow = s("Ck_glow", (0.1, 0.9, 0.2), 0.3)
        p = self.glow.node_tree.nodes["Principled BSDF"].inputs
        p["Emission Color"].default_value, p["Emission Strength"].default_value = (0.12, 1.0, 0.22, 1.0), 6.0
        self.glow["ue_glow"] = 700.0
        self.clear = clear


def solid(b, n, mat, lo, hi, bevel=0.004):
    """A block from two rectangles (x0, y0, x1, y1, z): the bottom and the top one, so its sides may slope."""
    bm = bmesh.new()
    a, c = ([bm.verts.new(p) for p in ((x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z))] for x0, y0, x1, y1, z in (lo, hi))
    bm.faces.new(a[::-1])
    bm.faces.new(c)
    for i in range(4):
        j = (i + 1) % 4
        bm.faces.new((a[i], a[j], c[j], c[i]))
    bm.normal_update()
    if bevel:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel, segments=2, affect="EDGES", profile=0.7)
        bm.normal_update()
    bs.uv_world(bm)
    o = bs.mesh_obj(b.name(n), bm, mat, b.coll)
    o.data.shade_smooth()
    o.data.set_sharp_from_angle(angle=math.radians(40))
    b.objs.append(o)


def pipe(b, mat, pts, r, seg=12):
    """A bent tube through the points, its corners rounded."""
    pts, out = [Vector(p) for p in pts], []
    for i, p in enumerate(pts):
        if i in (0, len(pts) - 1):
            out.append(p)
            continue
        u, v = pts[i - 1] - p, pts[i + 1] - p
        k = min(r * 4, u.length * 0.45, v.length * 0.45)
        q0, q1 = p + u.normalized() * k, p + v.normalized() * k
        out += [q0.lerp(p, t).lerp(p.lerp(q1, t), t) for t in np.linspace(0, 1, 6)]
    cu = bpy.data.curves.new("Pipe", "CURVE")
    cu.dimensions, cu.bevel_depth, cu.bevel_resolution, cu.use_fill_caps = "3D", r, max(1, seg // 4 - 1), True
    s = cu.splines.new("POLY")
    s.points.add(len(out) - 1)
    for w, p in zip(s.points, out):
        w.co = (*p, 1.0)
    s.use_smooth = True
    cu.materials.append(mat)
    o = bpy.data.objects.new(b.name("Pipe"), cu)
    b.coll.objects.link(o)
    b.objs.append(o)


def bag(b, m, x, y, z):
    """A stack of paper carrier bags on its hook, the shop's green print on the front."""
    for k in range(4):                     # each bag hangs a little further out and lower than the one behind it
        d, q = 0.009 * k, 0.004 * ((k * 7) % 3)
        b.box("Ck_bag", (x - 0.008 - d, y - 0.15 + q, z - 0.36 - q), (x - d, y + 0.15 + q, z - q), m.kraft, bevel=0.002)
    f = x - 0.0355
    b.box("Ck_bagprint", (f - 0.0008, y - 0.137, z - 0.25), (f, y + 0.163, z - 0.13), m.green)
    politie.letters(b, m, politie.F(f - 0.0008, 0.0, 0.0, -1.0), -(y + 0.012), z - 0.208, 0.0, "Buurman", 0.062, m.white, 1.0, 0.0006)
    pipe(b, m.kraft, [(x - 0.02, y - 0.05, z - 0.01), (x - 0.02, y - 0.05, z + 0.07), (x - 0.02, y + 0.05, z + 0.07), (x - 0.02, y + 0.05, z - 0.01)], 0.004, 8)


def divider(b, m, x, y, z, mat, yaw=0.0):
    """The "next customer" bar: a triangular bar, its words on the side the customer sees."""
    c, s = math.cos(yaw), math.sin(yaw)
    bm = bmesh.new()
    ring = lambda u: [bm.verts.new((x + c * u - s * v, y + s * u + c * v, z + w)) for v, w in ((-0.026, 0.0), (0.026, 0.0), (0.0, 0.048))]  # noqa: E731
    p, q = ring(-0.20), ring(0.20)
    bm.faces.new(p[::-1])
    bm.faces.new(q)
    for i in range(3):
        bm.faces.new((p[i], p[(i + 1) % 3], q[(i + 1) % 3], q[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bmesh.ops.bevel(bm, geom=bm.edges[:], offset=0.004, segments=2, affect="EDGES")
    o = bs.mesh_obj(b.name("Ck_divider"), bm, mat, b.coll)
    b.objs.append(o)


def number(b, m, x, y, nr, lit):
    """Clear plate on the pole with the lane number: green when the lane is open."""
    mat = m.glow if lit else m.off
    b.box("Ck_nr", (x - 0.31, y - 0.005, 2.06), (x - 0.01, y + 0.005, 2.38), m.clear)
    for z in (2.055, 2.38):
        b.box("Ck_nredge", (x - 0.31, y - 0.007, z), (x - 0.01, y + 0.007, z + 0.006), mat)
    # once, read from the shop: the plate is clear, so from the door it shows mirrored, as on the real one
    politie.letters(b, m, politie.F(0.0, y + 0.007, -1.0, 0.0), -(x - 0.16), 2.11, 0.0, str(nr), 0.30, mat, 1.0, 0.002)


def desk(b, m, pr, x, y0, nr, lit=True):
    y1 = y0 + LONG
    e = y0 + 1.95                          # scanner plate | belt
    p = y0 + 1.25                          # packing recess | scanner plate
    # body: dark panels that slope away from the customer's feet, in three parts with open seams, on a steel plinth
    seams = (y0 + 0.40, y0 + 1.02, y0 + 1.62, y0 + 2.20)
    for k, (a, c) in enumerate(zip(seams, seams[1:])):
        lo = a - (0.12 if k == 0 else 0.0)                    # the end by the door slopes too
        solid(b, "Ck_body", m.panel, (x - 0.12, a + 0.002, x + 0.30, c - 0.002, 0.10), (x - 0.29, lo + 0.002, x + 0.32, c - 0.002, PACK - 0.03))
    b.box("Ck_core", (x - 0.10, y0 + 0.44, 0.10), (x + 0.28, y0 + 2.18, PACK - 0.03), m.black)
    solid(b, "Ck_plinth", m.steel, (x - 0.145, y0 + 0.38, x + 0.315, y0 + 2.21, 0.02), (x - 0.135, y0 + 0.385, x + 0.31, y0 + 2.205, 0.105), 0.003)
    for z in (0.26, 0.62):                 # hinges and lock of the service door
        b.box("Ck_hinge", (x + 0.31, y0 + 1.005, z), (x + 0.327, y0 + 1.035, z + 0.06), m.steel, bevel=0.003)
    # packing recess: welded steel tray with a rim, a roller strip and a pane in its floor
    b.box("Ck_tray", (x - 0.31, y0 + 0.01, PACK - 0.018), (x + 0.31, p, PACK), m.steel)
    b.box("Ck_step", (x - 0.31, p - 0.004, PACK), (x + 0.31, p, SCAN), m.steel)
    for a, c in (((x - 0.33, y0), (x - 0.302, y1)), ((x + 0.302, y0), (x + 0.33, p)), ((x - 0.33, y0), (x + 0.33, y0 + 0.028)), ((x + 0.302, e), (x + 0.33, y1))):
        b.box("Ck_rim", (*a, PACK - 0.035), (*c, RIM), m.steel, bevel=0.007)
    b.box("Ck_bump", (x - 0.345, y0 + 0.01, PACK - 0.03), (x - 0.329, y1 - 0.01, PACK + 0.03), m.black, bevel=0.006)
    b.box("Ck_bump", (x - 0.33, y0 - 0.015, PACK - 0.03), (x + 0.33, y0 + 0.001, PACK + 0.03), m.black, bevel=0.006)
    b.box("Ck_rollbed", (x - 0.235, y0 + 0.46, PACK - 0.002), (x + 0.235, y0 + 0.92, PACK + 0.0015), m.black)
    for y in np.arange(y0 + 0.48, y0 + 0.91, 0.028):
        pipe(b, m.steel, [(x - 0.225, y, PACK + 0.005), (x + 0.225, y, PACK + 0.005)], 0.010)
    for s in (-1, 1):
        b.box("Ck_rollside", (x + s * 0.235 - 0.006, y0 + 0.455, PACK), (x + s * 0.235 + 0.006, y0 + 0.925, PACK + 0.018), m.steel, bevel=0.003)
    b.box("Ck_pane", (x - 0.20, y0 + 0.14, PACK), (x + 0.20, y0 + 0.38, PACK + 0.002), m.black, bevel=0.001)
    pipe(b, m.steel, [(x + 0.02, y0 + 1.20, PACK), (x + 0.02, y0 + 1.20, PACK + 0.035), (x - 0.12, y0 + 0.44, PACK + 0.035)], 0.009)    # swinging divider
    # scanner plate: scale with its window, the upright scanner on the customer's side, coin dish
    b.box("Ck_scan", (x - 0.31, p, SCAN - 0.03), (x + 0.33, e, SCAN), m.steel, bevel=0.003)
    b.box("Ck_scale", (x - 0.17, p + 0.13, SCAN), (x + 0.15, p + 0.60, SCAN + 0.004), m.black, bevel=0.002)
    b.box("Ck_scale", (x - 0.158, p + 0.142, SCAN + 0.004), (x + 0.138, p + 0.588, SCAN + 0.007), m.steel, bevel=0.002)
    b.box("Ck_window", (x - 0.075, p + 0.27, SCAN + 0.007), (x + 0.055, p + 0.46, SCAN + 0.0085), m.black, bevel=0.001)
    solid(b, "Ck_tower", m.panel, (x - 0.285, p + 0.17, x - 0.175, p + 0.56, SCAN), (x - 0.285, p + 0.19, x - 0.215, p + 0.54, SCAN + 0.135), 0.008)
    solid(b, "Ck_towerglass", m.black, (x - 0.19, p + 0.22, x - 0.1755, p + 0.51, SCAN + 0.02), (x - 0.22, p + 0.225, x - 0.2075, p + 0.505, SCAN + 0.115), 0.001)
    b.box("Ck_coin", (x + 0.18, p + 0.03, SCAN), (x + 0.30, p + 0.12, SCAN + 0.012), m.black, bevel=0.005)
    # belt: black loop round two rollers, side guides, divider rail
    a, c = e + 0.035, y1 - 0.045
    b.box("Ck_belt", (x - 0.265, a, SCAN - 0.012), (x + 0.265, c, SCAN), m.belt)
    for y in (a, c):
        pipe(b, m.belt, [(x - 0.265, y, SCAN - 0.026), (x + 0.265, y, SCAN - 0.026)], 0.026, 24)
    b.box("Ck_seam", (x - 0.265, e + 0.62, SCAN), (x + 0.265, e + 0.624, SCAN + 0.0006), m.black)
    for s in (-1, 1):
        b.box("Ck_guide", (x + s * 0.284 - 0.018, e, SCAN - 0.05), (x + s * 0.284 + 0.018, y1 - 0.02, SCAN + 0.004), m.steel, bevel=0.002)
    b.box("Ck_under", (x - 0.30, y0 + 2.18, PACK - 0.10), (x + 0.30, y1 - 0.02, SCAN - 0.052), m.panel, bevel=0.004)
    b.box("Ck_end", (x - 0.33, y1 - 0.022, PACK - 0.10), (x + 0.33, y1, SCAN - 0.02), m.steel, bevel=0.005)
    divider(b, m, x - 0.01, e + 0.40, SCAN, m.red, 0.06)
    divider(b, m, x + 0.02, e + 1.02, SCAN, m.green, -0.05)
    # the belt stands on a steel frame, carrier bags on hooks under it
    for s in (-1, 1):
        b.box("Ck_leg", (x + s * 0.27 - 0.025, y1 - 0.09, 0.02), (x + s * 0.27 + 0.025, y1 - 0.04, PACK - 0.09), m.panel, bevel=0.004)
        b.box("Ck_foot", (x + s * 0.27 - 0.035, y1 - 0.10, 0.02), (x + s * 0.27 + 0.035, y1 - 0.03, 0.032), m.steel, bevel=0.003)
    b.box("Ck_tie", (x - 0.27, y1 - 0.08, 0.10), (x + 0.27, y1 - 0.05, 0.14), m.panel, bevel=0.003)
    b.box("Ck_hookrail", (x - 0.23, y0 + 2.24, 0.64), (x - 0.21, y1 - 0.09, 0.67), m.steel, bevel=0.003)
    for y in (y0 + 2.43, y0 + 2.80, y0 + 3.17):
        bag(b, m, x - 0.235, y, 0.585)
        pipe(b, m.steel, [(x - 0.22, y, 0.655), (x - 0.27, y, 0.645), (x - 0.27, y, 0.665)], 0.004, 8)
    # screen between customer and scanner, the card terminal on its own foot in the recess, within reach of both
    for y in (y0 + 1.34, y0 + 1.92):
        b.box("Ck_clamp", (x - 0.326, y - 0.02, RIM), (x - 0.306, y + 0.02, RIM + 0.07), m.black, bevel=0.003)
    b.box("Ck_screen", (x - 0.32, y0 + 1.30, RIM + 0.012), (x - 0.312, y0 + 1.96, 1.42), m.clear)
    pr.put("pin_paal", x - 0.255, y0 + 1.12, PACK, -90.0, 0.333)
    # the cashier's box: drawers with the till on top, back and side wall, door swung open
    xb, yb = x + 1.44, y0 + 2.50
    b.box("Ck_unit", (x + 0.335, y0 + 2.02, 0.10), (x + 0.83, yb, 0.73), m.panel, bevel=0.004)
    b.box("Ck_unitkick", (x + 0.36, y0 + 2.05, 0.02), (x + 0.81, yb, 0.10), m.black)
    b.box("Ck_unittop", (x + 0.33, y0 + 1.99, 0.73), (x + 0.85, yb, 0.755), m.steel, bevel=0.004)
    for z0, z1 in ((0.14, 0.355), (0.365, 0.58), (0.59, 0.715)):
        b.box("Ck_drawer", (x + 0.35, y0 + 2.006, z0), (x + 0.815, y0 + 2.021, z1), m.steel if z0 > 0.5 else m.panel, bevel=0.003)
        b.box("Ck_lock", (x + 0.573, y0 + 2.002, z1 - 0.045), (x + 0.593, y0 + 2.007, z1 - 0.025), m.black, bevel=0.002)
        if z0 < 0.5:
            pipe(b, m.steel, [(x + 0.50, y0 + 2.008, z1 - 0.07), (x + 0.50, y0 + 1.982, z1 - 0.07), (x + 0.67, y0 + 1.982, z1 - 0.07), (x + 0.67, y0 + 2.008, z1 - 0.07)], 0.005, 8)
    for lo, hi in (((xb - 0.04, y0 + 0.36), (xb, yb)), ((x + 0.83, yb - 0.04), (xb, yb))):
        b.box("Ck_wall", (*lo, 0.10), (*hi, 0.93), m.panel, bevel=0.003)
        b.box("Ck_wallfoot", (lo[0] - 0.004, lo[1] - 0.004, 0.02), (hi[0] + 0.004, hi[1] + 0.004, 0.10), m.steel, bevel=0.002)
        b.box("Ck_wallcap", (lo[0] - 0.008, lo[1] - 0.008, 0.93), (hi[0] + 0.008, hi[1] + 0.008, 0.952), m.steel, bevel=0.004)
    b.box("Ck_wallbump", (xb, y0 + 0.36, 0.70), (xb + 0.016, yb, 0.76), m.black, bevel=0.006)
    b.box("Ck_mat", (x + 0.36, y0 + 0.50, 0.02), (xb - 0.09, y0 + 1.96, 0.030), m.black, bevel=0.004)
    b.box("Ck_door", (xb - 0.085, y0 + 0.38, 0.12), (xb - 0.060, y0 + 1.36, 0.90), m.panel, bevel=0.004)
    pr.put("kassa_scherm", x + 0.505, y0 + 2.27, 0.755, 0.0, 0.42)
    pr.put("kassa_printer", x + 0.765, y0 + 2.20, 0.755, 0.0, 0.17)
    pr.put("kassa_scanner", x + 0.23, y0 + 1.80, SCAN, 90.0, 0.17)
    # customer display on the packing end, lane number on its post
    px = x + 0.29
    pipe(b, m.black, [(px, y0 + 0.07, PACK), (px, y0 + 0.07, 1.26)], 0.017, 20)
    b.box("Ck_display", (px - 0.125, y0 + 0.055, 1.19), (px + 0.125, y0 + 0.085, 1.33), m.black, bevel=0.006)
    if lit:
        politie.letters(b, m, politie.F(0.0, y0 + 0.086, -1.0, 0.0), -px, 1.236, 0.0, "€ 0,00", 0.062, m.glow, 1.0, 0.001)
    b.box("Ck_post", (x + 0.345, yb - 0.10, 0.755), (x + 0.385, yb - 0.06, 2.42), m.black, bevel=0.005)
    number(b, m, x + 0.345, yb - 0.08, nr, lit)


def gate(b, m, x0, x1, y):
    """The closed lane: two swing arms with a no-entry disc, hinged on the desk and on its neighbour."""
    for h, s in ((x0, 1.0), (x1, -1.0)):
        w = (x1 - x0) / 2 - 0.03
        b.box("Gt_hinge", (h - 0.02, y - 0.03, 0.40), (h + 0.02, y + 0.03, 0.86), m.black, bevel=0.004)
        pipe(b, m.steel, [(h, y, 0.82), (h + s * w, y, 0.82), (h + s * w, y, 0.44), (h, y, 0.44)], 0.014, 16)
        c = h + s * w * 0.55
        for r, t, mat in ((0.135, 0.004, m.white), (0.128, 0.006, m.red)):
            b.disc("Gt_disc", politie.F(0.0, y, 1.0, 0.0), c, 0.63, r, -t, t, mat, 48)
        b.box("Gt_bar", (c - 0.09, y - 0.008, 0.61), (c + 0.09, y + 0.008, 0.65), m.white)
        for z in (0.45, 0.76):
            b.box("Gt_stay", (c - 0.006, y - 0.003, z), (c + 0.006, y + 0.003, z + 0.06), m.steel)


def main():
    import build_street as st
    import gevel
    ap = argparse.ArgumentParser()
    ap.add_argument("--samples", type=int, default=64)
    ap.add_argument("--res", default="1600x900")
    ap.add_argument("--cams", default="klant,kassier,band,dicht")
    ap.add_argument("--out", default=str(ROOT / "renders" / "stad" / "kassa"))
    a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    sc = st.setup(argparse.Namespace(samples=a.samples))
    mats = gevel.materials()
    m, b, pr = Mats(bpy.data.materials.get("Gevel_shopglass") or mats["glass"]), politie.B(sc.collection), ext_props.Props(sc.collection)
    put, pr.put = pr.put, lambda n, *v: put(n, *v) if ext_props.have(n) else print(f"[kassa] {n} is not here (assets/props_ext)")
    for i in range(3):
        desk(b, m, pr, 4.0 * i, 0.0, i + 1, i < 2)
    gate(b, m, 4.0 + 1.45, 8.0 - 0.33, 0.9)
    b.box("Floor", (-8, -8, -0.1), (16, 14, 0.02), bs.simple("K_floor", (0.30, 0.295, 0.285), 0.30))
    b.box("Wall", (-8, 9, 0), (16, 9.2, 6), bs.simple("K_wall", (0.5, 0.5, 0.48), 0.8))
    for x in (-3, 0.0, 3.0, 6.0, 9.0):
        for y in (-2.0, 2.0, 6.0):
            d = bpy.data.lights.new("L", "AREA")
            d.shape, d.size, d.size_y, d.energy, d.color = "RECTANGLE", 0.12, 1.7, 45.0, (1.0, 0.94, 0.85)
            o = bpy.data.objects.new("L", d)
            o.location = (x, y, 3.5)
            sc.collection.objects.link(o)
    sc.render.resolution_x, sc.render.resolution_y = (int(v) for v in a.res.split("x"))
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(7)
    for n, (loc, tgt, lens) in {"klant": ((-2.5, -1.5, 1.75), (0.45, 1.7, 1.0), 24), "kassier": ((1.7, 0.1, 1.72), (0.1, 1.9, 0.85), 24),
                                "band": ((-1.7, 4.6, 1.6), (0.2, 1.7, 0.75), 26), "dicht": ((6.2, -2.6, 1.7), (6.8, 1.5, 0.9), 26)}.items():
        if n in a.cams.split(","):
            st.camera(sc, n, loc, tgt, lens)
            st.render(sc, n, out, rng, "AgX - Medium High Contrast", dict(building="kassa", size=[10, 4]))


if __name__ == "__main__":
    main()
