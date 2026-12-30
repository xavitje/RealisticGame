"""29-12: delete the corners of old lawns and paths that stick out over the new streets (list: tools/city/gazon_scan.py). Meshes only, no map needed.
  LAB_KAART=0 LAB_KETEN=wereld_gazon_hoek LAB_HOEK=out.json   (GeometryScripting)
Faces are found by their place (the list comes from the FBX), a face that is already gone is passed over: safe to run again. LAB_TEL=1 only counts what is still there (up to 10 cm higher or lower) and its top height. Undo: the old SM_tile_* (D:/RG_backup/hoeken_3012)."""
import json
import os
import pathlib

import unreal

GS, tri = unreal.GeometryScript_MeshSelection, unreal.GeometryScriptMeshSelectionType.TRIANGLES


def first(r, kind):
    return next(v for v in (r if isinstance(r, tuple) else (r,)) if isinstance(v, kind))


def corners(c):
    return sorted((c[i], c[i + 1], c[i + 2]) for i in (0, 3, 6))


def cell(p):
    return round(sum(v[0] for v in p) / 30), round(sum(v[1] for v in p) / 30)


TEL = os.environ.get("LAB_TEL") == "1"
DZ = 10 if TEL else 2.4
todo = json.loads(pathlib.Path(os.environ["LAB_HOEK"]).read_text())
for k in todo:
    sm, dm = unreal.load_asset(f"/Game/Stad2Tegels/Meshes/SM_tile_{k}"), unreal.DynamicMesh()
    slots = [str(m.material_slot_name) for m in sm.static_materials]
    unreal.GeometryScript_AssetUtils.copy_mesh_from_static_mesh_v2(sm, dm, unreal.GeometryScriptCopyMeshFromAssetOptions(),
                                                                   unreal.GeometryScriptMeshReadLOD(lod_type=unreal.GeometryScriptLODType.SOURCE_MODEL), False)

    at = {}
    for i, slot in enumerate(slots):
        if slot.startswith(("NB_", "Real_", "BT_erf", "Rand_gras")):
            s = first(GS.select_mesh_elements_by_material_id(dm, i, tri), unreal.GeometryScriptMeshSelection)
            for n in first(GS.convert_mesh_selection_to_index_array(dm, s), unreal.Array):
                p = corners([c for v in unreal.GeometryScript_MeshQueries.get_triangle_positions(dm, n) if isinstance(v, unreal.Vector) for c in (v.x, v.y, v.z)])
                at.setdefault(cell(p), []).append((n, p))
    ids = set()
    for q in todo[k]:
        p = corners(q[1:])
        x, y = cell(p)
        ids |= {n for dx in (-1, 0, 1) for dy in (-1, 0, 1) for n, o in at.get((x + dx, y + dy), [])
                if all(abs(s[0] - r[0]) < 0.35 and abs(s[1] - r[1]) < 0.35 and abs(s[2] - r[2]) < DZ for s, r in zip(p, o))}      # z: wereld_gazon_laag.py put some 2 cm lower
    if TEL:
        z = [round(max(v[2] for v in p), 1) for ps in at.values() for n, p in ps if n in ids]
        unreal.log_warning(f"[palen] {k}: {len(ids)} of {len(todo[k])} still there, tops {({v: z.count(v) for v in set(z)})}")
        continue
    if not ids:
        unreal.log_warning(f"[palen] {k}: nothing left of the {len(todo[k])} faces in the list")
        continue
    before = dm.get_triangle_count()
    s = GS.convert_index_array_to_mesh_selection(dm, sorted(ids), tri)
    s = next(v for v in (s if isinstance(s, tuple) else (s,)) if isinstance(v, unreal.GeometryScriptMeshSelection))
    unreal.GeometryScript_MeshEdits.delete_selected_triangles_from_mesh(dm, s)
    n = before - dm.get_triangle_count()
    assert n == len(ids), (k, n, len(ids))
    o = unreal.GeometryScriptCopyMeshToAssetOptions()
    for flag in ("enable_recompute_normals", "enable_recompute_tangents", "emit_transaction"):
        o.set_editor_property(flag, False)
    unreal.GeometryScript_AssetUtils.copy_mesh_to_static_mesh(dm, sm, o, unreal.GeometryScriptMeshWriteLOD(), False)
    assert [str(m.material_slot_name) for m in sm.static_materials] == slots, "material slots changed"
    assert sm.get_editor_property("nanite_settings").enabled, "Nanite went off"
    assert unreal.EditorAssetLibrary.save_loaded_asset(sm, False), k
    unreal.log_warning(f"[palen] {k}: {n} of the {len(todo[k])} faces in the list deleted, the tile had {before}")
