"""Niveau 4: one small real room - a Dutch brick garden shed (schuur), built from the earlier levels.

Run:  blender -b --factory-startup -P tools/room/build_shed.py -- [--out assets/scenes/schuur.blend]
Then: blender -b --factory-startup -P tools/room/render_shed.py -- ...   (lighting states, exposure, grading)

Why a shed and not a kitchen: everything in it exists in the lab already (brick, concrete, planks, painted wood,
painted/galvanised metal, glass, the niveau 1/3 crates and the aging layer), so this level is about the light.

Real sizes (Dutch half-brick garden shed, single skin, lean-to roof):
  * inside 3.00 x 2.40 m, walls 100 mm (waalformaat on edge = half-brick), front 2.35 m, back 2.05 m (lean-to)
  * rafters 44 x 120 mm every 600 mm, roof boards 18 mm, window 800 x 700 mm (sill 1.05 m), door 850 x 2000 mm
  * workbench 1.60 x 0.60 m, top at 900 mm; shelf boards 18 mm on steel brackets; crates 60 x 40 x 40 cm (niveau 1)
  * bulb A60 (60 x 105 mm), 806 lm, 2700 K, on a cord from a rafter
Coordinates: inside floor x 0..W, y 0..D, z = 0. Door in the front wall (y = 0), window in the right wall (x = W).
"""
import argparse
import math
import pathlib
import random
import sys

import bpy
import bmesh
from mathutils import Matrix, Vector

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "materials"))
sys.path.insert(0, str(ROOT / "tools" / "aging"))
import matlib  # noqa: E402
import age  # noqa: E402

W, D = 3.00, 2.40                     # inside
T = 0.10                              # wall (half-brick)
H_FRONT, H_BACK = 2.35, 2.05          # inside height at the front and back wall (lean-to)
WIN = dict(y0=0.80, y1=1.60, z0=1.05, z1=1.75)  # window opening in the right wall
DOOR = dict(x0=0.20, x1=1.05, z1=2.00)          # door opening in the front wall
RAFTER = (0.044, 0.120)
BOARD = 0.018
BENCH = dict(x0=W - 0.62, x1=W - 0.02, y0=0.55, y1=2.15, z=0.90)
BULB_POS = Vector((1.45, 1.25, 1.92))           # centre of the bulb
BULB_LM, BULB_K = 806.0, 2700.0                 # 60 W-equivalent
LM_PER_W = 683.0                                # Cycles: 1 W of light = 683 lm (checked: sky sun ~93 klux)


def roof_z(y):
    """Underside of the roof boards at depth y (inside)."""
    return H_FRONT + (H_BACK - H_FRONT) * y / D


def parse():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "assets" / "scenes" / "schuur.blend"))
    ap.add_argument("--seed", type=int, default=4)
    return ap.parse_args(argv)


# ---------------------------------------------------------------------------- geometry helpers


def link(o, coll=None):
    (coll or bpy.context.scene.collection).objects.link(o)
    return o


def mesh_obj(name, bm, mat, coll=None):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if mat:
        me.materials.append(mat)
    return link(bpy.data.objects.new(name, me), coll)


def uv_world(bm, grain=None):
    """UVs in meters from world-space coordinates (matlib convention), so bricks line up across wall pieces.
    Vertical faces: u along the wall, v = z. Horizontal faces: u = x, v = y. grain = axis index (0/1/2) that texture v
    must follow on every face (wood: along the board)."""
    uvl = bm.loops.layers.uv.get("UVMap") or bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        n = f.normal
        dom = max(range(3), key=lambda i: abs(n[i]))
        a, b = [i for i in range(3) if i != dom]
        if grain is not None and grain != dom and a == grain:
            a, b = b, a
        for lp in f.loops:
            co = lp.vert.co
            lp[uvl].uv = (co[a], co[b])


def slab(name, lo, hi, mat, grain=None, bevel=0.0, coll=None, rot=None, pivot=None):
    """Axis-aligned box from world corner lo to hi (meters). grain: wood grain axis (default: longest side)."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    size = [h - l for l, h in zip(lo, hi)]
    c = [(h + l) / 2 for l, h in zip(lo, hi)]
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    bmesh.ops.translate(bm, vec=c, verts=bm.verts)
    if rot is not None:   # small rotation about pivot (world), for imperfect placement
        p = Vector(pivot or c)
        bmesh.ops.rotate(bm, cent=p, matrix=rot, verts=bm.verts)
    bm.normal_update()
    if grain == "long":
        grain = max(range(3), key=lambda i: size[i])
    uv_world(bm, grain)
    o = mesh_obj(name, bm, mat, coll)
    if bevel:
        m = o.modifiers.new("Bevel", "BEVEL")
        m.width, m.segments, m.limit_method = bevel, 2, "ANGLE"
        o.data.shade_smooth()
        if hasattr(o.data, "set_sharp_from_angle"):
            o.data.set_sharp_from_angle(angle=math.radians(40))
    return o


def lathe(name, profile, mat, loc, segs=48, coll=None):
    """Solid of revolution around local Z from a (r, z) profile; UV u = arc length (m), v = z (m)."""
    bm = bmesh.new()
    rings = []
    for r, z in profile:
        rings.append([bm.verts.new((r * math.cos(2 * math.pi * i / segs), r * math.sin(2 * math.pi * i / segs), z))
                      for i in range(segs)])
    for r0, r1 in zip(rings, rings[1:]):
        for i in range(segs):
            bm.faces.new((r0[i], r0[(i + 1) % segs], r1[(i + 1) % segs], r1[i]))
    bm.normal_update()
    uvl = bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        for lp in f.loops:
            co = lp.vert.co
            ang = math.atan2(co.y, co.x) % (2 * math.pi)
            r = math.hypot(co.x, co.y)
            lp[uvl].uv = (ang * max(r, 0.01), co.z)
    o = mesh_obj(name, bm, mat, coll)
    o.location = loc
    o.data.shade_smooth()
    return o


# ---------------------------------------------------------------------------- materials


def lib(preset, name, bump_only=True, **knobs):
    """A private copy of a niveau 2 library material with its own knob values."""
    src = matlib.apply_preset(preset)
    m = src.copy()
    m.name = name
    matlib.set_knobs(m, **knobs) if knobs else None
    if bump_only:   # true displacement needs dense meshes: the room uses bump (the brick wall gets displacement)
        m.displacement_method = "BUMP"
    return m


def simple(name, rgb, rough, metallic=0.0, noise=0.0, scale=40.0):
    """Plain Principled material with an optional value-noise mottle (for small props)."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metallic
    if noise:
        g = matlib.G(nt)
        n = g.noise(g.n("TexCoord").outputs["Object"], scale, detail=6.0)
        v = g.ramp(n, 0.3, 0.7, 1.0 - noise, 1.0 + noise)
        col = g.n("VectorMath", {0: rgb, 1: v}, operation="SCALE").outputs[0]
        nt.links.new(col, b.inputs["Base Color"])
    else:
        b.inputs["Base Color"].default_value = (*rgb, 1.0)
    return m


