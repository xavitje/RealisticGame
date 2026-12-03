"""Stad stap 3, eerste echte gebouw: de basis van de crew. Een gewoon grachtenpand in een rij buren, van buiten gemaakt
met dezelfde generator als de buren (tools/facade/gevel.py), maar van binnen helemaal te betreden (Rafi 30-11: "van buiten
gewoon als de rest van de straat, niet raar voor de politie").

Run: blender -b --factory-startup -P tools/buildings/basis.py -- [--samples 128] [--res 1920x1080] [--cams all]
         [--out renders/stad/basis] [--save]
Writes OUT/<cam>.png (+ .json) and, with --save, assets/buildings/basis.blend.

Layout (local m, as niveau 5: houses along x, front facade in y = 0 facing -y = the canal, which in the city looks north
across the Keizersgracht at the museum). The base is 7.0 m wide and 12 m deep, a trapgevel (stepped gable) house:
  kelder  -1.90  werkplaats (workbench, tool wall, shelves), light from the souterrain windows in the front
  bg       0.60  woonkamer at the front, keuken at the back with the door to the garden
  1e       3.75  planbordkamer at the front (looks at the museum), bathroom in the middle, sleeping room at the back
  2e       6.95  two sleeping rooms
  3e      10.00  sleeping room at the front, storage (gear) at the back
  zolder  12.90  under the roof, the gable windows look out over the canal: the lookout
One stair core in the middle (scissor stairs, 1.05 m wide flights, ~0.19 m risers) so a game character fits; a garden
10 m deep with brick walls and a gate to the back alley (a second way out).
"""
import argparse
import math
import pathlib
import random
import sys

import bpy
import numpy as np
from mathutils import Vector

ROOT = pathlib.Path(__file__).resolve().parents[2]
for sub in ("facade", "room", "lookdev", "materials", "aging"):
    sys.path.insert(0, str(ROOT / "tools" / sub))
import build_shed as bs  # noqa: E402
import build_street as st  # noqa: E402
import gevel  # noqa: E402
import street_props  # noqa: E402

W, D = 7.0, gevel.DEPTH          # width, depth of the house
FLOORS = [3.75, 3.2, 3.05, 2.9]  # storey heights, ground first (the ground storey includes the 0.6 m plinth)
LEVEL = [-1.9, gevel.PLINTH] + [sum(FLOORS[:i]) for i in range(1, len(FLOORS) + 1)]   # kelder, bg, 1e, 2e, 3e, zolder
SLAB = 0.25                      # floor thickness (beams + boards)
IN0, IN1 = 0.12, W - 0.12        # inside faces of the party walls
Y0, Y1 = gevel.WALL, D - 0.3     # inside faces of front and back wall
# stair core: two flights side by side (column A, column B) between y 5.6 and 8.0, walls around it
CA, CB = (2.40, 3.45), (3.55, 4.60)
SY0, SY1 = 5.6, 8.0
GARDEN = 10.0


def parse():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--samples", type=int, default=128)
    ap.add_argument("--res", default="1920x1080")
    ap.add_argument("--cams", default="all")
    ap.add_argument("--out", default=str(ROOT / "renders" / "stad" / "basis"))
    ap.add_argument("--look", default="AgX - Medium High Contrast")
    ap.add_argument("--save", action="store_true")
    ap.add_argument("--export", action="store_true", help="also write unreal/export/basis/ (use --cams none to skip renders)")
    return ap.parse_args(argv)


def spec():
    """The base: a random trapgevel spec from the generator, with the floors and width of the plan (no shop window)."""
    s = gevel.random_spec(random.Random(1673), gable="trap")
    s.update(width=W, floors=FLOORS, bays=3, shop=False, door_side=0, hollow=True, chimney=True)
    s["win_w"] = min(s["win_w"], math.floor((W - 4 * gevel.PIER_MIN) / 3 * 100) / 100)
    gevel.check_spec(s)
    return s


