"""Read only: every nearly flat face of the tile meshes and of their new ground between -3 and 16 cm, for tools/city/gazon_scan.py.
  LAB_KAART=0 LAB_KETEN=tegel_laag LAB_LAAG=out.json [LAB_KEYS=-14_-5,...]   (GeometryScripting)
  out: {tile: {"oud"|"nieuw": {slot: [[triangle number, x, y, z, x, y, z, x, y, z], ...]}}} in cm, Unreal axes"""
import json
import os
import pathlib

import unreal

GS, Q = unreal.GeometryScript_MeshSelection, unreal.GeometryScript_MeshQueries
ST = pathlib.Path(__file__).resolve().parents[2] / "assets" / "street" / "stad2" / "tiles.json"


def pick(r, kind):
    return next(v for v in (r if isinstance(r, tuple) else (r,)) if isinstance(v, kind))


def low(path):
    sm, dm, tri = unreal.load_asset(path), unreal.DynamicMesh(), unreal.GeometryScriptMeshSelectionType.TRIANGLES
    unreal.GeometryScript_AssetUtils.copy_mesh_from_static_mesh_v2(sm, dm, unreal.GeometryScriptCopyMeshFromAssetOptions(),
                                                                   unreal.GeometryScriptMeshReadLOD(lod_type=unreal.GeometryScriptLODType.SOURCE_MODEL), False)
    b, out = sm.get_bounding_box(), {}
    box = pick(GS.select_mesh_elements_in_box(dm, unreal.Box(unreal.Vector(b.min.x - 1, b.min.y - 1, -3.0), unreal.Vector(b.max.x + 1, b.max.y + 1, 16.0)), tri, False, 3),
               unreal.GeometryScriptMeshSelection)
    for i, m in enumerate(sm.static_materials):
        s = pick(GS.select_mesh_elements_by_material_id(dm, i, tri), unreal.GeometryScriptMeshSelection)
        s = GS.combine_mesh_selections(s, box, unreal.GeometryScriptCombineSelectionMode.INTERSECTION)
        rows = []
        for t in pick(GS.convert_mesh_selection_to_index_array(dm, s), unreal.Array):
            p = [v for v in Q.get_triangle_positions(dm, t) if isinstance(v, unreal.Vector)]
            area = abs((p[1].x - p[0].x) * (p[2].y - p[0].y) - (p[2].x - p[0].x) * (p[1].y - p[0].y))
            if area > 50 and max(v.z for v in p) - min(v.z for v in p) < 4:
                rows.append([t] + [round(c, 1) for v in p for c in (v.x, v.y, v.z)])
        if rows:
            out[str(m.material_slot_name)] = rows
    return out


keys = [k for k in os.environ.get("LAB_KEYS", "").split(",") if k] or list(json.loads(ST.read_text(encoding="utf-8")))
res = {}
for n, k in enumerate(keys):
    paths = {"oud": f"/Game/Stad2Tegels/Meshes/SM_tile_{k}", "nieuw": f"/Game/Stad2Tegels/Meshes/SM_tile_{k}_grond"}
    res[k] = {w: low(p) for w, p in paths.items() if unreal.EditorAssetLibrary.does_asset_exist(p)}
    if n % 20 == 19:
        unreal.SystemLibrary.collect_garbage()
        unreal.log_warning(f"[palen] {n + 1}/{len(keys)} tiles read")
pathlib.Path(os.environ["LAB_LAAG"]).write_text(json.dumps(res))
unreal.log_warning(f"[palen] {len(res)} tiles written")
