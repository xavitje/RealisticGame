"""Stad stap 3, derde gebouw: het museum, de oude beurs uit 1890, aan de noordkant van de Keizersgracht (west). De basis
van de crew kijkt er over het water recht op. Eerst de buitenkant, de hal onder het glazen dak en het laadperron (M4 speelt
later in één vleugel; de zalen komen dan).

Run: blender -b --factory-startup -P tools/buildings/museum.py -- [--samples 128] [--res 1920x1080] [--cams all]
         [--out renders/stad/museum] [--save] [--export]
--export writes unreal/export/museum/ (museum.fbx + museum.json, city frame).

Layout (local m): 64 x 100 m, x along the canal front (west -> east), y from the front (y = 0, facing -y = the canal)
to the back (y = 100, the loading dock). Wings 14 m deep round the old trading hall (36 x 72 m) under a glass saddle
roof. Eclectic 1890 style: red brick, white stone bands and arches, a stone plinth with barred cellar windows at the
canal (the kelder), a raised bel-etage with tall round-arched windows, square windows above, a slate ring roof.
Corner pavilions (9 m, 0.6 m proud, a storey higher, slate pyramid roofs) and a centre front with stone pilasters, a
broad stair to the arched entrance, the name band and a pediment with a round window. At the back a loading dock.
Shares the wall/box helpers of politie.py.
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
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
sys.path.insert(0, str(ROOT / "tools" / "props"))
import schilderijen  # noqa: E402
import politie as pol  # noqa: E402  (also puts tools/facade, room, ... on the path)
from politie import B, F, T, window  # noqa: E402

bs, st, gevel = pol.bs, pol.st, pol.gevel

L, DP, WING = 64.0, 100.0, 14.0
ART = []                 # (painting or None, wall point, yaw) in the order painting() is called
TABLES = []              # the same for the paintings that lie on the workshop tables
PL = 1.6                 # plinth top = bel-etage floor (the kelder is under it)
F1 = 7.6                 # first floor
E = 13.8                 # top of the wing walls
EP = 17.0                # top of the corner pavilions
ER = 19.5                # top of the centre front (then the pediment)
PAV, PP = 9.0, 0.6       # corner pavilion width, how far it stands proud
RX0, RX1, RP = 24.0, 40.0, 1.5    # centre front x range, how far it stands proud
PITCH = 4.0
RISE, OVER = 5.0, 0.4
CX0, CX1, CY0, CY1 = WING, L - WING, WING, DP - WING
DOCK = (26.0, 38.0)      # loading dock at the back


def parse():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--samples", type=int, default=128)
    ap.add_argument("--res", default="1920x1080")
    ap.add_argument("--cams", default="all")
    ap.add_argument("--out", default=str(ROOT / "renders" / "stad" / "museum"))
    ap.add_argument("--look", default="AgX - Medium High Contrast")
    ap.add_argument("--save", action="store_true")
    ap.add_argument("--export", action="store_true", help="also write unreal/export/museum/ (--cams none: no renders)")
    return ap.parse_args(argv)


class M:
    def __init__(self, mats):
        self.brick = bs.lib("baksteen", "Mus_brick", color=(0.70, 0.40, 0.33), dirt=0.4, wear=0.2)
        self.stone = bs.lib("beton", "Mus_stone", color=(0.86, 0.83, 0.76), dirt=0.5, wear=0.3)
        self.blue = mats["blue"]                                    # hardsteen plinth and steps
        self.frame = bs.lib("hout_geverfd", "Mus_frame", color=(0.80, 0.78, 0.70), wear=0.3, dirt=0.3, paint=1.0)
        self.door = bs.lib("hout_geverfd", "Mus_door", color=(0.18, 0.08, 0.05), wear=0.3, dirt=0.3, paint=1.0)
        self.dockdoor = bs.lib("hout_geverfd", "Mus_dockdoor", color=(0.25, 0.27, 0.28), wear=0.4, dirt=0.4, paint=1.0)
        self.slate = bs.lib("dakpannen", "Mus_slate", color=(0.20, 0.21, 0.24), dirt=0.3, wear=0.2)
        self.iron = bs.simple("Mus_iron", (0.03, 0.035, 0.03), 0.5, metallic=0.6)
        self.zinc = bs.simple("Mus_zinc", (0.42, 0.43, 0.44), 0.45, metallic=0.8, noise=0.1)
        self.gold = bs.simple("Mus_gold", (0.70, 0.52, 0.22), 0.3, metallic=1.0)
        self.floor = bs.lib("beton", "Mus_hallfloor", color=(0.70, 0.66, 0.60), dirt=0.3, wear=0.3)
        self.glass = mats["glass"]
        self.room = mats["room"]
        self.blind = bs.simple("Mus_blind", (0.72, 0.70, 0.64), 0.8)     # window() draws blinds with m.blind
        self.wall = bs.simple("Mus_wall", (0.78, 0.76, 0.71), 0.85)            # painted plaster inside
        self.wood = bs.lib("hout_geverfd", "Mus_wood", color=(0.30, 0.17, 0.09), wear=0.2, dirt=0.2, paint=0.3)
        self.marble = bs.simple("Mus_marble", (0.86, 0.85, 0.82), 0.25, noise=0.08, scale=3.0)
        self.red = bs.simple("Mus_banner", (0.42, 0.03, 0.05), 0.8)
        self.rubber = bs.simple("Mus_rubber", (0.025, 0.025, 0.025), 0.8)
        self.yellow = bs.simple("Mus_yellow", (0.85, 0.62, 0.02), 0.5)
        self.steel = bs.simple("Mus_steel", (0.35, 0.36, 0.37), 0.4, metallic=0.9, noise=0.15, scale=8.0)
        self.green = bs.simple("Mus_green", (0.02, 0.5, 0.05), 0.4)
        self.white = bs.simple("Mus_white", (0.85, 0.85, 0.83), 0.5)
        # the rooms (redesign): floors, painted walls, canvases, furniture
        self.parquet = bs.lib("hout_kaal", "Mus_parquet", color=(0.42, 0.26, 0.14), dirt=0.1, wear=0.2)
        self.oak = bs.simple("Mus_oak", (0.66, 0.50, 0.32), 0.45, noise=0.18, scale=5.0)     # shop: light oak (the plank texture stays dark)
        self.shopwhite = bs.simple("Mus_shopwhite", (0.92, 0.92, 0.90), 0.35)                       # shop millwork
        self.accent = bs.simple("Mus_accent", (0.13, 0.25, 0.30), 0.8)                              # shop back panels
        self.ceiling = bs.simple("Mus_ceiling", (0.88, 0.87, 0.84), 0.9)
        self.tile = bs.simple("Mus_tile", (0.80, 0.84, 0.84), 0.2)
        # toilets (Rafi 13-12 redesign): glazed wall tiles on grout, dark floor tiles, anthracite cubicle frames
        self.wc_tile = bs.simple("Mus_wctile", (0.88, 0.88, 0.86), 0.12, noise=0.03, scale=4.0)
        self.grout = bs.simple("Mus_grout", (0.52, 0.52, 0.50), 0.9)
        self.wc_floor = bs.simple("Mus_wcfloor", (0.20, 0.20, 0.21), 0.35, noise=0.12, scale=6.0)
        self.anthracite = bs.simple("Mus_anthracite", (0.06, 0.065, 0.07), 0.45)
        self.sand = bs.simple("Mus_sandwall", (0.62, 0.50, 0.34), 0.9)
        self.sand_stone = bs.simple("Mus_sandstone", (0.72, 0.60, 0.42), 0.85, noise=0.15, scale=6.0)
        self.red_wall = bs.simple("Mus_redwall", (0.40, 0.07, 0.06), 0.85)
        self.green_wall = bs.simple("Mus_greenwall", (0.10, 0.22, 0.16), 0.85)
        self.canvas = [bs.simple(f"Mus_canvas{i}", c, 0.6, noise=0.25, scale=12.0) for i, c in enumerate(
            ((0.45, 0.55, 0.65), (0.75, 0.58, 0.30), (0.30, 0.20, 0.10), (0.12, 0.22, 0.12), (0.04, 0.035, 0.03),
             (0.80, 0.62, 0.48), (0.45, 0.05, 0.05)))]
        self.screen = bs.simple("Mus_screen", (0.03, 0.08, 0.14), 0.15)
        self.locker = bs.simple("Mus_locker", (0.30, 0.36, 0.42), 0.45, metallic=0.5)
        self.leather = bs.simple("Mus_leather", (0.10, 0.05, 0.03), 0.45)
        self.velvet = bs.simple("Mus_velvet", (0.30, 0.02, 0.04), 0.95)
        self.blue_steel = bs.simple("Mus_bluesteel", (0.05, 0.15, 0.40), 0.5, metallic=0.5)
        self.orange = bs.simple("Mus_orange", (0.85, 0.30, 0.02), 0.5)
        self.crate = bs.lib("hout_kaal", "Mus_crate", color=(0.62, 0.48, 0.30), dirt=0.2, wear=0.2)
        self.goods = [self.canvas[6], self.canvas[0], self.canvas[3], self.white, self.canvas[1], self.blue_steel,
                      self.orange, self.green]


def arc(uc, zc, r, a0=0.0, a1=math.pi, k=12):
    return [(uc + r * math.cos(a), zc + r * math.sin(a)) for a in np.linspace(a0, a1, k)]


def arched(b, m, f, c, hw, z0, zs, rng, w=0.14):
    """Round-arched window: rectangle z0..zs, half circle on top (radius hw), stone archivolt and keystone.
    Returns the rectangular hole (c - hw, c + hw, z0, zs + hw) for b.wall()."""
    top = zs + hw
    window(b, m, f, c - hw, c + hw, z0, zs, w, rng, blinds=0.25)
    b.prism("Arch_fill", f, [(c - hw, top + 0.01)] + arc(c, zs, hw, math.pi, 0.0) + [(c + hw, top + 0.01)], 0.0, T,
            m.brick)
    b.prism("Arch_glass", f, arc(c, zs, hw - 0.07, 0.0, math.pi), w + 0.035, w + 0.045, m.glass)
    b.prism("Arch_frame", f, arc(c, zs, hw, 0.0, math.pi) + arc(c, zs, hw - 0.07, math.pi, 0.0), w, w + 0.08, m.frame)
    b.prism("Arch_bar", f, [(c - 0.02, zs), (c + 0.02, zs), (c + 0.02, top - 0.05), (c - 0.02, top - 0.05)], w + 0.02,
            w + 0.06, m.frame)
    b.prism("Archivolt", f, arc(c, zs, hw + 0.28, 0.0, math.pi) + arc(c, zs, hw, math.pi, 0.0), -0.06, 0.02, m.stone)
    b.prism("Keystone", f, [(c - 0.16, top - 0.02), (c + 0.16, top - 0.02), (c + 0.22, top + 0.42),
                            (c - 0.22, top + 0.42)], -0.1, 0.02, m.stone)
    return (c - hw, c + hw, z0, top)


def kelder(b, m, f, c):
    """Low barred cellar window in the stone plinth (the kelder at the canal)."""
    u0, u1, z0, z1 = c - 0.6, c + 0.6, 0.3, 1.2
    b.fbox("Kelder_glass", f, u0, u1, 0.25, 0.26, z0, z1, m.room)
    for u in np.linspace(u0 + 0.12, u1 - 0.12, 5):
        b.fbox("Kelder_bar", f, u - 0.012, u + 0.012, 0.08, 0.11, z0, z1, m.iron)
    b.fbox("Kelder_bar", f, u0, u1, 0.07, 0.12, (z0 + z1) / 2 - 0.015, (z0 + z1) / 2 + 0.015, m.iron)
    return (u0, u1, z0, z1)


def facade(b, m, f, u0, u1, rng, top=E, ext=(True, True), court=False, bays=True, attic=False, skip=(), extra=(),
           open_=()):
    """One wall: stone plinth with cellar windows, brick, bel-etage arched windows, square first floor windows,
    stone bands, stepped stone cornice at `top`. skip = [(ua, ub)]: no bays there (doors, the dock)."""
    holes, low = [], []
    C = 2.0
    n = max(1, round((u1 - u0 - 2 * C) / PITCH)) if bays and u1 - u0 > 4.5 else 0
    p = (u1 - u0 - 2 * C) / n if n else 0
    for i in range(n):
        c = u0 + C + p * (i + 0.5)
        if any(a - 1.2 < c < bb + 1.2 for a, bb in skip):
            continue
        if not court:
            low.append(kelder(b, m, f, c))
        holes.append(arched(b, m, f, c, 0.95, 2.4, 5.9, rng))
        b.fbox("Sill", f, c - 1.05, c + 1.05, -0.08, 0.16, 2.3, 2.42, m.stone)
        holes.append((c - 0.85, c + 0.85, 8.5, 11.7))
        window(b, m, f, c - 0.85, c + 0.85, 8.5, 11.7, 0.14, rng)
        b.fbox("Sill", f, c - 0.95, c + 0.95, -0.08, 0.16, 8.4, 8.52, m.stone)
        b.fbox("Lintel", f, c - 1.0, c + 1.0, -0.08, T, 11.7, 12.1, m.stone)
        if attic:
            holes.append((c - 0.7, c + 0.7, 14.6, 15.9))
            window(b, m, f, c - 0.7, c + 0.7, 14.6, 15.9, 0.14, rng)
    holes += list(extra)
    e = [0.35 if x else 0.0 for x in ext]
    b.wall("Wall", f, u0, u1, PL + 0.3, top - 0.7, holes, m.brick)
    pl = [h for h in holes if h[2] < PL + 0.3]
    if not court:            # in the hall the plinth is under the floor
        b.wall("Plinth", f, u0 - (0.08 if ext[0] else 0), u1 + (0.08 if ext[1] else 0), 0.0, PL, low + pl, m.blue,
               w0=-0.08)
    b.wall("Plinth_cap", f, u0 - (0.12 if ext[0] else 0), u1 + (0.12 if ext[1] else 0), PL, PL + 0.3, pl, m.stone,
           w0=-0.12)
    for za in (F1 - 0.2, top - 3.0) if attic else (F1 - 0.2,):
        b.wall("Band", f, u0 - (0.08 if ext[0] else 0), u1 + (0.08 if ext[1] else 0), za, za + 0.3,
               [h for h in holes if h[2] < za + 0.3 and h[3] > za], m.stone, w0=-0.08)
    for k, (za, zb, pr) in enumerate(((top - 0.7, top - 0.45, 0.12), (top - 0.45, top - 0.2, 0.24),
                                      (top - 0.2, top, 0.35))):
        g = 0.35 - pr
        b.fbox("Cornice", f, u0 - e[0] + (g if ext[0] else 0), u1 + e[1] - (g if ext[1] else 0), -pr, T, za, zb, m.stone)
    LINES.append((f, u0, u1, holes))            # the rooms behind are real now: plaster inside (lining())
    if attic:                                   # the pavilion attic over the first floor ceiling stays a dark room
        b.wall("Room", f, u0, u1, ZC1 + 0.3, top, [], m.room, w0=T + 0.7, w1=T + 0.75)
        b.wall("Room_floor", f, u0, u1, top - 1.0, top - 0.7, [], m.room, w0=T, w1=T + 0.75)
    return holes


def plain(b, m, f, u0, u1, z0, z1, top_cornice=True):
    """Plain brick wall above the roofs (sides of pavilions and the centre front) with its cornice."""
    b.wall("Wall", f, u0, u1, z0, z1 - 0.7, [], m.brick)
    if top_cornice:
        for za, zb, pr in ((z1 - 0.7, z1 - 0.45, 0.12), (z1 - 0.45, z1 - 0.2, 0.24), (z1 - 0.2, z1, 0.35)):
            b.fbox("Cornice", f, u0, u1, -pr, T, za, zb, m.stone)


def obox(b, n, p0, p1, wd, ht, mat):
    """Oriented box from p0 to p1 (a beam), wd wide (horizontal), ht high."""
    p0, p1 = Vector(p0), Vector(p1)
    ax = p1 - p0
    side = ax.cross(Vector((0, 0, 1)))
    side = side.normalized() * (wd / 2) if side.length > 1e-6 else Vector((wd / 2, 0, 0))
    up = side.cross(ax).normalized() * (ht / 2)
    bm = bmesh.new()
    v = [bm.verts.new(p + s * side + t * up) for p in (p0, p1) for s in (-1, 1) for t in (-1, 1)]
    for q in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)):
        bm.faces.new([v[i] for i in q])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bs.uv_world(bm)
    o = bs.mesh_obj(b.name(n), bm, mat, b.coll)
    b.objs.append(o)
    return o


def mesh(b, n, quads, mat, uv_slope=None):
    """Faces from vertex lists (roofs), outward = up; uv_slope: UVs u along the eave, v up the slope."""
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    for q in quads:
        q = [Vector(v) for v in q]
        f = bm.faces.new([bm.verts.new(v) for v in q])
        e = (q[1] - q[0]).normalized()
        up = Vector((0, 0, 1)) - e * e.z
        nrm = e.cross(q[2] - q[0])
        slope = nrm.cross(e).normalized() if nrm.length > 1e-6 else Vector((0, 0, 1))
        if slope.z < 0:
            slope = -slope
        base = min(q, key=lambda v: v.z)
        for lp in f.loops:
            c = lp.vert.co - base
            lp[uvl].uv = (c.dot(e), c.dot(slope))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        if f.normal.z < 0:
            f.normal_flip()
    o = bs.mesh_obj(b.name(n), bm, mat, b.coll)
    o.data.shade_flat()
    b.objs.append(o)
    return o


def roofs(b, m):
    # ring roof over the wings (hips and valleys at the corners), as the police HQ
    rings = [[(-OVER, -OVER), (L + OVER, -OVER), (L + OVER, DP + OVER), (-OVER, DP + OVER)],
             [(WING / 2, WING / 2), (L - WING / 2, WING / 2), (L - WING / 2, DP - WING / 2), (WING / 2, DP - WING / 2)],
             [(CX0 + OVER, CY0 + OVER), (CX1 - OVER, CY0 + OVER), (CX1 - OVER, CY1 - OVER), (CX0 + OVER, CY1 - OVER)]]
    zs = [E, E + RISE, E]
    quads = []
    for r in (0, 1):
        for i in range(4):
            j = (i + 1) % 4
            a, c = (rings[r], rings[r + 1])
            q = [(*a[i], zs[r]), (*a[j], zs[r]), (*c[j], zs[r + 1]), (*c[i], zs[r + 1])]
            quads.append(q if r == 0 else [q[3], q[2], q[1], q[0]])     # first edge = the low eave
    mesh(b, "Roof", quads, m.slate)
    a0, a1, b0, b1 = -OVER, L + OVER, -OVER, DP + OVER
    c0, c1, d0, d1 = CX0 + OVER, CX1 - OVER, CY0 + OVER, CY1 - OVER
    for lo, hi in (((a0, b0), (a1, d0)), ((a0, d1), (a1, b1)), ((a0, d0), (c0, d1)), ((c1, d0), (a1, d1))):
        b.box("Soffit", (*lo, E - 0.05), (*hi, E - 0.02), m.stone)
    g = 0.12
    b.box("Gutter", (a0 - g, b0 - g, E - 0.1), (a1 + g, b0 + 0.02, E + 0.05), m.zinc)
    b.box("Gutter", (a0 - g, b1 - 0.02, E - 0.1), (a1 + g, b1 + g, E + 0.05), m.zinc)
    b.box("Gutter", (a0 - g, b0, E - 0.1), (a0 + 0.02, b1, E + 0.05), m.zinc)
    b.box("Gutter", (a1 - 0.02, b0, E - 0.1), (a1 + g, b1, E + 0.05), m.zinc)
    # corner pavilions: slate pyramids
    for west in (True, False):
        for front in (True, False):
            (x0, x1), (y0, y1) = pav_box(west, front)
            pav_roof(b, m, x0, x1, y0, y1)
    _rest(b, m)


def pav_roof(b, m, x0, x1, y0, y1):
    o = 0.35
    c = (x0 + x1) / 2, (y0 + y1) / 2
    ring = [(x0 - o, y0 - o), (x1 + o, y0 - o), (x1 + o, y1 + o), (x0 - o, y1 + o)]
    mesh(b, "Pav_roof", [[(*ring[i], EP), (*ring[(i + 1) % 4], EP), (*c, EP + 6.5)] for i in range(4)], m.slate)
    b.box("Pav_finial", (c[0] - 0.06, c[1] - 0.06, EP + 6.3), (c[0] + 0.06, c[1] + 0.06, EP + 8.0), m.gold)


def _rest(b, m):
    # centre front: saddle roof behind the pediment, hipped at the back
    o, yb = 0.35, CY0 + 0.4
    xm, top = (RX0 + RX1) / 2, ER + 4.5
    fl, fr, bl, br = (RX0 - o, -RP - o, ER), (RX1 + o, -RP - o, ER), (RX0 - o, yb, ER), (RX1 + o, yb, ER)
    rf, rb = (xm, -RP - o, top), (xm, yb - (RX1 - RX0) / 2 - o, top)
    mesh(b, "Centre_roof", [[fr, br, rb, rf], [bl, fl, rf, rb], [br, bl, rb]], m.slate)
    # the hall: glass saddle roof on iron rafters and purlins (ridge along y)
    gx0, gx1, gz, gtop = CX0 + OVER, CX1 - OVER, E + 0.05, E + 6.0
    CY0_, CY1_ = CY0 + OVER, CY1 - OVER
    xm = (gx0 + gx1) / 2
    for s in (-1, 1):
        xe = gx0 if s < 0 else gx1
        mesh(b, "Hall_glass", [[(xe, CY0_, gz), (xe, CY1_, gz), (xm, CY1_, gtop), (xm, CY0_, gtop)]], m.glass)
        for y in np.arange(CY0_, CY1_ + 0.01, 2.4):                       # rafters
            obox(b, "Hall_rafter", (xe, y, gz + 0.06), (xm, y, gtop + 0.06), 0.08, 0.12, m.iron)
        for t in np.linspace(0.0, 1.0, 6):                               # purlins
            x, z = xe + (xm - xe) * t, gz + (gtop - gz) * t + 0.08
            obox(b, "Hall_purlin", (x, CY0_, z), (x, CY1_, z), 0.06, 0.06, m.iron)
    for y in (CY0_, CY1_):                                                 # glass gable ends
        f = F(gx0, y, 1, 0)
        b.prism("Hall_gable", f, [(0.0, gz), (gx1 - gx0, gz), (xm - gx0, gtop)], -0.01, 0.01, m.glass)
    for k, (cx, cy) in enumerate(((WING / 2, 30), (WING / 2, 70), (L - WING / 2, 30), (L - WING / 2, 70))):
        b.box("Chimney", (cx - 0.5, cy - 0.9, E + RISE - 1.3), (cx + 0.5, cy + 0.9, E + RISE + 1.4), m.brick)
        b.box("Chimney_cap", (cx - 0.6, cy - 1.0, E + RISE + 1.4), (cx + 0.6, cy + 1.0, E + RISE + 1.55), m.stone)


def centre(b, m, rng):
    """Centre front: four stone pilasters, broad stair to the arched entrance, name band, pediment with oculus."""
    f = F(RX0, -RP, 1, 0)
    w = RX1 - RX0
    door = (w / 2 - 1.8, w / 2 + 1.8)
    holes = [(door[0], door[1], PL, PL + 4.6 + 1.8)]
    holes.append(arched(b, m, f, 3.0, 0.95, 2.4, 5.9, rng))
    holes.append(arched(b, m, f, w - 3.0, 0.95, 2.4, 5.9, rng))
    for c in (3.0, w / 2, w - 3.0):
        holes.append((c - 0.85, c + 0.85, 8.5, 11.7))
        window(b, m, f, c - 0.85, c + 0.85, 8.5, 11.7, 0.14, rng)
        b.fbox("Lintel", f, c - 1.0, c + 1.0, -0.08, T, 11.7, 12.1, m.stone)
    # the entrance: arch fill, double door, fanlight
    dz = PL + 4.6
    b.prism("Arch_fill", f, [(door[0], dz + 1.81)] + arc(w / 2, dz, 1.8, math.pi, 0.0) + [(door[1], dz + 1.81)],
            0.0, T, m.brick)
    b.prism("Archivolt", f, arc(w / 2, dz, 2.15, 0.0, math.pi) + arc(w / 2, dz, 1.8, math.pi, 0.0), -0.1, 0.02,
            m.stone)
    b.prism("Fanlight", f, arc(w / 2, dz, 1.75, 0.0, math.pi), 0.3, 0.31, m.glass)
    # the two oak leaves move (museum_voordeur, door_leaves()): open in opening hours, locked after closing (Rafi 13-12)
    public_pair(f, door[0] + 0.03, door[1] - 0.03, 0.36, PL, dz - PL, "museum_voordeur")
    b.fbox("Door_transom", f, door[0], door[1], 0.25, 0.42, dz - 0.05, dz + 0.1, m.stone)
    # the stair: 8 steps from the quay up to the bel-etage, as wide as the centre front
    n = 8
    for k in range(n):
        b.fbox("Stair", f, -0.3, w + 0.3, -(n - k) * 0.36, -0.08, 0.0, PL * (k + 1) / n - 0.005, m.blue, bevel=0.01)
    for x in (-0.3, w - 0.3):                                            # stair cheeks with lanterns
        b.fbox("Stair_cheek", f, x - 0.3, x + 0.6, -n * 0.36 - 0.1, -0.08, 0.0, PL + 0.5, m.stone)
        b.fbox("Lantern_post", f, x + 0.1, x + 0.2, -n * 0.36 + 0.3, -n * 0.36 + 0.4, PL + 0.5, PL + 2.6, m.iron)
        b.fbox("Lantern", f, x - 0.05, x + 0.35, -n * 0.36 + 0.15, -n * 0.36 + 0.55, PL + 2.6, PL + 3.2, m.glass)
        b.fbox("Lantern_cap", f, x - 0.1, x + 0.4, -n * 0.36 + 0.1, -n * 0.36 + 0.6, PL + 3.2, PL + 3.3, m.iron)
    # walls, bands, pilasters, name, cornice, pediment
    b.wall("Wall", f, 0.0, w, PL + 0.3, ER - 0.7, holes, m.brick)
    b.wall("Plinth", f, -0.08, w + 0.08, 0.0, PL, [h for h in holes if h[2] < PL], m.blue, w0=-0.08)
    b.wall("Plinth_cap", f, -0.12, w + 0.12, PL, PL + 0.3, [h for h in holes if h[2] < PL + 0.3], m.stone, w0=-0.12)
    b.wall("Band", f, -0.08, w + 0.08, F1 - 0.2, F1 + 0.1, [h for h in holes if h[2] < F1 + 0.1 and h[3] > F1 - 0.2],
           m.stone, w0=-0.08)
    for u in (1.2, w / 2 - 2.6, w / 2 + 2.0, w - 1.8):
        b.fbox("Pilaster", f, u, u + 0.6, -0.25, 0.0, PL + 0.3, ER - 0.7, m.stone)
        b.fbox("Pilaster_cap", f, u - 0.08, u + 0.68, -0.33, 0.0, ER - 1.0, ER - 0.7, m.stone)
    b.fbox("Name_band", f, w / 2 - 5.0, w / 2 + 5.0, -0.1, T, 13.0, 14.6, m.stone)
    cu = bpy.data.curves.new("Name_MUSEUM", "FONT")
    cu.body, cu.size, cu.extrude, cu.align_x, cu.space_character = "MUSEUM", 0.8, 0.04, "CENTER", 1.15   # fits between the inner pilasters (4 m)
    o = bpy.data.objects.new("Name_MUSEUM", cu)
    b.coll.objects.link(o)
    o.data.materials.append(m.gold)
    o.location = f.p(w / 2, -0.15, 13.5)
    o.rotation_euler = (math.radians(90), 0.0, 0.0)
    b.objs.append(o)
    for za, zb, pr in ((ER - 0.7, ER - 0.45, 0.12), (ER - 0.45, ER - 0.2, 0.24), (ER - 0.2, ER, 0.35)):
        b.fbox("Cornice", f, -pr, w + pr, -pr, T, za, zb, m.stone)
    top = ER + 4.5
    b.prism("Pediment", f, [(-0.35, ER), (w + 0.35, ER), (w / 2, top)], -0.2, T, m.stone)
    b.prism("Pediment_field", f, [(0.6, ER + 0.3), (w - 0.6, ER + 0.3), (w / 2, top - 0.55)], -0.25, -0.2, m.brick)
    b.disc("Oculus_ring", f, w / 2, ER + 1.8, 1.0, -0.32, -0.25, m.stone, segs=32)
    b.disc("Oculus", f, w / 2, ER + 1.8, 0.75, -0.34, -0.32, m.glass, segs=32)
    LINES.append((f, 0.0, w, holes))
    # its sides: the returns in front of the wings and the high walls over the front wing roof
    for x, d in ((RX0, -1), (RX1, 1)):
        fs = F(x, -RP if d > 0 else 0.0, 0, 1) if d > 0 else F(x, 0.0, 0, -1)
        u0, u1 = (T, RP) if d > 0 else (0.0, RP - T)
        facade(b, m, fs, u0, u1, rng, top=ER, ext=(False, False), bays=False)
        fw = F(x, 0.0, 0, 1) if d > 0 else F(x, CY0, 0, -1)
        plain(b, m, fw, 0.0, CY0, E - 0.7, ER)
    plain(b, m, F(RX1, CY0, -1, 0), 0.0, RX1 - RX0, E - 0.7, ER)       # its back over the courtyard face


def pav_box(west, front):
    return ((-PP, PAV) if west else (L - PAV, L + PP)), ((-PP, PAV) if front else (DP - PAV, DP + PP))


def pavilion(b, m, rng, west, front):
    """Corner pavilion, PP proud of both the wings it ends: two facades with windows outside, and on the two inner
    sides a short return (where it stands proud) and a plain wall over the wing roof."""
    (xa, xb), (ya, yb) = pav_box(west, front)
    cs = [(xa, ya), (xb, ya), (xb, yb), (xa, yb)]
    for k in range(4):
        (ax, ay), (bx, by) = cs[k], cs[(k + 1) % 4]
        n = math.hypot(bx - ax, by - ay)
        d = ((bx - ax) / n, (by - ay) / n)
        f = F(ax, ay, *d)
        u0, u1 = (0.0, n) if k % 2 == 0 else (T, n - T)
        outer = (k == 0 and front) or (k == 2 and not front) or (k == 3 and west) or (k == 1 and not west)
        if outer:
            shop = not west and front and k == 1          # the shop exit to the side street
            c = (u0 + u1) / 2
            hole = (c - 0.9, c + 0.9, PL, PL + 3.2)
            facade(b, m, f, u0, u1, rng, top=EP, attic=True, ext=(True, True) if k % 2 == 0 else (False, False),
                   skip=[(c - 0.1, c + 0.1)] if shop else (), extra=[hole] if shop else ())
            if shop:
                shop_door(b, m, f, *hole)
            continue
        # which part of this inner side is inside the main block [0, L] x [0, DP] (there the wing roof hides it)
        inside = [u for u in np.linspace(0.0, n, 241) if -1e-6 <= ax + d[0] * u <= L + 1e-6
                  and -1e-6 <= ay + d[1] * u <= DP + 1e-6]
        i0, i1 = max(u0, min(inside)), min(u1, max(inside))
        for a, c in ((u0, i0), (i1, u1)):
            if c - a > 1e-3:
                facade(b, m, f, a, c, rng, top=EP, ext=(False, False), bays=False)
        plain(b, m, f, i0, i1, E - 0.7, EP)


def public_pair(f, ua, ub, w, z, h, mesh):
    """Two leaves hinged at ua and ub (facade u) meeting in the middle, w deep in the wall, opening inwards. Each leaf
    lies along +dir from its hinge: the left one along the facade, the right one against it (it opens the other way)."""
    use = f.p((ua + ub) / 2, -0.9, z)
    for u, sgn in ((ua, 1.0), (ub, -1.0)):
        PUBLIC_DOORS.append(dict(kind="hinged", mesh=mesh, pos=list(f.p(u, w, z)), dir=list(f.d * sgn), width=(ub - ua) / 2,
                                 height=h, use_pos=list(use), public=True, code=False, card=0,
                                 open_angle=-95.0 if sgn > 0 else 95.0))


def shop_door(b, m, f, a, d, z0, z1):
    """Glass double door of the shop to the side street, a stone surround and steps down to the street."""
    for u in (a - 0.25, d):
        b.fbox("Door_surround", f, u, u + 0.25, -0.12, T, z0, z1 + 0.25, m.stone)
    b.fbox("Door_surround", f, a - 0.25, d + 0.25, -0.15, T, z1, z1 + 0.35, m.stone)
    b.fbox("Shop_door_frame", f, a, d, 0.15, 0.25, z1 - 0.08, z1, m.iron)
    public_pair(f, a + 0.02, d - 0.02, 0.2, z0, z1 - 0.08 - z0, "museum_winkeldeur")      # glass leaves, door_leaves()
    n = 6
    for k in range(n):                                     # steps down to the street
        b.fbox("Shop_step", f, a - 0.4, d + 0.4, -(n - k) * 0.3, 0.0, 0.0, z0 * (k + 1) / n, m.blue)
    b.fbox("Shop_canopy", f, a - 0.5, d + 0.5, -1.4, 0.0, z1 + 0.5, z1 + 0.62, m.zinc)
    pol.letters(b, m, f, (a + d) / 2, z1 + 0.66, -1.2, text="MUSEUMWINKEL", size=0.22, mat=m.gold, space=1.05,
                depth=0.02)


DOOR_W, DOOR_Z0, DOOR_Z1 = 3.6, 1.2, 5.0      # dock doors: width, sill (= platform), top


def dock(b, m, f, u0, u1):
    """Loading dock at the back: a raised platform with dock levelers, two roller door openings with black dock
    shelters, numbers, traffic lights and lamps, yellow bumpers and guard posts, truck lanes on the street, and a
    loading room behind the doors with the opening buttons. The door leaves are separate (doors in museum.json, made
    by door_leaves()), so they can roll up in the game. Returns (holes, open_, doors) for the back facade."""
    holes, doors = [], []
    for k, c in enumerate((u0 + 3.0, u1 - 3.0)):
        a, d = c - DOOR_W / 2, c + DOOR_W / 2
        holes.append((a, d, DOOR_Z0, DOOR_Z1 + 0.4))
        b.fbox("Dock_lintel", f, a - 0.2, d + 0.2, -0.08, T, DOOR_Z1, DOOR_Z1 + 0.4, m.stone)
        b.fbox("Dock_rail", f, a - 0.08, a, 0.2, 0.42, DOOR_Z0, DOOR_Z1, m.steel)            # guide rails
        b.fbox("Dock_rail", f, d, d + 0.08, 0.2, 0.42, DOOR_Z0, DOOR_Z1, m.steel)
        # dock shelter: black padded frame round the opening, 0.6 m out from the wall
        b.fbox("Shelter", f, a - 0.6, a, -0.6, -0.02, DOOR_Z0, DOOR_Z1 + 0.6, m.rubber, bevel=0.03)
        b.fbox("Shelter", f, d, d + 0.6, -0.6, -0.02, DOOR_Z0, DOOR_Z1 + 0.6, m.rubber, bevel=0.03)
        b.fbox("Shelter", f, a, d, -0.6, -0.02, DOOR_Z1 + 0.05, DOOR_Z1 + 0.6, m.rubber, bevel=0.03)
        for z in np.arange(DOOR_Z0 + 0.4, DOOR_Z1, 0.9):                                 # yellow guide stripes
            for x in (a - 0.6, d + 0.55):
                b.fbox("Shelter_mark", f, x, x + 0.05, -0.62, -0.6, z, z + 0.35, m.yellow)
        b.fbox("Dock_number", f, c - 0.4, c + 0.4, -0.64, -0.6, DOOR_Z1 + 0.15, DOOR_Z1 + 0.5, m.yellow)
        pol.letters(b, m, f, c, DOOR_Z1 + 0.2, -0.64, text=f"0{k + 1}", size=0.28, mat=m.iron, space=1.0, depth=0.01)
        # dock leveler: a steel plate in the platform before the door, yellow/black edge
        b.fbox("Leveler", f, a + 0.1, d - 0.1, -3.0, -0.6, DOOR_Z0 - 0.02, DOOR_Z0 + 0.01, m.steel)
        for i in range(8):
            u = a + 0.1 + i * (DOOR_W - 0.2) / 8
            b.fbox("Leveler_edge", f, u, u + (DOOR_W - 0.2) / 8, -3.06, -2.98, DOOR_Z0 - 0.1, DOOR_Z0 + 0.012,
                   m.yellow if i % 2 == 0 else m.iron)
        for x in (a - 0.45, d + 0.15):                                                   # bumpers under it
            b.fbox("Bumper", f, x, x + 0.3, -3.25, -3.05, 0.55, 1.05, m.rubber, bevel=0.03)
        # traffic light and lamp beside the door
        b.fbox("Light_box", f, d + 0.75, d + 1.0, -0.15, 0.0, 2.2, 2.75, m.iron)
        b.disc("Light_red", f, d + 0.875, 2.6, 0.07, -0.17, -0.15, m.red, segs=12)
        b.disc("Light_green", f, d + 0.875, 2.35, 0.07, -0.17, -0.15, m.green, segs=12)
        b.fbox("Lamp_arm", f, c - 0.03, c + 0.03, -1.1, 0.0, DOOR_Z1 + 1.0, DOOR_Z1 + 1.06, m.iron)
        b.fbox("Lamp_head", f, c - 0.25, c + 0.25, -1.3, -0.9, DOOR_Z1 + 0.85, DOOR_Z1 + 1.0, m.iron)
        # inside: the button box on the wall of the loading room, right of the door
        b.fbox("Button_box", f, d + 0.5, d + 0.75, T - 0.02, T + 0.1, 2.3, 2.75, m.yellow)
        b.disc("Button_up", f, d + 0.625, 2.62, 0.04, T + 0.1, T + 0.13, m.green, segs=12)
        b.disc("Button_down", f, d + 0.625, 2.45, 0.04, T + 0.1, T + 0.13, m.red, segs=12)
        doors.append(dict(kind="roller", u=c, w=0.33, z=DOOR_Z0, width=DOOR_W, height=DOOR_Z1 - DOOR_Z0,
                          use=(d + 0.625, T + 0.6, 2.0)))
    # the platform, its edge, guard posts and steps
    b.fbox("Dock_floor", f, u0, u1, -3.0, 0.0, 0.0, DOOR_Z0, m.floor)
    b.fbox("Dock_edge", f, u0, u1, -3.05, -2.95, 0.0, DOOR_Z0 + 0.05, m.iron)
    for x in (u0 + 0.15, u1 - 0.45):
        b.fbox("Guard_post", f, x, x + 0.3, -2.9, -2.6, DOOR_Z0, DOOR_Z0 + 1.1, m.yellow, bevel=0.05)
    for k in range(5):                                    # steps down beside the platform
        b.fbox("Dock_step", f, u1 + k * 0.3, u1 + (k + 1) * 0.3, -3.0, -1.6, 0.0, 1.0 - 0.2 * k, m.floor)
    b.fbox("Dock_canopy", f, u0 - 0.5, u1 + 0.5, -4.0, 0.0, 6.6, 6.85, m.zinc)
    for c in (u0, u1):
        b.fbox("Dock_post", f, c - 0.1, c + 0.1, -3.9, -3.7, DOOR_Z0, 6.6, m.iron)
    for c in (u0 + 3.0, u1 - 3.0):                         # truck lanes on the street, 16 m long
        for x in (c - 1.6, c + 1.5):
            b.fbox("Lane", f, x, x + 0.1, -19.0, -3.3, 0.035, 0.045, m.white)
    # the loading room behind the doors: 8 m deep, floor at platform height, plain walls
    r0, r1 = T, T + 8.0
    b.fbox("Load_floor", f, u0, u1, r0, r1, PL - 0.6, DOOR_Z0, m.floor)
    b.fbox("Load_ceiling", f, u0 - 0.1, u1 + 0.1, r0, r1 + 0.1, 6.0, 6.2, m.wall)
    b.fbox("Load_back", f, u0 - 0.1, u1 + 0.1, r1, r1 + 0.1, DOOR_Z0, 6.0, m.wall)
    b.fbox("Load_side", f, u1, u1 + 0.1, r0, r1, DOOR_Z0, 6.0, m.wall)
    o = f.p(u0 - 0.05, r0, 0.0)
    fs = F(o.x, o.y, -f.n.x, -f.n.y)                                 # the depot side, with a wide door
    b.wall("Load_side", fs, 0.0, r1 - r0, DOOR_Z0, 6.0, [(1.7, 4.3, 0.0, DOOR_Z0 + 3.0)], m.wall, w0=-0.05, w1=0.05)
    b.fbox("Depot_step", f, u0 - 0.1, u0 + 0.4, r0 + 1.7, r0 + 4.3, DOOR_Z0, PL, m.floor)
    b.fbox("Load_door", f, (u0 + u1) / 2 - 0.9, (u0 + u1) / 2 + 0.9, r1 - 0.02, r1, DOOR_Z0, DOOR_Z0 + 2.4, m.dockdoor)
    for k in range(3):
        u = u0 + (u1 - u0) * (k + 0.5) / 3
        b.fbox("Load_light", f, u - 0.6, u + 0.6, r0 + 3.8, r0 + 4.2, 5.95, 6.0, m.white)
    open_ = [(u0, u1, 0.0, 6.2)]
    return holes, open_, doors


def staff_door(b, m, f, uc):
    """Staff entrance beside the dock: a steel door with a keypad, a small porch light and a hall behind it.
    The leaf is separate (doors in museum.json). Returns (hole, open_, door)."""
    a, d, zt = uc - 0.55, uc + 0.55, 2.4
    b.fbox("Staff_frame", f, a - 0.08, a, -0.04, T, 0.0, zt + 0.08, m.steel)
    b.fbox("Staff_frame", f, d, d + 0.08, -0.04, T, 0.0, zt + 0.08, m.steel)
    b.fbox("Staff_frame", f, a - 0.08, d + 0.08, -0.04, T, zt, zt + 0.08, m.steel)
    b.fbox("Staff_step", f, a - 0.4, d + 0.4, -0.8, 0.0, 0.0, 0.08, m.blue)
    b.fbox("Staff_canopy", f, a - 0.5, d + 0.5, -1.0, 0.0, zt + 0.45, zt + 0.55, m.zinc)
    b.fbox("Staff_sign", f, d + 0.25, d + 0.65, -0.02, 0.0, 1.9, 2.2, m.white)
    # the pit behind it: a landing at street level and steps up to the bel-etage (the locker room)
    b.fbox("Staff_floor", f, a - 0.6, d + 0.6, T, T + 3.0, -0.1, 0.02, m.floor)
    # in the thickness of the wall: without it a 17 cm slot, he fell in and stuck fast on his way out (20-12)
    b.fbox("Staff_sill", f, a, d, 0.0, T, -0.1, 0.02, m.steel)
    n = 6
    for k in range(n):
        b.fbox("Staff_stair", f, a - 0.6, d + 0.6, T + 1.2 + k * 0.3, T + 3.0, 0.0, PL * (k + 1) / n, m.floor)
    for u in (a - 0.7, d + 0.6):
        b.fbox("Staff_side", f, u, u + 0.1, T, T + 3.0, 0.0, PL, m.wall)
    door = dict(kind="keypad", u=a, w=0.2, z=0.0, width=d - a, height=zt, use=(d + 0.35, -0.6, 0.0),
                keypad=(d + 0.35, 0.0, 1.45))
    return (a - 0.08, d + 0.08, 0.0, zt + 0.08), [], door


def build(coll, mats, rng):
    m = M(mats)
    b = B(coll)
    # front (canal) in three parts between the pavilions and the centre
    facade(b, m, F(0, 0, 1, 0), PAV, RX0, rng, ext=(False, False))
    facade(b, m, F(0, 0, 1, 0), RX1, L - PAV, rng, ext=(False, False))
    # sides between the pavilions
    facade(b, m, F(L, PAV, 0, 1), 0.0, DP - 2 * PAV, rng, ext=(False, False))
    facade(b, m, F(0, DP - PAV, 0, -1), 0.0, DP - 2 * PAV, rng, ext=(False, False))
    # back with the loading dock (the back facade runs from x = L - PAV to PAV)
    PUBLIC_DOORS.clear()
    ART.clear()
    TABLES.clear()
    fb = F(L - PAV, DP, -1, 0)
    u0, u1 = L - PAV - DOCK[1], L - PAV - DOCK[0]
    dh, dopen, doors = dock(b, m, fb, u0, u1)
    sh, sopen, sdoor = staff_door(b, m, fb, u1 + 3.4)
    doors.append(sdoor)
    facade(b, m, fb, 0.0, L - 2 * PAV, rng, ext=(False, False), skip=[(u0, u1), (sh[0], sh[1])], extra=dh + [sh],
           open_=dopen + sopen)
    for dr in doors:                                    # door frames in building coordinates (the leaves move)
        dr["pos"], dr["dir"] = list(fb.p(dr["u"], dr["w"], dr["z"])), list(fb.d)
        dr["use_pos"] = list(fb.p(*dr["use"]))
        if "keypad" in dr:
            dr["keypad_pos"] = list(fb.p(*dr["keypad"]))
    for west in (True, False):
        for front in (True, False):
            pavilion(b, m, rng, west, front)
    centre(b, m, rng)
    # the hall (courtyard) walls and floor; doors from the hall into the entrance hall and the side wing corridors,
    # on both floors (upstairs onto the galleries)
    inner = dict(court=True, ext=(False, False))
    for f, u, wd, hg in ((F(CX1, CY0, -1, 0), CX1 - 32.0, 4.6, 5.0), (F(CX0, CY0, 0, 1), 50.0 - CY0, 2.6, 3.6),
                         (F(CX1, CY1, 0, -1), CY1 - 50.0, 2.6, 3.6)):
        ops = [(u - wd / 2, u + wd / 2, PL, PL + hg), (u - 1.3, u + 1.3, F1, F1 + 3.2)]
        facade(b, m, f, 0.0, f_len(f), rng, skip=[(u - 1.0, u + 1.0)], extra=ops, **inner)
        for o in ops:
            portal(b, m, f, *o)
    facade(b, m, F(CX0, CY1, 1, 0), 0.0, CX1 - CX0, rng, **inner)
    b.box("Hall_floor", (CX0, CY0, PL - 0.3), (CX1, CY1, PL), m.floor)
    roofs(b, m)
    LAMPS.clear()
    LOOT.clear()
    rprops, idoors, h0, h1 = wings(b, m, rng)
    slabs(b, m, h0, h1)
    lining(b, m)
    props = interior(b, m, rng) + exterior(b, m) + rprops
    for dr in idoors:
        props.append(("keypad", dr["keypad_pos"][0], dr["keypad_pos"][1] - 0.08, dr["keypad_pos"][2] - 0.12, 0.0, 0.25))     # keys (prop front, -y) face the corridor side
    kp = sdoor["keypad_pos"]
    props.append(("keypad", kp[0], kp[1] + 0.08, kp[2] - 0.12, math.degrees(math.atan2(fb.d.y, fb.d.x)), 0.25))   # keys face outward (M1 01-12: was backwards)
    # a wall lamp over the staff entrance: the back of the museum was pitch dark at the keypad (5/255, 01-12)
    props.append(("industrial_wall_lamp", kp[0], kp[1] + 0.02, kp[2] + 0.95, math.degrees(math.atan2(fb.d.y, fb.d.x)), 0.35))
    LAMPS.append((kp[0], kp[1] + 0.6, kp[2] + 1.0))
    props.append(("pallets", 32.0, DP + 1.6, DOOR_Z0, 0.0, 0.6))      # on the platform between the doors
    return b, m, dict(doors=doors + idoors + PUBLIC_DOORS, props=props)


def f_len(f):
    """Length of a court wall along its direction."""
    return CX1 - CX0 if abs(f.d.x) > 0.5 else CY1 - CY0


def portal(b, m, f, a, c, z0, z1):
    """Stone door surround on both faces of a court wall opening."""
    for w0, w1 in ((-0.12, 0.0), (T, T + 0.1)):
        for u in (a - 0.3, c):
            b.fbox("Portal", f, u, u + 0.3, w0, w1, z0, z1 + 0.3, m.stone)
        b.fbox("Portal", f, a - 0.4, c + 0.4, w0 - 0.04, w1 + (0.04 if w1 > T else 0.0), z1, z1 + 0.45, m.stone)


GD = 3.5                 # depth of the galleries round the hall
STAIR = ((18.2, 20.6), (43.4, 45.8))    # the two stairs up to the back gallery (x ranges)
PYR = (32.0, 50.0, 12.0, PL + 3.2, 6.5)  # café pyramid: centre x, y, base side, base z, height


def interior(b, m, rng):
    """The old trading hall as museum hall (Louvre / British Museum): galleries on stone columns all round at the
    first floor, two stairs up at the back, in the middle the café under a glass pyramid, the exhibition in the
    front half. Returns the free props to place [(name, x, y, z, yaw, height)]."""
    x0, x1, y0, y1 = CX0 + GD, CX1 - GD, CY0 + GD, CY1 - GD          # inner edge of the galleries
    zg = F1
    for lo, hi in (((CX0, CY0), (CX1, y0)), ((CX0, y1), (CX1, CY1)), ((CX0, y0), (x0, y1)), ((x1, y0), (CX1, y1))):
        b.box("Gallery", (*lo, zg - 0.4), (*hi, zg), m.floor)
        b.box("Gallery_soffit", (lo[0] + 0.01, lo[1] + 0.01, zg - 0.42), (hi[0] - 0.01, hi[1] - 0.01, zg - 0.4), m.wall)
    b.box("Gallery_beam", (x0 - 0.3, y0 - 0.3, zg - 0.75), (x1 + 0.3, y0 + 0.3, zg - 0.4), m.stone)
    b.box("Gallery_beam", (x0 - 0.3, y1 - 0.3, zg - 0.75), (x1 + 0.3, y1 + 0.3, zg - 0.4), m.stone)
    b.box("Gallery_beam", (x0 - 0.3, y0 + 0.3, zg - 0.75), (x0 + 0.3, y1 - 0.3, zg - 0.4), m.stone)
    b.box("Gallery_beam", (x1 - 0.3, y0 + 0.3, zg - 0.75), (x1 + 0.3, y1 - 0.3, zg - 0.4), m.stone)

    def stair_gap(x):
        return any(a - 0.3 < x < c + 0.3 for a, c in STAIR)
    cols = [(x, y0) for x in np.linspace(x0, x1, 8)] + [(x, y1) for x in np.linspace(x0, x1, 8)]
    cols += [(x, y) for x in (x0, x1) for y in np.linspace(y0, y1, 17)[1:-1]]
    for x, y in cols:                                  # Doric columns: base, square shaft, capital
        b.box("Column_base", (x - 0.4, y - 0.4, PL), (x + 0.4, y + 0.4, PL + 0.3), m.stone, bevel=0.02)
        b.box("Column", (x - 0.26, y - 0.26, PL + 0.3), (x + 0.26, y + 0.26, zg - 1.05), m.marble, bevel=0.05)
        b.box("Column_cap", (x - 0.4, y - 0.4, zg - 1.05), (x + 0.4, y + 0.4, zg - 0.75), m.stone, bevel=0.02)
    # balustrade on the gallery edges: stone plinth and rail, iron bars
    rails = [((x0, y0), (x1, y0)), ((x0, y0), (x0, y1)), ((x1, y0), (x1, y1))]
    gaps = [x0] + [v for a, c in STAIR for v in (a, c)] + [x1]
    rails += [((gaps[i], y1), (gaps[i + 1], y1)) for i in (0, 2, 4)]
    for (ax, ay), (cx, cy) in rails:
        dx, dy = (0.08 if ax == cx else 0.0), (0.08 if ay == cy else 0.0)
        b.box("Balustrade_base", (ax - dx, ay - dy, zg), (cx + dx, cy + dy, zg + 0.15), m.stone)
        b.box("Balustrade_rail", (ax - dx, ay - dy, zg + 0.95), (cx + dx, cy + dy, zg + 1.05), m.stone)
        n = int(max(abs(cx - ax), abs(cy - ay)) / 0.3)
        for t in np.linspace(0, 1, n + 1):
            x, y = ax + (cx - ax) * t, ay + (cy - ay) * t
            b.box("Baluster", (x - 0.02, y - 0.02, zg + 0.15), (x + 0.02, y + 0.02, zg + 0.95), m.iron)
    # two stairs from the hall up to the back gallery, iron handrails
    n = 34
    ya, yb = y1 - 14.5, y1
    for a, c in STAIR:
        for k in range(n):
            b.box("Step", (a, ya + (yb - ya) * k / n, PL), (c, ya + (yb - ya) * (k + 1) / n, PL + (zg - PL) * (k + 1) / n),
                  m.marble)
        for x in (a + 0.05, c - 0.05):
            obox(b, "Handrail", (x, ya, PL + 1.0), (x, yb, zg + 1.0), 0.05, 0.05, m.iron)
            for t in np.linspace(0.05, 0.95, 8):
                y, z = ya + (yb - ya) * t, PL + (zg - PL) * t
                b.box("Handrail_post", (x - 0.02, y - 0.02, z), (x + 0.02, y + 0.02, z + 1.0), m.iron)
    # the café under a glass pyramid in the middle
    cx, cy, side, zb, h = PYR
    r = side / 2
    cs = [(cx - r, cy - r), (cx + r, cy - r), (cx + r, cy + r), (cx - r, cy + r)]
    apex = (cx, cy, zb + h)
    mesh(b, "Pyramid_glass", [[(*cs[i], zb), (*cs[(i + 1) % 4], zb), apex] for i in range(4)], m.glass)
    for i in range(4):
        p0, p1 = (*cs[i], zb), (*cs[(i + 1) % 4], zb)
        obox(b, "Pyramid_edge", p0, apex, 0.14, 0.14, m.iron)
        obox(b, "Pyramid_ring", p0, p1, 0.2, 0.25, m.iron)
        for t in (0.25, 0.5, 0.75):                          # glazing bars across each face
            q0 = [v + (a - v) * t for v, a in zip(p0, apex)]
            q1 = [v + (a - v) * t for v, a in zip(p1, apex)]
            obox(b, "Pyramid_bar", q0, q1, 0.05, 0.05, m.iron)
        b.box("Pyramid_column", (cs[i][0] - 0.15, cs[i][1] - 0.15, PL), (cs[i][0] + 0.15, cs[i][1] + 0.15, zb), m.iron)
    b.box("Cafe_floor", (cx - r, cy - r, PL), (cx + r, cy + r, PL + 0.02), m.wood)
    # octagonal counter (open to the south for the staff), service block with the name in the middle
    for k in range(8):
        if k == 6:
            continue
        a0, a1 = 2 * math.pi * k / 8, 2 * math.pi * (k + 1) / 8
        q0, q1 = (cx + 2.6 * math.cos(a0), cy + 2.6 * math.sin(a0)), (cx + 2.6 * math.cos(a1), cy + 2.6 * math.sin(a1))
        obox(b, "Counter", (*q0, PL + 0.55), (*q1, PL + 0.55), 0.6, 1.1, m.wood)
        obox(b, "Counter_top", (*q0, PL + 1.12), (*q1, PL + 1.12), 0.75, 0.05, m.marble)
    b.box("Cafe_block", (cx - 0.8, cy - 0.8, PL), (cx + 0.8, cy + 0.8, PL + 2.6), m.wood)
    for f in (F(cx - 0.8, cy - 0.8, 1, 0), F(cx + 0.8, cy - 0.8, 0, 1), F(cx + 0.8, cy + 0.8, -1, 0),
              F(cx - 0.8, cy + 0.8, 0, -1)):
        pol.letters(b, m, f, 0.8, PL + 1.9, 0.0, text="CAFÉ", size=0.28, mat=m.gold, space=1.1, depth=0.01)
    props = [("koffiemachine", cx + 1.6, cy, PL + 1.14, 90.0, 0.5)]
    # tables with chairs round the counter, inside and just outside the pyramid
    for k in range(14):
        a = 2 * math.pi * (k + 0.5) / 14
        rr = 4.6 if k % 2 == 0 else 6.9
        tx, ty = cx + rr * math.cos(a), cy + rr * math.sin(a)
        b.box("Table_leg", (tx - 0.05, ty - 0.05, PL), (tx + 0.05, ty + 0.05, PL + 0.73), m.iron)
        b.box("Table_foot", (tx - 0.25, ty - 0.25, PL), (tx + 0.25, ty + 0.25, PL + 0.03), m.iron)
        b.box("Table_top", (tx - 0.38, ty - 0.38, PL + 0.73), (tx + 0.38, ty + 0.38, PL + 0.76), m.marble)
        for j in range(3):
            ca = a + 2 * math.pi * j / 3 + 0.4
            sx, sy = tx + 0.62 * math.cos(ca), ty + 0.62 * math.sin(ca)
            b.box("Chair_seat", (sx - 0.21, sy - 0.21, PL + 0.43), (sx + 0.21, sy + 0.21, PL + 0.47), m.wood)
            bx, by = sx + 0.2 * math.cos(ca), sy + 0.2 * math.sin(ca)
            obox(b, "Chair_back", (bx - 0.18 * math.sin(ca), by + 0.18 * math.cos(ca), PL + 0.68),
                 (bx + 0.18 * math.sin(ca), by - 0.18 * math.cos(ca), PL + 0.68), 0.03, 0.45, m.wood)
            for lx, ly in ((-0.17, -0.17), (0.17, -0.17), (-0.17, 0.17), (0.17, 0.17)):
                b.box("Chair_leg", (sx + lx - 0.015, sy + ly - 0.015, PL), (sx + lx + 0.015, sy + ly + 0.015, PL + 0.43),
                      m.iron)
    for x, y in ((cx - r - 0.8, cy - r - 0.8), (cx + r + 0.8, cy - r - 0.8), (cx - r - 0.8, cy + r + 0.8),
                 (cx + r + 0.8, cy + r + 0.8)):
        props.append(("palm", x, y, PL, 0.0, 2.2))
    # the exhibition in the front half: Apollo in the middle on a plinth inside a rope square, busts, the torso, the
    # sarcophagus, vases in glass cases, cabinets along the walls, leather benches
    def plinth(x, y, w, h):
        b.box("Plinth", (x - w / 2, y - w / 2, PL), (x + w / 2, y + w / 2, PL + h), m.marble, bevel=0.02)
        b.box("Plinth_foot", (x - w / 2 - 0.05, y - w / 2 - 0.05, PL), (x + w / 2 + 0.05, y + w / 2 + 0.05, PL + 0.1),
              m.stone)
        return PL + h
    props += [("apollo", 32.0, 20.5, plinth(32.0, 20.5, 1.4, 1.0), 0.0, 2.3)]      # greets you from the entrance
    props += treasury(b, m, rng) + cafe_more(b, m, rng) + hall_more(b, m, rng)
    props += [("buste_cc0", 22.5, 22.0, plinth(22.5, 22.0, 0.6, 1.15), 0.0, 0.55),
              ("buste_lady", 41.5, 22.0, plinth(41.5, 22.0, 0.6, 1.15), 0.0, 0.6),
              ("torso", 41.5, 33.0, plinth(41.5, 33.0, 0.9, 0.9), 0.0, 1.3),
              ("sarcofaag", 22.5, 33.0, plinth(22.5, 33.0, 1.2, 0.25), 0.0, 2.0),
              ("vitrine_glas", 27.0, 38.0, PL, 0.0, 1.6), ("vitrine_glas", 37.0, 38.0, PL, 0.0, 1.6),
              ("amforen", 27.0, 38.0, PL + 0.9, 0.0, 0.45),
              ("leren_bank", 32.0, 33.8, PL, 0.0, 0.5),
              ("monstera", x0 + 1.0, y0 + 1.0, PL, 0.0, 1.4), ("monstera", x1 - 1.0, y0 + 1.0, PL, 0.0, 1.4)]
    # cabinets under the side galleries, along the court wall: the pack is a row of six cases along its y (3.7 x 0.6 m
    # at 2 m tall); at yaw +-90 the row stuck out across the arcade and 0.25 m into the wall (Rafi's shot 13-12)
    for y in np.arange(22.0, 66.0, 8.0):
        props += [("showcases_pack", CX0 + 0.45, float(y), PL, 0.0, 2.0),
                  ("showcases_pack", CX1 - 0.45, float(y), PL, 180.0, 2.0)]
    # banners hanging from the side galleries
    for x, d in ((x0, 1), (x1, -1)):
        for y in (y0 + (y1 - y0) * (2 * k + 1) / 32 for k in (3, 7, 11)):     # between two columns
            b.box("Banner", (x + d * 0.35 - 0.02, y - 0.7, zg - 5.0), (x + d * 0.35 + 0.02, y + 0.7, zg - 0.8), m.red)
            b.box("Banner_rod", (x + d * 0.35 - 0.03, y - 0.8, zg - 0.85), (x + d * 0.35 + 0.03, y + 0.8, zg - 0.79),
                  m.gold)
    return props


# ---------------------------------------------------------------------------------------------------------------------
# The rooms in the wings (redesign 30-11): corridors along the court side, stair halls in the corners, the entrance
# hall behind the main door, the shop, the exhibition rooms, and the staff zone at the back.
# ---------------------------------------------------------------------------------------------------------------------
IW = 0.2                          # interior walls
CW = 2.6                          # corridor width
ZC0, ZC1 = F1 - 0.3, 12.3         # ceilings: bel-etage (underside of the first floor), first floor
WI0, WI1 = CX0 - T, CX1 + T       # inside faces of the court walls (x): 13.55, 50.45
YI0, YI1 = CY0 - T, CY1 + T       # 13.55, 86.45
XW, XE, YF = WI0 - CW, WI1 + CW, YI0 - CW     # corridor walls: west wing, east wing, front wing
YB, YB1 = YI1 + 5.0, YI1 + CW     # back corridor wall: ground floor (wide, for crates), first floor
LINES = []                        # (f, u0, u1, holes) of every facade: plaster lining inside
LAMPS = []                        # room lamps (local), Unreal point lights
CCTV = []                         # security cameras: dict(pos, tgt, screen = the monitor face object name)
LOOT = []                         # heist step 3 (Rafi approved the models 13-12): game ALabLoot actors, not static props
# file: (English, Dutch, value EUR, seconds to take). The models are assets/museum_props/buit_*.glb (CREDITS.md).
LOOT_INFO = {"buit_kroon": ("The royal crown", "De koningskroon", 12_000_000, 10.0),
             "buit_scepter": ("The sceptre", "De scepter", 4_000_000, 7.0),
             "buit_faberge": ("Faberge egg", "Fabergé-ei", 8_000_000, 6.0),
             "buit_masker": ("Gold mask of Agamemnon", "Gouden masker van Agamemnon", 6_000_000, 6.0),
             "buit_sieraden": ("Victorian jewellery", "Victoriaanse sieraden", 1_500_000, 6.0),
             "buit_kelk": ("Gold chalice", "Gouden kelk", 900_000, 5.0),
             "buit_amulet": ("Ruby amulet", "Robijnen amulet", 600_000, 4.0),
             "buit_ring": ("Ruby and pearl ring", "Ring met robijnen en parels", 400_000, 4.0)}
PUBLIC_DOORS = []                 # Rafi 13-12: visitors' doors as moving leaves (open by day, locked after closing)
YS = (30.5, 50.0, 69.5)           # partitions in the side wings (on window piers)


def iwall(b, m, a, c, z0, z1, doors=(), mat=None, casing=True):
    """Interior wall IW thick on the axis-aligned line a -> c (a before c), z0..z1, with doorways
    doors = [(s, width, height)] (s = centre, measured from a), wooden casings and skirting."""
    (ax, ay), (cx, cy) = a, c
    f = F(ax, ay, 1, 0) if abs(ay - cy) < 1e-6 else F(ax, ay, 0, 1)
    n = abs(cx - ax) + abs(cy - ay)
    holes = [(s - w / 2, s + w / 2, z0 - 1.0, z0 + h) for s, w, h in doors]
    b.wall("Wall_in", f, 0.0, n, z0, z1, holes, mat or m.wall, w0=-IW / 2, w1=IW / 2)
    sk = [(h[0], h[1], z0 - 1.0, z0 + 1.0) for h in holes]
    b.wall("Skirting", f, 0.0, n, z0, z0 + 0.12, sk, m.wood, w0=-IW / 2 - 0.015, w1=IW / 2 + 0.015)
    for s, w, h in doors:
        if not casing:
            continue
        for u in (s - w / 2 - 0.08, s + w / 2):
            b.fbox("Casing", f, u, u + 0.08, -IW / 2 - 0.02, IW / 2 + 0.02, z0, z0 + h + 0.08, m.wood)
        b.fbox("Casing", f, s - w / 2 - 0.08, s + w / 2 + 0.08, -IW / 2 - 0.02, IW / 2 + 0.02, z0 + h, z0 + h + 0.1,
               m.wood)
    return f


def rects_minus(r, holes):
    """Rectangle (x0, x1, y0, y1) minus axis-aligned holes, as rectangles."""
    x0, x1, y0, y1 = r
    xs = sorted({x0, x1} | {min(max(v, x0), x1) for h in holes for v in h[:2]})
    out = []
    for a, c in zip(xs, xs[1:]):
        if c - a < 1e-4:
            continue
        mx, y = (a + c) / 2, y0
        for ha, hb in sorted((h[2], h[3]) for h in holes if h[0] < mx < h[1]):
            if ha > y:
                out.append((a, c, y, min(ha, y1)))
            y = max(y, hb)
        if y < y1:
            out.append((a, c, y, y1))
    return out


def footprint():
    """The floor area of the ring of wings round the hall (inside the outer walls), as rectangles that do not
    overlap: the four wings, the centre front and the proud parts of the corner pavilions."""
    r = [(T, L - T, T, YI0), (T, L - T, YI1, DP - T), (T, WI0, YI0, YI1), (WI1, L - T, YI0, YI1),
         (RX0 + T, RX1 - T, -RP + T, T)]
    for west in (True, False):
        for front in (True, False):
            (xa, xb), (ya, yb) = pav_box(west, front)
            xa, xb, ya, yb = xa + T, xb - T, ya + T, yb - T
            r.append((xa, T, ya, yb) if west else (L - T, xb, ya, yb))
            r.append((max(xa, T), min(xb, L - T), ya, T) if front else (max(xa, T), min(xb, L - T), DP - T, yb))
    return r


def slabs(b, m, holes0, holes1):
    """Floors and ceilings of both storeys (holes: stairwells, the loading room, the staff stair pit)."""
    for r in footprint():
        for x0, x1, y0, y1 in rects_minus(r, holes0):
            b.box("Floor", (x0, y0, PL - 0.3), (x1, y1, PL), m.floor)
        for x0, x1, y0, y1 in rects_minus(r, holes1):
            b.box("Floor_1", (x0, y0, ZC0), (x1, y1, F1), m.parquet)
            b.box("Ceiling", (x0, y0, ZC0 - 0.02), (x1, y1, ZC0), m.ceiling)
        b.box("Ceiling", (r[0], r[2], ZC1), (r[1], r[3], ZC1 + 0.3), m.ceiling)


def lining(b, m):
    """Plaster on the inside of every outer and court wall (the brick shows outside only)."""
    for f, u0, u1, holes in LINES:
        b.wall("Plaster", f, u0, u1, PL, ZC1, holes, m.wall, w0=T, w1=T + 0.02)


def stair(b, m, ox, oy, dx, dy, sg, z0, z1, wid=2.0, run=5.0, land=2.0, mat=None, rail=None):
    """Dog-leg stair z0 -> z1: flight 1 from (ox, oy) along d, the landing, flight 2 back beside it (on the side sg),
    arriving at the start line. Returns the stairwell (x0, x1, y0, y1) to cut from the floor above."""
    f = F(ox, oy, dx, dy)
    mat, rail = mat or m.marble, rail or m.iron
    zm, g = (z0 + z1) / 2, 0.2
    n = max(2, round((zm - z0) / 0.17))
    t, h = run / n, (zm - z0) / n
    W = lambda w: sg * w                                      # noqa: E731
    for k in range(n):
        b.fbox("Step", f, k * t, (k + 1) * t, W(0.0), W(wid), z0, z0 + (k + 1) * h, mat)
        b.fbox("Step", f, run - (k + 1) * t, run - k * t, W(wid + g), W(2 * wid + g), z0, zm + (k + 1) * h, mat)
    b.fbox("Landing", f, run, run + land, W(0.0), W(2 * wid + g), z0, zm, mat)
    b.fbox("Stair_wall", f, 0.0, run, W(wid), W(wid + g), z0, zm + 1.0, m.wall)
    for w_, za, zb in ((0.06, z0, zm), (2 * wid + g - 0.06, z1, zm)):          # handrails on the outer sides
        obox(b, "Handrail", f.p(0.0, W(w_), za + 1.0), f.p(run, W(w_), zb + 1.0), 0.05, 0.06, rail)
        for u in np.linspace(0.2, run - 0.2, 7):
            zz = za + (zb - za) * u / run
            b.fbox("Baluster", f, u - 0.02, u + 0.02, W(w_ - 0.02), W(w_ + 0.02), zz, zz + 1.0, rail)
    # balustrade round the stairwell upstairs (open where flight 2 arrives)
    for (u0, w0), (u1, w1) in (((0.0, 0.0), (run + land, 0.0)), ((run + land, 0.0), (run + land, 2 * wid + g)),
                               ((0.0, 2 * wid + g), (run + land, 2 * wid + g)), ((0.0, 0.0), (0.0, wid + g))):
        obox(b, "Stair_rail", f.p(u0, W(w0), z1 + 1.0), f.p(u1, W(w1), z1 + 1.0), 0.06, 0.06, rail)
        b.box("Stair_kerb", f.p(u0, W(w0) - 0.05 * sg, z1), f.p(u1, W(w1) + 0.05 * sg, z1 + 0.15), mat) \
            if w0 == w1 else b.box("Stair_kerb", f.p(u0 - 0.05, W(w0), z1), f.p(u1 + 0.05, W(w1), z1 + 0.15), mat)
        ln = math.hypot(u1 - u0, w1 - w0)
        for s in np.linspace(0.0, 1.0, max(2, int(ln / 0.3))):
            p = f.p(u0 + (u1 - u0) * s, W(w0 + (w1 - w0) * s), z1)
            b.box("Baluster", (p.x - 0.02, p.y - 0.02, z1 + 0.15), (p.x + 0.02, p.y + 0.02, z1 + 1.0), rail)
    a, c = f.p(0.0, 0.0, 0.0), f.p(run + land, W(2 * wid + g), 0.0)
    return (min(a.x, c.x), max(a.x, c.x), min(a.y, c.y), max(a.y, c.y))


def facing(x, y, nx, ny):
    """Wall frame at the wall point (x, y) whose front faces (nx, ny): w < 0 sticks out of the wall."""
    return F(x, y, -ny, nx)


def painting(b, m, x, y, nx, ny, zc, wd, ht, rng, kind=None):
    """A real painting on a wall, its front facing (nx, ny): the next one of tools/props/schilderijen.py, at its own size.
    wd, ht and kind are what the wall had room for when they were chosen."""
    o = schilderijen.PICKS.get(len(ART))
    du = o.get("du", 0.0) if o else 0.0              # moved along the wall, clear of windows (schilderijen_plek.py)
    x, y = x - ny * du, y + nx * du
    ART.append((o if o and o["hang"] else None, (x, y, zc), math.atan2(nx, -ny)))
    # the drawn placeholder that hung here used these random numbers: keep the rest of the museum as it is
    if (kind or ("portrait" if ht > wd * 1.1 else "landscape")) == "portrait":
        rng.choice("abc")
    else:
        rng.random(), rng.choice("abc"), rng.choice("ab")
        for _ in range(rng.randint(1, 3)):
            rng.random(), rng.random()


def sign(b, m, x, y, nx, ny, z, text, size=0.22, mat=None, plate=None):
    """Room sign: a dark plate with gilt (or given) letters, on a wall facing (nx, ny)."""
    f = facing(x, y, nx, ny)
    w = len(text) * size * 0.8 + 0.4
    b.fbox("Sign", f, -w / 2, w / 2, -0.03, 0.0, z - 0.12, z + size + 0.12, plate or m.iron)
    pol.letters(b, m, f, 0.0, z, -0.03, text=text, size=size, mat=mat or m.gold, space=1.05, depth=0.01)


def case(b, m, x, y, z0, w, d, n, rng, h=0.95):
    """Display case: wooden plinth, glass hood over a dark cloth (z0 + h + 0.02). The contents are real models placed
    by the caller (n is unused: the old gold/red/green blocks are gone, Rafi wants no procedural goods)."""
    b.box("Case_base", (x - w / 2, y - d / 2, z0), (x + w / 2, y + d / 2, z0 + h), m.wood, bevel=0.01)
    z = z0 + h
    b.box("Case_cloth", (x - w / 2 + 0.05, y - d / 2 + 0.05, z), (x + w / 2 - 0.05, y + d / 2 - 0.05, z + 0.02), m.velvet)
    b.box("Case_glass", (x - w / 2, y - d / 2, z), (x + w / 2, y + d / 2, z + 0.55), m.glass)
    # a thin iron rim round the glass top (a full iron lid hid the contents from above, 13-12 game shot)
    r = 0.025
    for (ax, ay), (bx, by_) in (((x - w / 2 - 0.01, y - d / 2 - 0.01), (x + w / 2 + 0.01, y - d / 2 + r)),
                                ((x - w / 2 - 0.01, y + d / 2 - r), (x + w / 2 + 0.01, y + d / 2 + 0.01)),
                                ((x - w / 2 - 0.01, y - d / 2 - 0.01), (x - w / 2 + r, y + d / 2 + 0.01)),
                                ((x + w / 2 - r, y - d / 2 - 0.01), (x + w / 2 + 0.01, y + d / 2 + 0.01))):
        b.box("Case_lid", (ax, ay, z + 0.55), (bx, by_, z + 0.58), m.iron)


def lamp(b, m, x, y, zc, kind="pendant"):
    """A ceiling lamp (and its Unreal light)."""
    if kind == "pendant":
        b.box("Lamp_cord", (x - 0.01, y - 0.01, zc - 1.2), (x + 0.01, y + 0.01, zc), m.iron)
        b.box("Lamp_shade", (x - 0.25, y - 0.25, zc - 1.45), (x + 0.25, y + 0.25, zc - 1.2), m.white)
    else:                                       # flat fitting (offices, staff)
        b.box("Lamp_panel", (x - 0.6, y - 0.3, zc - 0.05), (x + 0.6, y + 0.3, zc), m.white)
    LAMPS.append((x, y, zc - 1.6))


def bench(b, m, x, y, z, along_x=True, ln=2.0):
    """Gallery bench: dark leather seat on oak legs."""
    hx, hy = (ln / 2, 0.25) if along_x else (0.25, ln / 2)
    b.box("Bench", (x - hx, y - hy, z + 0.38), (x + hx, y + hy, z + 0.46), m.leather, bevel=0.02)
    for sx in (-1, 1):
        for sy in (-1, 1):
            px, py = x + sx * (hx - 0.1), y + sy * (hy - 0.08)
            b.box("Bench_leg", (px - 0.03, py - 0.03, z), (px + 0.03, py + 0.03, z + 0.38), m.wood)


def wings(b, m, rng):
    """All the rooms. Returns (props, doors, floor holes ground, floor holes first floor)."""
    props, doors = [], []
    G0, G1 = PL, ZC0          # ground floor: floor, ceiling
    U0, U1 = F1, ZC1          # first floor
    # ---- stairs: public in the north-west corner hall, staff in the south-west corner
    sw_pub = stair(b, m, 11.0, 0.6, -1, 0, -1, G0, U0, wid=2.0, run=5.0, land=2.0)
    sw_staff = stair(b, m, 0.8, 89.0, 0, 1, -1, G0, U0, wid=1.4, run=5.0, land=1.6, mat=m.floor)
    # ---- ground floor --------------------------------------------------------------------------------------------
    # front wing: toilets, cloakroom | entrance hall | shop, the shop runs on into the north-east corner
    iwall(b, m, (WI0, T), (WI0, YF), G0, G1)                                    # NW corner | toilets
    iwall(b, m, (15.95, T), (15.95, YF), G0, G1, mat=m.tile)                    # gents | ladies
    iwall(b, m, (18.38, T), (18.38, YF), G0, G1)                                # toilets | cloakroom
    iwall(b, m, (RX0 + T, T), (RX0 + T, YF), G0, G1, doors=[(8.0, 3.0, 3.4)])     # cloakroom | entrance hall
    iwall(b, m, (RX1 - T, T), (RX1 - T, YF), G0, G1, doors=[(5.0, 6.0, 4.2)])     # entrance hall | shop
    iwall(b, m, (WI0, YF), (RX0 + T, YF), G0, G1,
          doors=[(14.8 - WI0, 0.9, 2.3), (17.2 - WI0, 0.9, 2.3), (21.4 - WI0, 4.6, 3.2)])
    iwall(b, m, (WI1, T), (WI1, 5.0), G0, G1)                                   # shop | NE corner (open at the back)
    # side wings: corridor wall with a door to each room, partitions with the enfilade doors
    for xa, xc, xcor, d in ((T, XW, XW, 1), (XE, L - T, XE, -1)):
        iwall(b, m, (xcor, YI0), (xcor, YI1), G0, G1, doors=[((ya + yb) / 2 - YI0, 2.4, 3.6)
                                                            for ya, yb in zip((YI0,) + YS, YS + (YI1,))])
        for y in (YI0,) + YS:
            iwall(b, m, (xa, y), (xc, y), G0, G1, mat=m.sand if d > 0 else m.red_wall, doors=[((xc - xa) / 2, 2.6, 3.8)])
    # staff boundary at the back of both side wings, a keypad door in the corridor end
    for xa, xc, s in ((T, WI0, (XW + WI0) / 2 - T), (WI1, L - T, (WI1 + XE) / 2 - WI1)):
        iwall(b, m, (xa, YI1), (xc, YI1), G0, G1, doors=[(s, 1.1, 2.4)])
        doors.append(dict(kind="keypad", code=False, card=1, pos=[xa + s - 0.55, YI1, G0], dir=[1.0, 0.0, 0.0], height=2.4,
                          use_pos=[xa + s + 0.8, YI1 - 0.8, G0], keypad_pos=[xa + s + 0.75, YI1 - IW / 2, G0 + 1.45]))
        sign(b, m, xa + s, YI1 - IW / 2, 0, -1, G0 + 2.7, "ALLEEN PERSONEEL", size=0.12, mat=m.white, plate=m.red)
    # back wing (staff): service corridor, lockers + staff entrance | loading room | depot, canteen in the SW corner,
    # security room in the SE corner
    iwall(b, m, (WI0, YB), (25.9, YB), G0, G1, doors=[(19.5 - WI0, 1.1, 2.4)])
    iwall(b, m, (38.1, YB), (WI1, YB), G0, G1, doors=[(44.0 - 38.1, 2.6, 3.2)])
    iwall(b, m, (WI0, YB), (WI0, DP - T), G0, G1, doors=[(2.5, 1.1, 2.4)])         # canteen | lockers
    # canteen | back corridor (13-12 render: it was open here above a free-standing wainscot), an open doorway
    iwall(b, m, (WI0, YI1), (WI0, YB), G0, G1, doors=[((YB - YI1) / 2, 1.2, 2.4)])
    iwall(b, m, (WI1, YB), (WI1, DP - T), G0, G1)                                   # depot | security
    iwall(b, m, (56.0, YB), (56.0, DP - T), G0, G1, doors=[(1.2, 1.0, 2.4)])        # security room walls
    iwall(b, m, (56.0, YB), (L - T, YB), G0, G1)
    # ---- first floor ---------------------------------------------------------------------------------------------
    iwall(b, m, (WI0, T), (WI0, YF), U0, U1, doors=[(5.0, 2.4, 3.6)])            # NW stair hall | exhibition
    iwall(b, m, (WI1, T), (WI1, YF), U0, U1, doors=[(5.0, 2.4, 3.6)])            # exhibition | NE corner
    for x in (RX0 + T, RX1 - T):
        iwall(b, m, (x, T), (x, YF), U0, U1, doors=[(5.0, 4.5, 4.2)])
    iwall(b, m, (WI0, YF), (WI1, YF), U0, U1, doors=[(s - WI0, 3.0, 3.6) for s in (19.0, 32.0, 45.0)])
    # west wing: the long painting gallery (no corridor), grand openings between its rooms
    for y in (YI0,) + YS:
        iwall(b, m, (T, y), (WI0, y), U0, U1, mat=m.green_wall, doors=[((WI0 - T) / 2, 5.0, 4.2)])
    # east wing: masterpieces (corridor and four rooms)
    iwall(b, m, (XE, YI0), (XE, YI1), U0, U1, doors=[((ya + yb) / 2 - YI0, 2.4, 3.6)
                                                    for ya, yb in zip((YI0,) + YS, YS + (YI1,))])
    for y in (YI0,) + YS:
        iwall(b, m, (XE, y), (L - T, y), U0, U1, mat=m.red_wall, doors=[((L - T - XE) / 2, 2.6, 3.8)])
    for xa, xc, s in ((T, WI0, (XW + WI0) / 2 - T), (WI1, L - T, (WI1 + XE) / 2 - WI1)):
        iwall(b, m, (xa, YI1), (xc, YI1), U0, U1, doors=[(s, 1.1, 2.4)])
        doors.append(dict(kind="keypad", pos=[xa + s - 0.55, YI1, U0], dir=[1.0, 0.0, 0.0], height=2.4,
                          use_pos=[xa + s + 0.8, YI1 - 0.8, U0], keypad_pos=[xa + s + 0.75, YI1 - IW / 2, U0 + 1.45]))
        sign(b, m, xa + s, YI1 - IW / 2, 0, -1, U0 + 2.7, "ALLEEN PERSONEEL", size=0.12, mat=m.white, plate=m.red)
    # back wing first floor: offices | director | restoration workshop, archive in the SE corner
    iwall(b, m, (WI0, YB1), (WI1, YB1), U0, U1, doors=[(s - WI0, 1.0, 2.4) for s in (16.8, 23.0, 32.0, 44.0)])
    for x in (WI0, 19.8, 26.0, 38.0, WI1):
        iwall(b, m, (x, YB1), (x, DP - T), U0, U1, doors=[(1.2, 1.0, 2.4)] if x in (WI0, WI1) else [])

    props += entrance(b, m, rng) + toilets_cloak(b, m, rng) + shop(b, m, rng)
    props += egypt(b, m, rng) + greek(b, m, rng) + staff(b, m, rng)
    props += gallery(b, m, rng) + masters(b, m, rng) + temp_expo(b, m, rng) + offices(b, m, rng)
    # corridor and stair-hall lamps
    for y in np.arange(YI0 + 4.0, YI1, 8.0):
        for x in ((XW + WI0) / 2, (WI1 + XE) / 2):
            lamp(b, m, x, y, G1, "panel")
        lamp(b, m, (WI1 + XE) / 2, y, U1, "panel")
    for x in np.arange(WI0 + 4.0, WI1, 8.0):
        lamp(b, m, x, (YF + YI0) / 2, U1, "panel")
        lamp(b, m, x, (YI1 + YB) / 2, G1, "panel")
    for x, y in ((6.5, 7.0), (57.0, 7.0), (7.0, 93.0), (57.0, 93.0)):
        lamp(b, m, x, y, G1)
        lamp(b, m, x, y, U1)
    pit = (21.35, 23.85, DP - T - 3.0, DP - T)                 # the staff entrance is at street level
    load = (25.9, 38.1, YB, DP - T)
    return props, doors, [load, pit], [sw_pub, sw_staff]


def rooms_y():
    """The four rooms of a side wing (y ranges)."""
    return list(zip((YI0,) + YS, YS + (YI1,)))


def shelf(b, m, x0, x1, y0, y1, z, h, rng, n=4, goods=True, frame=None):
    """Open shelving unit (shop, depot, archive): uprights, n boards, coloured goods on them."""
    frame = frame or m.wood
    for x in (x0, x1 - 0.05) if x1 - x0 > y1 - y0 else (x0,):
        b.box("Shelf_side", (x, y0, z), (x + 0.05, y1, z + h), frame)
    if y1 - y0 >= x1 - x0:
        for y in (y0, y1 - 0.05):
            b.box("Shelf_side", (x0, y, z), (x1, y + 0.05, z + h), frame)
    for k in range(n):
        zz = z + 0.1 + k * (h - 0.15) / (n - 1 if n > 1 else 1)
        b.box("Shelf_board", (x0, y0, zz), (x1, y1, zz + 0.03), frame)
        if not goods or k == n - 1:
            continue
        along_x = x1 - x0 > y1 - y0
        a, c = (x0, x1) if along_x else (y0, y1)
        p = a + 0.08
        while p < c - 0.15:
            w = rng.uniform(0.08, 0.35)
            hh = rng.uniform(0.12, min(0.4, (h - 0.15) / n - 0.05))
            mt = rng.choice(m.goods)
            if along_x:
                b.box("Goods", (p, y0 + 0.04, zz + 0.03), (min(p + w, c - 0.05), y1 - 0.04, zz + 0.03 + hh), mt)
            else:
                b.box("Goods", (x0 + 0.04, p, zz + 0.03), (x1 - 0.04, min(p + w, c - 0.05), zz + 0.03 + hh), mt)
            p += w + rng.uniform(0.01, 0.06)


def table(b, m, x, y, z, w, d, top=None, h=0.75, chairs=0, rng=None):
    """Plain table (and chairs round it)."""
    b.box("Table", (x - w / 2, y - d / 2, z + h - 0.04), (x + w / 2, y + d / 2, z + h), top or m.wood)
    for sx in (-1, 1):
        for sy in (-1, 1):
            px, py = x + sx * (w / 2 - 0.06), y + sy * (d / 2 - 0.06)
            b.box("Table_leg", (px - 0.03, py - 0.03, z), (px + 0.03, py + 0.03, z + h - 0.04), m.iron)
    for k in range(chairs):
        side = k % 2 * 2 - 1
        u = (k // 2 + 0.5) / max(1, (chairs + 1) // 2) - 0.5
        if w >= d:
            chair(b, m, x + u * w, y + side * (d / 2 + 0.35), z, (0, side))
        else:
            chair(b, m, x + side * (w / 2 + 0.35), y + u * d, z, (side, 0))


def chair(b, m, x, y, z, back=(0, 1), mat=None):
    """Simple chair, its back on the side `back`."""
    mat = mat or m.wood
    b.box("Chair_seat", (x - 0.22, y - 0.22, z + 0.43), (x + 0.22, y + 0.22, z + 0.47), mat)
    bx, by = x + back[0] * 0.2, y + back[1] * 0.2
    b.box("Chair_back", (bx - (0.02 if back[0] else 0.2), by - (0.02 if back[1] else 0.2), z + 0.47),
          (bx + (0.02 if back[0] else 0.2), by + (0.02 if back[1] else 0.2), z + 0.9), mat)
    for lx in (-0.18, 0.18):
        for ly in (-0.18, 0.18):
            b.box("Chair_leg", (x + lx - 0.015, y + ly - 0.015, z), (x + lx + 0.015, y + ly + 0.015, z + 0.43), m.iron)


def plinth(b, m, x, y, z, w, h, mat=None):
    b.box("Plinth", (x - w / 2, y - w / 2, z), (x + w / 2, y + w / 2, z + h), mat or m.marble, bevel=0.02)
    b.box("Plinth_foot", (x - w / 2 - 0.05, y - w / 2 - 0.05, z), (x + w / 2 + 0.05, y + w / 2 + 0.05, z + 0.1), m.stone)
    return z + h


def panel(b, m, x, y, z, along_y, ln, rng, mat=None, h=3.6):
    """Free-standing exhibition wall with a painting on each side."""
    hx, hy = (0.15, ln / 2) if along_y else (ln / 2, 0.15)
    b.box("Panel", (x - hx, y - hy, z), (x + hx, y + hy, z + h), mat or m.wall)
    for s in (-1, 1):
        for k in ((0.0,) if ln < 4.5 else (-ln / 4, ln / 4)):
            wd = min(ln / (1 if ln < 4.5 else 2) - 0.6, rng.uniform(1.2, 2.2))
            ht = rng.uniform(0.9, 1.6)
            if along_y:
                painting(b, m, x + s * 0.15, y + k, s, 0, z + 1.9, wd, ht, rng)
            else:
                painting(b, m, x + k, y + s * 0.15, 0, s, z + 1.9, wd, ht, rng)


def pier_paintings(b, m, rng, x, nx, ys, z, avoid, maxw=1.5):
    """Paintings on the window piers of a long wall (x, facing nx) at the pier centres ys, not near `avoid`."""
    for y in ys:
        if any(abs(y - a) < 1.3 for a in avoid):
            continue
        painting(b, m, x, y, nx, 0, z, rng.uniform(0.9, maxw), rng.uniform(0.8, 1.5), rng)


def entrance(b, m, rng):
    """Entrance hall behind the main door: checkered floor, ticket desk, security gates and bag scanner, a big
    ring chandelier, the way into the hall."""
    z, x0, x1, y0, y1 = PL, RX0 + T, RX1 - T, -RP + T, YI0
    for i in range(10):
        for j in range(10):
            if (i + j) % 2 == 0:
                tx, ty = x0 + (x1 - x0) * i / 10, y0 + (y1 - y0) * j / 10
                b.box("Tile", (tx, ty, z), (tx + (x1 - x0) / 10, ty + (y1 - y0) / 10, z + 0.006), m.blue)
    b.box("Tile_white", (x0, y0, z), (x1, y1, z + 0.004), m.marble)
    # ticket desk on the west side, three tills, the sign above
    b.box("Desk", (26.3, 1.2, z), (27.2, 6.2, z + 1.05), m.wood, bevel=0.01)
    b.box("Desk_top", (26.2, 1.1, z + 1.05), (27.35, 6.3, z + 1.1), m.marble)
    for y in (2.2, 3.7, 5.2):
        b.box("Screen", (26.5, y - 0.25, z + 1.1), (26.55, y + 0.25, z + 1.45), m.screen)
        chair(b, m, 25.6, y, z, (-1, 0), m.leather)
    sign(b, m, 27.3, 3.7, 1, 0, z + 2.8, "KASSA", size=0.3)
    b.box("Sign_hanger", (27.25, 3.6, z + 3.4), (27.3, 3.8, ZC0), m.iron)
    # security: three walk-through gates, a scanner with belts, rope lanes up to them
    for x in (30.4, 32.0, 33.6):
        for s in (-1, 1):
            b.box("Gate_side", (x + s * 0.45 - 0.07, 8.2, z), (x + s * 0.45 + 0.07, 8.8, z + 2.2), m.steel)
        b.box("Gate_top", (x - 0.52, 8.2, z + 2.2), (x + 0.52, 8.8, z + 2.4), m.steel)
        b.box("Gate_light", (x - 0.1, 8.15, z + 2.25), (x + 0.1, 8.2, z + 2.35), m.green)
    b.box("Scanner", (35.2, 7.6, z + 0.6), (36.2, 9.6, z + 1.6), m.steel)
    b.box("Scanner_belt", (35.3, 6.4, z + 0.75), (36.1, 10.8, z + 0.8), m.rubber)
    b.box("Scanner_table", (35.25, 6.4, z), (36.15, 10.8, z + 0.75), m.steel)
    b.box("Scanner_screen", (36.6, 9.0, z + 1.0), (36.65, 9.6, z + 1.4), m.screen)
    props = [("velvet_rope", x, 6.5, z, 90.0, 1.0) for x in (29.6, 31.2, 32.8, 34.4)]
    props += [("monstera", 25.3, 11.5, z, 0.0, 1.5), ("monstera", 38.7, 11.5, z, 0.0, 1.5),
              ("cctv", 38.9, 0.0, ZC0 - 0.45, 225.0, 0.35)]
    # chandelier: an iron ring with lamps under the ceiling of the centre front
    for k in range(16):
        a0, a1 = 2 * math.pi * k / 16, 2 * math.pi * (k + 1) / 16
        obox(b, "Chandelier", (32 + 2.0 * math.cos(a0), 5.5 + 2.0 * math.sin(a0), ZC0 - 1.6),
             (32 + 2.0 * math.cos(a1), 5.5 + 2.0 * math.sin(a1), ZC0 - 1.6), 0.06, 0.06, m.gold)
        b.box("Chandelier_bulb", (32 + 2.0 * math.cos(a0) - 0.05, 5.5 + 2.0 * math.sin(a0) - 0.05, ZC0 - 1.55),
              (32 + 2.0 * math.cos(a0) + 0.05, 5.5 + 2.0 * math.sin(a0) + 0.05, ZC0 - 1.45), m.white)
    for k in range(4):
        a = math.pi / 2 * k
        obox(b, "Chandelier_chain", (32 + 2.0 * math.cos(a), 5.5 + 2.0 * math.sin(a), ZC0 - 1.6), (32, 5.5, ZC0),
             0.02, 0.02, m.gold)
    LAMPS.extend([(32.0, 5.5, ZC0 - 1.8), (32.0, 11.0, ZC0 - 1.0)])
    sign(b, m, 32.0, YI0, 0, -1, z + 5.3, "COLLECTIE - CAFE", size=0.26)
    return props


def wc_tiles(b, m, axis, c, lo, hi, z0, z1, side, gaps=(), w=0.6, h=0.3):
    """Glazed tiles (w x h, 6 mm joints) on grout over a wall: axis 'x' = wall along x at y = c, 'y' = along y at x = c;
    side = +1/-1 the room side; gaps = (a, b) door openings left bare."""
    t, j, o = 0.008, 0.006, 0.017       # o: in front of the walls' wooden skirting (iwall, 15 mm proud; 13-12 render)

    def cut(a, b_):
        """[a, b_] minus the door openings (13-12 game shot: tiles and grout stuck into / covered the doorway)."""
        parts = [(a, b_)]
        for ga, gb in gaps:
            parts = [q for pa, pb in parts for q in ((pa, min(pb, ga)), (max(pa, gb), pb)) if q[1] - q[0] > 0.02]
        return parts

    def slab(ua, ub, za, zb, d0, d1, name, mat):
        if axis == "x":
            b.box(name, (ua, d0, za), (ub, d1, zb), mat)
        else:
            b.box(name, (d0, ua, za), (d1, ub, zb), mat)

    g0, g1 = sorted((c, c + side * o))
    for ua, ub in cut(lo, hi):
        slab(ua, ub, z0, z1, g0, g1, "WC_grout", m.grout)
    d0, d1 = sorted((c + side * o, c + side * (o + t)))
    for r, z in enumerate(np.arange(z0, z1 - h / 2, h)):
        off = (r % 2) * w / 2                                           # running bond
        za, zb = z + j / 2, min(z + h - j / 2, z1)
        for u in np.arange(lo - off, hi, w):
            for ua, ub in cut(max(u + j / 2, lo), min(u + w - j / 2, hi)):
                slab(ua, ub, za, zb, d0, d1, "WC_tile", m.wc_tile)


def wc_cubicles(b, m, props, xw, xf, y0, n, wid, z):
    """n cubicles against the wall x = xw, fronts at x = xf (either side), y0 upwards, each wid wide: raised HPL
    partitions on steel feet, anthracite pilasters, oak doors with a lock indicator, a top rail, a wall-hung toilet
    (model 'wc_toilet'), flush plate, roll holder and bin."""
    sd = 1.0 if xf > xw else -1.0                                       # towards the aisle
    x0, x1 = sorted((xw, xf))
    for k in range(n + 1):                                              # partitions (the first one is the end wall)
        y = y0 + k * wid
        if k > 0:
            b.box("WC_partition", (x0, y - 0.015, z + 0.15), (x1, y + 0.015, z + 2.05), m.anthracite)
            b.box("WC_foot", (xf - sd * 0.06 - 0.02, y - 0.02, z), (xf - sd * 0.06 + 0.02, y + 0.02, z + 0.15), m.steel)
    for k in range(n):
        ya, yb = y0 + k * wid, y0 + (k + 1) * wid
        dw = min(0.7, wid - 0.2)
        dy0 = (ya + yb) / 2 - dw / 2
        f0, f1 = sorted((xf - sd * 0.015, xf + sd * 0.015))
        b.box("WC_pilaster", (f0, ya + 0.015, z + 0.15), (f1, dy0 - 0.005, z + 2.05), m.anthracite)
        b.box("WC_pilaster", (f0, dy0 + dw + 0.005, z + 0.15), (f1, yb - 0.015, z + 2.05), m.anthracite)
        b.box("WC_door", (f0, dy0, z + 0.15), (f1, dy0 + dw, z + 2.0), m.oak, bevel=0.004)
        for zh in (z + 0.4, z + 1.75):                                  # hinges
            b.box("WC_hinge", (f0 - 0.006, dy0 + 0.01, zh), (f1 + 0.006, dy0 + 0.05, zh + 0.08), m.steel)
        hx = xf + sd * 0.03
        b.box("WC_handle", (min(hx, xf), dy0 + dw - 0.14, z + 0.98), (max(hx, xf), dy0 + dw - 0.04, z + 1.01), m.steel)
        b.box("WC_indicator", (min(hx, xf), dy0 + dw - 0.11, z + 1.06), (max(hx, xf), dy0 + dw - 0.07, z + 1.1),
              m.green if k % 3 else m.red)
        yc = (ya + yb) / 2
        if have("wc_toilet"):
            props.append(("wc_toilet", xw + sd * 0.23, yc, z + 0.1, 90.0 if sd > 0 else -90.0, 0.33))   # hung: 10 cm free floor, seat at ~43 cm
        else:                                                           # the bowl drawn (model not on this machine)
            b.box("WC_bowl", (min(xw, xw + sd * 0.55), yc - 0.18, z + 0.25), (max(xw, xw + sd * 0.55), yc + 0.18, z + 0.42), m.white, bevel=0.05)
            b.box("WC_seat", (min(xw + sd * 0.1, xw + sd * 0.56), yc - 0.19, z + 0.42), (max(xw + sd * 0.1, xw + sd * 0.56), yc + 0.19, z + 0.44), m.white, bevel=0.01)
        b.box("WC_flushplate", (min(xw, xw + sd * 0.012), yc - 0.11, z + 1.0), (max(xw, xw + sd * 0.012), yc + 0.11, z + 1.16), m.white, bevel=0.003)
        b.box("WC_flushbutton", (min(xw, xw + sd * 0.018), yc - 0.08, z + 1.03), (max(xw, xw + sd * 0.018), yc + 0.08, z + 1.13), m.steel, bevel=0.003)
        b.box("WC_roll", (xw + sd * 0.45 - 0.06, yb - 0.13, z + 0.7), (xw + sd * 0.45 + 0.06, yb - 0.03, z + 0.82), m.steel, bevel=0.01)
        b.box("WC_bin", (xw + sd * 0.75 - 0.12, ya + 0.04, z), (xw + sd * 0.75 + 0.12, ya + 0.22, z + 0.35), m.steel, bevel=0.01)
    b.box("WC_toprail", (min(xf, xf + sd * 0.04), y0, z + 2.05), (max(xf, xf + sd * 0.04), y0 + n * wid, z + 2.09), m.steel)


def wc_vanity(b, m, props, xw, y0, y1, z, n, sd=1.0):
    """Floating stone vanity against the wall x = xw with n basins, oak front, a mirror with a light strip, soap
    dispensers and a paper towel box (beside it, towards y1)."""
    xa, xb = sorted((xw, xw + sd * 0.55))         # sd: +1 the room is at +x of the wall
    b.box("WC_vanity_top", (xa, y0, z + 0.82), (xb, y1, z + 0.86), m.marble, bevel=0.005)
    b.box("WC_vanity_front", (min(xw + sd * 0.53, xw + sd * 0.55), y0, z + 0.6), (max(xw + sd * 0.53, xw + sd * 0.55), y1, z + 0.82), m.oak)
    for yb in np.linspace(y0 + (y1 - y0) / (2 * n), y1 - (y1 - y0) / (2 * n), n):
        if have("wc_wastafel"):
            props.append(("wc_wastafel", xw + sd * 0.3, yb, z + 0.86, 90.0 if sd > 0 else -90.0, 0.16))
        else:
            b.box("WC_basin", (xw + sd * 0.3 - 0.2, yb - 0.25, z + 0.86), (xw + sd * 0.3 + 0.2, yb + 0.25, z + 0.98), m.white, bevel=0.04)
        b.box("WC_tap", (min(xw + sd * 0.04, xw + sd * 0.09), yb - 0.025, z + 0.86), (max(xw + sd * 0.04, xw + sd * 0.09), yb + 0.025, z + 1.12), m.steel, bevel=0.01)
        b.box("WC_spout", (min(xw + sd * 0.04, xw + sd * 0.2), yb - 0.015, z + 1.08), (max(xw + sd * 0.04, xw + sd * 0.2), yb + 0.015, z + 1.11), m.steel, bevel=0.005)
        b.box("WC_soap", (min(xw, xw + sd * 0.08), yb + 0.3, z + 1.05), (max(xw, xw + sd * 0.08), yb + 0.38, z + 1.25), m.white, bevel=0.01)
    b.box("WC_mirror", (min(xw, xw + sd * 0.012), y0 + 0.05, z + 1.15), (max(xw, xw + sd * 0.012), y1 - 0.05, z + 2.05), m.glass)
    b.box("WC_mirror_frame", (min(xw, xw + sd * 0.01), y0 + 0.03, z + 1.13), (max(xw, xw + sd * 0.01), y1 - 0.03, z + 2.07), m.anthracite)
    b.box("WC_lightstrip", (min(xw, xw + sd * 0.08), y0 + 0.1, z + 2.12), (max(xw, xw + sd * 0.08), y1 - 0.1, z + 2.16), m.white)
    b.box("WC_towels", (min(xw, xw + sd * 0.13), y1 + 0.15, z + 1.1), (max(xw, xw + sd * 0.13), y1 + 0.45, z + 1.5), m.steel, bevel=0.01)
    b.box("WC_towelbin", (xw + sd * 0.2 - 0.15, y1 + 0.12, z), (xw + sd * 0.2 + 0.15, y1 + 0.48, z + 0.6), m.steel, bevel=0.01)


def toilets_cloak(b, m, rng):
    """Toilets (gents, ladies) and the cloakroom with its counter, coat rails and lockers.
    Toilets redone 13-12 (Rafi: "1 kale gang met 2 wc hokjes", the basin top ran across the door) after real museum /
    station toilets: tiled walls, dark floor tiles, a row of raised-partition cubicles along one long wall, urinals
    with modesty panels (gents), a floating stone vanity with mirror and light strip by the entrance, towel box and
    bin, a hand dryer; the door from the corridor stays clear."""
    z = PL
    props = []
    yt = YF - IW / 2
    for x0, x1, txt, door in ((WI0 + IW / 2, 15.85, "HEREN", 14.8), (16.05, 18.28, "DAMES", 17.2)):
        gents = txt == "HEREN"
        # dark 60x60 floor tiles
        b.box("WC_floor_grout", (x0, T, z), (x1, yt, z + 0.004), m.grout)
        for xx in np.arange(x0, x1, 0.6):
            for yy in np.arange(T, yt, 0.6):
                b.box("WC_floor", (xx + 0.003, yy + 0.003, z + 0.004), (min(xx + 0.597, x1), min(yy + 0.597, yt), z + 0.012), m.wc_floor)
        # tiles to 2.1 m on all four walls, the door left bare
        wc_tiles(b, m, "y", x0, T, yt, z, z + 2.1, 1)
        wc_tiles(b, m, "y", x1, T, yt, z, z + 2.1, -1)
        wc_tiles(b, m, "x", T, x0, x1, z, z + 2.1, 1)
        wc_tiles(b, m, "x", yt, x0, x1, z, z + 2.1, -1, gaps=[(door - 0.5, door + 0.5)])
        if gents:
            # cubicles along the west wall, urinals opposite further on, vanity by the door
            wc_cubicles(b, m, props, x0 + 0.012, x0 + 1.35, T, 4, 1.0, z)
            for k, y in enumerate((5.5, 6.2, 6.9)):
                if have("wc_urinoir"):
                    props.append(("wc_urinoir", x1 - 0.18, y, z + 0.45, -90.0, 0.65))
                else:
                    b.box("WC_urinal", (x1 - 0.36, y - 0.18, z + 0.45), (x1 - 0.01, y + 0.18, z + 1.05), m.white, bevel=0.06)
                b.box("WC_urinal_flush", (x1 - 0.06, y - 0.05, z + 1.2), (x1 - 0.01, y + 0.05, z + 1.32), m.steel, bevel=0.005)
            for y in (5.15, 5.85, 6.55, 7.25):
                b.box("WC_modesty", (x1 - 0.48, y - 0.01, z + 0.55), (x1 - 0.012, y + 0.01, z + 1.65), m.anthracite, bevel=0.004)
            wc_vanity(b, m, props, x0 + 0.012, 6.3, 8.5, z, 2)
            dry_x, dry_y = x1 - 0.012, 8.8
        else:
            wc_cubicles(b, m, props, x1 - 0.012, x1 - 1.35, T, 5, 1.0, z)
            wc_vanity(b, m, props, x0 + 0.012, 6.3, 8.9, z, 2)
            # fold-down baby changing table on the east wall
            b.box("WC_changing", (x1 - 0.55, 6.6, z + 0.85), (x1 - 0.012, 7.5, z + 0.95), m.oak, bevel=0.01)
            b.box("WC_changing_back", (x1 - 0.05, 6.6, z + 0.95), (x1 - 0.012, 7.5, z + 1.3), m.anthracite)
            dry_x, dry_y = x1 - 0.012, 8.4
        if have("wc_handdroger"):
            props.append(("wc_handdroger", dry_x - 0.12, dry_y, z + 1.1, -90.0, 0.3))
        else:
            b.box("WC_dryer", (dry_x - 0.2, dry_y - 0.15, z + 1.1), (dry_x, dry_y + 0.15, z + 1.45), m.steel, bevel=0.03)
            b.box("WC_dryer_slot", (dry_x - 0.21, dry_y - 0.12, z + 1.12), (dry_x - 0.19, dry_y + 0.12, z + 1.15), m.anthracite)
        sign(b, m, (x0 + x1) / 2, YF + IW / 2, 0, 1, z + 2.6, txt, size=0.14, mat=m.white)
        for y in (2.5, 7.5):
            LAMPS.append(((x0 + x1) / 2, y, ZC0 - 0.5))
    # cloakroom
    b.box("Cloak_counter", (18.6, 7.2, z), (24.2, 7.8, z + 1.05), m.wood)
    b.box("Cloak_top", (18.55, 7.15, z + 1.05), (24.25, 7.85, z + 1.1), m.marble)
    for y in (2.2, 4.4):
        b.box("Coat_rail", (19.0, y - 0.02, z + 1.8), (24.0, y + 0.02, z + 1.84), m.steel)
        for x in np.arange(19.2, 23.9, 0.32):
            if rng.random() < 0.75:
                b.box("Coat", (x - 0.12, y - 0.3, z + 0.75 + rng.uniform(0, 0.25)), (x + 0.12, y + 0.3, z + 1.8),
                      rng.choice(m.goods[:4]))
    for k in range(8):                                                    # lockers on the toilet wall
        for r in range(4):
            y = 0.9 + k * 0.45
            b.box("Locker", (18.48, y, z + r * 0.48), (18.98, y + 0.43, z + r * 0.48 + 0.46), m.locker)
    sign(b, m, 21.4, YF + IW / 2, 0, 1, z + 3.5, "GARDEROBE", size=0.2)
    lamp(b, m, 21.4, 5.0, ZC0)
    return props


def have(name):
    """Is this prop's model there (the newest downloads may still be missing on a machine)?"""
    return (ROOT / "assets" / "museum_props" / f"{name.partition(':')[0]}.glb").exists()


