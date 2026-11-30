"""Niveau 6: screenshots and frame times of the Reguliersgracht level in the UE 5.8 editor (GUI, real GPU rendering).

Run: UnrealEditor.exe unreal/RealismLab/RealismLab.uproject -ExecutePythonScript=tools/unreal/shoot.py
For every Cam_* in the level: put the editor viewport on it, let Lumen settle (120 frames), measure 300 frames
(average fps, 1 % low, from the editor tick), take a 1920x1080 high-res screenshot through the camera, next camera;
writes unreal/RealismLab/Saved/lab_fps.json and quits the editor. Screenshots land in Saved/Screenshots/.
Note: editor fps include the editor UI; a packaged game is faster. It is the honest lower bound.
"""
import json
import os

import unreal

SETTLE, MEASURE, AFTER = 120, 300, 90
ues = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
cams = sorted([a for a in eas.get_all_level_actors() if a.get_actor_label().startswith("Cam_")],
              key=lambda a: a.get_actor_label())
_only = [x for x in os.environ.get("LAB_CAMS", "").split(",") if x]     # e.g. LAB_CAMS=museum_,politie_
if _only:
    cams = [a for a in cams if any(a.get_actor_label()[4:].startswith(x) for x in _only)]
state = dict(i=0, frame=0, dts=[], results={})
# (the editor's background throttle is switched off in Config/DefaultEditorPerProjectUserSettings.ini, make_project.py)
unreal.SystemLibrary.execute_console_command(None, "t.MaxFPS 0")
unreal.SystemLibrary.execute_console_command(None, "r.VSync 0")


def tick(dt):
    if state["i"] >= len(cams):
        path = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()) + "lab_fps.json"
        with open(path, "w") as f:
            json.dump(state["results"], f, indent=1)
        unreal.log(f"[ue] fps -> {path}: {state['results']}")
        unreal.unregister_slate_post_tick_callback(handle)
        unreal.SystemLibrary.quit_editor()
        return
    cam = cams[state["i"]]
    name = cam.get_actor_label()[4:]
    f = state["frame"]
    if f == 0:
        ues.set_level_viewport_camera_info(cam.get_actor_location(), cam.get_actor_rotation())
        state["dts"] = []
    elif SETTLE <= f < SETTLE + MEASURE:
        state["dts"].append(dt)
    elif f == SETTLE + MEASURE:
        d = sorted(state["dts"])
        avg = sum(d) / len(d)
        low = d[int(len(d) * 0.99) - 1]
        state["results"][name] = dict(avg_fps=round(1 / avg, 1), low1_fps=round(1 / low, 1), avg_ms=round(avg * 1000, 2))
        unreal.AutomationLibrary.take_high_res_screenshot(1920, 1080, f"ue_{name}.png", camera=cam)
    elif f >= SETTLE + MEASURE + AFTER:
        state["i"] += 1
        state["frame"] = -1
    state["frame"] += 1


handle = unreal.register_slate_post_tick_callback(tick)
