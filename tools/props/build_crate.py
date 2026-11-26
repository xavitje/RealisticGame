"""Niveau 1: old slatted wooden crate, 60 x 40 x 40 cm (L x D x H), real scale, origin at bottom centre.

Run:
  blender -b --factory-startup -P tools/props/build_crate.py -- [--seed N] [--plain]
Output: assets/props/crate_old.blend (root empty "Crate", everything else parented to it).
--plain builds the "before" version: same boards, no bevels, no irregularities, flat untextured wood colour.

Construction (like a fruit/supermarket crate): 4 corner posts, 3 horizontal slats per side, 4 bottom slats, nails.
Texture: Poly Haven "rough_wood" (CC0, 50 x 50 cm), fetched with tools/fetch_assets.py --tex rough_wood.
"""
import argparse
import math
import pathlib
import random
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Vector, noise

ROOT = pathlib.Path(__file__).resolve().parents[2]
TEX_DIR = ROOT / "assets" / "textures" / "rough_wood"
OUT = ROOT / "assets" / "props" / "crate_old.blend"

L, D, H = 0.60, 0.40, 0.40      # outer size (m)
POST = 0.040                    # corner post section
T = 0.015                       # slat thickness
SIDE_SLATS = 3
BOTTOM_SLATS = 4
TEX_SIZE = 0.50                 # rough_wood covers 50 cm
TEX_RES = "4k"                  # 4k over 50 cm = 8 px/mm, sharp enough for the 100 mm macro camera
BEVEL = 0.0025                  # 2.5 mm rounded edges (sawn wood, worn)
STEP_LEN, STEP_SEC = 0.005, 0.0012  # mesh resolution along the grain / across the section (chips need it)
CHIP_BAND = 0.006               # chips and tear-outs only within 6 mm of an edge
CHIP_MAX = 0.003                # deepest chip 3 mm
NAIL_R = 0.0032


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--plain", action="store_true", help="'before' version: sharp boxes, flat colour")
    ap.add_argument("--out", default=str(OUT))
    return ap.parse_args(argv)


# ---------------------------------------------------------------- materials
def sock(sockets, name):
    """Mix node has float/vector/colour sockets with the same name; take the colour one."""
    return next(x for x in sockets if x.name == name and x.type == "RGBA")


def tex(nodes, name, colorspace):
    p = TEX_DIR / name
    if not p.exists():
        sys.exit(f"missing {p}; run: python tools/fetch_assets.py --tex rough_wood --res {TEX_RES}")
    n = nodes.new("ShaderNodeTexImage")
    n.image = bpy.data.images.load(str(p))
    n.image.colorspace_settings.name = colorspace
    return n