def yaw_of(nx, ny):
    """Prop yaw that turns its front (-y at yaw 0) to face (nx, ny)."""
    return math.degrees(math.atan2(nx, -ny))


def covers(m):
    return list(m.canvas) + [m.white, m.red, m.blue_steel, m.yellow, m.accent, m.orange, m.green_wall]


def _inv(pack):
    return json.loads((ROOT / "assets" / "museum_props" / "inventory.json").read_text())[pack]


BOOKS_UP = 12        # boeken_modern: 12 real books standing up, each two parts (cover 2k, pages 2k+1)


def books_row(b, m, f, u0, u1, w0, z, rng, hmax=0.3, d=0.2):
    """Real book models standing in a row in frame f between u0 and u1, backs at w0, spines to the room (w < w0).
    Returns props. Runs of 4..12 books, now and then a gap or a book leaning."""
    inv, props, u = _inv("boeken_modern"), [], u0 + 0.02
    out = f.p(0, -1, 0) - f.p(0, 0, 0)                                  # towards the room
    yw = yaw_of(out.x, out.y)
    while u < u1 - 0.05:
        k = rng.randrange(BOOKS_UP)
        sx, sy, sz = inv[2 * k]["size"]
        h = rng.uniform(0.2, hmax)
        t = sx / sz * h
        if u + t > u1 - 0.02:
            break
        dp = sy / sz * h
        p = f.p(u + t / 2, w0 - dp / 2 - 0.01, z)
        props.append((f"boeken_modern:{2 * k}-{2 * k + 1}", p.x, p.y, p.z, yw, h))
        u += t + 0.003 + (rng.uniform(0.04, 0.15) if rng.random() < 0.08 else 0.0)
    return props


