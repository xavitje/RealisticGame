"""Rafi 13-12: start and "start over" in the base. Puts the one PlayerStart of /Game/Maps/Wereld at LAB_START="x,y,z,yaw"
(Unreal cm, z = floor + 92, the capsule centre) and keeps it always loaded. Start and respawn take the first PlayerStart
(LabGameMode, LabCombatComponent::ServerRespawn), so any others are removed. Never run while another thread saves the Wereld.

  LAB_START="..." python tools/unreal/run_ue.py wereld_start "Wereld start" "basis" --timeout 1800 "--args=-ExecutePythonScript=<repo>/tools/unreal/wereld_start.py"
"""
import os
import pathlib
import sys

import unreal

os.environ["LAB_NO_AUTORUN"] = "1"
os.environ["LAB_WORLD_LIB"] = "1"
os.environ["LAB_CITY_LIB"] = "1"
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import build_world_city as bwc  # noqa: E402

x, y, z, yaw = (float(v) for v in os.environ["LAB_START"].split(","))
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
assert bwc.les.load_level(bwc.MAP), f"cannot load {bwc.MAP}"
bwc.load_all()
starts = [a for a in eas.get_all_level_actors() if a.get_class().get_name() == "PlayerStart"]
for a in starts[1:]:
    eas.destroy_actor(a)
s = starts[0] if starts else eas.spawn_actor_from_class(unreal.PlayerStart, unreal.Vector(x, y, z))
s.modify()
s.set_actor_location_and_rotation(unreal.Vector(x, y, z), unreal.Rotator(0.0, 0.0, yaw), False, False)
s.set_editor_property("is_spatially_loaded", False)
unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
unreal.log_warning(f"[start] PlayerStart at {s.get_actor_location()} yaw {yaw} (removed {max(0, len(starts) - 1)} others); saved")
