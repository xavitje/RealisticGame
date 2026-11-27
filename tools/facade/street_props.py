"""Niveau 5 round 2: what makes a canal street a street - elm trees along the water, Amsterdammertjes (bollards),
bicycles, lamp posts and a houseboat. All procedural, real sizes, no brands.

Import: sys.path.insert(0, "tools/facade"); import street_props as sp; sp.populate(coll, length, rng, quay=5.0)
Sizes: elms 12-16 m, trunk 0.45-0.6 m; bollard 0.90 m (cast iron, Amsterdam red-brown); Dutch city bike wheelbase 1.15 m,
28" wheels (0.70 m); lamp post 4.5 m; houseboat 15 x 4.2 m.
"""
import math
import pathlib
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "room"))
import build_shed as bs  # noqa: E402


def _curve(name, splines, mat, coll, bevel=1.0, res=2):
    """splines: list of [(x, y, z, radius), ...] -> one curve object with per-point radius (bevel_depth x radius)."""
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions, cu.bevel_depth, cu.bevel_resolution, cu.use_fill_caps = "3D", bevel, res, True
    for pts in splines:
        sp = cu.splines.new("POLY")
        sp.points.add(len(pts) - 1)
        for p, (x, y, z, r) in zip(sp.points, pts):
            p.co, p.radius = (x, y, z, 1.0), r
    o = bs.link(bpy.data.objects.new(name, cu), coll)
    o.data.materials.append(mat)
    return o


# ---------------------------------------------------------------------------- materials


def materials():
    if all(n in bpy.data.materials for n in ("Prop_bark", "Prop_leaf", "Prop_bollard", "Prop_rubber", "Prop_chrome",
                                             "Prop_pole", "Prop_hull")):
        return {k: bpy.data.materials[n] for k, n in (("bark", "Prop_bark"), ("leaf", "Prop_leaf"), ("iron", "Prop_bollard"),
                                                       ("rubber", "Prop_rubber"), ("chrome", "Prop_chrome"),
                                                       ("pole", "Prop_pole"), ("hull", "Prop_hull"))}
    m = dict(bark=bark_material(),
             leaf=leaf_material(),
             iron=bs.lib("metaal_geverfd", "Prop_bollard", color=(0.22, 0.045, 0.03), wear=0.45, rust=0.35, paint=1.0,
                         dirt=0.3),
             rubber=bs.simple("Prop_rubber", (0.02, 0.02, 0.02), 0.6),
             chrome=bs.simple("Prop_chrome", (0.6, 0.6, 0.6), 0.25, metallic=1.0),
             pole=bs.lib("metaal_geverfd", "Prop_pole", color=(0.03, 0.06, 0.04), wear=0.25, rust=0.15, paint=1.0),
             hull=bs.lib("metaal_geverfd", "Prop_hull", color=(0.05, 0.05, 0.06), wear=0.5, rust=0.5, paint=1.0))
    return m


