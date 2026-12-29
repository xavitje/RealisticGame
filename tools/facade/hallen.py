"""Bedrijfshallen (audit item 2, tile 6_-7: "kale witte dozen zonder gevel, ramen of deuren"): complete industrial halls,
all four sides, for the bedrijventerrein. Review renders first (haltypes.py), Unreal later.

What makes a Dutch hall read as real, and is modelled here:
- a prefab concrete plinth (betonplint) under the cladding, the cladding itself as real geometry: trapezoidal steel
  sheet (vertical ribs, 250 mm pitch) or sandwich panels (1 m high, a shadow groove between them);
- openings cut into the cladding (not stuck on): roller doors in steel frames, loading docks with black rubber dock
  shelters, buffers and yellow-black edges, personnel doors with canopies, window strips with mullions;
- a flat roof with an aluminium roof edge (dakrand), skylight domes and a few roof units; gutters, downpipes;
- an office block with ribbon windows and spandrel panels, an entrance canopy, the company name in letters;
- around it: a yard (asphalt, painted lines), a double-rod mesh fence with a sliding gate, a 20 ft container.
Front of every hall in the plane y = 0 facing -y, x 0..W, depth +y, like gevel.py / hal.py.
"""
import math
import random
import sys
import pathlib

import bmesh
import bpy
from mathutils import Vector

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "room"))
import build_shed as bs  # noqa: E402

BRANDS = ["VAN DER MEER LOGISTIEK", "HOLTKAMP TECHNIEK", "POLDERSTAAL", "DE GROOT METAAL", "KOELTRANSPORT ZUID",
          "BOUWCENTRUM DE POLDER", "AUTOSCHADE VERHOEF", "DRUKKERIJ ROSMALEN"]


# ---------------------------------------------------------------------------- materials


def coated(name, rgb):
    """Factory polyester-coated steel (the coloured bands, the sign boards): an even colour with a satin sheen, no
    paint-wear texture (the painted-metal preset's grain came out as blue pixel blocks on the 1.3 m bands, 08-12).
    Only what a real coated panel shows: a fine orange-peel bump, a faint streak of dirt under the roof edge."""
    m = bs.simple(name, rgb, 0.38)
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    for k, v in (("Coat Weight", 0.35), ("Coat Roughness", 0.25)):
        if k in b.inputs:
            b.inputs[k].default_value = v
    g = bs.matlib.G(nt)
    co = g.n("TexCoord").outputs["Object"]
    peel = g.noise(co, 900.0, detail=2.0)                             # orange peel, sub-millimetre
    nt.links.new(g.n("Bump", {"Strength": 0.03, "Height": peel}).outputs[0], b.inputs["Normal"])
    # long vertical run-off streaks: stretched noise, only a few % darker
    sep = g.n("SeparateXYZ", {0: co})
    st = g.n("CombineXYZ", {0: sep.outputs[0], 1: sep.outputs[1], 2: g.n("Math", {0: sep.outputs[2], 1: 0.05}, operation="MULTIPLY").outputs[0]})
    v = g.ramp(g.noise(st.outputs[0], 3.0, detail=3.0), 0.35, 0.75, 0.94, 1.0)
    nt.links.new(g.n("VectorMath", {0: rgb, "Scale": v}, operation="SCALE").outputs[0], b.inputs["Base Color"])
    return m


def mats(rng, clad_rgb, accent_rgb):
    m = dict(
        clad=bs.lib("metaal_geverfd", f"HL_clad_{rng.random():.6f}", color=clad_rgb, wear=0.08, dirt=0.35, rust=0.02),
        accent=coated(f"HL_acc_{rng.random():.6f}", accent_rgb),
        steel=bs.lib("metaal_geverfd", "HL_steel", color=(0.10, 0.11, 0.12), wear=0.25, dirt=0.4, rust=0.08),
        alu=bs.simple("HL_alu", (0.10, 0.10, 0.11), 0.55, noise=0.1, scale=20.0),   # anthracite coated: bare alu (0.55, metal 0.9) and even grey 0.37 drew the sunlit copings as a white outline in Unreal (09-12)
        door=bs.lib("metaal_geverfd", f"HL_door_{rng.random():.6f}", color=rng.choice(((0.62, 0.62, 0.60), (0.22, 0.24, 0.26),
                                                                                     (0.12, 0.22, 0.38))),
                    wear=0.3, dirt=0.45, rust=0.05),
        plinth=bs.lib("beton", "HL_plint", color=(0.52, 0.51, 0.48), dirt=0.55, wear=0.3),
        rubber=bs.simple("HL_rubber", (0.025, 0.025, 0.025), 0.85, noise=0.3, scale=6.0),
        yellow=bpy.data.materials.get("HL_yellow") or bs.simple("HL_yellow", (0.85, 0.62, 0.04), 0.5, noise=0.3, scale=8.0),
        glass=bs.shadow_transparent(bs.lib("glas", "HL_glass", dirt=0.25, wear=0.2)),
        room=bs.simple("HL_room", (0.05, 0.05, 0.05), 0.9, noise=0.5, scale=1.5),
        roof=bs.lib("bitumen", "HL_roof", dirt=0.5, wear=0.2),
        dome=bs.simple("HL_dome", (0.80, 0.82, 0.80), 0.25, noise=0.1),
        letters=bs.simple(f"HL_letters_{rng.random():.6f}", accent_rgb, 0.4),
        white=bs.simple("HL_white", (0.80, 0.80, 0.78), 0.5, noise=0.1),
    )
    return m


# ---------------------------------------------------------------------------- geometry helpers


def _trap(t, pitch, depth):
    """Trapezoidal sheet profile: offset (m, outward) at t along the ribbed axis. Back 45 %, slope 10 %, crest 35 %."""
    f = (t / pitch) % 1.0
    if f < 0.45:
        return 0.0
    if f < 0.55:
        return depth * (f - 0.45) / 0.10
    if f < 0.90:
        return depth
    return depth * (1.0 - (f - 0.90) / 0.10)


