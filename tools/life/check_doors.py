"""Niveau 8 (Rafi 28-11: the doors looked fake and all the same): close-up renders of N front doors of a saved tile.

  blender -b <tile.blend> -P tools/life/check_doors.py -- OUT.png [N]
For each door: the camera stands 2.6 m in front of it (outward = towards its stoop) at eye height; Eevee, sun + sky.
"""
import math
import os
import random
import re
import sys

import bpy
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
out, n = os.path.abspath(argv[0]), int(argv[1]) if len(argv) > 1 else 6
sc = bpy.context.scene
sc.render.engine = "BLENDER_EEVEE"
sc.render.resolution_x, sc.render.resolution_y = 640, 800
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
cam.data.lens = 35
sc.collection.objects.link(cam)
sc.camera = cam


def centre(o):
    return sum((o.matrix_world @ Vector(c) for c in o.bound_box), Vector()) / 8


doors = {}
for o in bpy.data.objects:
    m = re.match(r"(door_.+?)_kozijn_t$", o.name)
    if m:
        doors[m.group(1)] = o
keys = sorted(doors)
random.Random(8).shuffle(keys)
paths = []
for i, k in enumerate(keys[:n]):
    top = doors[k]
    steps = [o for o in bpy.data.objects if o.name.startswith(k + "_step")]
    c = centre(top)
    c.z -= 1.3
    if steps:
        s = centre(steps[0])
        d = Vector((s.x - c.x, s.y - c.y, 0)).normalized()
    else:
        d = Vector((0, -1, 0))
    cam.location = c + d * 2.6 + Vector((0, 0, 0.2))
    cam.rotation_euler = (c - cam.location).to_track_quat("-Z", "Y").to_euler()
    p = f"{out[:-4]}_{i}.png"
    sc.render.filepath = p
    bpy.ops.render.render(write_still=True)
    paths.append(p)
print(f"[doors] {len(doors)} doors in the tile, rendered {len(paths)}")
