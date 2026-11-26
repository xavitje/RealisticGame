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
from mathutils import Matrix, Vector

ROOT = pathlib.Path(__file__).resolve().parents[2]
TEX_DIR = ROOT / "assets" / "textures" / "rough_wood"
OUT = ROOT / "assets" / "props" / "crate_old.blend"

L, D, H = 0.60, 0.40, 0.40      # outer size (m)
POST = 0.040                    # corner post section
T = 0.015                       # slat thickness
SIDE_SLATS = 3
BOTTOM_SLATS = 4
TEX_SIZE = 0.50                 # rough_wood covers 50 cm
BEVEL = 0.0025                  # 2.5 mm rounded edges (sawn wood, worn)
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
        sys.exit(f"missing {p}; run: python tools/fetch_assets.py --tex rough_wood")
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

    diff = tex(nodes, "rough_wood_diff_2k.jpg", "sRGB")
    rough = tex(nodes, "rough_wood_rough_2k.jpg", "Non-Color")
    nor = tex(nodes, "rough_wood_nor_gl_2k.jpg", "Non-Color")
    ao = tex(nodes, "rough_wood_ao_2k.jpg", "Non-Color")
    disp = tex(nodes, "rough_wood_disp_2k.png", "Non-Color")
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
    links.new(sock(grime.outputs, "Result"), bsdf.inputs["Base Color"])

    # roughness: raw weathered wood is very matte; keep the map's variation, lift it a bit
    rmap = nodes.new("ShaderNodeMapRange"); rmap.inputs["To Min"].default_value = 0.62; rmap.inputs["To Max"].default_value = 0.95
    links.new(rough.outputs["Color"], rmap.inputs["Value"]); links.new(rmap.outputs["Result"], bsdf.inputs["Roughness"])

    nmap = nodes.new("ShaderNodeNormalMap"); nmap.inputs["Strength"].default_value = 1.0
    links.new(nor.outputs["Color"], nmap.inputs["Color"])
    bump = nodes.new("ShaderNodeBump"); bump.inputs["Distance"].default_value = 0.002
    if "Strength" in bump.inputs:
        bump.inputs["Strength"].default_value = 0.6
    links.new(disp.outputs["Color"], bump.inputs["Height"]); links.new(nmap.outputs["Normal"], bump.inputs["Normal"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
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
def board(name, length, width, thick, rng, plain):
    """Box with its LENGTH along local X, width along Y, thickness along Z, centred.
    UVs: wood grain (texture V axis) follows local X; 1 UV unit = TEX_SIZE metres."""
    if not plain:  # sawn boards are never exactly to size
        width += rng.uniform(-0.002, 0.002)
        thick += rng.uniform(-0.0008, 0.0008)
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(length, width, thick), verts=bm.verts)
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
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    for p in me.polygons:
        p.use_smooth = True
    if not plain:
        bev = o.modifiers.new("Bevel", "BEVEL")
        bev.width = BEVEL * rng.uniform(0.7, 1.4)
        bev.segments = 3
        bev.limit_method = "ANGLE"
        bev.harden_normals = False
        sub = o.modifiers.new("Dice", "SUBSURF")
        sub.subdivision_type = "SIMPLE"
        sub.levels = sub.render_levels = 3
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
    pts = []
    for o in parts:
        e = o.evaluated_get(dg)
        pts += [e.matrix_world @ v.co for v in e.to_mesh().vertices]
        e.to_mesh_clear()
    lo = Vector([min(p[i] for p in pts) for i in range(3)])
    hi = Vector([max(p[i] for p in pts) for i in range(3)])
    size = hi - lo
    print(f"[crate] {len(parts)} parts, size {size.x*100:.1f} x {size.y*100:.1f} x {size.z*100:.1f} cm, "
          f"lowest point {lo.z*1000:.1f} mm, lifted onto the ground")
    assert all(abs(s - t) < 0.012 for s, t in zip(size, (L, D, H))), "crate is not 60x40x40 cm"
    root.location.z = -lo.z  # jittered bottom boards: lowest point exactly on the ground

    out = pathlib.Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.file.make_paths_relative()
    bpy.ops.wm.save_as_mainfile(filepath=str(out), relative_remap=True)


build(parse_args())