def emission(name, rgb, strength):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs["Color"].default_value = (*rgb, 1.0)
    e.inputs["Strength"].default_value = strength
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(e.outputs[0], out.inputs["Surface"])
    return m


def shadow_transparent(m, tint=(0.80, 0.83, 0.81)):
    """Let the sun through a window: Cycles treats light through refractive glass as a caustic and blocks it, so
    shadow rays see a tinted Transparent BSDF instead (6 mm float glass passes ~85 %, minus the dust film)."""
    nt = m.node_tree
    out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    surf = out.inputs["Surface"].links[0].from_socket
    lp = nt.nodes.new("ShaderNodeLightPath")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    tr.inputs["Color"].default_value = (*tint, 1.0)
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(lp.outputs["Is Shadow Ray"], mix.inputs[0])
    nt.links.new(surf, mix.inputs[1])
    nt.links.new(tr.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    return m


def blackbody_rgb(kelvin):
    """Linear Rec.709 colour of a black body, normalised to luminance 1 (Planck + CIE 1931 fit, Wyman et al. 2013)."""
    def g(x, mu, s1, s2):
        return math.exp(-0.5 * ((x - mu) / (s1 if x < mu else s2)) ** 2)
    X = Y = Z = 0.0
    for nm in range(380, 781, 5):
        lam = nm * 1e-9
        p = 1.0 / (lam ** 5 * (math.exp(1.4388e-2 / (lam * kelvin)) - 1.0))
        x = 1.056 * g(nm, 599.8, 37.9, 31.0) + 0.362 * g(nm, 442.0, 16.0, 26.7) - 0.065 * g(nm, 501.1, 20.4, 26.2)
        y = 0.821 * g(nm, 568.8, 46.9, 40.5) + 0.286 * g(nm, 530.9, 16.3, 31.1)
        z = 1.217 * g(nm, 437.0, 11.8, 36.0) + 0.681 * g(nm, 459.0, 26.0, 13.8)
        X, Y, Z = X + p * x, Y + p * y, Z + p * z
    X, Z = X / Y, Z / Y
    r = 3.2406 * X - 1.5372 - 0.4986 * Z
    gg = -0.9689 * X + 1.8758 + 0.0415 * Z
    b = 0.0557 * X - 0.2040 + 1.0570 * Z
    return (max(r, 0.0), max(gg, 0.0), max(b, 0.0))


# ---------------------------------------------------------------------------- the shed


def walls(brick, coll):
    """Half-brick walls as world-UV boxes around the openings (bricks continue across pieces and corners)."""
    parts = []
    xo0, xo1, yo0, yo1 = -T, W + T, -T, D + T
    top = max(H_FRONT, H_BACK) + 0.25
    # front wall (y = -T..0), door opening
    parts.append(slab("Wall_F_left", (xo0, yo0, 0), (DOOR["x0"], 0, H_FRONT + 0.02), brick, coll=coll))
    parts.append(slab("Wall_F_right", (DOOR["x1"], yo0, 0), (xo1, 0, H_FRONT + 0.02), brick, coll=coll))
    parts.append(slab("Wall_F_top", (DOOR["x0"], yo0, DOOR["z1"]), (DOOR["x1"], 0, H_FRONT + 0.02), brick, coll=coll))
    # back wall
    parts.append(slab("Wall_B", (xo0, D, 0), (xo1, yo1, H_BACK + 0.02), brick, coll=coll))
    # side walls: sloped top -> cut each one into a lower box plus a wedge; simpler: boxes up to the lower height and
    # a sloped cap built from a prism
    for name, x0, x1 in (("Wall_L", xo0, 0.0), ("Wall_R", W, xo1)):
        if name == "Wall_R":   # window opening
            parts.append(slab(f"{name}_a", (x0, 0, 0), (x1, WIN["y0"], H_BACK), brick, coll=coll))
            parts.append(slab(f"{name}_b", (x0, WIN["y1"], 0), (x1, D, H_BACK), brick, coll=coll))
            parts.append(slab(f"{name}_c", (x0, WIN["y0"], 0), (x1, WIN["y1"], WIN["z0"]), brick, coll=coll))
            parts.append(slab(f"{name}_d", (x0, WIN["y0"], WIN["z1"]), (x1, WIN["y1"], H_BACK), brick, coll=coll))
        else:
            parts.append(slab(f"{name}_a", (x0, 0, 0), (x1, D, H_BACK), brick, coll=coll))
        bm = bmesh.new()   # sloped cap between H_BACK and the roof line
        v = [bm.verts.new(p) for p in ((x0, 0, H_BACK), (x1, 0, H_BACK), (x1, D, H_BACK), (x0, D, H_BACK),
                                        (x0, 0, H_FRONT + 0.02), (x1, 0, H_FRONT + 0.02))]
        for f in ((0, 1, 2, 3), (0, 4, 5, 1), (3, 2, 5, 4), (0, 3, 4), (1, 5, 2)):
            bm.faces.new([v[i] for i in f])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        uv_world(bm)
        parts.append(mesh_obj(f"{name}_cap", bm, brick, coll))
    return parts


def roof(wood, felt, coll, rng):
    parts = []
    # rafters along y from the front wall to the back wall (resting on the walls), every 600 mm
    n = int(round(W / 0.6)) + 1
    for i in range(n):
        x = min(max(i * 0.6, RAFTER[0] / 2 + 0.005), W - RAFTER[0] / 2 - 0.005)
        y0, y1 = -T - 0.15, D + T + 0.15
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, vec=(RAFTER[0], y1 - y0, RAFTER[1]), verts=bm.verts)
        # tilt to the roof slope and sit under the boards
        ang = math.atan2(H_FRONT - H_BACK, D)
        bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(-ang, 3, "X"), verts=bm.verts)
        yc = D / 2
        bmesh.ops.translate(bm, vec=(x + rng.uniform(-0.01, 0.01), yc, roof_z(yc) - RAFTER[1] / 2 / math.cos(ang)),
                            verts=bm.verts)
        bm.normal_update()
        uv_world(bm, grain=1)
        o = mesh_obj(f"Rafter_{i}", bm, wood, coll)
        b = o.modifiers.new("Bevel", "BEVEL")
        b.width, b.segments = 0.003, 2
        o.data.shade_smooth()
        parts.append(o)
    # roof boards (dakbeschot) across the rafters, 18 mm, ~140 mm wide, along x; underside visible from inside
    ang = math.atan2(H_FRONT - H_BACK, D)
    y, k = -T - 0.15, 0
    while y < D + T + 0.15:
        wdt = rng.choice((0.135, 0.140, 0.145))
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, vec=(W + 2 * T + 0.30, wdt - 0.003, BOARD), verts=bm.verts)
        bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(-ang, 3, "X"), verts=bm.verts)
        yc = y + wdt / 2
        bmesh.ops.translate(bm, vec=(W / 2, yc, roof_z(yc) + BOARD / 2 / math.cos(ang)), verts=bm.verts)
        bm.normal_update()
        uv_world(bm, grain=0)
        # every board its own piece of the scan: shift its UVs
        uvl = bm.loops.layers.uv["UVMap"]
        du, dv = rng.uniform(0, 4), rng.uniform(0, 4)
        for f in bm.faces:
            for lp in f.loops:
                lp[uvl].uv = (lp[uvl].uv.x + du, lp[uvl].uv.y + dv)
        parts.append(mesh_obj(f"RoofBoard_{k}", bm, wood, coll))
        y += wdt
        k += 1
    # roofing felt on top (outside, only seen as the dark edge)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(W + 2 * T + 0.34, D + 2 * T + 0.34, 0.004), verts=bm.verts)
    bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(-ang, 3, "X"), verts=bm.verts)
    bmesh.ops.translate(bm, vec=(W / 2, D / 2, roof_z(D / 2) + BOARD + 0.003), verts=bm.verts)
    uv_world(bm)
    parts.append(mesh_obj("RoofFelt", bm, felt, coll))
    return parts