def _trap_knots(a, b, pitch):
    out = {a, b}
    k = math.floor(a / pitch)
    while k * pitch <= b:
        for f in (0.45, 0.55, 0.90, 1.0):
            t = (k + f) * pitch if f < 1.0 else (k + 1) * pitch
            if a < t < b:
                out.add(t)
        k += 1
    return sorted(out)


def _sandwich(t, pitch, depth):
    """Sandwich panels: flat face with a 25 mm V-groove at every joint."""
    f = (t / pitch) % 1.0
    g = 0.025 / pitch
    if f < g:
        return depth * (1.0 - 0.6 * (1.0 - f / g))
    if f > 1.0 - g:
        return depth * (1.0 - 0.6 * (f - (1.0 - g)) / g)
    return depth


def _sandwich_knots(a, b, pitch):
    out = {a, b}
    g = 0.025
    k = math.floor(a / pitch)
    while k * pitch <= b + pitch:
        for t in (k * pitch, k * pitch + g, (k + 1) * pitch - g):
            if a < t < b:
                out.add(t)
        k += 1
    return sorted(out)


def _golf(t, pitch, depth):
    """Corrugated sheet (golfplaat, steel or fibre cement): a sine wave, 177 mm pitch on the old halls."""
    return depth * 0.5 * (1.0 - math.cos(2.0 * math.pi * t / pitch))


def _golf_knots(a, b, pitch):
    out = {a, b}
    k = math.floor(a / pitch * 6)
    while k * pitch / 6 <= b:
        if a < k * pitch / 6 < b:
            out.add(k * pitch / 6)
        k += 1
    return sorted(out)


PROFILES = dict(trap=(_trap, _trap_knots, 0.25, 0.035), sandwich=(_sandwich, _sandwich_knots, 1.0, 0.03),
                golf=(_golf, _golf_knots, 0.177, 0.045))


def clad_wall(name, p0, p1, z0, z1, mat, coll, kind="trap", openings=(), pitch=None):
    """A clad wall along p0 -> p1 (xy), outward normal to the right of the direction (front wall p0=(0,0), p1=(W,0)
    faces -y). kind 'trap': vertical trapezoid ribs; 'sandwich': horizontal panels. openings: (u0, u1, zo0, zo1)
    rectangles cut out of the cladding (u along the wall from p0)."""
    p0, p1 = Vector((*p0, 0.0)), Vector((*p1, 0.0))
    L = (p1 - p0).length
    d = (p1 - p0).normalized()
    n = Vector((d.y, -d.x, 0.0))
    prof, knots, pitch0, depth = PROFILES[kind]
    pitch = pitch or pitch0
    vertical = kind != "sandwich"           # ribs run up the wall (trap, golf); sandwich panels lie horizontal
    us = sorted({0.0, L} | {max(0.0, min(L, v)) for o in openings for v in o[:2]})
    zs = sorted({z0, z1} | {max(z0, min(z1, v)) for o in openings for v in o[2:]})
    bm = bmesh.new()
    for i in range(len(us) - 1):
        for j in range(len(zs) - 1):
            ua, ub, za, zb = us[i], us[i + 1], zs[j], zs[j + 1]
            if ub - ua < 1e-4 or zb - za < 1e-4:
                continue
            um, zm = (ua + ub) / 2, (za + zb) / 2
            if any(o[0] <= um <= o[1] and o[2] <= zm <= o[3] for o in openings):
                continue
            if vertical:
                uk, zk = knots(ua, ub, pitch), [za, zb]
            else:
                uk, zk = [ua, ub], knots(za, zb, pitch)
            grid = [[bm.verts.new(p0 + d * u + Vector((0, 0, z)) + n * prof(u if vertical else z, pitch, depth))
                     for z in zk] for u in uk]
            for a in range(len(uk) - 1):
                for b in range(len(zk) - 1):
                    bm.faces.new((grid[a][b], grid[a + 1][b], grid[a + 1][b + 1], grid[a][b + 1]))
    bm.normal_update()
    bs.uv_world(bm)
    o = bs.mesh_obj(name, bm, mat, coll)
    # the rib flanks shaded only RIB_SHADE of their real tilt: 35-45 mm ribs every 18-25 cm are sub-pixel from ~40 m,
    # and full-contrast flanks drew as big moire waves (zebra stripes) on the halls in Unreal (09-12)
    me = o.data
    me.normals_split_custom_set([(n * (1.0 - RIB_SHADE) + p.normal * RIB_SHADE).normalized() for p in me.polygons for _ in range(p.loop_total)])
    return o


RIB_SHADE = 0.35


def wall_box(name, p0, p1, u0, u1, z0, z1, off0, off1, mat, coll):
    """A box on a wall: u0..u1 along it, z0..z1, off0..off1 outward from the wall plane."""
    p0, p1 = Vector((*p0, 0.0)), Vector((*p1, 0.0))
    d = (p1 - p0).normalized()
    n = Vector((d.y, -d.x, 0.0))
    bm = bmesh.new()
    vs = [bm.verts.new(p0 + d * u + n * o + Vector((0, 0, z))) for u in (u0, u1) for o in (off0, off1) for z in (z0, z1)]
    for f in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)):
        bm.faces.new([vs[i] for i in f])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bs.uv_world(bm)
    return bs.mesh_obj(name, bm, mat, coll)


def boxes(name, rects, mat, coll):
    """Many axis-aligned boxes in one mesh (fence wires, slats)."""
    bm = bmesh.new()
    for lo, hi in rects:
        g = bmesh.ops.create_cube(bm, size=1.0)["verts"]
        bmesh.ops.scale(bm, vec=[h - l for l, h in zip(lo, hi)], verts=g)
        bmesh.ops.translate(bm, vec=[(h + l) / 2 for l, h in zip(lo, hi)], verts=g)
    bm.normal_update()
    bs.uv_world(bm)
    return bs.mesh_obj(name, bm, mat, coll)