def book_pile(x, y, z, yw, rng, n=None, ln=0.26):
    """A pile of real coffee-table books lying flat (boekenstapel_modern), the same title or mixed."""
    inv, props, zz = _inv("boekenstapel_modern"), [], z
    k = rng.randrange(len(inv))
    for _ in range(n or rng.randint(1, 5)):
        if rng.random() < 0.3:
            k = rng.randrange(len(inv))
        sx, sy, sz = inv[k]["size"]
        h = sz * ln / max(sx, sy)
        props.append((f"boekenstapel_modern:{k}", x + rng.uniform(-0.01, 0.01), y + rng.uniform(-0.01, 0.01), zz,
                      yw + rng.uniform(-4, 4), h))
        zz += h
    return props


def wall_unit(b, m, x, y, nx, ny, ln, z, rng, h=2.5, dp=0.42):
    """Built-in white shelving on a wall facing (nx, ny), centred on (x, y): dark accent back, bays of ~0.9 m,
    five boards full of real books. Returns (world spots (x, y, z, yaw) on the boards for small props, book props)."""
    f, sw = facing(x, y, nx, ny), m.shopwhite
    a, c = -ln / 2, ln / 2
    b.fbox("Unit_back", f, a, c, -0.02, 0.0, z, z + h, m.accent)
    b.fbox("Unit_plinth", f, a, c, -dp, -0.02, z, z + 0.1, sw)
    b.fbox("Unit_top", f, a - 0.02, c + 0.02, -dp - 0.02, 0.0, z + h - 0.05, z + h, sw)
    n = max(1, round(ln / 0.9))
    bw = ln / n
    for k in range(n + 1):
        u = a + k * bw
        b.fbox("Unit_side", f, u - 0.015, u + 0.015, -dp, -0.02, z, z + h, sw)
    spots, props, zs = [], [], [z + 0.1 + j * (h - 0.15) / 5 for j in range(5)]
    for j, zz in enumerate(zs):
        b.fbox("Unit_board", f, a, c, -dp, -0.02, zz, zz + 0.025, sw)
        for k in range(n):
            u0, u1 = a + k * bw + 0.02, a + (k + 1) * bw - 0.02
            if rng.random() < 0.22 and j > 0:                         # leave room for a prop (mug, replica, globe)
                p = f.p((u0 + u1) / 2, -dp / 2, zz + 0.025)
                spots.append((p.x, p.y, p.z, yaw_of(nx, ny)))
                props += books_row(b, m, f, u0, u0 + 0.25, -0.02, zz + 0.025, rng)
                continue
            props += books_row(b, m, f, u0, u1, -0.02, zz + 0.025, rng, hmax=min(0.3, (h - 0.15) / 5 - 0.07))
    return spots, props