def bark_material():
    """Elm bark from two CC0 scans instead of one procedural pattern: furrowed bark (bark_willow_02, 2.15 m, close to
    an elm's interlaced ridges) and, in patches, mossy bark with lichen (jolcham_oak_bark_01): more of it low on the
    trunk and on the shaded side. Box-projected in object space (no UVs needed on curves), relief from the height map,
    every tree a slightly different shade (Object Info random)."""
    m = bpy.data.materials.new("Prop_bark")
    m.use_nodes = True
    nt = m.node_tree
    g = bs.matlib.G(nt)
    co = g.n("TexCoord").outputs["Object"]
    rnd = g.n("ObjectInfo").outputs["Random"]

    def scan(tex_id, size_u, size_v):
        d = ROOT / "assets" / "textures" / tex_id
        vec = g.n("Mapping", {"Vector": co, "Location": (0.0, 0.0, 0.0), "Scale": (1 / size_u, 1 / size_u, 1 / size_v)}).outputs[0]
        out = {}
        for key, cs in (("diff", "sRGB"), ("rough", "Non-Color"), ("disp", "Non-Color")):
            node = g.n("TexImage", {"Vector": vec}, projection="BOX", projection_blend=0.35)
            node.image = bpy.data.images.load(str(next(d.glob(f"{tex_id}_{key}_*.*"))), check_existing=True)
            node.image.colorspace_settings.name = cs
            out[key] = node.outputs["Color"]
        return out
    a = scan("bark_willow_02", 2.15, 2.15)
    b = scan("jolcham_oak_bark_01", 1.0, 2.0)
    pos = g.n("NewGeometry").outputs["Position"]
    nrm = g.n("NewGeometry").outputs["Normal"]
    z = g.n("SeparateXYZ", {0: pos}).outputs[2]
    ny = g.n("SeparateXYZ", {0: nrm}).outputs[1]
    moss = g.math("ADD", g.math("ADD", g.math("MULTIPLY", g.ramp(z, 2.0, 0.0), 0.45), g.math("MULTIPLY", g.ramp(ny, -0.2, 0.8), 0.3)),
                  g.math("MULTIPLY", g.ramp(g.noise(pos, 0.9, detail=3.0), 0.3, 0.7), 0.6))
    mask = g.ramp(moss, 0.7, 0.9)
    col = g.mix(mask, a["diff"], b["diff"])
    tint = g.n("CombineXYZ", {0: g.math("ADD", 0.9, g.math("MULTIPLY", rnd, 0.2)), 1: 0.95,
                              2: g.math("ADD", 0.85, g.math("MULTIPLY", rnd, 0.2))}).outputs[0]
    col = g.n("VectorMath", {0: col, 1: tint}, operation="MULTIPLY").outputs[0]
    col = g.n("VectorMath", {0: col, "Scale": 0.55}, operation="SCALE").outputs[0]   # N6 r3: the willow scan is too light
    alg = g.math("MULTIPLY", g.ramp(g.noise(pos, 2.5, detail=5.0, rough=0.6), 0.45, 0.65),
                 g.math("ADD", g.ramp(z, 3.0, 0.2), g.ramp(ny, 0.0, 0.9)))
    col = g.mix(g.math("MINIMUM", alg, 0.85), col, (0.035, 0.05, 0.02))
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    g.feed(bsdf.inputs["Base Color"], col)
    g.feed(bsdf.inputs["Roughness"], g.n("SeparateColor", {0: g.mix(mask, a["rough"], b["rough"])}).outputs[0])
    h = g.n("SeparateColor", {0: g.mix(mask, a["disp"], b["disp"])}).outputs[0]
    g.feed(bsdf.inputs["Normal"], g.n("Bump", {"Height": h, "Strength": 1.0, "Distance": 0.015}).outputs[0])
    return m