def letters(name, text, loc, size, mat, coll, rot_z=0.0, depth=0.06):
    """Company name in raised letters (Blender's own font), face toward -y."""
    cu = bpy.data.curves.new(name, "FONT")
    cu.body, cu.size, cu.extrude, cu.align_x = text, size, depth / 2, "CENTER"
    o = bpy.data.objects.new(name, cu)
    o.location = loc
    o.rotation_euler = (math.radians(90), 0.0, rot_z)
    cu.materials.append(mat)
    coll.objects.link(o)
    return o


# ---------------------------------------------------------------------------- hall parts


def roller_door(tag, wall, u, w, h, m, coll):
    """Roller door in a cut opening: slatted curtain set back 0.12 m, steel frame, roller box inside the top."""
    p0, p1 = wall
    out = [wall_box(f"{tag}_rd_l", p0, p1, u - 0.12, u, 0.0, h + 0.12, -0.02, 0.06, m["steel"], coll),
           wall_box(f"{tag}_rd_r", p0, p1, u + w, u + w + 0.12, 0.0, h + 0.12, -0.02, 0.06, m["steel"], coll),
           wall_box(f"{tag}_rd_t", p0, p1, u - 0.12, u + w + 0.12, h, h + 0.12, -0.02, 0.06, m["steel"], coll)]
    n = int(h / 0.12)
    p0v, p1v = Vector((*p0, 0)), Vector((*p1, 0))
    d = (p1v - p0v).normalized()
    nv = Vector((d.y, -d.x, 0))
    bm = bmesh.new()
    for j in range(n):       # slats: each one a shallow box, a dark joint between
        z0, z1 = j * h / n + 0.006, (j + 1) * h / n
        o = -0.12 + 0.008 * (j % 2)
        vs = [bm.verts.new(p0v + d * uu + nv * oo + Vector((0, 0, zz)))
              for uu in (u, u + w) for oo in (o - 0.02, o) for zz in (z0, z1)]
        for f in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)):
            bm.faces.new([vs[i] for i in f])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bs.uv_world(bm)
    out.append(bs.mesh_obj(f"{tag}_rd_slats", bm, m["door"], coll))
    out.append(wall_box(f"{tag}_rd_back", p0, p1, u, u + w, 0.0, h, -0.40, -0.35, m["room"], coll))
    for k, uu in enumerate((u - 0.6, u + w + 0.4)):       # yellow bump posts
        out.append(wall_box(f"{tag}_rd_post{k}", p0, p1, uu, uu + 0.2, 0.0, 1.1, 0.35, 0.55, m["yellow"], coll))
    return out


def dock(tag, wall, u, m, coll):
    """Loading dock: door 3.0 x 3.0 m with its sill at 1.2 m (truck bed), black rubber shelter round it, two buffers,
    a yellow-black edge on the concrete dock face."""
    p0, p1 = wall
    w, z0, h = 3.0, 1.2, 3.0
    out = roller_door(f"{tag}_d", (p0, p1), u, w, h, m, coll)[:-2]
    for o in out:     # the roller door sits at dock height
        o.location.z += z0
    out.append(wall_box(f"{tag}_face", p0, p1, u - 0.3, u + w + 0.3, 0.0, z0, -0.05, 0.35, m["plinth"], coll))
    out.append(wall_box(f"{tag}_lip", p0, p1, u + 0.2, u + w - 0.2, z0 - 0.08, z0, 0.35, 0.65, m["steel"], coll))
    # shelter: two side curtains and a top curtain of black rubber, 0.6 m out
    out.append(wall_box(f"{tag}_sh_l", p0, p1, u - 0.45, u - 0.05, z0 - 0.1, z0 + h + 0.5, 0.06, 0.66, m["rubber"], coll))
    out.append(wall_box(f"{tag}_sh_r", p0, p1, u + w + 0.05, u + w + 0.45, z0 - 0.1, z0 + h + 0.5, 0.06, 0.66, m["rubber"], coll))
    out.append(wall_box(f"{tag}_sh_t", p0, p1, u - 0.45, u + w + 0.45, z0 + h, z0 + h + 0.6, 0.06, 0.66, m["rubber"], coll))
    for k, uu in enumerate((u + 0.05, u + w - 0.30)):
        out.append(wall_box(f"{tag}_buf{k}", p0, p1, uu, uu + 0.25, z0 - 0.55, z0 - 0.05, 0.35, 0.47, m["rubber"], coll))
    for k in range(int((w + 0.6) / 0.3)):               # hazard stripes on the dock edge
        mat = m["yellow"] if k % 2 == 0 else m["rubber"]
        uu = u - 0.3 + k * 0.3
        out.append(wall_box(f"{tag}_haz{k}", p0, p1, uu, uu + 0.3, z0 - 0.12, z0, 0.35, 0.36, mat, coll))
    out.append(wall_box(f"{tag}_lamp", p0, p1, u + w + 0.6, u + w + 0.75, z0 + h + 0.2, z0 + h + 0.35, 0.0, 0.8, m["steel"], coll))
    return out


def pdoor(tag, wall, u, m, coll, canopy=True):
    p0, p1 = wall
    out = [wall_box(f"{tag}_pf", p0, p1, u - 0.06, u + 1.06, 0.0, 2.21, -0.02, 0.05, m["steel"], coll),
           wall_box(f"{tag}_pd", p0, p1, u, u + 1.0, 0.0, 2.15, -0.06, -0.03, m["door"], coll),
           wall_box(f"{tag}_ph", p0, p1, u + 0.82, u + 0.92, 1.0, 1.04, -0.03, 0.03, m["alu"], coll),
           wall_box(f"{tag}_ps", p0, p1, u - 0.3, u + 1.3, -0.02, 0.15, 0.0, 1.0, m["plinth"], coll)]
    if canopy:
        out.append(wall_box(f"{tag}_pc", p0, p1, u - 0.4, u + 1.4, 2.55, 2.65, 0.0, 1.1, m["alu"], coll))
    return out


