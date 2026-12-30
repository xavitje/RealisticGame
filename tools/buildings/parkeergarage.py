"""Stad stap 4b: de parkeergarage in het stadshart (5 lagen, jaren 70, in 2010 vernieuwd met een gevel van lamellen).

Run: blender -b --factory-startup -P tools/buildings/parkeergarage.py -- [--samples 128] [--res 1920x1080] [--cams all]
         [--out renders/stad/parkeergarage] [--save] [--export]
--export writes unreal/export/parkeergarage/ (one Nanite mesh in the city frame, like politie.py). Drivable: the decks
and the scissor ramps are real floors (complex-as-simple collision in Unreal), 2.6 m clear height.

Layout (local m, plot 45 x 70): x along the front (Stadsweg, y = 0, facing -y), y to the back.
- Decks at z = 0, 3, 6, 9 and the open roof deck at 12; concrete flat slabs on round columns (7.5 x 7 m grid).
- Scissor ramps along the west side: ramp k runs in lane k % 2 (x 1..4.6 / 4.6..8.2) between y = 20 and y = 50,
  up 3 m in 30 m (10 %); the decks are open above the ramps, with steel railings round the openings.
- Entrance and exit at the front (west lanes), with barriers, a ticket column, a height bar (2.10 m) and a canopy.
- Facade: a concrete upstand at every deck edge, vertical anthracite aluminium fins between them; brick plinth;
  a glazed stair and lift tower at the front-east corner with a big blue P sign over the roof.
- On the decks: white bay lines (2.5 x 5 m), arrows, column numbers, ceiling lamps, fire hose cabinets.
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
import street_props  # noqa: E402
from politie import B, F  # noqa: E402
from autosloop import cyl  # noqa: E402

L, DP = 45.0, 70.0
LEVELS = [0.0, 3.0, 6.0, 9.0, 12.0]
SLAB = 0.3
# the city around the plot (Stad2 tiles, measured 07-12): pavement top +0.12, road ~0; the floor goes 0.15 above
# city 0 so the pavement slab that reaches into the plot (the front is skewed -12°) stays under it
FLOOR_Z = 0.15
PAVE, ROAD = 0.12 - FLOOR_Z, -FLOOR_Z               # in the garage frame
COLS_X = [9.7 if i == 1 else 7.5 * i for i in range(7)]            # 0 .. 45; the second line stood in the way out and at the foot of every ramp (Rafi 29-12)
COLS_Y = [7.0 * i for i in range(11)]           # 0 .. 70
LANES = [(1.0, 4.6), (4.6, 8.2)]
RY0, RY1 = 20.0, 50.0                           # ramp ends
ST = (37.0, 45.0, -0.5, 8.0)                     # stair / lift tower x0, x1, y0, y1 (0.5 m proud of the front)


def parse():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--samples", type=int, default=128)
    ap.add_argument("--res", default="1920x1080")
    ap.add_argument("--cams", default="all")
    ap.add_argument("--out", default=str(ROOT / "renders" / "stad" / "parkeergarage"))
    ap.add_argument("--look", default="AgX - Medium High Contrast")
    ap.add_argument("--save", action="store_true")
    ap.add_argument("--export", action="store_true")
    return ap.parse_args(argv)


class M:
    def __init__(self, mats):
        self.concrete = bs.lib("beton", "Pg_concrete", color=(0.62, 0.61, 0.58), dirt=0.55, wear=0.35)
        self.deck = bs.lib("beton", "Pg_deck", color=(0.45, 0.45, 0.44), dirt=0.6, wear=0.5)
        self.roofdeck = bs.lib("asfalt", "Pg_roofdeck", dirt=0.4, wear=0.4)
        self.brick = bs.lib("baksteen_donker", "Pg_brick", color=(0.30, 0.20, 0.16), dirt=0.4, wear=0.2)
        self.fin = bs.simple("Pg_fin", (0.07, 0.075, 0.08), 0.35, metallic=0.8)
        self.steel = bs.lib("metaal_geverfd", "Pg_steel", color=(0.08, 0.09, 0.10), wear=0.3, dirt=0.4, rust=0.1)
        self.rail = bs.lib("metaal_geverfd", "Pg_rail", color=(0.75, 0.62, 0.08), wear=0.45, dirt=0.4, rust=0.1)
        self.white = bs.simple("Pg_line", (0.80, 0.80, 0.76), 0.6, noise=0.4, scale=30.0)
        self.yellow = bs.simple("Pg_yellow", (0.85, 0.62, 0.05), 0.5, noise=0.3, scale=8.0)
        self.red = bs.simple("Pg_red", (0.70, 0.05, 0.04), 0.5)
        self.black = bs.simple("Pg_black", (0.03, 0.03, 0.03), 0.5)
        self.blue = bs.simple("Pg_blue", (0.02, 0.14, 0.55), 0.35)
        self.lamp = bs.simple("Pg_lamp", (0.95, 0.95, 0.90), 0.3)
        self.glass = mats["glass"]
        self.room = mats["room"]


def ramp(b, m, k):
    """Ramp k: in lane k % 2, from deck k to deck k + 1; even ramps climb to the back, odd ones to the front."""
    x0, x1 = LANES[k % 2]
    z0, z1 = LEVELS[k], LEVELS[k + 1]
    ya, yb = (RY0, RY1) if k % 2 == 0 else (RY1, RY0)
    f = F(x1, 0.0, 0.0, 1.0)                  # u along +y, w towards -x (from x1 to x0)
    lo, hi = (z0, z1) if ya < yb else (z1, z0)
    pts = [(RY0, lo - SLAB), (RY1, hi - SLAB), (RY1, hi), (RY0, lo)]
    b.prism("Ramp", f, pts, 0.0, x1 - x0, m.deck)
    for x in (x0, x1):                         # kerbs along both sides
        g = F(x + 0.15 if x == x0 else x, 0.0, 0.0, 1.0)
        b.prism("Kerb", g, [(RY0, lo), (RY1, hi), (RY1, hi + 0.15), (RY0, lo + 0.15)], 0.0, 0.15, m.concrete)
    for t in np.linspace(0.15, 0.85, 4):        # arrows painted on the ramp (pointing uphill)
        y = ya + (yb - ya) * t
        z = z0 + (z1 - z0) * t + 0.005
        s = 1 if yb > ya else -1
        xc = (x0 + x1) / 2
        b.box("Arrow", (xc - 0.08, min(y, y + s * 1.2), z), (xc + 0.08, max(y, y + s * 1.2), z + 0.01), m.white)


def deck(b, m, i, rng):
    z = LEVELS[i]
    mat = m.roofdeck if i == len(LEVELS) - 1 else m.deck
    hole = (LANES[0][0], LANES[1][1], RY0, RY1) if i > 0 else None
    # the slab in pieces round the ramp opening
    if hole:
        x0, x1, y0, y1 = hole
        for lo, hi in (((0, 0), (L, y0)), ((0, y1), (L, DP)), ((0, y0), (x0, y1)), ((x1, y0), (L, y1))):
            b.box("Deck", (*lo, z - SLAB), (*hi, z), mat)
        # railings round the opening, except where a ramp arrives at this deck (the arriving lane end)
        arr = LANES[(i - 1) % 2], (RY1 if (i - 1) % 2 == 0 else RY0)
        dep = LANES[i % 2], (RY0 if i % 2 == 0 else RY1)          # where ramp i leaves this deck
        for y in (y0, y1):
            for lx0, lx1 in LANES:
                if ((lx0, lx1), y) == arr:
                    continue
                if i < len(LEVELS) - 1 and ((lx0, lx1), y) == dep:
                    continue
                railing(b, m, (lx0, y, z), (lx1, y, z))
        railing(b, m, (x1, y0, z), (x1, y1, z))
        if x0 > 0.5:
            railing(b, m, (x0, y0, z), (x0, y1, z))
    else:
        b.box("Deck", (0, 0, -SLAB), (L, DP, 0.0), mat)
    # bay lines: rows of 2.5 x 5 m bays on both sides of every column line, east of the ramps
    for row_y in (7.0, 21.0, 35.0, 49.0, 63.0):
        for xb in np.arange(10.0, L - 1.0, 2.5):
            if i == 0 and xb < 14.0 and row_y < 10.0:
                continue
            if ST[0] - 0.5 < xb < ST[1] and row_y < ST[3] + 3:
                continue
            for s in (-1, 1):                                       # bays on both sides of the column line
                b.box("Bay_line", (xb - 0.06, row_y, z + 0.002), (xb + 0.06, row_y + s * 5.0, z + 0.008), m.white)
    for cx in COLS_X:                                              # columns (round, concrete) up to the next deck
        for cy in COLS_Y:
            if i == len(LEVELS) - 1:
                break
            if LANES[0][0] - 0.3 < cx < LANES[1][1] + 0.3 and RY0 < cy < RY1:
                continue
            col = column(b, m, cx, cy, z, LEVELS[i + 1] - SLAB)
            if col and rng.random() < 0.15 and 0 < cx < L and 0 < cy < DP:         # yellow column guard
                b.box("Guard", (cx - 0.3, cy - 0.3, z), (cx + 0.3, cy + 0.3, z + 0.9), m.yellow)
    if i < len(LEVELS) - 1:                                         # ceiling lamps under the next deck
        zc = LEVELS[i + 1] - SLAB
        for lx in np.arange(10.0, L, 7.5):
            for ly in np.arange(3.5, DP, 7.0):
                b.box("Lamp", (lx - 0.6, ly - 0.08, zc - 0.08), (lx + 0.6, ly + 0.08, zc), m.lamp)
        b.box("Hose", (L - 0.45, 30.0, z + 1.0), (L - 0.15, 30.8, z + 1.8), m.red)
        b.box("Hose", (0.15, 60.0, z + 1.0), (0.45, 60.8, z + 1.8), m.red)


def column(b, m, x, y, z0, z1, r=0.25):
    o = bs.slab(b.name("Column"), (x - r, y - r, z0 - 0.12), (x + r, y + r, z1 + 0.12), m.concrete, bevel=0.12, coll=b.coll)      # its rounded ends inside the slabs: it looked like a loose pill (30-12)
    b.objs.append(o)
    return o


def railing(b, m, p0, p1):
    (x0, y0, z), (x1, y1, _) = p0, p1
    n = max(1, int(max(abs(x1 - x0), abs(y1 - y0)) / 2.0))
    for t in np.linspace(0, 1, n + 1):
        x, y = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
        b.box("Rail_post", (x - 0.04, y - 0.04, z), (x + 0.04, y + 0.04, z + 1.1), m.rail)
    for h in (0.5, 1.05):
        b.box("Rail", (min(x0, x1) - 0.03, min(y0, y1) - 0.03, z + h), (max(x0, x1) + 0.03, max(y0, y1) + 0.03, z + h + 0.06), m.rail)


def facade(b, m, rng):
    """Upstands at every deck edge, fins between them, brick plinth; open at the front entrance and exit."""
    sides = [((0, 0), (L, 0)), ((L, 0), (L, DP)), ((L, DP), (0, DP)), ((0, DP), (0, 0))]
    for (ax, ay), (cx, cy) in sides:
        horiz = ay == cy
        n = math.dist((ax, ay), (cx, cy))
        dx, dy = (cx - ax) / n, (cy - ay) / n
        ox, oy = dy * 0.25, -dx * 0.25                        # outward offset of the fins
        for i, z in enumerate(LEVELS):
            up = 1.1 if i > 0 else 0.0                       # upstand above each deck (the roof deck too)
            lo = (min(ax, cx) - (0.25 if not horiz else 0), min(ay, cy) - (0.25 if horiz else 0))
            hi = (max(ax, cx) + (0.25 if not horiz else 0), max(ay, cy) + (0.25 if horiz else 0))
            if i > 0:
                b.box("Upstand", (lo[0], lo[1], z - SLAB - 0.2), (hi[0], hi[1], z + up), m.concrete)
        for t in np.arange(0.3, n, 0.6):                     # fins from the first deck to the roof upstand
            x, y = ax + dx * t + ox, ay + dy * t + oy
            if ay == 0 and cy == 0 and (ST[0] - 0.3 < x < ST[1] + 0.3):
                continue                                      # the stair tower stands there
            z0 = LEVELS[1] - SLAB - 0.2 if not (ay == 0 and cy == 0) else 4.0
            if ay == 0 and cy == 0 and x < 12.0:
                z0 = 4.0
            w = 0.05 if horiz else 0.18
            h = 0.18 if horiz else 0.05
            b.box("Fin", (x - w, y - h, z0), (x + w, y + h, LEVELS[-1] + 0.9), m.fin)
        # ground floor: brick plinth wall with openings (entrance on the front, west part)
        if ay == 0 and cy == 0:
            b.box("Plinth", (12.0, -0.3, 0.0), (ST[0], 0.0, 1.0), m.brick)
            b.box("Fascia", (0.0, -0.4, 3.0 - SLAB - 0.5), (ST[0], 0.0, 3.0 - SLAB), m.concrete)
        else:
            lo = (min(ax, cx) - (0.3 if not horiz else 0), min(ay, cy) - (0.3 if horiz else 0))
            hi = (max(ax, cx) + (0.3 if not horiz else 0), max(ay, cy) + (0.3 if horiz else 0))
            b.box("Plinth", (lo[0], lo[1], 0.0), (hi[0], hi[1], 1.0), m.brick)


def entrance(b, m):
    """In and out at the front (west lanes): islands, height bar, canopy, signs (barriers and ticket machine: props())."""
    for k, (x0, x1) in enumerate(((1.0, 4.6), (5.6, 9.2))):
        xc = (x0 + x1) / 2
        b.box("Island", (x1, 2.0, 0.0), (x1 + 1.0, 6.0, 0.15), m.concrete)
        # height bar hung from the canopy on two chains: a striped steel tube (no posts on the pavement)
        top, h, n = 3.0 - SLAB - 0.2, 2.15, 6
        for j in range(n):
            xa = x0 + (x1 - x0) * j / n
            xb = x0 + (x1 - x0) * (j + 1) / n
            cyl(b, "Height_bar", (xa + xb) / 2, -2.0, h - (xb - xa) / 2, h + (xb - xa) / 2, 0.055,
                m.yellow if j % 2 == 0 else m.black, axis="X")
        for x in (x0 + 0.3, x1 - 0.3):
            cyl(b, "Height_chain", x, -2.0, h + 0.05, top, 0.012, m.steel, segs=8)
        b.box("Sign_in" if k == 0 else "Sign_out", (xc - 0.6, -0.42, 2.4), (xc + 0.6, -0.32, 2.65),
              m.blue if k == 0 else m.red)
    b.box("Canopy", (0.5, -2.5, 3.0 - SLAB - 0.2), (12.0, 0.0, 3.0 - SLAB), m.concrete)
    for x in (2.8, 7.4, 11.0):                     # tube fittings for the entrance lights (export: canopy spots)
        b.box("Lamp", (x - 0.6, -1.28, 3.0 - SLAB - 0.28), (x + 0.6, -1.12, 3.0 - SLAB - 0.2), m.lamp)
    # driveway: from the road (ROAD) up to the floor over the pavement in front of both lanes
    b.prism("Driveway", F(9.9, 0.0, 0.0, 1.0), [(-3.5, ROAD - 0.03), (0.0, ROAD - 0.03), (0.0, 0.0), (-3.5, ROAD)], 0.0, 9.4,
            m.deck)


def stair(b, m):
    """Glazed stair and lift tower at the front-east corner, up past the roof deck, with the P sign."""
    x0, x1, y0, y1 = ST
    top = LEVELS[-1] + 3.4
    for x in np.arange(x0, x1 + 0.01, 1.6):
        b.box("Mullion", (x - 0.05, y0 - 0.05, 0.0), (x + 0.05, y0 + 0.05, top), m.fin)
    for z in LEVELS + [top - 0.3]:
        b.box("Transom", (x0, y0 - 0.06, z - 0.05), (x1, y0 + 0.06, z + 0.05), m.fin)
    b.box("Glass", (x0, y0 + 0.02, 0.0), (x1, y0 + 0.04, top - 0.3), m.glass)
    b.box("Inside", (x0 + 0.2, y0 + 3.0, 0.0), (x1 - 0.2, y0 + 3.1, top - 0.3), m.room)
    for x in (x0, x1):
        b.box("Stair_wall", (x - 0.15, y0, 0.0), (x + 0.15, y1, top), m.concrete)
    b.box("Stair_back", (x0, y1 - 0.3, 0.0), (x1, y1, top), m.concrete)
    b.box("Stair_roof", (x0 - 0.3, y0 - 0.3, top), (x1 + 0.3, y1 + 0.3, top + 0.3), m.concrete)
    for i, z in enumerate(LEVELS[:-1]):                     # flights seen through the glass
        for s in range(18):
            zz = z + s * 3.0 / 18
            yy = y0 + 1.0 + s * 0.28 if i % 2 == 0 else y0 + 6.0 - s * 0.28
            b.box("Step", (x0 + 0.3, yy, zz), (x0 + 1.5, yy + 0.3, zz + 3.0 / 18), m.concrete)
    b.box("Door", (x1 - 2.2, y0 - 0.08, 0.0), (x1 - 0.9, y0 - 0.02, 2.3), m.steel)
    b.box("Lift_doors", (x1 - 3.4, y1 - 0.35, 0.0), (x1 - 2.4, y1 - 0.3, 2.2), m.steel)
    # P sign: a blue box sign on two posts over the roof, and a smaller one on the front
    xc = (x0 + x1) / 2
    b.box("P_sign", (xc - 1.6, y0 - 0.4, top + 0.6), (xc + 1.6, y0 + 0.2, top + 3.8), m.blue)
    b.box("P_stem", (xc - 0.65, y0 - 0.43, top + 1.1), (xc - 0.25, y0 - 0.4, top + 3.3), m.white)
    b.box("P_bow", (xc - 0.25, y0 - 0.43, top + 2.9), (xc + 0.55, y0 - 0.4, top + 3.3), m.white)
    b.box("P_bow", (xc - 0.25, y0 - 0.43, top + 2.1), (xc + 0.55, y0 - 0.4, top + 2.5), m.white)
    b.box("P_bow", (xc + 0.35, y0 - 0.43, top + 2.5), (xc + 0.75, y0 - 0.4, top + 2.9), m.white)
    for x in (xc - 1.2, xc + 1.2):
        b.box("P_post", (x - 0.08, y0 - 0.15, top + 0.3), (x + 0.08, y0 + 0.01, top + 0.6), m.steel)


def lamps():
    """Spots of the ceiling tubes (Unreal point lights, every other tube: ~100 lights) and the roof lamp posts."""
    out = []
    for i in range(len(LEVELS) - 1):
        zc = LEVELS[i + 1] - SLAB - 0.3
        for a, lx in enumerate(np.arange(10.0, L, 7.5)):
            for c, ly in enumerate(np.arange(3.5, DP, 7.0)):
                if (a + c) % 2 == 0:
                    out.append((float(lx), float(ly), zc))
    return out


ARM = 2.9 * 1.4 / 3.125          # m from the barrier's axle to the joint in its arm (museum_props.ARM_JOINT)
ROOF_POSTS = [(x, y) for x in (12.0, 24.0, 36.0) for y in (8.0, 25.0, 45.0, 62.0)]


def props(pr):
    """Downloaded models (assets/props_ext): cameras, extinguishers, bins (Poly Haven CC0); barriers, ticket/pay
    machines, booth, cones (Sketchfab CC BY)."""
    top = len(LEVELS) - 1
    for i, z in enumerate(LEVELS[:-1]):
        zc = LEVELS[i + 1] - SLAB
        # cameras on the column faces under the ceiling, looking along the aisles (arm points along -y at yaw 0)
        for k, (cx, cy) in enumerate(((15.0, 14.0), (30.0, 42.0), (37.5, 63.0), (22.5, 28.0))):
            yaw = 0.0 if k % 2 == 0 else 180.0
            pr.put("camera_b", cx, cy - 0.25 if yaw == 0.0 else cy + 0.25, zc - 0.45, yaw)
        pr.put("blusser", L - 0.45, 31.4, z, 90.0)            # beside the hose cabinets
        pr.put("blusser", 0.45, 61.4, z, -90.0)
        pr.put("afvalbak", ST[0] - 1.0, ST[3] + 0.6, z, 0.0)  # by the stair tower
    for k, x in enumerate((2.8, 7.4)):                         # entrance and exit: a camera on the canopy edge
        pr.put("camera_a", x, -2.3, 3.0 - SLAB - 0.25, 180.0)
    pr.put("afvalbak", 11.0, -1.0, PAVE, 0.0)
    # Sketchfab CC BY: barrier on each island, arm across the lane (the model's arm points along -y: yaw -90 -> -x;
    # scaled to a 1.4 m cabinet the arm is 3.6 m and the cabinet sits 1.52 m from the bbox centre)
    for x0, x1 in ((1.0, 4.6), (5.6, 9.2)):
        pr.put("slagboom:kast", x1 + 0.5, 4.67, 0.15, -90.0, height=1.4)
        for part, d in (("arm", 0.0), ("knik", ARM)):          # the game lifts them (LabBarrier.cpp)
            pr.put(f"slagboom:{part}", x1 + 0.498 - d, 4.975, 1.244, -90.0, height=1.4)
    pr.put("automaat", 4.6 + 0.5, 3.3, 0.15, -90.0, height=1.5)   # ticket machine facing the entrance lane
    pr.put("hokje", 12.2, 3.2, 0.0, -90.0)                     # attendant booth, windows to the lanes (camera off)
    for x in (39.0, 40.4):                                    # pay machines against the stair tower
        pr.put("automaat", x, ST[3] + 0.55, 0.0, 180.0, height=1.5)
    for k, (x, y) in enumerate(((13.0, -1.6), (13.1, -0.9), (13.0, -0.2))):   # cones beside the exit, clear of the bend of its kerb
        pr.put("pion", x, y, PAVE, 20.0 * k)


def build(coll, mats, rng):
    m = M(mats)
    b = B(coll)
    for i in range(len(LEVELS)):
        deck(b, m, i, rng)
    for k in range(len(LEVELS) - 1):
        ramp(b, m, k)
    facade(b, m, rng)
    entrance(b, m)
    stair(b, m)
    pr = ext_props.Props(coll)
    props(pr)
    sp = street_props.materials()
    for k, (x, y) in enumerate(ROOF_POSTS):           # the city's own lamp post (the streets have the same)
        b.objs += street_props.lamp_post(f"Roof_lamp{k}", (x, y, LEVELS[-1]), sp, coll)
    return b, m, pr


def context(coll):
    asf = bs.lib("asfalt", "Ctx_asfalt", dirt=0.3, wear=0.3)
    tiles = bs.lib("stoeptegels", "Ctx_stoep", dirt=0.4, wear=0.3)
    grey = bs.simple("Ctx_grey", (0.30, 0.22, 0.18), 0.85)
    out = [bs.slab("Ctx_road", (-200, -200, ROAD - 0.03), (260, 250, ROAD), asf, coll=coll),
           bs.slab("Ctx_pave", (-3.0, -3.5, ROAD), (L + 3.0, DP + 3.0, PAVE), tiles, coll=coll)]
    for lo, hi in (((-50, 5, 0), (-12, 65, 18)), ((L + 12, -5, 0), (L + 50, 65, 16)), ((-10, -70, 0), (60, -36, 17))):   # -36: camera "straat" stands at y -30
        out.append(bs.slab("Ctx_block", lo, hi, grey, coll=coll))
    return out


def export(b, pr):
    """One Nanite mesh in the CITY frame of assets/city/stadsplan_v2.json -> unreal/export/parkeergarage/."""
    sys.path.insert(0, str(ROOT / "tools" / "street"))
    import export_ue
    plan = json.loads((ROOT / "assets" / "city" / "stadsplan_v2.json").read_text(encoding="utf-8"))
    poly = next(p["poly"] for p in plan["buildings"] if p["id"] == "parkeergarage")
    fl, fr = Vector((*poly[1], FLOOR_Z)), Vector((*poly[2], FLOOR_Z))
    theta = math.atan2(fr.y - fl.y, fr.x - fl.x)
    to_city = Matrix.Translation(fl) @ Matrix.Rotation(theta, 4, "Z")
    assert abs((fr - fl).length - L) < 0.1, "plan front differs from the model"
    assert abs((Vector((*poly[0], FLOOR_Z)) - fl).length - DP) < 0.1, "plan depth differs from the model"
    objs = [o for o in b.objs if o.type == "MESH" and o.name in bpy.data.objects]
    out = ROOT / "unreal" / "export" / "parkeergarage"
    out.mkdir(parents=True, exist_ok=True)
    real = export_ue.realize_all({"parkeergarage": objs})
    real["parkeergarage"] = [(me, to_city @ mw) for me, mw in real["parkeergarage"]]
    used = sorted({mt.name for me, _ in real["parkeergarage"] for mt in me.materials if mt})
    city = lambda p: [round(v, 3) for v in (to_city @ Vector(p))[:3]]   # noqa: E731
    # tubes: 6000 lm 5000 K each (with every other one placed), the roof posts at their head (4.5 m)
    canopy = [(x, -1.2, 3.0 - SLAB - 0.35) for x in (2.8, 7.4, 11.0)]     # entrance lights under the canopy:
    # the ground floor was black from the sunny street (-game 09-12); real garages light their entrance
    spots = lamps() + [(x, y, LEVELS[-1] + 4.5) for x, y in ROOF_POSTS] + canopy
    put = pr.to_json(to_city, theta)
    arms = [p for p in put if p["name"] in ("slagboom_arm", "slagboom_knik")]
    info = dict(yaw_deg=math.degrees(theta), lamps=[city(p) for p in spots], lamp_lm=6000.0, lamp_k=5000.0,
                lamp_label="Parkeergarage_Lamp", props=[p for p in put if p not in arms], triangles={},
                barriers=[dict(p, joint=ARM) for p in arms if p["name"] == "slagboom_arm"],
                materials={n: export_ue.material_info(bpy.data.materials[n]) for n in used})
    assert len(used) <= 60, f"{len(used)} material slots (Nanite: at most 64)"
    info["triangles"]["parkeergarage"] = export_ue.export_group("parkeergarage", real["parkeergarage"], out,
                                                                {n: n for n in used})
    # inside it is lit by the tubes: a fixed exposure like a lamp-lit room (EV 9.5 as the museum's staff entrance);
    # the open roof deck stays outside the zone and keeps the street's daylight exposure
    zt = LEVELS[-1] - SLAB
    info["exposure_rooms"] = [dict(name="binnen", centre=city((L / 2, DP / 2, zt / 2)), size=[L, DP, zt], ev100=8.0, ev100_min=4.0)]   # by night the lamps burn 14x lower and this goes down with them (LabHeist.cpp).  7.5: at 9.5 the deck was near black in -game (07-12)
    pr.for_unreal(out)
    (out / "parkeergarage.json").write_text(json.dumps(info, indent=1, default=str), encoding="utf-8")
    print(f"[parkeergarage] export: {info['triangles']} triangles, {len(used)} materials", flush=True)


def main():
    a = parse()
    sc = st.setup(argparse.Namespace(samples=a.samples))
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    mats = gevel.materials()
    b, m, pr = build(sc.collection, mats, random.Random(1974))
    print(f"[parkeergarage] {len(b.objs)} parts", flush=True)
    if a.export:
        export(b, pr)
    context(sc.collection)
    for p in lamps():                                   # the tubes for the Blender renders (Unreal: point lights)
        bpy.ops.object.light_add(type="AREA", location=p)
        li = bpy.context.object
        li.data.shape, li.data.size, li.data.size_y = "RECTANGLE", 1.2, 0.16
        li.data.energy, li.data.color = 60.0, (0.95, 0.97, 1.0)
    nrng = np.random.default_rng(7)
    resx, resy = (int(v) for v in a.res.split("x"))
    sc.render.resolution_x, sc.render.resolution_y = resx, resy
    meta = dict(building="parkeergarage", size=[L, DP], levels=LEVELS)
    cams = {
        "straat": ((22.0, -30.0, 1.7), (22.0, 10.0, 8.0), 22),
        "inrit": ((4.0, -9.0, 1.5), (4.0, 10.0, 1.5), 22),
        "dek": ((30.0, 4.0, 4.7), (20.0, 40.0, 4.0), 18),
        "helling": ((6.4, 12.0, 1.5), (2.8, 40.0, 2.5), 20),
        "dak": ((40.0, 66.0, 13.7), (10.0, 10.0, 12.0), 20),
        "lucht": ((-50.0, -60.0, 60.0), (22.0, 35.0, 6.0), 35),
        "camera": ((17.0, 11.0, 4.8), (15.0, 13.6, 5.2), 30),      # a camera and an extinguisher on deck 1
        "oprit": ((-4.0, -9.0, 1.6), (6.0, 0.0, 0.6), 24),          # driveway, height bar, cones from the street side
        "slagboom": ((2.0, -5.0, 1.6), (9.0, 4.5, 1.0), 24),        # barriers, ticket machine, booth
        "betalen": ((34.0, 16.0, 1.6), (39.5, 8.5, 1.0), 24),       # pay machines at the stair tower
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
    main()