def window(frame_mat, glass, coll):
    """Painted wooden window frame set at the outside of the reveal, one mullion, two panes; inside sill board."""
    x0, x1 = W + T - 0.075, W + T - 0.005   # frame depth 70 mm, flush-ish with the outside
    y0, y1, z0, z1 = WIN["y0"], WIN["y1"], WIN["z0"], WIN["z1"]
    f = 0.065                                 # frame width seen from the front
    parts = [
        slab("Win_bottom", (x0, y0, z0), (x1, y1, z0 + f), frame_mat, grain=1, bevel=0.003, coll=coll),
        slab("Win_top", (x0, y0, z1 - f), (x1, y1, z1), frame_mat, grain=1, bevel=0.003, coll=coll),
        slab("Win_left", (x0, y0, z0 + f), (x1, y0 + f, z1 - f), frame_mat, grain=2, bevel=0.003, coll=coll),
        slab("Win_right", (x0, y1 - f, z0 + f), (x1, y1, z1 - f), frame_mat, grain=2, bevel=0.003, coll=coll),
        slab("Win_mullion", (x0 + 0.01, (y0 + y1) / 2 - 0.025, z0 + f), (x1 - 0.01, (y0 + y1) / 2 + 0.025, z1 - f),
             frame_mat, grain=2, bevel=0.003, coll=coll),
    ]
    # panes: single planes (thin-wall glass) in the middle of the frame depth; UVs 0..2 like the matlib test plane
    gx = (x0 + x1) / 2
    for i, (a, b) in enumerate(((y0 + f, (y0 + y1) / 2 - 0.025), ((y0 + y1) / 2 + 0.025, y1 - f))):
        bm = bmesh.new()
        v = [bm.verts.new((gx, y, z)) for y, z in ((a, z0 + f), (b, z0 + f), (b, z1 - f), (a, z1 - f))]
        face = bm.faces.new(v)
        uvl = bm.loops.layers.uv.new("UVMap")
        for lp, uv in zip(face.loops, ((0, 0), (2, 0), (2, 2), (0, 2))):
            lp[uvl].uv = uv
        o = mesh_obj(f"Pane_{i}", bm, glass, coll)
        parts.append(o)
    # inside sill: a painted board on the brick
    parts.append(slab("Win_sill", (W - 0.03, y0 - 0.03, z0 - 0.022), (W + T - 0.07, y1 + 0.03, z0),
                      frame_mat, grain=1, bevel=0.003, coll=coll))
    return parts


def door(door_mat, frame_mat, steel, coll, open_deg=105.0):
    """Door frame in the opening and a ledged plank door hung outward on the left jamb, opened open_deg."""
    x0, x1, z1 = DOOR["x0"], DOOR["x1"], DOOR["z1"]
    f, d = 0.06, 0.08
    parts = [
        slab("Door_jamb_L", (x0, -d, 0), (x0 + f, 0.0, z1), frame_mat, grain=2, bevel=0.003, coll=coll),
        slab("Door_jamb_R", (x1 - f, -d, 0), (x1, 0.0, z1), frame_mat, grain=2, bevel=0.003, coll=coll),
        slab("Door_head", (x0, -d, z1 - f), (x1, 0.0, z1), frame_mat, grain=0, bevel=0.003, coll=coll),
    ]
    # the leaf, built closed (in the plane y = -d), then rotated about the hinge axis at (x0 + f, -d)
    leaf = []
    w = (x1 - x0) - 2 * f - 0.006
    lx0 = x0 + f + 0.003
    n = 6
    pw = w / n
    for i in range(n):
        leaf.append(slab(f"Door_plank_{i}", (lx0 + i * pw + 0.0015, -d - 0.022, 0.01), (lx0 + (i + 1) * pw - 0.0015,
                         -d, z1 - f - 0.004), door_mat, grain=2, bevel=0.002, coll=coll))
    for j, z in enumerate((0.25, 1.0, z1 - f - 0.25)):   # ledges on the inside face
        leaf.append(slab(f"Door_ledge_{j}", (lx0 + 0.04, -d, z - 0.05), (lx0 + w - 0.04, -d + 0.022, z + 0.05),
                         door_mat, grain=0, bevel=0.002, coll=coll))
    pivot = bpy.data.objects.new("Door_hinge", None)
    link(pivot, coll)
    pivot.location = (x0 + f, -d - 0.022, 0)
    for o in leaf:
        o.parent = pivot
        o.matrix_parent_inverse = pivot.matrix_world.inverted()
    pivot.rotation_euler.z = math.radians(-open_deg)     # opens outward (towards -y)
    # latch
    parts += leaf
    return parts


def bench(wood, steel, coll, rng):
    b = BENCH
    parts = []
    top_t = 0.040
    nb = 4
    bw = (b["y1"] - b["y0"]) / 1.0
    # top: 4 boards along y
    w = (b["x1"] - b["x0"]) / nb
    for i in range(nb):
        x0 = b["x0"] + i * w
        o = slab(f"Bench_top_{i}", (x0 + 0.001, b["y0"], b["z"] - top_t), (x0 + w - 0.001, b["y1"], b["z"]), wood,
                 grain=1, bevel=0.003, coll=coll,
                 rot=Matrix.Rotation(math.radians(rng.uniform(-0.3, 0.3)), 3, "Y"))
        parts.append(o)
    leg = 0.07
    for (x, y) in ((b["x0"] + 0.03, b["y0"] + 0.04), (b["x1"] - 0.03 - leg, b["y0"] + 0.04),
                   (b["x0"] + 0.03, b["y1"] - 0.04 - leg), (b["x1"] - 0.03 - leg, b["y1"] - 0.04 - leg)):
        parts.append(slab("Bench_leg", (x, y, 0), (x + leg, y + leg, b["z"] - top_t), wood, grain=2, bevel=0.003,
                          coll=coll))
    # apron rails under the top and a lower shelf
    parts.append(slab("Bench_rail_F", (b["x0"] + 0.03, b["y0"] + 0.04 + leg, b["z"] - top_t - 0.10),
                      (b["x0"] + 0.052, b["y1"] - 0.04 - leg, b["z"] - top_t), wood, grain=1, bevel=0.002, coll=coll))
    for i in range(3):
        x0 = b["x0"] + 0.03 + i * 0.18
        parts.append(slab(f"Bench_shelf_{i}", (x0, b["y0"] + 0.04, 0.16), (x0 + 0.175, b["y1"] - 0.04, 0.178), wood,
                          grain=1, bevel=0.002, coll=coll))
    return parts


