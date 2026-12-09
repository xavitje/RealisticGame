"""Review renders of the Stadshart square (plein.py, stadsaudit 09-12) in its real surroundings, before Unreal.

First build the tiles as .blend (the shop rows, the street dressing):
  blender -b --factory-startup -P tools/district/build_tile.py -- --name stad2 --tile 1_5 --out DIR --save
  (same for 0_5, 1_6, 0_6)
Then: blender -b --factory-startup -P tools/district/stadshart_review.py -- --tiles DIR [--samples 128] [--views ...]
Writes renders/stad/audit2/stadshart/<view>.jpg. The tile's own bikes, lamps and dressing inside the square go (the
square brings its own); the canal water is a plane at the scene's water level (in Unreal it is one per tile too).
"""
import argparse
import json
import pathlib
import random
import sys

import bpy
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "district"))
sys.path.insert(0, str(ROOT / "tools" / "lookdev"))
import plein  # noqa: E402  (puts tools/city, facade, ... on sys.path)
from polder2 import st  # noqa: E402
from cycles_gpu import use_gpu  # noqa: E402

OUT = ROOT / "renders" / "stad" / "audit2" / "stadshart"
VIEWS = dict(
    # walking up the winkelstraat from the south: terraces right, bike racks and limes left, the square and the water
    straat=((108.6, 532.5, 1.65), (107.0, 575.0, 3.2), 30),
    # from the bench by the fountain towards the cafes on the east row
    terras=((98.8, 565.0, 1.6), (114.5, 559.0, 2.2), 28),
    # from a first-floor window across the road: the whole square, the fountain, the quay
    overzicht=((109.0, 596.0, 8.5), (100.0, 556.0, 0.0), 24),
)


def parse():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--tiles", required=True)
    ap.add_argument("--samples", type=int, default=128)
    ap.add_argument("--res", default="1920x1080")
    ap.add_argument("--views", default="straat,terras,overzicht")
    ap.add_argument("--look", default="AgX - Medium High Contrast")
    return ap.parse_args(argv)


def top(o):
    while o.parent:
        o = o.parent
    return o


def clear_square(sc):
    gone = set()
    for o in list(sc.objects):
        r = top(o)
        if not r.name.split("_")[0].split(".")[0] in ("Bike", "Lamp", "Dress"):
            continue
        p = r.matrix_world.translation
        if r.type == "MESH" and r.data.vertices:                 # merged meshes: use their bound-box centre
            import mathutils
            bb = [r.matrix_world @ mathutils.Vector(c) for c in r.bound_box]
            p = sum(bb, mathutils.Vector()) / 8
        if plein.inside((p.x, p.y)):
            gone.add(r)
    n = 0
    for r in gone:
        for o in [r] + list(r.children_recursive):
            bpy.data.objects.remove(o)
            n += 1
    print(f"[stadshart] removed {n} tile objects inside the square", flush=True)


def water(sc, m):
    scene = json.loads((ROOT / "assets" / "street" / "stad2" / "scene.json").read_text(encoding="utf-8"))
    tiles = json.loads((ROOT / "assets" / "street" / "stad2" / "tiles.json").read_text(encoding="utf-8"))
    for k in ("0_5", "0_6", "1_6", "0_4"):
        for i, poly in enumerate(tiles.get(k, {}).get("water", [])):
            ring = [tuple(p[:2]) for p in poly[0]]
            if ring[0] == ring[-1]:
                ring = ring[:-1]
            plein.poly_face(f"ST_water_{k}_{i}", ring, scene["water_z"], m["water"], sc.collection)


def main():
    a = parse()
    OUT.mkdir(parents=True, exist_ok=True)
    d = pathlib.Path(a.tiles)
    bpy.ops.wm.open_mainfile(filepath=str(d / "tile_1_5.blend"))
    sc = bpy.context.scene
    for k in ("0_5", "1_6", "0_6"):
        f = d / f"tile_{k}.blend"
        if not f.exists():
            continue
        with bpy.data.libraries.load(str(f)) as (src, dst):
            dst.objects = src.objects
        for o in dst.objects:
            if o is not None and o.name not in sc.objects:
                sc.collection.objects.link(o)
    use_gpu(sc, "stadshart")
    sc.render.engine = "CYCLES"
    sc.cycles.samples = a.samples
    sc.cycles.use_denoising = True
    sc.cycles.sample_clamp_indirect = 20.0
    sc.render.image_settings.file_format = "OPEN_EXR"
    sc.render.image_settings.color_depth = "32"
    sc.view_settings.view_transform = "Standard"
    for o in [o for o in sc.objects if o.type == "LIGHT"]:
        bpy.data.objects.remove(o)
    st._light(sc)
    clear_square(sc)
    plein.build(sc.collection, random.Random(9))
    water(sc, plein.M())
    rx, ry = (int(v) for v in a.res.split("x"))
    sc.render.resolution_x, sc.render.resolution_y = rx, ry
    for v in a.views.split(","):
        loc, tgt, f = VIEWS[v]
        st.camera(sc, v, loc, tgt, f)
        st.render(sc, v, OUT, np.random.default_rng(7), a.look, dict(view=v))


if __name__ == "__main__":
    main()
