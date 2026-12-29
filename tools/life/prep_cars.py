"""Niveau 8 (leven): clean up downloaded car models for the district (CGTrader, Royalty Free, see ATTRIBUTION.md).

Per car: drop scene junk (ground planes, lights, cameras), remove brand logos and lettering (Rafi's brief: cars with
made-up brands), put a Dutch-style yellow plate with an invented number on the plate objects, scale to the real length
of that model, wheels on the ground, nose along +X (Unreal forward), centred. Exports to assets/life/cars/<car>/:
body.fbx (without wheels), wheel_l.fbx / wheel_r.fbx (one wheel, centred on its hub) and car.json (wheel hubs,
radius, paint material). Plus a check sheet renders/niveau8/cars/<car>.png (front, rear, sides) to look for logos.

  blender -b --factory-startup -P tools/life/prep_cars.py -- [car ...]
"""
import json
import math
import pathlib
import re
import sys

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from inspect_cars import CARS, load  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "assets" / "life" / "cars"
CHECK = ROOT / "renders" / "niveau8" / "cars"

# length = real length of that car model (m, manufacturer data); rot = euler (deg) that puts the nose on +X, wheels down
# drop = objects/materials removed (junk and brand marks); wheels = regex for wheel objects (tyre+rim+hub...) per corner
SPEC = {
    "kever": dict(length=4.08, rot=(0, 0, 180), drop=r"HoodLogo|Vase|Interior|Seat|Steer|Dash|Speedo|Peddle|Knob", plate=r"LicensePlate",
                  wheels=dict(FL=r"B_FLWheel", FR=r"B_FRWheel", RL=r"B_BLWheel", RR=r"B_BRWheel"), paint="B-paint1"),
    "volvo_s90": dict(length=4.96, rot=(0, 0, 90), drop=r"Emblem|Logo|Badge|Lettering|Text|Seat|Dashboard|Console|Carpet|Speedo|Steering|Pedal|Belt|InfoTainment|"
                      r"Knob|Shifter|Glovebox|Ceiling|RearShelf|Stalks|Rearview|FrontCamera|Null|Floor|Exhaust|Caliper|Brake", plate=r"[Pp]late",
                      wheels=dict(FL=r" FL$", FR=r" FR$", RL=r" RL$", RR=r" RR$"), paint="Car Paint"),
    # busje = Mercedes Sprinter L2H2 (5.93 m); was length=None, i.e. the file's own 3.55 m (Rafi 29-11: van smaller than a person)
    "busje": dict(length=5.93, rot=(0, 0, 90), drop=r"^$", plate=r"^$", smooth=True,
                  wheels=dict(FL=r"Wheel_FL", FR=r"Wheel_FR", RL=r"Wheel_BL", RR=r"Wheel_BR"), paint="Textures Body 1"),
    "rangerover": dict(length=4.88, rot=(90, 0, 90), drop=r"^Text|Writings", plate=r"License_plate",
                       wheels=dict(FL=r"_fl\.", FR=r"_fr\.", RL=r"_rl\.", RR=r"_rr\."), paint="Car_Body_Paint.000"),
    # Rafi 28-11: real brand logos may stay for now (local only, nothing is shared): no logo removal on these.
    # Parked only (wheels=None): no separate wheels in the file, so they cannot drive.
    "vwbus": dict(length=4.28, rot=(0, 0, 90), drop=r"^$", plate=r"^$", wheels=None, paint="carroceria", tris=600000),   # 26-12: whole (532k): cut to 150k its thin panels opened at the seams
    "audi_q8": dict(length=5.0, rot=(0, 0, 90), drop=r"^$", plate=r"^$", wheels=None, paint="Car Paint"),
}
WHEEL_MAX = 0.9  # m: anything this size that matches a wheel regex is not a wheel


def plate_texture():
    """Yellow Dutch-style plate with an invented number, made by tools/life/make_plate.py."""
    p = OUT / "kenteken.png"
    assert p.exists(), "run python tools/life/make_plate.py first"
    return p


def plate_material():
    m = bpy.data.materials.new("Kenteken_NL_fake")
    m.use_nodes = True
    nt = m.node_tree
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(str(plate_texture()))
    bsdf = nt.nodes["Principled BSDF"]
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.35
    return m


def bbox(objs):
    pts = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
    return Vector([min(p[i] for p in pts) for i in range(3)]), Vector([max(p[i] for p in pts) for i in range(3)])


