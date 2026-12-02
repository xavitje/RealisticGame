"""Stad stap 4b: de kerk in de Gordel (herkenningspunt), een neogotische bakstenen basiliek uit 1885.

Run: blender -b --factory-startup -P tools/buildings/kerk.py -- [--samples 128] [--res 1920x1080] [--cams all]
         [--out renders/stad/kerk] [--save] [--export]
Writes OUT/<cam>.png; --export writes unreal/export/kerk/ (kerk.fbx + kerk.json, city frame), like politie.py.

Layout (local m, plot 25 x 55): x runs along the front (0..25), y from the front (y = 0, facing -y) to the back.
- West tower in the middle of the front (8 x 8 m, 1 m proud): pointed portal with steps, rose window, clock on four
  sides, louvred belfry openings, stone parapet with four pinnacles, octagonal slate spire to 62 m.
- Nave 13 m wide, walls to 15 m, steep slate saddle roof; clerestory lancets above the aisle roofs.
- Two aisles (5.5 m) with lean-to roofs, tall lancets between stepped buttresses.
- Choir with a five-sided (5/8) apse at the back, lancets in every side, a half-hipped roof.
Dark red brick, light stone dressings (window surrounds, bands, buttress caps, copings), dark slate, leaded glass.
Hollow inside (dark behind the glass); the interior is not playable.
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
for sub in ("facade", "room", "lookdev", "materials", "aging", "buildings"):
    sys.path.insert(0, str(ROOT / "tools" / sub))
import build_shed as bs  # noqa: E402
import build_street as st  # noqa: E402
import gevel  # noqa: E402
from politie import B, F  # noqa: E402   (wall-face frame and the object collector)

L, DP = 25.0, 55.0
T = 0.7                                  # wall thickness
NX0, NX1, NY0, NY1 = 6.0, 19.0, 5.0, 45.0     # nave
AX = (0.5, 24.5)                         # outer faces of the aisles
AY0 = NY0                                # the aisles start flush with the nave front
EN, EA, ZLEAN = 15.0, 7.5, 11.0          # nave eaves, aisle eaves, top of the lean-to at the nave wall
RN = 8.0                                 # nave roof rise
TW = (8.5, 16.5, -1.0, 7.0)              # tower x0, x1, y0, y1
TT, SP = 30.0, 62.0                      # top of the tower brick, top of the spire
CH = (7.0, 18.0, 49.0)                   # choir x0, x1, y of the apse centre
R = (CH[1] - CH[0]) / 2                  # apse radius
BAYS = [9.5 + 5.0 * i for i in range(7)]  # window axes along the aisles (y)


def parse():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--samples", type=int, default=128)
    ap.add_argument("--res", default="1920x1080")
    ap.add_argument("--cams", default="all")
    ap.add_argument("--out", default=str(ROOT / "renders" / "stad" / "kerk"))
    ap.add_argument("--look", default="AgX - Medium High Contrast")
    ap.add_argument("--save", action="store_true")
    ap.add_argument("--export", action="store_true")
    return ap.parse_args(argv)


class M:
    def __init__(self, mats):
        self.brick = bs.lib("baksteen_donker", "Kerk_brick", color=(0.50, 0.24, 0.17), dirt=0.5, wear=0.25)
        self.stone = bs.lib("beton", "Kerk_stone", color=(0.78, 0.74, 0.64), dirt=0.55, wear=0.35)
        self.slate = bs.lib("dakpannen", "Kerk_slate", color=(0.08, 0.09, 0.11), dirt=0.35, wear=0.15)
        self.door = bs.lib("hout_geverfd", "Kerk_door", color=(0.07, 0.03, 0.02), wear=0.45, dirt=0.4, paint=1.0)
        self.copper = bs.simple("Kerk_copper", (0.28, 0.50, 0.42), 0.55, metallic=0.2, noise=0.25, scale=6.0)
        self.zinc = bs.simple("Kerk_zinc", (0.42, 0.43, 0.44), 0.45, metallic=0.8, noise=0.1)
        self.gold = bs.simple("Kerk_gold", (0.80, 0.60, 0.20), 0.3, metallic=1.0)
        self.face = bs.simple("Kerk_clockface", (0.08, 0.10, 0.16), 0.5)
        self.lead = bs.simple("Kerk_lead", (0.10, 0.10, 0.11), 0.5, metallic=0.5)
        self.louvre = bs.lib("hout_geverfd", "Kerk_louvre", color=(0.25, 0.27, 0.25), wear=0.5, dirt=0.5, paint=1.0)
        self.stained = bs.simple("Kerk_stained", (0.10, 0.14, 0.22), 0.15, noise=0.6, scale=3.0)   # leaded glass
        self.glass = mats["glass"]
        self.room = mats["room"]


def rect(b, n, f, u0, u1, w0, w1, z0, z1, mat):
    """A box in facade coordinates that is right for any wall direction (prism of the u-z rectangle)."""
    if u1 - u0 < 1e-4 or z1 - z0 < 1e-4:
        return None
    return b.prism(n, f, [(u0, z0), (u1, z0), (u1, z1), (u0, z1)], w0, w1, mat)


def arc(u0, u1, zs, k=8):
    """Equilateral pointed arch over u0..u1 springing at zs: the points from (u0, zs) over the apex to (u1, zs)."""
    W = u1 - u0
    left = [(u1 + W * math.cos(a), zs + W * math.sin(a)) for a in np.linspace(math.pi, 2 * math.pi / 3, k)]
    right = [(u0 + W * math.cos(a), zs + W * math.sin(a)) for a in np.linspace(math.pi / 3, 0, k)]
    return left + right[1:]


def apex(u0, u1, zs):
    return zs + (u1 - u0) * math.sin(math.pi / 3)


def lancet(b, m, f, u0, u1, z0, zs, w0, w1, mullion=True, mat=None):
    """Pointed window u0..u1 from sill z0, springing at zs, in a wall w0..w1: the brick spandrels round the arch head,
    a stone surround, a stone sill, leaded glass with a mullion, dark behind it. Returns the hole (u0, u1, z0, top)."""
    za = apex(u0, u1, zs)
    pts = arc(u0, u1, zs)
    half = len(pts) // 2
    b.prism("Spandrel", f, pts[:half + 1] + [(u0, za)], w0, w1, m.brick)                  # left of the arch head
    b.prism("Spandrel", f, [(u1, za)] + pts[half:], w0, w1, m.brick)                      # right
    s = 0.18                                                                              # stone surround (chamfered ring)
    outer = arc(u0 - s, u1 + s, zs)
    ring = [(u0 - s, z0), (u0, z0)] + [(u0, zs)] + pts[1:-1] + [(u1, zs), (u1, z0), (u1 + s, z0)] + outer[::-1]
    b.prism("Surround", f, ring, w0 - 0.06, w0 + 0.12, m.stone)
    rect(b, "Sill", f, u0 - 0.25, u1 + 0.25, w0 - 0.15, w0 + 0.3, z0 - 0.22, z0, m.stone)
    g = w0 + 0.32                                                                         # glass plane, deep reveal
    b.prism("Glass", f, [(u0, z0), (u1, z0), (u1, zs)] + pts[1:-1] + [(u0, zs)], g, g + 0.02, mat or m.stained)
    b.prism("Dark", f, [(u0, z0), (u1, z0), (u1, zs)] + pts[1:-1] + [(u0, zs)], w1 - 0.02, w1, m.room)
    for zb in np.arange(z0 + 0.6, zs, 0.6):                                                # lead cames
        rect(b, "Came", f, u0, u1, g - 0.01, g, zb - 0.01, zb + 0.01, m.lead)
    if mullion and u1 - u0 > 1.0:
        uc = (u0 + u1) / 2
        rect(b, "Mullion", f, uc - 0.07, uc + 0.07, g - 0.12, g + 0.04, z0, za - 0.05, m.stone)
    return (u0, u1, z0, za)


def wall(b, m, f, u0, u1, z0, z1, holes, w0=0.0, w1=T, mat=None):
    """Solid wall u0..u1, z0..z1 around openings holes = [(ua, ub, za, zb)] (the arch heads fill themselves)."""
    cuts = sorted({u0, u1} | {min(max(h[i], u0), u1) for h in holes for i in (0, 1)})
    for a, c in zip(cuts, cuts[1:]):
        if c - a < 1e-4:
            continue
        mid = (a + c) / 2
        z = z0
        for za, zb in sorted((h[2], h[3]) for h in holes if h[0] < mid < h[1]):
            if za > z:
                rect(b, "Wall", f, a, c, w0, w1, z, min(za, z1), mat or m.brick)
            z = max(z, zb)
        if z < z1:
            rect(b, "Wall", f, a, c, w0, w1, z, z1, mat or m.brick)


def band(b, m, f, u0, u1, z, h=0.25, out=0.12):
    rect(b, "Band", f, u0, u1, -out, 0.05, z, z + h, m.stone)


def profile(b, n, f, u0, u1, pts, mat):
    """Polygon (w, z) in the plane across the wall, extruded along the wall from u0 to u1 (sloping caps)."""
    bm = bmesh.new()
    a = [bm.verts.new(f.p(u0, w, z)) for w, z in pts]
    c = [bm.verts.new(f.p(u1, w, z)) for w, z in pts]
    bm.faces.new(a)
    bm.faces.new(c[::-1])
    for i in range(len(pts)):
        j = (i + 1) % len(pts)
        bm.faces.new((a[i], a[j], c[j], c[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bs.uv_world(bm)
    o = bs.mesh_obj(b.name(n), bm, mat, b.coll)
    b.objs.append(o)
    return o


def buttress(b, m, f, u, z1, depth=0.9, width=0.8):
    """Stepped buttress against the wall at u: three stages, each with a sloping stone cap."""
    h = [0.0, z1 * 0.45, z1 * 0.8, z1]
    for i in range(3):
        d = depth * (1 - 0.3 * i)
        top = h[i + 1] - 0.45
        rect(b, "Buttress", f, u - width / 2, u + width / 2, -d, 0.0, h[i], top, m.brick)
        profile(b, "Buttress_cap", f, u - width / 2 - 0.04, u + width / 2 + 0.04,
                [(-d - 0.08, top), (0.0, top), (0.0, top + 0.45 + 0.05), (-d * 0.7 + 0.0, top + 0.12 + 0.05 * 0)], m.stone)


def gable_roof(b, m, x0, x1, y0, y1, ze, rise, over=0.5, front_gable=True, back_gable=True):
    """Slate saddle roof with its ridge along y over x0..x1, eaves at ze; brick gables with stone copings."""
    xc = (x0 + x1) / 2
    zr = ze + rise
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    for xa, sgn in ((x0 - over, 1), (x1 + over, -1)):
        za = ze - over * rise / (xc - x0)
        q = [Vector((xa, y0 - (over if front_gable else 0), za)), Vector((xa, y1 + (over if back_gable else 0), za)),
             Vector((xc, y1 + (over if back_gable else 0), zr)), Vector((xc, y0 - (over if front_gable else 0), zr))]
        fc = bm.faces.new([bm.verts.new(v) for v in (q if sgn > 0 else q[::-1])])
        slope = (q[3] - q[0]).length
        for lp in fc.loops:
            c = lp.vert.co
            lp[uvl].uv = (c.y, (c - q[0]).project(q[3] - q[0]).length if slope else 0.0)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for fc in bm.faces:
        if fc.normal.z < 0:
            fc.normal_flip()
    o = bs.mesh_obj(b.name("Roof"), bm, m.slate, b.coll)
    o.data.shade_flat()
    b.objs.append(o)
    b.box("Ridge", (xc - 0.12, y0, zr - 0.05), (xc + 0.12, y1, zr + 0.18), m.lead)
    for y, gable, s in ((y0, front_gable, 1), (y1, back_gable, -1)):
        if not gable:
            continue
        f = F(x0, y, 1, 0) if s > 0 else F(x1, y, -1, 0)
        w = x1 - x0
        b.prism("Gable", f, [(0.0, ze), (w, ze), (w / 2, zr)], 0.0, T, m.brick)
        k = 0.35                                                        # stone coping on the gable, a cross on top
        b.prism("Coping", f, [(-0.2, ze - 0.1), (0.0, ze - 0.1), (w / 2, zr), (w, ze - 0.1), (w + 0.2, ze - 0.1),
                              (w / 2, zr + k)], -0.1, T + 0.1, m.stone)
        rect(b, "Cross", f, w / 2 - 0.08, w / 2 + 0.08, 0.2, 0.4, zr + k, zr + k + 1.6, m.stone)
        rect(b, "Cross", f, w / 2 - 0.5, w / 2 + 0.5, 0.2, 0.4, zr + k + 0.9, zr + k + 1.08, m.stone)
    for x in (x0 - over, x1 + over):                                   # gutters
        b.box("Gutter", (x - 0.15, y0, ze - over * rise / (xc - x0) - 0.15), (x + 0.15, y1, ze - over * rise / (xc - x0)),
              m.zinc)


def lean_to(b, m, xo, xi, y0, y1, zo, zi, over=0.4):
    """Aisle roof from the outer eave (x = xo, z = zo) up to the nave wall (x = xi, z = zi)."""
    s = 1 if xi > xo else -1
    dz = (zi - zo) / abs(xi - xo)
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    q = [Vector((xo - s * over, y0 - over, zo - over * dz)), Vector((xo - s * over, y1 + over, zo - over * dz)),
         Vector((xi, y1 + over, zi)), Vector((xi, y0 - over, zi))]
    fc = bm.faces.new([bm.verts.new(v) for v in q])
    for lp in fc.loops:
        c = lp.vert.co
        lp[uvl].uv = (c.y, (c - q[0]).project(q[3] - q[0]).length)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for fc in bm.faces:
        if fc.normal.z < 0:
            fc.normal_flip()
    o = bs.mesh_obj(b.name("Aisle_roof"), bm, m.slate, b.coll)
    o.data.shade_flat()
    b.objs.append(o)
    x = xo - s * over
    b.box("Gutter", (x - 0.15, y0 - over, zo - over * dz - 0.15), (x + 0.15, y1 + over, zo - over * dz), m.zinc)
    for y in (y0 + 0.3, y1 - 0.3):                                     # downpipes
        b.box("Pipe", (x - 0.06, y - 0.06, 0.0), (x + 0.06, y + 0.06, zo - over * dz), m.zinc)
    for y, s2 in ((y0, 1), (y1, -1)):                                  # the triangle ends of the aisle (brick)
        f = F(min(xo, xi), y, 1, 0) if s2 > 0 else F(max(xo, xi), y, -1, 0)
        w = abs(xi - xo)
        lo, hi = (zo, zi) if (xo < xi) == (s2 > 0) else (zi, zo)
        pts = [(0.0, EA), (w, EA), (w, hi), (0.0, lo)]
        pts = [p for i, p in enumerate(pts) if abs(p[1] - pts[i - 1][1]) > 1e-6 or p[0] != pts[i - 1][0]]
        b.prism("Aisle_end", f, pts, 0.0, T, m.brick)


def aisle(b, m, side):
    """The outer wall of one aisle: lancets on the bay axes, buttresses between them, plinth and bands."""
    if side < 0:                     # west aisle wall faces -x: runs from back to front
        f, u = F(AX[0], NY1, 0, -1), (lambda y: NY1 - y)
    else:                            # east aisle wall faces +x: runs from front to back
        f, u = F(AX[1], AY0, 0, 1), (lambda y: y - AY0)
    n = NY1 - AY0
    holes = [lancet(b, m, f, u(y) - 0.9, u(y) + 0.9, 2.2, 5.2, 0.0, T) for y in BAYS]
    wall(b, m, f, 0.0, n, 0.0, EA, holes)
    rect(b, "Plinth", f, 0.0, n, -0.15, 0.0, 0.0, 0.9, m.stone)
    band(b, m, f, 0.0, n, 1.9)
    rect(b, "Cornice", f, 0.0, n, -0.25, 0.0, EA - 0.3, EA, m.stone)
    for y in [AY0 + 0.4] + [y + 2.5 for y in BAYS[:-1]] + [NY1 - 0.4]:
        buttress(b, m, f, u(y), EA - 0.4)


def clerestory(b, m, side):
    """The nave wall above the aisle roofs: paired small lancets in every bay."""
    if side < 0:
        f, u = F(NX0, NY1, 0, -1), (lambda y: NY1 - y)
    else:
        f, u = F(NX1, NY0, 0, 1), (lambda y: y - NY0)
    n = NY1 - NY0
    holes = []
    for y in BAYS:
        for d in (-0.75, 0.75):
            holes.append(lancet(b, m, f, u(y) + d - 0.45, u(y) + d + 0.45, ZLEAN + 0.5, 13.0, 0.0, T, mullion=False))
    wall(b, m, f, 0.0, n, ZLEAN - 0.6, EN, holes)
    rect(b, "Cornice", f, 0.0, n, -0.25, 0.0, EN - 0.35, EN, m.stone)


def apse(b, m):
    """Choir: straight walls from the nave to the apse centre line, then five sides of an octagon."""
    x0, x1, yc = CH
    xc = (x0 + x1) / 2
    for f, n in ((F(x0, yc, 0, -1), yc - NY1), (F(x1, NY1, 0, 1), yc - NY1)):   # west (back to front), east
        holes = [lancet(b, m, f, n / 2 - 0.8, n / 2 + 0.8, 4.0, 10.0, 0.0, T)]
        wall(b, m, f, 0.0, n, 0.0, EN, holes)
        rect(b, "Plinth", f, 0.0, n, -0.15, 0.0, 0.0, 0.9, m.stone)
        rect(b, "Cornice", f, 0.0, n, -0.25, 0.0, EN - 0.35, EN, m.stone)
    pts = [(xc + R * math.cos(a), yc + R * math.sin(a)) for a in np.linspace(0, math.pi, 5)]
    for (ax, ay), (cx, cy) in zip(pts, pts[1:]):
        n = math.dist((ax, ay), (cx, cy))
        f = F(ax, ay, (cx - ax) / n, (cy - ay) / n)
        holes = [lancet(b, m, f, n / 2 - 0.75, n / 2 + 0.75, 4.0, 10.0, 0.0, T)]
        wall(b, m, f, 0.0, n, 0.0, EN, holes)
        rect(b, "Plinth", f, 0.0, n, -0.15, 0.0, 0.0, 0.9, m.stone)
        band(b, m, f, 0.0, n, 3.6)
        rect(b, "Cornice", f, 0.0, n, -0.25, 0.0, EN - 0.35, EN, m.stone)
        if (cx, cy) != pts[-1]:                                       # a buttress on every corner of the apse
            buttress(b, m, f, n, EN - 1.5, depth=1.1, width=0.7)
    # roof: the saddle of the choir up to the apse centre, then a fan of slate triangles to the eaves of the apse
    rise = R * RN / ((NX1 - NX0) / 2)
    gable_roof(b, m, x0, x1, NY1, yc, EN, rise, front_gable=False, back_gable=False)
    o, zr, top = 0.5, EN + rise, Vector((xc, yc, EN + rise))
    ring = [(xc + (R + o) * math.cos(a), yc + (R + o) * math.sin(a)) for a in np.linspace(0, math.pi, 5)]
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    ze = EN - o * rise / R
    for (ax, ay), (cx, cy) in zip(ring, ring[1:]):
        q = [Vector((ax, ay, ze)), Vector((cx, cy, ze)), top.copy()]
        fc = bm.faces.new([bm.verts.new(v) for v in q])
        e = (q[1] - q[0]).normalized()
        for lp in fc.loops:
            c = lp.vert.co - q[0]
            lp[uvl].uv = (c.dot(e), c.z * 1.4)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for fc in bm.faces:
        if fc.normal.z < 0:
            fc.normal_flip()
    ob = bs.mesh_obj(b.name("Apse_roof"), bm, m.slate, b.coll)
    ob.data.shade_flat()
    b.objs.append(ob)
    b.box("Apse_finial", (xc - 0.1, yc - 0.1, zr), (xc + 0.1, yc + 0.1, zr + 1.2), m.copper)


def tower(b, m, rng):
    x0, x1, y0, y1 = TW
    w = x1 - x0
    sides = [F(x0, y0, 1, 0), F(x1, y0, 0, 1), F(x1, y1, -1, 0), F(x0, y1, 0, -1)]   # front, east, back, west
    for k, f in enumerate(sides):
        holes = []
        if k == 0:                                                   # portal, rose window
            uc = w / 2
            za = apex(uc - 1.5, uc + 1.5, 3.6)
            pts = arc(uc - 1.5, uc + 1.5, 3.6)
            half = len(pts) // 2
            b.prism("Spandrel", f, pts[:half + 1] + [(uc - 1.5, za)], 0.0, T, m.brick)
            b.prism("Spandrel", f, [(uc + 1.5, za)] + pts[half:], 0.0, T, m.brick)
            for j, s in enumerate((0.25, 0.5, 0.75)):                # three stepped stone orders round the portal
                outer = arc(uc - 1.5 - s, uc + 1.5 + s, 3.6)
                inner = arc(uc - 1.5 - s + 0.25, uc + 1.5 + s - 0.25, 3.6)
                ring = [(uc - 1.5 - s, 0.0), (uc - 1.25 - s, 0.0)] + inner + [(uc + 1.25 + s, 0.0), (uc + 1.5 + s, 0.0)] + outer[::-1]
                b.prism("Portal", f, ring, -0.15 * (3 - j), 0.0, m.stone)
            for i, (a, c) in enumerate(((uc - 1.5, uc), (uc, uc + 1.5))):    # two oak leaves, iron straps
                leaf = [(a, 0.0), (c, 0.0)] + (pts[:half + 1][::-1] if i == 0 else pts[half:][::-1])
                b.prism("Door", f, leaf, 0.45, 0.55, m.door)
                for z in (1.0, 2.2, 3.4):
                    rect(b, "Strap", f, a + 0.1, c - 0.1, 0.42, 0.45, z, z + 0.08, m.lead)
            holes.append((uc - 1.5, uc + 1.5, 0.0, za))
            rc = 11.5                                                 # rose window
            # set on the wall face (no hole): a stone ring, the leaded glass just proud of the brick, tracery over it
            ring = [(uc + 2.0 * math.cos(a), rc + 2.0 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 41)[:-1]]
            inner = [(uc + 1.75 * math.cos(a), rc + 1.75 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 41)[:-1]]
            for i in range(40):
                j = (i + 1) % 40
                b.prism("Rose_ring", f, [ring[i], ring[j], inner[j], inner[i]], -0.16, 0.0, m.stone)
            b.disc("Rose", f, uc, rc, 1.75, -0.03, -0.01, m.stained, segs=40)
            for i in range(8):                                        # tracery spokes
                a = math.pi * i / 8
                p = [(uc + r * math.cos(a + d), rc + r * math.sin(a + d)) for r, d in ((1.75, 0.03), (1.75, -0.03))]
                q = [(uc + r * math.cos(a + math.pi + d), rc + r * math.sin(a + math.pi + d)) for r, d in ((1.75, 0.03), (1.75, -0.03))]
                b.prism("Rose_spoke", f, [p[0], p[1], q[0], q[1]], -0.1, -0.03, m.stone)
            b.disc("Rose_hub", f, uc, rc, 0.3, -0.12, -0.03, m.stone)
        # belfry: two louvred lancets per side
        for uc in (w / 2 - 1.3, w / 2 + 1.3):
            u0, u1, zs = uc - 0.8, uc + 0.8, 25.0
            h = lancet(b, m, f, u0, u1, 21.5, zs, 0.0, T, mullion=False, mat=m.room)
            for z in np.arange(21.8, zs + 0.8, 0.35):                # louvres
                rect(b, "Louvre", f, u0, u1, 0.25, 0.35, z, z + 0.05, m.louvre)
            holes.append(h)
        if k in (1, 3):                                              # small slit windows up the stair side
            for z in (6.0, 10.0, 14.0):
                holes.append(lancet(b, m, f, w / 2 - 0.3, w / 2 + 0.3, z, z + 1.4, 0.0, T, mullion=False))
        wall(b, m, f, 0.0, w, 0.0, TT, holes)
        rect(b, "Plinth", f, 0.0, w, -0.2, 0.0, 0.0, 1.0, m.stone)
        for z in (7.5, 15.0, 20.5):
            band(b, m, f, 0.0, w, z)
        cz = 17.8                                                     # clock (not on the back: the nave roof)
        if k == 2:
            rect(b, "Parapet", f, -0.3, w + 0.3, -0.3, 0.6, TT, TT + 1.2, m.stone)
            continue
        b.disc("Clock_ring", f, w / 2, cz, 1.45, -0.18, 0.0, m.stone)
        b.disc("Clock", f, w / 2, cz, 1.3, -0.22, -0.18, m.face)
        for i in range(12):
            a = 2 * math.pi * i / 12
            uh, zh = w / 2 + 1.12 * math.cos(a), cz + 1.12 * math.sin(a)
            rect(b, "Clock_mark", f, uh - 0.05, uh + 0.05, -0.25, -0.22, zh - 0.05, zh + 0.05, m.gold)
        hh, mm = rng.uniform(0, 12), rng.uniform(0, 60)
        for ang, ln, wd in ((math.pi / 2 - 2 * math.pi * hh / 12, 0.7, 0.07), (math.pi / 2 - 2 * math.pi * mm / 60, 1.05, 0.05)):
            ex, ez = math.cos(ang), math.sin(ang)
            nx, nz = -ez * wd, ex * wd
            b.prism("Clock_hand", f, [(w / 2 + nx, cz + nz), (w / 2 + ex * ln, cz + ez * ln), (w / 2 - nx, cz - nz)],
                    -0.27, -0.24, m.gold)
        rect(b, "Parapet", f, -0.3, w + 0.3, -0.3, 0.6, TT, TT + 1.2, m.stone)            # parapet with a coping
        for i in range(int(w / 0.9)):                                 # crenel-like openings in the parapet
            ua = 0.45 + i * 0.9
            rect(b, "Parapet_top", f, ua, ua + 0.45, -0.3, 0.6, TT + 1.2, TT + 1.5, m.stone)
    for cx, cy in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):          # corner buttresses and pinnacles
        b.box("Tower_buttress", (cx - 0.6, cy - 0.6, 0.0), (cx + 0.6, cy + 0.6, TT - 2.0), m.brick)
        for z in (7.5, 15.0, 20.5):
            b.box("Tower_band", (cx - 0.7, cy - 0.7, z), (cx + 0.7, cy + 0.7, z + 0.25), m.stone)
        b.box("Pinnacle", (cx - 0.5, cy - 0.5, TT - 2.0), (cx + 0.5, cy + 0.5, TT + 2.0), m.stone)
        spire(b, m.stone, cx, cy, 0.55, TT + 2.0, TT + 5.0, 4)
    xc, yc = (x0 + x1) / 2, (y0 + y1) / 2
    spire(b, m.slate, xc, yc, w / 2 - 0.2, TT, SP, 8)
    for a in np.linspace(0, 2 * math.pi, 4, endpoint=False):           # dormer-like lucarnes at the spire foot
        dx, dy = math.cos(a + math.pi / 8), math.sin(a + math.pi / 8)
        px, py = xc + dx * (w / 2 - 1.4), yc + dy * (w / 2 - 1.4)
        b.box("Lucarne", (px - 0.5, py - 0.5, TT + 2.5), (px + 0.5, py + 0.5, TT + 4.0), m.slate)
    b.box("Spire_ball", (xc - 0.25, yc - 0.25, SP), (xc + 0.25, yc + 0.25, SP + 0.5), m.gold)
    b.box("Spire_cross", (xc - 0.06, yc - 0.06, SP + 0.5), (xc + 0.06, yc + 0.06, SP + 3.0), m.gold)
    b.box("Spire_cross", (xc - 0.7, yc - 0.06, SP + 2.0), (xc + 0.7, yc + 0.06, SP + 2.12), m.gold)
    b.box("Cock", (xc - 0.5, yc - 0.03, SP + 3.0), (xc + 0.5, yc + 0.03, SP + 3.6), m.gold)
    # the steps before the portal
    for i, d in enumerate((1.6, 1.1, 0.6)):
        b.box("Step", (x0 + 1.0 - 0.3 * i, y0 - d, 0.15 * i), (x1 - 1.0 + 0.3 * i, y0, 0.15 * (i + 1)), m.stone)


def spire(b, mat, xc, yc, r, z0, z1, n):
    """A pyramid spire of n sides (octagonal: n = 8) with its own UVs up the faces."""
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    ring = [Vector((xc + r * math.cos(2 * math.pi * i / n + math.pi / n), yc + r * math.sin(2 * math.pi * i / n + math.pi / n), z0))
            for i in range(n)]
    for i in range(n):
        a, c = ring[i], ring[(i + 1) % n]
        q = [a.copy(), c.copy(), Vector((xc, yc, z1))]
        fc = bm.faces.new([bm.verts.new(v) for v in q])
        e = (c - a).normalized()
        for lp in fc.loops:
            d = lp.vert.co - a
            lp[uvl].uv = (d.dot(e), d.z * 1.02)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for fc in bm.faces:
        if fc.normal.z < 0:
            fc.normal_flip()
    o = bs.mesh_obj(b.name("Spire"), bm, mat, b.coll)
    o.data.shade_flat()
    b.objs.append(o)


def fronts(b, m):
    """The west front beside the tower: the ends of the nave and the two aisles, each with a lancet."""
    # aisle fronts (at y = AY0) and the nave front walls beside the tower (y = NY0)
    for x0, x1 in ((AX[0], NX0), (NX1, AX[1])):
        g = F(x0, AY0, 1, 0)
        w = x1 - x0
        holes = [lancet(b, m, g, w / 2 - 0.8, w / 2 + 0.8, 2.2, 5.0, 0.0, T)]
        wall(b, m, g, 0.0, w, 0.0, EA, holes)
        rect(b, "Plinth", g, 0.0, w, -0.15, 0.0, 0.0, 0.9, m.stone)
    for x0, x1 in ((NX0, TW[0]), (TW[1], NX1)):
        g = F(x0, NY0, 1, 0)
        wall(b, m, g, 0.0, x1 - x0, 0.0, EN, [])


def build(coll, mats, rng):
    m = M(mats)
    b = B(coll)
    for s in (-1, 1):
        aisle(b, m, s)
        clerestory(b, m, s)
    lean_to(b, m, AX[0], NX0, AY0, NY1, EA, ZLEAN)
    lean_to(b, m, AX[1], NX1, AY0, NY1, EA, ZLEAN)
    gable_roof(b, m, NX0, NX1, NY0, NY1, EN, RN, back_gable=True)
    fronts(b, m)
    for x, y0, y1 in ((NX0, AY0, NY1), (NX1, AY0, NY1)):        # the nave walls behind the aisle roofs (inside)
        b.box("Arcade", (x - T / 2, y0, 0.0), (x + T / 2, y1, ZLEAN - 0.6), m.room)
    b.box("Floor", (AX[0], AY0, 0.0), (AX[1], NY1, 0.15), m.stone)
    apse(b, m)
    tower(b, m, rng)
    return b, m


def context(coll):
    """For the Blender renders only: the square round the church, the streets, a few grey neighbours."""
    asf = bs.lib("asfalt", "Ctx_asfalt", dirt=0.3, wear=0.3)
    kl = bs.lib("klinkers_oud", "Ctx_klinkers", dirt=0.5, wear=0.4)
    grey = bs.simple("Ctx_grey", (0.30, 0.22, 0.18), 0.85)
    out = [bs.slab("Ctx_road", (-200, -200, -0.15), (220, 260, -0.12), asf, coll=coll),
           bs.slab("Ctx_square", (-12.0, -18.0, -0.12), (L + 12.0, DP + 8.0, 0.0), kl, coll=coll)]
    for lo, hi in (((-60, -10, 0), (-28, 60, 15)), ((L + 20, -10, 0), (L + 60, 60, 14)), ((-30, -80, 0), (60, -40, 16))):   # -28: camera "zij" stands at x -22
        out.append(bs.slab("Ctx_block", lo, hi, grey, coll=coll))
    return out


def export(b):
    """The whole church as one Nanite mesh in the CITY frame of assets/city/stadsplan.json -> unreal/export/kerk/."""
    sys.path.insert(0, str(ROOT / "tools" / "street"))
    import export_ue
    plan = json.loads((ROOT / "assets" / "city" / "stadsplan.json").read_text(encoding="utf-8"))
    poly = next(p["poly"] for p in plan["buildings"] if p["id"] == "kerk")
    # poly: back-left, front-left, front-right, back-right (as politie); local x runs front-left -> front-right
    fl, fr = Vector((*poly[1], 0.0)), Vector((*poly[2], 0.0))
    theta = math.atan2(fr.y - fl.y, fr.x - fl.x)
    to_city = Matrix.Translation(fl) @ Matrix.Rotation(theta, 4, "Z")
    assert abs((fr - fl).length - L) < 0.1, "plan front differs from the model"
    assert abs((Vector((*poly[0], 0.0)) - fl).length - DP) < 0.1, "plan depth differs from the model"
    objs = [o for o in b.objs if o.type == "MESH" and o.name in bpy.data.objects]
    out = ROOT / "unreal" / "export" / "kerk"
    out.mkdir(parents=True, exist_ok=True)
    real = export_ue.realize_all({"kerk": objs})
    real["kerk"] = [(me, to_city @ mw) for me, mw in real["kerk"]]
    info = dict(yaw_deg=math.degrees(theta), lamps=[], materials={}, triangles={})
    used = sorted({mt.name for me, _ in real["kerk"] for mt in me.materials if mt})
    info["materials"] = {n: export_ue.material_info(bpy.data.materials[n]) for n in used}
    assert len(used) <= 60, f"{len(used)} material slots (Nanite: at most 64)"
    info["triangles"]["kerk"] = export_ue.export_group("kerk", real["kerk"], out, {n: n for n in used})
    assert all(info["materials"].values()), "empty material info"
    (out / "kerk.json").write_text(json.dumps(info, indent=1, default=str), encoding="utf-8")
    print(f"[kerk] export: {info['triangles']} triangles, {len(info['materials'])} materials", flush=True)


def main():
    a = parse()
    sc = st.setup(argparse.Namespace(samples=a.samples))
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    mats = gevel.materials()
    coll = sc.collection
    b, m = build(coll, mats, random.Random(1885))
    print(f"[kerk] {len(b.objs)} parts", flush=True)
    if a.export:
        export(b)
    context(coll)
    nrng = np.random.default_rng(7)
    resx, resy = (int(v) for v in a.res.split("x"))
    sc.render.resolution_x, sc.render.resolution_y = resx, resy
    meta = dict(building="kerk", size=[L, DP], eaves=EN, spire=SP)
    cams = {   # name: (location, target, focal), local m
        "plein": ((12.5, -38.0, 1.7), (12.5, 0.0, 22.0), 20),
        "portaal": ((10.0, -9.0, 1.7), (12.5, 0.0, 6.0), 24),
        "hoek": ((-16.0, -22.0, 1.7), (8.0, 14.0, 12.0), 20),
        "zij": ((-22.0, 28.0, 1.7), (6.0, 28.0, 10.0), 22),
        "koor": ((30.0, 70.0, 1.7), (12.5, 47.0, 12.0), 22),
        "lucht": ((-60.0, -70.0, 75.0), (12.5, 25.0, 15.0), 35),
    }
    want = list(cams) if a.cams == "all" else [c for c in a.cams.split(",") if c != "none"]
    for name in want:
        loc, tgt, f = cams[name]
        st.camera(sc, name, loc, tgt, f)
        st.render(sc, name, out, nrng, a.look, meta)
    if a.save:
        p = ROOT / "assets" / "buildings" / "kerk.blend"
        p.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(p))


if __name__ == "__main__":
    main()