def shelf(wood, steel, coll):
    parts = []
    x0, x1, depth = 0.12, 1.62, 0.24
    for k, z in enumerate((1.32, 1.68)):
        parts.append(slab(f"Shelf_{k}", (x0, D - depth, z), (x1, D - 0.002, z + BOARD), wood, grain=0, bevel=0.002,
                          coll=coll))
        for x in (x0 + 0.20, x1 - 0.20):   # steel L-brackets: vertical leg on the wall, arm under the board
            parts.append(slab("Bracket_v", (x - 0.015, D - 0.004, z - 0.20), (x + 0.015, D - 0.001, z), steel,
                              bevel=0.001, coll=coll))
            parts.append(slab("Bracket_h", (x - 0.015, D - 0.20, z - 0.004), (x + 0.015, D - 0.004, z), steel,
                              bevel=0.001, coll=coll))
    return parts


def paint_can(name, loc, rgb, coll, rng, r=0.083, h=0.19):
    """A plain (unbranded) paint can: body, rolled rims, lid; a dried paint drip in its own colour."""
    m = lib("metaal_geverfd", f"Can_{name}", color=rgb, wear=rng.uniform(0.2, 0.5), paint=1.0, rust=0.15, dirt=0.3)
    prof = [(0.0, 0.0), (r - 0.004, 0.0), (r, 0.004), (r, 0.008), (r - 0.001, 0.010), (r - 0.001, h - 0.010),
            (r, h - 0.008), (r, h - 0.003), (r - 0.004, h), (r - 0.008, h), (r - 0.008, h - 0.004), (0.0, h - 0.004)]
    o = lathe(name, prof, m, loc, coll=coll)
    o.rotation_euler.z = rng.uniform(0, 6.28)
    cu = bpy.data.curves.new(f"{name}_bail", "CURVE")
    cu.dimensions, cu.bevel_depth, cu.bevel_resolution = "3D", 0.0016, 2
    sp = cu.splines.new("NURBS")
    tilt = rng.uniform(-1.2, 1.2)    # the bail lies folded down to one side
    pts = [(-r - 0.002, 0, h - 0.03), (-r * 0.9, r * 0.7 * math.sin(tilt), h - 0.03 + r * 0.7 * math.cos(tilt)),
           (0, r * 1.1 * math.sin(tilt), h - 0.03 + r * 1.1 * math.cos(tilt)),
           (r * 0.9, r * 0.7 * math.sin(tilt), h - 0.03 + r * 0.7 * math.cos(tilt)), (r + 0.002, 0, h - 0.03)]
    sp.points.add(len(pts) - 1)
    for pt, c in zip(sp.points, pts):
        pt.co = (*c, 1.0)
    sp.use_endpoint_u, sp.order_u = True, 3
    bail = link(bpy.data.objects.new(f"{name}_bail", cu), coll)
    bail.data.materials.append(bpy.data.materials["Shed_zinc"])
    bail.parent = o
    return [o, bail]


def pot(name, loc, coll, mat, r=0.075, h=0.13):
    """Terracotta flower pot (rim band, tapered body, drainage-hole bottom; 8 mm wall)."""
    rb = r * 0.70
    prof = [(0.008, 0.0), (rb, 0.0), (r - 0.002, h - 0.025), (r + 0.006, h - 0.025), (r + 0.006, h), (r - 0.002, h),
            (r - 0.010, h - 0.006), (rb - 0.008, 0.008), (0.008, 0.008)]
    o = lathe(name, prof, mat, loc, coll=coll)
    return [o]


def bucket(steel, coll, loc):
    r0, r1, h = 0.115, 0.145, 0.27   # 10 l galvanised bucket
    prof = [(0.0, 0.004), (r0 - 0.005, 0.004), (r0, 0.0), (r0 + 0.002, 0.008), (r1, h - 0.01), (r1 + 0.006, h - 0.006),
            (r1 + 0.006, h), (r1 - 0.002, h), (r1 - 0.003, h - 0.008), (r0 - 0.002, 0.01), (0.0, 0.01)]
    o = lathe("Bucket", prof, steel, loc, coll=coll)
    # handle: a wire arc
    cu = bpy.data.curves.new("Bucket_handle", "CURVE")
    cu.dimensions, cu.bevel_depth, cu.bevel_resolution = "3D", 0.0025, 2
    sp = cu.splines.new("NURBS")
    pts = [(-r1 - 0.004, 0, h - 0.02), (-r1 - 0.01, 0, h + 0.10), (0, 0, h + 0.17), (r1 + 0.01, 0, h + 0.10),
           (r1 + 0.004, 0, h - 0.02)]
    sp.points.add(len(pts) - 1)
    for p, c in zip(sp.points, pts):
        p.co = (*c, 1.0)
    sp.use_endpoint_u, sp.order_u = True, 3
    hd = link(bpy.data.objects.new("Bucket_handle", cu), coll)
    hd.data.materials.append(steel)
    hd.parent = o
    hd.rotation_euler = (0, math.radians(-70), 0)  # handle laid down to one side
    hd.location = (0, 0, 0)
    return [o, hd]


def broom(wood, bristle, coll, base, lean_deg=12.0, yaw_deg=90.0):
    """Yard broom leaning against a wall: 1.4 m stick, 400 x 60 mm head with bristles."""
    parts = []
    head = slab("Broom_head", (-0.20, -0.03, 0.05), (0.20, 0.03, 0.10), wood, grain=0, bevel=0.003, coll=coll)
    br = slab("Broom_bristles", (-0.195, -0.025, 0.0), (0.195, 0.025, 0.05), bristle, coll=coll)
    stick = lathe("Broom_stick", [(0.0, 0.0), (0.012, 0.0), (0.012, 1.40), (0.0, 1.405)], wood, (0, 0, 0.08), segs=16,
                  coll=coll)
    root = link(bpy.data.objects.new("Broom", None), coll)
    for o in (head, br, stick):
        o.parent = root
    stick.rotation_euler.x = math.radians(-lean_deg) * 0  # stick goes straight up from the head; root leans
    root.location = base
    root.rotation_euler = (math.radians(lean_deg), 0, math.radians(yaw_deg))
    return [head, br, stick]


