"""Passers-by run at body LOD >= 2 (tools/life/budget.py MIN_LOD), but some outfits (the Fab SurvivorOutfit and the
soldier set) have only LOD 0: the LOD sync cannot take them down, they keep skinning to bones the body dropped at LOD 2,
and those parts stretch (Rafi 30-11 "misvormde arm en kleding"). Give such an outfit the body's LOD settings (same
reduction and bones to remove) and generate the missing LODs.
  python tools/unreal/run_ue.py outfit_lods "Outfits" "LODs" --cmd tools/people/outfit_lods.py [-- Bram ...]"""
import sys

import unreal

eal = unreal.EditorAssetLibrary
lib = unreal.EditorSkeletalMeshLibrary
reg = unreal.AssetRegistryHelpers.get_asset_registry()
only = [a for a in sys.argv[1:] if not a.startswith("-")]
for d in reg.get_assets_by_path("/Game/MetaHumans", recursive=True):
    path = str(d.package_name)
    if str(d.asset_class_path.asset_name) != "SkeletalMesh" or "/Clothing/" not in path:
        continue
    person = path.split("/")[3]
    if only and person not in only:
        continue
    outfit = d.get_asset()
    if lib.get_lod_count(outfit) > 1:
        continue
    body = unreal.load_asset(f"/Game/MetaHumans/{person}/Body/SKM_{person}_BodyMesh")
    settings = body.get_editor_property("lod_settings") if body else None
    if not settings:
        unreal.log_warning(f"[lods] {path}: no body LOD settings, skipped")
        continue
    outfit.set_editor_property("lod_settings", settings)
    ok = lib.regenerate_lod(outfit, lib.get_lod_count(body), True, False)
    eal.save_loaded_asset(outfit)
    unreal.log_warning(f"[lods] {path}: regenerate {ok}, now {lib.get_lod_count(outfit)} LODs (body {lib.get_lod_count(body)}, settings {settings.get_name()})")