def smooth(meshes, sharp_deg=35.0):
    """A low-poly download (the Sprinter, 15k triangles: "het busje is niet echt high res", Rafi 29-11): its faceted
    shading is what reads as low-res. Smooth shading split at edges sharper than sharp_deg, with weighted normals so the
    flat panels stay flat. (One level of subdivision was tried: black streaks over the triangulated panels.)"""
    for o in meshes:
        bpy.context.view_layer.objects.active = o
        o.select_set(True)
        bpy.ops.object.shade_smooth_by_angle(angle=math.radians(sharp_deg), keep_sharp_edges=True)
        m = o.modifiers.new("wn", "WEIGHTED_NORMAL")
        m.keep_sharp = True
        bpy.ops.object.modifier_apply(modifier="wn")
        o.select_set(False)


def prep(name):
    sp = SPEC[name]
    load(CARS[name])
    for o in list(bpy.context.scene.objects):
        if o.type in ("LIGHT", "CAMERA") or (o.type == "MESH" and o.name.startswith("Plane")) or o.type == "ARMATURE":
            bpy.data.objects.remove(o)
    drop = re.compile(sp["drop"])
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    for o in meshes:
        mats = [s.material.name for s in o.material_slots if s.material]
        if drop.search(o.name) or any(drop.search(m) for m in mats):
            bpy.data.objects.remove(o)
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    for o in meshes:  # bake parents/rigs into plain world-space meshes
        mw = o.matrix_world.copy()
        o.parent = None
        o.matrix_world = mw
    # orient, then scale to the real length, wheels on z=0, centred
    R = (Matrix.Rotation(math.radians(sp["rot"][2]), 4, "Z") @ Matrix.Rotation(math.radians(sp["rot"][1]), 4, "Y")
         @ Matrix.Rotation(math.radians(sp["rot"][0]), 4, "X"))
    for o in meshes:
        o.matrix_world = R @ o.matrix_world
    lo, hi = bbox(meshes)
    # every car needs its real length: "no length" kept the file's own scale (the 3.55 m Sprinter, 29-11)
    assert sp["length"], f"{name}: give the real length in SPEC"
    s = sp["length"] / (hi.x - lo.x)
    T = Matrix.Scale(s, 4) @ Matrix.Translation(-Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z)))
    for o in meshes:
        o.matrix_world = T @ o.matrix_world
    bpy.ops.object.select_all(action="SELECT")
    bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    if sp.get("smooth"):
        smooth(meshes)
    lo, hi = bbox(meshes)
    # plates
    pm = plate_material() if sp["plate"] != r"^$" else None
    for o in meshes:
        if pm and re.search(sp["plate"], o.name):
            o.data.materials.clear()
            o.data.materials.append(pm)
    # wheels per corner
    hubs, wheel_objs = {}, {}
    if sp["wheels"] is None:
        out = OUT / name
        out.mkdir(parents=True, exist_ok=True)
        CHECK.mkdir(parents=True, exist_ok=True)
        check_sheet(name, meshes, lo, hi)
        lean = dict(full=export_lean(meshes, out / "full.fbx", sp.get("tris", 150000)))
        info = dict(car=name, source=str(CARS[name].relative_to(ROOT)), size=[round(h - l, 3) for l, h in zip(lo, hi)],
                    parked_only=True, paint=sp["paint"], scale_applied=round(s, 5), lean_tris=lean)
        (out / "car.json").write_text(json.dumps(info, indent=1))
        print(f"[cars] {name}: {info['size']} parked only, tris={lean}")
        return
    for corner, rx in sp["wheels"].items():
        ws = [o for o in meshes if re.search(rx, o.name)]
        ws = [o for o in ws if max(bbox([o])[1] - bbox([o])[0]) < WHEEL_MAX]
        assert ws, f"{name}: no wheel objects for {corner} ({rx})"
        wl, wh = bbox(ws)
        hubs[corner] = [round(v, 4) for v in (wl + wh) / 2]
        wheel_objs[corner] = ws
    radius = round(sum((bbox(w)[1].z - bbox(w)[0].z) / 2 for w in wheel_objs.values()) / 4, 4)
    sides = {c: (hubs[c][1] > 0) for c in hubs}  # +Y is the car's left (nose +X, z up)
    assert sides["FL"] and sides["RL"] and not sides["FR"] and not sides["RR"], f"{name}: wheel sides wrong {hubs}"
    assert hubs["FL"][0] > hubs["RL"][0], f"{name}: nose not on +X {hubs}"

    out = OUT / name
    out.mkdir(parents=True, exist_ok=True)
    CHECK.mkdir(parents=True, exist_ok=True)
    check_sheet(name, meshes, lo, hi)
    all_wheels = {o for ws in wheel_objs.values() for o in ws}
    body = [o for o in meshes if o not in all_wheels]
    lean = dict(body=export_lean(body, out / "body.fbx", 120000),
                full=export_lean(meshes, out / "full.fbx", 150000))   # parked cars: one mesh with the wheels on
    for side, corner in (("l", "FL"), ("r", "FR")):
        c = Vector(hubs[corner])
        for o in wheel_objs[corner]:
            o.location -= c
        export_lean(wheel_objs[corner], out / f"wheel_{side}.fbx", 8000)
        for o in wheel_objs[corner]:
            o.location += c
    info = dict(car=name, source=str(CARS[name].relative_to(ROOT)), size=[round(h - l, 3) for l, h in zip(lo, hi)],
                hubs=hubs, wheel_radius=radius, paint=sp["paint"], scale_applied=round(s, 5),
                lean_tris=lean, tris=sum(sum(len(f.vertices) - 2 for f in o.data.polygons) for o in meshes))
    (out / "car.json").write_text(json.dumps(info, indent=1))
    print(f"[cars] {name}: {info['size']} r={radius} tris={info['tris']}")