def island(b, m, x, y, w, d, z, rng, h=0.85):
    """White island display table, oak top, covered in piles of real books (coffee-table books, art books,
    magazines) and a few real books standing up. Returns (x, y, top z, props); the middle stays free for a replica."""
    b.box("Island_kick", (x - w / 2 + 0.06, y - d / 2 + 0.06, z), (x + w / 2 - 0.06, y + d / 2 - 0.06, z + 0.08), m.iron)
    b.box("Island", (x - w / 2, y - d / 2, z + 0.08), (x + w / 2, y + d / 2, z + h - 0.03), m.shopwhite, bevel=0.01)
    b.box("Island_top", (x - w / 2 - 0.02, y - d / 2 - 0.02, z + h - 0.03), (x + w / 2 + 0.02, y + d / 2 + 0.02, z + h),
          m.oak, bevel=0.005)
    zt, props = z + h, []
    extra = [n for n in ("kunstboeken", "tijdschriften") if have(n)]
    nu, nv = int(w / 0.3), int(d / 0.32)
    for i in range(nu):
        for j in range(nv):
            cx, cy = x - w / 2 + (i + 0.5) * w / nu, y - d / 2 + (j + 0.5) * d / nv
            if abs(cx - x) < 0.25 and abs(cy - y) < 0.25:
                continue
            yw = rng.choice((0.0, 180.0)) if j else 0.0
            if extra and rng.random() < 0.3:
                props.append((rng.choice(extra), cx, cy, zt, yw + rng.uniform(-5, 5), 0.08))
            else:
                props += book_pile(cx, cy, zt, yw, rng)
    inv = _inv("boeken_modern")
    for sgn in (-1, 1):                                                 # a few books standing up, covers out
        for k in range(3):
            q = rng.randrange(BOOKS_UP)
            sx, sy, sz = inv[2 * q]["size"]
            props.append((f"boeken_modern:{2 * q}-{2 * q + 1}", x + sgn * 0.15 + (k - 1) * 0.04 * sgn, y, zt,
                          90.0 if sgn < 0 else -90.0, 0.26))
    return x, y, zt, props


