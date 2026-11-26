"""Niveau 3: the aging system on material planes (niveau 2 library): a brick wall and an asphalt road, new/used/old.

Run (after build_lookdev_scene.py --hdri H --cam hero --out DIR):
  blender -b --factory-startup -P tools/aging/render_planes.py -- DIR [--states nieuw,gebruikt,oud] [--samples N] [--res WxH]
Writes DIR/muur_<state>_<dichtbij|voet|heel>.png and DIR/asfalt_<state>_<dichtbij|veraf>.png.
  muur:   2 x 2 m baksteen wall (fixed niveau 2 set-up), aging layer only (the library's own dirt knob set to 0).
  asfalt: 10 x 10 m asphalt_02 road with random crack decals; close-up and wide camera. Moss off (traffic), moss only
          grows in the cracks. New asphalt is darker (fresh bitumen), via the library's colour knob.
"""
import argparse
import math
import pathlib
import random
import sys

import bpy

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "materials"))
sys.path.insert(0, str(HERE.parent / "lookdev"))
import age  # noqa: E402
import matlib  # noqa: E402
from cycles_gpu import use_gpu  # noqa: E402
from render_materials import CAMS, GROOT_CAMS, WALL_Y, camera, plane, render  # noqa: E402

STATES = {"nieuw": 0.0, "gebruikt": 0.5, "oud": 1.0}
ASFALT_TINT = {"nieuw": (0.55, 0.55, 0.55), "gebruikt": (0.85, 0.85, 0.85), "oud": (1.0, 1.0, 1.0)}


def parse():
    argv = sys.argv[sys.argv.index("--") + 1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("dir")
    ap.add_argument("--states", default="nieuw,gebruikt,oud")
    ap.add_argument("--samples", type=int, default=None)
    ap.add_argument("--res", default=None)
    return ap.parse_args(argv)


def main():
    a = parse()
    d = pathlib.Path(a.dir).resolve()
    bpy.ops.wm.open_mainfile(filepath=str(d / "scene.blend"))
    scene = bpy.context.scene
    use_gpu(scene, "age")
    if a.samples:
        scene.cycles.samples = a.samples
    if a.res:
        scene.render.resolution_x, scene.render.resolution_y = (int(v) for v in a.res.split("x"))

    brick = matlib.apply_preset("baksteen")
    matlib.set_knobs(brick, dirt=0.0, wet=0.0)
    age.wrap_material(brick)
    wall = plane("AGE_muur", brick)
    wall.rotation_euler = (math.radians(90), 0, 0)
    wall.location = (0.0, WALL_Y, 1.0)
    wall_cams = {"dichtbij": camera("muur_dichtbij", *CAMS["wall"]["dichtbij"]),     # niveau 2 close-up (1.3 m high)
                 "voet": camera("muur_voet", (0.45, WALL_Y - 1.3, 0.75), (0.62, WALL_Y, 0.15), 50.0),  # foot + ground
                 "heel": camera("muur_heel", (0.0, WALL_Y - 4.6, 1.1), (0.0, WALL_Y, 1.0), 50.0)}      # whole wall

    road = matlib.apply_preset("asfalt")
    matlib.set_knobs(road, dirt=0.0, wet=0.0)
    age.wrap_material(road)
    floor = plane("AGE_asfalt", road, 10.0, 10.0, grid=1000)
    floor.location = (0.0, 4.3, 0.003)
    road_cams = {"dichtbij": camera("asfalt_dichtbij", *CAMS["floor"]["dichtbij"]),
                 "veraf": camera("asfalt_veraf", *GROOT_CAMS["floor"])}

    for state in a.states.split(","):
        t = STATES[state]
        # wall: the floor plane is hidden (it would cut through the wall's splash zone)
        floor.hide_render, wall.hide_render = True, False
        age.set_age(brick, t)
        for k, cam in wall_cams.items():
            render(scene, cam, d / f"muur_{state}_{k}.png")
        floor.hide_render, wall.hide_render = False, True
        age.set_age(road, t, moss=0.0)
        matlib.set_knobs(road, color=ASFALT_TINT[state])
        rng = random.Random(5)
        decals = age.cracks([floor], t, rng, ((0.15, 0.85), (-0.65, -0.15)), count_old=2)   # in the close-up
        decals += age.cracks([floor], t, rng, ((-5.0, 5.0), (-0.6, 9.2)), count_old=16)
        print(f"[age] asfalt {state}: {len(decals)} cracks", flush=True)
        for k, cam in road_cams.items():
            render(scene, cam, d / f"asfalt_{state}_{k}.png")
        for o in decals:
            bpy.data.objects.remove(o, do_unlink=True)


main()
