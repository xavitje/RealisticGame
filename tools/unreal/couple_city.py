"""Rafi 1-12: one game, one world. The Wijk (/Game/Maps/Wijk, World Partition, with its life) is the persistent level;
the city around it with the museum and the crew base (/Game/Maps/Stad_Sub, built by the stad thread, same local
metres) hangs in it as a Level Instance at the origin. Run again after either map is rebuilt: it keeps one instance.

  python tools/unreal/run_ue.py couple_city "Eén wereld" "Stad_Sub in de Wijk" --cmd tools/unreal/couple_city.py
  LAB_UNCOUPLE=1 ... the same: removes it again
"""
import os

import unreal

WIJK, SUB = "/Game/Maps/Wijk", "/Game/Maps/Stad_Sub"
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
assert unreal.EditorAssetLibrary.does_asset_exist(SUB), f"{SUB} is missing (stad thread: run_ue.py stad_sub ... --task stad_sub)"
les.load_level(WIJK)
old = [a for a in eas.get_all_level_actors() if a.get_class().get_name() == "LevelInstance" and a.get_actor_label() == "Stad"]
for a in old:
    eas.destroy_actor(a)
if os.environ.get("LAB_UNCOUPLE"):        # take the city out again (the Wijk alone)
    les.save_current_level()
    unreal.log_warning(f"[city] removed {len(old)} level instance(s) from {WIJK}")
    raise SystemExit(0)
li = eas.spawn_actor_from_class(unreal.LevelInstance, unreal.Vector(0, 0, 0))
li.set_actor_label("Stad")
li.set_editor_property("world_asset", unreal.load_asset(SUB))
# the whole city at once (a regular level, not partitioned); the instance itself always loaded, not by distance
li.set_editor_property("desired_runtime_behavior", unreal.LevelInstanceRuntimeBehavior.LEVEL_STREAMING)
li.set_editor_property("is_spatially_loaded", False)
li.modify()
les.save_current_level()
unreal.log_warning(f"[city] {SUB} in {WIJK} as level instance (replaced {len(old)})")