class M:
    """Inside materials (made once)."""
    def __init__(self):
        self.plaster = bs.lib("stucwerk", "In_plaster", color=(0.86, 0.85, 0.81), dirt=0.15, wear=0.05)
        self.boards = bs.lib("hout_kaal", "In_boards", dirt=0.25, wear=0.4)
        self.beam = bs.lib("hout_geverfd", "In_beam", color=(0.16, 0.10, 0.06), wear=0.3, dirt=0.3, paint=1.0)
        self.stair = bs.lib("hout_geverfd", "In_stair", color=(0.20, 0.13, 0.08), wear=0.6, dirt=0.3, paint=1.0)
        self.concrete = bs.lib("beton", "In_concrete", dirt=0.5, wear=0.3)
        self.brick = bs.lib("baksteen", "In_brick", color=(0.62, 0.45, 0.40), dirt=0.5, wear=0.3)
        self.tiles = bs.lib("stoeptegels", "Garden_tiles", dirt=0.4, wear=0.3)
        self.grass = bs.simple("Garden_grass", (0.05, 0.11, 0.025), 0.9, noise=0.4, scale=3.0)
        self.fabric = bs.simple("In_sofa", (0.10, 0.12, 0.14), 0.95, noise=0.15, scale=60.0)
        self.wood = bs.lib("hout_geverfd", "In_wood", color=(0.42, 0.28, 0.16), wear=0.4, dirt=0.2, paint=0.3)
        self.white = bs.simple("In_white", (0.80, 0.80, 0.78), 0.35)
        self.steel = bs.simple("In_steel", (0.55, 0.56, 0.58), 0.35, metallic=1.0, noise=0.1)
        self.black = bs.simple("In_black", (0.02, 0.02, 0.02), 0.5)
        self.cork = bs.simple("In_cork", (0.42, 0.28, 0.15), 0.9, noise=0.4, scale=120.0)
        self.paper = bs.simple("In_paper", (0.85, 0.84, 0.78), 0.9)
        self.red = bs.simple("In_red", (0.55, 0.05, 0.03), 0.6)
        self.bed = bs.simple("In_bed", (0.70, 0.68, 0.62), 0.95, noise=0.2, scale=30.0)
        self.rug = bs.simple("In_rug", (0.30, 0.10, 0.06), 0.95, noise=0.5, scale=25.0)
        self.green = bs.simple("In_green", (0.08, 0.14, 0.08), 0.8)


def box(name, lo, hi, mat, coll, bevel=0.0):
    return bs.slab(name, lo, hi, mat, coll=coll, bevel=bevel)


def wall_x(name, x0, x1, y, z0, z1, mat, coll, doors=(), t=0.1):
    """Partition wall along x at y, with door gaps [(xa, xb)] 2.1 m high."""
    out, xs = [], [x0]
    for a, b in doors:
        xs += [a, b]
    xs.append(x1)
    for a, b in zip(xs[::2], xs[1::2]):
        if b - a > 0.01:
            out.append(box(f"{name}_{len(out)}", (a, y - t / 2, z0), (b, y + t / 2, z1), mat, coll))
    for a, b in doors:
        out.append(box(f"{name}_lintel{len(out)}", (a, y - t / 2, z0 + 2.1), (b, y + t / 2, z1), mat, coll))
    return out


def flight(name, col, ys, ye, z0, z1, mat, coll):
    """Straight stair in a column from (ys, z0) to (ye, z1): solid steps, risers ~0.19 m."""
    n = math.ceil((z1 - z0) / 0.19)
    rise, run = (z1 - z0) / n, (ye - ys) / n
    out = []
    for k in range(n):
        a, b = ys + run * k, ys + run * (k + 1)
        out.append(box(f"{name}_{k}", (col[0], min(a, b), z0), (col[1], max(a, b), z0 + rise * (k + 1)), mat, coll,
                       bevel=0.01))
    return out


def floor(name, ox, z, hole, m, coll):
    """Floor slab at level z (top) with the stair hole [x0, x1] (house x), boards on top, beams underneath every 0.6 m
    (old canal-house ceiling)."""
    a0, a1 = ox + IN0, ox + IN1
    out = [box(name + "_front", (a0, Y0, z - SLAB), (a1, SY0, z), m.boards, coll),
           box(name + "_back", (a0, SY1, z - SLAB), (a1, Y1, z), m.boards, coll),
           box(name + "_l", (a0, SY0, z - SLAB), (ox + hole[0], SY1, z), m.boards, coll),
           box(name + "_r", (ox + hole[1], SY0, z - SLAB), (a1, SY1, z), m.boards, coll)]
    y = Y0 + 0.4
    while y < Y1 - 0.2:
        if not (SY0 - 0.15 < y < SY1 + 0.15):    # no beam through the stair hole (trimmers at its ends)
            out.append(box(f"{name}_beam{len(out)}", (a0, y - 0.06, z - SLAB - 0.18), (a1, y + 0.06, z - SLAB),
                           m.beam, coll))
        y += 0.6
    for yt in (SY0 - 0.06, SY1 + 0.06):
        out.append(box(f"{name}_trim{yt}", (a0, yt - 0.06, z - SLAB - 0.18), (a1, yt + 0.06, z - SLAB), m.beam, coll))
    return out


