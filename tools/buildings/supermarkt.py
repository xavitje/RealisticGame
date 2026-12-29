"""Rafi 25-12: a supermarket you can walk into ("Buurman", an invented brand), 30 x 22 m, in the place of the closed hall
"supermarkt" of assets/city/stadsplan_v2.json (Tuinstad). The shop itself (buying, stealing, the cashier) is C++ (LabShop).

Run: blender -b --factory-startup -P tools/buildings/supermarkt.py -- [--samples 96] [--res 1600x900] [--cams all]
         [--out renders/stad/supermarkt] [--export]
Before: tools/props/winkelvakken.py (the filled shelves). --export writes unreal/export/supermarkt/ (like tankstation.py):
one Nanite mesh in the city frame, the props, the lamps, the exposure room, and "winkel": the spots the game needs.

Layout (local m): x along the front (y = 0, facing -y, the street), y to the back.
- Glass front with an open sliding door at x 3-5.4; three checkouts behind it, the first one is staffed.
- Left: fruit and vegetables in crates on tables and along the wall, a cheese island, bread and cake against the wall.
- Middle: five double shelves along y, signs above the aisles. Back wall: open coolers. Right wall: freezers with doors.
Second design (Rafi 26-12: "te kaal, te wit, kijk naar echte supermarkten"), after photos of Albert Heijn XL and Jumbo: a dark open
ceiling with ducts and spots, wooden frames with lit letters, black shelves, goods and food photos along every wall.
"""
import argparse
import json
import math
import os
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
import politie  # noqa: E402

NAME = "supermarkt"
L, DP = 30.0, 22.0
T, H, HC = 0.3, 5.0, 4.68                 # walls, roof edge, underside of the roof
LZ = 3.55                                 # the light rails
DOOR = (3.0, 5.4)
CHECKOUTS = (11.0, 15.0, 19.0)            # x of the belt; the cashier stands on its right
GONDOLAS = (11.0, 14.2, 17.4, 20.6, 23.8)
G0, G1 = 8.5, 17.5                        # the double shelves run from y to y


def parse():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--samples", type=int, default=96)
    ap.add_argument("--res", default="1600x900")
    ap.add_argument("--cams", default="all")
    ap.add_argument("--out", default=str(ROOT / "renders" / "stad" / NAME))
    ap.add_argument("--look", default="AgX - Medium High Contrast")
    ap.add_argument("--export", action="store_true")
    return ap.parse_args(argv)


