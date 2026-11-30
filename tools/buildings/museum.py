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
import politie as pol  # noqa: E402  (also puts tools/facade, room, ... on the path)
from politie import B, F, T, window  # noqa: E402

bs, st, gevel = pol.bs, pol.st, pol.gevel

L, DP, WING = 64.0, 100.0, 14.0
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
    b.wall("Room", f, u0, u1, 0.0, top, list(open_), m.room, w0=T + 0.7, w1=T + 0.75)
    for z in (PL, F1, 12.6) + ((top - 0.7,) if attic else ()):
        b.wall("Room_floor", f, u0, u1, z - 0.3, z, list(open_), m.room, w0=T, w1=T + 0.75)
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
    for s in (0, 1):
        a = door[0] + s * 1.8
        b.fbox("Door_leaf", f, a + 0.03, a + 1.77, 0.32, 0.4, PL, dz, m.door)
        b.fbox("Door_panel", f, a + 0.25, a + 1.55, 0.3, 0.32, PL + 0.4, PL + 2.0, m.door)
        b.fbox("Door_panel", f, a + 0.25, a + 1.55, 0.3, 0.32, PL + 2.4, dz - 0.3, m.door)
        b.fbox("Door_knob", f, a + (1.6 if s == 0 else 0.1), a + (1.7 if s == 0 else 0.2), 0.22, 0.3, PL + 1.0,
               PL + 1.2, m.gold)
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
    b.wall("Room", f, 0.0, w, 0.0, ER, [], m.room, w0=T + 0.7, w1=T + 0.75)
    for z in (PL, F1, 12.6):
        b.wall("Room_floor", f, 0.0, w, z - 0.3, z, [(door[0], door[1], 0, 99)] if z < 8 else [], m.room, w0=T,
               w1=T + 0.75)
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
            facade(b, m, f, u0, u1, rng, top=EP, attic=True, ext=(True, True) if k % 2 == 0 else (False, False))
            continue
        # which part of this inner side is inside the main block [0, L] x [0, DP] (there the wing roof hides it)
        inside = [u for u in np.linspace(0.0, n, 241) if -1e-6 <= ax + d[0] * u <= L + 1e-6
                  and -1e-6 <= ay + d[1] * u <= DP + 1e-6]
        i0, i1 = max(u0, min(inside)), min(u1, max(inside))
        for a, c in ((u0, i0), (i1, u1)):
            if c - a > 1e-3:
                facade(b, m, f, a, c, rng, top=EP, ext=(False, False), bays=False)
        plain(b, m, f, i0, i1, E - 0.7, EP)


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
    for u in (u0 - 0.1, u1):
        b.fbox("Load_side", f, u, u + 0.1, r0, r1, DOOR_Z0, 6.0, m.wall)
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
    # the hall behind: 3 m deep, stairs up to the bel-etage come later
    b.fbox("Staff_floor", f, a - 0.6, d + 0.6, T, T + 3.0, -0.1, 0.02, m.floor)
    b.fbox("Staff_ceiling", f, a - 0.7, d + 0.7, T, T + 3.1, 2.9, 3.0, m.wall)
    b.fbox("Staff_back", f, a - 0.7, d + 0.7, T + 3.0, T + 3.1, 0.0, 2.9, m.wall)
    for u in (a - 0.7, d + 0.6):
        b.fbox("Staff_side", f, u, u + 0.1, T, T + 3.0, 0.0, 2.9, m.wall)
    door = dict(kind="keypad", u=a, w=0.2, z=0.0, width=d - a, height=zt, use=(d + 0.35, -0.6, 0.0),
                keypad=(d + 0.35, 0.0, 1.45))
    return (a - 0.08, d + 0.08, 0.0, zt + 0.08), [(a - 0.7, d + 0.7, 0.0, 3.0)], door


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
    # the hall (courtyard) walls and floor
    inner = dict(court=True, ext=(False, False))
    facade(b, m, F(CX1, CY0, -1, 0), 0.0, CX1 - CX0, rng, **inner)
    facade(b, m, F(CX0, CY1, 1, 0), 0.0, CX1 - CX0, rng, **inner)
    facade(b, m, F(CX0, CY0, 0, 1), 0.0, CY1 - CY0, rng, **inner)
    facade(b, m, F(CX1, CY1, 0, -1), 0.0, CY1 - CY0, rng, **inner)
    b.box("Hall_floor", (CX0, CY0, PL - 0.3), (CX1, CY1, PL), m.floor)
    roofs(b, m)
    props = interior(b, m, rng) + exterior(b, m)
    kp = doors[-1]["keypad_pos"]
    props.append(("keypad", kp[0], kp[1] + 0.05, kp[2] - 0.12, math.degrees(math.atan2(fb.d.y, fb.d.x)) + 180.0, 0.25))
    props.append(("pallets", 32.0, DP + 1.6, DOOR_Z0, 0.0, 0.6))      # on the platform between the doors
    return b, m, dict(doors=doors, props=props)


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
    props += [("apollo", 32.0, 27.0, plinth(32.0, 27.0, 1.4, 1.0), 0.0, 2.3)]
    for x, y in ((29.6, 24.6), (34.4, 24.6), (34.4, 29.4), (29.6, 29.4)):
        props.append(("velvet_rope", x, y, PL, 0.0, 1.0))
    props += [("buste_cc0", 22.5, 22.0, plinth(22.5, 22.0, 0.6, 1.15), 0.0, 0.55),
              ("buste_lady", 41.5, 22.0, plinth(41.5, 22.0, 0.6, 1.15), 0.0, 0.6),
              ("torso", 41.5, 33.0, plinth(41.5, 33.0, 0.9, 0.9), 0.0, 1.3),
              ("sarcofaag", 22.5, 33.0, plinth(22.5, 33.0, 1.2, 0.25), 0.0, 2.0),
              ("vitrine_glas", 27.0, 38.0, PL, 0.0, 1.6), ("vitrine_glas", 37.0, 38.0, PL, 0.0, 1.6),
              ("amforen", 27.0, 38.0, PL + 0.9, 0.0, 0.45),
              ("leren_bank", 32.0, 33.5, PL, 0.0, 0.5), ("leren_bank", 32.0, 20.5, PL, 180.0, 0.5),
              ("monstera", x0 + 1.0, y0 + 1.0, PL, 0.0, 1.4), ("monstera", x1 - 1.0, y0 + 1.0, PL, 0.0, 1.4)]
    for y in np.arange(22.0, 66.0, 8.0):                 # cabinets under the side galleries
        props += [("showcases_pack", CX0 + 1.6, float(y), PL, 90.0, 2.0),
                  ("showcases_pack", CX1 - 1.6, float(y), PL, -90.0, 2.0)]
    # banners hanging from the side galleries
    for x, d in ((x0, 1), (x1, -1)):
        for y in (y0 + (y1 - y0) * (2 * k + 1) / 32 for k in (3, 7, 11)):     # between two columns
            b.box("Banner", (x + d * 0.35 - 0.02, y - 0.7, zg - 5.0), (x + d * 0.35 + 0.02, y + 0.7, zg - 0.8), m.red)
            b.box("Banner_rod", (x + d * 0.35 - 0.03, y - 0.8, zg - 0.85), (x + d * 0.35 + 0.03, y + 0.8, zg - 0.79),
                  m.gold)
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
    return {"museum_rolluik": rolluik, "museum_deur": b2.objs}