def track(b, m, x0, x1, y, zr, n=6):
    """Ceiling track with spotlights hanging from cables at height zr (and their Unreal lights)."""
    for x in (x0 + 0.3, x1 - 0.3):
        b.box("Track_cable", (x - 0.004, y - 0.004, zr), (x + 0.004, y + 0.004, ZC0), m.iron)
    b.box("Track", (x0, y - 0.025, zr - 0.05), (x1, y + 0.025, zr), m.iron)
    for k in range(n):
        x = x0 + (k + 0.5) * (x1 - x0) / n
        b.box("Spot", (x - 0.05, y - 0.05, zr - 0.25), (x + 0.05, y + 0.05, zr - 0.07), m.iron, bevel=0.01)
    for x in np.linspace(x0, x1, 4)[1:-1]:
        LAMPS.append((x, y, zr - 0.4))


def shop(b, m, rng):
    """Museum shop in the north-east, laid out like a modern museum shop (High Museum, The Broad, Rijksmuseum):
    light oak floor, white built-in shelving with dark backs full of books, white islands with piles of books,
    a clothes rail, a jewellery case, card racks, a long white till counter, spotlights on tracks."""
    z = PL
    props = []
    b.box("Shop_floor", (RX1 - T + IW / 2, T, z), (L - T, YF, z + 0.008), m.oak)
    # built-in shelving: east wall behind the till, west wall either side of the door, both faces of the stub wall
    spots = []
    for args in ((L - T, 8.6, -1, 0, 4.6), (RX1 - T + IW / 2, 1.25, 1, 0, 1.5), (RX1 - T + IW / 2, 9.5, 1, 0, 2.9),
                 (WI1 + IW / 2, 2.7, 1, 0, 4.2), (WI1 - IW / 2, 2.7, -1, 0, 4.2)):
        sp, pr = wall_unit(b, m, *args, z, rng)
        spots, props = spots + sp, props + pr
    # low white cabinets under the front windows, books face-out along the top
    for xa, xc in ((RX1 + 0.25, WI1 - 0.6), (WI1 + 0.6, L - T - 0.1)):
        b.box("Cabinet", (xa, T, z), (xc, T + 0.5, z + 0.9), m.shopwhite, bevel=0.01)
        b.box("Cabinet_top", (xa - 0.01, T, z + 0.9), (xc + 0.01, T + 0.52, z + 0.93), m.oak)
        props += books_row(b, m, F(xc, T + 0.12, -1, 0), 0.0, xc - xa, 0.0, z + 0.93, rng)   # spines to the room
    # posters above the shelving
    for x, y, nx, ny in ((L - T, 7.4, -1, 0), (L - T, 9.8, -1, 0), (RX1 - T + IW / 2, 9.5, 1, 0),
                         (WI1 + IW / 2, 2.7, 1, 0), (WI1 - IW / 2, 2.7, -1, 0)):
        painting(b, m, x, y, nx, ny, z + 3.6, 1.3, 1.7, rng)
    # islands: two rows, the middle aisle (door from the hall -> exit) stays open
    tops = [island(b, m, x, y, 1.8, 0.95, z, rng) for x, y in ((43.0, 2.7), (47.0, 2.7), (57.5, 2.6), (43.0, 7.4),
                                                                (47.0, 7.4), (51.6, 7.6), (55.0, 5.9))]
    reps = ["kat_beeld", "ramses", "griekse_kruik:1", "alexander", "kat_gayer_anderson", "jupiter", "anubis:0"]
    for (x, y, zt, pr), n in zip(tops, reps):
        props += pr
        props.append((n, x, y, zt, 0.0, 0.3))
    # nesting tables (two heights) with replicas, mugs and snow globes by the till
    for x, y, h in ((53.2, 9.9, 0.6), (53.9, 10.3, 0.9)):
        b.box("Nest_table", (x - 0.4, y - 0.3, z + h - 0.04), (x + 0.4, y + 0.3, z + h), m.oak)
        b.box("Nest_base", (x - 0.35, y - 0.25, z), (x + 0.35, y + 0.25, z + h - 0.04), m.shopwhite)
    props += [("mok", 53.0, 9.8, z + 0.6, 0.0, 0.1), ("mok", 53.3, 10.0, z + 0.6, 30.0, 0.1),
              ("kantoor90:45", 53.5, 9.75, z + 0.6, 0.0, None), ("sekhmet", 53.9, 10.3, z + 0.9, 0.0, 0.32)]
    # clothes rails with t-shirts on hangers
    for xa in (41.2, 44.6):
        xc = xa + 2.4
        for x in (xa, xc):
            b.box("Rail_post", (x - 0.015, 10.2 - 0.015, z), (x + 0.015, 10.2 + 0.015, z + 1.65), m.steel)
            b.box("Rail_foot", (x - 0.02, 9.9, z), (x + 0.02, 10.5, z + 0.03), m.steel)
        b.box("Rail", (xa, 10.2 - 0.012, z + 1.6), (xc, 10.2 + 0.012, z + 1.625), m.steel)
        for k in range(9):                              # museum print shirts (the Mona Lisa) on wooden hangers
            x, yw = xa + 0.25 + k * 0.24, 90.0 + rng.uniform(-6, 6)
            if have("tshirt_monalisa"):
                props += [("tshirt:0", x, 10.2, z + 1.44, yw, 0.18), ("tshirt_monalisa", x, 10.2, z + 0.78, yw, 0.68)]
            elif have("tshirt"):
                props.append(("tshirt", x, 10.2, z + 0.95, yw, 0.66))
    # jewellery: a glass counter case with busts and necklaces
    jx, jy = 53.4, 2.2
    b.box("Jewel_case", (jx - 0.9, jy - 0.35, z), (jx + 0.9, jy + 0.35, z + 0.85), m.shopwhite, bevel=0.01)
    b.box("Jewel_cloth", (jx - 0.86, jy - 0.31, z + 0.85), (jx + 0.86, jy + 0.31, z + 0.87), m.accent)
    b.box("Jewel_glass", (jx - 0.9, jy - 0.35, z + 0.85), (jx + 0.9, jy + 0.35, z + 1.25), m.glass)
    for k in range(3):
        x = jx - 0.6 + k * 0.6
        if have("sieradenbuste"):
            props.append(("sieradenbuste", x, jy + 0.1, z + 0.87, 0.0, 0.3))
        if have("ketting"):
            props.append(("ketting", x + 0.25, jy - 0.15, z + 0.87, 0.0, 0.05))
    # card racks
    if have("kaartenrek"):
        props += [("kaartenrek", 61.9, 2.2, z, yaw_of(-1, 0), 1.6), ("kaartenrek", 49.6, 6.6, z, yaw_of(0, -1), 1.6)]
    # the till: long white counter in front of the east shelving, an oak top, two tills
    cx0, cx1, cy = 56.0, 60.6, 8.1
    b.box("Counter", (cx0, cy - 0.35, z), (cx1, cy + 0.35, z + 0.95), m.shopwhite, bevel=0.02)
    b.box("Counter", (cx1 - 0.7, cy + 0.35, z), (cx1, cy + 2.0, z + 0.95), m.shopwhite, bevel=0.02)
    b.box("Counter_top", (cx0 - 0.03, cy - 0.38, z + 0.95), (cx1 + 0.03, cy + 0.38, z + 0.98), m.oak)
    b.box("Counter_top", (cx1 - 0.73, cy + 0.35, z + 0.95), (cx1 + 0.03, cy + 2.03, z + 0.98), m.oak)
    zt = z + 0.98
    for x in (57.0, 59.2):                              # till: POS screen, keyboard, receipt printer + card terminal
        if have("kassa_pos"):
            props += [("kassa_pos", x, cy + 0.05, zt, 180.0, 0.42)]
        else:
            props.append(("kassa:1", x, cy + 0.1, zt, 180.0, 0.4))
        if have("pinautomaat"):
            props.append(("pinautomaat", x - 0.45, cy - 0.2, zt, 0.0, 0.16))
    props += [("tas:1-3", 58.1, cy, zt, 20.0, 0.25), ("tas:1-3", 60.2, cy + 1.2, zt, 100.0, 0.25),
              ("knuffels:2", 56.3, cy - 0.1, zt, 200.0, 0.22), ("mok", 59.9, cy + 0.6, zt, 0.0, 0.1)]
    if have("sneeuwbol"):
        props += [("sneeuwbol", 56.6 + k * 0.14, cy - 0.22, zt, 0.0, 0.12) for k in range(4)]
    # small props on the shelf spots
    small = [("mok", 0.1), ("kat_beeld", 0.22), ("griekse_kruik:1", 0.2), ("knuffels:2", 0.22), ("mok", 0.1),
             ("alexander", 0.2), ("tas:1-3", 0.2)] + ([("sneeuwbol", 0.12)] * 2 if have("sneeuwbol") else [])
    for x, y, zz, yw in spots:
        n, h = rng.choice(small)
        props.append((n, x, y, zz, yw, h))
    sign(b, m, RX1 - T - IW / 2, 5.45, -1, 0, z + 4.5, "MUSEUMWINKEL", size=0.24)
    sign(b, m, RX1 - T + IW / 2, 5.0, 1, 0, z + 4.6, "MUSEUMWINKEL", size=0.3, mat=m.white, plate=m.accent)
    sign(b, m, L - T - 0.02, 4.2, -1, 0, z + 3.5, "UITGANG", size=0.2, mat=m.white, plate=m.green)
    for y in (2.6, 5.0, 7.6, 10.0):
        track(b, m, 40.6, 62.8, y, ZC0 - 1.6)
    return props + [("monstera", 40.6, 7.6, z, 0.0, 1.3), ("monstera", 62.8, 1.2, z, 90.0, 1.4),
                    ("monstera", 50.0, 9.8, z, 30.0, 1.2), ("brandblusser", 62.95, 5.6, z, -90.0, 0.6)]


def by_len(name, ln):
    """Target height for a prop that should be `ln` m long (its largest side on the floor), from inventory.json."""
    pack, _, i = name.partition(":")
    sx, sy, sz = json.loads((ROOT / "assets" / "museum_props" / "inventory.json").read_text())[pack][int(i or 0)]["size"]
    return ln * sz / max(sx, sy)


