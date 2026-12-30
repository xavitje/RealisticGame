"""30-12: light of the car park in the Wereld: no distance field shade, softer lamps, and an exposure that may adapt (fixed EV 7.5 made the inside white).
  LAB_KETEN=wereld_garage_licht   Old: field on, 6000 lm, EV 7.5 fixed (LAB_GARAGE=terug)."""
import os

import unreal

BACK = os.environ.get("LAB_GARAGE") == "terug"
LM, LOW, HIGH = (6000, 7.5, 7.5) if BACK else (2500, 4, 10)
mesh = lamps = rooms = 0
for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():
    for c in a.get_components_by_class(unreal.StaticMeshComponent):
        if c.static_mesh and c.static_mesh.get_name() == "SM_parkeergarage":
            c.set_editor_property("affect_distance_field_lighting", BACK)
            a.modify()
            mesh += 1
    if not a.actor_has_tag("lab_own_parkeergarage"):
        continue
    for c in a.get_components_by_class(unreal.PointLightComponent):
        c.set_editor_property("intensity", LM)
        a.modify()
        lamps += 1
    if isinstance(a, unreal.PostProcessVolume):
        s = a.get_editor_property("settings")
        s.set_editor_property("auto_exposure_min_brightness", 0.125 * 2 ** LOW)
        s.set_editor_property("auto_exposure_max_brightness", 0.125 * 2 ** HIGH)
        s.set_editor_property("override_histogram_log_max", not BACK)      # the meter stops at 2^4 by default
        s.set_editor_property("histogram_log_max", 12.0)
        a.set_editor_property("settings", s)
        rooms += 1
assert mesh and lamps == 115 and rooms, (mesh, lamps, rooms)
assert unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
unreal.log_warning(f"[schaduw] car park: {mesh} meshes, {lamps} lamps {LM} lm, {rooms} rooms EV {LOW}..{HIGH}, saved")
