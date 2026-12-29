"""26-12 (Rafi, speeltest): the empty quay at the east end of the Wijk becomes an open-air car park, and the Amstelweg gets
the bridge the map already showed.

Run: blender -b --factory-startup -P tools/buildings/kade.py -- [--export] [--cams all] [--samples 96]
--export writes unreal/export/kade/ (city frame) with the bays for tools/unreal/kade_autos.py; then
LAB_BUILDING=kade LAB_PROPS_KEEP=1 import_basis.py and LAB_OWN=kade wereld_own.py.

Local frame: origin (353, -28), x = the Wijk street direction (towards the water), y along the quay to the north.
- Dutch car parks from the air: rows of bays back to back with a driving lane between, a green strip with trees between
  the rows, hedges and trees round the outside, lamp posts in the strips, ticket machine and blue P signs.
- Bays 2.5 x 5.0 m, two disabled bays 3.5 m, lanes 6 m (ASVV 2012 sizes), klinkers with white lines.
- The Amstelweg crosses the field askew to a low brick bridge with three arches (as the Amstel bridges: piers, sandstone
  rings and band, iron railing, lamps), 12 m wide: 7 m of road and two pavements.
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
for sub in ("facade", "room", "lookdev", "materials", "aging", "buildings", "street"):
    sys.path.insert(0, str(ROOT / "tools" / sub))
import build_shed as bs  # noqa: E402
import build_street as st  # noqa: E402
import bridge as br  # noqa: E402
import ext_props  # noqa: E402
import nieuwbouw as nb  # noqa: E402
import street_props  # noqa: E402
from autosloop import cyl  # noqa: E402
from politie import B, F, letters  # noqa: E402

O, ANG = (353.0, -28.0), math.radians(16.7)
CA, SA = math.cos(ANG), math.sin(ANG)
WATER = -1.067
G = 0.0                                  # the quay's own surface; everything here lies a few cm over it
Z_ROAD, Z_BAY, Z_KERB = G + 0.04, G + 0.05, G + 0.16

LANE = (5.5, 11.5)                       # the lane along the houses
ROWS = [(11.5, 16.5, -1), (18.2, 23.2, 1), (29.2, 34.2, -1)]     # x0, x1, side you drive in from (-1: from x0)
STRIP, AISLE, HEDGE = (16.5, 18.2), (23.2, 29.2), (34.2, 35.6)
NORTH, SOUTH = -8.5, -70.5               # first bay line at both ends
BAY, WIDE = 2.5, 3.5
W_ROAD, W_BR = 7.0, 12.0


def loc(x, y):
    """City -> local."""
    dx, dy = x - O[0], y - O[1]
    return dx * CA + dy * SA, -dx * SA + dy * CA


BA, BB = loc(407.0, -60.0), loc(457.5, -60.0)      # bridge ends
D = (CA, -SA)                            # the Amstelweg's direction (city east) in the local frame


def road_y(x):
    return BA[1] + (x - BA[0]) * D[1] / D[0]


HALF = W_ROAD / 2 / CA                   # half the road measured along local y


def rows():
    """The bays: (x0, x1, y0, y1, yaw of a car standing nose in, wide)."""
    out = []
    for r, (x0, x1, side) in enumerate(ROWS):
        lim_n = max(road_y(x0), road_y(x1)) + HALF + 1.6
        lim_s = min(road_y(x0), road_y(x1)) - HALF - 1.6
        y, k = NORTH, 0
        while y - BAY > lim_n:
            w = WIDE if r == 0 and k < 2 else BAY
            if y - w < lim_n:
                break
            out.append((x0, x1, y - w, y, 0.0 if side < 0 else 180.0, w > BAY, r))
            y, k = y - w, k + 1
        y = SOUTH
        while y + BAY < lim_s:
            out.append((x0, x1, y, y + BAY, 0.0 if side < 0 else 180.0, False, r))
            y += BAY
    return out


class M:
    def __init__(self):
        self.road = bs.lib("asfalt", "Kd_road", dirt=0.35, wear=0.4)
        self.bay = bs.lib("klinkers", "Kd_bay", color=(0.62, 0.52, 0.48), dirt=0.45, wear=0.3)
        self.pave = bs.lib("stoeptegels", "Kd_pave", dirt=0.45, wear=0.3)
        self.kerb = bs.lib("beton", "Kd_kerb", color=(0.66, 0.65, 0.62), dirt=0.5, wear=0.3)
        self.soil = bs.lib("graszode", "Kd_green")
        self.line = bs.simple("Kd_line", (0.78, 0.78, 0.74), 0.6, noise=0.4, scale=30.0)
        self.blue = bs.simple("Kd_blue", (0.01, 0.10, 0.45), 0.35)
        self.white = bs.simple("Kd_white", (0.82, 0.82, 0.80), 0.4)
        self.steel = bs.simple("Kd_steel", (0.35, 0.36, 0.37), 0.4, metallic=0.9)
        self.wood = bs.lib("hout_kaal", "Kd_wood", dirt=0.3, wear=0.3)


def plate(b, n, poly, z0, z1, mat):
    """A flat piece with any outline (local x, y), z0..z1."""
    if sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(poly, poly[1:] + poly[:1])) < 0:
        poly = poly[::-1]
    bm = bmesh.new()
    lo = [bm.verts.new((x, y, z0)) for x, y in poly]
    hi = [bm.verts.new((x, y, z1)) for x, y in poly]
    bm.faces.new(lo[::-1])
    bm.faces.new(hi)
    for i in range(len(poly)):
        j = (i + 1) % len(poly)
        bm.faces.new((lo[i], lo[j], hi[j], hi[i]))
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    bs.uv_world(bm)
    o = bs.mesh_obj(b.name(n), bm, mat, b.coll)
    b.objs.append(o)
    return o


def island(b, m, poly, hedge=None):
    """A kerbed green bed: concrete kerb round the outside, grass inside; hedge = (x0, y0, x1, y1) clipped hedge on it."""
    plate(b, "Kerb", poly, G - 0.1, Z_KERB, m.kerb)
    c = Vector((sum(p[0] for p in poly) / len(poly), sum(p[1] for p in poly) / len(poly)))
    ins = []
    n = len(poly)
    for i in range(n):                       # inset by the kerb's 12 cm: intersect the moved edges
        a, p, q = (Vector(poly[k % n]) for k in (i - 1, i, i + 1))
        e1, e2 = (p - a).normalized(), (q - p).normalized()
        n1, n2 = Vector((-e1.y, e1.x)), Vector((-e2.y, e2.x))
        n1, n2 = (v if v.dot(c - p) > 0 else -v for v in (n1, n2))
        k = (n1 + n2) / max(0.2, 1.0 + n1.dot(n2))
        ins.append(tuple(p + k * 0.12))
    plate(b, "Green", ins, G, Z_KERB + 0.02, m.soil)
    if hedge:
        x0, y0, x1, y1 = hedge
        b.objs += nb.shrub(b.name("Haag"), (x0, y0, Z_KERB), (x1, y1, Z_KERB + 0.85), b.coll)


def field(b, m, bays):
    """Lanes, bays with lines, green strips and beds; returns the tree and lamp spots (local x, y)."""
    trees, lamps = [], []
    top, bot = NORTH + 1.6, SOUTH - 1.6
    b.box("Lane", (LANE[0], bot, G - 0.05), (LANE[1], top, Z_ROAD), m.road)
    plate(b, "Walk", [(LANE[0] - 0.15, bot), (LANE[0], bot), (LANE[0], top), (LANE[0] - 0.15, top)], G - 0.05, Z_KERB - 0.06, m.kerb)
    b.box("Aisle", (AISLE[0], bot, G - 0.05), (AISLE[1], top, Z_ROAD), m.road)
    # the Amstelweg across the field, 1 cm over the lanes, with its middle line
    xa, xb = LANE[0], BA[0] + 1.5
    plate(b, "Amstelweg", [(xa, road_y(xa) - HALF), (xb, road_y(xb) - HALF), (xb, road_y(xb) + HALF), (xa, road_y(xa) + HALF)],
          G - 0.05, Z_ROAD + 0.01, m.road)
    f = F(BA[0], BA[1], -D[0], -D[1])
    for u in np.arange(3.0, (BA[0] - LANE[1]) / CA, 4.0):
        if AISLE[0] < BA[0] - u * CA < AISLE[1]:
            continue
        p, q = f.p(u, -0.06, 0), f.p(u + 1.5, 0.06, 0)
        r, s = f.p(u + 1.5, -0.06, 0), f.p(u, 0.06, 0)
        plate(b, "Dash", [p[:2], r[:2], q[:2], s[:2]], Z_ROAD, Z_ROAD + 0.018, m.line)
    for x0, x1, y0, y1, _, wide, _ in bays:
        b.box("Bay", (x0, y0, G - 0.05), (x1, y1, Z_BAY), m.bay)
        for y in (y0, y1):
            b.box("Bay_line", (x0, y - 0.05, Z_BAY - 0.01), (x1, y + 0.05, Z_BAY + 0.004), m.line)
        if wide:                                          # disabled bay: a white panel with the P
            c = ((x0 + x1) / 2, (y0 + y1) / 2)
            b.box("Wide_mark", (c[0] - 0.7, c[1] - 0.6, Z_BAY - 0.01), (c[0] + 0.7, c[1] + 0.6, Z_BAY + 0.003), m.blue)
            wheelchair(b, m, c)
    for r, (x0, x1, _) in enumerate(ROWS):                # the beds at the row ends, up to the Amstelweg's edge
        mine = [q for q in bays if q[6] == r]
        n_lo = min(q[2] for q in mine if q[2] > road_y(x0))
        s_hi = max(q[3] for q in mine if q[3] < road_y(x1))
        island(b, m, [(x0, n_lo), (x1, n_lo), (x1, road_y(x1) + HALF + 0.35), (x0, road_y(x0) + HALF + 0.35)])
        island(b, m, [(x0, s_hi), (x1, s_hi), (x1, road_y(x1) - HALF - 0.35), (x0, road_y(x0) - HALF - 0.35)])
        island(b, m, [(x0, NORTH), (x1, NORTH), (x1, top), (x0, top)], (x0 + 0.25, NORTH + 0.3, x1 - 0.25, top - 0.3))
        island(b, m, [(x0, SOUTH), (x1, SOUTH), (x1, bot), (x0, bot)], (x0 + 0.25, bot + 0.3, x1 - 0.25, SOUTH - 0.3))
        for y, half in ((n_lo - 0.9, 0.0), (s_hi + 0.9, 0.0)):
            if r != 1:
                trees.append((x0 + 2.4, y))
    for (x0, x1), hedged in ((STRIP, False), (HEDGE, True)):
        for y0, y1 in (((road_y(x1) if hedged else road_y(x0)) + HALF + 0.6, top), (bot, road_y(x1) - HALF - 0.6)):
            island(b, m, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)],
                   (x0 + 0.3, y0 + 1.0, x1 - 0.3, y1 - 0.6) if hedged else None)
            n = max(2, round((y1 - y0) / 9.0))
            for i in range(n):
                y = y0 + (y1 - y0) * (i + 0.5) / n
                if hedged:
                    if i % 2 == 0:
                        lamps.append(((x0 + x1) / 2, y))
                else:
                    trees.append(((x0 + x1) / 2, y))
                    if i % 2 == 0:
                        lamps.append(((x0 + x1) / 2, y + (y1 - y0) / n / 2))
    return trees, lamps


def wheelchair(b, m, c):
    """A plain wheelchair sign out of a ring and bars, readable for a driver who comes in from -x."""
    z0, z1 = Z_BAY, Z_BAY + 0.006
    ring = [(c[0] - 0.12 + 0.3 * math.cos(a), c[1] + 0.3 * math.sin(a)) for a in np.linspace(0.3, 2 * math.pi - 1.2, 18)]
    inner = [(c[0] - 0.12 + 0.22 * math.cos(a), c[1] + 0.22 * math.sin(a)) for a in np.linspace(0.3, 2 * math.pi - 1.2, 18)]
    for i in range(17):
        plate(b, "Sign_ring", [ring[i], ring[i + 1], inner[i + 1], inner[i]], z0, z1, m.white)
    b.box("Sign_bar", (c[0] - 0.05, c[1] - 0.04, z0), (c[0] + 0.45, c[1] + 0.05, z1), m.white)
    b.box("Sign_bar", (c[0] - 0.05, c[1] - 0.04, z0), (c[0] + 0.03, c[1] - 0.38, z1), m.white)
    b.box("Sign_head", (c[0] + 0.48, c[1] - 0.05, z0), (c[0] + 0.62, c[1] + 0.09, z1), m.white)


def p_sign(b, m, x, y, face, sub=True):
    """Blue P sign on a steel post; face = direction (dx, dy) a driver sees the front from."""
    cyl(b, "P_post", x, y, G, 2.95, 0.035, m.steel)
    f = F(x + face[0] * 0.04, y + face[1] * 0.04, -face[1], face[0])
    b.fbox("P_plate", f, -0.32, 0.32, -0.02, 0.0, 2.3, 2.94, m.blue)
    letters(b, m, f, 0.0, 2.41, -0.02, text="P", size=0.6, mat=m.white, depth=0.004)
    if sub:
        b.fbox("P_sub", f, -0.32, 0.32, -0.02, 0.0, 1.98, 2.27, m.white)
        letters(b, m, f, 0.0, 2.08, -0.02, text="BETAALD", size=0.13, mat=m.blue, space=1.0, depth=0.003)


def bench(b, m, x, y):
    """Promenade bench looking over the water (+x)."""
    for dy in (-0.75, 0.75):
        b.box("Bench_leg", (x - 0.25, y + dy - 0.04, G), (x + 0.22, y + dy + 0.04, 0.43), m.kerb)
        b.box("Bench_leg", (x - 0.31, y + dy - 0.03, 0.43), (x - 0.25, y + dy + 0.03, 0.88), m.steel)
    for i in range(4):
        b.box("Bench_slat", (x - 0.24 + i * 0.12, y - 0.95, 0.43), (x - 0.14 + i * 0.12, y + 0.95, 0.47), m.wood, grain=1)
    for i in range(3):
        b.box("Bench_back", (x - 0.25, y - 0.95, 0.56 + i * 0.12), (x - 0.22, y + 0.95, 0.65 + i * 0.12), m.wood, grain=1)


# ---------------------------------------------------------------- the bridge
L_BR = math.dist(BA, BB)
ARCH, PIER, HUMP = 13.2, 1.7, 1.25


def deck(x):
    """Deck height along the bridge (x from its middle): flush with the street at both ends, no kink there."""
    t = max(0.0, 1.0 - (2 * x / L_BR) ** 2)
    return G + 0.05 + HUMP * t ** 1.35


def bridge(b, m, rng):
    mm = br.materials()
    f = F(*[(p + q) / 2 for p, q in zip(BA, BB)], *D)          # u along the bridge from its middle, w to the north side
    hw = W_BR / 2
    xs = np.linspace(-L_BR / 2, L_BR / 2, 65)
    top = [(float(x), deck(x)) for x in xs]
    centres = [(-1) * (ARCH + PIER), 0.0, ARCH + PIER]
    spring = WATER - 0.35

    def crown(c):
        return deck(c) - 0.72
    under, faces = [(-L_BR / 2, WATER - 1.6)], []
    for c in centres:
        arc = [(c - ARCH / 2 * math.cos(math.pi * i / 28), spring + (crown(c) - spring) * math.sin(math.pi * i / 28)) for i in range(29)]
        faces.append((c, arc))
        under += [(arc[0][0], WATER - 1.6)] + arc + [(arc[-1][0], WATER - 1.6)]
    under.append((L_BR / 2, WATER - 1.6))
    body = b.prism("Brug_body", f, under + top[::-1], -hw, hw, mm["brick"])
    for (x0, z0), (x1, z1) in zip(top, top[1:]):                # road, kerbed pavements, along the hump
        for w0, w1, dz, mat in ((-W_ROAD / 2, W_ROAD / 2, 0.02, m.road), (-hw + 0.3, -W_ROAD / 2, 0.14, m.pave),
                                (W_ROAD / 2, hw - 0.3, 0.14, m.pave)):
            ramp = lambda x: min(1.0, (L_BR / 2 - abs(x)) / 1.6)      # noqa: E731  the pavement comes up from the street
            b.prism("Brug_deck", f, [(x0, z0 - 0.05), (x1, z1 - 0.05), (x1, z1 + 0.02 + (dz - 0.02) * ramp(x1)),
                                     (x0, z0 + 0.02 + (dz - 0.02) * ramp(x0))], w0, w1, mat)
    for u in np.arange(-L_BR / 2 + 2, L_BR / 2 - 2, 4.0):
        b.prism("Brug_dash", f, [(u, deck(u)), (u + 1.5, deck(u + 1.5)), (u + 1.5, deck(u + 1.5) + 0.028), (u, deck(u) + 0.028)],
                -0.06, 0.06, m.line)
    for side in (-1, 1):
        w = side * hw
        a, z = sorted((w, w + side * 0.07))
        for (x0, z0), (x1, z1) in zip(top, top[1:]):             # the stone band and coping under the railing
            b.prism("Brug_band", f, [(x0, z0 - 0.26), (x1, z1 - 0.26), (x1, z1 + 0.16), (x0, z0 + 0.16)],
                    *sorted((w - side * 0.32, w + side * 0.07)), mm["stone"])
        for c, arc in faces:                                     # wedge stones round every arch, a bigger keystone
            h = crown(c) - spring
            k = 41
            for i in range(k):
                t0, t1 = math.pi * (i + 0.03) / k, math.pi * (i + 0.97) / k
                dd = 0.52 if i == k // 2 else 0.36 + rng.uniform(-0.02, 0.02)
                q = []
                for t in (t0, t1):
                    p = Vector((c - ARCH / 2 * math.cos(t), spring + h * math.sin(t)))
                    n = Vector((-math.cos(t) * h, math.sin(t) * ARCH / 2)).normalized()
                    q += [p, p + n * dd]
                b.prism("Brug_ring", f, [tuple(q[0]), tuple(q[2]), tuple(q[3]), tuple(q[1])], a, z, mm["stone"])
        for c in (-(ARCH + PIER) / 2, (ARCH + PIER) / 2):         # cutwaters: a stone-capped pier nose in the water
            tip = 1.1
            nose = [f.p(c - PIER / 2, w - side * 0.05, 0), f.p(c + PIER / 2, w - side * 0.05, 0), f.p(c, w + side * tip, 0)]
            plate(b, "Brug_nose", [p[:2] for p in nose], WATER - 1.6, WATER + 0.75, mm["brick"])
            cap = [f.p(c - PIER / 2 - 0.08, w - side * 0.05, 0), f.p(c + PIER / 2 + 0.08, w - side * 0.05, 0), f.p(c, w + side * (tip + 0.12), 0)]
            plate(b, "Brug_nose_cap", [p[:2] for p in cap], WATER + 0.75, WATER + 0.93, mm["stone"])
        # railing: posts with a ball every 2 m, top and bottom rail, balusters
        rl = bmesh.new()
        ww = w - side * 0.13
        P = lambda x, zz: f.p(x, ww, deck(x) + 0.16 + zz)        # noqa: E731
        up = Vector((*D, 0))
        for x in np.linspace(-L_BR / 2, L_BR / 2, 26):
            br.box(rl, P(x, 0), P(x, 1.0), 0.075, 0.075, up=up)
            ball = bmesh.ops.create_uvsphere(rl, u_segments=10, v_segments=6, radius=0.055)
            bmesh.ops.translate(rl, vec=P(x, 1.07), verts=ball["verts"])
        for x0, x1 in zip(xs, xs[1:]):
            br.box(rl, P(x0, 0.95), P(x1, 0.95), 0.06, 0.045)
            br.box(rl, P(x0, 0.12), P(x1, 0.12), 0.04, 0.03)
        for x in np.arange(-L_BR / 2 + 0.13, L_BR / 2, 0.13):
            br.box(rl, P(x, 0.12), P(x, 0.95), 0.02, 0.02, up=up)
        bs.uv_world(rl)
        o = bs.mesh_obj(b.name("Brug_railing"), rl, mm["rail"], b.coll)
        b.objs.append(o)
    del body
    # lamp posts on the pavements over both piers
    return [f.p(c, side * (hw - 0.55), deck(c) + 0.14) for c in (-(ARCH + PIER) / 2, (ARCH + PIER) / 2) for side in (-1, 1)]


def build(coll, rng):
    m, b, pr = M(), B(coll), ext_props.Props(coll)
    bays = rows()
    trees, lamps = field(b, m, bays)
    posts = [Vector((x, y, Z_KERB)) for x, y in lamps] + bridge(b, m, rng)
    sp = street_props.materials()
    for k, p in enumerate(posts):
        b.objs += street_props.lamp_post(f"Kade_lamp{k}", tuple(p), sp, coll)
    # signs where you drive in, ticket machines in the strips, bins and benches on the promenade
    p_sign(b, m, LANE[1] + 0.6, NORTH + 0.8, (0.0, 1.0))
    p_sign(b, m, AISLE[0] - 0.6, NORTH + 0.8, (0.0, 1.0))
    p_sign(b, m, AISLE[0] - 0.6, SOUTH - 0.8, (0.0, -1.0))
    e = (AISLE[1] + 0.7)
    p_sign(b, m, e, road_y(e) + HALF + 0.9, (1.0, 0.0))
    for y, yaw in ((road_y(STRIP[0]) + HALF + 1.6, 180.0), (road_y(STRIP[1]) - HALF - 1.6, 0.0)):
        pr.put("automaat", sum(STRIP) / 2, y, Z_KERB, yaw, height=1.6)
    for y in (-14.0, -30.0, -58.0, -67.0):
        bench(b, m, 40.2, y)
        pr.put("afvalbak", 40.1, y + 1.7, G, 90.0)
    for y in np.arange(-10.0, -71.0, -3.0):                      # bollards keep the cars off the promenade
        if abs(y - road_y(37.0)) > 6.5:
            b.objs.append(street_props.bollard(b.name("Paaltje"), (37.0, float(y), G), sp, coll))
    return b, m, pr, bays, trees, posts


def export(b, pr, bays, trees, posts):
    import export_ue
    to_city = Matrix.Translation(Vector((*O, 0.0))) @ Matrix.Rotation(ANG, 4, "Z")
    objs = [o for o in b.objs if o.type in ("MESH", "FONT", "CURVE") and o.name in bpy.data.objects]
    out = ROOT / "unreal" / "export" / "kade"
    out.mkdir(parents=True, exist_ok=True)
    real = export_ue.realize_all({"kade": objs})
    real["kade"] = [(me, to_city @ mw) for me, mw in real["kade"]]
    used = sorted({mt.name for me, _ in real["kade"] for mt in me.materials if mt})
    assert len(used) <= 60, len(used)
    city = lambda p: [round(v, 3) for v in (to_city @ Vector(p))[:3]]   # noqa: E731
    deg = math.degrees(ANG)
    info = dict(yaw_deg=deg, lamps=[city((p[0], p[1], p[2] + 4.55)) for p in posts], lamp_lm=2500.0, lamp_k=2700.0,
                lamp_label="Kade_Lamp", props=pr.to_json(to_city, ANG), triangles={},
                materials={n: export_ue.material_info(bpy.data.materials[n]) for n in used},
                bays=[dict(pos=city(((q[0] + q[1]) / 2, (q[2] + q[3]) / 2, Z_BAY + 0.004)), yaw=q[4] + deg, wide=q[5]) for q in bays],
                trees=[city((x, y, Z_KERB)) for x, y in trees])
    info["triangles"]["kade"] = export_ue.export_group("kade", real["kade"], out, {n: n for n in used})
    pr.for_unreal(out)
    (out / "kade.json").write_text(json.dumps(info, indent=1, default=str), encoding="utf-8")
    print(f"[kade] export: {info['triangles']} triangles, {len(used)} materials, {len(bays)} bays, {len(trees)} trees", flush=True)


def context(coll, bays, trees, rng):
    """Render only: quay, water, houses as blocks, parked cars and trees."""
    kl = bs.lib("klinkers_oud", "Ctx_quay", dirt=0.6, wear=0.4)
    brick = bs.lib("baksteen", "Ctx_brick", dirt=0.4)
    bs.slab("Ctx_quay", (-60, -110, -2.5), (45.2, 60, G), kl, coll=coll)
    bs.slab("Ctx_east", (92.5, -110, -2.5), (150, 60, G), kl, coll=coll)
    bs.slab("Ctx_water", (44, -140, WATER - 0.02), (94, 90, WATER), bs.simple("Ctx_water", (0.02, 0.035, 0.03), 0.06), coll=coll)
    for k, (lo, hi) in enumerate((((-40, -42, 0), (-4.5, -6.5, 15)), ((-40, -73, 0), (1.7, -44, 14)), ((-40, 1.5, 0), (-3, 40, 16)),
                                  ((112, -100, 0), (140, -30, 14)), ((112, -10, 0), (140, 50, 17)))):
        bs.slab(f"Ctx_house{k}", lo, hi, brick, coll=coll)
    import museum_props as mp
    cars = [d for d in ("vlucht_octavia", "politie_touran") if ext_props.have(d)][:1]
    pr = ext_props.Props(coll)
    for q in bays:
        if cars and rng.random() < 0.62:
            pr.put(cars[0], (q[0] + q[1]) / 2, (q[2] + q[3]) / 2, Z_BAY, q[4] + 90.0 + rng.choice((0, 180)), length=4.55)
    del mp
    sp = street_props.materials()
    for i, (x, y) in enumerate(trees + [(43.0, y) for y in (-12.0, -26.0, -60.0, -69.0)]):
        street_props.tree(f"Ctx_tree{i}", (x, y, G), rng, sp, coll)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--samples", type=int, default=64)
    ap.add_argument("--res", default="1600x900")
    ap.add_argument("--cams", default="all")
    ap.add_argument("--out", default=str(ROOT / "renders" / "stad" / "kade"))
    ap.add_argument("--export", action="store_true")
    a = ap.parse_args(argv)
    sc = st.setup(argparse.Namespace(samples=a.samples))
    out = pathlib.Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    rng = random.Random(2612)
    b, m, pr, bays, trees, posts = build(sc.collection, rng)
    assert len(bays) >= 40 and all(abs((q[2] + q[3]) / 2 - road_y((q[0] + q[1]) / 2)) > HALF + 1.5 for q in bays), "bay on the road"
    print(f"[kade] {len(b.objs)} parts, {len(bays)} bays, {len(trees)} trees, bridge {L_BR:.1f} m", flush=True)
    if a.export:
        export(b, pr, bays, trees, posts)
    cams = {"lucht": ((78.0, -92.0, 42.0), (26.0, -38.0, 0.0), 30), "rij": ((26.2, -2.0, 1.7), (25.0, -40.0, 0.8), 24),
            "brug": ((41.0, -16.0, 2.2), (64.0, -52.0, -0.2), 26), "weg": ((8.0, -34.0, 1.8), (45.0, -46.5, 1.0), 24)}
    want = [c for c in (cams if a.cams == "all" else a.cams.split(",")) if c in cams]
    if not want:
        return
    context(sc.collection, bays, trees, rng)
    nrng = np.random.default_rng(7)
    sc.render.resolution_x, sc.render.resolution_y = (int(v) for v in a.res.split("x"))
    for name in want:
        c, tgt, fl = cams[name]
        st.camera(sc, name, c, tgt, fl)
        st.render(sc, name, out, nrng, "AgX - Medium High Contrast", dict(building="kade"))


if __name__ == "__main__":
    main()
