"""Rafi 25-12: a supermarket you can walk into ("Buurman", an invented brand), 30 x 22 m, in the place of the closed hall
"supermarkt" of assets/city/stadsplan_v2.json (Tuinstad). The shop itself (buying, stealing, the cashier) is C++ (LabShop).

Run: blender -b --factory-startup -P tools/buildings/supermarkt.py -- [--samples 96] [--res 1600x900] [--cams all]
         [--out renders/stad/supermarkt] [--export]
Before: tools/props/winkelvakken.py (the filled shelves). --export writes unreal/export/supermarkt/ (like tankstation.py):
one Nanite mesh in the city frame, the props, the lamps, the exposure room, and "winkel": the spots the game needs.

Layout (local m): x along the front (y = 0, facing -y, the street), y to the back.
- Glass front with an open sliding door at x 3-5.4; three checkouts behind it, the first one is staffed.
- Left: fruit and vegetables in crates on slanted tables, bread and cake against the wall.
- Middle: five double shelves along y, signs above the aisles. Back wall: open coolers. Right wall: freezers with doors.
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
for sub in ("facade", "room", "lookdev", "materials", "aging", "buildings"):
    sys.path.insert(0, str(ROOT / "tools" / sub))
import build_shed as bs  # noqa: E402
import build_street as st  # noqa: E402
import ext_props  # noqa: E402
import gevel  # noqa: E402
import politie  # noqa: E402

NAME = "supermarkt"
L, DP = 30.0, 22.0
T, H, HC = 0.3, 5.0, 3.7                  # walls, roof edge, ceiling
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
        self.floor = s("Sm_floor", (0.62, 0.61, 0.58), 0.28)
        self.joint = s("Sm_joint", (0.40, 0.39, 0.37), 0.7)
        self.wall = s("Sm_wall", (0.80, 0.79, 0.75), 0.7)
        self.ceil = s("Sm_ceiling", (0.82, 0.82, 0.80), 0.9)
        self.grid = s("Sm_grid", (0.70, 0.70, 0.68), 0.5)
        self.red = s("Sm_red", (0.52, 0.035, 0.03), 0.4)
        self.cream = s("Sm_cream", (0.86, 0.80, 0.66), 0.5)
        self.frame = s("Sm_frame", (0.05, 0.055, 0.06), 0.4, metallic=0.6)
        self.shelf = s("Sm_shelf", (0.72, 0.72, 0.70), 0.35, metallic=0.2)
        self.back = s("Sm_shelfback", (0.55, 0.55, 0.53), 0.5)
        self.strip = s("Sm_pricestrip", (0.88, 0.86, 0.80), 0.4)
        self.price = s("Sm_price", (0.90, 0.62, 0.04), 0.5)
        self.steel = s("Sm_steel", (0.50, 0.50, 0.50), 0.3, metallic=0.9)
        self.belt = s("Sm_belt", (0.025, 0.025, 0.027), 0.55)
        self.black = s("Sm_black", (0.03, 0.03, 0.03), 0.4)
        self.lamp = s("Sm_lamp", (0.95, 0.95, 0.92), 0.3)
        bsdf = next(n for n in self.lamp.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        bsdf.inputs["Emission Color"].default_value, bsdf.inputs["Emission Strength"].default_value = (1.0, 0.95, 0.87, 1.0), 40.0
        self.wood = bs.lib("hout_geverfd", "Sm_wood", color=(0.42, 0.25, 0.12), wear=0.25, dirt=0.2, paint=0.0)
        self.crate = s("Sm_crate", (0.05, 0.20, 0.08), 0.5)
        self.mat = s("Sm_mat", (0.04, 0.04, 0.045), 0.95)
        self.white = s("Sm_white", (0.85, 0.85, 0.83), 0.35)
        self.glass = mats["glass"]
        self.clear = bpy.data.materials.get("Gevel_shopglass") or mats["glass"]


def shell(b, m):
    b.box("Floor", (T, T, -0.05), (L - T, DP - T, 0.02), m.floor)
    for x in np.arange(1.2, L - T, 1.2):
        b.box("Joint", (x - 0.002, T, 0.02), (x + 0.002, DP - T, 0.0205), m.joint)
    for y in np.arange(1.2, DP - T, 1.2):
        b.box("Joint", (T, y - 0.002, 0.02), (L - T, y + 0.002, 0.0205), m.joint)
    for x0, x1 in ((0.0, T), (L - T, L)):
        b.box("Side", (x0, 0.0, 0.0), (x1, DP, H), m.brick)
    b.box("Back", (T, DP - T, 0.0), (L - T, DP, H), m.brick)
    b.box("In_l", (T, T, 0.02), (T + 0.02, DP - T, HC), m.wall)
    b.box("In_r", (L - T - 0.02, T, 0.02), (L - T, DP - T, HC), m.wall)
    b.box("In_b", (T, DP - T - 0.02, 0.02), (L - T, DP - T, HC), m.wall)
    b.box("Band_l", (T + 0.02, T, 2.75), (T + 0.03, DP - T, 3.05), m.red)
    b.box("Band_r", (L - T - 0.03, T, 2.75), (L - T - 0.02, DP - T, 3.05), m.red)
    b.box("Roof", (0.0, 0.0, H - 0.3), (L, DP, H), m.roof)
    for x0, x1, y0, y1 in ((0, L, 0, T), (0, L, DP - T, DP), (0, T, T, DP - T), (L - T, L, T, DP - T)):
        b.box("Parapet", (x0, y0, H), (x1, y1, H + 0.35), m.brick)
        b.box("Coping", (x0 - 0.02, y0 - 0.02, H + 0.35), (x1 + 0.02, y1 + 0.02, H + 0.40), m.frame)
    b.box("Ac", (20.0, 12.0, H), (22.4, 13.6, H + 1.3), m.steel)
    b.box("Ac2", (23.4, 12.0, H), (25.0, 13.6, H + 1.0), m.steel)
    # suspended ceiling with its bars
    b.box("Ceil", (T, T, HC), (L - T, DP - T, HC + 0.05), m.ceil)
    for x in np.arange(0.9, L - T, 1.2):
        b.box("Bar", (x - 0.012, T, HC - 0.006), (x + 0.012, DP - T, HC), m.grid)
    for y in np.arange(0.9, DP - T, 1.2):
        b.box("Bar", (T, y - 0.012, HC - 0.007), (L - T, y + 0.012, HC), m.grid)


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
                b.box("Sh_price", (xe + side * 0.006, u, z - 0.04), (xe + side * 0.008, u + 0.07, z), m.price if rng.random() < 0.2 else m.white)
    for i in range(n):
        for j, z in enumerate(levels):
            v = goods[(i // 2 * 3 + j) % len(goods)] if rng.random() < 0.8 else rng.choice(goods)
            if rng.random() < 0.03:
                continue                                     # sold out
            pr.put("vak_" + v, xo + side * (depth - 0.215), y0 + i + 0.5, z, 90.0 * side)


def gondola(b, m, pr, x, goods_l, goods_r, rng):
    levels = (0.14, 0.50, 0.86, 1.22, 1.56)
    b.box("Spine", (x - 0.02, G0, 0.02), (x + 0.02, G1, 1.95), m.back)
    b.box("Top", (x - 0.06, G0, 1.95), (x + 0.06, G1, 2.0), m.red)
    for y in (G0 - 0.03, G1):
        b.box("End", (x - 0.49, y, 0.02), (x + 0.49, y + 0.03, 1.95), m.shelf)
    shelf_unit(b, m, pr, x, G0, G1, 1, goods_r, levels, rng)
    shelf_unit(b, m, pr, x, G0, G1, -1, goods_l, levels, rng)


def end_cap(b, m, pr, x, goods):
    """Offers on the head of a double shelf, facing the checkouts."""
    y1, y0 = G0 - 0.03, G0 - 0.45
    b.box("Ec_base", (x - 0.49, y0, 0.02), (x + 0.49, y1, 0.14), m.red)
    for z, v in zip((0.14, 0.60, 1.06, 1.46), goods * 4):
        b.box("Ec", (x - 0.49, y0, z - 0.03), (x + 0.49, y1, z), m.shelf)
        b.box("Ec_strip", (x - 0.49, y0 - 0.006, z - 0.045), (x + 0.49, y0, z + 0.005), m.price)
        pr.put("vak_" + v, x, (y0 + y1) / 2, z, 0.0)
    b.box("Ec_head", (x - 0.49, y1 - 0.03, 1.95), (x + 0.49, y1, 2.28), m.price)
    politie.letters(b, m, politie.F(0.0, y1 - 0.03, 1.0, 0.0), x, 2.03, 0.0, "ACTIE", 0.20, m.red, 1.05, 0.004)


def island(b, m, pr, x, y, goods):
    """A pallet with offers in the open floor by the door: three layers of goods on wooden boards, open to all sides."""
    for i in range(5):
        b.box("Pal", (x - 0.60, y - 0.50 + i * 0.225, 0.10), (x + 0.60, y - 0.40 + i * 0.225, 0.13), m.wood)
    for u in (-0.55, -0.05, 0.45):
        b.box("Pal", (x + u, y - 0.50, 0.02), (x + u + 0.10, y + 0.50, 0.10), m.wood)
    z = 0.13
    for v, h in goods:
        for s, yaw in ((-1, 0.0), (1, 180.0)):
            pr.put("vak_" + v, x, y + s * 0.24, z, yaw)
        z += h + 0.01
        b.box("Pal_sheet", (x - 0.52, y - 0.46, z - 0.01), (x + 0.52, y + 0.46, z), m.wood)
    b.box("Pal_pole", (x - 0.01, y - 0.01, z), (x + 0.01, y + 0.01, z + 0.45), m.steel)
    b.box("Pal_card", (x - 0.24, y - 0.015, z + 0.30), (x + 0.24, y + 0.015, z + 0.62), m.price)
    politie.letters(b, m, politie.F(0.0, y - 0.015, 1.0, 0.0), x, z + 0.39, 0.0, "1+1", 0.18, m.red, 1.0, 0.003)


def sign(b, m, x, y, text, w=1.7):
    f = politie.F(0.0, y, 1.0, 0.0)
    b.box("Sign", (x - w / 2, y, 2.55), (x + w / 2, y + 0.03, 2.95), m.red)
    politie.letters(b, m, f, x, 2.68, 0.0, text, 0.20, m.cream, 1.05, 0.004)
    for u in (x - w / 2 + 0.15, x + w / 2 - 0.15):
        b.box("Sign_wire", (u - 0.004, y + 0.01, 2.95), (u + 0.004, y + 0.018, HC), m.steel)


def cooler(b, m, pr, x0, x1, goods, rng):
    """Open wall cooler along the back wall: black inside, five lit shelves."""
    yb = DP - T - 0.03
    y0 = yb - 0.85
    b.box("Co_base", (x0, y0, 0.02), (x1, yb, 0.42), m.white)
    b.box("Co_grille", (x0, y0 - 0.01, 0.06), (x1, y0, 0.16), m.black)
    b.box("Co_back", (x0, yb - 0.05, 0.42), (x1, yb, 2.25), m.white)
    b.box("Co_top", (x0, y0 + 0.05, 2.10), (x1, yb, 2.35), m.red)
    b.box("Co_light", (x0 + 0.1, y0 + 0.08, 2.08), (x1 - 0.1, y0 + 0.13, 2.10), m.lamp)
    for x in np.arange(x0, x1 + 0.01, (x1 - x0) / round((x1 - x0) / 3.0)):
        b.box("Co_side", (x - 0.02, y0, 0.02), (x + 0.02, yb, 2.35), m.white)
    n = int(x1 - x0)
    for j, (z, d) in enumerate(((0.42, 0.80), (0.80, 0.52), (1.14, 0.50), (1.48, 0.48), (1.80, 0.46))):
        b.box("Co_shelf", (x0, yb - d, z - 0.025), (x1, yb, z), m.steel)
        b.box("Co_strip", (x0, yb - d - 0.006, z - 0.045), (x1, yb - d, z + 0.004), m.strip)
        for i in range(n):
            v = goods[(i // 3 + j // 2) % len(goods)]
            pr.put("vak_" + v, x0 + (x1 - x0) * (i + 0.5) / n, yb - d + 0.21, z, 0.0)


def freezers(b, m, pr, y0, y1, goods, rng):
    """Upright freezers with glass doors along the right wall."""
    xw = L - T - 0.03
    x0 = xw - 0.80
    n = int(round((y1 - y0) / 0.8))
    b.box("Fr_base", (x0, y0, 0.02), (xw, y1, 0.22), m.black)
    b.box("Fr_top", (x0, y0, 2.05), (xw, y1, 2.35), m.white)
    b.box("Fr_back", (xw - 0.05, y0, 0.22), (xw, y1, 2.05), m.white)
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
            for lo, hi in (((-0.31, -0.21, 0.0), (0.31, 0.21, 0.02)), ((-0.31, -0.21, 0.0), (0.31, -0.195, 0.15)), ((-0.31, 0.195, 0.0), (0.31, 0.21, 0.15)),
                           ((-0.31, -0.21, 0.0), (-0.295, 0.21, 0.15)), ((0.295, -0.21, 0.0), (0.31, 0.21, 0.15))):
                b.box("Crate", (xc + lo[0], y + row + lo[1], z + lo[2]), (xc + hi[0], y + row + hi[1], z + hi[2]), m.crate)
            pr.put("vak_" + goods[k % len(goods)], xc, y + row, z + 0.02, 0.0)
            s = -1 if row < 0 else 1
            b.box("Pr_card", (xc - 0.06, y + row + s * 0.212, z + 0.06), (xc + 0.06, y + row + s * 0.216, z + 0.14), m.price)
            k += 1


def checkout(b, m, pr, x, y0=2.6):
    """Belt along y (the customer walks from the shop to the door), scanner, till, bagging end; the cashier at x + 0.95."""
    y1 = y0 + 2.9
    b.box("Ck_body", (x - 0.32, y0, 0.02), (x + 0.32, y1, 0.80), m.white)
    b.box("Ck_kick", (x - 0.30, y0 + 0.03, 0.02), (x + 0.30, y1 - 0.03, 0.12), m.black)
    b.box("Ck_band", (x - 0.325, y0, 0.55), (x + 0.325, y1, 0.68), m.red)
    b.box("Ck_top", (x - 0.35, y0 - 0.02, 0.80), (x + 0.35, y1 + 0.02, 0.84), m.steel)
    b.box("Ck_belt", (x - 0.24, y0 + 1.45, 0.84), (x + 0.24, y1 - 0.05, 0.848), m.belt)
    b.box("Ck_scan", (x - 0.17, y0 + 1.05, 0.84), (x + 0.17, y0 + 1.38, 0.846), m.black)
    b.box("Ck_scan_glass", (x - 0.10, y0 + 1.12, 0.846), (x + 0.10, y0 + 1.31, 0.848), m.glass)
    for s in (-0.34, 0.31):
        b.box("Ck_edge", (x + s, y0, 0.84), (x + s + 0.03, y1, 0.90), m.steel)
    # the till: its drawer block, screen on a stand, and the card terminal towards the customer
    b.box("Ck_till", (x + 0.36, y0 + 0.75, 0.55), (x + 0.80, y0 + 1.20, 0.80), m.frame)
    b.box("Ck_drawer", (x + 0.40, y0 + 0.752, 0.60), (x + 0.76, y0 + 0.745, 0.70), m.black)
    b.box("Ck_side", (x + 0.32, y0 + 0.70, 0.02), (x + 0.82, y0 + 1.25, 0.55), m.white)
    b.box("Ck_pole", (x + 0.30, y0 + 0.88, 0.84), (x + 0.34, y0 + 0.92, 1.16), m.black)
    b.box("Ck_screen", (x + 0.33, y0 + 0.70, 1.10), (x + 0.36, y0 + 1.08, 1.36), m.black)
    pr.put("pinautomaat", x - 0.24, y0 + 0.85, 0.90, 90.0, 0.16)
    b.box("Ck_rack", (x - 0.34, y1 + 0.10, 0.02), (x + 0.34, y1 + 0.40, 0.14), m.back)
    b.box("Ck_rackback", (x - 0.34, y1 + 0.06, 0.02), (x + 0.34, y1 + 0.09, 1.30), m.shelf)
    b.box("Ck_lightpole", (x + 0.28, y1 - 0.08, 0.84), (x + 0.32, y1 - 0.04, 2.2), m.steel)
    b.box("Ck_light", (x + 0.12, y1 - 0.12, 2.0), (x + 0.48, y1, 2.32), m.cream)
    politie.letters(b, m, politie.F(0.0, y1, -1.0, 0.0), -(x + 0.30), 2.06, 0.0, str(CHECKOUTS.index(x) + 1), 0.26, m.red, 1.0, 0.004)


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
    tins = ["bonen", "tomaten", "blik", "bonen_b", "vis", "tomaten", "sardines", "sardines_b"]
    dry = ["doos", "zout", "doos", "tomaten", "bonen"]
    milk = ["melk", "melk_b", "melk_c"]
    wine = ["wijn_a", "wijn_b", "wijn_c"]
    clean = ["allesreiniger", "bleek", "schoonmaak", "allesreiniger_b", "bleek_b"]
    bread = ["broodjes", "doos", "broodjes", "zout"]
    for x, l, r in zip(GONDOLAS, (bread, tins, dry, milk + tins[:2], clean), (tins, dry, tins, clean, wine)):
        gondola(b, m, pr, x, l, r, rng)
    for x, t in zip([(p + q) / 2 for p, q in zip((8.0,) + GONDOLAS, GONDOLAS + (27.4,))],
                    ("BROOD", "CONSERVEN", "ONTBIJT", "HOUDBAAR", "SCHOONMAAK", "WIJN")):
        sign(b, m, x, G0 - 0.1, t)
    for x, g in zip(GONDOLAS, (["wijn_a"], ["bonen", "tomaten"], ["doos"], ["melk", "melk_c"], ["bleek", "allesreiniger"])):
        end_cap(b, m, pr, x, g)
    island(b, m, pr, 7.6, 3.4, (("bonen", 0.295), ("tomaten", 0.237), ("bonen_b", 0.295)))
    island(b, m, pr, 24.0, 5.2, (("wijn_b", 0.331), ("wijn_c", 0.316)))
    left = politie.F(T + 0.02, 0.0, 0.0, 1.0)               # the bare left wall, seen from inside
    politie.letters(b, m, left, 8.6, 2.02, 0.0, "Vers van het land", 0.52, m.crate, 1.0, 0.012)
    politie.letters(b, m, left, 16.0, 2.05, 0.0, "Warm uit de oven", 0.40, m.wood, 1.0, 0.012)
    cooler(b, m, pr, 1.0, 22.0, ["melk", "melk_b", "taart", "melk_c", "aardbeientaart"], rng)
    freezers(b, m, pr, 6.0, 17.2, ["doos", "zout", "broodjes"], rng)
    fruit = ["appels", "bananen", "citroenen", "peren", "avocados", "limoenen", "kiwis", "granaatappels", "uien", "zoete_aardappels"]
    produce(b, m, pr, 4.4, 7.4, fruit)
    produce(b, m, pr, 4.4, 10.6, fruit[4:] + fruit[:4])
    sign(b, m, 4.4, 6.2, "GROENTE EN FRUIT", 2.8)
    # bread and cake along the left wall
    for i, y in enumerate(np.arange(13.4, 19.0, 1.15)):
        pr.put("wooden_display_shelves_01", T + 0.24, float(y), 0.02, 180.0)
    shelf_unit(b, m, pr, T + 0.46, 13.0, 19.0, 1, ["croissants", "broodjes", "taart", "aardbeientaart"], (0.80, 1.14, 1.46), rng, 0.42)
    # storeroom in the corner, its door shut
    b.box("St_wall", (23.0, 18.6, 0.02), (L - T, 18.7, HC), m.wall)
    b.box("St_wall", (23.0, 18.6, 0.02), (23.1, DP - T, HC), m.wall)
    b.box("St_door", (24.0, 18.57, 0.02), (25.0, 18.60, 2.15), m.steel)
    b.box("St_plate", (24.05, 18.565, 0.05), (24.95, 18.57, 0.35), m.frame)
    b.box("St_grip", (24.86, 18.52, 1.0), (24.90, 18.57, 1.18), m.frame)
    for i in range(3):                                       # baskets by the door
        pr.put("wicker_basket_01", 6.3, 1.0, 0.02 + i * 0.09, 90.0 + 3 * i)
    # lamps: rows of light bars along the aisles
    lamps = []
    for x in np.arange(2.6, L - 1.0, 3.2):
        for y in np.arange(2.4, DP - 1.0, 3.4):
            b.box("Lamp", (x - 0.09, y - 0.75, HC - 0.06), (x + 0.09, y + 0.75, HC - 0.008), m.lamp)
            d = bpy.data.lights.new("L_bar", "AREA")
            d.shape, d.size, d.size_y, d.energy, d.color = "RECTANGLE", 0.18, 1.5, 26.0, (1.0, 0.95, 0.87)
            o = bpy.data.objects.new("L_bar", d)
            o.location = (x, y, HC - 0.07)
            coll.objects.link(o)
            lamps.append((float(x), float(y), HC - 0.35))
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
    real = export_ue.realize_all({NAME: [o for o in b.objs if o.name in bpy.data.objects]})
    real[NAME] = [(me, to_city @ mw) for me, mw in real[NAME]]
    used = sorted({mt.name for me, _ in real[NAME] for mt in me.materials if mt})
    at = lambda *p: [round(v, 4) for v in to_city @ Vector(p)]      # noqa: E731
    x, y = CHECKOUTS[0], 2.6
    info = dict(yaw_deg=math.degrees(theta), triangles={}, props=pr.to_json(to_city, theta),
                materials={n: export_ue.material_info(bpy.data.materials[n]) for n in used},
                lamps=[at(*p) for p in lamps[::2]], lamp_lm=2600.0, lamp_k=4000.0, lamp_radius_cm=900.0, lamp_label="Supermarkt_Lamp",
                exposure_rooms=[dict(name="binnen", centre=at(L / 2, DP / 2, HC / 2), size=[L - 0.2, DP - 0.2, HC + 0.4], ev100=10.0, ev100_min=8.0)],
                winkel=dict(kassier=at(x + 1.15, y + 1.0, 0.02), kassier_yaw=math.degrees(theta) + 180.0, kassa=at(x + 0.58, y + 0.97, 0.80),
                            klant=at(x - 0.75, y + 1.0, 0.02), midden=at(L / 2, DP / 2, 1.0), maat=[L, DP], deur=at(sum(DOOR) / 2, 0.0, 0.02)))
    pr.for_unreal(out)
    assert len(used) <= 60, f"{len(used)} material slots (Nanite: at most 64)"
    info["triangles"][NAME] = export_ue.export_group(NAME, real[NAME], out, {n: n for n in used})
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
    cams = {"straat": ((2.0, -13.5, 1.7), (13.5, 1.0, 2.0), 22), "binnen": ((4.2, 1.2, 1.7), (17.0, 14.0, 1.2), 20),
            "kassa": ((9.0, 6.6, 1.65), (12.4, 2.8, 0.95), 24), "gangpad": ((12.6, 7.0, 1.65), (12.6, 18.0, 1.1), 24),
            "groente": ((7.4, 5.2, 1.6), (3.6, 9.6, 0.7), 26), "schap": ((12.75, 11.4, 1.45), (14.2, 12.6, 1.0), 28)}
    nrng = np.random.default_rng(7)
    for name in cams if a.cams == "all" else [c for c in a.cams.split(",") if c != "none"]:
        loc, tgt, lens = cams[name]
        st.camera(sc, name, loc, tgt, lens)
        st.render(sc, name, out, nrng, a.look, dict(building=NAME, size=[L, DP]))


if __name__ == "__main__":
    main()
