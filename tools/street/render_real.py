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
    a = ap.parse_args(argv)
    bpy.ops.wm.open_mainfile(filepath=a.blend)
    sc = bpy.context.scene
    use_gpu(sc, "real")
    sc.cycles.samples = a.samples
    sc.render.resolution_x, sc.render.resolution_y = (int(v) for v in a.res.split("x"))
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(7)
    cams = {k: CAMS[k] for k in a.cams.split(",") if k}
    if a.cam:
        v = a.cam.split(",")
        cams = {v[7]: ((float(v[0]), float(v[1]), float(v[2])), (float(v[3]), float(v[4]), float(v[5])), float(v[6]), 0.0)}
    for name, (loc, tgt, focal, roll) in cams.items():
        bst.camera(sc, name, loc, tgt, focal, roll=roll)
        bst.render(sc, name, out, rng, a.look, dict(cam=name))


if __name__ == "__main__":
    main()
