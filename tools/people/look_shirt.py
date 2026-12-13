"""Museumkraak: quick look at the exported guard shirt (orientation, landmarks). blender -b -P look_shirt.py"""
import pathlib

import bpy
import numpy as np
from mathutils import Vector

DIR = pathlib.Path(__file__).resolve().parents[2] / "assets" / "people" / "guard"
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(DIR / "shirt.fbx"))
ob = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
bpy.context.view_layer.objects.active = ob
ob.select_set(True)
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
co = np.array([v.co[:] for v in ob.data.vertices])
print("LOOK z pct", np.percentile(co[:, 2], [0, 1, 5, 50, 95, 99, 100]).round(3))
for z0 in np.arange(0.9, 1.7, 0.1):
    m = (co[:, 2] > z0) & (co[:, 2] < z0 + 0.1)
    if m.any():
        print("LOOK band z %.1f n %5d x %.3f..%.3f y %.3f..%.3f" % (z0, m.sum(), co[m, 0].min(), co[m, 0].max(),
                                                                   co[m, 1].min(), co[m, 1].max()))
uv = ob.data.uv_layers[0].data
u = np.array([d.uv[:] for d in uv])
print("LOOK uv range", u.min(0).round(3), u.max(0).round(3), "layers", len(ob.data.uv_layers))
# renders: front (-Y), side (+X) and top views, solid
sc = bpy.context.scene
sc.render.engine = "BLENDER_WORKBENCH"
sc.render.resolution_x = sc.render.resolution_y = 800
c = co.mean(0)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
sc.collection.objects.link(cam)
cam.data.type = "ORTHO"
cam.data.ortho_scale = 1.3
sc.camera = cam
for name, d in (("minusY", (0, -3, 0)), ("plusY", (0, 3, 0)), ("plusX", (3, 0, 0))):
    cam.location = Vector(c) + Vector(d) + Vector((0, 0, 0.1))
    cam.rotation_euler = (Vector(c) + Vector((0, 0, 0.1)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = str(DIR / f"look_{name}.png")
    bpy.ops.render.render(write_still=True)
