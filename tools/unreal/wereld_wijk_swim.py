"""Zwemmen in de Wijk-grachten (Wereld): after the Wijk water tiles were rebuilt with the _float split (build_tile.py)
and imported (build_district.py stage_assets, same mesh paths, so the Tile_<k> actors pick them up), place the Wijk
floating layers without collision and give every water plane the swimming contract (swim()); save only Wereld.
A rerun first removes the Wijk float actors it placed. The tags and collision are set after Modify(), else the World
Partition actor packages were not dirtied and the contract never reached the saved map (found 02-12: 0 of 400 planes).

  python tools/unreal/run_ue.py wereld_wijk_swim "Wereld Wijk zwemmen" "zwem" --timeout 1800 "--args=-ExecutePythonScript=D:/RealisticGame/tools/unreal/wereld_wijk_swim.py"
"""
import os
import pathlib
import sys

import unreal

os.environ["LAB_NO_AUTORUN"] = "1"
os.environ["LAB_WORLD_LIB"] = "1"
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import build_world_city as bwc  # noqa: E402

assert bwc.les.load_level(bwc.MAP), f"cannot load {bwc.MAP}"
bwc.load_all()
old = [a for a in bwc.eas.get_all_level_actors() if a.actor_has_tag(bwc.TAG) and a.get_actor_label().startswith("Wijk_")]
for a in old:
    bwc.eas.destroy_actor(a)
n_f = 0
for p in sorted(bwc.WIJK.glob("tile_*_float.fbx")):
    fl = unreal.load_asset(f"/Game/Wijk/Meshes/SM_{p.stem}")
    if fl:
        bwc.mark(bwc.eas.spawn_actor_from_object(fl, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0)), f"Wijk_{p.stem[5:]}", False)
        n_f += 1
n_w = 0
for a in bwc.eas.get_all_level_actors():
    if not isinstance(a, unreal.StaticMeshActor):
        continue
    c = a.static_mesh_component
    m = c.get_material(0)
    if c.static_mesh and c.static_mesh.get_name() == "Plane" and m and m.get_name() == "M_Water":
        bwc.swim(a)
        n_w += 1
n_t = sum(1 for a in bwc.eas.get_all_level_actors() if isinstance(a, unreal.StaticMeshActor) and a.static_mesh_component.static_mesh
          and a.static_mesh_component.static_mesh.get_path_name().startswith("/Game/Wijk/Meshes/SM_tile_")
          and not a.get_actor_label().startswith("Wijk_"))
assert n_w >= 100 and n_t == 85, f"water planes {n_w}, Wijk tile actors {n_t}"
unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
unreal.log_warning(f"[ue] Wereld Wijk zwemmen: removed {len(old)}, placed {n_f} Wijk floating layers, "
                   f"{n_w} water planes with the swimming contract, {n_t} Wijk tiles; saved")
unreal.SystemLibrary.quit_editor()