def leaf_material():
    m = bpy.data.materials.new("Prop_leaf")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(str(ROOT / "assets" / "decals" / "leaves_elm.png"), check_existing=True)
    b = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(tex.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.55
    tr = nt.nodes.new("ShaderNodeBsdfTranslucent")      # sun shines through leaves: yellow-green glow
    hs = nt.nodes.new("ShaderNodeHueSaturation")
    hs.inputs["Saturation"].default_value, hs.inputs["Value"].default_value = 1.3, 1.4
    nt.links.new(tex.outputs["Color"], hs.inputs["Color"])
    nt.links.new(hs.outputs[0], tr.inputs["Color"])
    mx = nt.nodes.new("ShaderNodeMixShader")
    mx.inputs[0].default_value = 0.3
    nt.links.new(b.outputs[0], mx.inputs[1])
    nt.links.new(tr.outputs[0], mx.inputs[2])
    tp = nt.nodes.new("ShaderNodeBsdfTransparent")
    a = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(tex.outputs["Alpha"], a.inputs[0])
    nt.links.new(tp.outputs[0], a.inputs[1])
    nt.links.new(mx.outputs[0], a.inputs[2])
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(a.outputs[0], out.inputs["Surface"])
    return m


# ---------------------------------------------------------------------------- tree


def leaf_cards(mats, coll):
    """Four leaf-card objects (one per twig texture) in a collection, picked at random by the particle systems."""
    if "LeafCards" in bpy.data.collections:
        return bpy.data.collections["LeafCards"]
    lc = bpy.data.collections.new("LeafCards")       # not linked to the scene: only used as instances
    base = mats["leaf"]
    for n, img in enumerate(("leaves_elm.png", "leaves_elm_0.png", "leaves_elm_1.png", "leaves_elm_2.png")):
        m = base.copy()
        m.name = f"Prop_leaf_{n}"
        next(nd for nd in m.node_tree.nodes if nd.type == "TEX_IMAGE").image = bpy.data.images.load(
            str(ROOT / "assets" / "decals" / img), check_existing=True)
        cbm = bmesh.new()
        # a card bent along its length (twigs are not flat): 3 segments with a little curl
        vs = []
        for j in range(4):
            t = j / 3
            vs.append((cbm.verts.new((-0.3, 0.06 * math.sin(math.pi * t), 0.6 * t)),
                       cbm.verts.new((0.3, 0.06 * math.sin(math.pi * t), 0.6 * t))))
        uvl = cbm.loops.layers.uv.new("UVMap")
        for j in range(3):
            f = cbm.faces.new((vs[j][0], vs[j][1], vs[j + 1][1], vs[j + 1][0]))
            for lp, uv in zip(f.loops, ((0, j / 3), (1, j / 3), (1, (j + 1) / 3), (0, (j + 1) / 3))):
                lp[uvl].uv = uv
        me = bpy.data.meshes.new(f"LeafCard_{n}")
        cbm.to_mesh(me)
        cbm.free()
        me.materials.append(m)
        lc.objects.link(bpy.data.objects.new(f"LeafCard_{n}", me))
    return lc


def tree(name, base, rng, mats, coll):
    """Canal elm (iep), grown like a real one: a flared, slightly bent trunk of 3-4 m, then 3-5 limbs in a vase shape
    that fork four times (pipe model: children share the parent's cross-section, r_child = r * 0.72 / sqrt(n) * n^0.25),
    the outer branches arch out and droop under their own weight; leaf cards along the last two orders of twigs, not
    only at the tips, so the crown is full but you still see light and branches through it."""
    splines, leaf_pts = [], []
    age_f = rng.choice((0.55, 0.8, 1.0, 1.0, 1.1))   # young replanted trees between the old ones
    H = rng.uniform(13.0, 16.0) * age_f
    r0 = rng.uniform(0.24, 0.32) * age_f
    b = Vector(base)

    def grow(p, d, length, r, depth):
        n = 6
        pts = [(p.x, p.y, p.z, r)]
        q, dd = Vector(p), Vector(d)
        for i in range(1, n + 1):
            droop = 0.10 * (4 - depth) * (i / n)                   # outer, thinner branches sag
            dd = (dd + Vector((rng.uniform(-0.22, 0.22), rng.uniform(-0.22, 0.22),
                               rng.uniform(-0.06, 0.10) - droop))).normalized()
            q = q + dd * (length / n)
            pts.append((q.x, q.y, q.z, r * (1 - 0.35 * i / n)))
            if depth <= 1 and i >= 2:
                leaf_pts.append((q.copy(), 0.45 + 0.25 * depth))
        splines.append(pts)
        if depth == 0:
            leaf_pts.append((q.copy(), 0.6))
            return
        k = rng.choice((2, 2, 3))
        for j in range(k):
            axis = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), 0)).normalized()
            nd = Matrix.Rotation(math.radians(rng.uniform(20, 45)), 3, axis) @ dd
            nd.z = max(nd.z, -0.15 if depth <= 1 else 0.2)
            rc = r * 0.65 * 0.72 / math.sqrt(k) * k ** 0.25
            # children start a little below the end of the parent (forks are not all at the tip)
            start = Vector(pts[-1 - (j % 2)][:3])
            grow(start, nd.normalized(), length * rng.uniform(0.62, 0.78), max(rc, 0.006), depth - 1)

    trunk_h = rng.uniform(3.0, 4.0)
    lean = Vector((rng.uniform(-0.06, 0.06), rng.uniform(-0.14, -0.03), 1)).normalized()   # elms by the water lean out
    bend = Vector((rng.uniform(-0.1, 0.1), rng.uniform(-0.1, 0.1), 0))
    trunk = [(b.x, b.y, b.z - 0.3, r0 * 1.9), (b.x, b.y, b.z, r0 * 1.6), (b.x, b.y, b.z + 0.25, r0 * 1.2)]
    for t in (0.35, 0.7, 1.0):          # root flare at the foot, then a gently bent stem
        c = b + lean * trunk_h * t + bend * math.sin(math.pi * t)
        trunk.append((c.x, c.y, c.z, r0 * (1.05 - 0.2 * t)))
    splines.append(trunk)
    top = Vector(trunk[-1][:3])
    nl = rng.choice((3, 4, 4, 5))
    for k in range(nl):
        a = 2 * math.pi * k / nl + rng.uniform(-0.35, 0.35)
        d = Vector((math.cos(a) * rng.uniform(0.45, 0.75), math.sin(a) * rng.uniform(0.45, 0.75), 1.0)).normalized()
        grow(top - lean * rng.uniform(0.0, 0.6), d, (H - trunk_h) * 0.36, r0 * 0.62, 4)
    wood = _curve(name + "_wood", splines, mats["bark"], coll, res=3)
    # leaf cards: one emitter vertex per leaf point, the particle system puts cards around each one
    bm = bmesh.new()
    for p, s in leaf_pts:
        r = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=s)
        bmesh.ops.translate(bm, vec=p, verts=r["verts"])
    em = bs.mesh_obj(name + "_canopy", bm, mats["bark"], coll)
    em.show_instancer_for_render = False
    ps = em.modifiers.new("Leaves", "PARTICLE_SYSTEM").particle_system
    st = ps.settings
    st.type, st.count, st.hair_length = "HAIR", 26 * len(leaf_pts), 0.6
    st.emit_from, st.use_emit_random = "FACE", True
    st.render_type, st.instance_collection, st.use_collection_pick_random = "COLLECTION", leaf_cards(mats, coll), True
    st.particle_size, st.size_random = 0.75, 0.5
    st.use_advanced_hair, st.use_rotations = True, True
    st.rotation_mode, st.rotation_factor_random, st.phase_factor_random = "NOR", 0.8, 2.0
    ps.seed = rng.randint(0, 9999)
    print(f"[props] {name}: {len(splines)} branches, {len(leaf_pts)} leaf points, {st.count} cards")
    return [wood, em]