def egypt(b, m, rng):
    """West wing, ground floor: Egypt (sarcophagi, an obelisk, seated kings, cases) and Mesopotamia (reliefs)."""
    z, x0, x1 = PL, T, XW - IW / 2
    xm = (x0 + x1) / 2
    (a1, b1), (a2, b2), (a3, b3), (a4, b4) = rooms_y()
    props = []
    # room 1: the coffin of Ankh-Khonsu (box and lid side by side), a sphinx, Anubis
    for y, part in ((a1 + 4.0, "kist_ankh_khonsu:0"), (b1 - 4.0, "kist_ankh_khonsu:1")):
        props.append((part, xm, y, plinth(b, m, xm, y, z, 2.3, 0.6, m.stone), 0.0, by_len(part, 2.0)))
    ym = (a1 + b1) / 2
    props.append(("sfinx:0", xm, ym, plinth(b, m, xm, ym, z, 3.4, 0.45, m.stone), 0.0, by_len("sfinx:0", 3.0)))
    props.append(("anubis:0", x0 + 1.2, ym, plinth(b, m, x0 + 1.2, ym, z, 0.9, 0.5, m.stone), 90.0, 1.8))
    # obelisk in room 2, flanked by two seated kings
    f = F(xm - 0.5, (a2 + b2) / 2, 1, 0)
    b.fbox("Obelisk_base", f, -0.3, 1.3, -0.8, 0.8, z, z + 0.6, m.stone)
    b.prism("Obelisk", f, [(0.0, z + 0.6), (1.0, z + 0.6), (0.75, z + 5.0), (0.5, z + 5.4), (0.25, z + 5.0)], -0.5, 0.5,
            m.sand_stone)
    ym = (a2 + b2) / 2                                                     # flanked by Ramses II and Sekhmet
    props.append(("ramses", xm - 1.5, ym - 5.0, plinth(b, m, xm - 1.5, ym - 5.0, z, 1.6, 0.6, m.stone), 90.0, 2.4))
    props.append(("sekhmet", xm - 1.5, ym + 5.0, plinth(b, m, xm - 1.5, ym + 5.0, z, 0.9, 0.5, m.stone), 90.0, 1.6))
    # room 3: glass cases with small finds, cabinets on the corridor wall
    finds = iter([n for n in ("kat_beeld", "thoth", "kat_gayer_anderson", "stele", "griekse_kruik", "anubis:0") if have(n.partition(":")[0])] * 2)
    for y in np.linspace(a3 + 3.5, b3 - 3.5, 3):
        for x in (xm - 2.2, xm + 2.2):
            case(b, m, x, y, z, 1.4, 0.8, 7, rng)
            n = next(finds, None)
            if n:
                props.append((n, x, y, z + 0.97, 90.0, 0.3))
    for y in (a3 + 4.0, b3 - 4.0):
        props.append(("showcases_pack", x1 - 0.45, y, z, 180.0, 2.0))
    for y, n, h, ph in zip(np.linspace(a3 + 3.0, b3 - 3.0, 4), ("kat_beeld", "kat_gayer_anderson", "stele", "thoth"),
                           (1.2, 0.45, 1.1, 0.5), (0.4, 1.1, 0.3, 1.1)):
        props.append((n, x0 + 1.0, y, plinth(b, m, x0 + 1.0, y, z, 0.7, ph, m.stone), 90.0, h))
    # room 4: Mesopotamian reliefs on the walls, two great winged bulls at the opening
    for y in np.linspace(a4 + 2.5, b4 - 2.5, 4):
        f = facing(x1, y, -1, 0)
        b.fbox("Relief", f, -1.4, 1.4, -0.12, 0.0, z + 0.4, z + 3.2, m.sand_stone)
        for zz in np.arange(z + 0.7, z + 3.0, 0.45):
            b.fbox("Relief_band", f, -1.3, 1.3, -0.16, -0.12, zz, zz + 0.12, m.stone)
    for x in (xm - 1.9, xm + 1.9):
        y = a4 + 1.6
        b.box("Lamassu", (x - 0.5, y, z), (x + 0.5, y + 3.0, z + 3.4), m.sand_stone)
        b.box("Lamassu_head", (x - 0.4, y - 0.4, z + 2.4), (x + 0.4, y + 0.2, z + 3.6), m.sand_stone)
        f = F(x, y, 0, 1)
        b.prism("Lamassu_wing", f, [(0.3, z + 1.8), (2.9, z + 2.4), (2.9, z + 3.6), (0.3, z + 3.0)], -0.56, -0.5,
                m.sand_stone)
    for (a, c), txt in zip(rooms_y(), ("EGYPTE I", "EGYPTE II", "EGYPTE III", "MESOPOTAMIE")):
        sign(b, m, XW + IW / 2, (a + c) / 2 + 2.2, 1, 0, z + 3.9, txt, size=0.18)
        for y in (a + (c - a) / 3, a + 2 * (c - a) / 3):
            lamp(b, m, xm, y, ZC0)
        bench(b, m, xm + 3.6, (a + c) / 2, z, along_x=False)
    return props


def greek(b, m, rng):
    """East wing, ground floor: Greeks and Romans (statues, busts on herms, a mosaic floor, amphoras)."""
    z, x0, x1 = PL, XE + IW / 2, L - T
    xm = (x0 + x1) / 2
    (a1, b1), (a2, b2), (a3, b3), (a4, b4) = rooms_y()
    props = [("apollo", xm, (a1 + b1) / 2, plinth(b, m, xm, (a1 + b1) / 2, z, 1.4, 0.9), -90.0, 2.3)]
    for y, (n, h) in zip(np.linspace(a1 + 2.5, b1 - 2.5, 4), (("alexander", 0.75), ("griekse_kruik:1", 0.55),
                                                              ("jupiter", 0.75), ("griekse_kruik:1", 0.55))):
        props.append((n, x1 - 0.8, y, plinth(b, m, x1 - 0.8, y, z, 0.5, 1.15), -90.0, h))
    # room 2: mosaic floor, the torso, columns
    for i in range(10):
        for j in range(12):
            if (i + j) % 3:
                continue
            tx, ty = x0 + 0.5 + i * 0.95, a2 + 3.0 + j * 1.1
            b.box("Mosaic", (tx, ty, z), (tx + 0.9, ty + 1.05, z + 0.006), (m.red, m.blue, m.sand_stone)[(i * j) % 3])
    props.append(("torso", xm, (a2 + b2) / 2, plinth(b, m, xm, (a2 + b2) / 2, z, 1.0, 0.8), -90.0, 1.4))
    props.append(("aphrodite:1", xm, a2 + 5.0, plinth(b, m, xm, a2 + 5.0, z, 1.0, 0.5), 180.0, 1.15))
    for y in (a2 + 2.0, b2 - 2.0):
        for x in (x0 + 1.2, x1 - 1.2):
            b.box("Column_frag", (x - 0.35, y - 0.35, z), (x + 0.35, y + 0.35, z + 2.6), m.marble, bevel=0.04)
            b.box("Column_frag_cap", (x - 0.5, y - 0.5, z + 2.6), (x + 0.5, y + 0.5, z + 2.95), m.marble)
    # room 3: amphoras in tall cases
    for y in np.linspace(a3 + 3.0, b3 - 3.0, 3):
        props += [("vitrine_glas", xm, y, z, 0.0, 1.6), ("amforen", xm, y, z + 0.9, 0.0, 0.4)]
    for y in (a3 + 4.5, b3 - 4.5):
        props.append(("showcases_pack", x1 - 0.45, y, z, 180.0, 2.0))
    # room 4: Rome: busts on a long shelf, a marble relief, a sarcophagus
    busts = ("romeinse_buste:0", "jupiter", "buste_cc0", "romeinse_buste:0", "buste_lady", "alexander")
    for y, n in zip(np.linspace(a4 + 2.0, b4 - 2.0, 6), busts):
        props.append((n, x0 + 0.6, y, plinth(b, m, x0 + 0.6, y, z, 0.45, 1.2), 90.0, 0.7 if n == "alexander" else 0.6))
    f = facing(x1, (a4 + b4) / 2, -1, 0)
    b.fbox("Relief", f, -2.5, 2.5, -0.15, 0.0, z + 1.0, z + 2.6, m.marble)
    props.append(("sarcofaag", xm, (a4 + b4) / 2, plinth(b, m, xm, (a4 + b4) / 2, z, 1.3, 0.3, m.stone), 0.0, 2.0))
    for (a, c), txt in zip(rooms_y(), ("GRIEKENLAND", "ROME", "AMFOREN", "ROMEINSE BEELDEN")):
        sign(b, m, XE - IW / 2, (a + c) / 2 + 2.2, -1, 0, z + 3.9, txt, size=0.18)
        for y in (a + (c - a) / 3, a + 2 * (c - a) / 3):
            lamp(b, m, xm, y, ZC0)
    return props


def staff(b, m, rng):
    """Staff zone, ground floor: lockers at the staff entrance, the canteen, the depot, the security room."""
    z = PL
    props = []
    # locker room (between the canteen and the loading room), benches
    for k in range(12):
        x = 14.0 + k * 0.45
        if 18.9 < x < 20.2:
            continue
        for r in (0, 1):
            b.box("Locker", (x, YB + IW / 2, z + r * 0.95), (x + 0.42, YB + 0.6, z + r * 0.95 + 0.92), m.locker)
    for k in range(8):
        y = 92.5 + k * 0.45
        for r in (0, 1):
            b.box("Locker", (WI0 + IW / 2, y, z + r * 0.95), (WI0 + 0.6, y + 0.42, z + r * 0.95 + 0.92), m.locker)
    bench(b, m, 17.0, 94.5, z)
    lamp(b, m, 17.0, 95.0, ZC0, "panel")
    lamp(b, m, 22.6, 97.5, ZC0, "panel")
    # canteen in the SW corner hall (beside the staff stair)
    # real tables and chairs (Rafi 01-12: the box chairs had odd legs); a plastered wall closes off the staff stair
    b.box("Stair_partition", (3.9, 89.0, z), (4.1, DP - T, ZC0), m.wall)
    for x, y in [(x, y) for x in (5.6, 8.4, 11.2) for y in (89.0, 92.2, 95.4)]:     # Rafi 01-12: more tables
        props.append(("wooden_table_02", x, y, z, 0.0, 0.76))
        for dx in (-0.27, 0.27):
            props += [("dining_chair_02", x + dx, y + 0.55, z, 0.0, 0.92),
                      ("dining_chair_02", x + dx, y - 0.55, z, 180.0, 0.92)]
    props += [("mok", 5.8, 89.0, z + 0.76, 30.0, 0.1), ("mok", 8.2, 95.5, z + 0.76, -60.0, 0.1),
              ("wall_clock", 4.13, 92.3, z + 2.2, 90.0, 0.32), ("metal_trash_can", 4.5, 96.6, z, 0.0, 0.7),
              ("potted_plant_01", 13.0, 88.2, z, 0.0, 1.3)]
    # kitchen run against the back wall (Sketchfab models: cabinets with sink and wall units, a fridge beside it)
    props += [("keukenblok:2", 7.6, DP - T - 0.35, z, 0.0, None),
              ("keukenapparatuur:5", 10.0, DP - T - 0.47, z, 0.0, None),
              ("koffiemachine", 6.4, DP - T - 0.35, z + 0.9, 0.0, 0.45),
              ("vintage_microwave", 8.6, DP - T - 0.3, z + 0.9, 0.0, 0.3),
              ("sofa_02", 13.0, 97.0, z, -90.0, None), ("modern_coffee_table_01", 12.0, 97.0, z, 90.0, None)]
    # wooden wainscot so the tall room is not all white plaster (Rafi 01-12: "veel te wit")
    # (13-12 test: the wainscot ran across the staff door at the corridor end, x 11.7-12.8, and stopped guard Henk)
    dx0, dx1 = (XW + WI0) / 2 - 0.55, (XW + WI0) / 2 + 0.55
    for lo, hi in (((4.1, 89.0, z), (4.13, DP - T, z + 1.2)), ((4.1, YI1 + IW / 2, z), (dx0, YI1 + IW / 2 + 0.03, z + 1.2)),
                   ((dx1, YI1 + IW / 2, z), (WI0, YI1 + IW / 2 + 0.03, z + 1.2)),
                   ((WI0 - IW / 2 - 0.03, YI1, z), (WI0 - IW / 2, (YI1 + YB) / 2 - 0.6, z + 1.2)),  # gaps: the two doors
                   ((WI0 - IW / 2 - 0.03, (YI1 + YB) / 2 + 0.6, z), (WI0 - IW / 2, YB + 2.5 - 0.55, z + 1.2)),
                   ((WI0 - IW / 2 - 0.03, YB + 2.5 + 0.55, z), (WI0 - IW / 2, DP - T, z + 1.2))):
        b.box("Wainscot", lo, hi, m.wood)
    sign(b, m, 8.0, YI1 + IW / 2, 0, 1, z + 2.7, "KANTINE", size=0.14, mat=m.white)
    # depot: pallet racking (two rows), crates and pallets on the floor
    for y0 in (93.2, 97.2):
        for x in np.arange(38.6, 50.0, 2.7):
            for yy in (y0, y0 + 1.1):
                b.box("Rack_post", (x, yy, z), (x + 0.08, yy + 0.08, z + 4.5), m.blue_steel)
        for zz in (z + 0.1, z + 1.6, z + 3.1):
            for yy in (y0, y0 + 1.1):
                b.box("Rack_beam", (38.6, yy, zz + 0.0), (49.8, yy + 0.08, zz + 0.12), m.orange)
            for x in np.arange(38.75, 49.4, 1.35):                     # wooden crates and stacks of boxes
                r, xc, yc, zb = rng.random(), x + 0.6, y0 + 0.58, zz + 0.12
                if r < 0.4:
                    props.append((f"kratten:{rng.choice((5, 6, 7))}", xc, yc, zb, rng.choice((0.0, 90.0)),
                                  rng.uniform(0.8, 1.0)))
                elif r < 0.85:
                    for k in range(rng.randint(2, 4)):
                        props.append((f"dozen:{rng.randint(0, 10)}", xc + rng.uniform(-0.3, 0.3),
                                      yc + rng.uniform(-0.25, 0.25), zb + k * 0.3, rng.uniform(-8, 8), 0.29))
    props += [("pallets", 40.5, 92.3, z, 0.0, 0.5), ("pallets", 44.0, 92.3, z, 90.0, 0.8)]
    # on the floor: crates, a covered piece, barrels; in the loading room crates waiting to go in
    for n, x, y, h in (("kratten:5", 47.5, 92.2, 1.1), ("kratten:6", 49.0, 92.3, 0.9), ("kratten:3", 39.5, 95.8, 1.0),
                       ("kratten:0", 49.3, 95.2, 1.0), ("kratten:2", 49.3, 96.0, 1.0), ("kratten:7", 31.0, 97.0, 1.2),
                       ("kratten:5", 33.5, 97.0, 1.0), ("kratten:6", 29.0, 98.0, 1.4), ("kratten:4", 33.0, 98.6, 0.6)):
        props.append((n, x, y, z if x > 38 else DOOR_Z0, rng.uniform(-10, 10), h))
    for x in (40.0, 44.0, 48.0):                                                  # bright work light over both aisles
        for y in (92.4, 95.75, 98.9):
            lamp(b, m, x, y, ZC0, "panel")
    sign(b, m, 44.0, YB - IW / 2, 0, -1, z + 3.4, "DEPOT", size=0.16, mat=m.white)
    # security room: a desk with a wall of monitors, two chairs, a key cabinet
    # the cameras whose pictures the monitors show (Blender renders them first, Unreal uses scene captures)
    zt = PL + 0.3 + 3.4
    cams = [((38.8, -0.7, z + 3.6), (31.0, 8.0, z + 0.5)),            # entrance hall, the gates
            ((CX0 + 0.5, CY0 + 0.5, F1 - 1.0), (32.0, 28.0, z)),         # hall, the treasury
            ((28.15, 25.15, zt - 0.35), (33.5, 30.0, z + 1.0)),          # inside the treasury
            ((L - T - 0.3, 30.8, ZC1 - 0.4), (58.0, 40.0, F1 + 1.2)),    # the top piece
            ((T + 0.3, 14.0, ZC1 - 0.4), (7.0, 40.0, F1 + 1.0)),         # painting gallery
            ((T + 0.3, 14.0, ZC0 - 0.4), (6.0, 30.0, z + 1.0)),          # Egypt
            ((CX1 - 0.5, CY1 - 0.5, F1 - 1.0), (32.0, 50.0, z)),         # café
            ((L - T - 0.3, T + 0.3, ZC0 - 0.4), (50.0, 8.0, z + 1.0)),   # shop
            ((WI0 + 0.3, YI1 + 0.3, ZC0 - 0.4), (WI1, YB - 1.0, z + 1.0)),  # staff corridor
            ((50.2, YB + 0.4, ZC0 - 0.4), (40.0, 98.0, z)),              # depot
            ((20.0, DP + 0.4, 3.2), (24.0, DP + 5.0, 0.0)),              # staff door outside
            ((24.0, DP + 0.4, 6.4), (32.0, DP + 9.0, 0.0))]              # loading dock outside
    for k, (pos, tgt) in enumerate(cams):
        i, r = k // 3, k % 3
        y = 93.0 + i * 1.3
        b.box("Monitor", (L - T - 0.12, y, z + 1.0 + r * 0.75), (L - T - 0.05, y + 1.2, z + 1.7 + r * 0.75), m.iron)
        o = b.box("Screen", (L - T - 0.125, y + 0.05, z + 1.05 + r * 0.75), (L - T - 0.12, y + 1.15,
                  z + 1.65 + r * 0.75), m.screen)
        CCTV.append(dict(pos=pos, tgt=tgt, screen=o.name, centre=(L - T - 0.125, y + 0.6, z + 1.35 + r * 0.75),
                         size=(1.1, 0.6)))
        yaw = math.degrees(math.atan2(tgt[0] - pos[0], -(tgt[1] - pos[1])))      # prop fronts face -y at yaw 0
        props.append(("beveiligingscamera:1", pos[0], pos[1], pos[2] - 0.2, yaw, 0.3))
    b.box("Sec_desk", (L - T - 1.2, 92.6, z + 0.72), (L - T - 0.15, 98.4, z + 0.76), m.wood)
    b.box("Sec_desk_base", (L - T - 1.1, 92.7, z), (L - T - 0.25, 93.2, z + 0.72), m.wood)
    zd = z + 0.76
    for y in (94.5, 96.8):
        props += [("office:3", L - T - 1.8, y, z, 90.0, 0.98),                     # chairs facing the screens
                  ("office:19", L - T - 0.7, y, zd, -90.0, 0.42), ("office:16", L - T - 0.95, y, zd, -90.0, 0.03),
                  ("office:11", L - T - 0.95, y + 0.4, zd, -90.0, 0.035)]
    props += [("office:18", L - T - 0.8, 95.7, zd, -90.0, 0.2), ("office:9", L - T - 0.9, 93.3, zd, -70.0, 0.04),
              ("office:20", L - T - 0.9, 98.0, zd, -100.0, 0.012), ("office:17", L - T - 0.5, 92.9, zd, -120.0, 0.6)]
    for k, y in enumerate((92.2, 93.0)):                                          # filing cabinets by the window
        props.append((f"filing_cabinets:{k}", 56.6, y + 0.3, z, 90.0, 1.35))
    props.append(("office:25", 56.0 + IW / 2 + 0.02, 95.5, z + 1.2, 0.0, 0.6))     # pin board: plans, rosters
    yn = DP - T                                                                   # north wall of the room
    props += [("kluisjes", 58.1, yn - 0.25, z, 0.0, 1.9), ("kantoor90:4,11", 56.6, yn - 0.3, z, 0.0, 1.3),
              ("klok", 60.6, yn - 0.03, z + 2.6, 0.0, 0.35), ("whiteboards:8", 61.2, yn - 0.4, z, 0.0, 1.85),
              ("brandblusser", 56.35, 94.2, z, 90.0, 0.6), ("kantoor90:139", 60.4, 98.6, z, 0.0, None),
              # paperwork desk: an old pc, the phone, binders
              ("office:27", 59.0, 97.6, z, 90.0, 0.75), ("office:3", 59.0, 96.85, z, 180.0, 0.98),
              ("kantoor90:37", 58.6, 97.8, zd - 0.01, 180.0, None), ("kantoor90:31", 58.6, 97.4, zd - 0.01, 180.0, None),
              ("kantoor90:131", 59.6, 97.7, zd - 0.01, 170.0, None), ("kantoor90:0-2", 59.4, 98.0, zd - 0.01, 0.0, None),
              ("kantoor90:45", 59.9, 97.4, zd - 0.01, 30.0, None)]
    for k, y in enumerate((93.6, 93.8, 94.0, 98.0)):                              # radios charging, mugs
        props.append(("portofoon", L - T - 0.45, y, zd, -90.0, None) if k < 3 else ("kantoor90:46", L - T - 0.9, y, zd, 0.0, None))
    b.box("Key_cabinet", (56.15, 97.0, z + 1.2), (56.3, 98.4, z + 2.2), m.steel)
    b.box("Sec_window", (56.0 - IW / 2 - 0.01, 92.0, z + 1.0), (56.0 + IW / 2 + 0.01, 92.05, z + 1.01), m.iron)
    sign(b, m, 59.5, YB + IW / 2, 0, 1, z + 2.6, "BEVEILIGING", size=0.14, mat=m.white)
    lamp(b, m, 60.0, 95.5, ZC0, "panel")
    # the loading room: a ramp up to the corridor door, crates
    mesh(b, "Ramp", [[(31.0, YB + 0.1 + 1.6, DOOR_Z0), (33.0, YB + 0.1 + 1.6, DOOR_Z0), (33.0, YB + 0.1, PL),
                      (31.0, YB + 0.1, PL)]], m.floor)
    for y in (YB, ):
        lamp(b, m, 32.0, 95.5, 6.0, "panel")
    return props


def gallery(b, m, rng):
    """West wing, first floor: the long painting gallery (green walls, paintings on the piers and on free-standing
    walls, benches)."""
    z, x0, x1 = F1, T, WI0
    xm = (x0 + x1) / 2
    piers_out = [85.1 - 3.9 * i for i in range(20)]
    piers_court = [20.0 + 4.0 * i for i in range(17)]
    avoid = list(YS) + [YI0, YI1, 50.0]
    pier_paintings(b, m, rng, x0 + 0.02, 1, piers_out, z + 2.3, avoid)
    pier_paintings(b, m, rng, x1 - 0.02, -1, piers_court, z + 2.3, avoid)
    for a, c in rooms_y():
        panel(b, m, xm, (a + c) / 2, z, True, 6.0, rng, mat=m.green_wall)
        bench(b, m, xm - 2.2, (a + c) / 2, z, along_x=False)
        bench(b, m, xm + 2.2, (a + c) / 2, z, along_x=False)
        for y in (a, c):                                                      # paintings on the partitions
            for s in (-1, 1):
                if (y == YI0 and s < 0) or (y == YI1 and s > 0):
                    continue
                for x in (x0 + 2.2, x1 - 2.2):
                    painting(b, m, x, y + s * IW / 2, 0, s, z + 2.2, rng.uniform(1.6, 2.4), rng.uniform(1.2, 2.0), rng)
        for y in (a + (c - a) / 3, a + 2 * (c - a) / 3):
            lamp(b, m, xm, y, ZC1)
    for (a, c), txt in zip(rooms_y(), ("SCHILDERIJEN 1600", "SCHILDERIJEN 1700", "SCHILDERIJEN 1800", "MODERN")):
        sign(b, m, x1 - 0.02, a + 1.8, -1, 0, z + 3.9, txt, size=0.14)
    return [("cctv", x0 + 0.3, a + 0.3, ZC1 - 0.45, 45.0, 0.35) for a, _ in rooms_y()]


def masters(b, m, rng):
    """East wing, first floor: the masterpieces (red walls). In the second room the most expensive painting of the
    museum alone on a free-standing wall behind a rope, a camera on it."""
    z, x0, x1 = F1, XE + IW / 2, L - T
    xm = (x0 + x1) / 2
    piers_out = [14.9 + 3.9 * i for i in range(19)]
    avoid = list(YS) + [YI0, YI1]
    pier_paintings(b, m, rng, x1 - 0.02, -1, piers_out, z + 2.3, avoid, maxw=1.7)
    props = []
    for k, (a, c) in enumerate(rooms_y()):
        ym = (a + c) / 2
        for y in (a + 3.0, c - 3.0):                                         # big ones beside the corridor door
            painting(b, m, x0 + 0.02, y, 1, 0, z + 2.4, 2.4, 1.8, rng)
        if k == 1:                                                           # the top piece
            b.box("Top_wall", (xm - 0.2, ym - 2.2, z), (xm + 0.2, ym + 2.2, z + 4.0), m.velvet)
            painting(b, m, xm - 0.2, ym, -1, 0, z + 2.1, 2.2, 1.6, rng, kind="portrait")
            painting(b, m, xm + 0.2, ym, 1, 0, z + 2.1, 1.6, 1.1, rng)
            b.box("Top_light", (xm - 1.4, ym - 1.4, ZC1 - 0.1), (xm - 1.2, ym + 1.4, ZC1), m.iron)
            for y in (ym - 1.8, ym, ym + 1.8):
                props.append(("velvet_rope", xm - 1.6, y, z, 90.0, 1.0))
            props.append(("cctv", xm - 0.25, ym + 2.0, z + 3.6, 180.0, 0.35))
        else:
            bench(b, m, xm, ym, z, along_x=False, ln=2.4)
        for y in (a, c):
            for s in (-1, 1):
                if (y == YI0 and s < 0) or (y == YI1 and s > 0):
                    continue
                painting(b, m, xm + (2.8 if rng.random() < 0.5 else -2.8), y + s * IW / 2, 0, s, z + 2.2,
                         rng.uniform(1.4, 2.2), rng.uniform(1.1, 1.8), rng)
        for y in (a + (c - a) / 3, a + 2 * (c - a) / 3):
            lamp(b, m, xm, y, ZC1)
        sign(b, m, XE - IW / 2, ym + 2.2, -1, 0, z + 3.9, ("MEESTERWERKEN", "HET TOPSTUK", "PORTRETTEN",
                                                            "LANDSCHAPPEN")[k], size=0.16)
        props.append(("cctv", x1 - 0.3, a + 0.3, ZC1 - 0.45, 135.0, 0.35))
    return props