def wood_material():
    m = bpy.data.materials.new("Wood_RoughOld")
    m.use_nodes = True
    nt, nodes, links = m.node_tree, m.node_tree.nodes, m.node_tree.links
    bsdf = nodes["Principled BSDF"]
    uv = nodes.new("ShaderNodeUVMap")
    info = nodes.new("ShaderNodeObjectInfo")

    # per-board UV offset so no two boards show the same patch of the texture
    off = nodes.new("ShaderNodeCombineXYZ")
    mul = nodes.new("ShaderNodeMath"); mul.operation = "MULTIPLY"; mul.inputs[1].default_value = 37.0
    links.new(info.outputs["Random"], mul.inputs[0])
    links.new(mul.outputs[0], off.inputs["X"])
    add = nodes.new("ShaderNodeVectorMath"); add.operation = "ADD"
    links.new(uv.outputs["UV"], add.inputs[0]); links.new(off.outputs[0], add.inputs[1])
    vec = add.outputs[0]

    diff = tex(nodes, f"rough_wood_diff_{TEX_RES}.jpg", "sRGB")
    rough = tex(nodes, f"rough_wood_rough_{TEX_RES}.jpg", "Non-Color")
    nor = tex(nodes, f"rough_wood_nor_gl_{TEX_RES}.jpg", "Non-Color")
    ao = tex(nodes, f"rough_wood_ao_{TEX_RES}.jpg", "Non-Color")
    disp = tex(nodes, f"rough_wood_disp_{TEX_RES}.png", "Non-Color")
    for n in (diff, rough, nor, ao, disp):
        links.new(vec, n.inputs["Vector"])

    # per-board tint: boards from different trees/ages are never the same colour
    hsv = nodes.new("ShaderNodeHueSaturation")
    vmap = nodes.new("ShaderNodeMapRange"); vmap.inputs["To Min"].default_value = 0.80; vmap.inputs["To Max"].default_value = 1.15
    links.new(info.outputs["Random"], vmap.inputs["Value"])
    links.new(vmap.outputs["Result"], hsv.inputs["Value"])
    hmap = nodes.new("ShaderNodeMapRange"); hmap.inputs["To Min"].default_value = 0.485; hmap.inputs["To Max"].default_value = 0.515
    rnd2 = nodes.new("ShaderNodeMath"); rnd2.operation = "FRACT"
    m2 = nodes.new("ShaderNodeMath"); m2.operation = "MULTIPLY"; m2.inputs[1].default_value = 7.13
    links.new(info.outputs["Random"], m2.inputs[0]); links.new(m2.outputs[0], rnd2.inputs[0])
    links.new(rnd2.outputs[0], hmap.inputs["Value"]); links.new(hmap.outputs["Result"], hsv.inputs["Hue"])
    links.new(diff.outputs["Color"], hsv.inputs["Color"])

    # texture AO: only micro cavities the geometry doesn't have; half strength, the path tracer does the rest
    aomix = nodes.new("ShaderNodeMix"); aomix.data_type = "RGBA"; aomix.blend_type = "MULTIPLY"
    aomix.inputs["Factor"].default_value = 0.5
    links.new(hsv.outputs["Color"], sock(aomix.inputs, "A")); links.new(ao.outputs["Color"], sock(aomix.inputs, "B"))

    # grime: a little darker towards the bottom of the crate (object Z of the root is not available per board,
    # so use world Z; the crate stands on the ground at z=0)
    geo = nodes.new("ShaderNodeNewGeometry")
    sep = nodes.new("ShaderNodeSeparateXYZ"); links.new(geo.outputs["Position"], sep.inputs[0])
    gmap = nodes.new("ShaderNodeMapRange"); gmap.inputs["From Min"].default_value = 0.0; gmap.inputs["From Max"].default_value = 0.12
    gmap.inputs["To Min"].default_value = 0.35; gmap.inputs["To Max"].default_value = 0.0
    links.new(sep.outputs["Z"], gmap.inputs["Value"])
    grime = nodes.new("ShaderNodeMix"); grime.data_type = "RGBA"; grime.blend_type = "MULTIPLY"
    sock(grime.inputs, "B").default_value = (0.45, 0.40, 0.33, 1.0)
    links.new(gmap.outputs["Result"], grime.inputs["Factor"])
    links.new(sock(aomix.outputs, "Result"), sock(grime.inputs, "A"))

    # END GRAIN (saw cuts at the board ends): growth rings around a heart that lies outside the board,
    # like in a real log; darker and rougher than side grain. Mask = object-space normal along X (board length).
    tc = nodes.new("ShaderNodeTexCoord")
    sepn = nodes.new("ShaderNodeSeparateXYZ"); links.new(tc.outputs["Normal"], sepn.inputs[0])
    absn = nodes.new("ShaderNodeMath"); absn.operation = "ABSOLUTE"; links.new(sepn.outputs["X"], absn.inputs[0])
    endm = nodes.new("ShaderNodeMapRange"); endm.inputs["From Min"].default_value = 0.65
    endm.inputs["From Max"].default_value = 0.9
    links.new(absn.outputs[0], endm.inputs["Value"])
    heart = nodes.new("ShaderNodeCombineXYZ")  # heart offset per board: +-14 cm (Y), +-11 cm (Z)
    for axis, k, mulk in (("Y", 0.14, 13.7), ("Z", 0.11, 29.3)):
        mk = nodes.new("ShaderNodeMath"); mk.operation = "MULTIPLY"; mk.inputs[1].default_value = mulk
        fr = nodes.new("ShaderNodeMath"); fr.operation = "FRACT"
        ma = nodes.new("ShaderNodeMath"); ma.operation = "MULTIPLY_ADD"
        ma.inputs[1].default_value = 2 * k; ma.inputs[2].default_value = -k
        links.new(info.outputs["Random"], mk.inputs[0]); links.new(mk.outputs[0], fr.inputs[0])
        links.new(fr.outputs[0], ma.inputs[0]); links.new(ma.outputs[0], heart.inputs[axis])
    hadd = nodes.new("ShaderNodeVectorMath"); hadd.operation = "ADD"
    links.new(tc.outputs["Object"], hadd.inputs[0]); links.new(heart.outputs[0], hadd.inputs[1])
    rings = nodes.new("ShaderNodeTexWave"); rings.wave_type = "RINGS"; rings.rings_direction = "X"
    rings.wave_profile = "SAW"
    rings.inputs["Scale"].default_value = 70.0      # ring period 2*pi/(20*70) = 4.5 mm
    rings.inputs["Distortion"].default_value = 3.0
    rings.inputs["Detail"].default_value = 3.0
    rings.inputs["Detail Scale"].default_value = 1.5
    links.new(hadd.outputs[0], rings.inputs["Vector"])
    late = nodes.new("ShaderNodeMapRange")          # thin dark latewood band at the end of each ring
    late.inputs["From Min"].default_value = 0.75; late.inputs["From Max"].default_value = 1.0
    late.inputs["To Min"].default_value = 1.0; late.inputs["To Max"].default_value = 0.55
    links.new(rings.outputs["Fac"], late.inputs["Value"])
    tint = nodes.new("ShaderNodeCombineColor")      # end grain absorbs more: darker and a bit warmer
    for ch, k in (("Red", 0.80), ("Green", 0.74), ("Blue", 0.66)):
        mm = nodes.new("ShaderNodeMath"); mm.operation = "MULTIPLY"; mm.inputs[1].default_value = k
        links.new(late.outputs["Result"], mm.inputs[0]); links.new(mm.outputs[0], tint.inputs[ch])
    endcol = nodes.new("ShaderNodeMix"); endcol.data_type = "RGBA"; endcol.blend_type = "MULTIPLY"
    endcol.inputs["Factor"].default_value = 1.0
    links.new(sock(grime.outputs, "Result"), sock(endcol.inputs, "A"))
    links.new(tint.outputs["Color"], sock(endcol.inputs, "B"))
    basemix = nodes.new("ShaderNodeMix"); basemix.data_type = "RGBA"
    links.new(endm.outputs["Result"], basemix.inputs["Factor"])
    links.new(sock(grime.outputs, "Result"), sock(basemix.inputs, "A"))
    links.new(sock(endcol.outputs, "Result"), sock(basemix.inputs, "B"))
    links.new(sock(basemix.outputs, "Result"), bsdf.inputs["Base Color"])

    # roughness: raw weathered wood is very matte; keep the map's variation, lift it a bit; end grain 0.95
    rmap = nodes.new("ShaderNodeMapRange"); rmap.inputs["To Min"].default_value = 0.62; rmap.inputs["To Max"].default_value = 0.95
    links.new(rough.outputs["Color"], rmap.inputs["Value"])
    rend = nodes.new("ShaderNodeMix"); rend.data_type = "FLOAT"
    next(x for x in rend.inputs if x.name == "B" and x.type == "VALUE").default_value = 0.95
    links.new(endm.outputs["Result"], rend.inputs["Factor"])
    links.new(rmap.outputs["Result"], next(x for x in rend.inputs if x.name == "A" and x.type == "VALUE"))
    links.new(next(x for x in rend.outputs if x.type == "VALUE"), bsdf.inputs["Roughness"])

    nmap = nodes.new("ShaderNodeNormalMap"); nmap.inputs["Strength"].default_value = 1.0
    links.new(nor.outputs["Color"], nmap.inputs["Color"])
    bump = nodes.new("ShaderNodeBump"); bump.inputs["Distance"].default_value = 0.002
    if "Strength" in bump.inputs:
        bump.inputs["Strength"].default_value = 0.6
    links.new(disp.outputs["Color"], bump.inputs["Height"]); links.new(nmap.outputs["Normal"], bump.inputs["Normal"])
    rb = nodes.new("ShaderNodeMath"); rb.operation = "MULTIPLY"  # rings slightly raised (latewood is harder)
    links.new(late.outputs["Result"], rb.inputs[0]); links.new(endm.outputs["Result"], rb.inputs[1])
    bump2 = nodes.new("ShaderNodeBump"); bump2.inputs["Distance"].default_value = 0.0003
    links.new(rb.outputs[0], bump2.inputs["Height"]); links.new(bump.outputs["Normal"], bump2.inputs["Normal"])
    links.new(bump2.outputs["Normal"], bsdf.inputs["Normal"])
    bsdf.inputs["Specular IOR Level"].default_value = 0.4  # dry wood: weak specular
    return m


