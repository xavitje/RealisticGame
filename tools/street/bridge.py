"""Niveau 6 round 4: generator for Amsterdam canal bridges (the brick arch bridges of the Reguliersgracht type).

Import: sys.path.insert(0, "tools/street"); import bridge; bridge.build(name, line, width, water_z, coll, rng)
line = the road over the bridge (OSM), width = deck width (m), water_z = water level (local z).
What makes it Amsterdam (checked on the CC0 photos of the Reguliersgracht bridges):
  * a brick body with ONE elliptical arch over most of the canal, springing just above the water
  * a sandstone ring of wedge stones (voussoirs) around the arch on both faces, a bigger keystone, impost blocks
  * a sandstone band along the deck edge, sandstone quoins at the ends
  * a humped deck (~0.9 m), klinkers
  * a dark green cast-iron railing: posts with ball tops every ~2 m, flat top rail, dense balusters
  * everything weathered: dark wet brick near the water, algae, lime bloom, dirty stone, chipped paint, rust
All sizes in meters; nothing is perfectly regular (stones vary in width and tint, the railing leans a few mm).
"""
import math
import pathlib
import sys

import bmesh
import bpy
from mathutils import Vector

ROOT = pathlib.Path(__file__).resolve().parents[2]
for sub in ("room", "materials", "aging"):
    sys.path.insert(0, str(ROOT / "tools" / sub))
import build_shed as bs  # noqa: E402
import age  # noqa: E402

HUMP = 0.9


def materials():
    if "_bridge_mats" in bpy.app.driver_namespace:
        return bpy.app.driver_namespace["_bridge_mats"]
    brick = bs.lib("baksteen_donker", "Bridge_brick", bump_only=False, color=(1.05, 0.85, 0.80), dirt=0.8, wear=0.5)
    bs.masonry_layer(brick)
    stone = bs.lib("beton", "Bridge_stone", color=(1.05, 0.97, 0.84), dirt=0.8, wear=0.5)    # sandstone-like, grimy
    rail = bs.lib("metaal_geverfd", "Bridge_rail", color=(0.012, 0.045, 0.035), wear=0.25, rust=0.35, paint=1.0, dirt=0.3)
    deck = bs.lib("klinkers_oud", "Bridge_deck", dirt=0.7, wear=0.5)
    for m in (brick, stone, rail):
        age.wrap_material(m)
        age.set_age(m, 0.95 if m is not rail else 0.6, moss=0.35 if m is not rail else 0.0, rain=0.8, grey=0.0, fresh=0.0)
    mats = dict(brick=brick, stone=stone, rail=rail, deck=deck)
    bpy.app.driver_namespace["_bridge_mats"] = mats       # one set per Blender session, shared by all bridges
    return mats


def deck_z(x, L):
    """Deck height over the bridge: a smooth hump of HUMP m, 0 at both ends of the bridge (x = +-L/2 - 1.5)."""
    h = L / 2 + 1.5
    t = max(0.0, 1.0 - (x / h) ** 2)
    return HUMP * t ** 1.3


def top_z(x, L):
    """Deck surface: 0.35 m over the canal (room for the arch) and the hump, sloping down over the last 1.5 m to the
    street (z = 0.02) at both ends (niveau 7, Rafi: "the bridge does not reach the ground")."""
    t = min(1.0, max(0.0, (L / 2 + 1.5 - abs(x)) / 1.5))
    return 0.02 + 0.33 * t * t * (3 - 2 * t) + deck_z(x, L)


def box(bm, a, b, w, h, up=Vector((0, 0, 1))):
    """A rectangular bar from point a to b, w wide (sideways) and h high (along 'up')."""
    a, b = Vector(a), Vector(b)
    d = (b - a).normalized()
    side = d.cross(up).normalized()
    upv = side.cross(d).normalized()
    pts = []
    for p in (a, b):
        for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            pts.append(bm.verts.new(p + side * sx * w / 2 + upv * sz * h / 2))
    q = pts
    for f in ((0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)):
        bm.faces.new([q[i] for i in f])


