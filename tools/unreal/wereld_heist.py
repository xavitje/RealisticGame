"""Place the museum heist actors in /Game/Maps/Wereld (step 1: the night guards) from tools/buildings/museum_heist.py.
Removes what a previous run placed (tag lab_heist) and saves. Never run while another thread saves the Wereld.

  python tools/unreal/run_ue.py wereld_heist "Wereld kraak" "bewakers" --timeout 1800 "--args=-ExecutePythonScript=<repo>/tools/unreal/wereld_heist.py"
"""
import os
import pathlib
import sys

import unreal

os.environ["LAB_NO_AUTORUN"] = "1"
os.environ["LAB_WORLD_LIB"] = "1"
os.environ["LAB_CITY_LIB"] = "1"
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "unreal"))
sys.path.insert(0, str(ROOT / "tools" / "buildings"))
import build_world_city as bwc  # noqa: E402
import museum_heist  # noqa: E402

TAG = "lab_heist"
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def ue(p):
    return unreal.Vector(p[0] * 100.0, -p[1] * 100.0, p[2] * 100.0)     # city (x east, y north) -> Unreal cm


def main():
    assert bwc.les.load_level(bwc.MAP), f"cannot load {bwc.MAP}"
    bwc.load_all()
    gone = 0
    for a in eas.get_all_level_actors():
        if a.actor_has_tag(TAG):
            eas.destroy_actor(a)
            gone += 1
    post_cls = unreal.LabGuardPost        # C++ (LabHeist.h): needs the editor built with it
    rs = museum_heist.routes()
    for r in rs:
        pts = [ue(p) for p in r["points"]]
        a = eas.spawn_actor_from_class(post_cls, pts[0])
        a.set_actor_label(f"Kraak_bewaker_{r['name']}")
        a.set_editor_property("route", pts)
        a.set_editor_property("wait", [float(w) for w in r["wait"]])
        a.set_editor_property("body", r["body"])
        a.tags = list(a.tags) + [TAG]
        a.set_editor_property("is_spatially_loaded", False)    # always there: the guard must exist before you walk in
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    unreal.log_warning(f"[ue] Wereld heist: removed {gone}, placed {len(rs)} guard posts; saved")


main()
unreal.SystemLibrary.quit_editor()
