"""Stad stap 4: screenshots of /Game/Maps/Wereld after build_world_city.py, from fixed points in the stadsplan frame.

Run (editor, GUI):
  python tools/unreal/run_ue.py wereld_shots "Wereld shots" "screenshots" --timeout 2400 --args "-ExecutePythonScript=D:/RealisticGame/tools/unreal/shoot_wereld.py"
Loads every World Partition actor (as build_world_city.py), then for each view puts the editor viewport there (no camera
actors: the map stays clean and is not saved), lets Lumen and streaming settle and takes a 1920x1080 high-res screenshot
-> unreal/RealismLab/Saved/Screenshots/WindowsEditor/wereld_<name>.png, then quits.
"""
import os
import pathlib
import sys

import unreal

os.environ["LAB_NO_AUTORUN"] = "1"
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "unreal"))
import build_level as bl  # noqa: E402

MAP = "/Game/Maps/Wereld"
VIEWS = {                       # name: (eye, target) in stadsplan metres (x east, y north, z up)
    "lucht": ((900.0, -1350.0, 650.0), (-50.0, 50.0, 0.0)),            # aerial over the whole city
    "stadshart_politie": ((-650.0, 600.0, 70.0), (-850.0, 380.0, 0.0)),
    "haven_jachthaven": ((600.0, 760.0, 40.0), (600.0, 900.0, 0.0)),
    "wijk_rand": ((-720.0, -150.0, 80.0), (-580.0, -50.0, 0.0)),        # where the Wijk meets the city (x = -600)
    "kerk": ((-200.0, -800.0, 1.7), (-200.0, -880.0, 15.0)),
    "parkeergarage": ((-855.0, 60.0, 25.0), (-855.0, -20.0, 8.0)),
    "tank_stad": ((850.0, 250.0, 12.0), (890.0, 294.0, 2.0)),
    "autosloop": ((620.0, -800.0, 30.0), (620.0, -876.0, 0.0)),
    "polder_sloot": ((-990.0, -420.0, 20.0), (-1150.0, -250.0, 0.0)),
}
SETTLE, AFTER = 300, 120
ues = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
names = [n for n in VIEWS if not os.environ.get("LAB_VIEWS") or n in os.environ["LAB_VIEWS"].split(",")]
state = dict(i=0, frame=0)


def tick(dt):
    if state["i"] >= len(names):
        unreal.log_warning(f"[ue] wereld shots done: {names}")
        unreal.unregister_slate_post_tick_callback(handle)
        unreal.SystemLibrary.quit_editor()
        return
    name = names[state["i"]]
    f = state["frame"]
    if f == 0:
        eye, tgt = VIEWS[name]
        rot = unreal.Vector(tgt[0] - eye[0], -(tgt[1] - eye[1]), tgt[2] - eye[2]).rotator()   # as build_grey_city CAMS
        ues.set_level_viewport_camera_info(bl.ue(eye), rot)
    elif f == SETTLE:
        unreal.AutomationLibrary.take_high_res_screenshot(1920, 1080, f"wereld_{name}.png")
    elif f >= SETTLE + AFTER:
        state["i"] += 1
        state["frame"] = -1
    state["frame"] += 1


assert les.load_level(MAP), f"cannot load {MAP}"
wpl = unreal.WorldPartitionBlueprintLibrary
wpl.load_actors([d.guid for d in wpl.get_actor_descs()])      # only loaded actors render in the editor
unreal.SystemLibrary.execute_console_command(None, "t.MaxFPS 0")
handle = unreal.register_slate_post_tick_callback(tick)
