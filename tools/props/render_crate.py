"""Niveau 1: extra close-up renders of the subject, on top of a lookdev scene saved with --out.

Run (after build_lookdev_scene.py ... --subject X --out DIR):
  blender -b --factory-startup -P tools/props/render_crate.py -- DIR [--samples N] [--res WxH]
Adds cameras aimed at SUBJECT (0.45, 0, 0) without touching the fixed lookdev cameras; writes DIR/<hdri>_<cam>.png.
"""
import argparse
import pathlib
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "lookdev"))
from cycles_gpu import use_gpu  # noqa: E402

# (location, look-at, focal mm). Crate centre is at (0.45, 0, 0.20).
CRATE_CAMS = {
    "crate34":  ((1.55, -1.55, 0.95), (0.45, 0.00, 0.20), 50.0),   # 3/4 view from above, like a product photo
    "crateeye": ((0.15, -1.60, 0.28), (0.45, 0.00, 0.20), 50.0),   # low, near eye level of the crate
    "corner":   ((0.95, -0.42, 0.48), (0.75, -0.20, 0.36), 100.0), # macro on the front-right top corner
}

argv = sys.argv[sys.argv.index("--") + 1:]
ap = argparse.ArgumentParser()
ap.add_argument("dir")
ap.add_argument("--samples", type=int, default=256)
ap.add_argument("--res", default="1920x1080")
a = ap.parse_args(argv)
d = pathlib.Path(a.dir).resolve()
bpy.ops.wm.open_mainfile(filepath=str(d / "scene.blend"))
scene = bpy.context.scene
use_gpu(scene, "crate")
scene.cycles.samples = a.samples
scene.render.resolution_x, scene.render.resolution_y = (int(v) for v in a.res.split("x"))
hdri = pathlib.Path(scene.world.node_tree.nodes["Environment Texture"].image.filepath).stem.rsplit("_", 1)[0] \
    if "Environment Texture" in scene.world.node_tree.nodes else "scene"
for name, (loc, target, focal) in CRATE_CAMS.items():
    cd = bpy.data.cameras.new(name)
    cd.sensor_width, cd.lens, cd.clip_start = 36.0, focal, 0.02
    o = bpy.data.objects.new(name, cd)
    scene.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    scene.camera = o
    scene.render.filepath = str(d / f"{hdri}_{name}.png")
    bpy.ops.render.render(write_still=True)
    print(f"[crate] {name} -> {scene.render.filepath}")
