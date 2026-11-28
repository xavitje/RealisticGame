"""Niveau 8 (mensen), ronde 3: the three outfit sets and the new animations, via Sequencer + Movie Render Queue.

Run: python tools/people/run_ue.py film3     (after make_people.py built the <naam>_<Set> MetaHumans)
Six MetaHumans in a row (Pieter and Anne x heist / missie / undercover), all on the MetaHuman mocap idle; shots:
the line-up, each set as a pair, then Pieter (undercover) waves, Anne (heist) does a teasing hands-on-hips dance and
Pieter (heist) a Fab mocap dance. Output: renders/niveau8/film3/<camera>.<frame>.png, then the editor quits.
"""
import pathlib

import unreal

from scene import FPS, IDLE, person, cine, new_sequence, anim_track, camera_cuts, render, sun

# the cameras look along -Y at the row: the sun comes from behind their left shoulder (it backlit everyone at yaw 150)
sun.set_actor_rotation(unreal.Rotator(0, -28, 235), False)
OUT = pathlib.Path(__file__).resolve().parents[2] / "renders" / "niveau8" / "film3"
SETS = ["Heist", "Missie", "Undercover"]
GAP = 110  # cm between people in the line-up
cast = {}
for i, s in enumerate(SETS):
    for j, naam in enumerate(["Pieter", "Anne"]):
        x = (2 * i + j) * GAP
        cast[f"{naam}_{s}"] = person(f"{naam}_{s}", (x, 0, 0), 0)  # yaw 0: a MetaHuman faces +Y, the cameras

idle = unreal.load_asset(IDLE)


def anim(naam, name):
    """A retargeted animation (retarget.py) in place: root motion locked, so a dance stays on its spot."""
    a = unreal.load_asset(f"/Game/Anim/{naam}/{name}_{naam}")
    assert a, f"missing /Game/Anim/{naam}/{name}_{naam}: run retarget.py"
    a.set_editor_property("enable_root_motion", True)
    a.set_editor_property("root_motion_root_lock", unreal.RootMotionRootLock.REF_POSE)
    unreal.EditorAssetLibrary.save_loaded_asset(a)  # PIE (Movie Render Queue) loads it from disk
    return a


S, L = 2 * FPS, 4 * FPS  # still shot, animation shot (frames)
acts = [("Pieter_Undercover", anim("Pieter", "am_Stand_Wave_02_LHand"), "zwaaien"),
        ("Anne_Heist", anim("Anne", "am_HandsHips_Dance_LookToSide_01_Loop"), "plagen"),
        ("Pieter_Heist", anim("Pieter", "XENO_ImLegit"), "dans")]
start_acts = 4 * S
end = start_acts + len(acts) * L
seq = new_sequence("LS_Sets", end)

mid = 5 * GAP / 2
shots = [(cine("lineup", (mid, 950, 140), (mid, 0, 95), 35.0), 0, S)]
for i, s in enumerate(SETS):
    cx = (2 * i + 0.5) * GAP
    shots.append((cine(f"set_{s.lower()}", (cx + 60, 420, 125), (cx, 0, 100), 50.0), (i + 1) * S, (i + 2) * S))
for k, (naam, a, label) in enumerate(acts):
    x = cast[naam][0].get_actor_location().x
    shots.append((cine(f"{label}_{naam.lower()}", (x + 120, 480, 135), (x, 0, 100), 35.0),  # room for a dance
                  start_acts + k * L, start_acts + (k + 1) * L))
for naam, (actor, body) in cast.items():
    seq.add_possessable(actor)
    act = [(a, start_acts + k * L, start_acts + (k + 1) * L) for k, (n, a, _) in enumerate(acts) if n == naam]
    secs = [(idle, 0, act[0][1]), *act, (idle, act[0][2], end)] if act else [(idle, 0, end)]
    anim_track(seq, body, [s_ for s_ in secs if s_[2] > s_[1]])
camera_cuts(seq, shots)
unreal.log(f"[mensen] sets sequence: {end} frames, {len(shots)} shots")
render(seq, OUT)