def lamp(name, x, y, z, coll, watts=60.0):
    li = bpy.data.objects.new(name, bpy.data.lights.new(name, "POINT"))
    coll.objects.link(li)
    li.location = (x, y, z)
    li.data.energy, li.data.shadow_soft_size = watts, 0.08
    li.data.color = bs.blackbody_rgb(2700.0)
    return li


def shell(ox, m, mats, coll):
    """Everything inside the facade: kelder walls, floors, stairs, partitions, back wall, garden."""
    o = []

    def b(name, lo, hi, mat, bevel=0.0):
        o.append(box(name, (ox + lo[0], lo[1], lo[2]), (ox + hi[0], hi[1], hi[2]), mat, coll, bevel))
        return o[-1]

    # kelder: front wall under the quay, party walls below the facade generator's (which start at 0), floor
    b("Kelder_front", (0, 0, LEVEL[0] - SLAB), (W, Y0, 0.0), m.brick)
    for k, (a, c) in enumerate(((0, IN0), (IN1, W))):
        b(f"Kelder_side{k}", (a, 0, LEVEL[0] - SLAB), (c, D, 0.0), m.brick)
    b("Kelder_floor", (IN0, Y0, LEVEL[0] - SLAB), (IN1, Y1, LEVEL[0]), m.concrete)
    # floors with the hole of the flight that arrives there: flight L runs in column A (+y) for even L, B (-y) for odd
    for L in range(1, len(LEVEL)):
        hole = CA if (L - 1) % 2 == 0 else CB
        o += floor(f"Floor{L}", ox, LEVEL[L], hole, m, coll)
    for L in range(len(LEVEL) - 1):
        col = CA if L % 2 == 0 else CB
        ys, ye = (SY0, SY1) if L % 2 == 0 else (SY1, SY0)
        o += flight(f"Stair{L}", (ox + col[0], ox + col[1]), ys, ye, LEVEL[L], LEVEL[L + 1], m.stair, coll)
    # stair core walls (bg .. 3e), the divider between the flights, partitions at y 5.5 and 8.1 with doors
    for L in range(1, len(LEVEL) - 1):
        z0, z1 = LEVEL[L], LEVEL[L + 1] - SLAB
        b(f"Core_l{L}", (CA[0] - 0.1, 5.5, z0), (CA[0], 8.1, z1), m.plaster)
        b(f"Core_r{L}", (CB[1], 5.5, z0), (CB[1] + 0.1, 8.1, z1), m.plaster)
        b(f"Core_div{L}", (CA[1], SY0, z0), (CB[0], SY1, z1), m.plaster)
        for y, doors in ((5.5, ()), (8.1, ((1.0, 1.9), (5.1, 6.0)))):
            for x in wall_x(f"Part{L}_{y}", ox + IN0, ox + CA[0] - 0.1, y, z0, z1, m.plaster, coll,
                            [(ox + a, ox + c) for a, c in doors if c < CA[0]]):
                o.append(x)
            for x in wall_x(f"Part{L}_{y}r", ox + CB[1] + 0.1, ox + IN1, y, z0, z1, m.plaster, coll,
                            [(ox + a, ox + c) for a, c in doors if a > CB[1]]):
                o.append(x)
    # kelder and zolder: a railing round the hole instead of walls
    zt = LEVEL[-1]
    b("Rail_zolder_l", (CA[0] - 0.04, SY0, zt), (CA[0], SY1, zt + 1.0), m.stair)
    b("Rail_zolder_r", (CA[1], SY0, zt), (CA[1] + 0.04, SY1, zt + 1.0), m.stair)
    b("Rail_zolder_end", (CA[0], SY0 - 0.04, zt), (CA[1], SY0, zt + 1.0), m.stair)
    # roof boarding (dakbeschot) under the tiles: from the attic you see boards, not the backs of the tiles
    Hb0 = sum(FLOORS)
    ridge0 = gevel.gable_outline(dict(spec_cache, gable="trap"))[1]
    o.append(gevel.saddle_roof("Roof_boards", ox + 0.02, W - 0.04, Hb0 - 0.08, ridge0, m.boards, coll, y0=Y0, depth=Y1))
    # back wall with its gable, windows, the garden door (kitchen) and the attic window
    pts, ridge, _ = gevel.gable_outline(dict(spec_cache, gable="trap"))
    Hb = sum(FLOORS)
    outline = [(0, LEVEL[0] - SLAB), (W, LEVEL[0] - SLAB), (W, Hb), (W / 2, Hb + ridge), (0, Hb)]
    holes = [(5.0, LEVEL[1], 6.0, LEVEL[1] + 2.25), (0.9, LEVEL[1] + 0.95, 2.0, LEVEL[1] + 2.45)]
    for L in range(2, len(LEVEL) - 1):
        top = min(LEVEL[L] + 2.45, LEVEL[L + 1] - SLAB - 0.25)
        holes += [(0.9, LEVEL[L] + 0.85, 2.0, top), (5.0, LEVEL[L] + 0.85, 6.1, top)]
    holes.append((3.0, Hb + 0.7, 4.0, Hb + 1.9))
    o.append(gevel.outline_wall("Back_wall", outline, m.brick, coll, ox, y0=Y1, cutters=holes))
    for k, (a, z0, c, z1) in enumerate(holes):
        o += gevel.frame_ring(f"Back_kozijn{k}", ox, a, z0, c, z1, Y1 + 0.12, Y1 + 0.20, 0.07, mats["frame_back"], coll)
        o.append(gevel.pane(f"Back_glass{k}", ox, a + 0.07, z0 + 0.07, c - 0.07, z1 - 0.07, Y1 + 0.16, mats["glass"], coll))
    for k in range(3):     # steps down from the garden door to the terrace
        b(f"Back_step{k}", (4.9, D + 0.30 * k, -0.2), (6.1, D + 0.30 * (k + 1), LEVEL[1] - 0.2 * (k + 1)), mats["blue"])
    # garden: terrace, lawn, walls with a gate to the alley, a shed
    b("Garden_terrace", (0, D, -0.2), (W, D + 3.0, 0.0), m.tiles)
    b("Garden_lawn", (0, D + 3.0, -0.2), (W, D + GARDEN, -0.02), m.grass)
    for k, (a, c) in enumerate(((-0.11, 0.11), (W - 0.11, W + 0.11))):
        b(f"Garden_wall{k}", (a, D, 0.0), (c, D + GARDEN, 2.0), m.brick)
    b("Garden_back_l", (-0.11, D + GARDEN, 0.0), (4.8, D + GARDEN + 0.22, 2.0), m.brick)
    b("Garden_back_r", (5.9, D + GARDEN, 0.0), (W + 0.11, D + GARDEN + 0.22, 2.0), m.brick)
    b("Garden_gate", (4.8, D + GARDEN + 0.06, 0.0), (5.9, D + GARDEN + 0.12, 1.95), mats["door_back"])
    b("Shed", (0.15, D + GARDEN - 2.2, 0.0), (2.6, D + GARDEN - 0.05, 2.1), m.wood)
    b("Shed_roof", (0.05, D + GARDEN - 2.35, 2.1), (2.75, D + GARDEN, 2.2), m.black)
    b("Alley", (-30, D + GARDEN + 0.22, -0.2), (W + 30, D + GARDEN + 3.2, 0.0), m.tiles)
    return o