def plain_material():
    m = bpy.data.materials.new("Wood_Plain")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.32, 0.22, 0.13, 1.0)
    b.inputs["Roughness"].default_value = 0.5
    return m


def nail_material():
    m = bpy.data.materials.new("Nail_Steel")
    m.use_nodes = True
    nodes, links = m.node_tree.nodes, m.node_tree.links
    b = nodes["Principled BSDF"]
    noise = nodes.new("ShaderNodeTexNoise"); noise.inputs["Scale"].default_value = 900.0
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.30, 0.29, 0.28, 1)   # grey steel
    ramp.color_ramp.elements[1].color = (0.22, 0.10, 0.04, 1)   # rust
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = 0.45, 0.6
    links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Metallic"].default_value = 0.8
    b.inputs["Roughness"].default_value = 0.55
    return m


# ---------------------------------------------------------------- geometry
def dense_box(bm, size, steps):
    """Cube scaled to size, cut into an all-quad grid of about steps[i] metres along each axis."""
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    for axis in range(3):
        cuts = max(1, round(size[axis] / steps[axis])) - 1
        edges = [e for e in bm.edges if abs((e.verts[0].co - e.verts[1].co)[axis]) > 1e-7]
        if cuts:
            bmesh.ops.subdivide_edges(bm, edges=edges, cuts=cuts, use_grid_fill=True)


