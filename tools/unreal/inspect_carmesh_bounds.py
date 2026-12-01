"""Read-only: bounds and build settings of the district car meshes (stretched triangles show as bounds larger than the car).
  python tools/unreal/run_ue.py inspect_cars "Auto's" "bounds" --cmd tools/unreal/inspect_carmesh_bounds.py"""
import json
import pathlib

import unreal

ROOT = pathlib.Path(__file__).resolve().parents[2]
eal = unreal.EditorAssetLibrary
for car in ("audi_q8", "busje", "kever", "volvo_s90", "vwbus"):
    size = json.loads((ROOT / "assets" / "life" / "cars" / car / "car.json").read_text())["size"]
    for part in ("full", "body", "wheel_l"):
        p = f"/Game/Life/CarsLean/{car}/SM_{car}_{part}"
        if not eal.does_asset_exist(p):
            continue
        sm = unreal.load_asset(p)
        b = sm.get_bounding_box()
        ext = b.max - b.min
        bs = unreal.EditorStaticMeshLibrary.get_lod_build_settings(sm, 0)
        unreal.log_warning(f"[carmesh] {car}_{part}: {ext.x/100:.2f} x {ext.y/100:.2f} x {ext.z/100:.2f} m (car {size}), "
                           f"df {bs.get_editor_property('distance_field_resolution_scale')}, normals {bs.get_editor_property('recompute_normals')}, "
                           f"tris {unreal.EditorStaticMeshLibrary.get_number_verts(sm, 0)} verts, nanite {sm.get_editor_property('nanite_settings').get_editor_property('enabled')}")