def furnish(ox, m, coll):
    """Rooms: just enough furniture to read what each room is for (game props come later)."""
    o = []

    def b(name, lo, hi, mat, bevel=0.01):
        o.append(box(name, (ox + lo[0], lo[1], lo[2]), (ox + hi[0], hi[1], hi[2]), mat, coll, bevel))

    k, g, e1, e2, e3, z = LEVEL
    # kelder: werkplaats
    b("Bench", (IN0, 1.0, k), (IN0 + 0.75, 4.6, k + 0.9), m.wood)
    b("Bench_top", (IN0, 0.95, k + 0.9), (IN0 + 0.8, 4.65, k + 0.95), m.wood)
    b("Toolwall", (IN0, 1.0, k + 1.1), (IN0 + 0.03, 4.6, k + 2.1), m.cork)
    for i in range(4):
        b(f"Shelf{i}", (IN1 - 0.45, 1.0, k + 0.4 + 0.5 * i), (IN1, 5.0, k + 0.43 + 0.5 * i), m.steel)
    b("Crate1", (4.8, 9.0, k), (5.6, 9.6, k + 0.5), m.wood)
    b("Crate2", (5.7, 9.1, k), (6.5, 9.7, k + 0.5), m.wood)
    # bg: woonkamer
    b("Rug", (2.2, 1.2, g), (5.6, 4.4, g + 0.01), m.rug, 0.0)
    b("Sofa", (5.6, 1.4, g), (6.6, 4.2, g + 0.45), m.fabric)
    b("Sofa_back", (6.4, 1.4, g + 0.45), (6.6, 4.2, g + 0.85), m.fabric)
    b("Coffeetable", (3.6, 2.2, g), (4.8, 3.4, g + 0.42), m.wood)
    b("TVcabinet", (IN0, 1.6, g), (IN0 + 0.45, 3.8, g + 0.5), m.black)
    b("TV", (IN0 + 0.15, 1.9, g + 0.6), (IN0 + 0.2, 3.5, g + 1.45), m.black)
    # bg: keuken
    b("Counter", (IN0, 9.0, g), (IN0 + 0.62, Y1, g + 0.9), m.white)
    b("Counter_top", (IN0, 9.0, g + 0.9), (IN0 + 0.65, Y1, g + 0.94), m.black)
    b("Fridge", (IN0, 8.3, g), (IN0 + 0.65, 8.95, g + 1.85), m.steel)
    b("Table", (3.0, 9.4, g + 0.72), (4.6, 10.6, g + 0.76), m.wood)
    for i, (x, y) in enumerate(((3.1, 9.4), (4.1, 9.4), (3.1, 10.2), (4.1, 10.2))):
        b(f"Chair{i}", (x, y, g), (x + 0.4, y + 0.4, g + 0.46), m.wood)
    # 1e: planbordkamer, the board on the right party wall, a map table, a lamp over it
    b("Board", (IN1 - 0.04, 0.9, e1 + 0.9), (IN1, 4.9, e1 + 2.3), m.cork)
    rng = random.Random(4)
    for i in range(14):
        y, zz = rng.uniform(1.0, 4.5), rng.uniform(e1 + 1.0, e1 + 2.1)
        b(f"Note{i}", (IN1 - 0.05, y, zz), (IN1 - 0.04, y + rng.uniform(0.2, 0.35), zz + rng.uniform(0.15, 0.28)),
          m.red if i % 5 == 0 else m.paper, 0.0)
    b("Maptable", (2.2, 1.6, e1 + 0.75), (4.6, 3.6, e1 + 0.80), m.wood)
    b("Map", (2.4, 1.8, e1 + 0.80), (4.4, 3.4, e1 + 0.805), m.paper, 0.0)
    for i, (x, y) in enumerate(((1.7, 2.3), (4.7, 2.3), (3.2, 3.8))):
        b(f"Pchair{i}", (x, y, e1), (x + 0.42, y + 0.42, e1 + 0.46), m.black)
    # 1e middle: bathroom
    b("Bath", (IN0, 5.7, e1), (IN0 + 0.75, 7.6, e1 + 0.55), m.white)
    # beds: back of 1e, 2e front + back, 3e front
    for nm, lv, y0 in (("Bed1", e1, 9.0), ("Bed2", e2, 1.4), ("Bed3", e2, 9.0), ("Bed4", e3, 1.4)):
        b(nm, (4.9, y0, lv), (6.5, y0 + 2.1, lv + 0.5), m.bed)
        b(nm + "_head", (4.9, y0 + 2.05, lv), (6.5, y0 + 2.12, lv + 1.0), m.wood)
    # 3e back: storage for the gear
    for i in range(3):
        b(f"Locker{i}", (IN0, 8.6 + 0.9 * i, e3), (IN0 + 0.6, 9.4 + 0.9 * i, e3 + 1.9), m.green)
    # zolder: the lookout at the gable windows (chair, a telescope on a tripod), a mattress
    b("Lookchair", (3.0, 1.2, z), (3.6, 1.8, z + 0.45), m.black)
    b("Scope", (3.25, 0.65, z + 1.15), (3.35, 1.15, z + 1.25), m.black)
    b("Scope_leg", (3.28, 0.85, z), (3.32, 0.89, z + 1.15), m.steel)
    b("Mattress", (4.3, 8.6, z), (5.7, 10.6, z + 0.2), m.bed)
    for nm, x, y, lv in (("L_kelder", 3.5, 3.0, k), ("L_kelder2", 3.5, 10.0, k), ("L_woon", 3.5, 2.8, g),
                         ("L_keuken", 3.5, 10.0, g), ("L_plan", 3.4, 2.6, e1), ("L_bed1", 3.5, 10.0, e1),
                         ("L_bed2", 3.5, 2.8, e2), ("L_bed3", 3.5, 10.0, e2), ("L_bed4", 3.5, 2.8, e3),
                         ("L_store", 3.5, 10.0, e3), ("L_zolder", 3.5, 6.0, z)):
        top = LEVEL[LEVEL.index(lv) + 1] - SLAB - 0.5 if lv != z else z + 2.4
        lamp(nm, ox + x, y, top, coll)
    return o