def wear(co, h, rng):
    """Box -> worn board, on an (N, 3) array of box-surface points (half extents h, length along X):
    rounded edges (radius per board), chips/tear-outs along the grain near edges (deeper near the ends,
    where crates get knocked), ends sawn slightly out of square with a rough saw surface."""
    h = np.asarray(h)
    seed = Vector([rng.uniform(-100, 100) for _ in range(3)])
    # rounded box: every point is pulled onto a box with corner radius r
    r = BEVEL * rng.uniform(0.7, 1.4)
    inner = np.clip(co, -(h - r), h - r)
    d = co - inner
    n = np.linalg.norm(d, axis=1, keepdims=True)
    on = n[:, 0] > 1e-9
    co[on] = inner[on] + d[on] / n[on] * r
    # chips: distance to the nearest edge = second-smallest distance to a face
    dist = np.sort(h - np.abs(co), axis=1)[:, 1]
    near_end = np.clip((np.abs(co[:, 0]) - (h[0] - 0.03)) / 0.03, 0, 1)  # 0..1 over the last 3 cm
    band = np.clip(1 - dist / CHIP_BAND, 0, 1)
    idx = np.nonzero(band > 0)[0]
    depth = np.zeros(len(co))
    for i in idx:
        x, y, z = co[i]
        v = noise.noise(Vector((x * 25, y * 140, z * 140)) + seed)  # stretched along the grain: splintery tear-outs
        thr = 0.30 - 0.25 * near_end[i]
        depth[i] = min(CHIP_MAX, max(0.0, (v - thr) * 0.02)) * band[i]  # steep ramp = sharp chip walls
    if idx.size:
        inward = np.clip(co[idx], -(h - CHIP_BAND), h - CHIP_BAND) - co[idx]
        inward /= np.maximum(np.linalg.norm(inward, axis=1, keepdims=True), 1e-9)
        co[idx] += inward * depth[idx, None]
    # ends: out of square (up to +-2 deg both ways) + rough saw surface (+-0.3 mm), faded in along the length
    t = co[:, 0] / h[0]
    for sign in (1, -1):
        a, b = (math.tan(math.radians(rng.uniform(-2, 2))) for _ in range(2))
        sd = Vector([rng.uniform(-100, 100) for _ in range(3)])
        m = t * sign > 0
        off = a * co[m, 1] + b * co[m, 2]
        off += 0.0003 * np.array([noise.noise(Vector((0, y * 300, z * 300)) + sd) for y, z in co[m, 1:]])
        co[m, 0] += t[m] * off
    return co


