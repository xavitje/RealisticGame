"""Niveau 8 (mensen), ronde 2: render the MetaHumans through Sequencer + Movie Render Queue (real game-time animation).

Run: python tools/people/run_ue.py film
Builds the scene (scene.py), saves it (MRQ renders a saved map in a PIE world), makes /Game/Film/LS_Mensen with four
camera cuts at 30 fps: Pieter full body, Pieter portrait, Anne portrait (both idle), then Anne walking past Pieter for
CLIP_S seconds (walk animation section + a location track at the speed measured from the animation itself).
Why: in round 1 the editor world did not advance the walk when posed frame by frame (Anne slid with one leg up) and
her hair vanished as soon as her actor moved. A sequence played by MRQ runs the real animation and groom update.
Output: renders/niveau8/film/<shot>.<frame>.png, then the editor quits.
"""
import pathlib

import unreal

from scene import FPS, CLIP_S, IDLE, WALK, person, cine, walk_speed, new_sequence, anim_track, camera_cuts, render

# a MetaHuman faces actor +Y: yaw = heading - 90. Pieter turned 3/4 towards the full-body camera, Anne walks along +X
pieter, p_body = person("Pieter", (0, 0, 0), 229)
anne, a_body = person("Anne", (-450, 250, 0), -90)
anne_grooms = anne.get_components_by_class(unreal.GroomComponent)
idle, walk = unreal.load_asset(IDLE), unreal.load_asset(WALK)
walk.set_editor_property("enable_root_motion", True)  # mesh stays on the actor; the actor carries the travel (pose())
walk.set_editor_property("root_motion_root_lock", unreal.RootMotionRootLock.REF_POSE)
speed = walk_speed(walk)
unreal.log(f"[mensen] measured walk speed {speed:.0f} cm/s (people walk 120-150)")

cams = [cine("pieter_heel", (620, -240, 125), (0, 0, 95), 50.0),     # full body, 50 mm
        cine("pieter_portret", (150, -60, 172), (0, 0, 168), 85.0),  # head and shoulders, 85 mm, eye height
        cine("anne_portret", (-450 + 150, 250 + 70, 152), (-450, 250, 150), 85.0)]  # she stands at x=-450 until the clip
walk_cam = cine("loop", (0, 900, 120), (0, 250, 95), 24.0)  # 24 mm: sees x = -480..480 at Anne



OUT = pathlib.Path(__file__).resolve().parents[2] / "renders" / "niveau8" / "film"
SHOT = 2 * FPS  # frames per still shot: MRQ warm-up + a few frames to pick from

# PIE loads assets from disk: the root-motion lock on the walk (mesh stays on the actor, the track moves the actor)
unreal.EditorAssetLibrary.save_loaded_asset(walk)

walk_start = 3 * SHOT
end = walk_start + int(FPS * CLIP_S)
seq = new_sequence("LS_Mensen", end)
seq.add_possessable(pieter)
seq.add_possessable(anne)
anim_track(seq, p_body, [(idle, 0, end)])
anim_track(seq, a_body, [(idle, 0, walk_start), (walk, walk_start, end)])

# Anne's walk: actor x from her start at the measured root-motion speed
ab = next(b for b in seq.get_bindings() if b.get_name() == anne.get_actor_label())
xf = ab.add_track(unreal.MovieScene3DTransformTrack).add_section()
xf.set_range(0, end)
ch = xf.get_all_channels()  # Location X, Y, Z, Rotation X, Y, Z, Scale X, Y, Z
loc, rot = anne.get_actor_location(), anne.get_actor_rotation()
for i, v in enumerate([loc.x, loc.y, loc.z, rot.roll, rot.pitch, rot.yaw, 1, 1, 1]):
    ch[i].set_default(v)
ch[0].add_key(unreal.FrameNumber(walk_start), loc.x, interpolation=unreal.MovieSceneKeyInterpolation.LINEAR)
ch[0].add_key(unreal.FrameNumber(end), loc.x + speed * CLIP_S, interpolation=unreal.MovieSceneKeyInterpolation.LINEAR)
camera_cuts(seq, [(c, i * SHOT, (i + 1) * SHOT) for i, c in enumerate(cams)] + [(walk_cam, walk_start, end)])
unreal.log(f"[mensen] sequence: {end} frames, walk from frame {walk_start} at {speed:.0f} cm/s")
render(seq, OUT)