def build(name, line, width, water_z, coll, rng):
    m = materials()
    a, b = Vector((*line[0], 0)), Vector((*line[-1], 0))
    d = b - a
    L = d.length
    d.normalize()
    n = Vector((-d.y, d.x, 0))
    mid = (a + b) / 2
    P = lambda x, s, z: mid + d * x + n * s + Vector((0, 0, z))  # noqa: E731

    # ---- brick body: profile (x, z) extruded across the width, arch cut out
    span = max(L - 1.6, 4.0)
    spring = water_z - 0.55          # the ellipse continues under water (photos): only its upper part shows
    crown = deck_z(0.0, L) + 0.35 - 0.75
    rise = crown - spring
    seg = 40
    ends = L / 2 + 1.5
    top = [(x, top_z(x, L)) for x in [ends - 2 * ends * i / 32 for i in range(33)]]
    prof = [(-ends, water_z - 0.8), (ends, water_z - 0.8)] + top
    bm = bmesh.new()
    rings = []
    for s in (-width / 2, width / 2):
        rings.append([bm.verts.new(P(x, s, z)) for x, z in prof])
    ra, rb = rings
    bm.faces.new(ra[::-1])
    bm.faces.new(rb)
    for i in range(len(ra)):
        j = (i + 1) % len(ra)
        bm.faces.new((ra[i], ra[j], rb[j], rb[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    body = bs.mesh_obj(name, bm, m["brick"], coll)
    arch = [(span / 2 * math.cos(math.pi * i / seg), spring + rise * math.sin(math.pi * i / seg)) for i in range(seg + 1)]
    cb = bmesh.new()
    cut = [(span / 2, water_z - 1.0)] + arch + [(-span / 2, water_z - 1.0)]
    ca = [cb.verts.new(P(x, -width / 2 - 1, z)) for x, z in cut]
    cc = [cb.verts.new(P(x, width / 2 + 1, z)) for x, z in cut]
    cb.faces.new(ca)
    cb.faces.new(cc[::-1])
    for i in range(len(ca)):
        j = (i + 1) % len(ca)
        cb.faces.new((ca[j], ca[i], cc[i], cc[j]))
    bmesh.ops.recalc_face_normals(cb, faces=cb.faces)
    cme = bpy.data.meshes.new(name + "_cut")
    cb.to_mesh(cme)
    cb.free()
    co = bpy.data.objects.new(name + "_cut", cme)
    coll.objects.link(co)
    mod = body.modifiers.new("Arch", "BOOLEAN")
    mod.operation, mod.object, mod.solver = "DIFFERENCE", co, "EXACT"
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(body.evaluated_get(dg))
    body.modifiers.clear()
    body.data = me
    bpy.data.objects.remove(co)
    bm = bmesh.new()
    bm.from_mesh(body.data)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    # deck faces (pointing up, above 0.3 m) get the klinkers
    bs.uv_world(bm)
    bm.to_mesh(body.data)
    bm.free()
    body.data.materials.clear()               # the boolean adds an empty slot for the cutter: start clean
    body.data.materials.append(m["brick"])
    body.data.materials.append(m["deck"])
    for p in body.data.polygons:
        p.material_index = 0
    for p in body.data.polygons:
        if p.normal.z > 0.8:        # the deck (also where it slopes down to the street)
            p.material_index = 1
    out = [body]

    # ---- sandstone: voussoirs around the arch (both faces), keystone, impost blocks, band along the deck edge
    st = bmesh.new()
    depth = 0.38
    k = int(math.pi * (span / 2 + rise) / 2 / 0.32)          # ~32 cm wide stones along the ring
    for s, proud in ((-width / 2, -0.05), (width / 2, 0.05)):
        ts = [0.0]
        while ts[-1] < 1.0:
            ts.append(min(1.0, ts[-1] + (1.0 / k) * rng.uniform(0.8, 1.2)))
        for t0, t1 in zip(ts, ts[1:]):
            key = t0 < 0.5 < t1
            dd = depth + (0.18 if key else rng.uniform(-0.03, 0.03))
            q = []
            for t in (t0, t1):
                ang = math.pi * t
                ix, iz = span / 2 * math.cos(ang), spring + rise * math.sin(ang)
                nx, nz = math.cos(ang) * rise, math.sin(ang) * span / 2       # outward normal of the ellipse
                ln = math.hypot(nx, nz)
                ox, oz = ix + nx / ln * dd, iz + nz / ln * dd
                q.append(((ix, iz), (ox, oz)))
            gap = 0.008
            vs = []
            for off in (0.0, proud):
                v =[st.verts.new(P(q[0][0][0] - gap, s + off, q[0][0][1])), st.verts.new(P(q[1][0][0] + gap, s + off, q[1][0][1])),
                     st.verts.new(P(q[1][1][0] + gap, s + off, q[1][1][1])), st.verts.new(P(q[0][1][0] - gap, s + off, q[0][1][1]))]
                vs.append(v)
            f0, f1 = vs
            st.faces.new(f0)
            st.faces.new(f1[::-1])
            for i in range(4):
                j = (i + 1) % 4
                st.faces.new((f0[i], f0[j], f1[j], f1[i]))
        # band along the deck edge: 28 cm high just under the deck top, slightly proud
        for i in range(len(top) - 1):
            (x0, z0), (x1, z1) = top[i], top[i + 1]
            box(st, P(x0, s + proud / 2, z0 - 0.14), P(x1, s + proud / 2, z1 - 0.14), abs(proud) + 0.04, 0.28)
        for sx in (-1, 1):   # impost blocks where the arch springs, and quoins at the bridge ends
            x = sx * span / 2
            box(st, P(x, s, spring - 0.05), P(x, s, spring + 0.35), 0.5, abs(proud) * 2 + 0.06, up=d)
            for q in range(3):
                z = water_z + 0.1 + q * 0.42
                if z + 0.3 > -0.05:      # quoins stay under the street where the deck meets it
                    break
                box(st, P(sx * ends, s, z), P(sx * ends, s, z + 0.3), 0.6 if q % 2 else 0.4, 0.12, up=d)
    bmesh.ops.recalc_face_normals(st, faces=st.faces)
    bs.uv_world(st)
    out.append(bs.mesh_obj(name + "_stone", st, m["stone"], coll))

    # ---- cast-iron railing on both deck edges
    rl = bmesh.new()
    for s in (-width / 2 + 0.12, width / 2 - 0.12):
        xs = [-ends + 2 * ends * i / int(2 * ends / 2.0) for i in range(int(2 * ends / 2.0) + 1)]
        for x in xs:                                            # posts with a ball on top, a few mm out of plumb
            zb = top_z(x, L)
            lean = Vector((rng.uniform(-0.01, 0.01), rng.uniform(-0.01, 0.01), 0))
            box(rl, P(x, s, zb), P(x, s, zb + 1.05) + lean, 0.075, 0.075, up=d)
            ball = bmesh.ops.create_uvsphere(rl, u_segments=10, v_segments=6, radius=0.055)
            bmesh.ops.translate(rl, vec=P(x, s, zb + 1.12) + lean, verts=ball["verts"])
        steps = 60
        for z_off, w_, h_ in ((1.0, 0.06, 0.045), (0.15, 0.04, 0.03)):
            for i in range(steps):
                x0, x1 = -ends + 2 * ends * i / steps, -ends + 2 * ends * (i + 1) / steps
                box(rl, P(x0, s, top_z(x0, L) + z_off), P(x1, s, top_z(x1, L) + z_off), w_, h_)
        nbal = int(2 * ends / 0.12)
        for i in range(nbal):                                   # balusters, 2 cm, every 12 cm
            x = -ends + 2 * ends * (i + 0.5) / nbal
            zb = top_z(x, L)
            box(rl, P(x, s, zb + 0.15), P(x, s, zb + 1.0), 0.02, 0.02, up=d)
    bs.uv_world(rl)
    out.append(bs.mesh_obj(name + "_railing", rl, m["rail"], coll))
    return out