def board(name, length, width, thick, rng, plain):
    """Board with its LENGTH along local X, width along Y, thickness along Z, centred.
    UVs: wood grain (texture V axis) follows local X; 1 UV unit = TEX_SIZE metres."""
    if not plain:  # sawn boards are never exactly to size
        length += rng.uniform(-0.003, 0.003)
        width += rng.uniform(-0.002, 0.002)
        thick += rng.uniform(-0.0008, 0.0008)
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    if plain:
        bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, vec=(length, width, thick), verts=bm.verts)
    else:
        dense_box(bm, (length, width, thick), (STEP_LEN, STEP_SEC, STEP_SEC))
    uvl = bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        n = f.normal
        ax = max(range(3), key=lambda i: abs(n[i]))
        for lp in f.loops:
            co = lp.vert.co
            if ax == 0:      # end grain
                u, v = co.y, co.z
            elif ax == 1:    # edge face
                u, v = co.z, co.x
            else:            # wide face
                u, v = co.y, co.x
            lp[uvl].uv = (u / TEX_SIZE, v / TEX_SIZE)
    bm.to_mesh(me)
    bm.free()
    if not plain:
        co = np.empty(len(me.vertices) * 3)
        me.vertices.foreach_get("co", co)
        co = wear(co.reshape(-1, 3), (length / 2, width / 2, thick / 2), rng)
        me.vertices.foreach_set("co", co.ravel())
        me.update()
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    for p in me.polygons:
        p.use_smooth = True
    if not plain:
        # irregular surface: sub-millimetre waviness + slight warp along the length
        t = bpy.data.textures.new(name + "_noise", "CLOUDS")
        t.noise_scale = 0.08
        dis = o.modifiers.new("Uneven", "DISPLACE")
        dis.texture = t
        dis.texture_coords = "GLOBAL"
        dis.strength = 0.0012
        dis.mid_level = 0.5
        bow = o.modifiers.new("Warp", "SIMPLE_DEFORM")
        bow.deform_method = "BEND"
        bow.deform_axis = "Y"
        bow.angle = math.radians(rng.uniform(-1.2, 1.2))
    return o


def place(o, loc, rot, rng, plain, jitter_mm=1.5, jitter_deg=0.6):
    if not plain:
        loc = [c + rng.uniform(-jitter_mm, jitter_mm) / 1000 for c in loc]
        rot = [r + math.radians(rng.uniform(-jitter_deg, jitter_deg)) for r in rot]
    o.location = loc
    o.rotation_euler = rot


def nail(name, loc, normal, mat, rng):
    bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=NAIL_R * rng.uniform(0.9, 1.1), depth=0.0012)
    o = bpy.context.active_object
    o.name = name
    o.rotation_euler = Vector(normal).to_track_quat("Z", "X" if abs(normal[1]) > 0.5 else "Y").to_euler()
    o.location = Vector(loc) + Vector(normal) * (0.0004 + rng.uniform(-0.0003, 0.0003))  # some sit proud, some sunk
    bev = o.modifiers.new("Bevel", "BEVEL"); bev.width = 0.0005; bev.segments = 2
    for p in o.data.polygons:
        p.use_smooth = True
    o.data.materials.append(mat)
    return o