def garden(ox, m, coll):
    """The garden lived in: a terrace table, a bench against the wall, planters, a wheelie bin, a bike by the gate."""
    o = []

    def b(name, lo, hi, mat, bevel=0.01):
        o.append(box(name, (ox + lo[0], lo[1], lo[2]), (ox + hi[0], hi[1], hi[2]), mat, coll, bevel))

    b("G_table", (2.2, D + 0.9, 0.72), (3.6, D + 1.9, 0.76), m.wood)
    b("G_table_leg", (2.85, D + 1.35, 0.0), (2.95, D + 1.45, 0.72), m.black)
    for i, x in enumerate((2.0, 3.4)):
        b(f"G_chair{i}", (x, D + 2.0, 0.0), (x + 0.45, D + 2.45, 0.45), m.black)
    b("G_bench", (W - 0.6, D + 4.0, 0.0), (W - 0.15, D + 6.0, 0.45), m.wood)
    for i, y in enumerate((D + 3.3, D + 6.6, D + 8.0)):
        b(f"G_planter{i}", (0.15, y, 0.0), (0.75, y + 1.0, 0.5), m.brick)
        b(f"G_plants{i}", (0.2, y + 0.05, 0.5), (0.7, y + 0.95, 0.95), m.green, 0.08)
    b("G_bin", (W - 0.8, D + GARDEN - 0.75, 0.0), (W - 0.2, D + GARDEN - 0.1, 1.05), m.green, 0.02)
    sp_m = street_props.materials()
    o += street_props.bike("G_bike", (ox + 4.3, D + GARDEN - 0.45, 0.0), math.radians(180), 8.0, (0.05, 0.10, 0.20),
                           sp_m, coll, random.Random(3))
    return o