def lamp(coll, porcelain, cord_mat, bulb_mat):
    """Pendant: cord from the rafter above, porcelain E27 holder, A60 frosted bulb (mesh only seen by the camera;
    the light itself is a point light with the real flux)."""
    p = BULB_POS
    top = roof_z(p.y) - RAFTER[1]
    cu = bpy.data.curves.new("Cord", "CURVE")
    cu.dimensions, cu.bevel_depth, cu.bevel_resolution = "3D", 0.0035, 2
    sp = cu.splines.new("POLY")
    sp.points.add(1)
    sp.points[0].co = (p.x, p.y, top, 1.0)
    sp.points[1].co = (p.x, p.y, p.z + 0.11, 1.0)
    cord = link(bpy.data.objects.new("Cord", cu), coll)
    cord.data.materials.append(cord_mat)
    holder = lathe("Lamp_holder", [(0.0, 0.0), (0.019, 0.0), (0.021, 0.004), (0.021, 0.055), (0.012, 0.065),
                                   (0.005, 0.07), (0.0, 0.07)], porcelain, (p.x, p.y, p.z + 0.045), coll=coll)
    # A60: sphere 60 mm on a neck to the 27 mm cap
    prof = [(0.0, -0.030)]
    for i in range(1, 13):
        a = -math.pi / 2 + math.pi * 0.62 * i / 12
        prof.append((0.030 * math.cos(a), 0.030 * math.sin(a)))
    prof += [(0.016, 0.040), (0.0135, 0.050), (0.0, 0.050)]
    bulb = lathe("Bulb", prof, bulb_mat, p, coll=coll)
    bulb.visible_shadow = False
    bulb.visible_diffuse = False         # light comes from the point light inside (exact flux, no double count)
    bulb.visible_glossy = True
    light = bpy.data.lights.new("Bulb_light", "POINT")
    light.energy = BULB_LM / LM_PER_W
    light.shadow_soft_size = 0.03
    light.color = blackbody_rgb(BULB_K)
    lo = link(bpy.data.objects.new("Bulb_light", light), coll)
    lo.location = p
    return [cord, holder, bulb, lo]


def outside(coll, rng):
    """What the window and the door look out on: tiled path, grass, a plank fence and the neighbour's brick wall."""
    tiles = lib("stoeptegels", "Out_tiles", dirt=0.5, wear=0.3)
    fence = lib("hout_kaal", "Out_fence", dirt=0.3, wear=0.3)
    brick = lib("baksteen", "Out_brick", dirt=0.4)
    # a tiled Dutch back garden (30 x 30 tiles everywhere) instead of a flat green lawn
    parts = [slab("Out_ground", (-12, -12, -0.05), (16, 14, -0.002), tiles, coll=coll)]
    # fence along x = W + 2.2 (seen through the window), boards 140 mm with 15 mm gaps, 1.8 m high
    y = -3.0
    k = 0
    while y < 4.0:
        parts.append(slab(f"Fence_{k}", (W + 2.2, y, 0), (W + 2.22, y + 0.14, 1.8 + rng.uniform(-0.01, 0.01)), fence,
                          grain=2, coll=coll))
        y += 0.155
        k += 1
    parts.append(slab("Neighbour_wall", (-6.0, -6.5, 0), (8.0, -6.2, 3.2), brick, coll=coll))
    return parts


# ---------------------------------------------------------------------------- clutter (rommel)


def leaning_boards(wood, coll, rng, x=1.66):
    """Offcuts and old planks leaning against the back wall, next to the shelf."""
    parts = []
    y = x
    for k in range(4):
        ln, wd, th = rng.uniform(1.3, 1.95), rng.choice((0.095, 0.12, 0.145, 0.195)), rng.choice((0.018, 0.022, 0.028))
        lean = math.radians(rng.uniform(7, 12))
        foot = D - 0.02 - ln * math.sin(lean) - k * 0.025
        rot = Matrix.Rotation(-lean, 3, "X") @ Matrix.Rotation(math.radians(rng.uniform(-3, 3)), 3, "Y")
        o = slab(f"Plank_{k}", (y, foot - th, 0.0), (y + wd, foot, ln), wood, grain=2, bevel=0.002, coll=coll,
                 rot=rot, pivot=(y + wd / 2, foot, 0.0))
        uvl = o.data.uv_layers["UVMap"]
        du = rng.uniform(0, 3)
        for d in uvl.data:
            d.uv = (d.uv.x + du, d.uv.y + du)
        parts.append(o)
        y += wd * rng.uniform(0.35, 0.8)
    return parts


def cardboard_box(name, lo, hi, mat, tape, coll, rng):
    o = slab(name, lo, hi, mat, bevel=0.004, coll=coll,
             rot=Matrix.Rotation(math.radians(rng.uniform(-6, 6)), 3, "Z"))
    cx = (lo[0] + hi[0]) / 2
    t = slab(f"{name}_tape", (cx - 0.025, lo[1] - 0.0005, hi[2] - 0.0003), (cx + 0.025, hi[1] + 0.0005, hi[2] + 0.0008),
             tape, coll=coll)
    return [o, t]


