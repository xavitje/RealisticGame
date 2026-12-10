"""LAB_SETUP_PY for shoot_wereld (unsaved): the Wereld's unbound post process with a lower exposure clamp, to test the
dark shadow side (10-12). LAB_EV_MIN = lowest EV100 the eye may adapt to (build_world_city.light: 14.5)."""
import os
import unreal

ev = float(os.environ.get("LAB_EV_MIN", "13.0"))
for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():
    if isinstance(a, unreal.PostProcessVolume) and a.unbound:
        s = a.settings
        s.set_editor_property("auto_exposure_min_brightness", 2 ** ev / 8)
        a.settings = s
        unreal.log_warning(f"[expo] {a.get_actor_label()}: exposure min EV100 {ev}")
