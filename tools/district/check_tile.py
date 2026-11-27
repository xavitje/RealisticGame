"""Niveau 7: quick control renders (Eevee) of a saved tile .blend, from views given on the command line.

Run: blender -b <tile.blend> -P tools/district/check_tile.py -- OUT_PREFIX name:x,y,z:tx,ty,tz[:focal] ...
Daylight from a sun and a sky texture; the tile's own materials. Meant for checking geometry (roofs, stoops,
bridge ends, trees on the quay), not for final images (those come from Unreal).
"""
import math
import os
import sys

import bpy
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
prefix, views = os.path.abspath(argv[0]), argv[1:]   # Blender would resolve a relative path elsewhere
sc = bpy.context.scene
sc.render.engine = "BLENDER_EEVEE"
sc.render.resolution_x, sc.render.resolution_y = 1280, 720
sc.eevee.taa_render_samples = 16
sc.view_settings.view_transform = "AgX"
w = bpy.data.worlds.new("Sky")
w.use_nodes = True
sky = w.node_tree.nodes.new("ShaderNodeTexSky")
w.node_tree.links.new(sky.outputs[0], w.node_tree.nodes["Background"].inputs[0])
w.node_tree.nodes["Background"].inputs[1].default_value = 0.25
sc.world = w
sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
sun.data.energy = 3.5
sun.rotation_euler = (math.radians(52), 0, math.radians(-125))
sc.collection.objects.link(sun)
cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
sc.collection.objects.link(cam)
sc.camera = cam
for v in views:
    parts = v.split(":")
    name, loc, tgt = parts[0], Vector(map(float, parts[1].split(","))), Vector(map(float, parts[2].split(",")))
    cam.data.lens = float(parts[3]) if len(parts) > 3 else 24.0
    cam.location = loc
    cam.rotation_euler = (tgt - loc).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = f"{prefix}_{name}.jpg"
    sc.render.image_settings.file_format = "JPEG"
    bpy.ops.render.render(write_still=True)
    print(f"[check] {name} -> {sc.render.filepath}", flush=True)
