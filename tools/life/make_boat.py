"""Niveau 8 (leven): a canal "sloep" (open launch, 6.5 x 2.2 m) built by script, for moored and sailing boats.

Hull from lofted cross-sections (round bilge, raised bow), gunwale rail, three thwarts, a console and an outboard
motor. Material slots LAB_paint (hull, coloured per boat in Unreal), LAB_wood, LAB_plastic, LAB_metal, LAB_rubber
(fenders) so build_life.py can dress it like the cars. Origin: centre of the hull at the waterline, bow along +X.

  blender -b --factory-startup -P tools/life/make_boat.py
"""
import math
import pathlib

import bmesh
import bpy

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "assets" / "life" / "boats"
L, B, D = 6.5, 2.2, 0.85        # length, beam, depth (m): a typical Amsterdam rental/private sloep
FREEBOARD = 0.45                # m above the waterline at midships
N_SEC, N_RIM = 24, 14


def mat(name, color, rough, metal=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    return m


def section(t):
    """Cross-section at t in [0,1] (stern..bow): half-beam, keel depth below the gunwale, sheer height."""
    x = (t - 0.5) * L
    bow = max(0.0, (t - 0.55) / 0.45)
    half = B / 2 * (1 - bow ** 2.2) * (0.92 + 0.08 * math.sin(math.pi * min(t / 0.15, 1) / 2))
    depth = D * (1 - 0.55 * bow ** 1.5)
    sheer = FREEBOARD + 0.18 * bow ** 2 + 0.04 * (1 - t)
    return x, max(half, 0.03), depth, sheer


def hull(bm):
    rings = []
    for i in range(N_SEC + 1):
        t = i / N_SEC
        x, half, depth, sheer = section(t)
        ring = []
        for k in range(N_RIM + 1):
            a = math.pi * k / N_RIM                       # 0 = starboard gunwale, pi = port gunwale
            y = -math.cos(a) * half
            z = sheer - depth * math.sin(a) ** 0.6
            ring.append(bm.verts.new((x, y, z)))
        rings.append(ring)
    for i in range(N_SEC):
        for k in range(N_RIM):
            bm.faces.new((rings[i][k], rings[i + 1][k], rings[i + 1][k + 1], rings[i][k + 1]))
    bm.faces.new(list(reversed(rings[0])))                # transom
    return rings


def box(name, size, loc, material):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.active_object
    o.name = name
    o.scale = size
    o.data.materials.append(material)
    return o


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    paint = mat("LAB_paint", (0.02, 0.05, 0.1), 0.35)
    wood = mat("LAB_wood", (0.35, 0.2, 0.1), 0.5)
    plastic = mat("LAB_plastic", (0.02, 0.02, 0.02), 0.5)
    metal = mat("LAB_metal", (0.7, 0.7, 0.7), 0.2, 1.0)
    rubber = mat("LAB_rubber", (0.05, 0.05, 0.06), 0.8)
    me = bpy.data.meshes.new("hull")
    bm = bmesh.new()
    hull(bm)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    h = bpy.data.objects.new("Hull", me)
    bpy.context.scene.collection.objects.link(h)
    h.data.materials.append(paint)
    sol = h.modifiers.new("dikte", "SOLIDIFY")
    sol.thickness = 0.03
    sub = h.modifiers.new("glad", "SUBSURF")
    sub.levels = 1
    # floor boards, thwarts (benches), console, outboard, gunwale rubbing strip, fenders
    box("Vloer", (L * 0.75, B * 0.62, 0.03), (-0.2, 0, FREEBOARD - D * 0.78), wood)
    for xb in (-2.3, -0.4, 1.4):
        box(f"Bank{xb}", (0.32, B * 0.86, 0.05), (xb, 0, FREEBOARD - 0.25), wood)
    box("Console", (0.5, 0.6, 0.55), (0.5, -0.45, FREEBOARD - 0.45), plastic)
    box("Motor", (0.35, 0.3, 0.55), (-L / 2 - 0.12, 0, FREEBOARD + 0.05), plastic)
    box("Staart", (0.12, 0.12, 0.6), (-L / 2 - 0.12, 0, FREEBOARD - 0.45), metal)
    for side in (-1, 1):
        for xf in (-1.6, 0.6):
            bpy.ops.mesh.primitive_cylinder_add(radius=0.09, depth=0.45, location=(xf, side * (B / 2 + 0.06), FREEBOARD - 0.2))
            f = bpy.context.active_object
            f.name = f"Fender{side}{xf}"
            f.data.materials.append(rubber)
    # waterline at z = 0: the hull bottom is FREEBOARD - D below the gunwale
    OUT.mkdir(parents=True, exist_ok=True)
    bpy.ops.object.select_all(action="SELECT")
    bpy.context.view_layer.objects.active = h
    bpy.ops.object.convert(target="MESH")
    bpy.ops.object.join()
    bpy.ops.export_scene.fbx(filepath=str(OUT / "sloep.fbx"), use_selection=True, apply_unit_scale=True,
                             object_types={"MESH"}, mesh_smooth_type="FACE", axis_forward="X", axis_up="Z")
    print(f"[boat] sloep {L} x {B} m -> {OUT / 'sloep.fbx'}")


main()
