"""Niveau 8 (leven): boats Rafi downloaded (assets/fab/Boats) -> lean FBX per boat + check images.

Per boat: the objects that belong to it, bow along +X (Unreal forward), centred, lowest point at z = 0 (build_life.py
floats every boat by its own bounds), one material per kind, decimated to TRIS. Writes assets/life/boats/<name>.fbx,
boats.json (size, which file) and renders/niveau8/boats/<name>_<view>.png.

  blender -b --factory-startup -P tools/life/prep_boats.py -- [name ...]
"""
import json
import math
import pathlib
import re
import sys

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from prep_cars import bbox, check_sheet, export  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[2]
FAB = ROOT / "assets" / "fab" / "Boats"
SRC = ROOT / "assets" / "boats_src" / "iddqd" / "fbx" / "iddqd_studio_boats.FBX"
OUT = ROOT / "assets" / "life" / "boats"
CHECK = ROOT / "renders" / "niveau8" / "boats"
TRIS = 80000
PAINTED = {"roeiboot"}
# name: (file, object regex (root names), yaw (deg) that puts the bow on +X)
BOATS = {
    "roeiboot": (FAB / "Boat (1).fbx", r"^Boat$", 90),
    "boot_groep": (FAB / "Boat.fbx", r".", 90),
    "iddqd_a": (SRC, r"^Box018$", 0),
    "iddqd_b": (SRC, r"^Box016$", 0),
    "iddqd_c": (SRC, r"^Box001$", 0),
}


def prep(name):
    path, rx, yaw = BOATS[name]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(path))
    keep = set()
    for r in [o for o in bpy.context.scene.objects if o.parent is None and re.search(rx, o.name)]:
        keep |= {r, *r.children_recursive}
    for o in list(bpy.context.scene.objects):
        if o not in keep or o.type != "MESH":
            if o not in keep or o.type in ("LIGHT", "CAMERA"):
                bpy.data.objects.remove(o)
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    for o in meshes:
        mw = o.matrix_world.copy()
        o.parent = None
        o.matrix_world = mw
    for o in [o for o in bpy.context.scene.objects if o.type != "MESH"]:
        bpy.data.objects.remove(o)
    R = Matrix.Rotation(math.radians(yaw), 4, "Z")
    for o in meshes:
        o.matrix_world = R @ o.matrix_world
    lo, hi = bbox(meshes)
    T = Matrix.Translation(-Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z)))
    for o in meshes:
        o.matrix_world = T @ o.matrix_world
    bpy.ops.object.select_all(action="SELECT")
    bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    lo, hi = bbox(meshes)
    import prep_cars
    prep_cars.CHECK = CHECK
    CHECK.mkdir(parents=True, exist_ok=True)
    check_sheet(name, meshes, lo, hi)
    if name in PAINTED:   # its textures are missing from the download (magenta): painted per boat in Unreal instead
        paint = bpy.data.materials.new("LAB_paint")
        for o in meshes:
            for s in o.material_slots:
                s.material = paint
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.join()
    j = bpy.context.view_layer.objects.active
    tris = sum(len(f.vertices) - 2 for f in j.data.polygons)
    if tris > TRIS:
        d = j.modifiers.new("lean", "DECIMATE")
        d.ratio = TRIS / tris
        bpy.ops.object.modifier_apply(modifier="lean")
    OUT.mkdir(parents=True, exist_ok=True)
    export([j], OUT / f"{name}.fbx")
    size = [round(h - l, 2) for l, h in zip(lo, hi)]
    print(f"[boats] {name}: {size} m, {tris} -> {sum(len(f.vertices) - 2 for f in j.data.polygons)} tris")
    return dict(file=str(path.relative_to(ROOT)), size=size)


if __name__ == "__main__":
    only = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    info_path = OUT / "boats.json"
    info = json.loads(info_path.read_text()) if info_path.exists() else {}
    for n in (only or BOATS):
        info[n] = prep(n)
    info_path.write_text(json.dumps(info, indent=1))