def build(a):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rng = random.Random(a.seed)
    wood = plain_material() if a.plain else wood_material()
    steel = nail_material()
    root = bpy.data.objects.new("Crate", None)
    bpy.context.collection.objects.link(root)
    parts = []

    def add(o, mat):
        o.data.materials.clear(); o.data.materials.append(mat); o.parent = root; parts.append(o)

    # bottom slats along X, spread over the depth
    bw = 0.085
    for i in range(BOTTOM_SLATS):
        y = -D / 2 + bw / 2 + i * (D - bw) / (BOTTOM_SLATS - 1)
        o = board(f"Bottom_{i}", L, bw, T, rng, a.plain); add(o, wood)
        place(o, (0, y, T / 2), (0, 0, 0), rng, a.plain)

    # corner posts, standing on the bottom slats, inside the side slats
    ph = H - T
    for i, (sx, sy) in enumerate([(-1, -1), (1, -1), (1, 1), (-1, 1)]):
        o = board(f"Post_{i}", ph, POST, POST, rng, a.plain); add(o, wood)
        place(o, (sx * (L / 2 - T - POST / 2), sy * (D / 2 - T - POST / 2), T + ph / 2),
              (0, math.radians(90), 0), rng, a.plain, jitter_deg=0.3)

    # side slats: long sides (along X, outermost) and short sides (along Y, between the long ones)
    sw = 0.110
    gap = (ph - SIDE_SLATS * sw) / (SIDE_SLATS - 1)
    nails = []
    for k in range(SIDE_SLATS):
        z = T + sw / 2 + k * (sw + gap)
        for sy in (-1, 1):
            o = board(f"Long_{'F' if sy < 0 else 'B'}{k}", L, sw, T, rng, a.plain); add(o, wood)
            place(o, (0, sy * (D / 2 - T / 2), z), (math.radians(90), 0, 0), rng, a.plain)
            for sx in (-1, 1):
                for dz in (-0.03, 0.03):
                    nails.append(((sx * (L / 2 - T - POST / 2), sy * D / 2, z + dz), (0, sy, 0)))
        for sx in (-1, 1):
            o = board(f"Short_{'L' if sx < 0 else 'R'}{k}", D - 2 * T, sw, T, rng, a.plain); add(o, wood)
            place(o, (sx * (L / 2 - T / 2), 0, z), (math.radians(90), 0, math.radians(90)), rng, a.plain)
            for sy in (-1, 1):
                for dz in (-0.03, 0.03):
                    nails.append(((sx * L / 2, sy * (D / 2 - T - POST / 2), z + dz), (sx, 0, 0)))
    if not a.plain:
        for i, (loc, n) in enumerate(nails):
            loc = [c + rng.uniform(-0.004, 0.004) * (1 - abs(nc)) for c, nc in zip(loc, n)]
            o = nail(f"Nail_{i}", loc, n, steel, rng); o.parent = root; parts.append(o)

    # self-check: real-world size of the evaluated crate (incl. bevels/warp) must stay 60 x 40 x 40 cm (+-1 cm)
    dg = bpy.context.evaluated_depsgraph_get()
    pts, faces = [], 0
    for o in parts:
        e = o.evaluated_get(dg)
        m = e.to_mesh()
        c = np.empty(len(m.vertices) * 3)
        m.vertices.foreach_get("co", c)
        mw = np.array(e.matrix_world)
        pts.append(c.reshape(-1, 3) @ mw[:3, :3].T + mw[:3, 3])
        faces += len(m.polygons)
        e.to_mesh_clear()
    pts = np.concatenate(pts)
    lo, hi = Vector(pts.min(axis=0)), Vector(pts.max(axis=0))
    size = hi - lo
    print(f"[crate] {faces} faces")
    print(f"[crate] {len(parts)} parts, size {size.x*100:.1f} x {size.y*100:.1f} x {size.z*100:.1f} cm, "
          f"lowest point {lo.z*1000:.1f} mm, lifted onto the ground")
    assert all(abs(s - t) < 0.012 for s, t in zip(size, (L, D, H))), "crate is not 60x40x40 cm"
    root.location.z = -lo.z  # jittered bottom boards: lowest point exactly on the ground

    out = pathlib.Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.file.make_paths_relative()
    bpy.ops.wm.save_as_mainfile(filepath=str(out), relative_remap=True)


build(parse_args())
