"""Replace only the polder actors (Rand + rand_sloot) in /Game/Maps/Wereld after a rand re-import (tools/city/rand.py
--export, LAB_BUILDING=rand import_basis.py), as build_world_city.py places them; the tree rows stay (same seed).

  python tools/unreal/run_ue.py wereld_rand "Wereld rand" "rand" --timeout 1800 "--args=-ExecutePythonScript=D:/RealisticGame/tools/unreal/wereld_rand.py"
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

eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
assert bwc.les.load_level(bwc.MAP), f"cannot load {bwc.MAP}"
bwc.load_all()
old = [a for a in eas.get_all_level_actors() if a.get_actor_label() in ("Rand", "rand_sloot")]
assert len(old) == 2, [a.get_actor_label() for a in old]
for a in old:
    eas.destroy_actor(a)
o, r = unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0)
bwc.mark(eas.spawn_actor_from_object(unreal.load_asset("/Game/Stad/Meshes/SM_rand"), o, r), "Rand")
bwc.swim(bwc.mark(eas.spawn_actor_from_object(unreal.load_asset("/Game/Stad/Meshes/SM_rand_water"), o, r), "rand_sloot"))
unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
unreal.log_warning("[ue] Wereld rand: Rand and rand_sloot replaced; saved")
unreal.SystemLibrary.quit_editor()
