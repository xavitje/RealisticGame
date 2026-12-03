"""Stad stap 3, tweede gebouw: het hoofdbureau van politie (1925, Amsterdamse School) in het stadshart, op een eigen
blok aan de Hofstraat. Eerst de buitenkant en de binnenplaats (voor M3); van binnen is het nog hol (donkere kamers achter
de ramen), de kantoren komen later.

Run: blender -b --factory-startup -P tools/buildings/politie.py -- [--samples 128] [--res 1920x1080] [--cams all]
         [--out renders/stad/politie] [--save] [--export]
Writes OUT/<cam>.png (+ .json); --export writes unreal/export/politie/ (politie.fbx + politie.json, city frame).

Layout (local m): a closed block 60 x 50 m around a courtyard of 36 x 26 m (wings 12 m deep). x runs along the front
(west -> east), y runs from the front (Hofstraat, y = 0, facing -y) to the back. Brick, four storeys under a steep
hipped ring roof of dark tiles. In the middle of the front a tower (9 x 9 m, clock on all four sides, copper spire to
43 m) with the parabolic gate arch to the courtyard in its foot: the police cars drive in under the clock. The public
entrance (renewed in the 2000s) is a glass front with sliding doors under a blue POLITIE canopy in the west half of
the front, with a lobby and front desk behind it; on the street a blue POLITIE column, a sign out from the wall,
bollards, a barrier with a card reader before the gate and cameras round the block. Courtyard: old klinkers,
parking bays, four garages in the back wing, a side door, bikes.
Amsterdamse School: dark red-brown brick, upper windows in vertical strips with recessed darker spandrels, stone plinth
and bands, many small panes in cream frames, parabolic arch, stepped brick cornice.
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
for sub in ("facade", "room", "lookdev", "materials", "aging"):
    sys.path.insert(0, str(ROOT / "tools" / sub))
import build_shed as bs  # noqa: E402
import build_street as st  # noqa: E402
import gevel  # noqa: E402
import street_props  # noqa: E402

L, DP, WING = 60.0, 50.0, 12.0   # front length, depth, wing depth
T = 0.45                          # wall thickness
FLOOR = [0.0, 4.6, 8.2, 11.8]     # storey levels
E = 15.4                          # top of the walls (eaves)
PLINTH = 1.0
PITCH = 3.6                       # bay width
HW = 0.9                          # half width of a window column
UPPER = [(5.3, 7.7), (8.9, 11.3), (12.3, 14.1)]   # windows of the 1e, 2e, 3e in the strip 4.95 .. 14.4
RISE, OVER = 7.0, 0.5             # roof: ridge height above E, overhang
TW = (25.5, 34.5, -1.2, 7.8)      # tower x0, x1, y0, y1 (it stands 1.2 m proud of the front)
TT = 31.0                         # top of the tower brick
GATE = (27.0, 33.0, 6.0)          # gate arch: x0, x1, apex (parabola from the ground)
CX0, CX1, CY0, CY1 = WING, L - WING, WING, DP - WING   # courtyard


def parse():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--samples", type=int, default=128)
    ap.add_argument("--res", default="1920x1080")
    ap.add_argument("--cams", default="all")
    ap.add_argument("--out", default=str(ROOT / "renders" / "stad" / "politie"))
    ap.add_argument("--look", default="AgX - Medium High Contrast")
    ap.add_argument("--save", action="store_true")
    ap.add_argument("--export", action="store_true", help="also write unreal/export/politie/ (--cams none: no renders)")
    return ap.parse_args(argv)


class M:
    def __init__(self, mats):
        self.brick = bs.lib("baksteen_donker", "Pol_brick", color=(0.62, 0.36, 0.28), dirt=0.35, wear=0.2)
        self.panel = bs.lib("baksteen_donker", "Pol_brick_panel", color=(0.40, 0.24, 0.20), dirt=0.4, wear=0.2)
        self.stone = bs.lib("beton", "Pol_stone", color=(0.80, 0.75, 0.66), dirt=0.45, wear=0.3)
        self.frame = bs.lib("hout_geverfd", "Pol_frame", color=(0.82, 0.80, 0.70), wear=0.3, dirt=0.3, paint=1.0)
        self.door = bs.lib("hout_geverfd", "Pol_door", color=(0.06, 0.12, 0.20), wear=0.3, dirt=0.3, paint=1.0)
        self.gatewood = bs.lib("hout_geverfd", "Pol_gate", color=(0.16, 0.09, 0.05), wear=0.5, dirt=0.4, paint=1.0)
        self.garage = bs.lib("hout_geverfd", "Pol_garage", color=(0.10, 0.18, 0.12), wear=0.4, dirt=0.4, paint=1.0)
        self.roof = bs.lib("dakpannen", "Pol_roof", color=(0.26, 0.25, 0.27), dirt=0.4, wear=0.2)
        self.klinker = bs.lib("klinkers_oud", "Pol_klinkers", dirt=0.5, wear=0.4)
        self.copper = bs.simple("Pol_copper", (0.28, 0.50, 0.42), 0.55, metallic=0.2, noise=0.25, scale=6.0)
        self.zinc = bs.simple("Pol_zinc", (0.42, 0.43, 0.44), 0.45, metallic=0.8, noise=0.1)
        self.bronze = bs.simple("Pol_bronze", (0.36, 0.24, 0.10), 0.35, metallic=1.0, noise=0.2, scale=20.0)
        self.face = bs.simple("Pol_clockface", (0.85, 0.82, 0.72), 0.5)
        self.black = bs.simple("Pol_black", (0.02, 0.02, 0.02), 0.4)
        self.line = bs.simple("Pol_line", (0.75, 0.75, 0.72), 0.6)
        self.blind = bs.simple("Pol_blind", (0.62, 0.62, 0.60), 0.7)
        self.blue = bs.simple("Pol_lamp", (0.05, 0.15, 0.75), 0.2)
        self.red = bs.simple("Pol_red", (0.60, 0.04, 0.03), 0.5)
        self.white = bs.simple("Pol_white", (0.80, 0.80, 0.78), 0.5)
        self.bin = bs.simple("Pol_bin", (0.06, 0.16, 0.08), 0.6)
        self.pblue = bs.simple("Pol_huisblauw", (0.010, 0.045, 0.17), 0.35)      # the police house blue (signs)
        self.orange = bs.simple("Pol_oranje", (0.85, 0.22, 0.02), 0.4)
        self.alu = bs.simple("Pol_alu", (0.07, 0.075, 0.08), 0.35, metallic=0.8)  # anthracite aluminium (new parts)
        self.steel = bs.simple("Pol_steel", (0.10, 0.10, 0.11), 0.45, metallic=0.6)
        self.lobby = bs.simple("Pol_lobby", (0.72, 0.71, 0.68), 0.6)
        self.lobbyfloor = bs.lib("beton", "Pol_lobbyfloor", color=(0.50, 0.50, 0.48), dirt=0.2, wear=0.2)
        self.glass = mats["glass"]
        self.room = mats["room"]


class F:
    """A wall face: origin o on its outer face, running along d; the outside is on the right of d (normal n).
    Facade coordinates (u along, w into the wall, z up) -> building coordinates."""
    def __init__(self, ox, oy, dx, dy):
        self.o, self.d, self.n = Vector((ox, oy, 0.0)), Vector((dx, dy, 0.0)), Vector((dy, -dx, 0.0))

    def p(self, u, w, z):
        return self.o + self.d * u - self.n * w + Vector((0.0, 0.0, z))


class B:
    """Collects the building's objects."""
    def __init__(self, coll):
        self.coll, self.objs, self.k = coll, [], 0

    def name(self, n):
        self.k += 1
        return f"{n}_{self.k}"

    def box(self, n, lo, hi, mat, grain=None, bevel=0.0):
        lo, hi = [min(a, b) for a, b in zip(lo, hi)], [max(a, b) for a, b in zip(lo, hi)]
        if min(h - l for l, h in zip(lo, hi)) < 1e-4:
            return None
        o = bs.slab(self.name(n), lo, hi, mat, grain=grain, bevel=bevel, coll=self.coll)
        self.objs.append(o)
        return o

    def fbox(self, n, f, u0, u1, w0, w1, z0, z1, mat, grain=None, bevel=0.0):
        """Axis-aligned box in facade coordinates (every face of this building is axis aligned)."""
        return self.box(n, f.p(u0, w0, z0), f.p(u1, w1, z1), mat, grain, bevel)

    def prism(self, n, f, pts, w0, w1, mat, smooth=False):
        """Polygon (u, z) in the facade plane, extruded from w0 to w1 (arch fills, clock hands)."""
        bm = bmesh.new()
        a = [bm.verts.new(f.p(u, w0, z)) for u, z in pts]
        b = [bm.verts.new(f.p(u, w1, z)) for u, z in pts]
        bm.faces.new(a)
        bm.faces.new(b[::-1])
        k = len(pts)
        for i in range(k):
            j = (i + 1) % k
            bm.faces.new((a[i], a[j], b[j], b[i]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bmesh.ops.triangulate(bm, faces=[x for x in bm.faces if len(x.verts) > 4], quad_method="BEAUTY",
                              ngon_method="BEAUTY")
        bs.uv_world(bm)
        o = bs.mesh_obj(self.name(n), bm, mat, self.coll)
        if smooth:
            o.data.shade_smooth()
        self.objs.append(o)
        return o

    def disc(self, n, f, uc, zc, r, w0, w1, mat, segs=32):
        return self.prism(n, f, [(uc + r * math.cos(2 * math.pi * i / segs), zc + r * math.sin(2 * math.pi * i / segs))
                                 for i in range(segs)], w0, w1, mat)

    def wall(self, n, f, u0, u1, z0, z1, holes, mat, w0=0.0, w1=T):
        """Solid wall u0..u1, z0..z1 with rectangular openings holes = [(ua, ub, za, zb)]: brick pieces around them."""
        cuts = sorted({u0, u1} | {min(max(h[i], u0), u1) for h in holes for i in (0, 1)})
        for a, b in zip(cuts, cuts[1:]):
            if b - a < 1e-4:
                continue
            m = (a + b) / 2
            z = z0
            for za, zb in sorted((h[2], h[3]) for h in holes if h[0] < m < h[1]):
                if za > z:
                    self.fbox(n, f, a, b, w0, w1, z, min(za, z1), mat)
                z = max(z, zb)
            if z < z1:
                self.fbox(n, f, a, b, w0, w1, z, z1, mat)


def parabola(u0, u1, apex, z0=0.0, k=16):
    """Points of a parabolic arch from (u0, z0) over the apex to (u1, z0)."""
    c, h = (u0 + u1) / 2, (u1 - u0) / 2
    return [(c + h * t, z0 + (apex - z0) * (1 - t * t)) for t in np.linspace(-1, 1, k)]


def window(b, m, f, u0, u1, z0, z1, w, rng, blinds=0.35):
    """Cream frame with small panes in the upper third (Amsterdamse School), glass, sometimes a blind behind it."""
    fw, bw, d = 0.07, 0.035, 0.08
    b.fbox("Win_f", f, u0, u1, w, w + d, z0, z0 + fw, m.frame)
    b.fbox("Win_f", f, u0, u1, w, w + d, z1 - fw, z1, m.frame)
    b.fbox("Win_f", f, u0, u0 + fw, w, w + d, z0 + fw, z1 - fw, m.frame)
    b.fbox("Win_f", f, u1 - fw, u1, w, w + d, z0 + fw, z1 - fw, m.frame)
    zt = z0 + (z1 - z0) * 0.68                    # transom
    b.fbox("Win_bar", f, u0 + fw, u1 - fw, w + 0.01, w + d - 0.01, zt - bw, zt + bw, m.frame)
    uc = (u0 + u1) / 2
    b.fbox("Win_bar", f, uc - bw, uc + bw, w + 0.01, w + d - 0.01, z0 + fw, zt, m.frame)       # casements
    for t in (1 / 3, 2 / 3):                                                                 # small panes above
        ub = u0 + (u1 - u0) * t
        b.fbox("Win_bar", f, ub - 0.015, ub + 0.015, w + 0.02, w + d - 0.02, zt, z1 - fw, m.frame)
    zm = (zt + z1) / 2
    b.fbox("Win_bar", f, u0 + fw, u1 - fw, w + 0.02, w + d - 0.02, zm - 0.015, zm + 0.015, m.frame)
    b.fbox("Win_glass", f, u0 + fw, u1 - fw, w + 0.035, w + 0.045, z0 + fw, z1 - fw, m.glass)
    if rng.random() < blinds:                       # venetian blind half down
        b.fbox("Win_blind", f, u0 + fw, u1 - fw, w + 0.15, w + 0.17, z1 - fw - (z1 - z0) * rng.uniform(0.2, 0.7),
               z1 - fw, m.blind)


def door(b, m, f, uc, rng, steps=True, canopy=True, lamp=True):
    """Public door: two leaves with glass above, a stone surround, steps and a canopy; a blue POLITIE lamp beside it."""
    u0, u1, zt = uc - 1.1, uc + 1.1, 3.6
    z0 = 0.3 if steps else 0.0
    for s in (-1, 1):                                       # surround
        ua = u0 - 0.35 if s < 0 else u1
        b.fbox("Door_jamb", f, ua, ua + 0.35, -0.12, T, 0.0, zt + 0.4, m.stone, bevel=0.01)
    b.fbox("Door_head", f, u0 - 0.35, u1 + 0.35, -0.12, T, zt, zt + 0.4, m.stone, bevel=0.01)
    b.fbox("Door_frame", f, u0, u1, 0.25, 0.33, zt - 0.08, zt, m.door)
    for i, (a, c) in enumerate(((u0, uc), (uc, u1))):
        b.fbox("Door_leaf", f, a + 0.02, c - 0.02, 0.26, 0.32, z0, zt - 0.08, m.door)
        b.fbox("Door_glass", f, a + 0.2, c - 0.2, 0.25, 0.255, z0 + 1.4, zt - 0.4, m.glass)
        b.fbox("Door_knob", f, c - 0.15 if i == 0 else a + 0.11, c - 0.11 if i == 0 else a + 0.15, 0.2, 0.26,
               z0 + 1.0, z0 + 1.15, m.bronze)
    b.fbox("Door_sill", f, u0, u1, 0.0, 0.33, z0 - 0.05, z0, m.stone)
    if steps:
        b.fbox("Door_step", f, u0 - 0.5, u1 + 0.5, -0.9, 0.0, 0.0, 0.15, m.stone, bevel=0.01)
        b.fbox("Door_step", f, u0 - 0.3, u1 + 0.3, -0.5, 0.0, 0.15, 0.3, m.stone, bevel=0.01)
        b.fbox("Door_floor", f, u0, u1, 0.0, T, 0.0, 0.3, m.stone)
    if canopy:
        b.fbox("Door_canopy", f, u0 - 0.8, u1 + 0.8, -1.3, 0.0, zt + 0.55, zt + 0.75, m.copper, bevel=0.02)
    if lamp:                                                # blue lamp on a bracket, to the right of the door
        ul = u1 + 0.9
        b.fbox("Lamp_arm", f, ul - 0.03, ul + 0.03, -0.55, 0.0, 3.0, 3.06, m.black)
        b.fbox("Lamp_box", f, ul - 0.2, ul + 0.2, -0.75, -0.35, 2.45, 2.95, m.blue, bevel=0.02)
        b.fbox("Lamp_cap", f, ul - 0.24, ul + 0.24, -0.79, -0.31, 2.95, 3.02, m.black)
    return (u0 - 0.35, u1 + 0.35, 0.0, zt + 0.4)


def garage(b, m, f, uc):
    u0, u1, zt = uc - 1.4, uc + 1.4, 3.6
    b.fbox("Garage_door", f, u0, u1, 0.3, 0.36, 0.0, zt, m.garage)
    for z in np.arange(0.6, zt, 0.6):                     # sectional door: horizontal joints
        b.fbox("Garage_rib", f, u0, u1, 0.28, 0.3, z - 0.02, z + 0.02, m.garage)
    b.fbox("Garage_lintel", f, u0 - 0.2, u1 + 0.2, -0.05, T, zt, zt + 0.35, m.stone)
    return (u0, u1, 0.0, zt + 0.35)


def facade(b, m, f, u0, u1, rng, court=False, ext=(True, True), special=None, gate=None):
    """One straight wall of the ring between u0 and u1: bays of PITCH, each with a ground floor window and a vertical
    strip of three windows over darker recessed panels. special(i, centre) -> None | 'door' | 'garage' | 'blank'.
    gate = (ua, ub): the parabolic gate arch through this wall (bays over it are left blank)."""
    C = 1.8 if court else 2.4                               # corner piers
    n = max(1, int((u1 - u0 - 2 * C) / PITCH))
    p = (u1 - u0 - 2 * C) / n
    holes, open_ = [], []                                   # open_: openings with a real room behind them
    for i in range(n):
        c = u0 + C + p * (i + 0.5)
        kind = special(i, c) if special else None
        if gate and c + HW > gate[0] - 0.6 and c - HW < gate[1] + 0.6:
            kind = "blank"
        if kind == "blank":
            continue
        if kind == "pui":                                   # glass entrance over this bay and the next
            h = pui(b, m, f, c - p / 2 + 0.3, c + 1.5 * p - 0.3)
            holes.append(h)
            open_.append(h)
        elif kind == "pui2":
            pass
        elif kind == "door":
            holes.append(door(b, m, f, c, rng, steps=not court, canopy=not court, lamp=not court))
        elif kind == "garage":
            holes.append(garage(b, m, f, c))
        else:
            holes.append((c - HW, c + HW, 1.5, 3.9))
            window(b, m, f, c - HW, c + HW, 1.5, 3.9, 0.1, rng)
            b.fbox("Sill", f, c - HW - 0.05, c + HW + 0.05, -0.06, 0.15, 1.42, 1.52, m.stone)
        holes.append((c - HW, c + HW, 4.95, 14.4))           # the upper strip, its panels set back 0.12
        b.wall("Panel", f, c - HW, c + HW, 4.95, 14.4, [(c - HW, c + HW, za, zb) for za, zb in UPPER], m.panel,
               w0=0.12)
        for za, zb in UPPER:
            window(b, m, f, c - HW, c + HW, za, zb, 0.14, rng)
            b.fbox("Sill", f, c - HW, c + HW, 0.06, 0.2, za - 0.06, za + 0.02, m.stone)
    gh = []
    if gate:
        gh = [(gate[0], gate[1], 0.0, GATE[2])]
        b.prism("Arch", f, [(gate[0], GATE[2] + 0.01), *parabola(gate[0], gate[1], GATE[2]), (gate[1], GATE[2] + 0.01)],
                0.0, T, m.brick)
        b.fbox("Plaque", f, sum(gate) / 2 - 1.2, sum(gate) / 2 + 1.2, -0.05, T, 8.0, 9.2, m.stone)
    holes += gh
    b.wall("Wall", f, u0, u1, PLINTH, E - 0.6, holes, m.brick)
    e0, e1 = u0 - (0.35 if ext[0] else 0.0), u1 + (0.35 if ext[1] else 0.0)
    low = [h for h in holes if h[2] < PLINTH]
    b.wall("Plinth", f, u0, u1, 0.0, PLINTH, low, m.stone, w0=-0.06)
    b.wall("Band", f, u0 - (0.08 if ext[0] else 0), u1 + (0.08 if ext[1] else 0), 4.6, 4.95, gh, m.stone, w0=-0.08)
    # stepped brick cornice with a stone top
    for k, (za, zb, pr) in enumerate(((E - 0.6, E - 0.4, 0.12), (E - 0.4, E - 0.2, 0.24), (E - 0.2, E, 0.35))):
        g = 0.35 - pr
        b.fbox("Cornice", f, e0 + (g if ext[0] else 0), e1 - (g if ext[1] else 0), -pr, T, za, zb,
               m.stone if k == 2 else m.brick)
    # behind the glass: a dark room strip 0.7 m deep (the offices come later)
    b.wall("Room", f, u0, u1, 0.0, E, gh + open_, m.room, w0=T + 0.7, w1=T + 0.75)
    for z in (0.9,) + tuple(FLOOR[1:]) + (E - 0.6,):
        b.wall("Room_floor", f, u0, u1, z - 0.3, z, gh + open_, m.room, w0=T, w1=T + 0.75)
    return holes


def roof(b, m):
    """Hipped ring roof: outer eaves, ridge ring over the middle of the wings, courtyard eaves (hips and valleys at
    the corners). UVs: u along the eave, v up the slope (as gevel.saddle_roof)."""
    rings = [[(-OVER, -OVER), (L + OVER, -OVER), (L + OVER, DP + OVER), (-OVER, DP + OVER)],
             [(WING / 2, WING / 2), (L - WING / 2, WING / 2), (L - WING / 2, DP - WING / 2), (WING / 2, DP - WING / 2)],
             [(CX0 + OVER, CY0 + OVER), (CX1 - OVER, CY0 + OVER), (CX1 - OVER, CY1 - OVER), (CX0 + OVER, CY1 - OVER)]]
    zs = [E, E + RISE, E]
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    for r in (0, 1):
        for i in range(4):
            j = (i + 1) % 4
            q = [Vector((*rings[r][i], zs[r])), Vector((*rings[r][j], zs[r])),
                 Vector((*rings[r + 1][j], zs[r + 1])), Vector((*rings[r + 1][i], zs[r + 1]))]
            e = (q[1] - q[0]).normalized()
            up = (q[3] - q[0]) - e * (q[3] - q[0]).dot(e)
            if up.z < 0:
                up = -up
            up.normalize()
            base = q[0] if r == 0 else q[3]          # the eave is the low edge
            f = bm.faces.new([bm.verts.new(v) for v in q])
            for lp in f.loops:
                c = lp.vert.co - base
                lp[uvl].uv = (c.dot(e), c.dot(up))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        if f.normal.z < 0:
            f.normal_flip()
    o = bs.mesh_obj("Roof", bm, m.roof, b.coll)
    o.data.shade_flat()
    b.objs.append(o)
    # soffit: the underside of the roof over the four wings (the courtyard stays open), seen under both overhangs
    a0, a1, b0, b1 = -OVER, L + OVER, -OVER, DP + OVER
    c0, c1, d0, d1 = CX0 + OVER, CX1 - OVER, CY0 + OVER, CY1 - OVER
    for lo, hi in (((a0, b0), (a1, d0)), ((a0, d1), (a1, b1)), ((a0, d0), (c0, d1)), ((c1, d0), (a1, d1))):
        b.box("Soffit", (*lo, E - 0.05), (*hi, E - 0.02), m.stone)
    for (xa, ya), (xb, yb), s in (((a0, b0), (a1, b1), 1), ((c0, d0), (c1, d1), -1)):     # gutters round both eaves
        g = 0.12 * s
        b.box("Gutter", (xa - g, ya - g, E - 0.1), (xb + g, ya + 0.02 * s, E + 0.05), m.zinc)
        b.box("Gutter", (xa - g, yb - 0.02 * s, E - 0.1), (xb + g, yb + g, E + 0.05), m.zinc)
        b.box("Gutter", (xa - g, ya, E - 0.1), (xa + 0.02 * s, yb, E + 0.05), m.zinc)
        b.box("Gutter", (xb - 0.02 * s, ya, E - 0.1), (xb + g, yb, E + 0.05), m.zinc)
    for k, (cx, cy) in enumerate(((8, 6), (52, 6), (8, 44), (52, 44), (6, 25), (54, 25))):   # chimneys on the ridge
        b.box("Chimney", (cx - 0.5, cy - 0.9, E + RISE - 1.5), (cx + 0.5, cy + 0.9, E + RISE + 1.6), m.brick)
        b.box("Chimney_cap", (cx - 0.6, cy - 1.0, E + RISE + 1.6), (cx + 0.6, cy + 1.0, E + RISE + 1.75), m.stone)


def tower(b, m, rng):
    x0, x1, y0, y1 = TW
    w = x1 - x0
    fr = F(x0, y0, 1, 0)
    sides = [fr, F(x1, y0, 0, 1), F(x1, y1, -1, 0), F(x0, y1, 0, -1)]
    g0, g1, apex = GATE[0] - x0, GATE[1] - x0, GATE[2]
    slits = [(2.7, 3.5), (4.1, 4.9), (5.5, 6.3)]
    for k, f in enumerate(sides):
        a, c = (0.0, w) if k % 2 == 0 else (T, w - T)       # side walls between front and back
        holes = []
        if k == 0:
            holes = [(g0, g1, 0.0, apex)] + [(s0, s1, 8.5, 20.5) for s0, s1 in slits]
            b.prism("Arch", f, [(g0, apex + 0.01), *parabola(g0, g1, apex), (g1, apex + 0.01)], 0.0, T, m.brick)
            for s0, s1 in slits:
                window(b, m, f, s0, s1, 8.5, 20.5, 0.12, rng, blinds=0.0)
                b.fbox("Slit_sill", f, s0 - 0.05, s1 + 0.05, -0.08, 0.15, 8.42, 8.5, m.stone)
            # stone arch rim and the name over the gate
            for s in (-1, 1):
                b.fbox("Gate_base", f, (g0 - 0.3) if s < 0 else g1, g0 if s < 0 else g1 + 0.3, -0.1, 0.0, 0.0, 1.0,
                       m.stone)
            b.fbox("Slit_back", f, 2.4, 6.6, 1.0, 1.05, 8.3, 20.7, m.room)
            b.fbox("Name_band", f, g0 - 0.6, g1 + 0.6, -0.08, T, apex + 0.3, apex + 1.6, m.stone)
            letters(b, m, f, (g0 + g1) / 2, apex + 0.55, -0.08)
        if k == 2:
            holes = [(g0, g1, 0.0, apex)]                  # the passage runs through the back wall of the tower
            b.prism("Arch", f, [(g0, apex + 0.01), *parabola(g0, g1, apex), (g1, apex + 0.01)], 0.0, T, m.brick)
        b.wall("Tower", f, a, c, PLINTH, TT, holes, m.brick)
        b.wall("Tower_plinth", f, a - (0.06 if k % 2 == 0 else 0), c + (0.06 if k % 2 == 0 else 0), 0.0, PLINTH,
               [h for h in holes if h[2] < PLINTH], m.stone, w0=-0.06)
        b.fbox("Tower_band", f, a - (0.1 if k % 2 == 0 else 0), c + (0.1 if k % 2 == 0 else 0), -0.1, T, 23.4,
               23.8, m.stone)
        b.fbox("Tower_band", f, a - (0.15 if k % 2 == 0 else 0), c + (0.15 if k % 2 == 0 else 0), -0.15, T, TT - 0.4,
               TT + 0.02, m.stone)
        clock(b, m, f, w / 2, 26.6, rng)
        # vertical ribs on the corners up the tower (brick lisenes), the Amsterdamse School verticality
        if k % 2 == 0:
            for ua in (a, c - 0.5):
                b.fbox("Rib", f, ua, ua + 0.5, -0.2, 0.0, 15.0, TT - 0.4, m.brick)
    b.box("Tower_deck", (x0 + T, y0 + T, TT - 0.3), (x1 - T, y1 - T, TT - 0.01), m.stone)
    # crown: a set-back brick storey with louvres, stone cap, copper spire, finial
    i = 0.8
    cr = [F(x0 + i, y0 + i, 1, 0), F(x1 - i, y0 + i, 0, 1), F(x1 - i, y1 - i, -1, 0), F(x0 + i, y1 - i, 0, -1)]
    for k, f in enumerate(cr):
        a, c = (0.0, w - 2 * i) if k % 2 == 0 else (T, w - 2 * i - T)
        mid = (w - 2 * i) / 2
        lv = [(mid - 1.6, mid - 0.6, TT + 0.4, TT + 2.2), (mid + 0.6, mid + 1.6, TT + 0.4, TT + 2.2)]
        b.wall("Crown", f, a, c, TT, TT + 2.6, lv, m.brick)
        for ua, ub, za, zb in lv:
            for z in np.arange(za + 0.15, zb, 0.25):
                b.fbox("Louvre", f, ua, ub, 0.15, 0.25, z - 0.03, z + 0.03, m.copper)
            b.fbox("Louvre_back", f, ua, ub, 0.4, 0.45, za, zb, m.room)
    z = TT + 2.6
    b.box("Crown_cap", (x0 + i - 0.2, y0 + i - 0.2, z), (x1 - i + 0.2, y1 - i + 0.2, z + 0.3), m.stone)
    z += 0.3
    bm = bmesh.new()
    a0, a1, b0, b1 = x0 + i - 0.1, x1 - i + 0.1, y0 + i - 0.1, y1 - i + 0.1
    base = [bm.verts.new(v) for v in ((a0, b0, z), (a1, b0, z), (a1, b1, z), (a0, b1, z))]
    top = bm.verts.new(((x0 + x1) / 2, (y0 + y1) / 2, 43.0))
    for k in range(4):
        bm.faces.new((base[k], base[(k + 1) % 4], top))
    bm.faces.new(base[::-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bs.uv_world(bm)
    o = bs.mesh_obj("Spire", bm, m.copper, b.coll)
    b.objs.append(o)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    b.box("Finial", (cx - 0.05, cy - 0.05, 42.5), (cx + 0.05, cy + 0.05, 45.0), m.bronze)
    b.box("Finial_ball", (cx - 0.2, cy - 0.2, 44.0), (cx + 0.2, cy + 0.2, 44.4), m.bronze, bevel=0.15)


def clock(b, m, f, uc, zc, rng):
    """Clock: bronze ring, cream face, dot hour marks, two hands at ten past ten."""
    b.disc("Clock_ring", f, uc, zc, 1.75, -0.1, 0.0, m.bronze, segs=48)
    b.disc("Clock_face", f, uc, zc, 1.55, -0.13, -0.1, m.face, segs=48)
    for h in range(12):
        a = math.radians(90 - 30 * h)
        r = 0.11 if h % 3 == 0 else 0.07
        b.disc("Clock_mark", f, uc + 1.33 * math.cos(a), zc + 1.33 * math.sin(a), r, -0.15, -0.13, m.black, segs=12)
    for ang, ln, wd in ((math.radians(90 - 30 * 10 - 5), 0.85, 0.07), (math.radians(90 - 60), 1.25, 0.045)):
        ca, sa = math.cos(ang), math.sin(ang)
        pts = [(uc - sa * wd - ca * 0.15, zc + ca * wd - sa * 0.15), (uc + ca * ln, zc + sa * ln),
               (uc + sa * wd - ca * 0.15, zc - ca * wd - sa * 0.15)]
        b.prism("Clock_hand", f, pts, -0.18, -0.15, m.black)
    b.disc("Clock_hub", f, uc, zc, 0.08, -0.2, -0.15, m.bronze, segs=12)


def letters(b, m, f, uc, z, w, text="POLITIE", size=0.85, mat=None, space=1.25, depth=0.03):
    """Letters standing on a face (default: POLITIE in bronze on the stone plaque over the gate). Blender text, made a
    mesh at export; z is the baseline, w the face they stand on."""
    cu = bpy.data.curves.new("Name_POLITIE", "FONT")
    cu.body = text
    cu.size, cu.extrude, cu.align_x, cu.space_character = size, depth, "CENTER", space
    o = bpy.data.objects.new("Name_POLITIE", cu)
    b.coll.objects.link(o)
    o.data.materials.append(mat or m.bronze)
    o.location = f.p(uc, w - depth, z)
    o.rotation_euler = (math.radians(90), 0.0, math.atan2(f.d.y, f.d.x))
    b.objs.append(o)


def badge(b, m, f, uc, zc, s, w):
    """A plain police badge (our own design, not the real emblem): white shield, blue inner shield, white star."""
    shield = [(-0.5, 0.55), (0.5, 0.55), (0.5, 0.0), (0.0, -0.6), (-0.5, 0.0)]
    for k, (sc, w0, w1, mat) in enumerate(((1.0, -0.02, 0.0, m.white), (0.8, -0.03, -0.02, m.pblue))):
        b.prism("Badge", f, [(uc + x * s * sc, zc + y * s * sc) for x, y in shield], w + w0, w + w1, mat)
    star = [(0.24 * s * (1 if i % 2 == 0 else 0.42) * math.sin(math.pi * i / 5),
             0.24 * s * (1 if i % 2 == 0 else 0.42) * math.cos(math.pi * i / 5)) for i in range(10)]
    b.prism("Badge_star", f, [(uc + x, zc + 0.05 * s + y) for x, y in star], w - 0.04, w - 0.03, m.white)


def pui(b, m, f, ua, ub):
    """The new public entrance (2000s): a glass front over two bays with anthracite frames, automatic sliding doors,
    a blue canopy with POLITIE and the badge, and a lit lobby with the front desk behind it. Returns its opening."""
    zt, mid = 3.95, (ua + ub) / 2
    b.fbox("Pui_threshold", f, ua, ub, -0.05, T, -0.05, 0.04, m.alu)
    posts = [ua, mid - 1.0, mid + 1.0, ub, (ua + mid - 1.0) / 2, (mid + 1.0 + ub) / 2]
    for u in posts:
        b.fbox("Pui_post", f, u - 0.05, u + 0.05, 0.08, 0.22, 0.04, zt, m.alu)
    b.fbox("Pui_transom", f, ua, ub, 0.08, 0.22, 2.68, 2.78, m.alu)
    b.fbox("Pui_head", f, ua, ub, 0.08, 0.22, zt - 0.1, zt, m.alu)
    for a, c in ((ua, mid - 1.0), (mid + 1.0, ub)):
        b.fbox("Pui_glass", f, a, c, 0.145, 0.155, 0.04, 2.68, m.glass)
    b.fbox("Pui_glass", f, ua, ub, 0.145, 0.155, 2.78, zt - 0.1, m.glass)
    for s in (-1, 1):                                       # sliding doors, a little open
        a, c = (mid - 1.0 - 0.35, mid - 0.35) if s < 0 else (mid + 0.35, mid + 1.0 + 0.35)
        b.fbox("Pui_door", f, a + 0.06, c - 0.06, 0.04, 0.05, 0.1, 2.58, m.glass)
        for u0_, u1_, z0_, z1_ in ((a, a + 0.06, 0.04, 2.64), (c - 0.06, c, 0.04, 2.64), (a, c, 0.04, 0.1),
                                   (a, c, 2.58, 2.64)):
            b.fbox("Pui_doorframe", f, u0_, u1_, 0.02, 0.07, z0_, z1_, m.alu)
    b.fbox("Pui_doortrack", f, mid - 1.5, mid + 1.5, -0.05, 0.08, 2.64, 2.78, m.alu)
    for u in (mid - 2.6, mid + 2.6):                        # blue band sticker on the fixed glass at eye height
        b.fbox("Pui_band", f, u - 0.6, u + 0.6, 0.14, 0.145, 1.35, 1.45, m.pblue)
    # canopy: anthracite slab, blue fascia with the badge and POLITIE in white
    b.fbox("Pui_canopy", f, ua - 0.4, ub + 0.4, -1.6, 0.0, zt, zt + 0.32, m.alu)
    b.fbox("Pui_fascia", f, ua - 0.42, ub + 0.42, -1.64, -1.6, zt - 0.04, zt + 0.36, m.pblue)
    for u in (ua - 0.42, ub + 0.38):
        b.fbox("Pui_fascia", f, u, u + 0.04, -1.64, 0.0, zt - 0.04, zt + 0.36, m.pblue)
    badge(b, m, f, ua + 0.2, zt + 0.16, 0.34, -1.64)
    letters(b, m, f, mid, zt + 0.04, -1.64, size=0.3, mat=m.white, space=1.15, depth=0.015)
    # the lobby behind the glass (5 m deep): stone floor, light walls, ceiling lights, front desk, a bench
    d0, d1 = T, T + 5.0
    b.fbox("Lobby_floor", f, ua, ub, d0, d1, -0.1, 0.02, m.lobbyfloor)
    b.fbox("Lobby_ceiling", f, ua - 0.1, ub + 0.1, d0, d1 + 0.1, zt, zt + 0.1, m.lobby)
    b.fbox("Lobby_back", f, ua - 0.1, ub + 0.1, d1, d1 + 0.1, 0.0, zt, m.lobby)
    for u in (ua - 0.1, ub):
        b.fbox("Lobby_side", f, u, u + 0.1, d0, d1, 0.0, zt, m.lobby)
    for k in range(3):
        for j in range(2):
            u = ua + (ub - ua) * (k + 0.5) / 3
            b.fbox("Lobby_light", f, u - 0.3, u + 0.3, d0 + 1.2 + 2.4 * j, d0 + 1.8 + 2.4 * j, zt - 0.03, zt, m.white)
    b.fbox("Lobby_wall_blue", f, mid - 2.2, mid + 2.2, d1 - 0.02, d1, 1.3, 3.5, m.pblue)
    badge(b, m, f, mid, 2.85, 0.6, d1 - 0.02)
    letters(b, m, f, mid, 1.75, d1 - 0.02, size=0.4, mat=m.white, space=1.15, depth=0.015)
    b.fbox("Desk", f, mid - 2.0, mid + 2.0, d1 - 1.8, d1 - 1.1, 0.02, 1.1, m.white, bevel=0.01)
    b.fbox("Desk_top", f, mid - 2.05, mid + 2.05, d1 - 1.85, d1 - 1.05, 1.1, 1.14, m.alu)
    b.fbox("Desk_screen", f, mid - 2.0, mid + 2.0, d1 - 1.82, d1 - 1.81, 1.14, 1.75, m.glass)
    b.fbox("Desk_band", f, mid - 2.0, mid + 2.0, d1 - 1.81, d1 - 1.8, 0.5, 0.65, m.pblue)
    b.fbox("Bench", f, ua + 0.2, ua + 0.65, d0 + 0.8, d0 + 3.0, 0.02, 0.45, m.alu)
    b.fbox("Bench_back", f, ua + 0.05, ua + 0.2, d0 + 0.8, d0 + 3.0, 0.02, 0.9, m.alu)
    return (ua, ub, 0.0, zt)


def cctv(b, m, f, u, z):
    """A camera on a bracket, looking out from the wall (a little down)."""
    b.fbox("Cctv_plate", f, u - 0.08, u + 0.08, -0.03, 0.0, z - 0.1, z + 0.1, m.white)
    b.fbox("Cctv_arm", f, u - 0.03, u + 0.03, -0.42, -0.03, z - 0.03, z + 0.03, m.white)
    b.fbox("Cctv_body", f, u - 0.08, u + 0.08, -0.75, -0.38, z - 0.2, z - 0.03, m.white, bevel=0.02)
    b.fbox("Cctv_hood", f, u - 0.1, u + 0.1, -0.8, -0.36, z - 0.03, z, m.white)
    b.fbox("Cctv_lens", f, u - 0.045, u + 0.045, -0.77, -0.75, z - 0.16, z - 0.07, m.black)


def street(b, m):
    """The Hofstraat side (only 2.8 m to the road): the blue POLITIE column, a sign out from the wall, bollards, the
    barrier and the card reader in front of the gate, cameras round the block."""
    fr = F(0, 0, 1, 0)                                     # front: u = x, w = y (outside is -y)
    z0 = 0.03                                              # the grey city pavement
    # blue column at the corner by the entrance
    x, y = 4.2, -2.1
    b.box("Zuil_base", (x - 0.4, y - 0.2, z0), (x + 0.4, y + 0.2, z0 + 0.15), m.steel)
    b.box("Zuil", (x - 0.32, y - 0.13, z0 + 0.15), (x + 0.32, y + 0.13, 3.4), m.pblue, bevel=0.02)
    zf = F(0, y - 0.13, 1, 0)
    badge(b, m, zf, x, 2.95, 0.42, 0.0)
    letters(b, m, zf, x, 2.35, 0.0, text="P\nO\nL\nI\nT\nI\nE", size=0.27, mat=m.white, space=1.0, depth=0.015)
    b.box("Zuil_light", (x - 0.32, y - 0.135, 3.25), (x + 0.32, y + 0.135, 3.4), m.white)
    # sign out from the wall on the pier between the entrance and the next bay, readable along the street
    xs, z1 = 14.82, 6.1
    b.box("Sign_arm", (xs - 0.04, -1.45, z1 + 1.05), (xs + 0.04, 0.0, z1 + 1.12), m.steel)
    b.box("Sign_arm", (xs - 0.04, -0.06, z1 - 0.1), (xs + 0.04, 0.0, z1 + 1.12), m.steel)
    b.box("Sign", (xs - 0.07, -1.4, z1), (xs + 0.07, -0.3, z1 + 1.0), m.pblue, bevel=0.01)
    for sf in (F(xs - 0.07, 0.0, 0, -1), F(xs + 0.07, -1.7, 0, 1)):
        badge(b, m, sf, 0.85, z1 + 0.68, 0.36, 0.0)
        letters(b, m, sf, 0.85, z1 + 0.16, 0.0, size=0.17, mat=m.white, space=1.05, depth=0.01)
    # bollards along the kerb, none in front of the gate
    for xb in [*np.arange(1.2, 24.6, 1.8), *np.arange(36.0, 59.0, 1.8)]:
        if abs(xb - x) < 0.8:
            continue
        b.box("Bollard", (xb - 0.09, -2.55, z0), (xb + 0.09, -2.37, 0.95), m.steel, bevel=0.04)
        b.box("Bollard_band", (xb - 0.095, -2.555, 0.78), (xb + 0.095, -2.365, 0.84), m.white)
    # barrier (closed) in front of the gate, motor post on the east, card reader on the driver side (west)
    g0, g1 = GATE[0], GATE[1]
    yb = -2.0
    b.box("Boom_post", (g1 + 0.35, yb - 0.2, z0), (g1 + 0.75, yb + 0.2, 1.05), m.white, bevel=0.02)
    b.box("Boom_cap", (g1 + 0.33, yb - 0.22, 1.05), (g1 + 0.77, yb + 0.22, 1.1), m.red)
    n = 10
    for k in range(n):
        xa = g1 + 0.35 - (g1 + 0.35 - (g0 - 0.3)) * k / n
        xc = g1 + 0.35 - (g1 + 0.35 - (g0 - 0.3)) * (k + 1) / n
        b.box("Boom_arm", (xc, yb - 0.04, 0.9), (xa, yb + 0.04, 1.0), m.red if k % 2 == 0 else m.white)
    b.box("Boom_rest", (g0 - 0.45, yb - 0.06, z0), (g0 - 0.35, yb + 0.06, 0.9), m.white)
    b.box("Reader", (g0 - 1.0, -2.55, z0), (g0 - 0.75, -2.3, 1.35), m.steel)
    b.box("Reader_panel", (g0 - 0.76, -2.5, 1.0), (g0 - 0.74, -2.35, 1.3), m.black)
    b.box("Sign_stop", (g0 - 0.95, -2.5, 1.35), (g0 - 0.8, -2.35, 1.75), m.white)
    # cameras: the corners of the block, either side of the gate, the courtyard
    for f_, u, z in ((fr, 1.0, 4.4), (fr, L - 1.0, 4.4), (F(L, 0, 0, 1), 1.0, 4.4), (F(L, DP, -1, 0), 1.0, 4.4),
                     (F(L, DP, -1, 0), L - 1.0, 4.4), (F(0, DP, 0, -1), DP - 1.0, 4.4), (F(0, TW[2], 1, 0), TW[0] + 0.5, 4.2),
                     (F(0, TW[2], 1, 0), TW[1] - 0.5, 4.2), (F(CX1, CY0, -1, 0), 1.0, 4.3),
                     (F(CX0, CY1, 1, 0), 1.0, 4.3), (F(CX0, CY1, 1, 0), CX1 - CX0 - 1.0, 4.3)):
        cctv(b, m, f_, u, z)


def passage(b, m):
    """The gate passage through the tower and the front wing: parabolic vault, klinker floor, open gate leaves and a
    barrier."""
    g0, g1, apex = GATE
    ya, yb = TW[2], CY0
    pts = parabola(g0 - 0.02, g1 + 0.02, apex + 0.02, k=24)     # 2 cm outside the arches (no z-fighting there)
    bm = bmesh.new()
    a = [bm.verts.new((u, ya, z)) for u, z in pts]
    c = [bm.verts.new((u, yb, z)) for u, z in pts]
    for i in range(len(pts) - 1):
        f = bm.faces.new((a[i], a[i + 1], c[i + 1], c[i]))
        mid = f.calc_center_median()
        if (Vector(((g0 + g1) / 2, mid.y, 1.5)) - mid).dot(f.normal) < 0:   # face the inside of the passage
            f.normal_flip()
    bs.uv_world(bm)
    o = bs.mesh_obj("Vault", bm, m.stone, b.coll)
    o.data.shade_smooth()
    b.objs.append(o)
    # thick shell around the vault so nothing of the hollow building shows from the passage
    b.box("Vault_back", (g0 - 0.6, ya + 0.3, 0.0), (g0 - 0.5, yb - 0.3, apex + 0.5), m.room)
    b.box("Vault_back", (g1 + 0.5, ya + 0.3, 0.0), (g1 + 0.6, yb - 0.3, apex + 0.5), m.room)
    b.box("Vault_top", (g0 - 0.6, ya + 0.3, apex + 0.5), (g1 + 0.6, yb - 0.3, apex + 0.6), m.room)
    # floors 2 cm above the street (the grey city ground is at 0: no z-fighting in front of the tower)
    b.box("Passage_floor", (g0, ya, -0.1), (g1, yb, 0.02), m.klinker)
    for s in (-1, 1):                                        # gate leaves, open, standing clear of the vault
        x = g0 + 0.85 if s < 0 else g1 - 0.95
        b.box("Gate_leaf", (x, ya + 0.6, 0.02), (x + 0.1, ya + 3.3, 2.8), m.gatewood)
        b.box("Gate_hinge", (x - 0.02, ya + 0.6, 0.4), (x + 0.12, ya + 0.75, 0.55), m.black)
        b.box("Gate_hinge", (x - 0.02, ya + 0.6, 2.4), (x + 0.12, ya + 0.75, 2.55), m.black)
    yb_ = TW[3] + 1.0                                        # barrier inside the passage, arm up
    b.box("Barrier_post", (g1 - 1.6, yb_ - 0.2, 0.02), (g1 - 1.2, yb_ + 0.2, 1.0), m.white)
    for k in range(4):                                       # red/white arm, standing upright
        b.box("Barrier_arm", (g1 - 1.45, yb_ - 0.05, 1.0 + 0.5 * k), (g1 - 1.35, yb_ + 0.05, 1.5 + 0.5 * k),
              m.red if k % 2 == 0 else m.white)


def courtyard(b, m, rng):
    """Klinker floor, parking bays along the east and west walls, bikes and bins by the side door."""
    b.box("Court_floor", (CX0, CY0, -0.1), (CX1, CY1, 0.02), m.klinker)
    cars = []
    for side, x0, x1 in (("w", CX0 + 0.5, CX0 + 5.5), ("e", CX1 - 5.5, CX1 - 0.5)):
        ys = np.arange(CY0 + 3.0, CY1 - 3.0 + 0.01, 2.6)
        for y in ys:
            b.box("Bay_line", (x0, y - 0.05, 0.02), (x1, y + 0.05, 0.024), m.line)
        for k, (ya, yb) in enumerate(zip(ys, ys[1:])):
            if (side == "e" and k in (0, 1, 3, 5)) or (side == "w" and k in (1, 2)):
                # a parked police car: nose to the wall (car models have the nose along +x)
                cars.append((float(x0 + x1) / 2, float(ya + yb) / 2, 0.0 if side == "e" else 180.0))
    sp_m = street_props.materials()
    for k in range(5):
        b.objs += street_props.bike(f"Court_bike{k}", (CX0 + 9.0 + 0.7 * k, CY1 - 0.6, 0.02), math.radians(90),
                                    6.0 + rng.uniform(-3, 3), [(0.05, 0.05, 0.06), (0.10, 0.12, 0.20),
                                                               (0.30, 0.04, 0.03)][k % 3], sp_m, b.coll, rng)
    for k in range(2):
        b.box("Court_bin", (CX1 - 3.0 + 1.0 * k, CY1 - 1.0, 0.02), (CX1 - 2.2 + 1.0 * k, CY1 - 0.2, 1.1), m.bin,
              bevel=0.03)
    return cars


def build(coll, mats, rng):
    m = M(mats)
    b = B(coll)
    # outer facades (ccw, outside on the right): front in two parts beside the tower, east, back, west
    def front_special(i, c):                               # public entrance: glass front over the 2nd and 3rd bay
        return {1: "pui", 2: "pui2"}.get(i)

    facade(b, m, F(0, 0, 1, 0), 0.0, TW[0], rng, ext=(True, False), special=front_special)
    facade(b, m, F(0, 0, 1, 0), TW[1], L, rng, ext=(False, True))
    facade(b, m, F(L, 0, 0, 1), T, DP - T, rng, ext=(False, False))
    facade(b, m, F(L, DP, -1, 0), 0.0, L, rng)
    facade(b, m, F(0, DP, 0, -1), T, DP - T, rng, ext=(False, False))
    # courtyard facades (clockwise, the court on the right)
    inner = dict(court=True, ext=(False, False))
    facade(b, m, F(CX1, CY0, -1, 0), 0.0, CX1 - CX0, rng, gate=(CX1 - GATE[1], CX1 - GATE[0]), **inner)
    garages = {1, 3, 5, 7}
    facade(b, m, F(CX0, CY1, 1, 0), 0.0, CX1 - CX0, rng, special=lambda i, c: "garage" if i in garages else None,
           **inner)
    facade(b, m, F(CX0, CY0, 0, 1), 0.0, CY1 - CY0, rng, special=lambda i, c: "door" if i == 3 else None, **inner)
    facade(b, m, F(CX1, CY1, 0, -1), 0.0, CY1 - CY0, rng, **inner)
    roof(b, m)
    tower(b, m, rng)
    passage(b, m)
    street(b, m)
    cars = courtyard(b, m, rng)
    return b, m, cars


def context(coll):
    """For the Blender renders only: the streets round the block, pavement, a few grey neighbours."""
    asf = bs.lib("asfalt", "Ctx_asfalt", dirt=0.3, wear=0.3)
    tiles = bs.lib("stoeptegels", "Ctx_stoep", dirt=0.4, wear=0.3)
    grey = bs.simple("Ctx_grey", (0.30, 0.22, 0.18), 0.85)
    out = [bs.slab("Ctx_road", (-200, -200, -0.15), (260, 250, -0.12), asf, coll=coll),
           bs.slab("Ctx_pave", (-4.0, -4.5, -0.12), (L + 4.0, DP + 4.0, 0.0), tiles, coll=coll)]
    for lo, hi in (((-60, 5, 0), (-14, 45, 18)), ((-12, -90, 0), (40, -50, 16)), ((50, -90, 0), (110, -16, 20)),
                   ((L + 12, -10, 0), (L + 60, 60, 17)), ((-10, DP + 12, 0), (70, DP + 60, 19))):
        out.append(bs.slab("Ctx_block", lo, hi, grey, coll=coll))
    return out


def export(b, cars):
    """The whole building as one Nanite mesh in the CITY frame of assets/city/stadsplan_v2.json -> unreal/export/politie/."""
    sys.path.insert(0, str(ROOT / "tools" / "street"))
    import export_ue
    plan = json.loads((ROOT / "assets" / "city" / "stadsplan_v2.json").read_text(encoding="utf-8"))
    poly = next(p["poly"] for p in plan["buildings"] if p["id"] == "politie_hoofd")
    # poly: back-left, front-left (west), front-right (east), back-right; local x runs front-left -> front-right
    fl, fr = Vector((*poly[1], 0.0)), Vector((*poly[2], 0.0))
    theta = math.atan2(fr.y - fl.y, fr.x - fl.x)
    to_city = Matrix.Translation(fl) @ Matrix.Rotation(theta, 4, "Z")
    assert abs((fr - fl).length - L) < 0.1, "plan front differs from the model"
    assert abs((Vector((*poly[0], 0.0)) - fl).length - DP) < 0.1, "plan depth differs from the model"
    objs = [o for o in b.objs if o.type in ("MESH", "CURVE", "FONT") and o.name in bpy.data.objects]
    out = ROOT / "unreal" / "export" / "politie"
    out.mkdir(parents=True, exist_ok=True)
    real = export_ue.realize_all({"politie": objs})
    real["politie"] = [(me, to_city @ mw) for me, mw in real["politie"]]
    info = dict(yaw_deg=math.degrees(theta), lamps=[], materials={}, triangles={},
                cars=[[*(to_city @ Vector((x, y, 0.0)))[:3], yaw + math.degrees(theta)] for x, y, yaw in cars])
    used = sorted({mt.name for me, _ in real["politie"] for mt in me.materials if mt})
    infos = {n: export_ue.material_info(bpy.data.materials[n]) for n in used}
    q, rename = 0.02, {}
    while True:     # Nanite: at most 64 material slots per mesh, merge look-alikes (as basis.py)
        canon = {}
        rename = {n: canon.setdefault(json.dumps(json.loads(json.dumps(infos[n], default=str),
                                                            parse_float=lambda v: round(float(v) / q) * q),
                                                 sort_keys=True), n) for n in used}
        if len(canon) <= 60:
            break
        q *= 1.6
    info["triangles"]["politie"] = export_ue.export_group("politie", real["politie"], out, rename)
    info["materials"].update({n: infos[n] for n in set(rename.values())})
    assert all(info["materials"].values()), "empty material info"
    (out / "politie.json").write_text(json.dumps(info, indent=1, default=str), encoding="utf-8")
    print(f"[politie] export: {info['triangles']} triangles, {len(info['materials'])} materials, {len(cars)} cars",
          flush=True)


def main():
    a = parse()
    sc = st.setup(argparse.Namespace(samples=a.samples))
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    mats = gevel.materials()
    coll = sc.collection
    rng = random.Random(1925)
    b, m, cars = build(coll, mats, rng)
    print(f"[politie] {len(b.objs)} parts, {len(cars)} parking places with cars", flush=True)
    if a.export:
        export(b, cars)
    ctx = context(coll)
    for k, (x, y, yaw) in enumerate(cars):          # stand-in cars for the renders (white boxes, the real ones in UE)
        o = bs.slab(f"Ctx_car{k}", (x - 2.4, y - 0.9, 0.15), (x + 2.4, y + 0.9, 1.45), m.white, coll=coll, bevel=0.2)
        ctx.append(o)
        for j in range(8):                          # blue/orange striping along the sides, light bar on the roof
            ctx.append(bs.slab(f"Ctx_stripe{k}_{j}", (x - 2.4 + 0.6 * j, y - 0.92, 0.55), (x - 1.8 + 0.6 * j, y + 0.92, 0.78),
                               m.pblue if j % 2 == 0 else m.orange, coll=coll))
        ctx.append(bs.slab(f"Ctx_bar{k}", (x - 0.15, y - 0.55, 1.45), (x + 0.15, y + 0.55, 1.55), m.blue, coll=coll))
    nrng = np.random.default_rng(7)
    resx, resy = (int(v) for v in a.res.split("x"))
    sc.render.resolution_x, sc.render.resolution_y = resx, resy
    meta = dict(building="politie_hoofd", size=[L, DP], eaves=E, tower=TT)
    cams = {   # name: (location, target, focal), local m
        "straat": ((14.0, -42.0, 1.7), (30.0, 0.0, 16.0), 24),
        "hoek": ((-28.0, -30.0, 1.7), (12.0, 10.0, 10.0), 24),
        "poort": ((30.0, -9.0, 1.7), (30.0, 6.0, 3.0), 24),
        "ingang": ((1.5, -10.0, 1.7), (10.7, 0.0, 2.8), 24),
        "binnenplaats": ((30.0, 13.5, 1.7), (36.0, 37.0, 5.0), 18),
        "toren": ((40.0, 30.0, 1.7), (30.0, 3.0, 25.0), 20),
        "lucht": ((-70.0, -90.0, 90.0), (30.0, 25.0, 8.0), 35),
    }
    want = list(cams) if a.cams == "all" else [c for c in a.cams.split(",") if c != "none"]
    for name in want:
        loc, tgt, f = cams[name]
        st.camera(sc, name, loc, tgt, f)
        st.render(sc, name, out, nrng, a.look, meta)
    if a.save:
        p = ROOT / "assets" / "buildings" / "politie.blend"
        p.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(p))


if __name__ == "__main__":
    main()
