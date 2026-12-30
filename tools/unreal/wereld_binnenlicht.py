"""30-12: the rooms of a building after its house tiles lost their distance field (wereld_schaduw.py): the bluish glow is gone, so some are darker by day.
Adds stops to the exposure correction of the building's own volumes (tag lab_own_<building>), no lamps: they cost frames, and LabHeist resets their strength.
  LAB_KETEN=wereld_binnenlicht   LAB_BINNEN=supermarkt_nb:0.7,supermarkt:0.7      LAB_BINNEN=terug: the old values back
The old values are in assets/street/stad2/binnenlicht_oud.json, written before anything changes; running it twice gives the same result."""
import json
import os
import pathlib

import unreal

F = pathlib.Path(__file__).resolve().parents[2] / "assets" / "street" / "stad2" / "binnenlicht_oud.json"
ask = os.environ["LAB_BINNEN"]
old = json.loads(F.read_text()) if F.exists() else {}
plus = {} if ask == "terug" else {k: float(v) for k, v in (q.split(":") for q in ask.split(","))}
todo = []
for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():
    if isinstance(a, unreal.PostProcessVolume):
        name = next((str(t)[8:] for t in a.tags if str(t).startswith("lab_own_")), None)
        if name in plus or (ask == "terug" and a.get_path_name() in old):
            todo.append((a, name))
assert todo and set(plus) <= {n for _, n in todo}, (ask, [n for _, n in todo])
for a, _ in todo:
    old.setdefault(a.get_path_name(), a.get_editor_property("settings").auto_exposure_bias)
F.write_text(json.dumps(old, indent=1))
for a, name in todo:
    s = a.get_editor_property("settings")
    s.set_editor_property("auto_exposure_bias", old[a.get_path_name()] + plus.get(name, 0))
    a.modify()
    a.set_editor_property("settings", s)
    unreal.log_warning(f"[binnenlicht] {name}: {old[a.get_path_name()]:.2f} -> {a.get_editor_property('settings').auto_exposure_bias:.2f}")
assert unreal.EditorLoadingAndSavingUtils.save_packages([a.get_package() for a, _ in todo], False)
unreal.log_warning(f"[binnenlicht] {len(todo)} volumes saved")
