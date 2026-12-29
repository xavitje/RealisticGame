"""10-12: the sea bed (zee_oceaan_bed*, ocean_test.py: harbour 6 m, then 25 m deeper per km) as GROUND for the water
zone. The zone only renders landscapes and actors with a WaterTerrainComponent into its water-info depth; with neither,
every texel got r.Water.OceanFallbackDepth (600 cm) and the ocean's target_wave_mask_depth (30 m) left the waves at
600/3000 = 20 % everywhere, also far outside the piers. A WaterTerrainComponent on each bed plane fixes that.
  python tools/unreal/run_ue.py wereld_zeebodem "Wereld zeebodem" "terrain" --timeout 1800
      "--args=-EnablePlugins=Water,PCG,PCGGeometryScriptInterop -ExecutePythonScript=D:/RG_y/tools/unreal/wereld_zeebodem.py"
"""
import os
import pathlib
import sys

import unreal

os.environ["LAB_NO_AUTORUN"] = os.environ["LAB_WORLD_LIB"] = "1"
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import build_world_city as bwc  # noqa: E402

eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
assert bwc.les.load_level(bwc.MAP), f"cannot load {bwc.MAP}"
bwc.load_all()
beds = [a for a in eas.get_all_level_actors() if a.get_actor_label().startswith("zee_oceaan_bed")]
assert beds, "no zee_oceaan_bed actors"
done = []
for a in beds:
    if a.get_component_by_class(unreal.WaterTerrainComponent):
        done.append((a.get_actor_label(), "had one"))
        continue
    root = sds.k2_gather_subobject_data_for_instance(a)[0]
    h, fail = sds.add_new_subobject(unreal.AddNewSubobjectParams(parent_handle=root, new_class=unreal.WaterTerrainComponent))
    assert not fail.is_empty() is False or a.get_component_by_class(unreal.WaterTerrainComponent), f"{a.get_actor_label()}: {fail}"
    done.append((a.get_actor_label(), round(a.get_actor_location().z), "added"))
for z in [z for z in eas.get_all_level_actors() if isinstance(z, unreal.WaterZone)]:
    z.mark_for_rebuild(unreal.WaterZoneRebuildFlags.ALL) if hasattr(z, "mark_for_rebuild") else None
unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
unreal.log_warning(f"[zeebodem] {done}; saved")
unreal.SystemLibrary.quit_editor()
