"""Museumkraak: stills of the museum guard (Bewaker_Jan) in uniform, through Sequencer + Movie Render Queue.

Run: python tools/people/run_ue.py guard_film 1200
Scene from scene.py (floor, low sun, sky). Shots: full body front, full body 3/4, back, chest/shoulder close-up.
Output: renders/museumkraak/guard/<shot>.<frame>.png, then the editor quits (scene.render).
"""
import os
import pathlib

import unreal

import guard_epaulettes
from scene import FPS, IDLE, person, cine, new_sequence, anim_track, camera_cuts, render

jan, body = person("Bewaker_Jan", (0, 0, 0), 270)  # yaw = heading - 90: faces +X (into the low sun), towards the cameras
guard_epaulettes.attach(body)
cams = [cine("voor", (420, 0, 110), (0, 0, 100), 50.0),
        cine("driekwart", (300, 300, 120), (0, 0, 100), 50.0),
        cine("achter", (-420, -60, 120), (0, 0, 105), 50.0),
        cine("borst", (130, 55, 145), (0, 8, 135), 85.0),
        cine("links", (10, 160, 140), (0, 0, 135), 50.0),   # his left side (he faces +X)
        cine("rechts", (10, -160, 140), (0, 0, 135), 50.0)]
SHOT = 2 * FPS
end = SHOT * len(cams)
seq = new_sequence("LS_Bewaker", end)
seq.add_possessable(jan)
anim_track(seq, body, [(unreal.load_asset(IDLE), 0, end)])
camera_cuts(seq, [(c, i * SHOT, (i + 1) * SHOT) for i, c in enumerate(cams)])
render(seq, pathlib.Path(__file__).resolve().parents[2] / "renders" / "museumkraak" / os.environ.get("GUARD_FILM_OUT", "guard"))

