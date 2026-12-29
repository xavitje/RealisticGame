"""26-12: the VW bus again from assets/life/cars/vwbus/full.fbx (tools/life/prep_cars.py, now 532k triangles) into the mesh the parked
buses use. Its slots keep their order (the parked cars set their paint per slot), no distance field, the normals of the fbx.
  python tools/unreal/run_ue.py import_bus "Bus" "hoge kwaliteit" --cmd tools/unreal/import_bus.py --timeout 900"""
import pathlib

import unreal

ROOT = pathlib.Path(__file__).resolve().parents[2]
P = "/Game/Life/CarsLean/vwbus/SM_vwbus_full"
unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX false")
old = [(str(s.material_slot_name), s.material_interface) for s in unreal.load_asset(P).static_materials]
t = unreal.AssetImportTask()
t.filename, t.destination_path, t.destination_name = str(ROOT / "assets/life/cars/vwbus/full.fbx"), P.rsplit("/", 1)[0], P.rsplit("/", 1)[1]
t.automated, t.save, t.replace_existing = True, True, True
o = unreal.FbxImportUI()
o.import_mesh, o.import_materials, o.import_textures, o.import_as_skeletal = True, False, False, False
o.mesh_type_to_import = unreal.FBXImportType.FBXIT_STATIC_MESH
o.static_mesh_import_data.combine_meshes = o.static_mesh_import_data.build_nanite = True
o.static_mesh_import_data.generate_lightmap_u_vs = False
o.static_mesh_import_data.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
t.options = o
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
sm = unreal.load_asset(P)
new = [str(s.material_slot_name) for s in sm.static_materials]
assert new == [n for n, _ in old], f"slots {[n for n, _ in old]} -> {new}"
for i, (_, m) in enumerate(old):
    sm.set_material(i, m)
lib = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.EditorStaticMeshLibrary      # none in a commandlet
bs = lib.get_lod_build_settings(sm, 0)
bs.set_editor_property("distance_field_resolution_scale", 0.0)
bs.set_editor_property("recompute_normals", False)
lib.set_lod_build_settings(sm, 0, bs)
unreal.EditorAssetLibrary.save_loaded_asset(sm)
b = sm.get_bounding_box()
unreal.log_warning(f"[ue] bus: slots {new}, stand-in {sm.get_num_triangles(0)} triangles, size {[round(getattr(b.max, k) - getattr(b.min, k)) for k in 'xyz']} cm, "
                   f"nanite {sm.get_editor_property('nanite_settings').get_editor_property('enabled')}, df {lib.get_lod_build_settings(sm, 0).get_editor_property('distance_field_resolution_scale')}")