def soil_bag(name, loc, mat, coll, rng, size=(0.40, 0.62, 0.11)):
    """40 l bag of potting soil lying flat: a dense box, pillowed and lumpy (Displace), sagging edges."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    bmesh.ops.translate(bm, vec=(0, 0, size[2] / 2), verts=bm.verts)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=12, use_grid_fill=True)
    uv_world(bm)
    o = mesh_obj(name, bm, mat, coll)
    sub = o.modifiers.new("Sub", "SUBSURF")
    sub.levels = sub.render_levels = 1
    tex = bpy.data.textures.new(f"{name}_lumps", "CLOUDS")
    tex.noise_scale = 0.08
    dis = o.modifiers.new("Lumps", "DISPLACE")
    dis.texture, dis.strength, dis.mid_level = tex, 0.025, 0.5
    o.location = loc
    o.rotation_euler.z = rng.uniform(-0.3, 0.3)
    o.data.shade_smooth()
    return [o]


def watering_can(zinc, coll, loc, rot):
    body = lathe("Can_water", [(0.0, 0.0), (0.105, 0.0), (0.11, 0.01), (0.11, 0.24), (0.10, 0.26), (0.03, 0.28),
                               (0.0, 0.28)], zinc, loc, coll=coll)
    body.rotation_euler.z = rot
    parts = [body]
    for nm, pts, r in (("Can_spout", [(0.08, 0, 0.05), (0.25, 0, 0.18), (0.36, 0, 0.30)], 0.012),
                       ("Can_handle", [(-0.06, 0, 0.27), (0.0, 0, 0.36), (0.06, 0, 0.27)], 0.008)):
        cu = bpy.data.curves.new(nm, "CURVE")
        cu.dimensions, cu.bevel_depth, cu.bevel_resolution = "3D", r, 3
        sp = cu.splines.new("NURBS")
        sp.points.add(len(pts) - 1)
        for p, c in zip(sp.points, pts):
            p.co = (*c, 1.0)
        sp.use_endpoint_u, sp.order_u = True, 3
        o = link(bpy.data.objects.new(nm, cu), coll)
        o.data.materials.append(zinc)
        o.parent = body
        parts.append(o)
    rose = lathe("Can_rose", [(0.0, 0.0), (0.035, 0.0), (0.035, 0.012), (0.012, 0.05), (0.0, 0.05)], zinc,
                 (0.36, 0, 0.30), segs=24, coll=coll)
    rose.parent = body
    rose.rotation_euler.y = math.radians(-120)
    return parts + [rose]


def hose(mat, coll, centre, turns=7, r=0.21):
    """Garden hose coiled on a hook on the wall (16 mm hose, coil ~0.42 m), sagging into a teardrop."""
    cu = bpy.data.curves.new("Hose", "CURVE")
    cu.dimensions, cu.bevel_depth, cu.bevel_resolution = "3D", 0.009, 3
    sp = cu.splines.new("NURBS")
    n = turns * 16
    sp.points.add(n - 1)
    for i, p in enumerate(sp.points):
        a = 2 * math.pi * i / 16
        rr = r * (1.0 + 0.06 * math.sin(i * 0.7)) - 0.012 * (i % 3)
        p.co = (rr * math.cos(a), -(0.012 * i / 16 + 0.02), -rr * (1 + math.sin(a)) * 0.92, 1.0)
    sp.order_u = 3
    o = link(bpy.data.objects.new("Hose", cu), coll)
    o.data.materials.append(mat)
    o.location = centre
    return [o]


def spade(wood, steel, coll, base, lean_deg, yaw_deg):
    root = link(bpy.data.objects.new("Spade", None), coll)
    blade = slab("Spade_blade", (-0.095, -0.004, 0.0), (0.095, 0.004, 0.28), steel, bevel=0.002, coll=coll)
    neck = lathe("Spade_neck", [(0.0, 0.0), (0.02, 0.0), (0.016, 0.12), (0.0, 0.12)], steel, (0, 0, 0.27), segs=16,
                 coll=coll)
    shaft = lathe("Spade_shaft", [(0.0, 0.0), (0.017, 0.0), (0.017, 0.68), (0.0, 0.68)], wood, (0, 0, 0.38), segs=16,
                  coll=coll)
    grip = slab("Spade_grip", (-0.065, -0.014, 1.06), (0.065, 0.014, 1.09), wood, grain=0, bevel=0.006, coll=coll)
    for o in (blade, neck, shaft, grip):
        o.parent = root
    root.location = base
    root.rotation_euler = (math.radians(lean_deg), 0, math.radians(yaw_deg))
    return [blade, neck, shaft, grip]


def rake(wood, steel, coll, base, lean_deg, yaw_deg):
    root = link(bpy.data.objects.new("Rake", None), coll)
    parts = [lathe("Rake_shaft", [(0.0, 0.0), (0.014, 0.0), (0.014, 1.50), (0.0, 1.50)], wood, (0, 0, 0.06), segs=16,
                   coll=coll),
             slab("Rake_head", (-0.18, -0.012, 0.03), (0.18, 0.012, 0.055), steel, bevel=0.002, coll=coll)]
    for i in range(12):
        x = -0.165 + i * 0.03
        parts.append(lathe(f"Rake_tine_{i}", [(0.0, 0.0), (0.003, 0.0), (0.004, 0.04), (0.0, 0.04)], steel,
                           (x, 0, -0.005), segs=8, coll=coll))
    for o in parts:
        o.parent = root
    root.location = base
    root.rotation_euler = (math.radians(lean_deg), 0, math.radians(yaw_deg))
    return parts


def jar(name, loc, glass, lid_mat, coll):
    body = lathe(name, [(0.0, 0.0), (0.035, 0.0), (0.04, 0.008), (0.04, 0.10), (0.032, 0.115), (0.032, 0.125),
                        (0.0, 0.125)], glass, loc, segs=32, coll=coll)
    lid = lathe(f"{name}_lid", [(0.0, 0.0), (0.034, 0.0), (0.034, 0.014), (0.0, 0.014)], lid_mat,
                (loc[0], loc[1], loc[2] + 0.118), segs=32, coll=coll)
    return [body, lid]


def stool(wood, coll, loc):
    parts = [lathe("Stool_seat", [(0.0, 0.0), (0.16, 0.0), (0.165, 0.012), (0.16, 0.028), (0.0, 0.028)], wood,
                   (loc[0], loc[1], 0.60), coll=coll)]
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2
        o = lathe(f"Stool_leg_{k}", [(0.0, 0.0), (0.016, 0.0), (0.016, 0.61), (0.0, 0.61)], wood,
                  (loc[0] + 0.15 * math.cos(a), loc[1] + 0.15 * math.sin(a), 0.0), segs=12, coll=coll)
        o.rotation_euler = (math.radians(6) * math.sin(a), math.radians(-6) * math.cos(a), 0)
        parts.append(o)
    return parts


def conduit(grey, coll):
    """Surface-mounted grey PVC conduit (16 mm): from the bulb along a rafter to the front wall, down to a switch."""
    x = 1.2   # rafter at x = 1.2
    z_raf = roof_z(BULB_POS.y) - RAFTER[1]
    pts = [(BULB_POS.x, BULB_POS.y, z_raf - 0.01), (x + 0.03, BULB_POS.y, z_raf - 0.01),
           (x + 0.03, 0.02, roof_z(0.02) - RAFTER[1] - 0.01), (x + 0.03, 0.012, 1.25)]
    cu = bpy.data.curves.new("Conduit", "CURVE")
    cu.dimensions, cu.bevel_depth, cu.bevel_resolution = "3D", 0.008, 2
    sp = cu.splines.new("POLY")
    sp.points.add(len(pts) - 1)
    for p, c in zip(sp.points, pts):
        p.co = (*c, 1.0)
    o = link(bpy.data.objects.new("Conduit", cu), coll)
    o.data.materials.append(grey)
    sw = slab("Switch", (x - 0.005, 0.0, 1.13), (x + 0.065, 0.032, 1.20), grey, bevel=0.004, coll=coll)
    return [o, sw]


def stain_material(name, rgb, density, scale, grain=0.0):
    """Floor decal: a coloured film whose coverage is a normalised noise (lesson 10), soft ragged edge, radial falloff
    so the decal plane never shows its square. grain > 0 adds loose granules (spilled potting soil)."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    g = matlib.G(nt)
    uv = g.n("UVMap", uv_map="UVMap").outputs[0]
    sep = g.n("SeparateXYZ", {0: uv})
    r = g.n("VectorMath", {0: g.n("CombineXYZ", {0: g.math("SUBTRACT", sep.outputs[0], 0.5),
                                                 1: g.math("SUBTRACT", sep.outputs[1], 0.5)}).outputs[0]},
            operation="LENGTH").outputs["Value"]
    fall = g.ramp(r, 0.5, 0.15)
    pos = g.n("NewGeometry").outputs["Position"]
    n = g.ramp(g.noise(pos, scale, detail=6.0, rough=0.6), 0.3, 0.7, smooth=False)
    cover = g.math("MULTIPLY", g.ramp(g.math("MULTIPLY", n, fall), 1.0 - density, 1.0 - density + 0.12), 0.85)
    col = (*rgb, 1.0)
    bsdf = g.n("BsdfPrincipled", {"Base Color": col, "Roughness": 0.9})
    if grain:
        gr = g.ramp(g.noise(pos, 900.0, detail=2.0), 0.62, 0.7)
        cover = g.math("MAXIMUM", cover, g.math("MULTIPLY", g.math("MULTIPLY", gr, fall), grain))
    tr = g.n("BsdfTransparent")
    mix = g.n("MixShader", {0: cover, 1: tr.outputs[0], 2: bsdf.outputs[0]})
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    return m