# Lean export (N8 Play test: 1341 cars of 3 M triangles and 33 material slots each, translucent glass on Nanite, took
# the district from 94 to 15 fps): one material per kind, interior gone, decimated to a target triangle count.
KINDS = [("glass|window|windsh|vidro", "LAB_glass"), ("tire|tyre|pneu|rubber", "LAB_rubber"),
         ("chrome|rim|roda|alu|metal|disc|caliper|bolt|hub", "LAB_metal"),
         ("light|lamp|reflector|signal|emiss|led|drl", "LAB_light"), ("kenteken", None),
         ("paint|carroceria|body|shell|door|hood|fender|trunk|bumper|quarter|roof", "LAB_paint")]


def kind_material(cache, name):
    for rx, kind in KINDS:
        if re.search(rx, name, re.I):
            break
    else:
        kind = "LAB_plastic"
    if kind is None:
        return None
    if kind not in cache:
        cache[kind] = bpy.data.materials.get(kind) or bpy.data.materials.new(kind)
    return cache[kind]


def export_lean(objs, path, target):
    cache = {}
    dup = []
    for o in objs:
        c = o.copy()
        c.data = o.data.copy()
        bpy.context.scene.collection.objects.link(c)
        for s in c.material_slots:
            m = kind_material(cache, (s.material.name if s.material else "") + " " + o.name)
            if m is not None:
                s.material = m
        dup.append(c)
    bpy.ops.object.select_all(action="DESELECT")
    for c in dup:
        c.select_set(True)
    bpy.context.view_layer.objects.active = dup[0]
    if len(dup) > 1:
        bpy.ops.object.join()
    j = bpy.context.view_layer.objects.active
    tris = sum(len(f.vertices) - 2 for f in j.data.polygons)
    if tris > target:
        d = j.modifiers.new("lean", "DECIMATE")
        d.ratio = target / tris
        bpy.ops.object.modifier_apply(modifier="lean")
    # Rafi 1-12 "auto's zien er raar uit": the source's custom normals no longer fit the decimated surface (crumpled,
    # blotchy paint); fresh normals, smooth up to 35 degrees
    if j.data.has_custom_normals:
        bpy.ops.mesh.customdata_custom_splitnormals_clear()
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(35))
    # merge slots that now hold the same material
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.material_slot_remove_unused()
    export([j], path)
    left = sum(len(f.vertices) - 2 for f in j.data.polygons)
    bpy.data.objects.remove(j)
    return left


def export(objs, path):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.fbx(filepath=str(path), use_selection=True, apply_unit_scale=True, bake_space_transform=False,
                             object_types={"MESH"}, mesh_smooth_type="FACE", path_mode="COPY", embed_textures=False,
                             axis_forward="X", axis_up="Z")


def check_sheet(name, meshes, lo, hi):
    """Four EEVEE views (front, rear, left, three-quarter) on a grey ground, for the logo/plate check by eye."""
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in [e.identifier for e in
                                                                       bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items] else "BLENDER_EEVEE"
    sc.render.resolution_x, sc.render.resolution_y = 900, 600
    w = bpy.data.worlds.new("w")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[1].default_value = 1.2
    sc.world = w
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 3.0
    sun.rotation_euler = (math.radians(50), 0, math.radians(30))
    sc.collection.objects.link(sun)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.lens = 50
    sc.collection.objects.link(cam)
    sc.camera = cam
    c = (lo + hi) / 2
    L = (hi - lo).length
    views = dict(voor=Vector((1, 0, 0.15)), achter=Vector((-1, 0, 0.15)), links=Vector((0, 1, 0.1)), schuin=Vector((0.8, -0.6, 0.3)))
    for v, d in views.items():
        cam.location = c + d.normalized() * L * 1.25
        cam.rotation_euler = (c - cam.location).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = str(CHECK / f"{name}_{v}.png")
        bpy.ops.render.render(write_still=True)  # the sheet is put together by make_plate.py (no PIL in Blender)


if __name__ == "__main__":
    only = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    OUT.mkdir(parents=True, exist_ok=True)
    for n in (only or SPEC):
        prep(n)
