"""One-off: change only the light of ONE own building in /Game/Maps/Wereld, without re-spawning anything (a full
wereld_own.py run re-spawns the mesh and can make fresh HLODs outdated). For actors tagged lab_own_<name>: every point
light to LAB_OWN_LM lumen, every post-process volume's auto-exposure min/max brightness to 0.125 * 2**LAB_OWN_EV. Saves.
  set LAB_OWN=parkeergarage LAB_OWN_LM=6000 LAB_OWN_EV=7.5
  python tools/unreal/run_ue.py wereld_own_light "Wereld licht" "parkeergarage" --timeout 1800 "--args=-ExecutePythonScript=<repo>/tools/unreal/wereld_own_light.py"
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
import build_world_city as bwc  # noqa: E402

NAME = os.environ.get("LAB_OWN", "parkeergarage")
TAG = f"lab_own_{NAME}"
LM = float(os.environ.get("LAB_OWN_LM", "6000"))
EV = float(os.environ.get("LAB_OWN_EV", "7.5"))
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def main():
    assert bwc.les.load_level(bwc.MAP), f"cannot load {bwc.MAP}"
    bwc.load_all()
    lights = volumes = 0
    bright = 0.125 * 2 ** EV
    for a in eas.get_all_level_actors():
        if not a.actor_has_tag(TAG):
            continue
        for c in a.get_components_by_class(unreal.PointLightComponent):
            c.set_editor_property("intensity_units", unreal.LightUnits.LUMENS)
            c.set_editor_property("intensity", LM)
            lights += 1
        if isinstance(a, unreal.PostProcessVolume):
            s = a.get_editor_property("settings")
            s.set_editor_property("override_auto_exposure_min_brightness", True)
            s.set_editor_property("override_auto_exposure_max_brightness", True)
            s.set_editor_property("auto_exposure_min_brightness", bright)
            s.set_editor_property("auto_exposure_max_brightness", bright)
            a.set_editor_property("settings", s)
            volumes += 1
    assert lights and volumes, f"nothing tagged {TAG}: {lights} lights, {volumes} volumes"
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    unreal.log_warning(f"[ue] Wereld {NAME} light: {lights} point lights to {LM:.0f} lm, {volumes} exposure volumes "
                       f"to {bright:.2f} ({EV} EV100); saved")


main()
unreal.SystemLibrary.quit_editor()