def floor_stains(coll, rng):
    """Old water/oil stains, a trail of soil spilled from the potting-soil bags, dust drifts along the walls."""
    parts = []
    specs = [("Stain_water", (0.20, 0.19, 0.17), 0.45, 3.0, 0.0, (1.6, 1.2), 1.3),
             ("Stain_oil", (0.05, 0.045, 0.04), 0.35, 4.0, 0.0, (2.0, 0.55), 0.6),
             ("Spill_soil", (0.035, 0.025, 0.018), 0.30, 9.0, 0.6, (1.25, 1.35), 0.7),
             ("Dust_back", (0.42, 0.40, 0.37), 0.5, 5.0, 0.0, (1.0, 2.25), 1.8)]
    for name, rgb, dens, scale, grain, (x, y), size in specs:
        m = stain_material(name, rgb, dens, scale, grain)
        bm = bmesh.new()
        h = size / 2
        v = [bm.verts.new((dx, dy, 0.0)) for dx, dy in ((-h, -h), (h, -h), (h, h), (-h, h))]
        f = bm.faces.new(v)
        uvl = bm.loops.layers.uv.new("UVMap")
        for lp, uv in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
            lp[uvl].uv = uv
        o = mesh_obj(name, bm, m, coll)
        o.location = (x, y, 0.0008 + 0.0002 * len(parts))
        o.rotation_euler.z = rng.uniform(0, 6.28)
        o.visible_shadow = False
        parts.append(o)
    return parts


def crates(coll, rng):
    """The niveau 3 crates, appended from assets/props (aged per state); moss/rain off indoors (kept dry)."""
    out = []
    spots = [("oud", (0.72, D - 0.30, 0.0), 90.0 + rng.uniform(-4, 4)),
             ("gebruikt", (0.75, D - 0.30, 0.40), 88.0 + rng.uniform(-6, 6)),
             ("nieuw", (BENCH["x0"] + 0.30, BENCH["y1"] - 0.30, BENCH["z"]), 2.0)]
    for state, loc, rot in spots:
        path = ROOT / "assets" / "props" / f"crate_{state}.blend"
        with bpy.data.libraries.load(str(path), link=False) as (src, dst):
            dst.objects = list(src.objects)
        objs = [o for o in dst.objects if o is not None]
        root = next(o for o in objs if o.name.startswith("Crate") and o.parent is None)
        for o in objs:
            link(o, coll)
        root.location = loc
        root.rotation_euler.z = math.radians(rot)
        # indoors: no new algae/rain; the aging layer's splash zone starts at the surface the crate stands on
        mats = {s.material for o in objs if o.type == "MESH" for s in o.material_slots if s.material}
        for m in mats:
            if "AGE" in m.node_tree.nodes:
                node = m.node_tree.nodes["AGE"]
                node.node_tree = age.weathering_group()   # the appended copy is older: use the current aging layer
                node.inputs["GroundZ"].default_value = loc[2]
                if state == "oud":   # stored indoors for a while: the algae dried out to a few spots
                    m.node_tree.nodes["age_moss"].outputs[0].default_value = 0.35
        out += objs
    return out


