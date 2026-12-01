"""Load every static mesh (and its materials) under the given folders once in the editor, so their render data
(Nanite, distance fields) is built into the derived-data cache: a -game start then reads it instead of building it
while you look at a black screen (1-12: after shared Wijk materials were re-saved, every tile was rebuilt at start).
  python tools/unreal/run_ue.py warm_ddc "Cache" "Wijk" --cmd tools/unreal/warm_ddc.py --timeout 3600"""
import time

import unreal

FOLDERS = ["/Game/Wijk", "/Game/Life", "/Game/Stad", "/Game/Lab"]
reg = unreal.AssetRegistryHelpers.get_asset_registry()
reg.scan_paths_synchronous(FOLDERS, True)
t0 = time.time()
n = 0
for f in FOLDERS:
    for d in reg.get_assets_by_path(f, recursive=True):
        if str(d.asset_class_path.asset_name) in ("StaticMesh", "Material", "MaterialInstanceConstant"):
            d.get_asset()
            n += 1
unreal.AssetCompilingManager.finish_all_compilation() if hasattr(unreal, "AssetCompilingManager") else None
unreal.log_warning(f"[ddc] {n} assets loaded and built in {time.time() - t0:.0f} s")
