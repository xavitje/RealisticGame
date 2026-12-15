"""The city's lamp post (tools/facade/street_props.lamp_post) as a mesh of its own, for posts that are placed in Unreal.
  blender -b --factory-startup -P tools/props/make_lamp_post.py        -> unreal/export/lantaarn/lantaarn.fbx
"""
import pathlib
import sys

import bpy

ROOT = pathlib.Path(__file__).resolve().parents[2]
for d in ("facade", "materials", "room"):
    sys.path.insert(0, str(ROOT / "tools" / d))
import street_props  # noqa: E402

bpy.ops.wm.read_factory_settings(use_empty=True)
mat = bpy.data.materials.new("Lantaarn")
obs = street_props.lamp_post("Lantaarn", (0, 0, 0), dict(pole=mat), bpy.context.scene.collection)
bpy.ops.object.select_all(action="DESELECT")
for o in obs:
    o.select_set(True)
bpy.context.view_layer.objects.active = obs[0]
bpy.ops.object.join()
out = ROOT / "unreal" / "export" / "lantaarn" / "lantaarn.fbx"
out.parent.mkdir(parents=True, exist_ok=True)
bpy.ops.export_scene.fbx(filepath=str(out), use_selection=True, apply_scale_options="FBX_SCALE_UNITS", mesh_smooth_type="FACE")
print("LANTAARN", [round(v, 2) for v in obs[0].dimensions], len(obs[0].data.polygons), out)