def export(a, house, inside, ox):
    """The base (facade + inside + garden) as one Nanite mesh in the CITY frame of assets/city/stadsplan_v2.json, and the
    front door leaf as its own mesh with its origin on the hinge (so the game can swing it). Writes unreal/export/basis/."""
    sys.path.insert(0, str(ROOT / "tools" / "street"))
    import json
    import export_ue
    from mathutils import Matrix
    plan = json.loads((ROOT / "assets" / "city" / "stadsplan_v2.json").read_text(encoding="utf-8"))
    poly = next(b["poly"] for b in plan["buildings"] if b["id"] == "basis")
    # poly: back-right, front-right, front-left, back-left. Local x runs along the front from front-right to front-left
    # (the facade faces the canal = local -y), local +y runs into the house
    fr, fl = Vector((*poly[1], 0.0)), Vector((*poly[2], 0.0))
    theta = math.atan2(fl.y - fr.y, fl.x - fr.x)
    to_city = Matrix.Translation(fr) @ Matrix.Rotation(theta, 4, "Z") @ Matrix.Translation((-ox, 0.0, 0.0))
    assert abs((fl - fr).length - W) < 0.05, "plan width differs from the model"
    for o in bpy.data.objects:
        if "Dice" in o.modifiers:
            o.modifiers["Dice"].show_viewport = False
    objs = [o for o in house + inside if o.type in ("MESH", "CURVE") and o.name in bpy.data.objects]
    door = [o for o in objs if o.name.startswith("door_") and ("_leaf" in o.name or o.name.endswith(("_knob", "_brievenbus")))]
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in door for c in o.bound_box]
    hinge = Vector((min(p.x for p in pts), max(p.y for p in pts), min(p.z for p in pts)))
    rest = [o for o in objs if o not in door]
    out = ROOT / "unreal" / "export" / "basis"
    out.mkdir(parents=True, exist_ok=True)
    real = export_ue.realize_all({"basis": rest, "basis_deur": door})
    real["basis"] = [(me, to_city @ mw) for me, mw in real["basis"]]
    real["basis_deur"] = [(me, Matrix.Rotation(theta, 4, "Z") @ Matrix.Translation(-hinge) @ mw) for me, mw in real["basis_deur"]]
    lamps = [list(to_city @ o.location) for o in bpy.data.objects if o.type == "LIGHT" and o.name.startswith("L_")]
    info = dict(hinge=list(to_city @ hinge), yaw_deg=math.degrees(theta), lamps=lamps, materials={}, triangles={})
    # the whole house (kelder to zolder) as one lamp-lit room (one 800 lm bulb per room, ~10 lux): in -game the street's
    # EV100 13.3 made it black (Rafi 01-12), and EV 9.5 (the museum's) still gave mean 2.4/255
    z0, z1 = LEVEL[0] - 0.3, sum(FLOORS) + 6.0
    c = to_city @ Vector((ox + W / 2, D / 2 + 0.15, (z0 + z1) / 2))
    info["exposure_rooms"] = [dict(name="binnen", centre=[round(v, 3) for v in c], size=[W - 0.3, D - 0.3, z1 - z0],
                                   ev100=6.0)]
    for g in ("basis", "basis_deur"):
        used = sorted({mt.name for me, _ in real[g] for mt in me.materials if mt})
        infos = {n: export_ue.material_info(bpy.data.materials[n]) for n in used}
        q, rename = 0.02, {}
        while True:     # Nanite: at most 64 material slots per mesh, merge look-alikes (as tools/district/build_tile.py)
            canon = {}
            rename = {n: canon.setdefault(json.dumps(json.loads(json.dumps(infos[n], default=str),
                                                                parse_float=lambda v: round(float(v) / q) * q),
                                                     sort_keys=True), n) for n in used}
            if len(canon) <= 60:
                break
            q *= 1.6
        info["triangles"][g] = export_ue.export_group(g, real[g], out, rename)
        info["materials"].update({n: infos[n] for n in set(rename.values())})
    assert all(info["materials"].values()), "empty material info"
    (out / "basis.json").write_text(json.dumps(info, indent=1, default=str), encoding="utf-8")
    print(f"[basis] export: {info['triangles']} triangles, {len(info['materials'])} materials, hinge {info['hinge']}",
          flush=True)