def temp_expo(b, m, rng):
    """Front wing, first floor: the temporary exhibition (white walls, free-standing walls, busts on plinths)."""
    z = F1
    props = []
    for x in (19.0, 45.0):
        panel(b, m, x, 5.5, z, False, 5.0, rng)
        props += [("buste_lady", x - 3.5, 8.5, plinth(b, m, x - 3.5, 8.5, z, 0.5, 1.2), 0.0, 0.6),
                  ("buste_cc0", x + 3.5, 8.5, plinth(b, m, x + 3.5, 8.5, z, 0.5, 1.2), 0.0, 0.55)]
        for xx in (x - 2.5, x + 2.5):
            lamp(b, m, xx, 5.5, ZC1)
    for x in (27.5, 36.5):
        painting(b, m, x, -RP + T + 0.02, 0, 1, z + 2.3, 1.8, 1.3, rng)
    panel(b, m, 32.0, 6.5, z, False, 7.0, rng)
    bench(b, m, 32.0, 3.0, z, ln=2.6)
    lamp(b, m, 32.0, 4.0, ZC1)
    sign(b, m, 32.0, YF - IW / 2, 0, -1, z + 3.9, "WISSELEXPOSITIE", size=0.22)
    return props


def offices(b, m, rng):
    """Back wing, first floor (staff): two offices, the director's room (with a safe), the restoration workshop,
    the archive in the SE corner, a meeting table at the top of the staff stair."""
    z = F1
    props = []
    for x0, x1 in ((WI0, 19.8), (19.8, 26.0)):                               # offices: desks with screens
        for k, x in enumerate(np.linspace(x0 + 1.5, x1 - 1.5, 2)):
            for y in (92.0, 96.0):
                zt = z + 0.75
                props += [("office:27", x, y, z, 90.0, 0.75), ("office:3", x + rng.uniform(-0.3, 0.3), y - 0.75, z,
                                                                  180.0 + rng.uniform(-20, 20), 0.98),
                          ("office:19", x - 0.2, y + 0.15, zt, 0.0, 0.42), ("office:16", x - 0.2, y - 0.2, zt, 0.0, 0.03),
                          ("office:11", x + 0.2, y - 0.2, zt, 0.0, 0.035),
                          (rng.choice(("office:17", "office:2", "office:12", "office:24")), x + 0.7, y + 0.1, zt,
                           rng.uniform(-30, 30), None)]
        for j, xx in enumerate((x1 - 0.5, x1 - 1.2)):
            props.append((f"filing_cabinets:{j}", xx, DP - T - 0.45, z, 0.0, 1.35))
        props += [("kantoor90:53,133", x0 + 0.5, DP - T - 0.5, z, 0.0, 1.1), ("kantoor90:134,136", x0 + 1.6, DP - T - 0.5, z,
                                                                                  0.0, None),
                  ("whiteboards:5", x0 + 0.5, 94.0, z, 90.0, 1.85), ("klok", x1 - IW / 2 - 0.03, 94.0, z + 2.5, -90.0, 0.32)]
        for x in np.linspace(x0 + 1.5, x1 - 1.5, 2):
            for y in (92.0, 96.0):
                props += [("kantoor90:139", x + 0.8, y - 0.6, z, 0.0, None),
                          (rng.choice(("kantoor90:45", "kantoor90:46", "kantoor90:48")), x + 0.45, y - 0.2, z + 0.75,
                           rng.uniform(0, 360), None),
                          (n0 := rng.choice(("kantoor90:0-2", "kantoor90:24", "kantoor90:21", "boekenstapel")), x - 0.75,
                           y + 0.1, z + 0.75, rng.uniform(-20, 20), 0.12 if n0 == "boekenstapel" else None)]
        props.append(("office:25", (x0 + x1) / 2, YB1 + IW / 2 + 0.02, z + 1.2, 90.0, 0.6))
        lamp(b, m, (x0 + x1) / 2, 94.0, ZC1, "panel")
    # director: carpet, big desk, bookcase, a painting, the safe
    b.box("Carpet", (28.0, 91.5, z), (36.0, 97.5, z + 0.01), m.velvet)
    b.box("Dir_desk", (30.0, 95.5, z), (34.0, 96.5, z + 0.78), m.wood, bevel=0.01)
    chair(b, m, 32.0, 97.1, z, (0, 1), m.leather)
    for x in (31.2, 32.8):
        chair(b, m, x, 94.6, z, (0, -1), m.leather)
    for y in (90.8, 91.8, 92.8):
        props.append(("boekenkasten:1", 26.5, y, z, 90.0, 2.0))
    props += [("office:19", 31.4, 95.9, z + 0.78, 180.0, 0.42), ("office:17", 33.4, 95.8, z + 0.78, 160.0, 0.6),
              ("office:22", 30.6, 95.8, z + 0.78, 110.0, None), ("office:2", 36.9, 92.0, z, 0.0, 0.8),
              ("monstera", 27.2, DP - T - 0.6, z, 0.0, 1.4), ("monstera", 37.2, 90.4, z, 0.0, 1.2),
              ("kantoor90:131", 33.6, 96.2, z + 0.78, 160.0, None), ("kantoor90:0-2", 30.4, 96.1, z + 0.78, 10.0, None),
              ("boekenkasten:0", 26.5, 94.2, z, 90.0, 1.2), ("klok", 32.0, DP - T - 0.03, z + 2.6, 0.0, 0.35)]
    # meeting corner and more cabinets in the big director's room
    props += [("office:27", 30.5, 91.4, z, 90.0, 0.75)] + [("office:3", 30.5 + dx, 91.4 + dy, z, yw, 0.98) for dx, dy, yw in
                                                          ((-0.5, -0.75, 180.0), (0.5, -0.75, 180.0), (-0.5, 0.75, 0.0),
                                                           (0.5, 0.75, 0.0))]
    props += [("boekenkasten:1", x, DP - T - 0.25, z, 0.0, 2.0) for x in (33.8, 34.8, 35.8)]
    props += [("filing_cabinets:0", 37.6, 96.6, z, -90.0, 1.35), ("whiteboards:7", 36.6, 89.9, z, 180.0, 2.0),
              ("kantoor90:0-2", 30.2, 91.4, z + 0.75, 30.0, None), ("mok", 30.9, 91.2, z + 0.75, 0.0, 0.1)]
    lamp(b, m, 29.0, 92.5, ZC1)
    lamp(b, m, 35.0, 92.5, ZC1)
    painting(b, m, 37.9, 94.0, -1, 0, z + 2.2, 1.6, 1.2, rng)
    painting(b, m, 33.5, YB1 + IW / 2 + 0.02, 0, 1, z + 2.2, 1.4, 1.0, rng)
    b.box("Safe", (36.8, 98.6, z), (37.8, DP - T, z + 1.3), m.steel, bevel=0.02)
    b.box("Safe_dial", (37.2, 98.56, z + 0.8), (37.4, 98.6, z + 1.0), m.gold)
    lamp(b, m, 32.0, 94.5, ZC1)
    # restoration workshop: big tables with paintings lying on them, easels, a light table
    for k, x in enumerate((41.0, 47.0)):
        table(b, m, x, 93.5, z, 3.0, 1.6, top=m.white)
        rng.choice(m.canvas)                            # (see painting())
        TABLES.append((next(o for o in schilderijen.PICKS.values() if o.get("table") == k), (x, 93.5, z + 0.752), 0.0))
    for x in (40.0, 44.0, 48.0):
        obox(b, "Easel", (x, 97.6, z), (x, 97.9, z + 2.0), 0.05, 0.05, m.wood)
        obox(b, "Easel", (x - 0.4, 97.3, z), (x, 97.9, z + 2.0), 0.04, 0.04, m.wood)
        obox(b, "Easel", (x + 0.4, 97.3, z), (x, 97.9, z + 2.0), 0.04, 0.04, m.wood)
        painting(b, m, x, 97.55, 0, -1, z + 1.5, 1.0, 0.8, rng)
    shelf(b, m, WI1 - 0.6, WI1 - 0.15, 90.0, DP - T - 0.2, z, 2.0, rng, n=5)
    for x in (41.0, 47.0):
        lamp(b, m, x, 94.5, ZC1, "panel")
    # archive in the SE corner: rows of shelves with boxes
    for x in np.arange(52.0, 62.5, 1.6):
        shelf(b, m, x, x + 0.5, 90.5, 98.5, z, 2.3, rng, n=6, frame=m.blue_steel)
    for x in (54.5, 59.5):
        lamp(b, m, x, 94.5, ZC1, "panel")
    # top of the staff stair: a meeting table
    table(b, m, 9.0, 93.0, z, 2.4, 1.1, chairs=6)
    lamp(b, m, 9.0, 93.0, ZC1, "panel")
    return props


def treasury(b, m, rng):
    """The jewels: a glass treasury in the middle of the hall (Rafi: clearly visible), on a stone dais, iron frame,
    glass roof, a locked glass door with a keypad, cases with jewels and the crown on a high pillar in the middle."""
    x0, x1, y0, y1, zd = 28.0, 36.0, 25.0, 31.0, PL + 0.3
    zt = zd + 3.4
    b.box("Dais", (x0 - 0.6, y0 - 0.6, PL), (x1 + 0.6, y1 + 0.6, zd), m.blue)
    b.box("Dais_step", (x0 - 1.0, y0 - 1.0, PL), (x1 + 1.0, y1 + 1.0, PL + 0.15), m.blue)
    b.box("Treasury_floor", (x0, y0, zd), (x1, y1, zd + 0.01), m.velvet)
    door = (31.3, 32.7)
    for (ax, ay), (cx, cy) in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x0, y1), (x1, y1)), ((x0, y0), (x0, y1))):
        n = int(round(max(cx - ax, cy - ay) / 1.0))
        for t in np.linspace(0.0, 1.0, n + 1):
            x, y = ax + (cx - ax) * t, ay + (cy - ay) * t
            b.box("Treasury_post", (x - 0.05, y - 0.05, zd), (x + 0.05, y + 0.05, zt), m.iron)
        b.box("Treasury_beam", (ax - 0.08, ay - 0.08, zt - 0.2), (cx + 0.08, cy + 0.08, zt), m.iron)
        b.box("Treasury_sill", (ax - 0.06, ay - 0.06, zd), (cx + 0.06, cy + 0.06, zd + 0.12), m.iron)
        if ay == cy == y0:                                         # the front: glass beside the door, the door
            for a, c in ((x0, door[0]), (door[1], x1)):
                b.box("Treasury_glass", (a, y0 - 0.015, zd + 0.12), (c, y0 + 0.015, zt - 0.2), m.glass)
            b.box("Treasury_door", (door[0], y0 - 0.03, zd + 0.12), (door[1], y0 + 0.03, zd + 2.4), m.glass)
            b.box("Treasury_door_frame", (door[0] - 0.05, y0 - 0.06, zd + 2.4), (door[1] + 0.05, y0 + 0.06, zd + 2.5),
                  m.iron)
            b.box("Treasury_handle", (door[1] - 0.15, y0 - 0.08, zd + 1.0), (door[1] - 0.12, y0 - 0.03, zd + 1.3), m.gold)
        else:
            b.box("Treasury_glass", (min(ax, cx) - 0.015, min(ay, cy) - 0.015, zd + 0.12),
                  (max(ax, cx) + 0.015, max(ay, cy) + 0.015, zt - 0.2), m.glass)
    b.box("Treasury_roof", (x0, y0, zt - 0.02), (x1, y1, zt), m.glass)
    for x in np.linspace(x0, x1, 5)[1:-1]:
        b.box("Treasury_rafter", (x - 0.04, y0, zt - 0.1), (x + 0.04, y1, zt), m.iron)
    f = F(x0, y0, 1, 0)
    pol.letters(b, m, f, (x1 - x0) / 2, zt + 0.05, 0.0, text="DE SCHATKAMER", size=0.3, mat=m.gold, space=1.1,
                depth=0.03)
    for x, y in ((29.6, 26.6), (34.4, 26.6), (29.6, 29.5), (34.4, 29.5)):
        case(b, m, x, y, zd, 1.6, 0.8, 9, rng)
    zc = zd + 0.97                                          # on the case cloth
    # (file, x, y, z, yaw, height m, roll deg); the sceptre (1.08 m) lies along its case (roll 90 + yaw 90)
    for it in (("buit_sieraden", 29.25, 26.6, zc, 0.0, 0.07, 0.0), ("buit_masker", 30.05, 26.6, zc, 0.0, 0.30, 0.0),
               ("buit_ring", 34.1, 26.6, zc, 0.0, 0.027, 0.0), ("buit_amulet", 34.7, 26.6, zc, 0.0, 0.17, 0.0),
               ("buit_faberge", 29.2, 29.5, zc, 0.0, 0.15, 0.0), ("buit_kelk", 30.0, 29.5, zc, 0.0, 0.22, 0.0),
               ("buit_scepter", 34.4, 29.5, zc + 0.065, 90.0, 1.08, 90.0),     # rolled: pos = its bounds centre
               ("buit_kroon", 32.0, 28.0, zd + 1.22, 0.0, 0.22, 0.0)):  # the crown on its cushion under the glass cube
        LOOT.append(it)
    # the crown in the middle: a pillar, a glass cube
    b.box("Crown_pillar", (31.6, 27.6, zd), (32.4, 28.4, zd + 1.15), m.marble, bevel=0.02)
    b.box("Crown_cushion", (31.75, 27.75, zd + 1.15), (32.25, 28.25, zd + 1.22), m.velvet, bevel=0.02)
    b.box("Crown_glass", (31.65, 27.65, zd + 1.15), (32.35, 28.35, zd + 1.75), m.glass)
    LAMPS.extend([(30.0, 28.0, zt + 1.5), (34.0, 28.0, zt + 1.5)])
    return [("keypad", door[1] + 0.25, y0 - 0.06, zd + 1.33, 180.0, 0.25), ("cctv", x0 + 0.1, y0 + 0.1, zt - 0.3, 225.0, 0.3),
            ("cctv", x1 - 0.1, y1 - 0.1, zt - 0.3, 45.0, 0.3)]


def cafe_more(b, m, rng):
    """More café: bar stools round the counter, a cake display, menu boards, globe pendants under the pyramid,
    planters round the terrace and a second ring of tables."""
    cx, cy, side, zb, h = PYR
    props = []
    for k in range(16):                                            # bar stools (not at the staff opening, south)
        a = 2 * math.pi * (k + 0.5) / 16
        if -2.4 < a - 1.5 * math.pi < 0.6:
            continue
        sx, sy = cx + 3.25 * math.cos(a), cy + 3.25 * math.sin(a)
        b.box("Stool_leg", (sx - 0.03, sy - 0.03, PL), (sx + 0.03, sy + 0.03, PL + 0.72), m.steel)
        b.box("Stool_foot", (sx - 0.2, sy - 0.2, PL), (sx + 0.2, sy + 0.2, PL + 0.02), m.steel)
        b.box("Stool_seat", (sx - 0.19, sy - 0.19, PL + 0.72), (sx + 0.19, sy + 0.19, PL + 0.78), m.leather, bevel=0.02)
    # cake display on the north-east of the counter
    a = 2 * math.pi * 1.5 / 8
    px, py = cx + 2.6 * math.cos(a), cy + 2.6 * math.sin(a)
    b.box("Cake_case", (px - 0.45, py - 0.3, PL + 1.15), (px + 0.45, py + 0.3, PL + 1.55), m.glass)
    for i, dx in enumerate((-0.28, 0.0, 0.28)):
        b.box("Cake", (px + dx - 0.11, py - 0.11, PL + 1.16), (px + dx + 0.11, py + 0.11, PL + 1.26 + 0.03 * i),
              (m.canvas[5], m.canvas[2], m.white)[i])
        b.box("Cake_top", (px + dx - 0.11, py - 0.11, PL + 1.26 + 0.03 * i), (px + dx + 0.11, py + 0.11,
              PL + 1.28 + 0.03 * i), (m.red, m.canvas[1], m.canvas[6])[i])
    # menu boards on the service block, white chalk lines
    for f in (F(cx - 0.8, cy - 0.8, 1, 0), F(cx + 0.8, cy - 0.8, 0, 1), F(cx + 0.8, cy + 0.8, -1, 0),
              F(cx - 0.8, cy + 0.8, 0, -1)):
        b.fbox("Menu", f, 0.15, 1.45, -0.03, 0.0, PL + 2.2, PL + 2.55, m.iron)
        for k in range(3):
            b.fbox("Menu_line", f, 0.25, 1.35 - 0.25 * (k % 2), -0.035, -0.03, PL + 2.28 + k * 0.09,
                   PL + 2.3 + k * 0.09, m.white)
    # globe pendants hanging in the pyramid
    for k in range(6):
        a = 2 * math.pi * k / 6
        px, py = cx + 3.8 * math.cos(a), cy + 3.8 * math.sin(a)
        b.box("Pendant_cord", (px - 0.01, py - 0.01, PL + 3.0), (px + 0.01, py + 0.01, zb + h * 0.35), m.iron)
        b.box("Pendant_globe", (px - 0.2, py - 0.2, PL + 2.6), (px + 0.2, py + 0.2, PL + 3.0), m.white, bevel=0.08)
        LAMPS.append((px, py, PL + 2.5))
    # planters round the terrace, a second ring of tables with two chairs
    for k in range(8):
        a = 2 * math.pi * (k + 0.5) / 8
        px, py = cx + 8.6 * math.cos(a), cy + 8.6 * math.sin(a)
        b.box("Planter", (px - 0.6, py - 0.6, PL), (px + 0.6, py + 0.6, PL + 0.55), m.wood)
        props.append(("monstera", px, py, PL + 0.55, rng.uniform(0, 360), 1.2))
    for k in range(8):
        a = 2 * math.pi * k / 8
        tx, ty = cx + 10.2 * math.cos(a), cy + 10.2 * math.sin(a)
        b.box("Table_leg", (tx - 0.05, ty - 0.05, PL), (tx + 0.05, ty + 0.05, PL + 0.73), m.iron)
        b.box("Table_top", (tx - 0.38, ty - 0.38, PL + 0.73), (tx + 0.38, ty + 0.38, PL + 0.76), m.marble)
        for s in (-1, 1):
            chair(b, m, tx + s * 0.65 * math.cos(a + math.pi / 2), ty + s * 0.65 * math.sin(a + math.pi / 2), PL,
                  (round(s * math.cos(a + math.pi / 2)), round(s * math.sin(a + math.pi / 2))))
    sign(b, m, cx, cy - 0.81, 0, -1, PL + 2.75, "BESTELLEN", size=0.12, mat=m.white)
    return props


def hall_more(b, m, rng):
    """The middle of the hall and the balcony: an information desk, signs over the doors, paintings and cases on
    the galleries, benches upstairs."""
    props = []
    # information desk (octagon) between the treasury and the café
    ix, iy = 32.0, 36.8
    for k in range(8):
        a0, a1 = 2 * math.pi * k / 8, 2 * math.pi * (k + 1) / 8
        if k == 2:
            continue                                              # open at the back for the staff
        q0, q1 = (ix + 1.2 * math.cos(a0), iy + 1.2 * math.sin(a0)), (ix + 1.2 * math.cos(a1), iy + 1.2 * math.sin(a1))
        obox(b, "Info_desk", (*q0, PL + 0.5), (*q1, PL + 0.5), 0.5, 1.0, m.wood)
        obox(b, "Info_top", (*q0, PL + 1.02), (*q1, PL + 1.02), 0.65, 0.05, m.marble)
    b.box("Info_pole", (ix - 0.04, iy - 0.04, PL + 1.0), (ix + 0.04, iy + 0.04, PL + 3.2), m.iron)
    for s in (-1, 1):
        sign(b, m, ix, iy + s * 0.03, 0, s, PL + 3.0, "INFORMATIE", size=0.16, mat=m.white, plate=m.blue_steel)
    chair(b, m, ix, iy + 0.4, PL, (0, 1), m.leather)
    # signs over the hall doors (both floors)
    zg = F1
    for x, y, nx, ny, t0, t1 in ((CX0, 50.0, 1, 0, "EGYPTE", "SCHILDERIJEN"),
                                 (CX1, 50.0, -1, 0, "GRIEKEN EN ROMEINEN", "MEESTERWERKEN"),
                                 (32.0, CY0, 0, 1, "UITGANG - WINKEL", "WISSELEXPOSITIE")):
        o = 0.17 if ny else 0.13
        sign(b, m, x + nx * o, y + ny * o, nx, ny, PL + (5.08 if ny else 4.2), t0, size=0.22)
        sign(b, m, x + nx * 0.13, y + ny * 0.13, nx, ny, zg + 3.75, t1, size=0.18)
    # the balcony: paintings on the court walls between the windows, cases and benches along the walls
    for y in np.arange(20.0, 84.0, 4.0):
        if abs(y - 50.0) < 2.5:
            continue
        painting(b, m, CX0, y, 1, 0, zg + 2.4, rng.uniform(1.0, 1.6), rng.uniform(0.8, 1.4), rng)
        painting(b, m, CX1, y, -1, 0, zg + 2.4, rng.uniform(1.0, 1.6), rng.uniform(0.8, 1.4), rng)
    for x in (20.0, 24.0, 28.0, 36.0, 40.0, 44.0):
        painting(b, m, x, CY0, 0, 1, zg + 2.4, rng.uniform(1.0, 1.6), rng.uniform(0.8, 1.4), rng)
    for y in np.arange(24.0, 80.0, 8.0):
        if abs(y - 50.0) < 4.0:
            continue
        props += [("vitrine", CX0 + 0.9, float(y), zg, 0.0, 1.25), ("vitrine", CX1 - 0.9, float(y), zg, 0.0, 1.25)]
        bench(b, m, CX0 + GD - 1.0, float(y) + 2.0, zg, along_x=False, ln=1.8)
        bench(b, m, CX1 - GD + 1.0, float(y) + 2.0, zg, along_x=False, ln=1.8)
    for x in (22.0, 42.0):
        props.append(("vitrine", x, CY0 + 0.9, zg, 0.0, 1.25))
        bench(b, m, x + 2.5, CY0 + 2.3, zg, ln=1.8)
    return props


def exterior(b, m):
    """More detail outside: stone quoins on the outer corners of the pavilions, red banners on the centre front,
    lamp posts on the quay. Returns props."""
    for west in (True, False):
        for front in (True, False):
            (xa, xb), (ya, yb) = pav_box(west, front)
            x, y = (xa if west else xb), (ya if front else yb)
            sx, sy = (1 if west else -1), (1 if front else -1)         # into the pavilion
            for k, z in enumerate(np.arange(PL + 0.3, EP - 0.9, 0.5)):
                ln = 0.9 if k % 2 == 0 else 0.55
                b.box("Quoin", (min(x - 0.06 * sx, x + ln * sx), min(y - 0.06 * sy, y), z),
                      (max(x - 0.06 * sx, x + ln * sx), max(y - 0.06 * sy, y), z + 0.46), m.stone)
                lo = 0.55 if k % 2 == 0 else 0.9
                b.box("Quoin", (min(x - 0.06 * sx, x), min(y - 0.06 * sy, y + lo * sy), z),
                      (max(x - 0.06 * sx, x), max(y - 0.06 * sy, y + lo * sy), z + 0.46), m.stone)
    f = F(RX0, -RP, 1, 0)
    w = RX1 - RX0
    for u in (1.5, w - 1.5):                              # banners on the outer pilasters
        b.fbox("Banner_arm", f, u - 0.03, u + 0.03, -0.9, -0.25, 13.0, 13.06, m.iron)
        b.fbox("Banner_rod", f, u - 0.75, u + 0.75, -0.93, -0.87, 12.95, 13.01, m.gold)
        b.fbox("Banner", f, u - 0.7, u + 0.7, -0.92, -0.88, 7.8, 12.95, m.red)
        b.fbox("Banner_band", f, u - 0.7, u + 0.7, -0.93, -0.92, 8.2, 8.35, m.gold)
        b.fbox("Banner_band", f, u - 0.7, u + 0.7, -0.93, -0.92, 12.4, 12.55, m.gold)
    return [("straatlantaarn", x, -4.5, 0.0, 0.0, 4.2) for x in (4.0, 18.0, 46.0, 60.0)]


