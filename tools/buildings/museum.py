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


def facade(b, m, f, u0, u1, rng, top=E, ext=(True, True), court=False, bays=True, attic=False, skip=(), extra=()):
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
    b.wall("Room", f, u0, u1, 0.0, top, [], m.room, w0=T + 0.7, w1=T + 0.75)
    for z in (PL, F1, 12.6) + ((top - 0.7,) if attic else ()):
        b.wall("Room_floor", f, u0, u1, z - 0.3, z, [], m.room, w0=T, w1=T + 0.75)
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


def dock(b, m, f, u0, u1):
    """Loading dock at the back: a raised concrete platform, two roller doors, a canopy, steps and bumpers.
    Returns the door holes (with their lintels) for the back wall."""
    holes = []
    for c in (u0 + 3.0, u1 - 3.0):
        b.fbox("Dock_door", f, c - 1.8, c + 1.8, 0.3, 0.36, 1.2, 5.0, m.dockdoor)
        for z in np.arange(1.4, 5.0, 0.12):
            b.fbox("Dock_slat", f, c - 1.8, c + 1.8, 0.28, 0.3, z - 0.01, z + 0.01, m.dockdoor)
        holes.append((c - 1.8, c + 1.8, 1.2, 5.4))
        b.fbox("Dock_lintel", f, c - 2.0, c + 2.0, -0.08, T, 5.0, 5.4, m.stone)
    b.fbox("Dock_floor", f, u0, u1, -3.0, 0.0, 0.0, 1.2, m.floor)
    b.fbox("Dock_edge", f, u0, u1, -3.05, -2.95, 0.0, 1.25, m.iron)
    for c in (u0 + 1.5, u0 + 4.5, u1 - 4.5, u1 - 1.5):
        b.fbox("Dock_bumper", f, c - 0.15, c + 0.15, -3.2, -3.05, 0.6, 1.1, m.iron)
    for k in range(5):                                    # steps down beside the platform
        b.fbox("Dock_step", f, u1 + k * 0.3, u1 + (k + 1) * 0.3, -3.0, -1.6, 0.0, 1.0 - 0.2 * k, m.floor)
    b.fbox("Dock_canopy", f, u0 - 0.5, u1 + 0.5, -4.0, 0.0, 6.0, 6.25, m.zinc)
    for c in (u0, u1):
        b.fbox("Dock_post", f, c - 0.1, c + 0.1, -3.9, -3.7, 1.2, 6.0, m.iron)
    return holes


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
    facade(b, m, fb, 0.0, L - 2 * PAV, rng, ext=(False, False), skip=[(u0, u1)], extra=dock(b, m, fb, u0, u1))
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
    return b, m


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


def export(b):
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
    b, m = build(sc.collection, mats, random.Random(1890))
    print(f"[museum] {len(b.objs)} parts", flush=True)
    if a.export:
        export(b)
    context(sc.collection)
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
