"""Niveau 4: reference "photos" of real small rooms from CC0 Poly Haven HDRIs (pump_house: a brick pump shed with a
window; garage: a cluttered garage), seen through the same camera and the same photo pipeline as the shed.

Run:  blender -b --factory-startup -P tools/room/render_ref.py -- --hdri pump_house [--headings 0,90,180,270]
          [--pitch -12] [--focal 22] [--res 1920x1080] [--out renders/niveau4/ref]
An HDRI is a real photo of the room (all directions, real dynamic range). Rendering only the world through a 22 mm
camera gives a correct perspective view of that real room, and grading it with render_shed.grade() means the
reference went through exactly the same exposure, white balance, lens and AgX as our render: a fair comparison.
"""
import argparse
import math
import pathlib
import sys

import bpy
import numpy as np
from mathutils import Euler

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "lookdev"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from cycles_gpu import use_gpu  # noqa: E402
import render_shed  # noqa: E402


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--hdri", default="pump_house")
    ap.add_argument("--headings", default="0,90,180,270")
    ap.add_argument("--pitch", type=float, default=-12.0)
    ap.add_argument("--focal", type=float, default=22.0)
    ap.add_argument("--res", default="1920x1080")
    ap.add_argument("--out", default=str(ROOT / "renders" / "niveau4" / "ref"))
    ap.add_argument("--look", default="AgX - Medium High Contrast")
    a = ap.parse_args(argv)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    use_gpu(sc, "ref")
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 16          # only the background: no noise to clean
    sc.cycles.use_denoising = False
    sc.render.resolution_x, sc.render.resolution_y = (int(v) for v in a.res.split("x"))
    sc.render.image_settings.file_format = "OPEN_EXR"
    sc.render.image_settings.color_depth = "32"
    sc.view_settings.view_transform = "Standard"
    hd = ROOT / "assets" / "hdri"
    path = next(p for p in (hd / f"{a.hdri}_8k.exr", hd / f"{a.hdri}_4k.exr", hd / f"{a.hdri}_2k.exr") if p.exists())
    w = bpy.data.worlds.new("ref")
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    env = nt.nodes.new("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load(str(path))
    env.interpolation = "Cubic"
    bg = nt.nodes.new("ShaderNodeBackground")
    out = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(env.outputs[0], bg.inputs[0])
    nt.links.new(bg.outputs[0], out.inputs[0])
    cd = bpy.data.cameras.new("cam")
    cd.sensor_width, cd.lens = 36.0, a.focal
    cam = bpy.data.objects.new("cam", cd)
    sc.collection.objects.link(cam)
    sc.camera = cam
    o = pathlib.Path(a.out)
    o.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(7)
    for hdg in (float(h) for h in a.headings.split(",")):
        cam.rotation_euler = Euler((math.radians(90 + a.pitch), 0, math.radians(hdg)), "XYZ")
        exr = o / f"{a.hdri}_{int(hdg)}.exr"
        sc.render.filepath = str(exr)
        bpy.ops.render.render(write_still=True)
        im = bpy.data.images.load(str(exr), check_existing=False)
        wd, ht = im.size
        px = np.empty(wd * ht * 4, dtype=np.float32)
        im.pixels.foreach_get(px)
        rgb = px.reshape(ht, wd, 4)[::-1, :, :3].copy()
        bpy.data.images.remove(im)
        graded, ev, _ = render_shed.grade(rgb, rng)
        render_shed.save_graded(sc, graded, o / f"{a.hdri}_{int(hdg)}.png", a.look)
        print(f"[ref] {a.hdri} heading {hdg:.0f}: exposure {ev:+.2f} EV", flush=True)


if __name__ == "__main__":
    main()