def context(coll):
    """For the Blender renders only: the canal with the quay in front, grey neighbours, the paved alley round it."""
    water = bs.simple("Ctx_water", (0.015, 0.02, 0.015), 0.05)
    tiles = bs.lib("klinkers", "Ctx_klinkers", dirt=0.4, wear=0.3)
    grey = bs.simple("Ctx_grey", (0.30, 0.24, 0.20), 0.85)
    out = [bs.slab("Ctx_water", (-200, -60, -1.2), (260, -18, -1.15), water, coll=coll),
           bs.slab("Ctx_quay", (-200, -18, -0.3), (260, -0.0 - 6.0, 0.0), tiles, coll=coll),
           bs.slab("Ctx_pave", (-200, -6.0, -0.3), (260, 200, 0.0), tiles, coll=coll),
           bs.slab("Ctx_bank", (-200, -200, -0.3), (260, -60, 0.0), tiles, coll=coll)]
    for lo, hi in (((-60, 0, 0), (-8, 120, 17)), ((L + 8, 0, 0), (L + 60, 120, 16)), ((-20, DP + 14, 0), (90, 160, 18)),
                   ((-80, -110, 0), (150, -66, 16))):
        out.append(bs.slab("Ctx_block", lo, hi, grey, coll=coll))
    return out


def leaf_mesh(d):
    return d.get("mesh") or ("museum_rolluik" if d["kind"] == "roller" else "museum_deur")


def door_leaves(m, doors):
    """The moving door leaves, each in its own frame (origin = bottom of the leaf at its hinge or middle, x along
    the wall): museum_rolluik (slatted steel, 3.6 x 3.8 m, origin bottom middle) and museum_deur (steel staff door,
    origin at the hinge, the leaf along +x). Returns {stem: [objects]} in a hidden collection."""
    coll = bpy.data.collections.new("Leaves")
    b = B(coll)
    f = F(0.0, 0.0, 1.0, 0.0)                          # u = x, w = y
    r = next(d for d in doors if d["kind"] == "roller")
    w, h = r["width"], r["height"]
    b.fbox("Roll_leaf", f, -w / 2, w / 2, -0.03, 0.03, 0.0, h, m.dockdoor)
    for z in np.arange(0.12, h, 0.12):
        b.fbox("Roll_slat", f, -w / 2, w / 2, -0.045, -0.03, z - 0.012, z + 0.012, m.dockdoor)
        b.fbox("Roll_slat", f, -w / 2, w / 2, 0.03, 0.045, z - 0.012, z + 0.012, m.dockdoor)
    b.fbox("Roll_bottom", f, -w / 2, w / 2, -0.06, 0.06, 0.0, 0.08, m.rubber)
    b.fbox("Roll_handle", f, -0.2, 0.2, -0.09, -0.045, 0.9, 0.95, m.steel)
    rolluik = b.objs
    b2 = B(coll)
    k = next(d for d in doors if d["kind"] == "keypad")
    w, h = k["width"], k["height"]
    b2.fbox("Staff_leaf", f, 0.02, w - 0.02, -0.025, 0.025, 0.01, h - 0.01, m.steel)
    b2.fbox("Staff_handle", f, w - 0.2, w - 0.08, -0.08, -0.025, 1.0, 1.04, m.iron)
    b2.fbox("Staff_kick", f, 0.05, w - 0.05, -0.03, -0.025, 0.05, 0.35, m.iron)
    b2.fbox("Staff_window", f, 0.3, w - 0.3, -0.03, -0.024, 1.5, 2.0, m.glass)
    out = {"museum_rolluik": rolluik, "museum_deur": b2.objs}
    # Rafi 13-12: the visitors' doors. Main entrance: tall oak leaf, two raised panels and a brass knob on both faces
    # (the right leaf is the same mesh turned round); shop exit: a steel-framed glass leaf with a push bar
    v = next((d for d in doors if d.get("mesh") == "museum_voordeur"), None)
    if v:
        b3 = B(coll)
        w, h = v["width"], v["height"]
        b3.fbox("Front_leaf", f, 0.0, w, -0.04, 0.04, 0.0, h, m.door)
        for side in (-1, 1):
            w0, w1 = (-0.06, -0.04) if side < 0 else (0.04, 0.06)
            b3.fbox("Front_panel", f, 0.22, w - 0.22, w0, w1, 0.4, 2.0, m.door)
            b3.fbox("Front_panel", f, 0.22, w - 0.22, w0, w1, 2.4, h - 0.3, m.door)
            b3.fbox("Front_knob", f, w - 0.17, w - 0.07, w0 * 3 if side < 0 else w1, w0 if side < 0 else w1 * 3, 1.0, 1.2,
                    m.gold)
        out["museum_voordeur"] = b3.objs
    g = next((d for d in doors if d.get("mesh") == "museum_winkeldeur"), None)
    if g:
        b4 = B(coll)
        w, h = g["width"], g["height"]
        for u0, u1, z0, z1 in ((0.0, 0.08, 0.0, h), (w - 0.08, w, 0.0, h), (0.0, w, 0.0, 0.12), (0.0, w, h - 0.08, h)):
            b4.fbox("Shop_leaf_frame", f, u0, u1, -0.03, 0.03, z0, z1, m.iron)
        b4.fbox("Shop_leaf_glass", f, 0.08, w - 0.08, -0.005, 0.005, 0.12, h - 0.08, m.glass)
        b4.fbox("Shop_leaf_bar", f, 0.12, w - 0.12, -0.08, -0.05, 1.0, 1.05, m.steel)
        b4.fbox("Shop_leaf_bar", f, 0.12, w - 0.12, 0.05, 0.08, 1.0, 1.05, m.steel)
        out["museum_winkeldeur"] = b4.objs
    return out


def export(b, m, extra):
    """One Nanite mesh in the CITY frame of assets/city/stadsplan_v2.json -> unreal/export/museum/."""
    sys.path.insert(0, str(ROOT / "tools" / "street"))
    import export_ue
    plan = json.loads((ROOT / "assets" / "city" / "stadsplan_v2.json").read_text(encoding="utf-8"))
    poly = next(p["poly"] for p in plan["buildings"] if p["id"] == "museum")
    # poly: back-left, front-left (west), front-right (east), back-right
    fl, fr = Vector((*poly[1], 0.0)), Vector((*poly[2], 0.0))
    theta = math.atan2(fr.y - fl.y, fr.x - fl.x)
    to_city = Matrix.Translation(fl) @ Matrix.Rotation(theta, 4, "Z")
    assert abs((fr - fl).length - L) < 0.1, "plan front differs from the model"
    assert abs((Vector((*poly[0], 0.0)) - fl).length - DP) < 0.1, "plan depth differs from the model"
    objs = [o for o in b.objs if o.type in ("MESH", "CURVE", "FONT") and o.name in bpy.data.objects]
    out = ROOT / "unreal" / "export" / "museum"
    out.mkdir(parents=True, exist_ok=True)
    glass = [o for o in objs if o.type == "MESH" and o.data.materials and all(mt == m.glass for mt in o.data.materials)]
    objs = [o for o in objs if o not in glass]          # glass: its own see-through mesh (Nanite draws no glass)
    real = export_ue.realize_all({"museum": objs, "museum_glas": glass})
    for k in real:
        real[k] = [(me, to_city @ mw) for me, mw in real[k]]
    info = dict(yaw_deg=math.degrees(theta), lamps=[], materials={}, triangles={}, cars=[])
    px, py, ps = PYR[0], PYR[1], PYR[2] / 2 + 1.0
    for x in range(int(CX0) + 3, int(CX1) - 1, 8):      # hall lamps (Unreal point lights): ground floor, not in the pyramid
        for y in range(int(CY0) + 3, int(CY1) - 1, 8):
            if not (abs(x - px) < ps and abs(y - py) < ps):
                info["lamps"].append([round(v, 3) for v in (to_city @ Vector((x, y, F1 - 1.2)))[:3]])
    for x in range(int(CX0) + 2, int(CX1), 8):          # first-floor galleries, both long sides
        for y in (CY0 + GD / 2, CY1 - GD / 2):
            info["lamps"].append([round(v, 3) for v in (to_city @ Vector((x, y, F1 + 3.0)))[:3]])
    for y in range(int(CY0) + 6, int(CY1) - 4, 8):
        for x in (CX0 + GD / 2, CX1 - GD / 2):
            info["lamps"].append([round(v, 3) for v in (to_city @ Vector((x, y, F1 + 3.0)))[:3]])
    for p_ in LAMPS:                                    # the rooms, corridors, entrance hall, treasury, café
        info["lamps"].append([round(v, 3) for v in (to_city @ Vector(p_))[:3]])
    used = sorted({mt.name for me, _ in real["museum"] for mt in me.materials if mt})
    infos = {n: export_ue.material_info(bpy.data.materials[n]) for n in used}
    q = 0.02
    while True:     # Nanite: at most 64 material slots per mesh, merge look-alikes (as basis.py)
        canon = {}
        rename = {n: canon.setdefault(json.dumps(json.loads(json.dumps(infos[n], default=str),
                                                            parse_float=lambda v: round(float(v) / q) * q),
                                                 sort_keys=True), n) for n in used}
        if len(canon) <= 60:
            break
        q *= 1.6
    info["triangles"]["museum"] = export_ue.export_group("museum", real["museum"], out, rename)
    info["triangles"]["museum_glas"] = export_ue.export_group("museum_glas", real["museum_glas"], out, None)
    info["materials"][m.glass.name] = export_ue.material_info(m.glass)
    # the door leaves: own meshes in their own frame, placed (and moved) in Unreal by MuseumDoor actors
    leaves = door_leaves(m, extra["doors"])
    for stem, lobjs in leaves.items():
        r_ = export_ue.realize_all({stem: lobjs})[stem]
        used_l = sorted({mt.name for me, _ in r_ for mt in me.materials if mt})
        info["materials"].update({n: export_ue.material_info(bpy.data.materials[n]) for n in used_l})
        info["triangles"][stem] = export_ue.export_group(stem, r_, out, None)
    rot = Matrix.Rotation(theta, 4, "Z")

    def city(p_):
        return [round(v, 3) for v in (to_city @ Vector(p_))[:3]]
    # the paintings: own meshes (schilderijen.py), placed by tools/unreal/wereld_schilderijen.py
    info["art"] = [dict(q=o["q"], pos=city(p_), yaw=round(math.degrees(theta + yaw), 3), flat=flat)
                   for lst, flat in ((ART, False), (TABLES, True)) for o, p_, yaw in lst if o]
    # exposure per room for Unreal: the level is a manual EV100 13.3 (sunny street) and lamp-lit rooms were black in
    # -game (Rafi 01-12). The whole building like a daylit interior, the glass-roofed hall nearly like outside.
    info["exposure_rooms"] = []
    # ev100_min: at night (only the lamps) the exposure opens further (Rafi 13-12: "te donker in de avond"; 8.0 left
    # the treasury black at 22:00, a lamp-lit interior is about EV100 5)
    for name, (x0, y0, z0), (x1, y1, z1), ev, ev_min in (("binnen", (0.0, 0.0, -4.0), (L, DP, 30.0), 9.5, 5.0),
                                                          ("hal", (CX0, CY0, PL), (CX1, CY1, 30.0), 12.3, 5.0)):
        c = to_city @ Vector(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
        info["exposure_rooms"].append(dict(name=name, centre=[round(v, 3) for v in c], size=[x1 - x0, y1 - y0, z1 - z0],
                                           ev100=ev, ev100_min=ev_min))
    info["exposure_rooms"][-1]["hist_max"] = 12.0        # the sunlit hall: let the meter see it (build_grey_city.room_exposure)
    # the staff entrance at the back lies in the facade's shadow: 5/255 at the keypad with the city's daylight EV
    # (01-12), so a local zone exposes it like a shaded doorway
    for d in extra["doors"]:
        k = d.get("keypad_pos")
        if k and k[1] > DP - 0.5:
            c = to_city @ Vector((k[0], k[1] + 2.0, k[2] + 0.8))
            info["exposure_rooms"].append(dict(name="dienstingang", centre=[round(v, 3) for v in c], size=[6.0, 4.0, 4.5],
                                               ev100=9.5, ev100_min=5.0))       # at night only its lamp: black without (20-12)
    info["doors"] = []
    for d in extra["doors"]:
        yaw = math.degrees(math.atan2(d["dir"][1], d["dir"][0]) + theta)
        info["doors"].append(dict(kind=d["kind"], mesh=leaf_mesh(d),
                                  pos=city(d["pos"]), yaw=yaw, height=d["height"], use=city(d["use_pos"]),
                                  # access: the staff entrance outside a pin code, the staff doors inside a pass (Rafi 01-12)
                                  code=d.get("code", d["kind"] == "keypad"), card=d.get("card", 0),
                                  # the visitors' doors (Rafi 13-12): open by day, after closing only a lockpick
                                  public=d.get("public", False), open_angle=d.get("open_angle", -95.0)))
    # a staff pass (level 1) left on a canteen table: opens the ALLEEN PERSONEEL doors (game: tag lab_card, E to pick up)
    info["cards"] = [dict(pos=city((11.5, 92.3, PL + 0.76)), yaw=20.0 + math.degrees(theta), level=1)]
    # the note with a code on it (game: tag lab_note, E shows the code of the pin door nearest the first place; M1 01-12).
    # Four places, the game picks one (16-12): canteen table, locker room bench, security room desk, cloakroom counter
    # (not the offices upstairs: those are behind the door the code opens)
    info["notes"] = [dict(pos=city((x, y, PL + h)), yaw=a + math.degrees(theta))
                     for x, y, h, a in ((11.0, 92.1, 0.76, -12.0), (17.35, 94.5, 0.465, 15.0), (59.2, 97.35, 0.755, 8.0),
                                        (21.0, 7.5, 1.105, -20.0))]
    info["cctv"] = [dict(pos=city(c["pos"]), target=city(c["tgt"]), screen_centre=city(c["centre"]), screen_size=c["size"],
                         screen_yaw=180.0 + math.degrees(theta)) for c in CCTV]     # screens face -x (local)
    info["loot"] = [dict(file=n, pos=city((x, y, z)), yaw=yaw + math.degrees(theta), height=h, roll=roll,
                         name_en=LOOT_INFO[n][0], name_nl=LOOT_INFO[n][1], value=LOOT_INFO[n][2], take=LOOT_INFO[n][3])
                    for n, x, y, z, yaw, h, roll in LOOT if have(n)]
    import museum_props                                    # natural height of props placed at their own size
    nat = {n: museum_props.load(n)[2].z - museum_props.load(n)[1].z for n, *_, h in extra["props"] if not h}
    info["props"] = [dict(name=n.replace(":", "_").replace(",", "_"), file=n, pos=city((x, y, z)), yaw=yaw + math.degrees(theta),
                          height=h or nat[n])
                     for n, x, y, z, yaw, h in extra["props"]]
    del rot
    info["materials"].update({n: infos[n] for n in set(rename.values())})
    assert all(info["materials"].values()), "empty material info"
    (out / "museum.json").write_text(json.dumps(info, indent=1, default=str), encoding="utf-8")
    print(f"[museum] export: {info['triangles']} triangles, {len(info['materials'])} materials", flush=True)


def cctv_pictures(sc, out, rng, look, meta):
    """Render what every security camera sees (small, few samples) and show it on its monitor (emission)."""
    d = out / "cctv"
    d.mkdir(parents=True, exist_ok=True)
    keep = sc.render.resolution_x, sc.render.resolution_y, sc.cycles.samples
    sc.render.resolution_x, sc.render.resolution_y, sc.cycles.samples = 480, 270, 16
    for k, c in enumerate(CCTV):
        p, t = Vector(c["pos"]), Vector(c["tgt"])
        st.camera(sc, f"cctv_{k}", p + (t - p).normalized() * 0.35, t, 14)     # in front of the housing
        st.render(sc, f"cctv_{k}", d, rng, look, meta)
        mat = bpy.data.materials.new(f"Mus_cctv_{k}")
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(str(d / f"cctv_{k}.png"))
        tc = nt.nodes.new("ShaderNodeTexCoord")
        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs["Strength"].default_value = 1.5
        outn = nt.nodes.new("ShaderNodeOutputMaterial")
        nt.links.new(tc.outputs["Generated"], tex.inputs["Vector"])
        nt.links.new(tex.outputs["Color"], em.inputs["Color"])
        nt.links.new(em.outputs["Emission"], outn.inputs["Surface"])
        o = bpy.data.objects.get(c["screen"])
        if o is not None:
            # the screen box is thin in x: Generated coords run 0..1 over y (u) and z (v); flip u to read from -x
            mp = nt.nodes.new("ShaderNodeMapping")
            mp.inputs["Scale"].default_value = (1.0, -1.0, 1.0)
            mp.inputs["Location"].default_value = (0.0, 1.0, 0.0)
            sep = nt.nodes.new("ShaderNodeSeparateXYZ")
            comb = nt.nodes.new("ShaderNodeCombineXYZ")
            nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"])
            nt.links.new(mp.outputs["Vector"], sep.inputs["Vector"])
            nt.links.new(sep.outputs["Y"], comb.inputs["X"])
            nt.links.new(sep.outputs["Z"], comb.inputs["Y"])
            nt.links.new(comb.outputs["Vector"], tex.inputs["Vector"])
            o.data.materials.clear()
            o.data.materials.append(mat)
    sc.render.resolution_x, sc.render.resolution_y, sc.cycles.samples = keep


def main():
    a = parse()
    sc = st.setup(argparse.Namespace(samples=a.samples))
    out = pathlib.Path(a.out).resolve()           # Blender resolves relative paths elsewhere than Python
    out.mkdir(parents=True, exist_ok=True)
    mats = gevel.materials()
    b, m, extra = build(sc.collection, mats, random.Random(1890))
    print(f"[museum] {len(b.objs)} parts, {len(extra['props'])} props, {len(extra['doors'])} doors", flush=True)
    if a.export:
        export(b, m, extra)
    context(sc.collection)
    # for the renders: the free props (when downloaded) and the door leaves, closed
    try:
        import museum_props
        for n, x, y, z, yaw, h in extra["props"]:
            if (museum_props.DIR / f"{n.partition(':')[0]}.glb").exists():
                museum_props.place(sc.collection, n, x, y, z, yaw, height=h)
    except Exception as e:                       # the building renders without them
        print(f"[museum] props skipped: {e}", flush=True)
    for o, p_, yaw in ART + TABLES:
        if o:
            ob = schilderijen.hang(o)
            ob.matrix_world = Matrix.Translation(p_) @ Matrix.Rotation(yaw, 4, "Z") @ Matrix.Rotation(-math.pi / 2 if "table" in o else 0.0, 4, "X")
            sc.collection.objects.link(ob)
    leaves = door_leaves(m, extra["doors"])
    for d in extra["doors"]:
        mw = Matrix.Translation(d["pos"]) @ Matrix.Rotation(math.atan2(d["dir"][1], d["dir"][0]), 4, "Z")
        for o in leaves[leaf_mesh(d)]:
            c = o.copy()
            c.matrix_world = mw @ o.matrix_world
            sc.collection.objects.link(c)
    for k, p_ in enumerate(LAMPS):                  # the room lamps light the renders too
        ld = bpy.data.lights.new(f"Room_lamp_{k}", "POINT")
        ld.energy, ld.color, ld.shadow_soft_size = 120.0, (1.0, 0.85, 0.68), 0.3
        lo = bpy.data.objects.new(f"Room_lamp_{k}", ld)
        lo.location = p_
        sc.collection.objects.link(lo)
    nrng = np.random.default_rng(7)
    resx, resy = (int(v) for v in a.res.split("x"))
    sc.render.resolution_x, sc.render.resolution_y = resx, resy
    meta = dict(building="museum", size=[L, DP], eaves=E)
    cams = {   # name: (location, target, focal), local m; the canal is in front (y < -18)
        "gracht": ((20.0, -62.0, 1.7), (32.0, 0.0, 10.0), 24),      # from the far quay, where the crew base is
        "ingang": ((32.0, -14.0, 1.7), (32.0, 0.0, 9.0), 20),
        "hoek": ((-20.0, -12.0, 1.7), (14.0, 20.0, 9.0), 24),
        "laadperron": ((42.0, DP + 12.0, 1.7), (32.0, DP, 3.5), 24),
        "hal": ((32.0, CY0 + 2.0, PL + 1.7), (32.0, CY1, PL + 6.0), 18),
        "galerij": ((CX0 + 1.5, CY0 + 1.5, F1 + 1.7), (36.0, 55.0, PL + 2.0), 18),
        "cafe": ((40.0, 40.0, PL + 1.7), (32.0, 50.0, PL + 2.5), 20),
        "dienstdeur": ((34.0, DP + 7.0, 1.7), (22.6, DP, 1.6), 24),
        "lucht": ((-60.0, -70.0, 85.0), (32.0, 45.0, 6.0), 35),
        # the rooms (redesign)
        "entreehal": ((32.0, 0.3, PL + 1.7), (32.0, 13.0, PL + 1.6), 16),
        "schatkamer": ((24.5, 21.5, PL + 1.7), (32.0, 28.0, PL + 1.4), 20),
        "cafe2": ((32.0, 37.5, PL + 1.7), (32.0, 50.0, PL + 1.8), 16),
        "gang": ((12.25, 14.5, PL + 1.7), (12.25, 70.0, PL + 1.5), 18),
        "trap": ((12.8, 9.5, PL + 1.7), (6.0, 2.5, PL + 3.0), 16),
        "egypte": ((5.6, 31.5, PL + 1.7), (5.6, 49.0, PL + 1.6), 16),
        "grieken": ((58.3, 14.5, PL + 1.7), (58.3, 30.0, PL + 1.4), 16),
        "winkel": ((41.0, 10.0, PL + 1.7), (56.0, 4.0, PL + 1.0), 16),
        "schilderijen": ((6.9, 14.5, F1 + 1.7), (6.9, 60.0, F1 + 2.0), 18),
        "meesterwerken": ((55.5, 31.5, F1 + 1.7), (58.3, 40.0, F1 + 2.0), 16),
        "wisselexpo": ((14.5, 9.5, F1 + 1.7), (40.0, 4.0, F1 + 1.5), 16),
        "depot": ((49.8, 91.9, PL + 1.7), (39.0, 98.0, PL + 1.2), 16),
        "beveiliging": ((56.8, 92.3, PL + 1.7), (63.5, 96.0, PL + 1.6), 16),
        "kantoor": ((26.8, 90.0, F1 + 1.7), (35.0, 97.0, F1 + 0.9), 16),
        "winkel2": ((62.5, 10.3, PL + 1.7), (45.0, 4.0, PL + 0.9), 16),
        "winkel3": ((40.6, 1.2, PL + 1.7), (58.0, 8.5, PL + 0.9), 16),
        "beveiliging2": ((62.0, 92.2, PL + 1.7), (57.0, 99.0, PL + 1.2), 16),
        "kantoor2": ((14.2, 89.8, F1 + 1.7), (19.0, 97.5, F1 + 0.9), 16),
        "kantine": ((13.0, 87.2, PL + 1.7), (6.5, 97.0, PL + 0.9), 16),
        "kantinedeur": ((7.0, 92.0, PL + 1.7), (12.25, 86.45, PL + 1.0), 16),     # staff door + lockers door (13-12)
        "wc_heren": ((14.8, 10.4, PL + 1.7), (14.6, 0.5, PL + 0.9), 16),             # toilets redone (13-12)
        "wc_dames": ((17.2, 10.4, PL + 1.7), (17.4, 0.5, PL + 0.9), 16),
        "wc_hokje": ((15.2, 3.95, PL + 2.7), (13.8, 3.95, PL + 0.3), 16),           # over the door into a gents cubicle
        "wc_urinoirs": ((14.2, 6.2, PL + 1.6), (15.85, 6.2, PL + 0.8), 16),
    }
    (_, sx), (sy0, sy1) = pav_box(False, True)       # the shop exit in the east side of the front-east pavilion
    cams["winkeldeur"] = ((sx + 5.0, (sy0 + sy1) / 2 - 2.0, 1.7), (sx, (sy0 + sy1) / 2, PL + 1.6), 24)
    want = list(cams) if a.cams == "all" else [c for c in a.cams.split(",") if c != "none"]
    if want:
        cctv_pictures(sc, out, nrng, a.look, meta)
    for name in want:
        loc, tgt, f = cams[name]
        st.camera(sc, name, loc, tgt, f)
        st.render(sc, name, out, nrng, a.look, meta)
    if a.save:
        p = ROOT / "assets" / "buildings" / "museum.blend"
        p.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(p))


if __name__ == "__main__":
    main()
