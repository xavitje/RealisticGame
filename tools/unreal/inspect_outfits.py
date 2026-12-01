"""Read-only: LOD counts of every MetaHuman outfit vs its body (a body at a lower LOD drops bones the outfit still
skins to: misshapen arms), and which /Game/Lab materials have a parent outside /Game.
  python tools/unreal/run_ue.py inspect_outfits "Outfits" "lods" --cmd tools/unreal/inspect_outfits.py"""
import unreal

eal = unreal.EditorAssetLibrary
reg = unreal.AssetRegistryHelpers.get_asset_registry()
for d in reg.get_assets_by_path("/Game/MetaHumans", recursive=True):
    if str(d.asset_class_path.asset_name) != "SkeletalMesh":
        continue
    m = d.get_asset()
    n = unreal.EditorSkeletalMeshLibrary.get_lod_count(m)
    unreal.log_warning(f"[outfit] {d.package_name} lods {n}")
for path in ("/Game/Lab/Gear", "/Game/Lab/Parts"):
    for d in reg.get_assets_by_path(path, recursive=True):
        if str(d.asset_class_path.asset_name) != "MaterialInstanceConstant":
            continue
        mi = d.get_asset()
        p = mi.get_editor_property("parent")
        base = mi.get_base_material() if hasattr(mi, "get_base_material") else None
        unreal.log_warning(f"[mat] {d.package_name} parent {p.get_path_name() if p else '-'} base {base.get_path_name() if base else '-'}")
