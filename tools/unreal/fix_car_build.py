"""Car meshes: no mesh distance field (each 150k-triangle car built one at load: the game crawled, 1-12) and keep the
normals from the fbx (tools/life/prep_cars.py makes them clean; Unreal's recomputed ones crumple the paint again).
  python tools/unreal/run_ue.py fix_car_build "Auto's" "build settings" --task script:tools/unreal/fix_car_build.py
(the GUI editor: in a commandlet the build settings did not stick)"""
import unreal

lib = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.EditorStaticMeshLibrary
reg = unreal.AssetRegistryHelpers.get_asset_registry()
reg.scan_paths_synchronous(["/Game/Life/CarsLean"], True)
n = 0
for d in reg.get_assets_by_path("/Game/Life/CarsLean", recursive=True):
    if str(d.asset_class_path.asset_name) != "StaticMesh":
        continue
    sm = d.get_asset()
    bs = lib.get_lod_build_settings(sm, 0)
    bs.set_editor_property("distance_field_resolution_scale", 0.0)
    bs.set_editor_property("recompute_normals", False)
    bs.set_editor_property("generate_distance_field_as_if_two_sided", False)
    lib.set_lod_build_settings(sm, 0, bs)
    unreal.EditorAssetLibrary.save_loaded_asset(sm)
    after = lib.get_lod_build_settings(sm, 0)
    unreal.log_warning(f"[carbuild] {d.asset_name}: df {after.get_editor_property('distance_field_resolution_scale')}, "
                       f"recompute normals {after.get_editor_property('recompute_normals')}")
    n += 1
unreal.log_warning(f"[carbuild] {n} meshes")