spec_cache = {}


def main():
    a = parse()
    sc = st.setup(argparse.Namespace(samples=a.samples))
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    mats = gevel.materials()
    mats["frame_back"] = bs.lib("hout_geverfd", "Back_frame", color=(0.80, 0.80, 0.76), wear=0.4, dirt=0.3, paint=1.0)
    mats["door_back"] = bs.lib("hout_geverfd", "Gate", color=(0.05, 0.12, 0.08), wear=0.4, dirt=0.3, paint=1.0)
    m = M()
    coll = sc.collection
    s = spec()
    spec_cache.update(s)
    # the row: three neighbours on each side from the same generator (the street must not tell which one is the base)
    left = st.street_specs(31, 3)
    right = st.street_specs(32, 3)
    x, hide_left = 0.0, []
    for n in left:
        objs = gevel.build(n, x0=x, lod=0, mats=mats, coll=coll)
        hide_left += objs + [objs[0].parent]
        x += n["width"]
    ox = x
    house = gevel.build(s, x0=ox, lod=0, mats=mats, coll=coll)
    x += W
    for n in right:
        gevel.build(n, x0=x, lod=0, mats=mats, coll=coll)
        x += n["width"]
    length = x
    frng = random.Random(77)
    xl, xr = 0.0, length
    for _ in range(6):
        for side in (-1, 1):
            n = gevel.random_spec(frng)
            if side < 0:
                xl -= n["width"]
                objs = gevel.build(n, x0=xl, lod=2, mats=mats, coll=coll)
                hide_left += objs + [objs[0].parent]
            else:
                gevel.build(n, x0=xr, lod=2, mats=mats, coll=coll)
                xr += n["width"]
    st.ground(coll, length)
    xo = -60.0
    while xo < length + 60.0:        # the far bank (in the city: the museum side)
        n = gevel.random_spec(frng)
        piv = gevel.build(n, x0=0.0, lod=2, mats=mats, coll=coll)[0].parent
        piv.location = (xo + n["width"], st.FAR - 5.3, 0.0)
        piv.rotation_euler.z = math.pi
        xo += n["width"]
    inside = shell(ox, m, mats, coll) + furnish(ox, m, coll) + garden(ox, m, coll)
    props = street_props.populate(coll, xl + 5.0, xr - 5.0, random.Random(9))
    bpy.context.view_layer.update()
    for t in [o for o in props if o.name.startswith("Elm_")]:     # no crown through the base's windows (round 1)
        cx_t = sum((t.matrix_world @ Vector(c)).x for c in t.bound_box) / 8
        if ox - 4.0 < cx_t < ox + W + 4.0:
            props.remove(t)
            bpy.data.objects.remove(t, do_unlink=True)
    print(f"[basis] base at x {ox:.2f}..{ox + W:.2f}, {len(inside)} inside parts, levels {LEVEL}", flush=True)

    rng = np.random.default_rng(7)
    resx, resy = (int(v) for v in a.res.split("x"))
    sc.render.resolution_x, sc.render.resolution_y = resx, resy
    meta = dict(spec=s, levels=LEVEL, x=ox)
    cx = ox + W / 2
    cams = {   # name: (location, target, focal) in local m; floors from LEVEL
        "straat": ((ox - 9.0, st.FAR + 2.0, 4.6), (cx + 2.0, 0.0, 7.0), 28),
        "woonkamer": ((ox + 6.3, 5.2, LEVEL[1] + 1.65), (ox + 1.2, 0.6, LEVEL[1] + 1.2), 18),
        "keuken": ((ox + 5.6, 8.5, LEVEL[1] + 1.65), (ox + 0.6, 11.4, LEVEL[1] + 1.0), 18),
        "planbordkamer": ((ox + 1.0, 5.0, LEVEL[2] + 1.65), (ox + 6.8, 1.8, LEVEL[2] + 1.4), 18),
        "werkplaats": ((ox + 5.8, 7.0, LEVEL[0] + 1.65), (ox + 0.4, 2.0, LEVEL[0] + 0.9), 18),
        "trap": ((ox + 4.1, 9.8, LEVEL[1] + 1.65), (ox + 4.1, 5.6, LEVEL[2] + 0.6), 18),
        "zolder": ((ox + 3.5, 9.8, LEVEL[5] + 1.7), (ox + 3.3, 0.0, LEVEL[5] + 1.3), 18),
        "tuin": ((ox + 6.2, D + GARDEN - 0.6, 1.7), (ox + 2.5, D - 0.5, 4.5), 20),
    }
    if a.export:
        export(a, house, [o for o in inside if not o.name.startswith("Alley")], ox)
    want = list(cams) + ["doorsnede"] if a.cams == "all" else [c for c in a.cams.split(",") if c != "none"]
    for name in want:
        if name == "doorsnede":     # cut through the house: left neighbours and the left party wall hidden
            hid = hide_left + list(props) + [o for o in house if o.name.startswith("Side_") and o.name.endswith("_0")]
            hid += [o for o in inside if o.name.startswith("Core_l")]     # show the stairs, not the stair wall
            hid += [o for o in inside if o.name.startswith(("Kelder_side0", "Garden_wall0"))]
            for o in hid:
                o.hide_render = True
            st.camera(sc, name, (ox - 40.0, 8.0, 6.5), (ox, 8.0, 6.5), 50, ortho=36.0)
            st.render(sc, name, out, rng, a.look, meta)
            for o in hid:
                o.hide_render = False
            continue
        loc, tgt, f = cams[name]
        st.camera(sc, name, loc, tgt, f)
        st.render(sc, name, out, rng, a.look, meta)
    if a.save:
        p = ROOT / "assets" / "buildings" / "basis.blend"
        p.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(p))


if __name__ == "__main__":
    main()