# ---------------------------------------------------------------------------- small street furniture


def bollard(name, loc, mats, coll):
    """Amsterdammertje: cast-iron post 0.90 m, tapered, with a collar and a rounded top (no city arms: no logos)."""
    return bs.lathe(name, [(0.0, 0.0), (0.075, 0.0), (0.07, 0.62), (0.08, 0.66), (0.08, 0.70), (0.06, 0.72),
                           (0.055, 0.84), (0.04, 0.89), (0.0, 0.90)], mats["iron"], loc, segs=20, coll=coll)


def bike(name, loc, yaw, lean, color, mats, coll, rng):
    """Dutch city bike (omafiets/opafiets): 28-inch wheels, upright bars, rear rack, mudguards. Local x = forward."""
    paint = bs.simple(f"{name}_paint", color, 0.35, noise=0.05)
    R = 0.35                                    # wheel radius (28")
    rear, front = Vector((-0.57, 0, R)), Vector((0.58, 0, R))
    bb = Vector((0.0, 0, 0.30))
    seat_top, head_top, head_low = Vector((-0.16, 0, 0.88)), Vector((0.42, 0, 0.92)), Vector((0.47, 0, 0.72))
    parts = []
    for k, c in (("r", rear), ("f", front)):
        tire = [[(c.x + R * math.cos(a), 0, c.z + R * math.sin(a), 0.019) for a in
                 (2 * math.pi * i / 48 for i in range(49))]]
        parts.append(_curve(f"{name}_tire{k}", tire, mats["rubber"], coll, res=3))
        spokes = [[(c.x, 0, c.z, 0.002), (c.x + (R - 0.02) * math.cos(a), 0, c.z + (R - 0.02) * math.sin(a), 0.002)]
                  for a in (2 * math.pi * i / 18 for i in range(18))]
        parts.append(_curve(f"{name}_spokes{k}", spokes, mats["chrome"], coll, res=1))
        guard = [[(c.x + (R + 0.05) * math.cos(a), 0, c.z + (R + 0.05) * math.sin(a), 0.03) for a in
                  (math.radians(d) for d in range(20, 170, 10))]]
        parts.append(_curve(f"{name}_guard{k}", guard, paint, coll, bevel=0.8, res=1))
    tubes = [[(*bb, 0.019), (*seat_top, 0.017)], [(*bb, 0.02), (*head_low, 0.02)], [(*seat_top, 0.015), (*head_top, 0.016)],
             [(*bb, 0.012), (*rear, 0.011)], [(*seat_top, 0.011), (*rear, 0.010)],
             [(*head_top, 0.017), (*head_low, 0.018), (*front, 0.012)],
             [(*head_top, 0.012), (head_top.x - 0.02, 0, 1.06, 0.012)]]
    parts.append(_curve(f"{name}_frame", tubes, paint, coll, res=2))
    bars = [[(0.30, -0.30, 1.04, 0.011), (0.40, -0.26, 1.06, 0.011), (head_top.x - 0.02, 0, 1.06, 0.011),
             (0.40, 0.26, 1.06, 0.011), (0.30, 0.30, 1.04, 0.011)]]
    parts.append(_curve(f"{name}_bars", bars, mats["chrome"], coll))
    for sgn in (-1, 1):
        parts.append(_curve(f"{name}_grip{sgn}", [[(0.30, sgn * 0.30, 1.04, 0.016), (0.24, sgn * 0.31, 1.035, 0.016)]],
                            mats["rubber"], coll))
    parts.append(_curve(f"{name}_seatpost", [[(*seat_top, 0.012), (seat_top.x - 0.03, 0, 0.98, 0.012)]], mats["chrome"],
                        coll))
    parts.append(bs.slab(f"{name}_saddle", (seat_top.x - 0.17, -0.09, 0.98), (seat_top.x + 0.08, 0.09, 1.04),
                         mats["rubber"], bevel=0.02, coll=coll))
    parts.append(bs.slab(f"{name}_rack", (rear.x - 0.18, -0.08, 0.78), (rear.x + 0.25, 0.08, 0.80), paint, coll=coll))
    root = bs.link(bpy.data.objects.new(name, None), coll)
    for o in parts:
        o.parent = root
    root.location = loc
    root.rotation_euler = (math.radians(lean), 0, yaw)
    return parts


