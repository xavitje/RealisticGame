"""Place the sea front (tools/city/zee_export.py -> LAB_BUILDING=zee import_basis.py) in /Game/Maps/Wereld: the dike,
beach, piers and lighthouse (Zee), the armour rock (zee_stenen) and the sea with the swimming contract (zee_water).
Replaces earlier copies; run after wereld_rand.py (the rand stops at the coast since 07-12).

  python tools/unreal/run_ue.py wereld_zee "Wereld zee" "zee" --timeout 1800 "--args=-ExecutePythonScript=D:/RG_x/tools/unreal/wereld_zee.py"
"""
import os
import pathlib
import sys

import unreal

os.environ["LAB_NO_AUTORUN"] = "1"
os.environ["LAB_WORLD_LIB"] = "1"
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "unreal"))
import build_world_city as bwc  # noqa: E402  (LAB_WORLD_LIB: importing does not run it)

PARTS = (("SM_zee", "Zee"), ("SM_zee_stenen", "zee_stenen"), ("SM_zee_water", "zee_water"))
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
assert bwc.les.load_level(bwc.MAP), f"cannot load {bwc.MAP}"
bwc.load_all()
for a in [a for a in eas.get_all_level_actors() if a.get_actor_label() in [lb for _, lb in PARTS]]:
    eas.destroy_actor(a)
o, r = unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0)
for sm, label in PARTS:
    a = bwc.mark(eas.spawn_actor_from_object(unreal.load_asset(f"/Game/Stad/Meshes/{sm}"), o, r), label)
    if label == "Zee":            # polder_pcg.py's rays may hit it: grass v2 blades on the dike's grass slopes
        a.tags = list(a.tags) + ["lab_polder_grond"]
    if label == "zee_water":
        bwc.swim(a)
        smc = a.get_component_by_class(unreal.StaticMeshComponent)
        smc.set_cast_shadow(False)          # a flat sea casting onto itself: suspected source of the edge lines (07-12)
        smc.set_editor_property("affect_distance_field_lighting", False)
unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
unreal.log_warning("[ue] Wereld zee: Zee, zee_stenen, zee_water placed; saved")
unreal.SystemLibrary.quit_editor()