def build(a):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rng = random.Random(a.seed)
    sc = bpy.context.scene
    coll = sc.collection

    # materials: copies of the niveau 2 library with their own knobs, then the niveau 3 aging layer
    # inside face of a shed wall: duller, darker and dustier than a facade (no rain washes it)
    brick = lib("baksteen", "Shed_brick", bump_only=False, color=(0.66, 0.54, 0.50), dirt=0.6, wear=0.25)
    floor_m = lib("beton", "Shed_floor", dirt=0.55, wear=0.35)
    rafter_m = lib("hout_kaal", "Shed_roofwood", color=(1.0, 0.92, 0.80), dirt=0.25, wear=0.1)
    bench_m = lib("hout_kaal", "Shed_benchwood", color=(1.0, 0.93, 0.82), dirt=0.45, wear=0.45)
    shelf_m = lib("hout_kaal", "Shed_shelfwood", color=(1.0, 0.95, 0.86), dirt=0.35, wear=0.25)
    frame_m = lib("hout_geverfd", "Shed_frame_paint", color=(0.62, 0.66, 0.58), wear=0.45, dirt=0.35, paint=1.0)
    door_m = lib("hout_geverfd", "Shed_door_paint", color=(0.07, 0.17, 0.10), wear=0.55, dirt=0.3, paint=1.0)
    glass = shadow_transparent(lib("glas", "Shed_glass", dirt=0.55, wear=0.4))
    steel = lib("metaal_roestig", "Shed_steel", wear=0.5, rust=0.45, paint=0.0, dirt=0.4)
    zinc = lib("metaal_geverfd", "Shed_zinc", color=(0.62, 0.63, 0.62), paint=0.0, rust=0.05, wear=0.3, dirt=0.35)
    felt = simple("Shed_felt", (0.03, 0.03, 0.03), 0.8)
    terracotta = simple("Terracotta", (0.42, 0.17, 0.08), 0.85, noise=0.12, scale=30.0)
    porcelain = simple("Porcelain", (0.80, 0.78, 0.73), 0.25)
    cord_m = simple("Cord", (0.02, 0.02, 0.02), 0.45)
    bristle = simple("Bristle", (0.10, 0.07, 0.04), 0.7, noise=0.4, scale=300.0)
    # frosted bulb: luminance of a uniform diffuse emitter = flux / (pi * area); Blender strength = W/m^2 exitance
    bulb_area = 4 * math.pi * 0.030 ** 2 * 1.15
    bulb_m = emission("Bulb_glass", blackbody_rgb(BULB_K), (BULB_LM / LM_PER_W) / bulb_area)

    objs = []
    objs += walls(brick, coll)
    objs.append(slab("Floor", (-T, -T, -0.15), (W + T, D + T, 0.0), floor_m, coll=coll))
    objs += roof(rafter_m, felt, coll, rng)
    objs += window(frame_m, glass, coll)
    objs += door(door_m, frame_m, steel, coll)
    objs += bench(bench_m, steel, coll, rng)
    objs += shelf(shelf_m, steel, coll)
    cans = []
    for i, (x, col) in enumerate(((0.30, (0.55, 0.06, 0.04)), (0.52, (0.80, 0.78, 0.70)), (1.25, (0.05, 0.16, 0.10)))):
        cans += paint_can(f"Can_{i}", (x, D - 0.12, 1.32 + BOARD), col, coll, rng)
    cans += paint_can("Can_3", (1.42, D - 0.11, 1.68 + BOARD), (0.75, 0.55, 0.10), coll, rng, r=0.06, h=0.12)
    cans += paint_can("Can_bench", (BENCH["x0"] + 0.18, 0.80, BENCH["z"]), (0.80, 0.78, 0.70), coll, rng)
    objs += cans
    pots = []
    for k in range(4):   # a stack of pots on the upper shelf and two on the floor
        pots += pot(f"Pot_s{k}", (0.40 + rng.uniform(-0.003, 0.003), D - 0.12, 1.68 + BOARD + k * 0.030), coll, terracotta)
    pots += pot("Pot_f0", (1.98, D - 0.55, 0.0), coll, terracotta, r=0.11, h=0.19)
    pots += pot("Pot_f1", (2.12, D - 0.72, 0.0), coll, terracotta, r=0.075, h=0.13)
    objs += pots
    objs += bucket(zinc, coll, (BENCH["x0"] - 0.22, 0.95, 0.0))
    objs += broom(shelf_m, bristle, coll, (1.75, 0.37, 0.0), lean_deg=-12.0, yaw_deg=180.0)
    objs += lamp(coll, porcelain, cord_m, bulb_m)

    # rommel: planks, boxes, bags, tools, hose, jars, a stool, the lamp's conduit and switch
    cardboard = simple("Cardboard", (0.36, 0.25, 0.14), 0.85, noise=0.15, scale=25.0)
    tape = simple("Tape", (0.45, 0.33, 0.17), 0.35)
    bag_m = simple("Bag_plastic", (0.025, 0.04, 0.025), 0.35, noise=0.2, scale=8.0)
    hose_m = simple("Hose_plastic", (0.04, 0.16, 0.05), 0.4, noise=0.1, scale=12.0)
    pvc = simple("PVC_grey", (0.42, 0.42, 0.41), 0.45)
    jar_glass = bpy.data.materials.new("Jar_glass")
    jar_glass.use_nodes = True
    jb = jar_glass.node_tree.nodes["Principled BSDF"]
    jb.inputs["Transmission Weight"].default_value = 1.0
    jb.inputs["Roughness"].default_value = 0.08
    jb.inputs["Base Color"].default_value = (0.9, 0.93, 0.9, 1.0)
    old_wood = lib("hout_kaal", "Shed_offcuts", color=(1.0, 0.90, 0.78), dirt=0.4, wear=0.3)
    objs += leaning_boards(old_wood, coll, rng)
    bx = BENCH["x0"]
    objs += cardboard_box("Box_0", (bx + 0.06, BENCH["y0"] + 0.15, 0.178), (bx + 0.46, BENCH["y0"] + 0.55, 0.45),
                          cardboard, tape, coll, rng)
    objs += cardboard_box("Box_1", (bx + 0.08, BENCH["y0"] + 0.70, 0.178), (bx + 0.40, BENCH["y0"] + 1.02, 0.36),
                          cardboard, tape, coll, rng)
    objs += soil_bag("Soil_0", (1.25, D - 0.62, 0.0), bag_m, coll, rng)
    objs += soil_bag("Soil_1", (1.28, D - 0.64, 0.11), bag_m, coll, rng)
    objs += watering_can(zinc, coll, (1.85, 1.75, 0.0), math.radians(200))
    # hose: right wall above the bench end, coil parallel to the wall
    objs += hose(hose_m, coll, (W - 0.03, 2.02, 1.88))
    bpy.data.objects["Hose"].rotation_euler.z = math.radians(-90)
    # tools lean in the back-right corner, between the bench and the hose (lean towards +y = against the back wall)
    objs += spade(shelf_m, steel, coll, (2.28, D - 0.28, 0.0), -13.0, 0.0)
    for k, x in enumerate((0.85, 0.95, 1.05)):
        objs += jar(f"Jar_{k}", (x, D - 0.10, 1.68 + BOARD), jar_glass, zinc, coll)
    objs += stool(bench_m, coll, (2.02, 1.55))
    objs += floor_stains(coll, rng)
    objs += conduit(pvc, coll)

    # niveau 3 aging layer on everything built here (dirt in corners, worn edges, dust on tops); indoors no rain/moss
    meshes = [o for o in objs if o.type in ("MESH", "CURVE")]
    for m in {s.material for o in meshes for s in o.material_slots if s.material}:
        if m.node_tree.nodes.get("BSDF_PRINCIPLED") is None and not any(n.type == "BSDF_PRINCIPLED"
                                                                         for n in m.node_tree.nodes):
            continue
        if m.get("glass") or m.name.startswith(("Bulb", "Cord", "Porcelain", "Shed_felt")):
            continue
        age.wrap_material(m)
        age.set_age(m, 0.6, rain=0.0, moss=0.0, grey=0.0, fresh=0.0)
    objs += crates(coll, rng)
    objs += outside(coll, rng)

    # self-checks: real sizes
    assert abs(W - 3.0) < 1e-6 and abs(D - 2.4) < 1e-6
    lux = light_check()
    print(f"[shed] {len(objs)} objects; bulb {BULB_LM:.0f} lm -> {BULB_LM / LM_PER_W:.2f} W, ~{lux:.0f} lux on the bench")

    out = pathlib.Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.file.make_paths_relative()
    bpy.ops.wm.save_as_mainfile(filepath=str(out), relative_remap=True)
    print("[shed] saved", out)


def light_check():
    """Illuminance from the bulb at the bench top straight below-ish: E = I / d^2 * cos (I = flux / 4 pi)."""
    p = Vector(((BENCH["x0"] + BENCH["x1"]) / 2, (BENCH["y0"] + BENCH["y1"]) / 2, BENCH["z"]))
    v = BULB_POS - p
    e = BULB_LM / (4 * math.pi) / v.length_squared * (v.z / v.length)
    assert 5 < e < 100, e   # a bare 60 W bulb ~1.3 m away, at an angle: ~10-30 lux (an office desk has 500)
    return e


if __name__ == "__main__":
    build(parse())