def lamp_post(name, loc, mats, coll):
    return [bs.lathe(name, [(0, 0), (0.14, 0), (0.12, 0.6), (0.07, 0.75), (0.06, 4.2), (0.09, 4.25), (0.0, 4.26)],
                     mats["pole"], loc, segs=16, coll=coll),
            bs.lathe(name + "_head", [(0, 0), (0.06, 0), (0.18, 0.12), (0.20, 0.45), (0.24, 0.48), (0.10, 0.62),
                                      (0.0, 0.66)], mats["pole"], (loc[0], loc[1], loc[2] + 4.26), segs=16, coll=coll)]


def houseboat(name, x, y, mats, coll, rng):
    """Woonark: steel hull, wooden cabin with a row of windows, flat roof with pots."""
    L, Wd = rng.uniform(13, 17), rng.uniform(3.8, 4.4)
    zw = -1.55
    out = [bs.slab(name + "_hull", (x, y - Wd / 2, zw - 0.7), (x + L, y + Wd / 2, zw + 0.45), mats["hull"], bevel=0.05,
                   coll=coll)]
    cab = bs.lib("hout_geverfd", name + "_cabin", color=rng.choice(((0.10, 0.18, 0.16), (0.30, 0.18, 0.10),
                                                                     (0.12, 0.14, 0.20))), wear=0.2, dirt=0.35, paint=1.0)
    c0, c1, ch = x + 0.8, x + L - 0.8, zw + 0.45
    out.append(bs.slab(name + "_cabin", (c0, y - Wd / 2 + 0.35, ch), (c1, y + Wd / 2 - 0.35, ch + 2.0), cab, coll=coll))
    out.append(bs.slab(name + "_roof", (c0 - 0.15, y - Wd / 2 + 0.2, ch + 2.0), (c1 + 0.15, y + Wd / 2 - 0.2, ch + 2.12),
                       mats["hull"], coll=coll))
    glass = bpy.data.materials["Gevel_glass"]
    room = bpy.data.materials["Gevel_room"]
    n = int((c1 - c0) / 1.3)
    for i in range(n):
        wx = c0 + 0.4 + i * (c1 - c0 - 0.8) / n
        for face_y, sgn in ((y - Wd / 2 + 0.35, -1),):
            out.append(bs.slab(f"{name}_win{i}", (wx, face_y - 0.03, ch + 0.8), (wx + 0.8, face_y + 0.002, ch + 1.6),
                               room, coll=coll))
            out.append(bs.slab(f"{name}_wing{i}", (wx + 0.05, face_y - 0.035, ch + 0.85), (wx + 0.75, face_y - 0.03,
                                                                                            ch + 1.55), glass, coll=coll))
            white = bpy.data.materials.get(name + "_frame") or bs.simple(name + "_frame", (0.75, 0.74, 0.70), 0.4)
            for (a0, b0, a1, b1) in ((wx, ch + 0.8, wx + 0.8, ch + 0.86), (wx, ch + 1.54, wx + 0.8, ch + 1.6),
                                     (wx, ch + 0.8, wx + 0.06, ch + 1.6), (wx + 0.74, ch + 0.8, wx + 0.8, ch + 1.6)):
                out.append(bs.slab(f"{name}_fr{i}_{a0:.2f}_{b0:.2f}", (a0, face_y - 0.05, b0), (a1, face_y - 0.03, b1),
                                   white, coll=coll))
    pots = bs.simple(name + "_pot", (0.42, 0.17, 0.08), 0.85)
    green = bs.simple(name + "_plant", (0.05, 0.10, 0.03), 0.9, noise=0.4, scale=20)
    for k in range(rng.randint(3, 6)):
        px = c0 + rng.uniform(0.3, c1 - c0 - 0.3)
        out.append(bs.lathe(f"{name}_pot{k}", [(0, 0), (0.15, 0), (0.2, 0.3), (0, 0.3)], pots, (px, y, ch + 2.12),
                            segs=16, coll=coll))
        bm = bmesh.new()
        r = bmesh.ops.create_icosphere(bm, subdivisions=3, radius=rng.uniform(0.25, 0.45))
        for v in r["verts"]:
            v.co *= rng.uniform(0.8, 1.2)
        out.append(bs.mesh_obj(f"{name}_plant{k}", bm, green, coll))
        out[-1].location = (px, y, ch + 2.55)
    return out