def export(b, m, extra):
    """One Nanite mesh in the CITY frame of assets/city/stadsplan.json -> unreal/export/museum/."""
    sys.path.insert(0, str(ROOT / "tools" / "street"))
    import export_ue
    plan = json.loads((ROOT / "assets" / "city" / "stadsplan.json").read_text(encoding="utf-8"))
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
    real = export_ue.realize_all({"museum": objs})
    real["museum"] = [(me, to_city @ mw) for me, mw in real["museum"]]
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
    info["doors"] = []
    for d in extra["doors"]:
        yaw = math.degrees(math.atan2(d["dir"][1], d["dir"][0]) + theta)
        info["doors"].append(dict(kind=d["kind"], mesh="museum_rolluik" if d["kind"] == "roller" else "museum_deur",
                                  pos=city(d["pos"]), yaw=yaw, height=d["height"], use=city(d["use_pos"])))
    info["props"] = [dict(name=n, pos=city((x, y, z)), yaw=yaw + math.degrees(theta), height=h)
                     for n, x, y, z, yaw, h in extra["props"]]
    del rot
    info["materials"].update({n: infos[n] for n in set(rename.values())})
    assert all(info["materials"].values()), "empty material info"
    (out / "museum.json").write_text(json.dumps(info, indent=1, default=str), encoding="utf-8")
    print(f"[museum] export: {info['triangles']} triangles, {len(info['materials'])} materials", flush=True)


def main():
    a = parse()
    sc = st.setup(argparse.Namespace(samples=a.samples))
    out = pathlib.Path(a.out)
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
            if (museum_props.DIR / f"{n}.glb").exists():
                museum_props.place(sc.collection, n, x, y, z, yaw, height=h)
    except Exception as e:                       # the building renders without them
        print(f"[museum] props skipped: {e}", flush=True)
    leaves = door_leaves(m, extra["doors"])
    for d in extra["doors"]:
        mw = Matrix.Translation(d["pos"]) @ Matrix.Rotation(math.atan2(d["dir"][1], d["dir"][0]), 4, "Z")
        for o in leaves["museum_rolluik" if d["kind"] == "roller" else "museum_deur"]:
            c = o.copy()
            c.matrix_world = mw @ o.matrix_world
            sc.collection.objects.link(c)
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
    }
    want = list(cams) if a.cams == "all" else [c for c in a.cams.split(",") if c != "none"]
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