def window_strip(tag, wall, u0, u1, z0, z1, m, coll, mull=1.5):
    """A strip of windows in a cut opening: glass with a dark room behind, aluminium mullions, sill and head."""
    p0, p1 = wall
    out = [wall_box(f"{tag}_g", p0, p1, u0, u1, z0, z1, -0.08, -0.07, m["glass"], coll),
           wall_box(f"{tag}_r", p0, p1, u0, u1, z0, z1, -0.6, -0.55, m["room"], coll),
           wall_box(f"{tag}_sill", p0, p1, u0 - 0.03, u1 + 0.03, z0 - 0.05, z0, -0.08, 0.06, m["alu"], coll),
           wall_box(f"{tag}_head", p0, p1, u0, u1, z1 - 0.04, z1, -0.08, 0.0, m["alu"], coll)]
    n = max(1, round((u1 - u0) / mull))
    mul = [(u0 + (u1 - u0) * k / n) for k in range(n + 1)]
    for k, uu in enumerate(mul):
        out.append(wall_box(f"{tag}_m{k}", p0, p1, uu - 0.03, uu + 0.03, z0, z1, -0.09, -0.02, m["alu"], coll))
    return out


def roof(tag, W, D, H, m, coll, rng, domes=True):
    out = [bs.slab(f"{tag}_roof", (0.0, 0.0, H - 0.3), (W, D, H), m["roof"], coll=coll)]
    e = 0.06
    for k, (lo, hi) in enumerate((((-e, -e, H - 0.35), (W + e, 0.0, H + 0.25)), ((-e, D, H - 0.35), (W + e, D + e, H + 0.25)),
                                  ((-e, 0, H - 0.35), (0.0, D, H + 0.25)), ((W, 0, H - 0.35), (W + e, D, H + 0.25)))):
        out.append(bs.slab(f"{tag}_edge{k}", lo, hi, m["alu"], coll=coll))     # dakrand
    if domes:      # skylight domes in a grid, a few roof units
        for i in range(int(W // 12)):
            for j in range(int(D // 14)):
                x, y = 6 + i * 12, 7 + j * 14
                out.append(bs.slab(f"{tag}_dk{i}_{j}", (x - 0.75, y - 0.75, H), (x + 0.75, y + 0.75, H + 0.3), m["alu"], coll=coll))
                d = bpy.data.meshes.new(f"{tag}_dome{i}_{j}")
                bm = bmesh.new()
                bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=6, radius=0.7)
                bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < -0.01], context="VERTS")
                bmesh.ops.scale(bm, vec=(1, 1, 0.45), verts=bm.verts)
                bmesh.ops.translate(bm, vec=(x, y, H + 0.3), verts=bm.verts)
                bm.to_mesh(d)
                bm.free()
                d.materials.append(m["dome"])
                o = bpy.data.objects.new(d.name, d)
                coll.objects.link(o)
                out.append(o)
        for k in range(rng.randint(2, 4)):
            x, y = rng.uniform(4, W - 6), rng.uniform(4, D - 6)
            out.append(bs.slab(f"{tag}_unit{k}", (x, y, H), (x + 2.4, y + 1.3, H + 1.5), m["white"], coll=coll))
    return out


def downpipes(tag, wall, us, H, m, coll):
    p0, p1 = wall
    out = []
    for k, u in enumerate(us):
        out.append(wall_box(f"{tag}_dp{k}", p0, p1, u, u + 0.10, 0.05, H - 0.3, 0.04, 0.14, m["alu"], coll))
    return out


def plinth_walls(tag, W, D, z, m, coll):
    return [bs.slab(f"{tag}_pl{k}", lo, hi, m["plinth"], coll=coll) for k, (lo, hi) in enumerate((
        ((-0.05, -0.05, 0.0), (W + 0.05, 0.12, z)), ((-0.05, D - 0.12, 0.0), (W + 0.05, D + 0.05, z)),
        ((-0.05, 0.0, 0.0), (0.12, D, z)), ((W - 0.12, 0.0, 0.0), (W + 0.05, D, z))))]


def corner_trims(tag, W, D, z0, H, m, coll):
    t = 0.09
    return [bs.slab(f"{tag}_ct{k}", (x - t, y - t, z0), (x + t, y + t, H - 0.3), m["clad"], coll=coll)
            for k, (x, y) in enumerate(((0, 0), (W, 0), (0, D), (W, D)))]


# ---------------------------------------------------------------------------- hall types


def distributiehal(x0, rng, coll, W=72.0, D=48.0, H=11.5):
    """A distribution hall: grey trapezoidal cladding with an accent band at the top, five loading docks and two
    roller doors on the front, a two-storey office block with ribbon windows at the left corner, name on the hall."""
    tag = f"DC{x0:.0f}"
    m = mats(rng, (0.42, 0.44, 0.46), (0.05, 0.25, 0.55))
    out = []
    PZ = 0.6           # plinth height
    OW, OD, OH = 16.0, 10.0, 7.6     # office block in front of the hall's left end
    front = ((x0, 0.0), (x0 + W, 0.0))
    ops, doors, dk = [], [], []
    u = OW + 3.0
    for k in range(5):
        dk.append(u)
        ops.append((u, u + 3.0, 1.2, 4.2))
        u += 4.6
    for k in range(2):
        u += 1.5
        doors.append(u)
        ops.append((u, u + 4.5, 0.0, 5.0))
        u += 6.5
    ops.append((W - 4.0, W - 3.0, 0.0, 2.21))
    out.append(clad_wall(f"{tag}_front", *front, PZ, H - 1.6, m["clad"], coll, "trap", [o for o in ops]))
    out.append(clad_wall(f"{tag}_frontband", *front, H - 1.6, H - 0.3, m["accent"], coll, "trap"))
    for k, uu in enumerate(dk):
        out += dock(f"{tag}_dk{k}", front, uu, m, coll)
    for k, uu in enumerate(doors):
        out += roller_door(f"{tag}_rd{k}", front, uu, 4.5, 5.0, m, coll)
    out += pdoor(f"{tag}_pd", front, W - 4.0, m, coll)
    # sides and back: cladding with a high window strip on the right side, a roller door and a personnel door at the back
    right = ((x0 + W, 0.0), (x0 + W, D))
    rops = [(6.0, D - 6.0, H - 3.4, H - 2.4)]
    out.append(clad_wall(f"{tag}_right", *right, PZ, H - 1.6, m["clad"], coll, "trap", rops))
    out.append(clad_wall(f"{tag}_rightband", *right, H - 1.6, H - 0.3, m["accent"], coll, "trap"))
    out += window_strip(f"{tag}_rw", right, 6.0, D - 6.0, H - 3.4, H - 2.4, m, coll, mull=2.0)
    back = ((x0 + W, D), (x0, D))
    bops = [(10.0, 14.5, 0.0, 5.0), (20.0, 21.0, 0.0, 2.21)]
    out.append(clad_wall(f"{tag}_back", *back, PZ, H - 1.6, m["clad"], coll, "trap", bops))
    out.append(clad_wall(f"{tag}_backband", *back, H - 1.6, H - 0.3, m["accent"], coll, "trap"))
    out += roller_door(f"{tag}_brd", back, 10.0, 4.5, 5.0, m, coll)
    out += pdoor(f"{tag}_bpd", back, 20.0, m, coll)
    left = ((x0, D), (x0, 0.0))
    out.append(clad_wall(f"{tag}_left", *left, PZ, H - 1.6, m["clad"], coll, "trap"))
    out.append(clad_wall(f"{tag}_leftband", *left, H - 1.6, H - 0.3, m["accent"], coll, "trap"))
    at_origin = plinth_walls(tag, W, D, PZ, m, coll) + roof(tag, W, D, H, m, coll, rng) + corner_trims(tag, W, D, PZ, H, m, coll)
    for o in at_origin:
        o.location.x += x0
    out += at_origin
    out += downpipes(f"{tag}_f", front, [0.3 + OW, W - 0.5], H, m, coll)
    out += downpipes(f"{tag}_b", back, [0.4, W / 2, W - 0.5], H, m, coll)
    # office block (in front of the hall's left end): sandwich panels, two ribbon windows, entrance with canopy
    oy0 = -OD
    of = ((x0, oy0), (x0 + OW, oy0))
    ofops = [(0.8, OW - 0.8, 1.0, 2.7), (0.8, OW - 0.8, 4.4, 6.1), (OW - 4.4, OW - 2.2, 0.0, 2.6)]
    out.append(clad_wall(f"{tag}_of_front", *of, 0.3, OH, m["white"], coll, "sandwich", ofops))
    out += window_strip(f"{tag}_of_w1", of, 0.8, OW - 4.8, 1.0, 2.7, m, coll)
    out += window_strip(f"{tag}_of_w1b", of, OW - 2.0, OW - 0.8, 1.0, 2.7, m, coll)
    out += window_strip(f"{tag}_of_w2", of, 0.8, OW - 0.8, 4.4, 6.1, m, coll)
    out += window_strip(f"{tag}_of_door", of, OW - 4.4, OW - 2.2, 0.0, 2.6, m, coll, mull=1.1)
    out.append(wall_box(f"{tag}_of_canopy", *of, OW - 5.0, OW - 1.6, 2.9, 3.05, 0.0, 2.2, m["alu"], coll))
    ofr = ((x0 + OW, oy0), (x0 + OW, 0.0))
    out.append(clad_wall(f"{tag}_of_right", *ofr, 0.3, OH, m["white"], coll, "sandwich", [(1.0, OD - 1.0, 4.4, 6.1)]))
    out += window_strip(f"{tag}_of_rw", ofr, 1.0, OD - 1.0, 4.4, 6.1, m, coll)
    ofl = ((x0, 0.0), (x0, oy0))
    out.append(clad_wall(f"{tag}_of_left", *ofl, 0.3, OH, m["white"], coll, "sandwich", [(1.0, OD - 1.0, 4.4, 6.1)]))
    out += window_strip(f"{tag}_of_lw", ofl, 1.0, OD - 1.0, 4.4, 6.1, m, coll)
    out.append(bs.slab(f"{tag}_of_roof", (x0, oy0, OH - 0.3), (x0 + OW, 0.0, OH), m["roof"], coll=coll))
    for k, (lo, hi) in enumerate((((x0 - 0.05, oy0 - 0.05, OH - 0.4), (x0 + OW + 0.05, oy0, OH + 0.2)),
                                  ((x0 + OW, oy0, OH - 0.4), (x0 + OW + 0.05, 0.0, OH + 0.2)),
                                  ((x0 - 0.05, oy0, OH - 0.4), (x0, 0.0, OH + 0.2)))):
        out.append(bs.slab(f"{tag}_of_edge{k}", lo, hi, m["alu"], coll=coll))
    out.append(bs.slab(f"{tag}_of_plint", (x0 - 0.03, oy0 - 0.03, 0.0), (x0 + OW + 0.03, 0.0, 0.3), m["plinth"], coll=coll))
    brand = rng.choice(BRANDS[:2])
    out.append(letters(f"{tag}_name", brand, (x0 + OW + (W - OW) / 2, -0.12, H - 1.35), 1.05, m["white"], coll))
    short = " ".join(brand.split()[:-1]) if len(brand) > 14 else brand      # VAN DER MEER on the office
    out.append(letters(f"{tag}_ofname", short, (x0 + OW / 2, oy0 - 0.08, OH - 1.15), 0.7, m["letters"], coll))
    return out, W, H, brand


def bedrijfsunits(x0, rng, coll, n=6, UW=10.0, D=22.0, H=7.2):
    """A bedrijfsverzamelgebouw: a row of small units, each with its roller door, personnel door, window and unit
    number; horizontal sandwich panels with a coloured band, a mezzanine window strip above every door."""
    tag = f"BU{x0:.0f}"
    m = mats(rng, (0.70, 0.71, 0.70), rng.choice(((0.62, 0.10, 0.06), (0.08, 0.30, 0.20), (0.10, 0.18, 0.40))))
    W = n * UW
    PZ = 0.5
    front = ((x0, 0.0), (x0 + W, 0.0))
    ops = []
    for k in range(n):
        u = k * UW
        ops += [(u + 1.2, u + 5.2, 0.0, 4.2), (u + 6.3, u + 7.3, 0.0, 2.21), (u + 7.8, u + 9.4, 1.0, 2.3), (u + 1.2, u + 9.4, 5.0, 6.0)]
    out = [clad_wall(f"{tag}_front", *front, PZ, H - 0.9, m["clad"], coll, "sandwich", ops),
           clad_wall(f"{tag}_band", *front, H - 0.9, H - 0.25, m["accent"], coll, "sandwich", pitch=0.65)]
    for k in range(n):
        u = k * UW
        out += roller_door(f"{tag}_u{k}", front, u + 1.2, 4.0, 4.2, m, coll)
        out += pdoor(f"{tag}_p{k}", front, u + 6.3, m, coll, canopy=False)
        out += window_strip(f"{tag}_w{k}", front, u + 7.8, u + 9.4, 1.0, 2.3, m, coll, mull=0.8)
        out += window_strip(f"{tag}_m{k}", front, u + 1.2, u + 9.4, 5.0, 6.0, m, coll, mull=1.4)
        out.append(letters(f"{tag}_nr{k}", f"{k + 1:02d}", (x0 + u + 6.8, -0.05, 2.55), 0.32, m["letters"], coll))
        if k < n - 1:   # unit partitions show as a vertical trim
            out.append(wall_box(f"{tag}_sep{k}", *front, u + UW - 0.05, u + UW + 0.05, PZ, H - 0.25, -0.01, 0.05, m["accent"], coll))
        if rng.random() < 0.6:   # a small name board per tenant
            out.append(wall_box(f"{tag}_bord{k}", *front, u + 6.1, u + 9.6, 3.0, 3.6, 0.0, 0.04, m["white"], coll))
            out.append(letters(f"{tag}_bn{k}", rng.choice(BRANDS[2:]).split()[0], (x0 + u + 7.85, -0.06, 3.15), 0.32,
                               m["steel"], coll))
    for k, (a, b) in enumerate((((x0 + W, 0.0), (x0 + W, D)), ((x0 + W, D), (x0, D)), ((x0, D), (x0, 0.0)))):
        side_ops = [(4.0, D - 4.0, 2.0, 3.2)] if k != 1 else [(UW * i + 2.0, UW * i + 6.0, 0.0, 3.6) for i in range(n)]
        out.append(clad_wall(f"{tag}_s{k}", a, b, PZ, H - 0.9, m["clad"], coll, "sandwich", side_ops))
        out.append(clad_wall(f"{tag}_sb{k}", a, b, H - 0.9, H - 0.25, m["accent"], coll, "sandwich", pitch=0.65))
        if k == 1:
            for i in range(n):
                out += roller_door(f"{tag}_bk{i}", (a, b), UW * i + 2.0, 4.0, 3.6, m, coll)[:-2]
        else:
            out += window_strip(f"{tag}_sw{k}", (a, b), 4.0, D - 4.0, 2.0, 3.2, m, coll)
    pl = plinth_walls(tag, W, D, PZ, m, coll)
    for o in pl:
        o.location.x += x0
    out += pl
    r = roof(tag, W, D, H, m, coll, rng, domes=True)
    for o in r:
        o.location.x += x0
    out += r
    out += downpipes(f"{tag}_f", front, [0.3] + [k * UW + UW - 0.25 for k in range(n)], H, m, coll)
    return out, W, H, None


def groothandel(x0, rng, coll, W=50.0, D=40.0, H=9.0):
    """A wholesaler / builders' merchant: brick plinth wall up to 2.4 m, dark ribbed cladding above, a glazed entrance
    bay with a canopy and a large name sign, a delivery dock and door at the side."""
    tag = f"GH{x0:.0f}"
    m = mats(rng, (0.14, 0.15, 0.16), (0.85, 0.42, 0.05))
    brick = bs.lib("baksteen_donker", "HL_brick", dirt=0.4, wear=0.2)
    out = []
    BZ = 2.4
    front = ((x0, 0.0), (x0 + W, 0.0))
    g0, g1 = W * 0.35, W * 0.35 + 14.0
    out.append(clad_wall(f"{tag}_front", *front, BZ, H - 0.3, m["clad"], coll, "trap", [(g0, g1, BZ, 5.0)]))
    bw = [(0.0, g0), (g1, W)]
    for k, (a, b) in enumerate(bw):
        out.append(wall_box(f"{tag}_brick{k}", *front, a, b, 0.0, BZ, -0.02, 0.1, brick, coll))
        out.append(wall_box(f"{tag}_cope{k}", *front, a, b, BZ - 0.06, BZ, 0.1, 0.16, m["alu"], coll))
    out += window_strip(f"{tag}_glas", front, g0, g1, 0.0, 5.0, m, coll, mull=1.75)
    out.append(wall_box(f"{tag}_luifel", *front, g0 - 1.5, g1 + 1.5, 5.2, 5.5, 0.0, 3.2, m["accent"], coll))
    for k, uu in enumerate((g0 - 1.2, g1 + 1.0)):
        out.append(wall_box(f"{tag}_col{k}", *front, uu, uu + 0.2, 0.0, 5.2, 2.8, 3.0, m["steel"], coll))
    out.append(wall_box(f"{tag}_signbg", *front, g0 - 2.0, g1 + 2.0, 6.0, 8.2, 0.0, 0.12, m["accent"], coll))
    brand = BRANDS[5]
    out.append(letters(f"{tag}_name", brand, (x0 + (g0 + g1) / 2, -0.2, 6.65), 1.0, m["steel"], coll))
    out += window_strip(f"{tag}_fw", front, 3.0, g0 - 3.0, 6.0, 7.2, m, coll, mull=2.0)
    for k, (a, b) in enumerate((((x0 + W, 0.0), (x0 + W, D)), ((x0 + W, D), (x0, D)), ((x0, D), (x0, 0.0)))):
        ops = [(8.0, 11.0, 1.2, 4.2), (16.0, 20.5, 0.0, 5.0)] if k == 0 else []
        out.append(clad_wall(f"{tag}_s{k}", a, b, BZ, H - 0.3, m["clad"], coll, "trap",
                             [(o[0], o[1], max(BZ, o[2]), o[3]) for o in ops]))
        L = (Vector((*b, 0)) - Vector((*a, 0))).length
        cuts = sorted([(o[0], o[1]) for o in ops])
        edges = [0.0] + [v for c in cuts for v in c] + [L]
        for j in range(0, len(edges), 2):
            if edges[j + 1] - edges[j] > 0.05:
                out.append(wall_box(f"{tag}_sbr{k}_{j}", a, b, edges[j], edges[j + 1], 0.0, BZ, -0.02, 0.1, brick, coll))
        if k == 0:
            out += dock(f"{tag}_dock", (a, b), 8.0, m, coll)
            out += roller_door(f"{tag}_srd", (a, b), 16.0, 4.5, 5.0, m, coll)
    r = roof(tag, W, D, H, m, coll, rng)
    for o in r:
        o.location.x += x0
    out += r
    out += downpipes(f"{tag}_f", front, [0.3, W - 0.4], H, m, coll)
    return out, W, H, brand


# ---------------------------------------------------------------------------- the yard around a hall


def yard(tag, x0, x1, y0, y1, coll, rng, gate_x=None):
    """Asphalt yard with painted bay lines, a double-rod mesh fence (anthracite, 2.0 m) along the street side with a
    sliding gate."""
    asph = bs.lib("asfalt", "HL_yard", dirt=0.45, wear=0.4)
    paint = bs.simple("HL_paint", (0.85, 0.85, 0.82), 0.6, noise=0.4, scale=4.0)
    fence = bs.simple("HL_fence", (0.06, 0.07, 0.07), 0.45, metallic=0.5, noise=0.2)
    out = [bs.slab(f"{tag}_yard", (x0, y0, -0.03), (x1, y1, 0.0), asph, coll=coll)]
    lines = [((x, y0 + 2.0, 0.0), (x + 0.12, y0 + 7.0, 0.004)) for x in [x0 + 3 + 2.6 * k for k in range(int((x1 - x0 - 6) / 2.6))]
             if rng.random() < 0.9]
    out.append(boxes(f"{tag}_lines", lines, paint, coll))
    fy = y0 + 0.3
    gx = gate_x if gate_x is not None else (x0 + x1) / 2
    rods, rails = [], []
    x = x0
    while x < x1 - 0.1:
        if not (gx - 4.0 < x < gx + 4.0):
            b = min(x1, x + 2.5)
            rods.append(((x - 0.03, fy - 0.03, 0.0), (x + 0.03, fy + 0.03, 2.05)))     # post
            xx = x + 0.05
            while xx < b - 0.05:
                rods.append(((xx, fy - 0.003, 0.05), (xx + 0.006, fy + 0.003, 2.0)))
                xx += 0.05
            for z in (0.1, 0.7, 1.35, 1.95):     # double horizontal wires
                rails.append(((x, fy - 0.01, z), (b, fy - 0.004, z + 0.008)))
                rails.append(((x, fy + 0.004, z), (b, fy + 0.01, z + 0.008)))
        x += 2.5
    out.append(boxes(f"{tag}_fence_v", rods, fence, coll))
    out.append(boxes(f"{tag}_fence_h", rails, fence, coll))
    # sliding gate, pushed half open: a framed panel with vertical bars on a rail
    g = [((gx - 4.0 + 2.5, fy - 0.5, 0.05), (gx + 4.0 + 2.5, fy - 0.42, 0.13)), ((gx - 4.0 + 2.5, fy - 0.5, 1.9), (gx + 4.0 + 2.5, fy - 0.42, 1.98))]
    g += [((gx - 4.0 + 2.5 + k * 0.12, fy - 0.48, 0.13), (gx - 4.0 + 2.5 + k * 0.12 + 0.025, fy - 0.44, 1.9)) for k in range(67)]
    out.append(boxes(f"{tag}_gate", g, fence, coll))
    return out


def container(tag, loc, rng, coll, yaw=0.0):
    """A 20 ft ISO container: corrugated (trapezoid) steel walls, the door end with four locking bars."""
    col = rng.choice(((0.55, 0.12, 0.06), (0.05, 0.22, 0.42), (0.10, 0.30, 0.18), (0.62, 0.45, 0.10), (0.35, 0.36, 0.37)))
    m = bs.lib("metaal_geverfd", f"{tag}_cm", color=col, wear=0.35, dirt=0.5, rust=0.35)
    steel = bs.lib("metaal_geverfd", f"{tag}_cs", color=(0.12, 0.12, 0.12), wear=0.4, dirt=0.5, rust=0.4)
    L, W, H = 6.06, 2.44, 2.59
    out = []
    for k, (a, b) in enumerate((((0, 0), (L, 0)), ((L, W), (0, W)), ((0, W), (0, 0)))):
        out.append(clad_wall(f"{tag}_w{k}", a, b, 0.1, H - 0.1, m, coll, "trap", pitch=0.28))
    out.append(bs.slab(f"{tag}_door", (L - 0.02, 0.02, 0.1), (L + 0.02, W - 0.02, H - 0.1), m, coll=coll))
    out.append(boxes(f"{tag}_bars", [((L + 0.02, y, 0.15), (L + 0.06, y + 0.04, H - 0.15)) for y in (0.35, 0.75, 1.65, 2.05)], steel, coll))
    out.append(bs.slab(f"{tag}_roof", (0.0, 0.0, H - 0.1), (L, W, H), m, coll=coll))
    out.append(boxes(f"{tag}_frame", [((0, 0, 0), (L, 0.12, 0.12)), ((0, W - 0.12, 0), (L, W, 0.12)),
                                      ((0, 0, H - 0.12), (L, 0.12, H)), ((0, W - 0.12, H - 0.12), (L, W, H)),
                                      ((0, 0, 0), (0.15, 0.15, H)), ((L - 0.15, 0, 0), (L, 0.15, H)),
                                      ((0, W - 0.15, 0), (0.15, W, H)), ((L - 0.15, W - 0.15, 0), (L, W, H))], steel, coll))
    piv = bpy.data.objects.new(f"{tag}_piv", None)
    coll.objects.link(piv)
    for o in out:
        o.parent = piv
    piv.location, piv.rotation_euler.z = loc, yaw
    return out


def import_model(path, loc, yaw, coll, paint=None):
    """A real model from assets/ (vans, cars, pallets): FBX or glTF, placed on the ground."""
    before = set(bpy.data.objects)
    try:
        if str(path).endswith(".fbx"):
            bpy.ops.import_scene.fbx(filepath=str(path))
        else:
            bpy.ops.import_scene.gltf(filepath=str(path))
    except Exception as e:      # a missing importer or file must not stop the review render
        print(f"[hallen] import {path}: {e}", flush=True)
        return []
    new = [o for o in bpy.data.objects if o not in before]
    # the car FBXs carry bare LAB_* materials (their textures are made in Unreal): give them colours here
    look = dict(LAB_paint=lambda: bs.simple(f"car_paint_{len(bpy.data.materials)}", paint or (0.6, 0.6, 0.6), 0.25, metallic=0.5),
                LAB_glass=lambda: bpy.data.materials.get("car_glass") or bs.simple("car_glass", (0.02, 0.025, 0.03), 0.05, metallic=0.2),
                LAB_light=lambda: bpy.data.materials.get("car_light") or bs.simple("car_light", (0.8, 0.8, 0.78), 0.1),
                LAB_metal=lambda: bpy.data.materials.get("car_metal") or bs.simple("car_metal", (0.6, 0.6, 0.62), 0.25, metallic=1.0),
                LAB_plastic=lambda: bpy.data.materials.get("car_plastic") or bs.simple("car_plastic", (0.03, 0.03, 0.03), 0.6),
                LAB_rubber=lambda: bpy.data.materials.get("car_rubber") or bs.simple("car_rubber", (0.02, 0.02, 0.02), 0.85))
    made = {}
    for o in new:
        for sl in getattr(o, "material_slots", []):
            k = sl.material.name.split(".")[0] if sl.material else ""
            if k in look:
                made.setdefault(k, look[k]())
                sl.material = made[k]
    roots = [o for o in new if o.parent is None]
    piv = bpy.data.objects.new(f"imp_{pathlib.Path(path).stem}", None)
    coll.objects.link(piv)
    for o in roots:
        o.parent = piv
    bpy.context.view_layer.update()
    zmin = min((o.matrix_world @ Vector(c)).z for o in new if o.type == "MESH" for c in o.bound_box)
    piv.location = (loc[0], loc[1], -zmin)
    piv.rotation_euler.z = yaw
    return new


_TREES = {}


def tree_model(path, loc, coll, height, rng):
    """A real Dutch tree (assets/models/sketchfab: linde, populier, knotwilg), scaled to `height` m; the first call
    imports it, later ones are linked copies (shared meshes), turned and sized a little apart."""
    try:
        _TREES.get(path, [bpy.context.scene])[0].name
    except ReferenceError:              # a new scene (the next hall type) removed the template: import again
        del _TREES[path]
    if path not in _TREES:
        new = import_model(path, (0.0, 0.0, 0.0), 0.0, coll)
        if not new:
            return []
        tpl = new[0]
        while tpl.parent:
            tpl = tpl.parent
        bpy.context.view_layer.update()
        zs = [(o.matrix_world @ Vector(c)).z for o in new if o.type == "MESH" for c in o.bound_box]
        _TREES[path] = (tpl, max(zs) - min(zs), tpl.location.z, new)
        tpl.location.z = -9999.0          # the template stays out of sight under the ground
    tpl, h0, gz, objs = _TREES[path]
    piv = bpy.data.objects.new(f"boom_{pathlib.Path(path).stem}", None)
    coll.objects.link(piv)
    cp = {}
    for o in objs:
        cp[o] = o.copy()                  # shares the mesh data: cheap for Cycles and the file
        coll.objects.link(cp[o])
    for o, c in cp.items():
        c.parent = piv if o.parent is tpl else cp.get(o.parent)
    s = height * rng.uniform(0.9, 1.1) / h0
    piv.scale = (s, s, s)
    piv.location = (loc[0], loc[1], gz * s)
    piv.rotation_euler.z = rng.uniform(0, 2 * math.pi)
    return [piv]