def populate(coll, x_from, x_to, rng, quay=5.0):
    """Trees every 8-11 m along the water, bollards along the kerb, bikes against them, lamp posts, a houseboat."""
    mats = materials()
    out = []
    x = x_from + rng.uniform(1, 4)
    k = 0
    while x < x_to:
        out += tree(f"Elm_{k}", (x, -quay + 1.3, 0.0), rng, mats, coll)
        if k % 2 == 0:
            out += lamp_post(f"Lamp_{k}", (x + 4.5, -quay + 0.7, 0.0), mats, coll)
        x += rng.uniform(8.0, 11.0)
        k += 1
    x = x_from + 0.7
    b = 0
    while x < x_to:
        out.append(bollard(f"Bollard_{b}", (x, -1.95, 0.0), mats, coll))
        if rng.random() < 0.28:     # a bike leaning against the bollard row
            col = rng.choice(((0.02, 0.02, 0.02),) * 4 + ((0.25, 0.03, 0.02), (0.05, 0.10, 0.20), (0.55, 0.50, 0.40)))
            out += bike(f"Bike_{b}", (x + 0.6, -2.15, 0.0), math.radians(rng.uniform(-8, 8)), rng.uniform(6, 12), col,
                        mats, coll, rng)
        x += 1.6
        b += 1
    # houseboat(): built, but in round 2 it still read as a concrete box from across the canal; left out until it is better
    return out
