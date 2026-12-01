"""Re-import only the district's car meshes (after tools/life/prep_cars.py), without rebuilding the whole life layer.
The actors in /Game/Maps/Wijk point at these assets, so they pick up the new meshes as they are.

  python tools/unreal/run_ue.py reimport_cars "Auto's" "nieuwe normals" --cmd tools/life/reimport_cars.py
"""
import json
import pathlib

import unreal

ROOT = pathlib.Path(__file__).resolve().parents[2]
LIFE = json.loads((ROOT / "assets" / "life" / "grachtengordel_oost" / "life.json").read_text())
eal = unreal.EditorAssetLibrary
ses = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.EditorStaticMeshLibrary   # commandlet: no subsystem


def reimport(src, dest, name):
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = str(src), dest, name
    t.automated, t.save, t.replace_existing = True, True, True
    o = unreal.FbxImportUI()
    o.import_mesh, o.import_materials, o.import_textures = True, False, False   # the actors keep their own materials
    o.mesh_type_to_import = unreal.FBXImportType.FBXIT_STATIC_MESH
    o.static_mesh_import_data.combine_meshes = True
    o.static_mesh_import_data.build_nanite = True
    o.static_mesh_import_data.generate_lightmap_u_vs = False
    t.options = o
    before = [str(s.material_slot_name) for s in unreal.load_asset(f"{dest}/{name}").static_materials] if eal.does_asset_exist(f"{dest}/{name}") else None
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    sm = unreal.load_asset(f"{dest}/{name}")
    assert sm, f"import failed: {src}"
    after = [str(s.material_slot_name) for s in sm.static_materials]
    assert before is None or before == after, f"{name}: material slots changed {before} -> {after}"
    bs = ses.get_lod_build_settings(sm, 0)
    if bs.get_editor_property("distance_field_resolution_scale") != 0.0:   # same as build_life.lean()
        bs.set_editor_property("distance_field_resolution_scale", 0.0)
        ses.set_lod_build_settings(sm, 0, bs)
    eal.save_loaded_asset(sm)
    unreal.log_warning(f"[cars] {name}: {len(after)} slots")


for car in LIFE["cars"]:
    d = ROOT / "assets" / "life" / "cars" / car
    dest = f"/Game/Life/CarsLean/{car}"
    for part in ("full", "body", "wheel_l", "wheel_r"):
        if (d / f"{part}.fbx").exists() and eal.does_asset_exist(f"{dest}/SM_{car}_{part}"):
            reimport(d / f"{part}.fbx", dest, f"SM_{car}_{part}")
