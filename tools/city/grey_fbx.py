"""Stap 2: the grey city layers (assets/city/grijs/*.obj, tools/city/grey_city.py) to FBX for Unreal.

Run: blender -b --factory-startup -P tools/city/grey_fbx.py
Writes unreal/export/stad_grijs/<laag>.fbx with the same export settings as the Wijk tiles (tools/street/export_ue.py),
so they import into Unreal in the same frame and line up with the tiles at the origin.
"""
import pathlib

import bpy

ROOT = pathlib.Path(__file__).resolve().parents[2]
SRC = ROOT / "assets" / "city" / "grijs"
OUT = ROOT / "unreal" / "export" / "stad_grijs"
OUT.mkdir(parents=True, exist_ok=True)
for f in sorted(SRC.glob("*.obj")):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.wm.obj_import(filepath=str(f), forward_axis="Y", up_axis="Z")    # the OBJ is already z up, y north
    for ob in bpy.context.scene.objects:
        ob.select_set(True)
    bpy.ops.export_scene.fbx(filepath=str(OUT / f"{f.stem}.fbx"), use_selection=True, apply_unit_scale=True,
                             mesh_smooth_type="FACE", use_mesh_modifiers=False, add_leaf_bones=False,
                             object_types={"MESH"}, axis_forward="-Y", axis_up="Z")
    ob = bpy.context.scene.objects[0]
    print(f"[grijs] {f.stem}.fbx: {len(ob.data.polygons)} faces, materials {[m.name for m in ob.data.materials]}",
          flush=True)
