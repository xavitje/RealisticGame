"""Review renders of the new ground on saved tiles: python grond3_review.py -- grond3.json out.png cx,cy,cz tx,ty,tz lens samples tile.blend [tile.blend ...]"""
import json
import math
import os
import pathlib
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import grond3_mesh as gm  # noqa: E402

a = sys.argv[sys.argv.index("--") + 1:]
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
new = not os.environ.get("OLD_GROUND")
for f in a[6:]:
    for link in (True, False):          # linked: appending thousands of objects takes minutes; only the land is changed here
        with bpy.data.libraries.load(f, link=link) as (src, dst):
            dst.objects = [n for n in src.objects if link == (n.split(".")[0] not in gm.OLD) and (link or not new or n.startswith("Land"))]
        for o in dst.objects:
            sc.collection.objects.link(o)
if new:
    gm.strip_old(sc.collection.objects)
    for i, (k, c) in enumerate(json.load(open(a[0])).items()):
        gm.build(c, sc.collection, seed=i)
P, T = (Vector([float(v) for v in s.split(",")]) for s in a[2:4])
cd = bpy.data.cameras.new("C")
cd.lens, cd.clip_end = float(a[4]), 3000
co = bpy.data.objects.new("C", cd)
sc.collection.objects.link(co)
co.location, co.rotation_euler, sc.camera = P, (T - P).to_track_quat("-Z", "Y").to_euler(), co
w = bpy.data.worlds.new("W")
sc.world, w.use_nodes = w, True
sky = w.node_tree.nodes.new("ShaderNodeTexSky")            # same sky and sun as tile_view.py
sky.sun_elevation, sky.sun_rotation = math.radians(32), math.radians(200)
w.node_tree.links.new(sky.outputs[0], w.node_tree.nodes["Background"].inputs[0])
w.node_tree.nodes["Background"].inputs[1].default_value = 0.35
sd = bpy.data.lights.new("S", "SUN")
sd.energy, sd.angle = 4.0, math.radians(0.6)
so = bpy.data.objects.new("S", sd)
sc.collection.objects.link(so)
so.rotation_euler = (math.radians(58), 0, math.radians(20))
sc.render.use_simplify, sc.cycles.texture_limit_render = True, "2048"      # 4k textures of a whole street do not fit in 16 GB
sc.render.engine, sc.cycles.device, sc.cycles.samples, sc.cycles.use_denoising = "CYCLES", "CPU", int(a[5]), True
sc.render.resolution_x, sc.render.resolution_y = (int(v) for v in os.environ.get("RES", "1280x720").split("x"))
sc.view_settings.look = "AgX - Medium High Contrast"
sc.view_settings.exposure = float(os.environ.get("EXPO", -1.2))
sc.render.filepath = a[1]
bpy.ops.render.render(write_still=True)