class M:
    def __init__(self, mats):
        s = bs.simple
        self.brick = bs.lib("baksteen_donker", "Sm_brick", color=(0.42, 0.34, 0.29), dirt=0.35, wear=0.2)
        self.roof = bs.lib("beton", "Sm_roof", color=(0.35, 0.35, 0.34), dirt=0.6, wear=0.4)
        self.pave = bs.lib("beton", "Sm_pave", color=(0.55, 0.55, 0.53), dirt=0.5, wear=0.4)
        self.floor = s("Sm_floor", (0.30, 0.295, 0.285), 0.30)
        self.floor2 = s("Sm_floor2", (0.255, 0.25, 0.245), 0.36)
        self.joint = s("Sm_joint", (0.16, 0.155, 0.15), 0.7)
        self.wall = s("Sm_wall", (0.045, 0.055, 0.055), 0.75)
        self.ceil = s("Sm_ceiling", (0.022, 0.024, 0.026), 0.85)
        self.duct = s("Sm_duct", (0.36, 0.37, 0.38), 0.38, metallic=0.85)
        self.tile = s("Sm_tile", (0.70, 0.68, 0.62), 0.12)
        self.slat = bs.lib("hout_geverfd", "Sm_slat", color=(0.46, 0.265, 0.115), wear=0.0, dirt=0.05, paint=0.8)
        self.planks = bs.lib("hout_geverfd", "Sm_planks", color=(0.33, 0.185, 0.085), wear=0.0, dirt=0.05, paint=0.8)
        self.neon = s("Sm_neon", (0.95, 0.95, 0.95), 0.3)
        bsdf = next(n for n in self.neon.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        bsdf.inputs["Emission Color"].default_value, bsdf.inputs["Emission Strength"].default_value = (0.86, 0.94, 1.0, 1.0), 14.0
        self.chalk = s("Sm_chalk", (0.03, 0.045, 0.04), 0.9)
        self.red = s("Sm_red", (0.52, 0.035, 0.03), 0.4)
        self.cream = s("Sm_cream", (0.86, 0.80, 0.66), 0.5)
        self.frame = s("Sm_frame", (0.05, 0.055, 0.06), 0.4, metallic=0.6)
        self.shelf = s("Sm_shelf", (0.035, 0.037, 0.04), 0.42, metallic=0.4)
        self.back = s("Sm_shelfback", (0.05, 0.052, 0.055), 0.55)
        self.strip = s("Sm_pricestrip", (0.88, 0.86, 0.80), 0.4)
        self.price = s("Sm_price", (0.90, 0.62, 0.04), 0.5)
        self.steel = s("Sm_steel", (0.50, 0.50, 0.50), 0.3, metallic=0.9)
        self.belt = s("Sm_belt", (0.025, 0.025, 0.027), 0.55)
        self.black = s("Sm_black", (0.03, 0.03, 0.03), 0.4)
        self.lamp = s("Sm_lamp", (0.95, 0.95, 0.92), 0.3)
        bsdf = next(n for n in self.lamp.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        bsdf.inputs["Emission Color"].default_value, bsdf.inputs["Emission Strength"].default_value = (1.0, 0.93, 0.82, 1.0), 40.0
        self.lamp["ue_glow"], self.neon["ue_glow"] = 2500.0, 900.0
        self.wood = bs.lib("hout_geverfd", "Sm_wood", color=(0.27, 0.135, 0.055), wear=0.0, dirt=0.05, paint=0.8)
        self.crate = s("Sm_crate", (0.05, 0.20, 0.08), 0.5)
        self.mat = s("Sm_mat", (0.04, 0.04, 0.045), 0.95)
        self.white = s("Sm_white", (0.85, 0.85, 0.83), 0.35)
        self.glass = mats["glass"]
        self.clear = bpy.data.materials.get("Gevel_shopglass") or mats["glass"]


def shell(b, m):
    b.box("Floor", (T, T, -0.05), (L - T, DP - T, 0.02), m.floor)
    trng = random.Random(3)
    for _ in range(420):                                            # tiles of another shade, as in a real floor
        x, y = 0.3 + 0.6 * trng.randrange(48), 0.3 + 0.6 * trng.randrange(35)
        b.box("Tile", (x, y, 0.02), (x + 0.6, y + 0.6, 0.0203), m.floor2)
    for x in np.arange(0.9, L - T, 0.6):
        b.box("Joint", (x - 0.002, T, 0.02), (x + 0.002, DP - T, 0.0205), m.joint)
    for y in np.arange(0.9, DP - T, 0.6):
        b.box("Joint", (T, y - 0.002, 0.02), (L - T, y + 0.002, 0.0205), m.joint)
    for x0, x1 in ((0.0, T), (L - T, L)):
        b.box("Side", (x0, 0.0, 0.0), (x1, DP, H), m.brick)
    b.box("Back", (T, DP - T, 0.0), (L - T, DP, H), m.brick)
    b.box("In_l", (T, T, 0.02), (T + 0.02, DP - T, HC), m.wall)
    b.box("In_r", (L - T - 0.02, T, 0.02), (L - T, DP - T, HC), m.wall)
    b.box("In_b", (T, DP - T - 0.02, 0.02), (L - T, DP - T, HC), m.wall)
    b.box("In_f", (T, T, 3.2), (L - T, T + 0.02, HC), m.wall)
    b.box("Wood_floor", (T, 12.6, 0.02), (8.8, 20.4, 0.026), m.planks)
    b.box("Roof", (0.0, 0.0, H - 0.3), (L, DP, H), m.roof)
    for x0, x1, y0, y1 in ((0, L, 0, T), (0, L, DP - T, DP), (0, T, T, DP - T), (L - T, L, T, DP - T)):
        b.box("Parapet", (x0, y0, H), (x1, y1, H + 0.35), m.brick)
        b.box("Coping", (x0 - 0.02, y0 - 0.02, H + 0.35), (x1 + 0.02, y1 + 0.02, H + 0.40), m.frame)
    b.box("Ac", (20.0, 12.0, H), (22.4, 13.6, H + 1.3), m.steel)
    b.box("Ac2", (23.4, 12.0, H), (25.0, 13.6, H + 1.0), m.steel)
    # the open roof: dark steel deck with its ribs, beams, ducts, cable trays
    b.box("Deck", (T, T, HC), (L - T, DP - T, HC + 0.02), m.ceil)
    for x in np.arange(0.5, L - T, 0.5):
        b.box("Rib", (x - 0.06, T, HC - 0.06), (x + 0.06, DP - T, HC), m.ceil)
    for y in (4.6, 9.0, 13.4, 17.8):
        b.box("Beam", (T, y - 0.09, HC - 0.13), (L - T, y + 0.09, HC - 0.10), m.frame)
        b.box("Beam", (T, y - 0.09, HC - 0.42), (L - T, y + 0.09, HC - 0.39), m.frame)
        b.box("Beam_web", (T, y - 0.008, HC - 0.42), (L - T, y + 0.008, HC - 0.10), m.frame)
    for x in (9.6, 27.4):
        for y in (9.0, 17.8):
            b.box("Column", (x - 0.11, y - 0.11, 0.02), (x + 0.11, y + 0.11, HC - 0.4), m.frame)
            b.box("Column_foot", (x - 0.16, y - 0.16, 0.02), (x + 0.16, y + 0.16, 1.1), m.slat)
    for x, rad, z in ((6.9, 0.27, HC - 0.72), (19.0, 0.32, HC - 0.76)):
        tube(b, m.duct, (x, 0.8, z), (x, DP - 0.8, z), rad, 40)
        for y in np.arange(1.6, DP - 1, 1.5):
            tube(b, m.duct, (x, y - 0.02, z), (x, y + 0.02, z), rad + 0.018, 40)
        for y in np.arange(3.1, DP - 1.5, 3.0):                     # grilles and hangers
            b.box("Grille", (x - 0.22, y - 0.10, z - rad - 0.05), (x + 0.22, y + 0.10, z - rad + 0.03), m.frame)
            for u in (-rad - 0.02, rad + 0.02):
                tube(b, m.steel, (x + u, y + 0.75, z), (x + u, y + 0.75, HC), 0.004, 6)
    for y in (6.8, 15.6):
        tube(b, m.duct, (6.9, y, HC - 0.72), (L - 1.0, y, HC - 0.72), 0.14, 28)
    for x in (12.6, 24.9):
        for u in (-0.10, 0.09):
            b.box("Tray", (x + u, 0.6, HC - 0.50), (x + u + 0.01, DP - 0.6, HC - 0.44), m.duct)
        b.box("Tray", (x - 0.10, 0.6, HC - 0.50), (x + 0.10, DP - 0.6, HC - 0.495), m.duct)
        for k in range(4):
            tube(b, m.belt if k % 2 else m.red, (x - 0.06 + 0.035 * k, 0.6, HC - 0.483), (x - 0.06 + 0.035 * k, DP - 0.6, HC - 0.483), 0.011, 8)
    for y in np.arange(2.8, DP - 1, 4.4):                            # sprinkler pipe
        tube(b, m.red, (T, y, HC - 0.22), (L - T, y, HC - 0.22), 0.020, 10)


def tube(b, mat, p0, p1, r, seg=20):
    p0, p1 = Vector(p0), Vector(p1)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r, depth=(p1 - p0).length)
    for f in bm.faces:
        f.smooth = len(f.verts) == 4
    me = bpy.data.meshes.new("Tube")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    o = bpy.data.objects.new(b.name("Tube"), me)
    o.matrix_world = Matrix.Translation((p0 + p1) / 2) @ (p1 - p0).to_track_quat("Z", "Y").to_matrix().to_4x4()
    b.coll.objects.link(o)
    b.objs.append(o)


def frame(b, m, x0, x1, y0, y1, text, h=3.15, zl=2.52, size=0.52):
    """The wooden frame round a department with its name in lit letters on the front and the back."""
    s = 0.035
    for x in (x0, x1):
        for y in (y0, y1):
            b.box("Fw", (x - s, y - s, 0.02), (x + s, y + s, h), m.slat)
        b.box("Fw", (x - s, y0, h - 0.07), (x + s, y1, h), m.slat)
        b.box("Fw", (x - s, y0, zl - 0.17), (x + s, y1, zl - 0.10), m.slat)
    for y, d in ((y0, 1.0), (y1, -1.0)):
        for z in (h - 0.07, zl - 0.17):
            b.box("Fw", (x0, y - s, z), (x1, y + s, z + 0.07), m.slat)
        b.box("Fw_panel", (x0, y + d * 0.012, zl - 0.10), (x1, y + d * 0.030, h - 0.07), m.chalk)
        politie.letters(b, m, politie.F(0.0, y, d, 0.0), d * (x0 + x1) / 2, zl, 0.0, text, size, m.neon, 1.05, 0.02)


def front(b, m, f):
    """Brick piers at the ends, a low plinth, glass in anthracite frames, the red fascia with the name."""
    d0, d1 = DOOR
    b.box("Pier", (T, 0.0, 0.0), (1.2, T, H), m.brick)
    b.box("Pier", (L - 1.2, 0.0, 0.0), (L - T, T, H), m.brick)
    b.box("Lintel", (1.2, 0.0, 3.2), (L - 1.2, T, H), m.brick)
    b.box("Fascia", (0.6, -0.22, 3.25), (L - 0.6, 0.0, 4.55), m.red)
    b.box("Fascia_edge", (0.55, -0.25, 3.18), (L - 0.55, 0.0, 3.27), m.cream)
    b.box("Fascia_edge", (0.55, -0.25, 4.53), (L - 0.55, 0.0, 4.62), m.cream)
    politie.letters(b, m, f, 9.0, 3.52, -0.22, "BUURMAN", 1.05, m.cream, 1.1, 0.04)
    politie.letters(b, m, f, 21.0, 3.66, -0.22, "supermarkt", 0.72, m.cream, 1.05, 0.03)
    # the panes, door opening left free
    for u0, u1 in ((1.2, d0), (d1, L - 1.2)):
        n = max(1, round((u1 - u0) / 2.0))
        b.box("Plinth", (u0, 0.04, 0.0), (u1, 0.26, 0.35), m.brick)
        b.box("Rail", (u0, 0.08, 0.35), (u1, 0.20, 0.42), m.frame)
        b.box("Rail", (u0, 0.08, 3.12), (u1, 0.20, 3.20), m.frame)
        for i in range(n + 1):
            x = u0 + (u1 - u0) * i / n
            b.box("Mullion", (x - 0.035, 0.08, 0.0), (x + 0.035, 0.20, 3.2), m.frame)
        b.box("Pane", (u0, 0.135, 0.42), (u1, 0.145, 3.12), m.clear)
    # sliding door, open: both leaves behind the fixed panes, the drive box above
    b.box("Drive", (d0 - 1.3, 0.20, 2.45), (d1 + 1.3, 0.38, 2.62), m.frame)
    b.box("Toplight_rail", (d0, 0.08, 2.45), (d1, 0.20, 2.55), m.frame)
    b.box("Toplight", (d0, 0.135, 2.55), (d1, 0.145, 3.12), m.clear)
    b.box("Toplight_top", (d0, 0.08, 3.12), (d1, 0.20, 3.20), m.frame)
    for x0 in (d0 - 1.15, d1 - 0.05):
        b.box("Leaf", (x0 + 0.05, 0.27, 0.06), (x0 + 1.15, 0.28, 2.42), m.clear)
        for lo, hi in (((x0, 0.25, 0.03), (x0 + 0.05, 0.30, 2.45)), ((x0 + 1.15, 0.25, 0.03), (x0 + 1.2, 0.30, 2.45)),
                       ((x0, 0.25, 0.03), (x0 + 1.2, 0.30, 0.10)), ((x0, 0.25, 2.38), (x0 + 1.2, 0.30, 2.45))):
            b.box("Leaf_frame", lo, hi, m.frame)
    b.box("Mat", (d0 + 0.1, 0.45, 0.02), (d1 - 0.1, 2.4, 0.03), m.mat)
    # pavement, a bench, bollards and trolley shelter outside
    b.box("Pave", (0.0, -2.6, -0.05), (L, 0.0, 0.015), m.pave)
    b.box("Shelter_roof", (22.0, -2.3, 2.15), (27.0, -0.35, 2.22), m.clear)
    for x in (22.05, 24.5, 26.95):
        for y in (-2.25, -0.4):
            b.box("Shelter_post", (x - 0.03, y - 0.03, 0.0), (x + 0.03, y + 0.03, 2.15), m.frame)
    for z in (0.9, 0.45):
        b.box("Shelter_rail", (22.05, -0.42, z), (26.95, -0.38, z + 0.04), m.steel)


def shelf_unit(b, m, pr, x, y0, y1, side, goods, levels, rng, depth=0.45, h=1.85):
    """One side of a shelf along y at x (its spine), open to side (+1 = +x): shelves, price strips and full metres."""
    n = int(round(y1 - y0))
    xo = x + side * 0.02
    b.box("Sh_base", (xo, y0, 0.02), (xo + side * depth, y1, 0.14), m.back)
    for z in levels:
        b.box("Sh", (xo, y0, z - 0.03), (xo + side * depth, y1, z), m.shelf)
        xe = xo + side * depth
        b.box("Sh_strip", (xe, y0, z - 0.045), (xe + side * 0.006, y1, z + 0.005), m.strip)
        for i in range(n):
            for k in range(2):
                u = y0 + i + 0.18 + 0.5 * k + rng.uniform(-0.05, 0.05)
                b.box("Sh_price", (xe + side * 0.006, u, z - 0.04), (xe + side * 0.008, u + 0.07, z), m.price if rng.random() < 0.3 else m.white)
    for i in range(n):
        for j, z in enumerate(levels):
            v = goods[(i // 2 * 3 + j) % len(goods)] if rng.random() < 0.8 else rng.choice(goods)
            if rng.random() < 0.03:
                continue                                     # sold out
            pr.put("vak_" + v, xo + side * (depth - 0.215), y0 + i + 0.5, z, 90.0 * side)


def gondola(b, m, pr, x, goods_l, goods_r, rng):
    levels = (0.14, 0.50, 0.86, 1.22, 1.56)
    b.box("Spine", (x - 0.02, G0, 0.02), (x + 0.02, G1, 1.95), m.back)
    b.box("Top", (x - 0.06, G0, 1.95), (x + 0.06, G1, 2.0), m.slat)
    for y in (G0 - 0.03, G1):
        b.box("End", (x - 0.49, y, 0.02), (x + 0.49, y + 0.03, 1.95), m.shelf)
    shelf_unit(b, m, pr, x, G0, G1, 1, goods_r, levels, rng)
    shelf_unit(b, m, pr, x, G0, G1, -1, goods_l, levels, rng)


def end_cap(b, m, pr, x, goods, back=False):
    """Offers on the head of a double shelf, facing the checkouts (back: the coolers)."""
    s = 1 if back else -1
    y1 = G1 + 0.03 if back else G0 - 0.03
    y0 = y1 + s * 0.42
    b.box("Ec_base", (x - 0.49, y0, 0.02), (x + 0.49, y1, 0.14), m.red)
    for z, v in zip((0.14, 0.60, 1.06, 1.46), goods * 4):
        b.box("Ec", (x - 0.49, y0, z - 0.03), (x + 0.49, y1, z), m.shelf)
        b.box("Ec_strip", (x - 0.49, y0 + s * 0.006, z - 0.045), (x + 0.49, y0, z + 0.005), m.price)
        pr.put("vak_" + v, x, (y0 + y1) / 2, z, 180.0 if back else 0.0)
    b.box("Ec_head", (x - 0.49, y1 + s * 0.03, 1.95), (x + 0.49, y1, 2.28), m.price)
    f = politie.F(0.0, y1 + s * 0.03, -s, 0.0)
    politie.letters(b, m, f, -s * x, 2.03, 0.0, "ACTIE", 0.20, m.red, 1.05, 0.004)


def wall_shelf(b, m, pr, x0, x1, yb, goods, rng, levels=(0.14, 0.50, 0.86, 1.22, 1.58), h=2.05):
    """Black shelves against a wall at yb, facing the street."""
    n = int(round(x1 - x0))
    b.box("Ws_back", (x0, yb - 0.02, 0.02), (x1, yb, h), m.back)
    b.box("Ws_base", (x0, yb - 0.44, 0.02), (x1, yb, 0.12), m.shelf)
    b.box("Ws_top", (x0, yb - 0.46, h), (x1, yb, h + 0.05), m.slat)
    for x in np.linspace(x0, x1, n // 2 + 1):
        b.box("Ws_side", (x - 0.012, yb - 0.45, 0.02), (x + 0.012, yb, h), m.shelf)
    for j, z in enumerate(levels):
        b.box("Ws", (x0, yb - 0.44, z - 0.03), (x1, yb, z), m.shelf)
        b.box("Ws_strip", (x0, yb - 0.446, z - 0.045), (x1, yb - 0.44, z + 0.005), m.strip)
        for i in range(n):
            u = x0 + (x1 - x0) * (i + 0.5) / n
            pr.put("vak_" + goods[(i + j) % len(goods)], u, yb - 0.225, z, 0.0)
            for k in (-0.26, 0.22):
                b.box("Ws_price", (u + k, yb - 0.449, z - 0.04), (u + k + 0.07, yb - 0.446, z), m.price if rng.random() < 0.3 else m.white)


def crate(b, mat, x, y, z, w=0.62, d=0.42, h=0.15):
    """A slatted wooden crate, seen on every photo of a fresh department."""
    a, e, t = w / 2, d / 2, 0.012
    b.box("Cr", (x - a, y - e, z), (x + a, y + e, z + 0.012), mat)
    for k in range(2):
        z0 = z + 0.008 + k * h * 0.54
        for lo, hi in (((x - a, y - e), (x + a, y - e + t)), ((x - a, y + e - t), (x + a, y + e)), ((x - a, y - e), (x - a + t, y + e)), ((x + a - t, y - e), (x + a, y + e))):
            b.box("Cr", (*lo, z0), (*hi, z0 + h * 0.42), mat)
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.box("Cr", (x + sx * (a - 0.03), y + sy * (e - 0.03), z), (x + sx * (a - t), y + sy * (e - t), z + h), mat)


def crate_wall(b, m, pr, y0, y1, goods):
    """Three stepped rows of crates along the left wall, white tiles behind, a wooden shelf with plants on top."""
    n = int((y1 - y0) / 0.66)
    xw = T + 0.02
    b.box("Cw_tile", (xw, y0, 0.02), (xw + 0.012, y1, 2.0), m.tile)
    for z in np.arange(0.62, 2.0, 0.10):
        b.box("Cw_joint", (xw + 0.012, y0, z), (xw + 0.0125, y1, z + 0.003), m.joint)
    for i, y in enumerate(np.arange(y0 + 0.1, y1, 0.10)):
        b.box("Cw_joint", (xw + 0.012, y, 0.6), (xw + 0.0125, y + 0.003, 2.0), m.joint)
    for j, (x1, z) in enumerate(((1.62, 0.45), (1.19, 0.72), (0.76, 0.99))):
        b.box("Cw_step", (xw, y0, 0.02), (x1, y1, z - 0.02), m.shelf)
        b.box("Cw_face", (x1, y0, 0.02), (x1 + 0.015, y1, z - 0.02), m.slat)
        b.box("Cw_board", (xw, y0, z - 0.02), (x1 + 0.02, y1, z), m.slat)
        for i in range(n):
            y = y0 + (y1 - y0) * (i + 0.5) / n
            crate(b, m.wood, x1 - 0.215, y, z, 0.42, 0.62)
            pr.put("vak_" + goods[(i // 2 + 3 * j) % len(goods)], x1 - 0.215, y, z + 0.02, 90.0)
            if i % 2 == 0:
                b.box("Cw_card", (x1 - 0.006, y + 0.20, z + 0.05), (x1 - 0.002, y + 0.42, z + 0.19), m.chalk)
                politie.letters(b, m, politie.F(x1 - 0.002, 0.0, 0.0, 1.0), y + 0.31, z + 0.095, 0.0, ("1,49", "0,99", "2,29", "1,79", "0,69")[(i // 2 + j) % 5], 0.075, m.cream, 1.0, 0.001)
    b.box("Cw_shelf", (xw, y0, 1.72), (xw + 0.32, y1, 1.75), m.slat)
    for i, y in enumerate(np.arange(y0 + 0.4, y1 - 0.2, 0.85)):
        pr.put(("potted_plant_01", "potted_plant_02")[i % 2], xw + 0.17, float(y), 1.75, 57.0 * i, 0.34 + 0.05 * (i % 3))


def cheese(b, m, pr, x, y):
    """The cheese island: a glass counter on wood, wheels of cheese on both tables, cut pieces and wine beside it."""
    b.box("Ch_body", (x - 1.5, y - 0.45, 0.02), (x + 1.5, y + 0.45, 0.80), m.slat)
    b.box("Ch_kick", (x - 1.47, y - 0.46, 0.02), (x + 1.47, y + 0.46, 0.12), m.black)
    b.box("Ch_top", (x - 1.55, y - 0.50, 0.80), (x + 1.55, y + 0.50, 0.84), m.steel)
    for i, v in enumerate(("kaas", "kaas_rood", "kaas")):
        pr.put("vak_" + v, x - 1.0 + i, y, 0.84, 0.0)
    b.box("Ch_glass", (x - 1.55, y - 0.50, 0.84), (x + 1.55, y - 0.494, 1.12), m.clear)
    for s in (-1, 1):
        xc = x + s * 2.15
        b.box("Ch_table", (xc - 0.52, y - 0.40, 0.58), (xc + 0.52, y + 0.40, 0.62), m.wood)
        for u in (-0.47, 0.41):
            for v in (-0.36, 0.30):
                b.box("Ch_leg", (xc + u, y + v, 0.02), (xc + u + 0.06, y + v + 0.06, 0.58), m.wood)
        b.box("Ch_low", (xc - 0.48, y - 0.36, 0.20), (xc + 0.48, y + 0.36, 0.23), m.wood)
        pr.put("vak_" + ("kaas_rood" if s < 0 else "kaas"), xc, y - 0.17, 0.62, 0.0)
        pr.put("vak_wijn_a", xc, y + 0.20, 0.62, 180.0)
        pr.put("vak_kaas", xc, y - 0.16, 0.23, 0.0)
        pr.put("prijs_kaas", xc, y + 0.02, 1.0, 0.0)


def chest(b, m, pr, x, y, goods):
    """A chest freezer, 2 m long, glass edges, full of frozen goods lying upright."""
    b.box("Cf_body", (x - 1.02, y - 0.48, 0.10), (x + 1.02, y + 0.48, 0.62), m.frame)
    b.box("Cf_kick", (x - 0.98, y - 0.44, 0.02), (x + 0.98, y + 0.44, 0.10), m.black)
    b.box("Cf_band", (x - 1.025, y - 0.485, 0.48), (x + 1.025, y + 0.485, 0.56), m.red)
    for lo, hi in (((-1.02, -0.48), (1.02, -0.465)), ((-1.02, 0.465), (1.02, 0.48)), ((-1.02, -0.48), (-1.005, 0.48)), ((1.005, -0.48), (1.02, 0.48))):
        b.box("Cf_glass", (x + lo[0], y + lo[1], 0.62), (x + hi[0], y + hi[1], 0.84), m.clear)
        b.box("Cf_rim", (x + lo[0], y + lo[1], 0.84), (x + hi[0], y + hi[1], 0.87), m.steel)
    for i, sx in enumerate((-0.5, 0.5)):
        pr.put("vak_" + goods[i % len(goods)], x + sx, y - 0.22, 0.60, 0.0)
        pr.put("vak_" + goods[(i + 1) % len(goods)], x + sx, y + 0.22, 0.60, 180.0)


def stack(b, m, pr, x, y, goods, layers, card=None, yaw=0.0):
    """Offers on a pallet: layers of full trays, two metres of goods back to back, a price card above it."""
    for i in range(5):
        b.box("Pal", (x - 0.60, y - 0.50 + i * 0.225, 0.10), (x + 0.60, y - 0.40 + i * 0.225, 0.13), m.wood)
    for u in (-0.55, -0.05, 0.45):
        b.box("Pal", (x + u, y - 0.50, 0.02), (x + u + 0.10, y + 0.50, 0.10), m.wood)
    z = 0.13
    for k in range(layers):
        v, h = goods[k % len(goods)]
        for s, a in ((-1, 0.0), (1, 180.0)):
            pr.put("vak_" + v, x, y + s * 0.22, z, a)
        z += h
        b.box("Pal_sheet", (x - 0.51, y - 0.43, z), (x + 0.51, y + 0.43, z + 0.008), m.planks)
        z += 0.008
    if card:
        b.box("Pal_pole", (x - 0.008, y - 0.008, z), (x + 0.008, y + 0.008, z + 0.30), m.steel)
        pr.put("prijs_" + card, x, y, z + 0.28, yaw)


def sign(b, m, x, y, text, sub, w=1.9):
    """Hanging aisle sign: black board in a wooden edge, readable from both sides."""
    b.box("Sign", (x - w / 2, y - 0.012, 2.50), (x + w / 2, y + 0.012, 3.02), m.chalk)
    for z in (2.47, 3.02):
        b.box("Sign_edge", (x - w / 2 - 0.03, y - 0.02, z), (x + w / 2 + 0.03, y + 0.02, z + 0.03), m.slat)
    for d in (1.0, -1.0):
        f = politie.F(0.0, y - d * 0.012, d, 0.0)
        politie.letters(b, m, f, d * x, 2.76, 0.0, text, 0.21, m.price, 1.05, 0.003)
        politie.letters(b, m, f, d * x, 2.57, 0.0, sub, 0.115, m.cream, 1.02, 0.002)
    for u in (x - w / 2 + 0.15, x + w / 2 - 0.15):
        b.box("Sign_wire", (u - 0.003, y - 0.003, 3.05), (u + 0.003, y + 0.003, HC), m.steel)


def cooler(b, m, pr, x0, x1, goods, rng, yb=None):
    """Open wall cooler along the back wall: black inside, five lit shelves."""
    yb = yb or DP - T - 0.03
    y0 = yb - 0.85
    b.box("Co_base", (x0, y0, 0.02), (x1, yb, 0.42), m.frame)
    b.box("Co_grille", (x0, y0 - 0.01, 0.06), (x1, y0, 0.16), m.black)
    b.box("Co_back", (x0, yb - 0.05, 0.42), (x1, yb, 2.25), m.frame)
    b.box("Co_top", (x0, y0 + 0.05, 2.10), (x1, yb, 2.35), m.slat)
    b.box("Co_light", (x0 + 0.1, y0 + 0.08, 2.08), (x1 - 0.1, y0 + 0.13, 2.10), m.lamp)
    for x in np.arange(x0, x1 + 0.01, (x1 - x0) / round((x1 - x0) / 3.0)):
        b.box("Co_side", (x - 0.02, y0, 0.02), (x + 0.02, yb, 2.35), m.shelf)
    n = int(x1 - x0)
    for j, (z, d) in enumerate(((0.42, 0.80), (0.80, 0.52), (1.14, 0.50), (1.48, 0.48), (1.80, 0.46))):
        b.box("Co_shelf", (x0, yb - d, z - 0.025), (x1, yb, z), m.steel)
        b.box("Co_strip", (x0, yb - d - 0.006, z - 0.045), (x1, yb - d, z + 0.004), m.strip)
        for i in range(n):
            v = goods[(i // 2 + j) % len(goods)]
            pr.put("vak_" + v, x0 + (x1 - x0) * (i + 0.5) / n, yb - d + 0.21, z, 0.0)


def freezers(b, m, pr, y0, y1, goods, rng):
    """Upright freezers with glass doors along the right wall."""
    xw = L - T - 0.03
    x0 = xw - 0.80
    n = int(round((y1 - y0) / 0.8))
    b.box("Fr_base", (x0, y0, 0.02), (xw, y1, 0.22), m.black)
    b.box("Fr_top", (x0, y0, 2.05), (xw, y1, 2.35), m.frame)
    b.box("Fr_back", (xw - 0.05, y0, 0.22), (xw, y1, 2.05), m.tile)
    for i in range(n + 1):
        y = y0 + (y1 - y0) * i / n
        b.box("Fr_post", (x0 - 0.02, y - 0.03, 0.22), (x0 + 0.03, y + 0.03, 2.05), m.frame)
        if i < n:
            b.box("Fr_door", (x0, y + 0.03, 0.24), (x0 + 0.012, y + (y1 - y0) / n - 0.03, 2.03), m.clear)
            b.box("Fr_handle", (x0 - 0.05, y + 0.09, 0.95), (x0 - 0.03, y + 0.11, 1.45), m.steel)
    b.box("Fr_light", (x0 + 0.05, y0 + 0.05, 2.02), (x0 + 0.09, y1 - 0.05, 2.05), m.lamp)
    for z in (0.24, 0.66, 1.08, 1.50):
        b.box("Fr_shelf", (x0 + 0.08, y0, z - 0.02), (xw, y1, z), m.steel)
        for i in range(int(y1 - y0)):
            pr.put("vak_" + rng.choice(goods), x0 + 0.32, y0 + (y1 - y0) * (i + 0.5) / int(y1 - y0), z, -90.0)


def produce(b, m, pr, x, y, goods):
    """A slanted table: two rows of three crates to each long side, 1.9 x 1.7 m."""
    b.box("Pr_leg", (x - 0.90, y - 0.70, 0.02), (x + 0.90, y + 0.70, 0.55), m.wood)
    b.box("Pr_top", (x - 0.98, y - 0.88, 0.55), (x + 0.98, y + 0.88, 0.60), m.wood)
    b.box("Pr_step", (x - 0.98, y - 0.44, 0.60), (x + 0.98, y + 0.44, 0.76), m.wood)
    k = 0
    for row, z in ((-0.66, 0.60), (-0.22, 0.76), (0.22, 0.76), (0.66, 0.60)):
        for i in range(3):
            xc = x + (i - 1) * 0.65
            crate(b, m.slat, xc, y + row, z)
            pr.put("vak_" + goods[k % len(goods)], xc, y + row, z + 0.02, 0.0)
            s = -1 if row < 0 else 1
            b.box("Pr_card", (xc - 0.08, y + row + s * 0.212, z + 0.06), (xc + 0.08, y + row + s * 0.216, z + 0.14), m.chalk)
            politie.letters(b, m, politie.F(0.0, y + row + s * 0.216, -s, 0.0), -s * xc, z + 0.085, 0.0, ("1,49", "0,99", "1,89", "2,29")[k % 4], 0.045, m.cream, 1.0, 0.0006)
            k += 1


def checkout(b, m, pr, x, y0=2.6):
    """Belt along y (the customer walks from the shop to the door), scanner, till, bagging end; the cashier at x + 0.95."""
    y1 = y0 + 2.9
    b.box("Ck_body", (x - 0.32, y0, 0.02), (x + 0.32, y1, 0.80), m.frame)
    for k, y in enumerate(np.arange(y0 + 0.02, y1 - 0.05, 0.11)):
        b.box("Ck_slat", (x - 0.335, y, 0.14), (x - 0.32, min(y + 0.085, y1), 0.78), m.slat)
    b.box("Ck_kick", (x - 0.30, y0 + 0.03, 0.02), (x + 0.30, y1 - 0.03, 0.12), m.black)
    b.box("Ck_top", (x - 0.35, y0 - 0.02, 0.80), (x + 0.35, y1 + 0.02, 0.84), m.steel)
    b.box("Ck_belt", (x - 0.24, y0 + 1.45, 0.84), (x + 0.24, y1 - 0.05, 0.848), m.belt)
    b.box("Ck_scan", (x - 0.17, y0 + 1.05, 0.84), (x + 0.17, y0 + 1.38, 0.846), m.black)
    b.box("Ck_scan_glass", (x - 0.10, y0 + 1.12, 0.846), (x + 0.10, y0 + 1.31, 0.848), m.glass)
    for s in (-0.34, 0.31):
        b.box("Ck_edge", (x + s, y0, 0.84), (x + s + 0.03, y1, 0.90), m.steel)
    # the till: its drawer block, screen on a stand, and the card terminal towards the customer
    b.box("Ck_till", (x + 0.36, y0 + 0.75, 0.55), (x + 0.80, y0 + 1.20, 0.80), m.frame)
    b.box("Ck_drawer", (x + 0.40, y0 + 0.752, 0.60), (x + 0.76, y0 + 0.745, 0.70), m.black)
    b.box("Ck_side", (x + 0.32, y0 + 0.70, 0.02), (x + 0.82, y0 + 1.25, 0.55), m.frame)
    b.box("Ck_pole", (x + 0.30, y0 + 0.88, 0.84), (x + 0.34, y0 + 0.92, 1.16), m.black)
    b.box("Ck_screen", (x + 0.33, y0 + 0.70, 1.10), (x + 0.36, y0 + 1.08, 1.36), m.black)
    pr.put("pinautomaat", x - 0.24, y0 + 0.85, 0.90, 90.0, 0.16)
    # sweets at the head of the belt and on the side of the queue
    b.box("Ck_rack", (x - 0.50, y1 + 0.06, 0.02), (x + 0.50, y1 + 0.50, 0.14), m.shelf)
    b.box("Ck_rackback", (x - 0.50, y1 + 0.04, 0.02), (x + 0.50, y1 + 0.07, 1.42), m.shelf)
    for z, v in ((0.14, "chips_a"), (0.52, "limo"), (0.90, "chocolade"), (1.12, "chocolade_b")):
        b.box("Ck_shelf", (x - 0.50, y1 + 0.07, z - 0.02), (x + 0.50, y1 + 0.50, z), m.shelf)
        b.box("Ck_strip", (x - 0.50, y1 + 0.50, z - 0.04), (x + 0.50, y1 + 0.506, z + 0.004), m.price)
        pr.put("vak_" + v, x, y1 + 0.285, z, 180.0)
    b.box("Ck_lightpole", (x + 0.28, y1 - 0.08, 0.84), (x + 0.32, y1 - 0.04, 2.2), m.steel)
    b.box("Ck_light", (x + 0.10, y1 - 0.12, 1.98), (x + 0.50, y1, 2.36), m.chalk)
    politie.letters(b, m, politie.F(0.0, y1, -1.0, 0.0), -(x + 0.30), 2.06, 0.0, str(CHECKOUTS.index(x) + 1), 0.30, m.neon, 1.0, 0.012)


def build(coll, mats):
    m = M(mats)
    b = politie.B(coll)
    pr = ext_props.Props(coll)
    rng = random.Random(25)
    f = politie.F(0.0, 0.0, 1.0, 0.0)
    shell(b, m)
    front(b, m, f)
    for x in CHECKOUTS:
        checkout(b, m, pr, x)
    tins = ["bonen", "tomaten", "blik", "bonen_b", "appelmoes", "vis", "sardines", "zilveruitjes", "tomaten", "sardines_b"]
    pasta = ["pasta", "tomaten", "pasta_b", "appelmoes", "zout", "taartmix", "zilveruitjes"]
    morning = ["granen_a", "jam", "granen_b", "thee", "granen_c", "koffie", "thee_b", "koffie_b"]
    sweet = ["chocolade", "taartmix", "chips_a", "chocolade_b", "chips_b", "chips_c"]
    drinks = ["cola", "sinas", "limo", "water", "melk_b", "cola"]
    clean = ["allesreiniger", "wasmiddel", "bleek", "wc_papier", "schoonmaak", "allesreiniger_b", "bleek_b"]
    wine = ["wijn_a", "wijn_b", "wijn_c", "wijn_a", "sinas"]
    for x, l, right in zip(GONDOLAS, (["broodjes", "jam", "granen_a", "taartmix"], tins, morning, drinks, clean), (pasta, morning, sweet, clean, wine)):
        gondola(b, m, pr, x, l, right, rng)
    for x, t, u in zip([(p + q) / 2 for p, q in zip((8.6,) + GONDOLAS, GONDOLAS + (27.4,))],
                       ("BROODBELEG", "PASTA EN SAUS", "ONTBIJT", "SNOEP EN CHIPS", "SCHOONMAAK", "WIJN"),
                       ("jam, granen, taartmix", "conserven, bonen, vis", "granen, koffie, thee", "frisdrank, chocolade", "wasmiddel, toiletpapier", "rood, wit, mousserend")):
        sign(b, m, x, G0 + 0.2, t, u)
        sign(b, m, x, G1 - 0.6, t, u)
    for x, g, h in zip(GONDOLAS, (["pasta"], ["koffie", "koffie_b"], ["granen_a", "granen_b"], ["cola", "sinas"], ["wc_papier", "wasmiddel"]),
                       (["appelmoes"], ["thee", "chocolade"], ["chips_b", "chips_c"], ["water", "limo"], ["wijn_c", "wijn_b"])):
        end_cap(b, m, pr, x, g)
        end_cap(b, m, pr, x, h, True)
    # offers between the checkouts and the shelves, frozen goods in chests
    stack(b, m, pr, 7.7, 3.5, (("cola", 0.33), ("sinas", 0.33), ("limo", 0.33)), 3, "cola")
    stack(b, m, pr, 9.6, 6.6, (("chips_b", 0.30), ("chips_a", 0.30), ("chips_c", 0.30)), 3, "chips")
    stack(b, m, pr, 17.0, 6.7, (("granen_a", 0.28), ("granen_c", 0.28)), 3, "granen")
    stack(b, m, pr, 23.0, 6.6, (("koffie", 0.16), ("koffie_b", 0.16)), 5, "koffie")
    stack(b, m, pr, 25.4, 4.6, (("wijn_b", 0.331), ("wijn_c", 0.316)), 2)
    stack(b, m, pr, 23.2, 3.4, (("water", 0.30),), 4)
    stack(b, m, pr, 26.7, 9.6, (("limo", 0.33), ("water", 0.30)), 3, "cola")
    stack(b, m, pr, 26.7, 13.4, (("granen_b", 0.28), ("chips_c", 0.30)), 3, "chips")
    pr.put("monstera", 0.95, 12.6, 0.026, 60.0, 1.7)
    chest(b, m, pr, 13.2, 6.75, ["friet", "vriesfruit"])
    chest(b, m, pr, 20.0, 6.75, ["pizza", "friet"])
    # fruit and vegetables
    fruit = ["appels", "bananen", "citroenen", "peren", "avocados", "limoenen", "kiwis", "granaatappels", "uien", "zoete_aardappels"]
    crate_wall(b, m, pr, 4.2, 12.2, fruit)
    frame(b, m, 3.0, 8.4, 5.2, 11.6, "GROENTE EN FRUIT", size=0.46)
    for i, (x, y) in enumerate(((4.5, 6.6), (7.0, 6.9), (4.5, 10.0), (7.0, 10.3))):
        produce(b, m, pr, x, y, fruit[3 * i % 10:] + fruit[:3 * i % 10])
        pr.put("prijs_" + ("bananen", "appels", "appels", "bananen")[i], x, y, 1.42, 0.0)
        b.box("Pr_pole", (x - 0.008, y - 0.008, 0.76), (x + 0.008, y + 0.008, 1.42), m.steel)
    # cheese island, bread and cake along the left wall
    frame(b, m, 3.2, 8.4, 14.2, 16.4, "KAAS", size=0.62)
    cheese(b, m, pr, 5.8, 15.3)
    for i, y in enumerate(np.arange(13.4, 19.0, 1.15)):
        pr.put("wooden_display_shelves_01", T + 0.24, float(y), 0.026, 180.0)
    shelf_unit(b, m, pr, T + 0.46, 13.0, 19.0, 1, ["croissants", "broodjes", "taart", "aardbeientaart"], (0.80, 1.14, 1.46), rng, 0.42)
    b.box("Br_canopy", (T, 12.8, 2.12), (T + 1.0, 19.2, 2.20), m.slat)
    b.box("Br_light", (T + 0.90, 12.9, 2.10), (T + 0.95, 19.1, 2.12), m.lamp)
    left = politie.F(T + 0.06, 0.0, 0.0, 1.0)               # the left wall, seen from inside
    politie.letters(b, m, left, 16.0, 2.34, 0.0, "BAKKERIJ", 0.52, m.neon, 1.05, 0.03)
    # wooden slats and food photos above the goods along the walls
    for y in np.arange(T + 0.05, DP - T - 0.05, 0.14):
        b.box("Slat_l", (T + 0.02, y, 2.05), (T + 0.05, y + 0.09, 3.0), m.slat)
        b.box("Slat_r", (L - T - 0.05, y, 2.36), (L - T - 0.02, y + 0.09, 3.0), m.slat)
    for x in np.arange(T + 0.1, L - T - 0.05, 0.14):
        b.box("Slat_b", (x, DP - T - 0.05, 2.36), (x + 0.09, DP - T - 0.02, 3.0), m.slat)
    for y, n in ((6.2, "groente"), (10.2, "fruit"), (13.6, "bakker"), (18.5, "koffie")):
        pr.put("wand_" + n, T + 0.06, y, 3.05, 90.0)
    for y, n in ((7.6, "drank"), (11.6, "fruit"), (15.6, "bakker")):
        pr.put("wand_" + n, L - T - 0.06, y, 3.05, -90.0)
    for x, n in ((3.0, "kaas"), (7.2, "koffie"), (11.4, "drank"), (15.6, "groente"), (19.8, "kaas")):
        pr.put("wand_" + n, x, DP - T - 0.06, 3.05, 0.0)
    cooler(b, m, pr, 1.0, 22.0, ["melk", "yoghurt", "melk_b", "taart", "yoghurt_b", "melk_c", "kaas", "aardbeientaart"], rng)
    back = politie.F(0.0, DP - T - 0.06, 1.0, 0.0)
    politie.letters(b, m, back, 9.3, 2.48, 0.0, "ZUIVEL", 0.42, m.neon, 1.05, 0.03)
    freezers(b, m, pr, 6.0, 17.2, ["pizza", "friet", "vriesfruit", "pizza"], rng)
    politie.letters(b, m, politie.F(L - T - 0.06, 0.0, 0.0, -1.0), -11.6, 2.50, 0.0, "DIEPVRIES", 0.40, m.neon, 1.05, 0.03)
    wall_shelf(b, m, pr, 25.3, 29.3, 18.6, ["cola", "wijn_a", "water", "wijn_b", "sinas", "wijn_c", "limo"], rng)
    politie.letters(b, m, politie.F(0.0, 18.58, 1.0, 0.0), 27.3, 2.42, 0.0, "DRANK", 0.46, m.neon, 1.05, 0.03)
    pr.put("wand_drank", 27.3, 18.58, 3.05, 0.0)
    # service desk in the corner by the window
    b.box("Sd", (26.2, 3.6, 0.02), (28.9, 4.2, 1.02), m.frame)
    for x in np.arange(26.2, 28.85, 0.11):
        b.box("Sd_slat", (x, 4.2, 0.12), (x + 0.085, 4.215, 1.0), m.slat)
    b.box("Sd_top", (26.1, 3.55, 1.02), (28.95, 4.28, 1.07), m.planks)
    for i, z in enumerate((0.14, 0.52, 0.90, 1.28, 1.62)):          # tobacco and sweets behind it
        b.box("Sd_shelf", (L - T - 0.46, 0.9, z - 0.03), (L - T - 0.02, 3.3, z), m.shelf)
        for k in range(2):
            pr.put("vak_" + ("chocolade", "koffie_b", "chocolade_b", "thee_b", "koffie")[(i + k) % 5], L - T - 0.24, 1.5 + 1.1 * k, z, -90.0)
    politie.letters(b, m, politie.F(L - T - 0.06, 0.0, 0.0, -1.0), -3.6, 2.45, 0.0, "SERVICE", 0.40, m.neon, 1.05, 0.03)
    # flowers and plants by the door, trolleys, baskets
    for j, (y, z) in enumerate(((0.75, 0.55), (1.15, 0.80), (1.55, 1.05))):
        b.box("Fl_step", (0.45, y - 0.20, 0.02), (2.6, y + 0.20, z), m.slat)
        for i in range(6):
            pr.put(("potted_plant_02", "potted_plant_01")[(i + j) % 2], 0.65 + 0.35 * i, y, z, 71.0 * i + 40 * j, 0.40 + 0.06 * ((i * 7 + j) % 3))
    for x in (0.7, 28.6):
        pr.put("monstera", x, 2.4 if x < 5 else 6.0 - 0.6, 0.02, 30.0, 1.5)
    for i in range(7):
        pr.put("winkelwagen", 6.6 + 0.24 * i, 0.95, 0.02, 90.0)
    for i in range(6):
        pr.put("wicker_basket_01", 2.55, 3.2, 0.02 + i * 0.09, 90.0 + 3 * i)
    # price cards in the shop window and on the columns
    for i, x in enumerate(np.arange(10.4, 27.0, 2.4)):
        pr.put("prijs_" + ("koffie", "kaas", "cola", "croissants", "granen", "chips", "appels")[i % 7], float(x), 0.32, 1.75, 0.0, 1.0)
    for x in (9.6, 27.4):
        for y in (9.0, 17.8):
            pr.put("prijs_" + ("croissants" if x < 10 else "chips"), x, y - 0.14, 1.35, 0.0)
    # storeroom in the corner, its door shut
    b.box("St_wall", (23.0, 18.6, 0.02), (L - T, 18.7, HC), m.wall)
    b.box("St_wall", (23.0, 18.6, 0.02), (23.1, DP - T, HC), m.wall)
    b.box("St_door", (24.0, 18.57, 0.02), (25.0, 18.60, 2.15), m.steel)
    b.box("St_plate", (24.05, 18.565, 0.05), (24.95, 18.57, 0.35), m.frame)
    b.box("St_grip", (24.86, 18.52, 1.0), (24.90, 18.57, 1.18), m.frame)
    # light: long rails with bars above the aisles, spots on the fresh goods and the walls
    lamps = []
    rails = [x for x in (2.4, 5.6, 9.4)] + [(p + q) / 2 for p, q in zip(GONDOLAS, GONDOLAS[1:] + (27.6,))]
    for x in rails:
        b.box("Rail", (x - 0.025, 1.0, LZ), (x + 0.025, DP - 1.2, LZ + 0.05), m.frame)
        for y in np.arange(2.4, DP - 1.0, 3.4):
            tube(b, m.steel, (x, y, LZ + 0.05), (x, y, HC), 0.004, 6)
            b.box("Lamp", (x - 0.04, y - 0.85, LZ - 0.035), (x + 0.04, y + 0.85, LZ - 0.002), m.lamp)
            d = bpy.data.lights.new("L_bar", "AREA")
            d.shape, d.size, d.size_y, d.energy, d.color = "RECTANGLE", 0.10, 1.7, 34.0, (1.0, 0.93, 0.82)
            o = bpy.data.objects.new("L_bar", d)
            o.location = (x, y, LZ - 0.05)
            coll.objects.link(o)
            lamps.append((float(x), float(y), LZ - 0.25))
    aims = [((2.4, y), (0.9, y, 0.8)) for y in np.arange(4.8, 12.2, 1.5)] + [((2.4, y), (0.8, y, 1.1)) for y in np.arange(13.4, 19.2, 1.5)]
    aims += [((5.6, y), (x, y, 0.8)) for y in (6.6, 10.2) for x in (4.5, 7.0)] + [((5.6, 13.4), (x, 15.3, 0.9)) for x in (3.9, 5.0, 6.2, 7.6)]
    aims += [((x, 18.6), (x, 21.0, 1.2)) for x in np.arange(2.0, 22.0, 2.5)] + [((27.6, y), (29.4, y + 0.3, 1.3)) for y in np.arange(6.6, 17.2, 2.2)]
    aims += [((x, 5.0), (x, 6.7, 0.8)) for x in (9.6, 13.2, 17.0, 20.0, 23.0)] + [((2.4, 3.0), (1.5, 1.2, 0.8)), ((27.6, 16.4), (27.3, 18.5, 1.0))]
    for (x, y), t in aims:
        p, v = Vector((float(x), float(y), LZ - 0.06)), None
        v = (Vector(t) - p).normalized()
        tube(b, m.black, p + Vector((0, 0, 0.06)), p + Vector((0, 0, 0.0)), 0.012, 8)
        tube(b, m.black, p - v * 0.07, p + v * 0.09, 0.042, 20)
        tube(b, m.lamp, p + v * 0.088, p + v * 0.092, 0.034, 20)
        d = bpy.data.lights.new("L_spot", "SPOT")
        d.energy, d.spot_size, d.spot_blend, d.shadow_soft_size, d.color = 110.0, math.radians(52), 0.6, 0.03, (1.0, 0.90, 0.76)
        o = bpy.data.objects.new("L_spot", d)
        o.location, o.rotation_euler = p + v * 0.10, v.to_track_quat("-Z", "Y").to_euler()
        coll.objects.link(o)
    return b, pr, lamps


def export(b, pr, lamps):
    sys.path.insert(0, str(ROOT / "tools" / "street"))
    import export_ue
    plan = json.loads((ROOT / "assets" / "city" / "stadsplan_v2.json").read_text(encoding="utf-8"))
    poly = next(p["poly"] for p in plan["buildings"] if p["id"] == NAME)
    fl, fr = Vector((*poly[1], 0.0)), Vector((*poly[2], 0.0))       # the long side on the road
    theta = math.atan2(fr.y - fl.y, fr.x - fl.x)
    to_city = Matrix.Translation(fl) @ Matrix.Rotation(theta, 4, "Z")
    assert abs((fr - fl).length - L) < 0.05, "plan front differs from the model"
    back = to_city.inverted() @ Vector((*poly[0], 0.0))
    assert abs(back.y - DP) < 0.05, f"the building must lie behind its front: {back}"
    out = ROOT / "unreal" / "export" / NAME
    out.mkdir(parents=True, exist_ok=True)
    # see-through panes apart: Nanite cannot draw them (import_basis.py: a *_glas mesh gets clear glass, no Nanite)
    glass = lambda o: any(mt and mt.name == "Gevel_shopglass" for mt in o.data.materials)      # noqa: E731
    objs = [o for o in b.objs if o.name in bpy.data.objects]
    real = export_ue.realize_all({NAME: [o for o in objs if not glass(o)], f"{NAME}_glas": [o for o in objs if glass(o)]})
    real = {g: [(me, to_city @ mw) for me, mw in v] for g, v in real.items()}
    used = sorted({mt.name for v in real.values() for me, _ in v for mt in me.materials if mt})
    at = lambda *p: [round(v, 4) for v in to_city @ Vector(p)]      # noqa: E731
    x, y = CHECKOUTS[0], 2.6
    info = dict(yaw_deg=math.degrees(theta), triangles={}, props=pr.to_json(to_city, theta),
                materials={n: export_ue.material_info(bpy.data.materials[n]) for n in used},
                lamps=[at(*p) for p in lamps[::2]], lamp_lm=4200.0, lamp_k=4000.0, lamp_radius_cm=900.0, lamp_label="Supermarkt_Lamp",
                exposure_rooms=[dict(name="binnen", centre=at(L / 2, DP / 2, HC / 2), size=[L - 0.2, DP - 0.2, HC + 0.4], ev100=10.0, ev100_min=8.0, blend=400.0)],
                winkel=dict(naam=["Buurman supermarket", "supermarkt Buurman"], lichaam="Ineke", kassier=at(x + 1.15, y + 1.0, 0.02), kassier_yaw=math.degrees(theta) + 180.0, kassa=at(x + 0.58, y + 0.97, 0.80),
                            klant=at(x - 0.75, y + 1.0, 0.02), midden=at(L / 2, DP / 2, 1.0), maat=[L, DP], deur=at(sum(DOOR) / 2, 0.0, 0.02)))
    if not os.environ.get("LAB_PROPS_KEEP"):       # set: only the building changed
        pr.for_unreal(out)
    assert len(used) <= 60, f"{len(used)} material slots (Nanite: at most 64)"
    for g, v in real.items():
        info["triangles"][g] = export_ue.export_group(g, v, out, {n: n for n in used})
    (out / f"{NAME}.json").write_text(json.dumps(info, indent=1, default=str), encoding="utf-8")
    print(f"[{NAME}] export: {info['triangles']} triangles, {len(used)} materials, {len(info['props'])} props, {len(info['lamps'])} lamps", flush=True)


def main():
    a = parse()
    sc = st.setup(argparse.Namespace(samples=a.samples))
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    b, pr, lamps = build(sc.collection, gevel.materials())
    print(f"[{NAME}] {len(b.objs)} parts, {len(pr.spots)} props of {len({s[0] for s in pr.spots})} kinds", flush=True)
    if a.export:
        export(b, pr, lamps)
    bs.slab("Ctx_road", (-60, -16, -0.15), (L + 60, -2.6, -0.02), bs.lib("asfalt", "Ctx_asfalt", dirt=0.3, wear=0.3), coll=sc.collection)
    bs.slab("Ctx_grass", (-60, -80, -0.2), (L + 60, 80, -0.16), bs.lib("gras", "Ctx_gras"), coll=sc.collection)
    sc.render.resolution_x, sc.render.resolution_y = (int(v) for v in a.res.split("x"))
    cams = {"straat": ((0.5, -8.5, 1.7), (10.5, 1.0, 2.1), 20), "binnen": ((4.2, 1.0, 1.7), (15.0, 14.0, 1.35), 19),
            "kassa": ((9.0, 6.6, 1.65), (12.4, 2.8, 0.95), 24), "gangpad": ((15.8, 7.9, 1.65), (15.8, 18.0, 1.3), 22),
            "groente": ((8.9, 4.0, 1.65), (2.4, 10.4, 1.2), 22), "kaas": ((8.9, 12.7, 1.65), (2.0, 17.0, 1.35), 21),
            "kassa2": ((21.8, 7.7, 1.7), (9.0, 1.5, 1.0), 21), "achter": ((26.0, 7.0, 1.7), (28.6, 18.0, 1.5), 20), "schap": ((12.75, 11.4, 1.45), (14.2, 12.6, 1.0), 28)}
    nrng = np.random.default_rng(7)
    for name in cams if a.cams == "all" else [c for c in a.cams.split(",") if c != "none"]:
        loc, tgt, lens = cams[name]
        st.camera(sc, name, loc, tgt, lens)
        st.render(sc, name, out, nrng, a.look, dict(building=NAME, size=[L, DP]))


if __name__ == "__main__":
    main()
