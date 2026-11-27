"""Niveau 6: render a saved street scene (assets/scenes/<name>.blend) without rebuilding it (the build takes ~25 min).

Run: blender -b --factory-startup -P tools/street/render_real.py -- [--blend assets/scenes/reguliersgracht.blend]
         [--cams brug,kade,keizersgracht | --cam x,y,z,tx,ty,tz,focal,name] [--samples 256] [--res 1920x1080]
         [--out renders/niveau6]
"""
import argparse
import pathlib
import sys

import bpy
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[2]
for sub in ("street", "facade", "room", "lookdev", "materials", "aging"):
    sys.path.insert(0, str(ROOT / "tools" / sub))
import build_street as bst  # noqa: E402
from build_real_street import CAMS  # noqa: E402
from cycles_gpu import use_gpu  # noqa: E402


def winter(sc):
    """Overcast January: the CC0 overcast pure-sky HDRI (white-balanced as in niveau 0), sun off, trees without leaves.
    The camera meters the scene anyway, so only the ratio sky:ground matters, not the HDRI's absolute strength."""
    w = sc.world
    nt = w.node_tree
    nt.nodes.clear()
    env = nt.nodes.new("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load(str(ROOT / "assets" / "hdri" / "kloofendal_overcast_puresky_2k.exr"))
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = 6000.0     # overcast ~ 10-20 klux: same order as the physical sky/sun scene
    out = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(env.outputs[0], bg.inputs[0])
    nt.links.new(bg.outputs[0], out.inputs[0])
    for o in bpy.data.objects:
        if o.type == "LIGHT" and o.data.type == "SUN":
            o.hide_render = True
        if o.name.startswith("Elm_") and o.name.endswith("_canopy"):
            for m in o.modifiers:
                if m.type == "PARTICLE_SYSTEM":
                    m.show_render = False
    for m in bpy.data.materials:          # wet street after rain: darker, glossier klinkers
        if m.name == "Real_klinkers" and "knob_wet" in m.node_tree.nodes:
            m.node_tree.nodes["knob_wet"].outputs[0].default_value = 0.35


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--blend", default=str(ROOT / "assets" / "scenes" / "reguliersgracht.blend"))
    ap.add_argument("--cams", default=",".join(CAMS))
    ap.add_argument("--cam", help="x,y,z,tx,ty,tz,focal,name: an extra camera")
    ap.add_argument("--samples", type=int, default=256)
    ap.add_argument("--res", default="1920x1080")
    ap.add_argument("--out", default=str(ROOT / "renders" / "niveau6"))
    ap.add_argument("--look", default="AgX - Medium High Contrast")
    ap.add_argument("--winter", action="store_true",
                    help="a grey January day like the reference photos: overcast sky (CC0 HDRI), no sun, bare trees")
    a = ap.parse_args(argv)
    bpy.ops.wm.open_mainfile(filepath=a.blend)
    sc = bpy.context.scene
    use_gpu(sc, "real")
    sc.cycles.samples = a.samples
    sc.render.resolution_x, sc.render.resolution_y = (int(v) for v in a.res.split("x"))
    if a.winter:
        winter(sc)
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(7)
    cams = {k: CAMS[k] for k in a.cams.split(",") if k}
    if a.cam:
        v = a.cam.split(",")
        cams = {v[7]: ((float(v[0]), float(v[1]), float(v[2])), (float(v[3]), float(v[4]), float(v[5])), float(v[6]), 0.0)}
    for name, (loc, tgt, focal, roll) in cams.items():
        bst.camera(sc, name, loc, tgt, focal, roll=roll)
        bst.render(sc, ("winter_" if a.winter else "") + name, out, rng, a.look, dict(cam=name, winter=a.winter))


if __name__ == "__main__":
    main()
