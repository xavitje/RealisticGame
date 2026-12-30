"""29-12: delete the corners of old lawns and paths that stick out over the new streets (list: tools/city/gazon_scan.py). Meshes only, no map needed.
  LAB_KAART=0 LAB_KETEN=wereld_gazon_hoek LAB_HOEK=out.json   (GeometryScripting)
Every face must still be where the list says, otherwise the tile is left alone: safe to run again. Undo: the old SM_tile_* (D:/RG_backup/hoeken_3012)."""
import json
import os
import pathlib

import unreal

GS, tri = unreal.GeometryScript_MeshSelection, unreal.GeometryScriptMeshSelectionType.TRIANGLES
todo = json.loads(pathlib.Path(os.environ["LAB_HOEK"]).read_text())
for k in todo:
    sm, dm = unreal.load_asset(f"/Game/Stad2Tegels/Meshes/SM_tile_{k}"), unreal.DynamicMesh()
    slots = [str(m.material_slot_name) for m in sm.static_materials]
    unreal.GeometryScript_AssetUtils.copy_mesh_from_static_mesh_v2(sm, dm, unreal.GeometryScriptCopyMeshFromAssetOptions(),
                                                                   unreal.GeometryScriptMeshReadLOD(lod_type=unreal.GeometryScriptLODType.SOURCE_MODEL), False)

    def same(q):
        p = [c for v in unreal.GeometryScript_MeshQueries.get_triangle_positions(dm, q[0]) if isinstance(v, unreal.Vector) for c in (v.x, v.y, v.z)]
        return len(p) == 9 and all(abs(a - b) < 0.2 for a, b in zip(p, q[1:]))

    if not all(map(same, todo[k])):
        unreal.log_warning(f"[palen] {k}: other faces than in the list, left alone")
        continue
    before = dm.get_triangle_count()
    s = GS.convert_index_array_to_mesh_selection(dm, [q[0] for q in todo[k]], tri)
    s = next(v for v in (s if isinstance(s, tuple) else (s,)) if isinstance(v, unreal.GeometryScriptMeshSelection))
    unreal.GeometryScript_MeshEdits.delete_selected_triangles_from_mesh(dm, s)
    n = before - dm.get_triangle_count()
    assert n == len(todo[k]), (k, n, len(todo[k]))
    o = unreal.GeometryScriptCopyMeshToAssetOptions()
    for flag in ("enable_recompute_normals", "enable_recompute_tangents", "emit_transaction"):
        o.set_editor_property(flag, False)
    unreal.GeometryScript_AssetUtils.copy_mesh_to_static_mesh(dm, sm, o, unreal.GeometryScriptMeshWriteLOD(), False)
    assert [str(m.material_slot_name) for m in sm.static_materials] == slots, "material slots changed"
    assert sm.get_editor_property("nanite_settings").enabled, "Nanite went off"
    assert unreal.EditorAssetLibrary.save_loaded_asset(sm, False), k
    unreal.log_warning(f"[palen] {k}: {n} faces out of {before}")
